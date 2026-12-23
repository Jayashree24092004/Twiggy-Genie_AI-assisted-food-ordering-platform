from decimal import Decimal
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app
from app.models.entities import Dish, Restaurant
from app.workers.order_simulator import advance_orders_once

engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


def _seed_data():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        r1 = Restaurant(
            id="rest-1",
            source_id="src-r1",
            name="Green Leaf",
            cuisine="South Indian",
            city="Chennai",
            is_open=True,
            delivery_fee=Decimal("20.00"),
        )
        r2 = Restaurant(
            id="rest-2",
            source_id="src-r2",
            name="Spice Hub",
            cuisine="North Indian",
            city="Chennai",
            is_open=True,
            delivery_fee=Decimal("30.00"),
        )
        d1 = Dish(
            id="dish-veg",
            source_id="src-d1",
            restaurant_id="rest-1",
            name="Masala Dosa",
            price=Decimal("120.00"),
            diet_classification="veg",
            allergens=[],
            ingredients=["rice", "lentils", "potato"],
            is_available=True,
        )
        d2 = Dish(
            id="dish-peanut",
            source_id="src-d2",
            restaurant_id="rest-1",
            name="Peanut Chutney",
            price=Decimal("50.00"),
            diet_classification="veg",
            allergens=["peanuts"],
            ingredients=["peanuts", "chili"],
            is_available=True,
        )
        d3 = Dish(
            id="dish-r2",
            source_id="src-d3",
            restaurant_id="rest-2",
            name="Paneer Tikka",
            price=Decimal("250.00"),
            diet_classification="veg",
            allergens=["dairy"],
            ingredients=["paneer"],
            is_available=True,
        )
        db.add_all([r1, r2, d1, d2, d3])
        db.commit()
    finally:
        db.close()


def test_end_to_end_commerce_and_mcp():
    _seed_data()
    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    # 1. Eval token
    tok_resp = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanuts"], "city": "Chennai", "budget": 500},
    )
    assert tok_resp.status_code == 201
    token = tok_resp.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. MCP tools/list has exactly 8 tools
    list_resp = client.post("/mcp", headers=headers, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert list_resp.status_code == 200
    tools = list_resp.json()["result"]["tools"]
    assert len(tools) == 8

    # 3. Allergen rejection
    bad_add = client.post(
        "/mcp",
        headers=headers,
        json={"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "add_to_cart", "arguments": {"dish_id": "dish-peanut", "quantity": 1}}},
    )
    assert bad_add.json()["result"]["isError"] is True

    # 4. Add safe dish
    ok_add = client.post(
        "/mcp",
        headers=headers,
        json={"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "add_to_cart", "arguments": {"dish_id": "dish-veg", "quantity": 2}}},
    )
    assert ok_add.json()["result"]["isError"] is False
    assert ok_add.json()["result"]["structuredContent"]["total"] == "260.00"

    # 5. One-restaurant cart rule
    other_add = client.post(
        "/mcp",
        headers=headers,
        json={"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "add_to_cart", "arguments": {"dish_id": "dish-r2", "quantity": 1}}},
    )
    assert other_add.json()["result"]["isError"] is True

    # 6. Preview & Place Order
    prev_resp = client.post(
        "/mcp",
        headers=headers,
        json={"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "preview_order", "arguments": {}}},
    )
    conf_id = prev_resp.json()["result"]["structuredContent"]["confirmation_id"]

    place_resp = client.post(
        "/mcp",
        headers=headers,
        json={"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "place_order", "arguments": {"confirmation_id": conf_id}}},
    )
    order_data = place_resp.json()["result"]["structuredContent"]
    assert order_data["status"] == "PLACED"

    # 7. Simulator advances order
    db = TestingSessionLocal()
    try:
        advanced = advance_orders_once(db)
        assert advanced == 1
    finally:
        db.close()

    track_resp = client.post(
        "/mcp",
        headers=headers,
        json={"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "track_order", "arguments": {"order_id": order_data["id"]}}},
    )
    assert track_resp.json()["result"]["structuredContent"]["status"] == "ACCEPTED"

    app.dependency_overrides.clear()
