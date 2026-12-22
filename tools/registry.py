"""Declare each callable tool once. Its schema also validates incoming arguments."""
from dataclasses import dataclass
from typing import Callable, Literal

from pydantic import BaseModel, ConfigDict, Field

from tools.food_tools import calculate_budget, compare_stalls, find_meals, rank_by_price
from tools.retrieval import search


@dataclass(frozen=True)
class Tool:
    description: str
    inputs: type[BaseModel]
    run: Callable

    def declaration(self, name):
        return {"name": name, "description": self.description, "parameters": self.inputs.model_json_schema()}


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MealSearchInput(StrictInput):
    budget: float = Field(gt=0, le=100000, description="Maximum price in Philippine pesos")
    category: Literal["Any", "Meal", "Snack", "Drink"] = Field(
        default="Any", description="Use Meal when the user says meal(s) or ulam; Drink or Snack when named; otherwise Any")
    limit: int = Field(default=10, ge=1, le=20)


class RankInput(StrictInput):
    order: Literal["highest", "lowest"] = Field(description="highest = most expensive, lowest = cheapest")
    category: Literal["Any", "Meal", "Snack", "Drink"] = Field(default="Any", description="Use Meal when the user asks about meals")
    limit: int = Field(default=5, ge=1, le=15)


class CompareInput(StrictInput):
    menu_keyword: str = Field(min_length=1, max_length=80, description="Food or menu name to search, e.g. burger or iced tea")
    limit: int = Field(default=15, ge=1, le=20)


class BudgetInput(StrictInput):
    budget: float = Field(ge=0, le=1000000, description="Total available amount in Philippine pesos")
    meals_per_day: int = Field(default=3, ge=1, le=10)
    days: int = Field(default=1, ge=1, le=31)


class RetrievalInput(StrictInput):
    query: str = Field(min_length=2, max_length=200, description="Words to look up: a dish, a stall, or a category")
    limit: int = Field(default=5, ge=1, le=8)


TOOLS: dict[str, Tool] = {
    "find_affordable_meals": Tool(
        "Find menu items priced at or below a peso budget. Returns how many items match, how many are shown, "
        "and a count per category. Pass category=Meal when the user says meal(s).",
        MealSearchInput, find_meals),
    "rank_menu_by_price": Tool(
        "Rank the whole menu by price. Always use this for most expensive, priciest, cheapest, highest or lowest questions.",
        RankInput, rank_by_price),
    "compare_menu_prices": Tool(
        "Compare one dish across stalls: lists every stall that sells it with its price, cheapest first.",
        CompareInput, compare_stalls),
    "calculate_food_budget": Tool(
        "Split a total budget across meals per day and days. Returns the amount per meal plus a sample day of "
        "real menu items with totals worked out in Python. Use for budget planning questions.",
        BudgetInput, calculate_budget),
    "search_menu_knowledge": Tool(
        "Look up menu records by dish, stall name, or category (what a stall sells, what drinks exist, is X listed). "
        "Returns no sources when nothing relevant is in the dataset.",
        RetrievalInput, search),
}
