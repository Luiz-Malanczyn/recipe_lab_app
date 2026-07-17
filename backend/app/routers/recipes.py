from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import (
    Category,
    Comment,
    Favorite,
    Rating,
    Recipe,
    RecipeIngredient,
    RecipeStep,
    RecipeUsage,
    User,
)
from app.schemas import (
    CommentCreate,
    CommentOut,
    RatingCreate,
    RatingSummary,
    RecipeCreate,
    RecipeDetailOut,
    RecipeListOut,
    RecipeUpdate,
)

router = APIRouter(prefix="/recipes", tags=["recipes"])


def _get_owned_recipe(db: Session, recipe_id: int, user: User) -> Recipe:
    recipe = db.get(Recipe, recipe_id)
    if recipe is None or recipe.household_id != user.household_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Receita não encontrada")
    return recipe


def _rating_aggregates(db: Session, recipe_ids: list[int]) -> dict[int, tuple[float, int]]:
    if not recipe_ids:
        return {}
    rows = db.execute(
        select(Rating.recipe_id, func.avg(Rating.score), func.count(Rating.id))
        .where(Rating.recipe_id.in_(recipe_ids))
        .group_by(Rating.recipe_id)
    ).all()
    return {recipe_id: (float(avg), count) for recipe_id, avg, count in rows}


def _favorited_recipe_ids(db: Session, recipe_ids: list[int], user_id: int) -> set[int]:
    if not recipe_ids:
        return set()
    rows = db.scalars(
        select(Favorite.recipe_id).where(Favorite.recipe_id.in_(recipe_ids), Favorite.user_id == user_id)
    ).all()
    return set(rows)


def _to_list_out(
    recipe: Recipe,
    category_name: str,
    created_by_name: str,
    aggregates: dict[int, tuple[float, int]],
    favorited_ids: set[int],
) -> RecipeListOut:
    avg_rating, ratings_count = aggregates.get(recipe.id, (None, 0))
    return RecipeListOut(
        id=recipe.id,
        title=recipe.title,
        category_id=recipe.category_id,
        category_name=category_name,
        difficulty=recipe.difficulty,
        prep_time_minutes=recipe.prep_time_minutes,
        servings=recipe.servings,
        created_by_id=recipe.created_by_id,
        created_by_name=created_by_name,
        created_at=recipe.created_at,
        avg_rating=round(avg_rating, 1) if avg_rating is not None else None,
        ratings_count=ratings_count,
        is_favorited=recipe.id in favorited_ids,
        source_url=recipe.source_url,
    )


