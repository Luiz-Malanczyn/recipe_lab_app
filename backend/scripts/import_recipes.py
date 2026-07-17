"""Pipeline de importação de receitas em massa, usando IA (Gemini) pra estruturar os dados.

Fontes suportadas (podem ser combinadas numa mesma execução):

    --url / --urls-file     uma ou mais URLs específicas
    --sitemap                varre o sitemap.xml de um site e descobre as URLs de receita
    --themealdb-category /   puxa receitas prontas (estruturadas) da API gratuita TheMealDB
    --themealdb-all

Exemplos:

    python -m scripts.import_recipes --user-email voce@exemplo.com --url https://...

    python -m scripts.import_recipes --user-email voce@exemplo.com \\
        --sitemap https://exemplo.com/sitemap.xml --url-pattern "/receita/" --limit 30

    python -m scripts.import_recipes --user-email voce@exemplo.com \\
        --themealdb-category Dessert --themealdb-category Vegetarian

Cada item (URL ou receita do TheMealDB) passa por:
  1. Reunir os "fatos" da receita:
     - URL: baixa a página e tenta extrair dados schema.org/Recipe (JSON-LD) -- o mesmo formato
       que sites de receita usam pra aparecer com nota/tempo/ingredientes direto no Google, então
       é dado literal da fonte, não uma suposição da IA. Se não achar (ou faltar ingrediente/
       passo), cai pro texto limpo da página via trafilatura, como matéria-prima pra IA extrair
       do zero.
     - TheMealDB: já vem em JSON estruturado (ingredientes e medidas já separados), só falta
       traduzir e organizar.
  2. Chamada ao Gemini com saída estruturada (JSON Schema forçado, restrito às categorias e
     dificuldades já cadastradas no banco) -- isso elimina a categoria/dificuldade "inventada".
  3. Gravação direta no banco, vinculada ao usuário informado, com a URL de origem salva (evita
     reimportar a mesma receita se o script rodar de novo com a mesma lista/site/categoria).

Roda sem revisão manual -- ao final, imprime um resumo com o que foi criado, pulado (já existia)
e o que falhou (com o motivo), pra você conferir e, se precisar, editar/excluir pela própria tela
do app (a rota de dono é o --user-email passado).
"""

import argparse
import itertools
import json
import re
import time
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

import requests
import trafilatura
from google import genai
from google.genai import errors, types
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models import Category, Recipe, RecipeIngredient, RecipeStep, User

USER_AGENT = "Mozilla/5.0 (compatible; RecipeLabImporter/1.0)"
REQUEST_TIMEOUT = 15
GEMINI_MODEL = "gemini-flash-lite-latest"
MAX_GEMINI_RETRIES = 3
SITEMAP_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
THEMEALDB_BASE = "https://www.themealdb.com/api/json/v1/1"


class AiIngredient(BaseModel):
    amount: str | None = None
    name: str


class AiStep(BaseModel):
    description: str


def build_extraction_model(category_names: list[str]) -> type[BaseModel]:
    """Monta o schema de saída da IA com a categoria restrita às opções reais do banco."""

    class AiRecipeExtraction(BaseModel):
        title: str
        description: str | None = None
        category: Literal[tuple(category_names)]
        difficulty: Literal["facil", "media", "dificil"]
        prep_time_minutes: int | None = None
        servings: int | None = None
        ingredients: list[AiIngredient]
        steps: list[AiStep]

    return AiRecipeExtraction


# --- download ---


def fetch_html(url: str) -> str:
    response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    return response.text


# --- extração schema.org/Recipe (JSON-LD) ---


def _iter_jsonld_blocks(html: str):
    for match in re.finditer(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html,
        re.DOTALL | re.IGNORECASE,
    ):
        raw = match.group(1).strip()
        if not raw:
            continue
        try:
            yield json.loads(raw)
        except json.JSONDecodeError:
            continue


def _flatten_jsonld(node):
    if isinstance(node, list):
        for item in node:
            yield from _flatten_jsonld(item)
    elif isinstance(node, dict):
        if "@graph" in node:
            yield from _flatten_jsonld(node["@graph"])
        else:
            yield node


def extract_jsonld_recipe(html: str) -> dict | None:
    for block in _iter_jsonld_blocks(html):
        for node in _flatten_jsonld(block):
            node_type = node.get("@type")
            candidates = node_type if isinstance(node_type, list) else [node_type]
            if any(isinstance(t, str) and t.lower() == "recipe" for t in candidates):
                return node
    return None


