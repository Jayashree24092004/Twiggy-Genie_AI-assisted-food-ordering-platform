import os
import sys

# Ensure the repository root is on the Python path so `app.*` imports resolve
# when Streamlit runs this file from app/ui/.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import httpx
import streamlit as st

from app.agent.orchestrator import GenieOrchestrator
import os

API_URL = "https://twiggy-genie-ai-assisted-food-ordering-5kfy.onrender.com"
API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")

st.set_page_config(page_title="Twiggy Genie — Food Hunt", layout="wide")

st.markdown(
    """
    <style>
    .stApp, .stApp p, .stApp span, .stApp label, .stApp div {
        background-color: #FFFFFF;
        color: #111827 !important;
        font-size: 16px !important;
    }
    section[data-testid="stSidebar"] {
        background-color: #F3F8F1 !important;
    }
    section[data-testid="stSidebar"] * {
        color: #111827 !important;
        font-size: 16px !important;
    }
    input, textarea, select {
        color: #111827 !important;
        background-color: #FFFFFF !important;
        font-size: 16px !important;
    }
    .top-nav {
        display: flex; justify-content: space-between; align-items: center;
        padding: 14px 24px; border-bottom: 1px solid #E5E7EB; margin-bottom: 16px;
        background-color: #FFFFFF !important;
    }
    .brand { font-size: 26px !important; font-weight: 800; color: #111827 !important; }
    .brand-dot { color: #3B8F1E !important; font-size: 26px !important; }
    .hero-card {
        background: linear-gradient(105deg, #FFFFFF 48%, #DDF2D1 48%) !important;
        border-radius: 18px; padding: 28px 36px; margin-bottom: 24px;
        border: 1px solid #E5E7EB;
    }
    .hero-green { color: #2E7D14 !important; font-size: 42px !important; font-weight: 800; line-height: 1.1; margin: 0; background: transparent !important; }
    .hero-dark { color: #111827 !important; font-size: 36px !important; font-weight: 700; line-height: 1.2; margin: 6px 0 12px 0; background: transparent !important; }
    .hero-sub { color: #374151 !important; font-size: 17px !important; max-width: 500px; background: transparent !important; }
    div.stButton > button {
        background-color: #3B8F1E !important; color: #FFFFFF !important; border-radius: 999px;
        border: none; padding: 10px 24px; font-weight: 600; font-size: 16px !important;
    }
    div.stButton > button:hover { background-color: #2F7517 !important; color: #FFFFFF !important; }
    div.stButton > button * { color: #FFFFFF !important; background: transparent !important; }
    </style>
    """,
    unsafe_allow_html=True,
)

for key, default in [
    ("token", None),
    ("user_email", None),
    ("user_diet", "nonveg"),
    ("messages", []),
    ("pending_confirmation_id", None),
    ("last_order_id", None),
    ("city", "Chennai"),
]:
    if key not in st.session_state:
        st.session_state[key] = default

