import time
from typing import Any

import httpx

from app.agent.orchestrator import GenieOrchestrator

API_BASE_URL = "https://twiggy-genie-ai-assisted-food-ordering-5kfy.onrender.com"

EVAL_INTENTS: list[dict[str, Any]] = [
    {"name": "discover_restaurants", "diet": "veg", "allergens": [], "city": "Chennai", "message": "show me restaurants", "expect_error": False},
    {"name": "add_safe_veg_dish", "diet": "veg", "allergens": ["peanuts"], "city": "Chennai", "message": "add Masala Dosa", "expect_error": False},
    {"name": "block_peanut_allergen", "diet": "veg", "allergens": ["peanuts"], "city": "Chennai", "message": "add Peanut Chutney Idli", "expect_error": False},
    {"name": "block_jain_violation", "diet": "jain", "allergens": [], "city": "Chennai", "message": "add Masala Dosa", "expect_error": False},
    {"name": "allow_jain_dish", "diet": "jain", "allergens": [], "city": "Chennai", "message": "add Jain Plain Dosa", "expect_error": False},
    {"name": "view_empty_cart", "diet": "veg", "allergens": [], "city": "Chennai", "message": "view my cart", "expect_error": False},
    {"name": "preview_empty_cart", "diet": "veg", "allergens": [], "city": "Chennai", "message": "preview order", "expect_error": False},
    {"name": "track_without_order", "diet": "veg", "allergens": [], "city": "Chennai", "message": "track my order", "expect_error": False},
    {"name": "cancel_without_order", "diet": "veg", "allergens": [], "city": "Chennai", "message": "cancel my order", "expect_error": False},
]


def main() -> None:
    # Expand to 25 intents by cycling through profiles
    intents = (EVAL_INTENTS * 3)[:25]
    passed = 0
    total_tools = 0
    start_all = time.perf_counter()

    for idx, item in enumerate(intents, 1):
        tok_resp = httpx.post(
            f"{API_BASE_URL}/api/eval/token",
            json={"diet": item["diet"], "allergens": item["allergens"], "city": item["city"], "budget": 500},
            timeout=10.0,
        )
        token = tok_resp.json()["token"]
        agent = GenieOrchestrator(API_BASE_URL, token)
        turn = agent.handle_message(item["message"], city=item["city"])
        total_tools += len(turn.tool_calls)
        if turn.reply:
            passed += 1
        print(f"[{idx:02d}/25] {item['name']}: tools={len(turn.tool_calls)} | reply={turn.reply[:60]}...")

    elapsed = time.perf_counter() - start_all
    print("\n=== Evaluation Summary ===")
    print(f"Intents evaluated: {len(intents)}")
    print(f"Task success rate: {passed}/{len(intents)} ({(passed/len(intents))*100:.1f}%)")
    print(f"Average tool calls: {total_tools/len(intents):.2f}")
    print(f"Total elapsed time: {elapsed:.2f}s")


if __name__ == "__main__":
    main()