def parse_iso8601_duration_minutes(value: str | None) -> int | None:
    if not value or not isinstance(value, str):
        return None
    match = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?", value)
    if not match:
        return None
    days, hours, minutes = (int(g) if g else 0 for g in match.groups())
    total = days * 24 * 60 + hours * 60 + minutes
    return total or None


def parse_servings(value) -> int | None:
    if isinstance(value, list):
        value = value[0] if value else None
    if value is None:
        return None
    match = re.search(r"\d+", str(value))
    return int(match.group()) if match else None


def _instruction_text(item) -> str:
    if isinstance(item, dict):
        return str(item.get("text") or item.get("name") or "").strip()
    return str(item).strip()


def jsonld_to_facts(node: dict) -> dict:
    ingredients = node.get("recipeIngredient") or node.get("recipeIngredients") or []

    instructions_raw = node.get("recipeInstructions") or []
    instructions: list[str] = []
    if isinstance(instructions_raw, str):
        instructions = [line.strip() for line in instructions_raw.splitlines() if line.strip()]
    else:
        for item in instructions_raw:
            if isinstance(item, dict) and item.get("@type") == "HowToSection":
                for step in item.get("itemListElement", []):
                    text = _instruction_text(step)
                    if text:
                        instructions.append(text)
            else:
                text = _instruction_text(item)
                if text:
                    instructions.append(text)

    total_minutes = parse_iso8601_duration_minutes(node.get("totalTime"))
    if total_minutes is None:
        prep = parse_iso8601_duration_minutes(node.get("prepTime")) or 0
        cook = parse_iso8601_duration_minutes(node.get("cookTime")) or 0
        total_minutes = (prep + cook) or None

    return {
        "title": node.get("name"),
        "description": node.get("description"),
        "ingredient_lines": [str(i).strip() for i in ingredients if str(i).strip()],
        "instruction_lines": instructions,
        "prep_time_minutes": total_minutes,
        "servings": parse_servings(node.get("recipeYield")),
        "category_hint": node.get("recipeCategory") or node.get("keywords"),
    }


# --- fallback: texto limpo da página ---


def extract_readable_text(html: str, url: str) -> str | None:
    return trafilatura.extract(html, url=url, include_comments=False, include_tables=False)


# --- descoberta em massa: sitemap.xml ---


def _fetch_xml(url: str) -> ET.Element:
    response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    return ET.fromstring(response.content)


def parse_sitemap_urls(sitemap_url: str, url_pattern: str | None = None, _depth: int = 0) -> list[str]:
    """Lê um sitemap.xml (ou sitemapindex, recursando um nível) e retorna as URLs listadas,
    opcionalmente filtradas por um regex (ex: '/receita/') pra descartar páginas que não são
    receita."""
    if _depth > 2:
        return []

    root = _fetch_xml(sitemap_url)
    tag = root.tag.rsplit("}", 1)[-1]

    urls: list[str] = []
    if tag == "sitemapindex":
        for sitemap_el in root.findall("sm:sitemap", SITEMAP_NS):
            loc = sitemap_el.findtext("sm:loc", namespaces=SITEMAP_NS)
            if loc:
                urls.extend(parse_sitemap_urls(loc.strip(), url_pattern, _depth + 1))
    else:
        for url_el in root.findall("sm:url", SITEMAP_NS):
            loc = url_el.findtext("sm:loc", namespaces=SITEMAP_NS)
            if loc:
                urls.append(loc.strip())

    if url_pattern:
        regex = re.compile(url_pattern)
        urls = [u for u in urls if regex.search(u)]
    return urls


# --- descoberta em massa: TheMealDB (API gratuita, sem necessidade de chave) ---


