# Receitas

App de gerenciamento de receitas, com plano de evoluir para funcionalidades integradas a IA
(ex: sugestão de receitas, geração de modo de preparo). Backend em Python (FastAPI), frontend em
React (Vite, PWA), PostgreSQL.

## Estrutura

```
backend/    API FastAPI (auth, cozinha/household, categorias, receitas, avaliações, comentários, favoritos, histórico)
frontend/   React + Vite, PWA
docker-compose.yml   Postgres local para desenvolvimento
```

## Modelo de dados

- **Cozinha (household)**: todo cadastro cria (ou entra em) uma cozinha compartilhada. Quem se
  cadastra com o código de convite de outra pessoa passa a ver, avaliar e comentar as mesmas
  receitas.
- **Categoria**: taxonomia global de receitas (Doces, Salgados, Vegano, Massas, Carnes...),
  populada uma única vez via migration.
- **Receita**: título, descrição, categoria, dificuldade (fácil/média/difícil), tempo de preparo,
  porções, ingredientes (lista ordenada com quantidade) e modo de preparo (passos ordenados).
  Pertence à cozinha; só quem criou pode editar ou excluir.
- **Avaliação**: nota de 1 a 5 por usuário por receita (upsert -- reavaliar substitui a nota
  anterior). A média é calculada entre todos os membros da cozinha que avaliaram.
- **Comentário**: texto livre por usuário por receita; só o autor pode excluir o próprio
  comentário.
- **Favorito**: marca pessoal (por usuário) sobre uma receita da cozinha.
- **Histórico**: um registro por vez que um usuário marca "preparei essa receita".

## Rodando localmente

### Pré-requisitos

- Python 3.12+
- Node.js 20+
- Docker, para o Postgres local (ou aponte `DATABASE_URL` para um Neon de dev)

### Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
copy .env.example .env        # e ajuste os valores
```

Suba o Postgres local (na raiz do repo):

```bash
docker compose up -d
```

Rode as migrations e suba a API:

```bash
cd backend
alembic upgrade head
uvicorn app.main:app --reload --port 8002
```

API em `http://localhost:8002`, docs interativas em `http://localhost:8002/docs`.

> Porta 8002 (em vez da 8000 padrão) pra não conflitar se você também tiver o backend do
> `fin_control_app` (8000) ou do `grocery_list_app` (8001) rodando ao mesmo tempo.

### Frontend

```bash
cd frontend
npm install
copy .env.example .env.local   # aponta VITE_API_URL para o backend local
npm run dev
```

App em `http://localhost:5173`.

### Convidando alguém pra sua cozinha

Na tela "Cozinha", pegue o código de convite e passe pra outra pessoa. Ela cria a conta normalmente
e cola esse código no campo "Código de convite" da tela de cadastro (ou entra depois pela própria
tela de Cozinha, em "Entrar em outra cozinha").

## Importando receitas da internet (IA)

`backend/scripts/import_recipes.py` importa receitas em massa de várias fontes, sem passar pela
tela do app. Cada receita reúne seus "fatos" (de uma URL ou de uma API já estruturada) e passa por
uma única chamada ao Gemini com **saída estruturada** (categoria e dificuldade restritas às opções
que já existem no banco -- a IA não consegue inventar uma categoria nova) → grava direto no banco,
vinculada ao usuário informado, com a URL de origem salva (rodar de novo com a mesma lista/site/
categoria pula o que já foi importado).

Como não passa por revisão manual, ao final o script imprime um resumo (quantas criadas, quantas
já existiam, quantas falharam e por quê) -- receitas com problema ficam de fora do banco; as que
entraram continuam editáveis/excluíveis normalmente pela tela, já que pertencem à conta informada.

### Fontes suportadas

- **`--url` / `--urls-file`**: uma ou mais URLs específicas. Baixa a página e tenta extrair dados
  `schema.org/Recipe` (JSON-LD, o mesmo formato que sites de receita publicam pro Google); se não
  achar, usa o texto limpo da página (via `trafilatura`) como matéria-prima pra IA extrair do zero.
