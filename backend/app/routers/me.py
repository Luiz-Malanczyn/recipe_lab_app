from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import Category, Favorite, Recipe, RecipeUsage, User
from app.schemas import HistoryEntryOut, RecipeListOut
from app.routers.recipes import _favorited_recipe_ids, _rating_aggregates, _to_list_out

router = APIRouter(prefix="/me", tags=["me"])


@router.get("/favorites", response_model=list[RecipeListOut])
def my_favorites(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> list[RecipeListOut]:
    rows = db.execute(
        select(Recipe, Category.name, User.name)
        .join(Category, Category.id == Recipe.category_id)
        .join(User, User.id == Recipe.created_by_id)
        .join(Favorite, Favorite.recipe_id == Recipe.id)
        .where(Favorite.user_id == user.id, Recipe.household_id == user.household_id)
        .order_by(Favorite.created_at.desc())
    ).all()

    recipe_ids = [recipe.id for recipe, _, _ in rows]
    aggregates = _rating_aggregates(db, recipe_ids)
    favorited_ids = _favorited_recipe_ids(db, recipe_ids, user.id)
    return [_to_list_out(recipe, category_name, creator_name, aggregates, favorited_ids) for recipe, category_name, creator_name in rows]


@router.get("/history", response_model=list[HistoryEntryOut])
def my_history(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> list[HistoryEntryOut]:
    rows = db.execute(
        select(RecipeUsage, Recipe.title)
        .join(Recipe, Recipe.id == RecipeUsage.recipe_id)
        .where(RecipeUsage.user_id == user.id)
        .order_by(RecipeUsage.used_at.desc())
    ).all()
    return [
        HistoryEntryOut(id=usage.id, recipe_id=usage.recipe_id, recipe_title=title, used_at=usage.used_at)
        for usage, title in rows
    ]
