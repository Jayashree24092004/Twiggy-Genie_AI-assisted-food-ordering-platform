from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import User
from app.services import commerce

router = APIRouter(tags=["mcp"])

MCP_TOOLS: list[dict[str, Any]] = [
    {
        "name": "search_restaurants",
        "description": "Discover matching restaurants by city, cuisine, or query.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "city": {"type": "string"},
                "cuisine": {"type": "string"},
                "query": {"type": "string"},
                "is_open": {"type": "boolean"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 20},
            },
        },
    },
    {
        "name": "get_menu",
        "description": "Retrieve a restaurant's menu with prices, availability, and dietary/allergen metadata.",
        "inputSchema": {
            "type": "object",
            "properties": {"restaurant_id": {"type": "string"}},
            "required": ["restaurant_id"],
        },
    },
    {
        "name": "add_to_cart",
        "description": "Add a dish to the authenticated user's cart after server-side safety checks.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "dish_id": {"type": "string"},
                "quantity": {"type": "integer", "minimum": 1, "maximum": 50, "default": 1},
            },
            "required": ["dish_id"],
        },
    },
    {
        "name": "view_cart",
        "description": "Read the current authenticated user's cart and server-calculated totals.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "preview_order",
        "description": "Create an exact, time-limited order confirmation preview and confirmation_id.",
        "inputSchema": {
            "type": "object",
            "properties": {"delivery_address": {"type": "string"}},
        },
    },
    {
        "name": "place_order",
        "description": "Place the order after explicit user confirmation using a valid confirmation_id.",
        "inputSchema": {
            "type": "object",
            "properties": {"confirmation_id": {"type": "string"}},
            "required": ["confirmation_id"],
        },
    },
    {
        "name": "track_order",
        "description": "Retrieve an owned order's current status and status history.",
        "inputSchema": {
            "type": "object",
            "properties": {"order_id": {"type": "string"}},
            "required": ["order_id"],
        },
    },
    {
        "name": "cancel_order",
        "description": "Cancel an eligible owned order.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string"},
                "reason": {"type": "string"},
            },
            "required": ["order_id"],
        },
    },
]


def _dispatch_tool(name: str, args: dict[str, Any], user: User, db: Session) -> Any:
    if name == "search_restaurants":
        res = commerce.search_restaurants(
            db,
            city=args.get("city"),
            cuisine=args.get("cuisine"),
            query=args.get("query"),
            is_open=args.get("is_open"),
            limit=int(args.get("limit", 20)),
        )
        return [r.model_dump(mode="json") for r in res]
    if name == "get_menu":
        res = commerce.get_menu(db, str(args["restaurant_id"]))
        return [d.model_dump(mode="json") for d in res]
    if name == "add_to_cart":
        res = commerce.add_to_cart(db, user, str(args["dish_id"]), int(args.get("quantity", 1)))
        return res.model_dump(mode="json")
    if name == "view_cart":
        return commerce.view_cart(db, user).model_dump(mode="json")
    if name == "preview_order":
        return commerce.preview_order(db, user, delivery_address=args.get("delivery_address")).model_dump(mode="json")
    if name == "place_order":
        return commerce.place_order(db, user, str(args["confirmation_id"])).model_dump(mode="json")
    if name == "track_order":
        return commerce.track_order(db, user, str(args["order_id"])).model_dump(mode="json")
    if name == "cancel_order":
        return commerce.cancel_order(db, user, str(args["order_id"]), reason=args.get("reason")).model_dump(mode="json")
    raise HTTPException(status_code=404, detail=f"Unknown MCP tool: {name}")


@router.post("/mcp")
async def mcp_endpoint(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Streamable HTTP JSON-RPC 2.0 MCP endpoint with bearer auth and 8 tools."""
    body = await request.json()
    req_id = body.get("id")
    method = body.get("method")
    params = body.get("params") or {}

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "serverInfo": {"name": "twiggy-genie-mcp", "version": "0.1.0"},
                "capabilities": {"tools": {}},
            },
        }

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS}}

    if method == "tools/call":
        tool_name = params.get("name")
        arguments = params.get("arguments") or {}
        try:
            data = _dispatch_tool(tool_name, arguments, user, db)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": str(data)}], "structuredContent": data, "isError": False},
            }
        except HTTPException as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": str(exc.detail)}], "isError": True},
            }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }
