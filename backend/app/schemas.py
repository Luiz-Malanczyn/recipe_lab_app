from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

# --- auth ---


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    name: str = Field(min_length=1, max_length=120)
    invite_code: str | None = Field(default=None, max_length=12)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    name: str
    household_id: int


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


# --- household ---


class HouseholdMember(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: EmailStr


class HouseholdOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    invite_code: str
    members: list[HouseholdMember]


class HouseholdRename(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class HouseholdJoin(BaseModel):
    invite_code: str = Field(min_length=1, max_length=12)


# --- categorias ---


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    position: int


# --- receitas ---


class IngredientIn(BaseModel):
    amount: str | None = Field(default=None, max_length=60)
    name: str = Field(min_length=1, max_length=160)


class IngredientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    position: int
    amount: str | None
    name: str


class StepIn(BaseModel):
    description: str = Field(min_length=1)


class StepOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    position: int
    description: str


class RecipeCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    description: str | None = None
    category_id: int
    difficulty: str = Field(pattern="^(facil|media|dificil)$")
    prep_time_minutes: int | None = Field(default=None, ge=0)
    servings: int | None = Field(default=None, ge=1)
    ingredients: list[IngredientIn] = Field(min_length=1)
    steps: list[StepIn] = Field(min_length=1)


class RecipeUpdate(RecipeCreate):
    pass


class RecipeListOut(BaseModel):
    id: int
    title: str
    category_id: int
    category_name: str
    difficulty: str
    prep_time_minutes: int | None
    servings: int | None
    created_by_id: int
    created_by_name: str
    created_at: datetime
    avg_rating: float | None
    ratings_count: int
    is_favorited: bool
    source_url: str | None


class RecipeDetailOut(RecipeListOut):
    description: str | None
    my_rating: int | None
    ingredients: list[IngredientOut]
    steps: list[StepOut]


# --- avaliações e comentários ---


class RatingCreate(BaseModel):
    score: int = Field(ge=1, le=5)


class RatingSummary(BaseModel):
    score: int
    avg_rating: float
    ratings_count: int


class CommentCreate(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


class CommentOut(BaseModel):
    id: int
    user_id: int
    user_name: str
    body: str
    created_at: datetime


# --- histórico ---


class HistoryEntryOut(BaseModel):
    id: int
    recipe_id: int
    recipe_title: str
    used_at: datetime
