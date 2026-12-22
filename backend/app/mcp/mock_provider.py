"""Simulated OrderProvider mirroring the exact Swiggy Food MCP schemas from
https://mcp.swiggy.com/builders/docs/reference/food/*.md.
Never calls external endpoints or places real orders.
"""
from __future__ import annotations

import uuid
from app.mcp.base import LockedMealOrderContext, McpStepResult, OrderProvider


class MockProvider(OrderProvider):
    name = "MockProvider"
    is_simulated = True

    async def run_locked_meal_flow(self, ctx: LockedMealOrderContext) -> list[McpStepResult]:
        addr_id = f"addr_sim_{ctx.drop_point.lower().replace(' ', '_')[:12]}"
        item_id = f"item_sim_{ctx.meal_slot_id[-6:]}"
        cart_id = f"cart_sim_{uuid.uuid4().hex[:8]}"
        order_id = f"ord_sim_{uuid.uuid4().hex[:8]}"
        price_rupees = round(ctx.paid_price_paise / 100, 2)
        list_rupees = round(price_rupees * 1.15, 2)
        coupon_disc = round(list_rupees - price_rupees, 2)

        steps: list[McpStepResult] = [
            McpStepResult(
                tool_name="get_addresses",
                request={"page": 1, "pageSize": 10},
                response={
                    "success": True,
                    "data": {
                        "addresses": [{
                            "id": addr_id,
                            "addressLine": f"{ctx.drop_point}, Amrita Campus, Amritapuri",
                            "addressCategory": "OTHER",
                            "addressTag": ctx.drop_point,
                        }],
                        "pagination": {"page": 1, "pageSize": 10, "total": 1, "totalPages": 1, "hasMore": False},
                        "resolution": {
                            "defaultAddressId": addr_id,
                            "resolutionSource": "user_selected_address",
                            "needsUserClarification": False,
                            "candidateAddressIds": [addr_id],
                        },
                    },
                },
                status="ok",
                is_simulated=True,
                notes="Simulated — matched student drop point",
            ),
            McpStepResult(
                tool_name="search_menu",
                request={
                    "addressId": addr_id,
                    "query": ctx.dish_name,
                    "restaurantIdOfAddedItem": ctx.kitchen_id,
                    "vegFilter": 0 if ctx.is_nonveg else 1,
                    "offset": 0,
                },
                response={
                    "success": True,
                    "data": {
                        "items": [{
                            "name": ctx.dish_name,
                            "price": list_rupees,
                            "isVeg": not ctx.is_nonveg,
                            "menu_item_id": item_id,
                            "inStock": 1,
                            "restaurant_id": ctx.kitchen_id,
                            "restaurant_name": ctx.kitchen_name,
                        }],
                        "query": ctx.dish_name,
                        "totalItems": 1,
                        "hasMore": False,
                    },
                },
                status="ok",
                is_simulated=True,
                notes="Simulated — vegFilter uses 1 for veg-only, 0 for mixed per Swiggy docs",
            ),
            McpStepResult(
                tool_name="update_food_cart",
                request={
                    "restaurantId": ctx.kitchen_id,
                    "restaurantName": ctx.kitchen_name,
                    "addressId": addr_id,
                    "cartItems": [{"menu_item_id": item_id, "quantity": 1}],
                    "cutleryOptIn": False,
                },
                response={
                    "success": True,
                    "data": {
                        "statusCode": 0,
                        "data": {
                            "cart_id": cart_id,
                            "item_count": 1,
                            "pricing": {
                                "item_total": list_rupees,
                                "delivery_charge": 0,
                                "taxes_and_charges": 0,
                                "to_pay": list_rupees,
                            },
                        },
                    },
                },
                status="ok",
                is_simulated=True,
                notes="Simulated — single restaurant per cart respected",
            ),
            McpStepResult(
                tool_name="get_food_cart",
                request={"addressId": addr_id, "restaurantName": ctx.kitchen_name},
                response={
                    "success": True,
                    "data": {
                        "addressId": addr_id,
                        "data": {
                            "cart_id": cart_id,
                            "restaurant": {"id": ctx.kitchen_id, "name": ctx.kitchen_name},
                            "items": [{
                                "menu_item_id": item_id,
                                "name": ctx.dish_name,
                                "quantity": 1,
                                "final_price": list_rupees,
                                "in_stock": True,
                                "valid_addons": [],
                            }],
                            "pricing": {
                                "item_total": list_rupees,
                                "delivery_charge": 0,
                                "taxes_and_charges": 0,
                                "to_pay": list_rupees,
                            },
                        },
                    },
                },
                status="ok",
                is_simulated=True,
                notes="Simulated — fetched cart summary before coupon & payment",
            ),
            McpStepResult(
                tool_name="apply_food_coupon",
                request={"couponCode": ctx.coupon_code, "addressId": addr_id, "cartId": cart_id},
                response={
                    "success": True,
                    "data": {
                        "statusCode": 0,
                        "data": {
                            "cart_id": cart_id,
                            "offers": {"coupon_applied": ctx.coupon_code, "coupon_discount": coupon_disc},
                            "pricing": {
                                "item_total": list_rupees,
                                "delivery_fee": 0,
                                "coupon_discount": coupon_disc,
                                "to_pay": price_rupees,
                            },
                        },
                    },
                },
                status="ok",
                is_simulated=True,
                notes="Simulated — coupon discount > 0 applied",
            ),
            McpStepResult(
                tool_name="get_payment_options",
                request={"addressId": addr_id},
                response={
                    "success": True,
                    "data": {
                        "swiggyMoney": {"available": True, "id": "SwiggyPay", "displayName": "Swiggy Money"},
                        "cod": {"available": True, "id": "Cash", "displayName": "Pay on Delivery"},
                        "agenticPaymentEligible": True,
                        "allMethods": [
                            {"id": "SwiggyPay", "groupName": "SWIGGYPAY", "displayName": "Swiggy Money", "enabled": True},
                            {"id": "UPI", "groupName": "UPI", "displayName": "UPI QR / Intent", "kind": "qr", "enabled": True},
                        ],
                        "paymentAmount": str(price_rupees),
                        "addressId": addr_id,
                        "placeOrderToolName": "place_food_order",
                    },
                },
                status="ok",
                is_simulated=True,
                notes="Simulated — payment options retrieved",
            ),
        ]

        if not ctx.user_confirmed:
            steps.append(
                McpStepResult(
                    tool_name="place_food_order",
                    request={
                        "addressId": addr_id,
                        "paymentMethod": "SwiggyPay",
                        "noteToRestaurant": ctx.note_to_restaurant,
                    },
                    response={
                        "success": False,
                        "error": {"message": "Explicit user confirmation required before calling place_food_order."},
                    },
                    status="awaiting_confirmation",
                    is_simulated=True,
                    notes="Safety gate triggered — waiting for user confirmation",
                )
            )
            return steps

        steps.append(
            McpStepResult(
                tool_name="place_food_order",
                request={
                    "addressId": addr_id,
                    "paymentMethod": "SwiggyPay",
                    "noteToRestaurant": ctx.note_to_restaurant,
                },
                response={
                    "success": True,
                    "data": {
                        "orderId": order_id,
                        "status": "CONFIRMED",
                        "normalizedStatus": "success",
                        "restaurantName": ctx.kitchen_name,
                        "deliveryAddress": f"{ctx.drop_point}, Amrita Campus, Amritapuri",
                        "totalAmount": price_rupees,
                        "estimatedDelivery": "28 mins (batched slot)",
                    },
                },
                status="ok",
                is_simulated=True,
                notes="Simulated — no real order placed",
            )
        )
        steps.append(
            McpStepResult(
                tool_name="track_food_order",
                request={"orderId": order_id},
                response={
                    "success": True,
                    "data": {
                        "orders": [{
                            "orderId": order_id,
                            "title": ctx.kitchen_name,
                            "subtitle": ctx.dish_name,
                            "etaText": "28 mins",
                            "orderStatus": "PREPARING",
                            "progressPercentage": "35",
                            "trackUrl": f"https://www.swiggy.com/track-order/{order_id}",
                        }],
                    },
                },
                status="ok",
                is_simulated=True,
                notes="Simulated tracking update",
            )
        )
        return steps