- **`--sitemap`**: varre o `sitemap.xml` de um site (recursa um nível se for um `sitemapindex`) e
  descobre as URLs de receita automaticamente. Use `--url-pattern` (regex) pra filtrar só as
  páginas de receita, já que sitemaps costumam listar o site inteiro (categorias, sobre, etc).
- **`--themealdb-category` / `--themealdb-all`**: puxa receitas prontas da
  [TheMealDB](https://www.themealdb.com), API pública gratuita (sem necessidade de chave) --
  ingredientes e medidas já vêm separados, então a IA só traduz, organiza os passos e escolhe a
  categoria. Bom pra popular a base rápido sem depender de raspar um site específico.

As fontes podem ser combinadas numa mesma execução; `--limit` corta o total de itens processados
(soma de todas as fontes), útil pra não estourar a cota gratuita da IA num sitemap com milhares de
URLs.

### Configuração

1. Gere uma chave gratuita em [aistudio.google.com/apikey](https://aistudio.google.com/apikey)
   (conta Google, sem cartão) e coloque em `backend/.env`:
   ```
   GEMINI_API_KEY=sua-chave-aqui
   ```
2. Instale as dependências (já estão em `requirements.txt`): `requests`, `trafilatura`,
   `google-genai`.

### Uso

```bash
cd backend
.venv\Scripts\activate

# uma URL
python -m scripts.import_recipes --user-email voce@exemplo.com --url https://exemplo.com/receita

# várias URLs de um arquivo (uma por linha, linhas com # são ignoradas)
python -m scripts.import_recipes --user-email voce@exemplo.com --urls-file receitas.txt

# todas as receitas de um site, a partir do sitemap (com filtro e limite)
python -m scripts.import_recipes --user-email voce@exemplo.com \
    --sitemap https://exemplo.com/sitemap.xml --url-pattern "/receita/" --limit 30

# populando rápido com a TheMealDB (uma ou mais categorias, ou --themealdb-all pra todas)
python -m scripts.import_recipes --user-email voce@exemplo.com \
    --themealdb-category Dessert --themealdb-category Vegetarian --limit 20
```

`--user-email` pode ser omitido se só existir um usuário cadastrado no banco. `--delay` (padrão 4s)
controla o intervalo entre chamadas à IA -- ajuste se bater no limite de taxa gratuito do Gemini.

**Limitações conhecidas**: sites com proteção anti-bot (Cloudflare etc) podem bloquear o download;
sites sem dados `schema.org/Recipe` dependem inteiramente da IA pra extrair da página, com mais
chance de erro; qualidade da tradução/estimativa de dificuldade depende do modelo; sitemaps grandes
(dezenas de milhares de URLs) demoram pra enumerar mesmo antes de aplicar `--limit`, já que a
varredura do sitemap em si não usa IA e é só HTTP.

> No PowerShell/Git Bash, se `--url-pattern` começar com `/` ele pode ser confundido com um caminho
> de arquivo (o Git Bash reescreve `/receita/` pra algo como `C:/Program Files/Git/receita/`). Se
> isso acontecer, rode com `MSYS_NO_PATHCONV=1` na frente do comando.

## Login compartilhado entre apps (planejado)

Mesmo plano dos outros apps pessoais (`fin_control_app`, `grocery_list_app`): futuramente
compartilhar um serviço de auth único. Por ora, standalone (JWT próprio) pra não travar o
desenvolvimento. Quando existir, a migração mais direta é trocar `app/security.py` +
`app/deps.py` para validar tokens do serviço central.

## Próximos passos possíveis

- Sugestão de receitas a partir de ingredientes disponíveis, ajuste de porções via IA.
- Upload de foto da receita (própria ou baixada na importação).
- Lista de compras gerada a partir dos ingredientes de uma receita (integração com o
  `grocery_list_app`).