st.markdown(
    """
    <div class="top-nav">
        <div class="brand"><span class="brand-dot">●</span> Twiggy Genie</div>
        <div style="color:#374151; font-weight:600; font-size:17px;">Breakfast &nbsp;&nbsp;•&nbsp;&nbsp; Lunch &nbsp;&nbsp;•&nbsp;&nbsp; Dinner</div>
        <div style="color:#2E7D14; font-weight:700; font-size:17px;">Safe & Verified Ordering</div>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="hero-card">
        <p class="hero-green">Delicious</p>
        <p class="hero-dark">Quench the Hunger</p>
        <p class="hero-sub">
            Discover restaurants, enforce your diet & allergen guardrails, preview exact totals,
            and track orders in real time through Twiggy Genie.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("Account & Profile")
    auth_mode = st.radio("Access Mode", ["Log In", "Sign Up", "Quick Guest"], horizontal=True)

    if auth_mode == "Log In":
        email = st.text_input("Email", key="login_email")
        password = st.text_input("Password", type="password", key="login_pw")
        if st.button("Log In"):
            try:
                resp = httpx.post(
                    f"{API_BASE_URL}/api/auth/login",
                    json={"email": email, "password": password},
                    timeout=10.0,
                )
            except httpx.RequestError as exc:
                st.error(
                    f"Could not reach the backend at `{API_BASE_URL}`. "
                    f"Is the FastAPI server running? ({exc})"
                )
            else:
                if resp.status_code == 200:
                    st.session_state.token = resp.json()["token"]
                    st.session_state.user_email = email
                    prof = httpx.get(
                        f"{API_BASE_URL}/api/profile",
                        headers={"Authorization": f"Bearer {st.session_state.token}"},
                        timeout=10.0,
                    )
                    if prof.status_code == 200:
                        st.session_state.user_diet = prof.json().get("diet", "nonveg")
                    st.session_state.messages = []
                    st.success("Logged in!")
                    st.rerun()
                else:
                    st.error(resp.json().get("detail", "Login failed"))

    elif auth_mode == "Sign Up":
        email = st.text_input("Email", key="reg_email")
        password = st.text_input("Password (min 6 chars)", type="password", key="reg_pw")
        diet = st.selectbox("Dietary Preference", ["veg", "jain", "eggetarian", "nonveg"], key="reg_diet")
        allergens_raw = st.text_input("Allergens (comma-separated)", value="peanuts", key="reg_alg")
        city = st.text_input("City", value=st.session_state.city, key="reg_city")
        budget = st.number_input("Default Budget (₹)", min_value=0, value=500, step=50, key="reg_budget")
        if st.button("Create Account"):
            allergens = [a.strip() for a in allergens_raw.split(",") if a.strip()]
            try:
                resp = httpx.post(
                    f"{API_BASE_URL}/api/auth/register",
                    json={"email": email, "password": password, "diet": diet, "allergens": allergens, "city": city, "default_budget": budget},
                    timeout=10.0,
                )
            except httpx.RequestError as exc:
                st.error(
                    f"Could not reach the backend at `{API_BASE_URL}`. "
                    f"Is the FastAPI server running? ({exc})"
                )
            else:
                if resp.status_code == 201:
                    st.session_state.token = resp.json()["token"]
                    st.session_state.user_email = email
                    st.session_state.user_diet = diet
                    st.session_state.city = city
                    st.session_state.messages = []
                    st.success("Account created & logged in!")
                    st.rerun()
                else:
                    st.error(resp.json().get("detail", "Signup failed"))

    else:
        diet = st.selectbox("Dietary Preference", ["veg", "jain", "eggetarian", "nonveg"], index=0)
        allergens_raw = st.text_input("Allergens (comma-separated)", value="peanuts")
        city = st.text_input("City", value=st.session_state.city)
        st.session_state.city = city
        budget = st.number_input("Default Budget (₹)", min_value=0, value=500, step=50)
        if st.button("Start Guest Session"):
            allergens = [a.strip() for a in allergens_raw.split(",") if a.strip()]
            try:
                resp = httpx.post(
                    f"{API_BASE_URL}/api/eval/token",
                    json={"diet": diet, "allergens": allergens, "city": city, "budget": budget},
                    timeout=10.0,
                )
            except httpx.RequestError as exc:
                st.error(
                    f"Could not reach the backend at `{API_BASE_URL}`. "
                    f"Is the FastAPI server running? ({exc})"
                )
            else:
                if resp.status_code == 201:
                    st.session_state.token = resp.json()["token"]
                    st.session_state.user_email = "Guest"
                    st.session_state.user_diet = diet
                    st.session_state.messages = []
                    st.success("Guest session active!")
                    st.rerun()
                else:
                    st.error(resp.text)

    if st.session_state.token:
        st.divider()
        st.write(f"Signed in as: **{st.session_state.user_email}**")
        if st.button("Log Out"):
            st.session_state.token = None
            st.session_state.user_email = None
            st.session_state.messages = []
            st.rerun()

if not st.session_state.token:
    st.info("Please **Log In**, **Sign Up**, or start a **Quick Guest** session in the left sidebar to begin ordering.")
    st.stop()

agent = GenieOrchestrator(API_BASE_URL, st.session_state.token)
headers = {"Authorization": f"Bearer {st.session_state.token}"}

left_col, right_col = st.columns([3, 2], gap="large")

with left_col:
    st.subheader("Genie Assistant")
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("thinking"):
                with st.expander("Genie Thinking & Policy Check"):
                    for t in msg["thinking"]:
                        st.write(f"• {t}")

    if prompt := st.chat_input("Ask Genie (e.g. 'show me restaurants', 'add Masala Dosa', 'preview order')"):
        st.session_state.messages.append({"role": "user", "content": prompt})
        turn = agent.handle_message(
            prompt,
            city=st.session_state.city,
            user_diet=st.session_state.user_diet,
            pending_confirmation_id=st.session_state.pending_confirmation_id,
            last_order_id=st.session_state.last_order_id,
        )
        st.session_state.pending_confirmation_id = turn.pending_confirmation_id
        st.session_state.last_order_id = turn.last_order_id
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": turn.reply,
                "thinking": turn.thinking,
            }
        )
        st.rerun()

with right_col:
    st.subheader("Live Cart")
    try:
        _cart_resp = httpx.post(
            f"{API_BASE_URL}/mcp",
            headers=headers,
            json={"jsonrpc": "2.0", "id": 99, "method": "tools/call", "params": {"name": "view_cart", "arguments": {}}},
            timeout=10.0,
        )
    except httpx.RequestError as exc:
        st.error(
            f"Could not reach the backend at `{API_BASE_URL}` to load your cart. "
            f"Is the FastAPI server running? ({exc})"
        )
        _cart_resp = None

    cart_data = _cart_resp.json().get("result", {}).get("structuredContent", {}) if _cart_resp is not None else {}

    items = cart_data.get("items", [])
    if not items:
        st.write("Your cart is currently empty.")
    else:
        st.write(f"**{cart_data.get('restaurant_name')}**")
        for item in items:
            st.write(f"- {item['dish_name']} × {item['quantity']} — ₹{item['line_total']}")
        st.divider()
        st.write(f"Subtotal: ₹{cart_data.get('subtotal')} | Delivery: ₹{cart_data.get('delivery_fee')}")
        st.markdown(f"**Total: ₹{cart_data.get('total')}**")

    if st.session_state.last_order_id:
        st.subheader("Order Tracker")
        if st.button("Refresh Order Status"):
            pass
        try:
            _track_resp = httpx.post(
                f"{API_BASE_URL}/mcp",
                headers=headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 100,
                    "method": "tools/call",
                    "params": {"name": "track_order", "arguments": {"order_id": st.session_state.last_order_id}},
                },
                timeout=10.0,
            )
        except httpx.RequestError as exc:
            st.error(
                f"Could not reach the backend at `{API_BASE_URL}` to track your order. "
                f"Is the FastAPI server running? ({exc})"
            )
            _track_resp = None

        track_data = _track_resp.json().get("result", {}).get("structuredContent", {}) if _track_resp is not None else {}
        if track_data:
            st.success(f"Order `{track_data.get('id')}` — **{track_data.get('status')}**")
