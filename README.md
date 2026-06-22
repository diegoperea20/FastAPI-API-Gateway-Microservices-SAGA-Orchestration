# FastAPI API Gateway + Microservices SAGA Orchestration

A production-ready microservices architecture built with **FastAPI**, **SQLAlchemy**, **JWT authentication**, and an **API Gateway** pattern. This project demonstrates a scalable, secure, and well-structured approach to building microservices in Python with SAGA orchestration.

## Architecture

```
Client (HTTP) → API Gateway (Port 8000) → Services
                    │
                    ├── Auth (JWT Validation)
                    ├── Rate Limiting
                    ├── Request Routing
                    └── Response Aggregation
```

### Services

| Service | Port | Description | Database |
|---------|------|-------------|----------|
| API Gateway | 8000 | Entry point: auth, rate limiting, proxy | None |
| Users | 8001 | User management, JWT auth | SQLite |
| Products | 8002 | Product catalog & inventory | SQLite |
| Orders | 8003 | Order management (links users & products) | SQLite |

### Communication Pattern

1. Client sends request to API Gateway (`localhost:8000`)
2. Gateway validates JWT token (except public routes)
3. Gateway applies rate limiting
4. Gateway proxies request to the appropriate service with `X-User-Id` header
5. Service processes request and returns response through gateway

### SAGA Pattern and Compensating Transactions

The order creation flow now uses an **orchestrated SAGA**. The `orders` service is the orchestrator because it owns the business workflow:

1. `orders` creates a `saga_id` and stores a row in `saga_transactions`.
2. `orders` validates product data through `products`.
3. `orders` asks `products` to reserve inventory using `POST /inventory/reservations`.
4. `products` decrements stock in its own local transaction and stores `inventory_reservations`.
5. `orders` persists the order and order items in its own local transaction.
6. If order persistence fails after inventory was reserved, `orders` compensates by calling `POST /inventory/reservations/{saga_id}/release`.
7. If a created order is later cancelled, `orders` also releases the inventory reservation as a business compensation.

This project uses orchestration instead of choreography because the workflow is small, easy to audit, and centered on order creation. Choreography would be a better fit when services communicate through events and no single service should coordinate the whole process.

## Features

- **API Gateway Pattern**: Single entry point with centralized auth, rate limiting, and logging
- **JWT Authentication**: RS256 asymmetric tokens with access/refresh flow
- **Rate Limiting**: Token bucket algorithm to prevent abuse
- **SAGA Orchestration**: Orders reserve inventory and run compensating transactions when a later step fails
- **Microservices Isolation**: Each service has its own database and can scale independently
- **Pydantic Validation**: Type-safe request/response validation
- **SQLAlchemy ORM**: Database-agnostic models with migration support
- **Docker Support**: Full stack orchestration with Docker Compose
- **Monorepo Structure**: Shared code via workspace packages

## Prerequisites

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) (fast Python package manager)
- Docker (optional, for containerized deployment)

## Quick Start

### With Docker

```bash
docker compose up --build
```

All services start on their respective ports. Gateway available at `http://localhost:8000`.

### Without Docker

```powershell
# Install dependencies (must use --all-packages to install workspace members)
uv sync --all-packages

# Terminal 1: Users Service (port 8001)
uv run python -m uvicorn services.users.app.main:app --port 8001 --reload

# Terminal 2: Products Service (port 8002)
uv run python -m uvicorn services.products.app.main:app --port 8002 --reload

# Terminal 3: Orders Service (port 8003)
uv run python -m uvicorn services.orders.app.main:app --port 8003 --reload

# Terminal 4: API Gateway (port 8000)
uv run python -m uvicorn gateway.app.main:app --port 8000 --reload
```

## API Usage

### 1. Register a User

```bash
curl -X POST http://localhost:8000/api/v1/users/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "username": "johndoe", "password": "securepass123"}'
```

```powershell
$body = @{email="user@example.com"; username="johndoe"; password="securepass123"} | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8000/api/v1/users/auth/register -Method Post -Body $body -ContentType "application/json"
```

### 2. Login

```bash
curl -X POST http://localhost:8000/api/v1/users/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "securepass123"}'
```

```powershell
$body = @{email="user@example.com"; password="securepass123"} | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8000/api/v1/users/auth/login -Method Post -Body $body -ContentType "application/json"
```

### 3. Create a Product

```bash
curl -X POST http://localhost:8000/api/v1/products/ \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"name": "Laptop", "price": 999.99, "stock": 10}'
```

```powershell
$headers = @{Authorization = "Bearer <token>"}
$body = @{name="Laptop"; price=999.99; stock=10} | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8000/api/v1/products/ -Method Post -Body $body -ContentType "application/json" -Headers $headers
```

