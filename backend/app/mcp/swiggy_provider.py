"""Real Swiggy Food MCP Streamable HTTP provider.
Built strictly against the official documentation at https://mcp.swiggy.com/builders/docs/:
  - Endpoint: POST https://mcp.swiggy.com/food (JSON-RPC 2.0, stateless JSON mode)
  - Auth: Authorization: Bearer <OAuth 2.1 PKCE token>
  - Headers: Content-Type: application/json, Accept: application/json, text/event-stream
  - Reads payload from `result.structuredContent` (fallback: JSON envelope in first content text block)
  - Safety: NEVER places real orders in DEMO_MODE or without explicit user_confirmed=True.
"""
from __future__ import annotations

import json
import httpx
from typing import Any

from app.config import get_settings
from app.mcp.base import LockedMealOrderContext, McpStepResult, OrderProvider


class SwiggyMcpProvider(OrderProvider):
    name = "SwiggyMcpProvider"
    is_simulated = False

    def __init__(self, endpoint: str | None = None, bearer_token: str | None = None) -> None:
        settings = get_settings()
        self.endpoint = endpoint or settings.swiggy_mcp_food_url
        self.bearer_token = bearer_token if bearer_token is not None else settings.swiggy_mcp_bearer_token

    async def _call_tool(self, client: httpx.AsyncClient, tool_name: str, arguments: dict[str, Any], req_id: int) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self.bearer_token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        payload = {
            "jsonrpc": "2.0",
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments},
            "id": req_id,
        }
        resp = await client.post(self.endpoint, headers=headers, json=payload, timeout=15.0)
        resp.raise_for_status()
        body = resp.json()
        if "error" in body:
            return {"success": False, "error": body["error"]}
        result = body.get("result") or {}
        if result.get("structuredContent"):
            return result["structuredContent"]
        content = result.get("content") or []
        if content and isinstance(content[0], dict) and content[0].get("text"):
            try:
                return json.loads(content[0]["text"])
            except Exception:
                return {"success": not result.get("isError", False), "message": content[0]["text"]}
        return {"success": not result.get("isError", False), "data": result}

    async def run_locked_meal_flow(self, ctx: LockedMealOrderContext) -> list[McpStepResult]:
        settings = get_settings()
        if not self.bearer_token:
            return [
                McpStepResult(
                    tool_name="get_addresses",
                    request={"page": 1, "pageSize": 10},
                    response={
                        "success": False,
                        "error": {
                            "message": "SWIGGY_MCP_BEARER_TOKEN not configured (OAuth 2.1 PKCE token required). Switch MCP_PROVIDER=mock for demo mode."
                        },
                    },
                    status="error",
                    is_simulated=False,
                    notes="Real MCP credentials missing",
                )
            ]

        steps: list[McpStepResult] = []
        async with httpx.AsyncClient() as client:
            # 1. get_addresses
            addr_args = {"page": 1, "pageSize": 10}
            addr_res = await self._call_tool(client, "get_addresses", addr_args, 1)
            steps.append(McpStepResult("get_addresses", addr_args, addr_res, "ok" if addr_res.get("success") else "error", False))
            if not addr_res.get("success"):
                return steps

            resolution = (addr_res.get("data") or {}).get("resolution") or {}
            address_id = resolution.get("defaultAddressId")
            if not address_id or resolution.get("needsUserClarification"):
                steps[-1].status = "awaiting_confirmation"
                steps[-1].notes = "Multiple saved addresses returned — user must confirm which addressId to use"
                return steps

            # 2. search_menu (vegFilter: 1=veg-only, 0=mixed)
            menu_args = {
                "addressId": address_id,
                "query": ctx.dish_name,
                "vegFilter": 0 if ctx.is_nonveg else 1,
                "offset": 0,
            }
            menu_res = await self._call_tool(client, "search_menu", menu_args, 2)
            steps.append(McpStepResult("search_menu", menu_args, menu_res, "ok" if menu_res.get("success") else "error", False))
            items = (menu_res.get("data") or {}).get("items") or []
            if not items:
                steps[-1].notes = "No matching Swiggy menu items found"
                return steps
            chosen = items[0]
            rest_id = chosen.get("restaurant_id") or ctx.kitchen_id
            menu_item_id = chosen.get("menu_item_id")

            # 3. update_food_cart (single restaurant per cart)
            cart_args = {
                "restaurantId": rest_id,
                "restaurantName": chosen.get("restaurant_name") or ctx.kitchen_name,
                "addressId": address_id,
                "cartItems": [{"menu_item_id": menu_item_id, "quantity": 1}],
                "cutleryOptIn": False,
            }
            upd_res = await self._call_tool(client, "update_food_cart", cart_args, 3)
            steps.append(McpStepResult("update_food_cart", cart_args, upd_res, "ok" if upd_res.get("success") else "error", False))

            # 4. get_food_cart (mandatory after update_food_cart per official docs)
            gfc_args = {"addressId": address_id, "restaurantName": chosen.get("restaurant_name") or ctx.kitchen_name}
            gfc_res = await self._call_tool(client, "get_food_cart", gfc_args, 4)
            steps.append(McpStepResult("get_food_cart", gfc_args, gfc_res, "ok" if gfc_res.get("success") else "error", False))
            cart_id = (((gfc_res.get("data") or {}).get("data")) or {}).get("cart_id")

            # 5. apply_food_coupon
            cpn_args = {"couponCode": ctx.coupon_code, "addressId": address_id}
            if cart_id:
                cpn_args["cartId"] = cart_id
            cpn_res = await self._call_tool(client, "apply_food_coupon", cpn_args, 5)
            steps.append(McpStepResult("apply_food_coupon", cpn_args, cpn_res, "ok" if cpn_res.get("success") else "error", False))

            # 6. get_payment_options
            pay_args = {"addressId": address_id}
            pay_res = await self._call_tool(client, "get_payment_options", pay_args, 6)
            steps.append(McpStepResult("get_payment_options", pay_args, pay_res, "ok" if pay_res.get("success") else "error", False))

            # 7. place_food_order — STRICT safety gate
            place_args = {
                "addressId": address_id,
                "noteToRestaurant": ctx.note_to_restaurant,
            }
            if settings.demo_mode or not settings.mcp_allow_real_orders or not ctx.user_confirmed:
                steps.append(
                    McpStepResult(
                        tool_name="place_food_order",
                        request=place_args,
                        response={
                            "success": False,
                            "error": {
                                "message": "Blocked real order placement (demo mode active or explicit user confirmation missing)."
                            },
                        },
                        status="awaiting_confirmation",
                        is_simulated=False,
                        notes="Safety lock prevented real Swiggy order",
                    )
                )
                return steps

            place_res = await self._call_tool(client, "place_food_order", place_args, 7)
            steps.append(McpStepResult("place_food_order", place_args, place_res, "ok" if place_res.get("success") else "error", False))

            # 8. track_food_order (only if place succeeded with orderId; never announce success on PENDING_PAYMENT)
            placed_data = place_res.get("data") or {}
            if placed_data.get("normalizedStatus") == "pending":
                steps[-1].notes = "PENDING_PAYMENT — continue with check_payment_status -> confirm_order"
                return steps

            order_id = placed_data.get("orderId")
            track_args = {"orderId": order_id} if order_id else {}
            track_res = await self._call_tool(client, "track_food_order", track_args, 8)
            steps.append(McpStepResult("track_food_order", track_args, track_res, "ok" if track_res.get("success") else "error", False))

        return steps
