# Twiggy Genie

AI-assisted food ordering platform (Phase 1: Project Foundation).

## About

Twiggy Genie is a FastAPI-based backend for an AI-assisted food ordering platform. It provides health endpoints, database connectivity (Neon PostgreSQL), Alembic migrations, and a modular app layout covering API routes, core config, models, schemas, repositories, services, workers, and an MCP layer.

## Tech Stack

| Layer | Technology |
|-------|------------|
| Language | Python 3.12+ |
| Web framework | FastAPI |
| Database | PostgreSQL (Neon) |
| ORM / Migrations | SQLAlchemy 2.x / Alembic |
| Settings | Pydantic / `pydantic-settings` |
| Dependency management | `uv` |
| Testing | `pytest` & `httpx` |
| Server | `uvicorn` |

## Prerequisites

- Python 3.12 or newer
- [uv](https://github.com/astral-sh/uv) installed
- A Neon PostgreSQL account (or any PostgreSQL database)

## Local Setup

Follow these steps to run the project locally.

### 1. Clone the repository

```bash
git clone <your-repo-url>
cd twiggy-genie
```
### 2.Import the official dataset into Neon

The official dataset lives in `data/dataset/`. Run the idempotent importer:

```powershell
uv run python scripts/import_dataset.py
```

Expected counts for `twiggy_genie_v1`:
- **120** restaurants (111 open, 9 closed)
- **3,000** dishes (25 per restaurant)
### 3. Install dependencies

```bash
uv sync
```

### 4. Configure environment variables

Copy the example file to create your local `.env`:

```bash
cp .env.example .env
```

Then open `.env` and fill in your own values:

| Variable | Description |
|----------|-------------|
| `APP_NAME` | Application name |
| `APP_ENV` | Environment (e.g. `development`, `production`) |
| `DEBUG` | Debug mode (`true`/`false`) |
| `DATABASE_URL` | Pooled Neon PostgreSQL connection string used by the FastAPI runtime |
| `DIRECT_URL` | Direct Neon PostgreSQL connection string used by Alembic migrations |

> **Security:** `.env` is gitignored and must never be committed. Only `.env.example` is tracked, with placeholder values.

### 5. Run database migrations

(Once migrations are added.)

```bash
uv run alembic upgrade head
```

### 6. Start the FastAPI server

```bash
uv run uvicorn app.main:app --reload
```


### 7. Run tests

```bash
uv run pytest
```

## Project Structure

```
twiggy-genie/
├── app/                # FastAPI application
│   ├── main.py         # App entry point
│   ├── api/            # API route handlers
│   ├── core/           # Core config and security
│   ├── models/         # SQLAlchemy models
│   ├── schemas/        # Pydantic schemas
│   ├── repositories/   # Data access layer
│   ├── services/       # Business logic
│   ├── ui/             # UI-related code
│   ├── workers/        # Background workers
│   ├── mcp/            # Model Context Protocol
│   └── agent/          # AI agent logic
├── alembic/            # Database migrations
├── scripts/            # Utility scripts (import, seed, evals)
├── src/                # Package source
│   └── twiggy_genie/
├── tests/              # pytest test suite
├── .env.example        # Example environment variables (tracked)
├── .gitignore          # Git ignore rules
├── alembic.ini         # Alembic config
├── pyproject.toml      # Project metadata and dependencies
└── README.md           # This file
```

## Health Endpoints

| Endpoint | Description |
|----------|-------------|
| `GET /health` | Application health status |
| `GET /health/db` | Database connectivity check (`SELECT 1`) |

## Scripts

Located in `scripts/`:

- `import_dataset.py` — Import a dataset into the database
- `seed_sample_catalog.py` — Seed a sample catalog
- `run_evals.py` — Run evaluations

## Deployment

Twiggy Genie has two parts that must be deployed together:

1. **FastAPI backend** — serves `/health`, `/api/*`, `/mcp` endpoints.
2. **Streamlit frontend** — `app/ui/streamlit_app.py`, calls the backend via `API_BASE_URL`.

### Option A: Streamlit Community Cloud (free frontend) + Render/Railway (backend)

**1. Deploy the FastAPI backend**
- Push this repo to GitHub.
- Create a Render/Railway web service from this repo.
- Set the start command: `uv run uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Add environment variables from `.env` (e.g. `DATABASE_URL`, `DIRECT_URL`, `APP_ENV`, `DEBUG`).
- Note the backend URL (e.g. `https://twiggy-genie-api.onrender.com`).

**2. Deploy the Streamlit frontend**
- Go to [share.streamlit.io](https://share.streamlit.io) and connect your GitHub repo.
- Set the main file path to: `app/ui/streamlit_app.py`
- Add a secret in the Streamlit Cloud dashboard:
  ```toml
  API_BASE_URL = "https://your-backend-url.onrender.com"
  ```
- Deploy.

**3. Verify**
- Open the Streamlit app URL.
- The app will call your backend for auth, cart, and order tracking.

### Local run of Streamlit

```bash
cp .env.example .env   # ensure API_BASE_URL points to your backend
uv run streamlit run app/ui/streamlit_app.py
```

## Security

- `.env` contains real secrets and is **gitignored**. Never commit it.
- `.env.example` contains only placeholders and is safe to commit.
- Rotate any credentials that were previously exposed.

## License

<img width="1535" height="702" alt="image" src="https://github.com/user-attachments/assets/90db465c-58ea-403e-a82f-9c29f8e5d8e1" />
<img width="1535" height="698" alt="image" src="https://github.com/user-attachments/assets/3c819286-8def-4ccd-a92e-602483e60c7e" />

MIT License