### 4. Create an Order

```bash
curl -X POST http://localhost:8000/api/v1/orders/ \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"items": [{"product_id": "<product-id>", "quantity": 2}]}'
```

```powershell
$headers = @{Authorization = "Bearer <token>"}
$body = @{items = @(@{product_id="<product-id>"; quantity=2})} | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8000/api/v1/orders/ -Method Post -Body $body -ContentType "application/json" -Headers $headers
```

Creating an order reserves inventory in the Products service. For example, buying quantity `2` from a product with stock `10` leaves stock `8`.

### 5. Cancel an Order and Release Inventory

```powershell
$headers = @{Authorization = "Bearer <token>"}
$body = @{status="cancelled"} | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8000/api/v1/orders/<order-id> -Method Put -Body $body -ContentType "application/json" -Headers $headers
```

Cancelling an order executes the compensating transaction and releases the reserved stock back to the product.

### 6. Query the SAGA State for an Order

```powershell
$headers = @{Authorization = "Bearer <token>"}
Invoke-RestMethod -Uri http://localhost:8000/api/v1/orders/<order-id>/saga -Headers $headers
```

Typical statuses are `started`, `inventory_reserved`, `completed`, `compensated`, and `compensation_failed`.

### 7. List Products

```bash
curl http://localhost:8000/api/v1/products/ \
  -H "Authorization: Bearer <token>"
```

```powershell
Invoke-RestMethod -Uri http://localhost:8000/api/v1/products/ -Headers @{Authorization = "Bearer <token>"}
```

### 8. Get Order by ID

```bash
curl http://localhost:8000/api/v1/orders/{order_id} \
  -H "Authorization: Bearer <token>"
```

```powershell
Invoke-RestMethod -Uri http://localhost:8000/api/v1/orders/{order_id} -Headers @{Authorization = "Bearer <token>"}
```

### 9. Health Check

```bash
curl http://localhost:8000/health
```

```powershell
Invoke-RestMethod -Uri http://localhost:8000/health
```

## Project Structure

```
fastapigateway/
├── shared/                  # Shared library (config, db, security)
├── services/
│   ├── users/               # Users microservice
│   │   ├── app/
│   │   │   ├── auth/        # JWT logic, dependencies
│   │   │   ├── routers/     # API endpoints
│   │   │   ├── services/    # Business logic
│   │   │   ├── models.py    # SQLAlchemy models
│   │   │   ├── schemas.py   # Pydantic schemas
│   │   │   └── main.py      # FastAPI app
│   │   └── Dockerfile
│   ├── products/            # Products microservice
│   └── orders/              # Orders microservice
├── gateway/                 # API Gateway
│   ├── app/
│   │   ├── middleware/      # Auth, rate limit, logging
│   │   ├── routers/         # Proxy, health
│   │   ├── services/        # Service client
│   │   └── main.py
│   └── Dockerfile
├── docker-compose.yml
├── AGENTS.md                # AI agent instructions
├── PLAN.md                  # Implementation plan
└── README.md
```

## Security

- **JWT with RS256**: Asymmetric keys for secure token signing
- **Access/Refresh Tokens**: Short-lived access (15min) + long-lived refresh (7 days)
- **Password Hashing**: bcrypt via passlib
- **Rate Limiting**: 60 requests/minute per IP at gateway level
- **Input Validation**: All inputs validated via Pydantic schemas
- **SQL Injection Prevention**: Parameterized queries via SQLAlchemy ORM
- **CORS**: Configurable allowed origins

## Scalability

- **Stateless Services**: Each service can be horizontally scaled
- **Database Per Service**: Independent data stores prevent contention
- **Gateway as Entry Point**: Centralized traffic management
- **Service Isolation**: Circuit breaker pattern prevents cascade failures
- **Eventual Consistency**: Cross-service changes are coordinated with SAGA state and compensating actions, not a distributed database transaction
- **Monorepo but Deployable Separately**: Each service has its own Dockerfile

## Testing

Run the end-to-end test through the gateway with PowerShell:

```powershell
uv sync --all-packages
uv run python test_integration.py
```

The integration test starts all four services on ports `8150` to `8153`, creates an order, verifies inventory reservation, cancels the order, verifies inventory compensation, and checks the SAGA audit state.

### 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

## 👨‍💻 Author / Autor

**Diego Ivan Perea Montealegre**

- GitHub: [@diegoperea20](https://github.com/diegoperea20)

---

Created by [Diego Ivan Perea Montealegre](https://github.com/diegoperea20)
