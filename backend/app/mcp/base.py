from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class McpStepResult:
    tool_name: str
    request: dict[str, Any]
    response: dict[str, Any]
    status: str  # "ok" | "awaiting_confirmation" | "error"
    is_simulated: bool = True
    notes: str = ""


@dataclass
class LockedMealOrderContext:
    meal_slot_id: str
    kitchen_id: str
    kitchen_name: str
    dish_name: str
    is_nonveg: bool
    drop_point: str
    paid_price_paise: int
    coupon_code: str = "CAMPUSPASS"
    note_to_restaurant: str = "Campus Meal Pass batched lunch"
    user_confirmed: bool = False


class OrderProvider(ABC):
    """Abstract interface for fulfilling a locked meal via Swiggy Food MCP or MockProvider."""

    name: str
    is_simulated: bool

    @abstractmethod
    async def run_locked_meal_flow(self, ctx: LockedMealOrderContext) -> list[McpStepResult]:
        """Execute the 8-step Swiggy Food MCP flow for a locked meal:
        get_addresses -> search_menu -> update_food_cart -> get_food_cart ->
        apply_food_coupon -> get_payment_options -> place_food_order -> track_food_order.
        """
        raise NotImplementedError
