# AGENTS.md — FastAPI API Gateway + Microservices

## Project Overview

Monorepo architecture with 4 FastAPI services:

| Service | Port | Description |
|---------|------|-------------|
| API Gateway | 8000 | Auth, rate limiting, request routing |
| Users | 8001 | User management & JWT auth |
| Products | 8002 | Product catalog, inventory, and inventory reservations |
| Orders | 8003 | Order management and SAGA orchestration |

## Architecture Rules

### Communication Pattern
- All external requests go through the API Gateway on port 8000
- Gateway validates JWT, applies rate limiting, then proxies to services
- Internal services trust `X-User-Id` and `X-User-Email` headers from gateway
- Services never expose ports to the internet directly

### SAGA and Compensating Transactions
- Order creation uses an orchestrated SAGA owned by `services/orders`.
- `orders` creates a `saga_id`, stores it in `saga_transactions`, asks `products` to reserve inventory, then persists the order.
- `products` owns inventory changes and stores reservation state in `inventory_reservations`.
- If order persistence fails after inventory reservation, `orders` must call the compensating endpoint in `products` to release inventory.
- Cancelling an order must also release the inventory reservation when the SAGA was completed.
- Keep reservation/compensation operations idempotent by `saga_id`; never decrement stock twice for the same SAGA.
- Do not make `orders` update product stock directly. Cross-service inventory changes must go through the Products service API.
- Prefer orchestration here. Only introduce choreography/events if a real message broker and event contracts are added.

### Authentication Flow
```
Client -> POST /api/v1/users/auth/register (public)
       -> POST /api/v1/users/auth/login (public) -> receives JWT
       -> All other endpoints require: Authorization: Bearer <token>
Gateway validates JWT -> forwards X-User-Id header to services
```

### Code Organization
- `shared/` - Common utilities (config, db, security, schemas, exceptions)
- `services/{name}/` - Each microservice is a standalone FastAPI app
- `gateway/` - API Gateway with middleware and proxy logic

## Best Practices

### Adding a New Endpoint
1. Define Pydantic schema in `schemas.py`
2. Implement business logic in `services/{name}_service.py`
3. Register route in `routers/{name}.py` with proper tags
4. If authentication needed in internal services, require `X-User-Id` via a FastAPI dependency
5. If the endpoint participates in order/inventory workflow, update SAGA state and compensating behavior

### Adding a New Microservice
1. Create `services/{new}/` with same structure as existing services
2. Add to `gateway/app/config.py` SERVICE_MAP
3. Add to `docker-compose.yml`
4. Add to root `pyproject.toml` workspace members

### Security Checklist
- [ ] Never hardcode secrets; use environment variables
- [ ] Always validate inputs with Pydantic schemas
- [ ] Use parameterized queries (SQLAlchemy ORM)
- [ ] JWT tokens expire; use refresh tokens
- [ ] Rate limiting at gateway level
- [ ] CORS configured properly

## Running Locally

```powershell
# Install dependencies (must use --all-packages to install workspace members)
uv sync --all-packages

# Run all services (separate terminals)
uv run python -m uvicorn services.users.app.main:app --port 8001 --reload
uv run python -m uvicorn services.products.app.main:app --port 8002 --reload
uv run python -m uvicorn services.orders.app.main:app --port 8003 --reload
uv run python -m uvicorn gateway.app.main:app --port 8000 --reload

# Or with Docker
docker compose up --build
```

## Testing

- Unit tests: `pytest services/{name}/tests/`
- Integration: Start all services, test through gateway
- Current end-to-end SAGA test: `uv run python test_integration.py`
- The integration test verifies inventory reservation, order cancellation compensation, and SAGA audit state
- Use `httpx.AsyncClient` for async tests

## Git Workflow

- Branch from `main` for features/fixes
- Commit messages: `type(scope): description` (e.g., `feat(users): add password reset`)
- Run lint/typecheck before committing