def themealdb_list_categories() -> list[str]:
    response = requests.get(f"{THEMEALDB_BASE}/list.php", params={"c": "list"}, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    return [item["strCategory"] for item in (response.json().get("meals") or [])]


def themealdb_filter_by_category(category: str) -> list[dict]:
    response = requests.get(f"{THEMEALDB_BASE}/filter.php", params={"c": category}, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    return response.json().get("meals") or []


def themealdb_lookup(meal_id: str) -> dict | None:
    response = requests.get(f"{THEMEALDB_BASE}/lookup.php", params={"i": meal_id}, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    meals = response.json().get("meals") or []
    return meals[0] if meals else None


def themealdb_meal_to_facts(meal: dict) -> dict:
    ingredient_lines: list[str] = []
    for i in range(1, 21):
        name = (meal.get(f"strIngredient{i}") or "").strip()
        if not name:
            continue
        measure = (meal.get(f"strMeasure{i}") or "").strip()
        ingredient_lines.append(f"{measure} {name}".strip() if measure else name)

    instructions = (meal.get("strInstructions") or "").strip()
    instruction_lines = [line.strip() for line in re.split(r"\r?\n+", instructions) if line.strip()]
    if not instruction_lines and instructions:
        instruction_lines = [instructions]

    return {
        "title": meal.get("strMeal"),
        "description": None,
        "ingredient_lines": ingredient_lines,
        "instruction_lines": instruction_lines,
        "prep_time_minutes": None,
        "servings": None,
        "category_hint": " / ".join(filter(None, [meal.get("strCategory"), meal.get("strArea")])) or None,
    }


# --- normalização via Gemini ---


def build_prompt(facts: dict | None, fallback_text: str | None, category_names: list[str]) -> str:
    categorias = ", ".join(category_names)

    has_usable_facts = facts and facts["ingredient_lines"] and facts["instruction_lines"]
    if has_usable_facts:
        known = json.dumps(facts, ensure_ascii=False, indent=2)
        source_block = (
            "Dados extraídos diretamente da fonte (confie neles, não invente informação "
            "diferente da que está aqui, apenas organize e traduza):\n"
            f"{known}"
        )
    else:
        source_block = (
            "Texto da página (extraia a receita a partir daqui):\n"
            f"{(fallback_text or '')[:12000] or '(vazio)'}"
        )

    return f"""Você é um assistente que estrutura receitas culinárias para um app de receitas em
português do Brasil. A partir do material abaixo, produza uma receita estruturada e completa.

Regras:
- Todo o texto de saída (título, descrição, ingredientes, passos) deve estar em português do
  Brasil, mesmo que a fonte esteja em outro idioma.
- category: escolha EXATAMENTE uma destas opções, a que mais combina com a receita: {categorias}.
- difficulty: estime "facil", "media" ou "dificil" com base na quantidade de passos, técnicas e
  tempo de preparo.
- ingredients: separe a quantidade (amount) do nome do ingrediente (name). Se não houver
  quantidade clara, deixe amount nulo.
- steps: passos numerados, claros e objetivos, um por item.
- Não invente ingredientes ou passos que não estejam implícitos no material fornecido.

{source_block}
"""


class DailyQuotaExhausted(Exception):
    """A cota diária gratuita do Gemini acabou -- insistir não adianta, só queima mais chamadas."""


def _is_daily_quota_error(exc: errors.APIError) -> bool:
    try:
        details = exc.details.get("error", {}).get("details", [])
        for item in details:
            if str(item.get("@type", "")).endswith("QuotaFailure"):
                for violation in item.get("violations", []):
                    if "PerDay" in str(violation.get("quotaId") or ""):
                        return True
    except Exception:  # noqa: BLE001 -- parsing best-effort, se a forma mudar só não detecta e segue com retry normal
        pass
    return False


def call_gemini(client: genai.Client, model_type: type[BaseModel], prompt: str) -> BaseModel:
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=model_type,
        temperature=0.2,
    )
    last_error: Exception | None = None
    for attempt in range(MAX_GEMINI_RETRIES):
        try:
            response = client.models.generate_content(model=GEMINI_MODEL, contents=prompt, config=config)
            if response.parsed is not None:
                return response.parsed
            return model_type.model_validate(json.loads(response.text))
        except errors.APIError as exc:
            last_error = exc
            if exc.code == 429:
                if _is_daily_quota_error(exc):
                    raise DailyQuotaExhausted(str(exc)) from exc
                if attempt < MAX_GEMINI_RETRIES - 1:
                    wait = 2**attempt * 5
                    print(f"  (limite de taxa da IA, esperando {wait}s antes de tentar de novo...)")
                    time.sleep(wait)
                    continue
            raise
    raise last_error  # pragma: no cover -- inalcançável, loop sempre retorna ou lança


# --- persistência ---


@dataclass
class ImportResult:
    label: str
    status: Literal["created", "skipped", "failed"]
    detail: str


def _existing_result(db: Session, source_url: str, household_id: int) -> ImportResult | None:
    existing = db.scalar(select(Recipe).where(Recipe.source_url == source_url, Recipe.household_id == household_id))
    if existing is not None:
        return ImportResult(source_url, "skipped", f"já importada (receita #{existing.id})")
    return None


def import_facts(
    db: Session,
    client: genai.Client,
    source_url: str,
    facts: dict | None,
    fallback_text: str | None,
    user: User,
    categories_by_name: dict[str, Category],
    extraction_model: type[BaseModel],
) -> ImportResult:
    skip = _existing_result(db, source_url, user.household_id)
    if skip:
        return skip

    if not facts and not fallback_text:
        return ImportResult(source_url, "failed", "não há conteúdo suficiente pra extrair a receita")

    prompt = build_prompt(facts, fallback_text, list(categories_by_name.keys()))

    try:
        extracted = call_gemini(client, extraction_model, prompt)
    except DailyQuotaExhausted:
        raise
    except Exception as exc:  # noqa: BLE001 -- qualquer outra falha da IA vira "failed" e o lote continua
        return ImportResult(source_url, "failed", f"falha na extração via IA: {exc}")

    if not extracted.ingredients or not extracted.steps:
        return ImportResult(source_url, "failed", "IA retornou receita sem ingredientes ou passos")

    category = categories_by_name[extracted.category]

    recipe = Recipe(
        household_id=user.household_id,
        created_by_id=user.id,
        category_id=category.id,
        title=extracted.title.strip(),
        description=extracted.description or None,
        difficulty=extracted.difficulty,
        prep_time_minutes=extracted.prep_time_minutes or (facts or {}).get("prep_time_minutes"),
        servings=extracted.servings or (facts or {}).get("servings"),
        source_url=source_url,
    )
    db.add(recipe)
    db.flush()

    for position, ingredient in enumerate(extracted.ingredients):
        db.add(
            RecipeIngredient(recipe_id=recipe.id, position=position, amount=ingredient.amount, name=ingredient.name)
        )
    for position, step in enumerate(extracted.steps):
        db.add(RecipeStep(recipe_id=recipe.id, position=position, description=step.description))

    db.commit()
    return ImportResult(source_url, "created", f"receita #{recipe.id} '{recipe.title}'")


def import_url(
    db: Session,
    client: genai.Client,
    url: str,
    user: User,
    categories_by_name: dict[str, Category],
    extraction_model: type[BaseModel],
) -> ImportResult:
    skip = _existing_result(db, url, user.household_id)
    if skip:
        return skip

    try:
        html = fetch_html(url)
    except requests.RequestException as exc:
        return ImportResult(url, "failed", f"falha ao baixar a página: {exc}")

    jsonld = extract_jsonld_recipe(html)
    facts = jsonld_to_facts(jsonld) if jsonld else None

    fallback_text = None
    if not facts or not facts["ingredient_lines"] or not facts["instruction_lines"]:
        fallback_text = extract_readable_text(html, url)

    return import_facts(db, client, url, facts, fallback_text, user, categories_by_name, extraction_model)


def import_themealdb_meal(
    db: Session,
    client: genai.Client,
    meal_id: str,
    user: User,
    categories_by_name: dict[str, Category],
    extraction_model: type[BaseModel],
) -> ImportResult:
    try:
        meal = themealdb_lookup(meal_id)
    except requests.RequestException as exc:
        return ImportResult(f"themealdb:{meal_id}", "failed", f"falha ao consultar o TheMealDB: {exc}")

    if meal is None:
        return ImportResult(f"themealdb:{meal_id}", "failed", "receita não encontrada no TheMealDB")

    source_url = meal.get("strSource") or f"https://www.themealdb.com/meal/{meal_id}"
    facts = themealdb_meal_to_facts(meal)
    return import_facts(db, client, source_url, facts, None, user, categories_by_name, extraction_model)


# --- CLI ---


def load_urls(url: str | None, urls_file: str | None, sitemap: str | None, url_pattern: str | None) -> list[str]:
    urls: list[str] = []
    if url:
        urls.append(url.strip())
    if urls_file:
        with open(urls_file, encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line and not line.startswith("#"):
                    urls.append(line)
    if sitemap:
        print(f"Lendo sitemap: {sitemap}")
        discovered = parse_sitemap_urls(sitemap, url_pattern)
        suffix = f" (filtradas por '{url_pattern}')" if url_pattern else ""
        print(f"  {len(discovered)} URLs encontradas{suffix}")
        urls.extend(discovered)

    seen: set[str] = set()
    deduped: list[str] = []
    for candidate in urls:
        if candidate not in seen:
            seen.add(candidate)
            deduped.append(candidate)
    return deduped


def load_themealdb_meals(categories_arg: list[str] | None, all_categories: bool) -> list[tuple[str, str]]:
    categories = themealdb_list_categories() if all_categories else (categories_arg or [])
    if not categories:
        return []

    print(f"Buscando receitas do TheMealDB nas categorias: {', '.join(categories)}")
    seen_ids: set[str] = set()
    per_category: list[list[tuple[str, str]]] = []
    for category in categories:
        bucket = []
        for item in themealdb_filter_by_category(category):
            if item["idMeal"] not in seen_ids:
                seen_ids.add(item["idMeal"])
                bucket.append((item["idMeal"], item["strMeal"]))
        per_category.append(bucket)

    # Intercala as categorias (round-robin) em vez de esgotar a primeira antes de chegar nas
    # outras -- assim um --limit menor que o total ainda sai variado entre categorias.
    meals: list[tuple[str, str]] = [
        entry for group in itertools.zip_longest(*per_category) for entry in group if entry is not None
    ]
    print(f"  {len(meals)} receitas encontradas")
    return meals


def resolve_user(db: Session, email: str | None) -> User:
    if email:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            raise SystemExit(f"Nenhum usuário encontrado com o e-mail {email}")
        return user

    users = list(db.scalars(select(User)))
    if len(users) == 1:
        return users[0]
    raise SystemExit(
        "Existe mais de um usuário cadastrado -- informe --user-email pra escolher a quem as "
        "receitas importadas vão pertencer."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Importa receitas em massa pro Recipe Lab usando IA.")
    parser.add_argument("--url", help="URL única para importar")
    parser.add_argument("--urls-file", help="Arquivo com uma URL por linha (linhas começando com # são ignoradas)")
    parser.add_argument("--sitemap", help="URL do sitemap.xml de um site pra descobrir receitas em massa")
    parser.add_argument("--url-pattern", help="Regex pra filtrar as URLs do sitemap (ex: '/receita/')")
    parser.add_argument(
        "--themealdb-category",
        action="append",
        help="Categoria do TheMealDB pra importar (pode repetir a flag pra mais de uma)",
    )
    parser.add_argument("--themealdb-all", action="store_true", help="Importa todas as categorias do TheMealDB")
    parser.add_argument("--user-email", help="E-mail do usuário dono das receitas importadas")
    parser.add_argument("--delay", type=float, default=4.0, help="Segundos de espera entre chamadas à IA (padrão: 4)")
    parser.add_argument("--limit", type=int, help="Limite máximo de itens a processar nesta execução")
    args = parser.parse_args()

    urls = load_urls(args.url, args.urls_file, args.sitemap, args.url_pattern)
    themealdb_meals = load_themealdb_meals(args.themealdb_category, args.themealdb_all)

    if not urls and not themealdb_meals:
        raise SystemExit(
            "Informe pelo menos uma fonte: --url, --urls-file, --sitemap, --themealdb-category ou --themealdb-all."
        )

    if not settings.gemini_api_key:
        raise SystemExit("GEMINI_API_KEY não configurada em backend/.env. Veja o README pra gerar uma gratuita.")

    client = genai.Client(api_key=settings.gemini_api_key)

    db = SessionLocal()
    results: list[ImportResult] = []
    try:
        user = resolve_user(db, args.user_email)
        categories_by_name = {c.name: c for c in db.scalars(select(Category))}
        extraction_model = build_extraction_model(list(categories_by_name.keys()))

        jobs: list[tuple[str, Callable[[], ImportResult]]] = []
        for url in urls:
            jobs.append((url, lambda u=url: import_url(db, client, u, user, categories_by_name, extraction_model)))
        for meal_id, meal_name in themealdb_meals:
            label = f"TheMealDB #{meal_id} - {meal_name}"
            jobs.append(
                (label, lambda m=meal_id: import_themealdb_meal(db, client, m, user, categories_by_name, extraction_model))
            )

        if args.limit is not None:
            jobs = jobs[: args.limit]

        stopped_early = False
        for index, (label, run) in enumerate(jobs):
            print(f"[{index + 1}/{len(jobs)}] {label}")
            try:
                result = run()
            except DailyQuotaExhausted:
                print(
                    "  -> cota diária gratuita do Gemini esgotada. Parando o lote por aqui pra não "
                    "desperdiçar mais chamadas -- a cota reseta por dia, tente de novo mais tarde ou "
                    "amanhã (o que já foi importado é pulado automaticamente na próxima execução)."
                )
                stopped_early = True
                break
            results.append(result)
            print(f"  -> {result.status}: {result.detail}")
            if index < len(jobs) - 1:
                time.sleep(args.delay)
    finally:
        db.close()

    created = sum(1 for r in results if r.status == "created")
    skipped = sum(1 for r in results if r.status == "skipped")
    failed = sum(1 for r in results if r.status == "failed")
    total_attempted = len(results) + (1 if stopped_early else 0)
    print(f"\nResumo: {created} criadas, {skipped} já existentes, {failed} falharam de {total_attempted} itens tentados.")
    if stopped_early:
        print("(lote interrompido por cota diária -- itens restantes não foram tentados)")
    if failed:
        print("\nFalhas:")
        for r in results:
            if r.status == "failed":
                print(f"  - {r.label}: {r.detail}")


if __name__ == "__main__":
    main()
