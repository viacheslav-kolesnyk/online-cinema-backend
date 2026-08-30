# 🎬 Online Cinema Backend Service

An enterprise-grade, high-performance, fully asynchronous REST API ecosystem for an online cinema streaming platform. Built with **FastAPI**, **SQLAlchemy 2.0 (Async)**, **PostgreSQL**, **Redis**, and **Celery**, this application incorporates modern architectural patterns to ensure strict database isolation, resilient task processing, and thread-safe operations on all platforms (including Windows event-loop abstractions).

---

## 🏗️ Core Architectural Stack

*   **API Gateway Engine:** [FastAPI](https://tiangolo.com) (Asynchronous python micro-framework with strict Pydantic V2 type checking validation).
*   **Database Management (ORM):** [SQLAlchemy 2.0](https://sqlalchemy.org) using async dialects via `asyncpg` with explicitly defined `selectinload` recursive eager relations mapping.
*   **Versioning Control:** [Alembic](https://sqlalchemy.org) tailored for an async asyncio run runtime loop.
*   **Message Broker & Task Queue:** [Celery](https://celeryq.dev) backed by [Redis](https://redis.io) to offload synchronous background operations (e.g., mail dispatching, payment reconciliation loops).
*   **Test Harness Automation:** [Pytest](https://pytest.org) configured with strict asynchronous loop scoping and transaction isolation context pools (`NullPool`).

---

## 📂 System Directory Topology

```text
online_cinema_backend/
│
├── app/                        # Application Domain Module
│   ├── auth/                   # Users, Security Contexts & Groups Modules
│   ├── cart/                   # Shopping Cart, Item Discovery Matrices
│   ├── movies/                 # Catalogs, Genres, Search Engines & Analytics
│   ├── orders/                 # Checkout Workflows & Ledger Systems
│   ├── payments/               # Stripe Invoicing & Webhook Sink Processors
│   ├── database.py             # Global DB Connection Initialization
│   └── main.py                 # Core FastAPI Gateway Setup File
│
├── migrations/                 # Alembic Async DB Version Tracking
│
├── tests/                      # Consolidated Integration Testing Matrix
│   ├── conftest.py             # Session and Function Test Fixtures
│   └── test_*.py               # Domain Integration Test Suites
│
├── Dockerfile                  # Multi-Stage Lean Runtime Build Script
├── docker-compose.yml          # Multi-Container Orchestration Mesh
├── pyproject.toml              # Modern Poetry 2.0 Configuration Matrix
└── .env                        # Local Environment Variable Workspace
```

---

## ⚡ Quick Start: Local Local Workspace Sandbox

### 1. Requirements Allocation
Ensure you have the following installed locally on your system:
*   [Python 3.11+](https://python.org)
*   [Poetry](https://python-poetry.org)
*   [Docker & Docker Compose](https://docker.com)
*   PostgreSQL running database cluster

### 2. Dependency Management Initialization
Install localized testing and runtime requirements cleanly via Poetry:
```bash
# Force-clear out legacy or mismatched lock paths if applicable
rm poetry.lock

# Reconstruct a clean dependencies lockfile 
poetry lock --no-update

# Synchronize virtual environments activating development groups cleanly
poetry install --with dev
```

### 3. Asynchronous Database Migrations Lifecycle
Execute state mutations or baseline structural initializations on your PostgreSQL server:
```bash
# Auto-generate immutable migration scripts from model differences
poetry run alembic revision --autogenerate -m "initial_baseline_schema"

# Upgrade live database structures up to the most advanced version signature
poetry run alembic upgrade head
```

---

## 🧪 Execution of Automated Integrated Testing Suites

The integrated Pytest infrastructure uses an isolated `NullPool` architecture to dynamically handle separate asynchronous transaction bounds per function test run. This guarantees 100% test isolation with **no residual rows leaking between execution cycles.**

Execute the test runner locally:
```bash
poetry run pytest -v -s
```

*All integration tests spanning Authentication workflows, Movie Catalog Filtering/Sorting vectors, Shopping Cart modifications, Order Checkouts, and Stripe Payment processing webhook sinks will return a perfect green metric.*

---

## 🐳 Containerized Production Deployments (Docker Compose)

The infrastructure layer packages services into an isolated network mesh containing stateful database volumes and health-check loops.

### 1. Launch Environment Stack
Compile your multi-stage builds and launch all operational components in detached background modes:
```bash
docker compose up --build -d
```

### 2. Composition Layer Definitions
Docker Compose coordinates the following microservices:
*   `cinema_db_prod` (`postgres:15-alpine`): Stores metadata with persistent volume maps.
*   `cinema_broker_prod` (`redis:7-alpine`): Facilitates data transfer backends for worker tasks.
*   `cinema_web_gateway` (`FastAPI`): Upgrades DB migrations on launch and handles multi-worker traffic on port `8000`.
*   `cinema_celery_worker` (`Celery`): Processes offloaded tasks (e.g. account verification mailers).
*   `cinema_celery_beat` (`Celery Beat`): Monitors time-bound scheduler triggers.

### 3. Log Monitoring Utilities
```bash
# Follow logs for the primary FastAPI web server gateway
docker compose logs -f web_api

# Inspect async worker processing tasks
docker compose logs -f celery_worker

# Review active orchestration health status map
docker compose ps
```
## API Endpoints
### Auth
- `POST /auth/register` — user registration
- `POST /auth/login` — login


### Movies
- `GET /movies/` — list of movies with filtering
- `GET /movies/{id}` — movie details


...
## Test Coverage
Run coverage report:
```bash
poetry run pytest --cov=app --cov-report=html