@router.get("", response_model=list[RecipeListOut])
def list_recipes(
    category_id: int | None = None,
    q: str | None = None,
    favorited: bool = False,
    mine: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[RecipeListOut]:
    query = (
        select(Recipe, Category.name, User.name)
        .join(Category, Category.id == Recipe.category_id)
        .join(User, User.id == Recipe.created_by_id)
        .where(Recipe.household_id == user.household_id)
    )
    if category_id is not None:
        query = query.where(Recipe.category_id == category_id)
    if q:
        query = query.where(Recipe.title.ilike(f"%{q}%"))
    if mine:
        query = query.where(Recipe.created_by_id == user.id)
    query = query.order_by(Recipe.created_at.desc())

    rows = db.execute(query).all()
    recipe_ids = [recipe.id for recipe, _, _ in rows]
    aggregates = _rating_aggregates(db, recipe_ids)
    favorited_ids = _favorited_recipe_ids(db, recipe_ids, user.id)

    if favorited:
        rows = [row for row in rows if row[0].id in favorited_ids]

    return [_to_list_out(recipe, category_name, creator_name, aggregates, favorited_ids) for recipe, category_name, creator_name in rows]


@router.post("", response_model=RecipeDetailOut, status_code=status.HTTP_201_CREATED)
def create_recipe(
    payload: RecipeCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> RecipeDetailOut:
    category = db.get(Category, payload.category_id)
    if category is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Categoria não encontrada")

    recipe = Recipe(
        household_id=user.household_id,
        created_by_id=user.id,
        category_id=payload.category_id,
        title=payload.title,
        description=payload.description,
        difficulty=payload.difficulty,
        prep_time_minutes=payload.prep_time_minutes,
        servings=payload.servings,
    )
    db.add(recipe)
    db.flush()

    for position, ingredient in enumerate(payload.ingredients):
        db.add(RecipeIngredient(recipe_id=recipe.id, position=position, amount=ingredient.amount, name=ingredient.name))
    for position, step in enumerate(payload.steps):
        db.add(RecipeStep(recipe_id=recipe.id, position=position, description=step.description))

    db.commit()
    return _load_detail(db, recipe.id, user)


def _load_detail(db: Session, recipe_id: int, user: User) -> RecipeDetailOut:
    recipe = db.get(Recipe, recipe_id)
    category = db.get(Category, recipe.category_id)
    creator = db.get(User, recipe.created_by_id)
    ingredients = list(
        db.scalars(select(RecipeIngredient).where(RecipeIngredient.recipe_id == recipe_id).order_by(RecipeIngredient.position))
    )
    steps = list(db.scalars(select(RecipeStep).where(RecipeStep.recipe_id == recipe_id).order_by(RecipeStep.position)))

    aggregates = _rating_aggregates(db, [recipe_id])
    avg_rating, ratings_count = aggregates.get(recipe_id, (None, 0))
    is_favorited = recipe_id in _favorited_recipe_ids(db, [recipe_id], user.id)
    my_rating_row = db.scalar(select(Rating.score).where(Rating.recipe_id == recipe_id, Rating.user_id == user.id))

    return RecipeDetailOut(
        id=recipe.id,
        title=recipe.title,
        category_id=recipe.category_id,
        category_name=category.name,
        difficulty=recipe.difficulty,
        prep_time_minutes=recipe.prep_time_minutes,
        servings=recipe.servings,
        created_by_id=recipe.created_by_id,
        created_by_name=creator.name,
        created_at=recipe.created_at,
        avg_rating=round(avg_rating, 1) if avg_rating is not None else None,
        ratings_count=ratings_count,
        is_favorited=is_favorited,
        source_url=recipe.source_url,
        description=recipe.description,
        my_rating=my_rating_row,
        ingredients=ingredients,
        steps=steps,
    )


@router.get("/{recipe_id}", response_model=RecipeDetailOut)
def get_recipe(recipe_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> RecipeDetailOut:
    _get_owned_recipe(db, recipe_id, user)
    return _load_detail(db, recipe_id, user)


@router.put("/{recipe_id}", response_model=RecipeDetailOut)
def update_recipe(
    recipe_id: int,
    payload: RecipeUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> RecipeDetailOut:
    recipe = _get_owned_recipe(db, recipe_id, user)
    if recipe.created_by_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Só quem criou a receita pode editá-la")

    category = db.get(Category, payload.category_id)
    if category is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Categoria não encontrada")

    recipe.title = payload.title
    recipe.description = payload.description
    recipe.category_id = payload.category_id
    recipe.difficulty = payload.difficulty
    recipe.prep_time_minutes = payload.prep_time_minutes
    recipe.servings = payload.servings

    db.query(RecipeIngredient).filter(RecipeIngredient.recipe_id == recipe_id).delete()
    db.query(RecipeStep).filter(RecipeStep.recipe_id == recipe_id).delete()
    for position, ingredient in enumerate(payload.ingredients):
        db.add(RecipeIngredient(recipe_id=recipe_id, position=position, amount=ingredient.amount, name=ingredient.name))
    for position, step in enumerate(payload.steps):
        db.add(RecipeStep(recipe_id=recipe_id, position=position, description=step.description))

    db.commit()
    return _load_detail(db, recipe_id, user)


@router.delete("/{recipe_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_recipe(recipe_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> None:
    recipe = _get_owned_recipe(db, recipe_id, user)
    if recipe.created_by_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Só quem criou a receita pode excluí-la")

    db.delete(recipe)
    db.commit()


@router.post("/{recipe_id}/rate", response_model=RatingSummary)
def rate_recipe(
    recipe_id: int,
    payload: RatingCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> RatingSummary:
    _get_owned_recipe(db, recipe_id, user)

    rating = db.scalar(select(Rating).where(Rating.recipe_id == recipe_id, Rating.user_id == user.id))
    if rating is None:
        rating = Rating(recipe_id=recipe_id, user_id=user.id, score=payload.score)
        db.add(rating)
    else:
        rating.score = payload.score
    db.commit()

    avg_rating, ratings_count = _rating_aggregates(db, [recipe_id]).get(recipe_id, (payload.score, 1))
    return RatingSummary(score=payload.score, avg_rating=round(avg_rating, 1), ratings_count=ratings_count)


@router.post("/{recipe_id}/favorite", status_code=status.HTTP_204_NO_CONTENT)
def favorite_recipe(recipe_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> None:
    _get_owned_recipe(db, recipe_id, user)
    existing = db.scalar(select(Favorite).where(Favorite.recipe_id == recipe_id, Favorite.user_id == user.id))
    if existing is None:
        db.add(Favorite(recipe_id=recipe_id, user_id=user.id))
        db.commit()


@router.delete("/{recipe_id}/favorite", status_code=status.HTTP_204_NO_CONTENT)
def unfavorite_recipe(recipe_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> None:
    _get_owned_recipe(db, recipe_id, user)
    db.query(Favorite).filter(Favorite.recipe_id == recipe_id, Favorite.user_id == user.id).delete()
    db.commit()


@router.post("/{recipe_id}/cook", status_code=status.HTTP_201_CREATED)
def mark_recipe_cooked(recipe_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict[str, bool]:
    _get_owned_recipe(db, recipe_id, user)
    db.add(RecipeUsage(recipe_id=recipe_id, user_id=user.id))
    db.commit()
    return {"ok": True}


@router.get("/{recipe_id}/comments", response_model=list[CommentOut])
def list_comments(recipe_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> list[CommentOut]:
    _get_owned_recipe(db, recipe_id, user)
    rows = db.execute(
        select(Comment, User.name)
        .join(User, User.id == Comment.user_id)
        .where(Comment.recipe_id == recipe_id)
        .order_by(Comment.created_at)
    ).all()
    return [
        CommentOut(id=comment.id, user_id=comment.user_id, user_name=user_name, body=comment.body, created_at=comment.created_at)
        for comment, user_name in rows
    ]


@router.post("/{recipe_id}/comments", response_model=CommentOut, status_code=status.HTTP_201_CREATED)
def create_comment(
    recipe_id: int,
    payload: CommentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> CommentOut:
    _get_owned_recipe(db, recipe_id, user)
    comment = Comment(recipe_id=recipe_id, user_id=user.id, body=payload.body)
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return CommentOut(id=comment.id, user_id=user.id, user_name=user.name, body=comment.body, created_at=comment.created_at)


@router.delete("/{recipe_id}/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_comment(
    recipe_id: int,
    comment_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> None:
    _get_owned_recipe(db, recipe_id, user)
    comment = db.get(Comment, comment_id)
    if comment is None or comment.recipe_id != recipe_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Comentário não encontrado")
    if comment.user_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Só quem escreveu o comentário pode excluí-lo")

    db.delete(comment)
    db.commit()
