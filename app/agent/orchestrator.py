from dataclasses import dataclass, field
import re
from typing import Any

import httpx

from app.services.safety import ALLOWED_DIETS_BY_PROFILE


@dataclass
class AgentTurnResult:
    thinking: list[str] = field(default_factory=list)
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    reply: str = ""
    pending_confirmation_id: str | None = None
    last_order_id: str | None = None


class GenieOrchestrator:
    """Thinking-oriented conversational agent that operates strictly via /mcp."""

    def __init__(self, api_base_url: str, token: str) -> None:
        self.api_base_url = api_base_url.rstrip("/")
        self.headers = {"Authorization": f"Bearer {token}"}

    def _call_mcp(self, tool_name: str, arguments: dict[str, Any], result: AgentTurnResult) -> dict[str, Any]:
        resp = httpx.post(
            f"{self.api_base_url}/mcp",
            headers=self.headers,
            json={
                "jsonrpc": "2.0",
                "id": len(result.tool_calls) + 1,
                "method": "tools/call",
                "params": {"name": tool_name, "arguments": arguments},
            },
            timeout=15.0,
        )
        data = resp.json().get("result", {})
        result.tool_calls.append(
            {
                "tool": tool_name,
                "args": arguments,
                "isError": bool(data.get("isError")),
            }
        )
        return data

    def handle_message(
        self,
        message: str,
        *,
        city: str | None = None,
        user_diet: str = "nonveg",
        pending_confirmation_id: str | None = None,
        last_order_id: str | None = None,
    ) -> AgentTurnResult:
        res = AgentTurnResult(
            pending_confirmation_id=pending_confirmation_id,
            last_order_id=last_order_id,
        )
        text = message.strip()
        lower = text.lower()

        # 1. Explicit confirmation to place order
        if pending_confirmation_id and any(w in lower for w in ("yes", "confirm", "place order", "proceed", "ok")):
            res.thinking.append("Policy check: User gave explicit confirmation for the pending preview.")
            out = self._call_mcp("place_order", {"confirmation_id": pending_confirmation_id}, res)
            if out.get("isError"):
                res.reply = f"Could not place order: {out['content'][0]['text']}"
            else:
                order = out.get("structuredContent", {})
                res.pending_confirmation_id = None
                res.last_order_id = order.get("id")
                res.reply = f"Order placed! Order ID: `{order.get('id')}` | Status: **{order.get('status')}** | Total: ₹{order.get('total')}"
            return res

        # 2. Track order
        if "track" in lower or "status" in lower:
            if not last_order_id:
                res.thinking.append("Policy check: No order_id in context; asking user for order ID.")
                res.reply = "Please share your Order ID so I can track it."
                return res
            res.thinking.append(f"Action: Tracking order {last_order_id} via MCP.")
            out = self._call_mcp("track_order", {"order_id": last_order_id}, res)
            if out.get("isError"):
                res.reply = f"Unable to track order: {out['content'][0]['text']}"
            else:
                order = out.get("structuredContent", {})
                res.reply = f"Order `{order.get('id')}` is currently **{order.get('status')}** (Total: ₹{order.get('total')})."
            return res

        # 3. Cancel order
        if "cancel" in lower:
            if not last_order_id:
                res.thinking.append("Policy check: No order_id in context; asking user for order ID.")
                res.reply = "Which Order ID would you like to cancel?"
                return res
            res.thinking.append(f"Action: Cancelling order {last_order_id} via MCP.")
            out = self._call_mcp("cancel_order", {"order_id": last_order_id, "reason": "User requested"}, res)
            if out.get("isError"):
                res.reply = f"Cannot cancel order: {out['content'][0]['text']}"
            else:
                order = out.get("structuredContent", {})
                res.reply = f"Order `{order.get('id')}` is now **{order.get('status')}**."
            return res

        # 4. Preview / Checkout
        if any(w in lower for w in ("preview", "checkout", "bill", "total")):
            res.thinking.append("Policy check: Generating server-side order preview and confirmation_id before checkout.")
            out = self._call_mcp("preview_order", {}, res)
            if out.get("isError"):
                res.reply = f"Cannot preview order: {out['content'][0]['text']}"
            else:
                prev = out.get("structuredContent", {})
                res.pending_confirmation_id = prev.get("confirmation_id")
                warn = f"\n\n⚠️ {prev['budget_warning']}" if prev.get("requires_budget_approval") else ""
                res.reply = (
                    f"**Order Preview — {prev.get('restaurant_name')}**\n"
                    f"- Total: **₹{prev.get('total')}** (Delivery: ₹{prev.get('delivery_fee')})\n"
                    f"- Confirmation ID: `{res.pending_confirmation_id}`{warn}\n\n"
                    "Reply **yes** or **confirm** to place this order."
                )
            return res

        # 5. Remove / Clear cart
        if any(w in lower for w in ("remove", "delete", "clear")):
            if "clear" in lower:
                res.thinking.append("Action: Clearing cart.")
                httpx.delete(f"{self.api_base_url}/api/cart", headers=self.headers, timeout=10.0)
                res.reply = "Your cart has been cleared."
                return res
            res.thinking.append("Action: Checking cart to remove matching item.")
            cart_out = self._call_mcp("view_cart", {}, res)
            items = cart_out.get("structuredContent", {}).get("items", [])
            for item in items:
                if item["dish_name"].lower() in lower:
                    httpx.delete(f"{self.api_base_url}/api/cart/items/{item['id']}", headers=self.headers, timeout=10.0)
                    res.reply = f"Removed **{item['dish_name']}** from your cart."
                    return res
            res.reply = "That item is not in your cart."
            return res

        # 6. View cart (only when not adding an item)
        if "cart" in lower and not any(w in lower for w in ("add", "order", "put")):
            res.thinking.append("Action: Reading current user's cart via MCP.")
            out = self._call_mcp("view_cart", {}, res)
            cart = out.get("structuredContent", {})
            items = cart.get("items", [])
            if not items:
                res.reply = "Your cart is currently empty."
            else:
                lines = [f"- {i['dish_name']} x{i['quantity']} (₹{i['line_total']})" for i in items]
                res.reply = f"**Your Cart ({cart.get('restaurant_name')})**\n" + "\n".join(lines) + f"\n\n**Total: ₹{cart.get('total')}**"
            return res

        # 6. Greeting / Help
        if lower in {"hi", "hello", "hey", "help"}:
            res.thinking.append("Greeting detected; explaining available capabilities.")
            res.reply = (
                "Hi! I'm **Twiggy Genie**. You can ask me:\n"
                "- **'show restaurants'** to browse open places\n"
                "- **'Green Leaf menu'** to see a restaurant's dishes\n"
                "- **'add 2 Masala Dosa'** to add items to your cart\n"
                "- **'preview order'** then **'yes'** to place your order"
            )
            return res

        # 7. Search restaurants & match restaurant menu or dish
        res.thinking.append(f"Policy check: Searching restaurants in {city or 'all cities'} for '{text}'.")
        search_out = self._call_mcp("search_restaurants", {"city": city, "query": None, "is_open": True}, res)
        restaurants = search_out.get("structuredContent", [])
        if not restaurants:
            res.reply = "No open restaurants found matching your criteria."
            return res

        # Check if user asked for a specific restaurant's menu
        for rest in restaurants:
            if rest["name"].lower() in lower or (
                "menu" in lower and any(w in rest["name"].lower() for w in lower.split() if len(w) > 3)
            ):
                res.thinking.append(f"Action: Fetching menu for {rest['name']}.")
                menu_out = self._call_mcp("get_menu", {"restaurant_id": rest["id"]}, res)
                dishes = menu_out.get("structuredContent", [])
                lines = [
                    f"- **{d['name']}** — ₹{d['price']} ({d['diet_classification']})"
                    + (f" [Allergens: {', '.join(d['allergens'])}]" if d.get("allergens") else "")
                    for d in dishes
                ]
                res.reply = f"**{rest['name']} Menu:**\n" + "\n".join(lines)
                return res

        # If user asked for 'menu' without specifying a restaurant, show all open menus
        if "menu" in lower:
            res.thinking.append("Action: Fetching menus for all open restaurants.")
            sections = []
            for rest in restaurants[:3]:
                menu_out = self._call_mcp("get_menu", {"restaurant_id": rest["id"]}, res)
                dishes = menu_out.get("structuredContent", [])
                lines = [f"- **{d['name']}** — ₹{d['price']} ({d['diet_classification']})" for d in dishes]
                sections.append(f"**{rest['name']} ({rest['cuisine']}):**\n" + "\n".join(lines))
            res.reply = "\n\n".join(sections)
            return res

        # Try matching any dish name directly (even without 'add'/'order')
        added_msgs: list[str] = []
        blocked_msgs: list[str] = []
        last_total = None

        # View current cart to avoid duplicates and respect one-restaurant rule
        cart_out = self._call_mcp("view_cart", {}, res)
        cart_items = cart_out.get("structuredContent", {}).get("items", [])
        cart_restaurant_id = cart_out.get("structuredContent", {}).get("restaurant_id")
        existing_dish_ids = {str(i.get("dish_id")) for i in cart_items}
        added_from_restaurant = None

        for rest in restaurants:
            if added_from_restaurant is not None and rest["id"] != added_from_restaurant:
                continue
            if cart_restaurant_id is not None and cart_restaurant_id != rest["id"] and cart_items:
                continue

            menu_out = self._call_mcp("get_menu", {"restaurant_id": rest["id"]}, res)
            dishes = menu_out.get("structuredContent", [])
            for dish in dishes:
                d_name = dish["name"].lower().strip()
                if not re.search(rf"\b{re.escape(d_name)}\b", lower):
                    continue
                if str(dish["id"]) in existing_dish_ids:
                    res.thinking.append(f"Skipping '{dish['name']}' — already in cart.")
                    continue
                m_before = re.search(rf"\b(\d+)\s+{re.escape(d_name)}\b", lower)
                m_after = re.search(rf"\b{re.escape(d_name)}\s+(\d+)\b", lower)
                qty = int(m_before.group(1)) if m_before else (int(m_after.group(1)) if m_after else 1)
                res.thinking.append(f"Action: Attempting to add '{dish['name']}' x{qty} via MCP (server enforces diet/allergen rules).")
                add_out = self._call_mcp("add_to_cart", {"dish_id": dish["id"], "quantity": qty}, res)
                if not add_out.get("isError"):
                    cart = add_out.get("structuredContent", {})
                    last_total = cart.get("total")
                    added_msgs.append(f"**{dish['name']}** x{qty}")
                    added_from_restaurant = rest["id"]
                    existing_dish_ids.add(str(dish["id"]))
                else:
                    err_msg = add_out["content"][0]["text"]
                    res.thinking.append(f"Safety block encountered: {err_msg}. Searching for safe substitutes in {rest['name']}.")
                    allowed_diets = ALLOWED_DIETS_BY_PROFILE.get(user_diet, set())
                    safe_alts = [
                        d["name"]
                        for d in dishes
                        if d["id"] != dish["id"]
                        and d["is_available"]
                        and d["allergens"] == []
                        and d.get("diet_classification", "unknown").strip().lower() in allowed_diets
                    ][:3]
                    alt_text = f" (Safe alternatives: {', '.join(safe_alts)})" if safe_alts else ""
                    blocked_msgs.append(f"Blocked **{dish['name']}**: {err_msg}{alt_text}")

        if added_msgs or blocked_msgs:
            parts = []
            if added_msgs:
                parts.append(f"Added {', '.join(added_msgs)} to your cart. Current total: **₹{last_total}**.")
            if blocked_msgs:
                parts.extend(blocked_msgs)
            res.reply = "\n\n".join(parts)
            return res

        # Check if user filtered by cuisine
        cuisine_matches = [r for r in restaurants if r.get("cuisine") and r["cuisine"].lower() in lower]
        if cuisine_matches:
            names = ", ".join(f"{r['name']} ({r['cuisine']})" for r in cuisine_matches)
            res.reply = f"Here are open **{cuisine_matches[0]['cuisine']}** restaurants: {names}. Ask for a restaurant's menu (e.g. '{cuisine_matches[0]['name']} menu')!"
            return res

        names = ", ".join(f"{r['name']} ({r['cuisine']})" for r in restaurants[:5])
        res.reply = (
            f"I couldn't find that specific dish. Open restaurants: {names}. "
            "Try asking for a menu (e.g. `'Green Leaf Kitchen menu'`) to see available dishes!"
        )
        return res
