# Explicacion del proyecto FastAPI API Gateway + Microservicios

Este proyecto es una arquitectura de microservicios construida con FastAPI. La idea principal es que el cliente no hable directamente con cada servicio interno, sino que todas las peticiones externas entren por un unico punto: el API Gateway.

El API Gateway recibe las peticiones, aplica reglas comunes como autenticacion, rate limiting y logging, y despues reenvia la solicitud al microservicio correcto.

## Vista general

El monorepo contiene cuatro aplicaciones FastAPI:

| Componente | Puerto | Responsabilidad |
|---|---:|---|
| API Gateway | 8000 | Entrada principal, autenticacion JWT, limite de peticiones y proxy |
| Users Service | 8001 | Registro, login, tokens JWT y gestion de usuarios |
| Products Service | 8002 | Catalogo de productos, precios, stock y categorias |
| Orders Service | 8003 | Creacion y consulta de ordenes |

Diagrama general:

```mermaid
flowchart LR
    Client[Cliente / Frontend / Postman] --> Gateway[API Gateway<br/>Puerto 8000]

    Gateway --> Users[Users Service<br/>Puerto 8001]
    Gateway --> Products[Products Service<br/>Puerto 8002]
    Gateway --> Orders[Orders Service<br/>Puerto 8003]

    Users --> UsersDB[(users.db)]
    Products --> ProductsDB[(products.db)]
    Orders --> OrdersDB[(orders.db)]
    Orders --> Products
```

El detalle importante es que el cliente usa rutas del gateway como estas:

```text
POST http://localhost:8000/api/v1/users/auth/login
GET  http://localhost:8000/api/v1/products/
POST http://localhost:8000/api/v1/orders/
```

Internamente, el gateway transforma esas rutas y las envia al servicio correspondiente:

```text
/api/v1/users/auth/login  -> http://localhost:8001/auth/login
/api/v1/products/         -> http://localhost:8002/
/api/v1/orders/           -> http://localhost:8003/
```

## Estructura del proyecto

```text
fastapigateway/
├── gateway/
│   └── app/
│       ├── main.py
│       ├── config.py
│       ├── middleware/
│       │   ├── auth.py
│       │   ├── logging.py
│       │   └── rate_limit.py
│       ├── routers/
│       │   ├── health.py
│       │   └── proxy.py
│       └── services/
│           └── service_client.py
├── services/
│   ├── users/
│   ├── products/
│   └── orders/
├── shared/
│   └── src/shared/
│       ├── config/
│       ├── database/
│       ├── exceptions/
│       ├── schemas/
│       └── security/
├── docker-compose.yml
├── pyproject.toml
└── README.md
```

La carpeta `shared/` contiene codigo reutilizable, por ejemplo:

| Carpeta | Uso |
|---|---|
| `shared/security/` | Creacion y validacion de JWT, hashing de passwords |
| `shared/exceptions/` | Excepciones comunes como `NotFoundError` o `UnauthorizedError` |
| `shared/schemas/` | Schemas base de Pydantic |
| `shared/config/` | Configuracion base con variables de entorno |
| `shared/database/` | Utilidades comunes de base de datos |

## Como funciona el API Gateway

El gateway esta definido principalmente en estos archivos:

| Archivo | Funcion |
|---|---|
| `gateway/app/main.py` | Crea la app FastAPI, registra middlewares y routers |
| `gateway/app/config.py` | Define URLs de servicios y configuracion |
| `gateway/app/middleware/auth.py` | Valida el token JWT en rutas protegidas |
| `gateway/app/middleware/rate_limit.py` | Limita peticiones por IP |
| `gateway/app/middleware/logging.py` | Registra metodo, ruta, estado y tiempo |
| `gateway/app/routers/proxy.py` | Captura rutas `/api/v1/{service}/{path}` |
| `gateway/app/services/service_client.py` | Reenvia la peticion al servicio interno usando `httpx` |

Flujo interno del gateway:

```mermaid
sequenceDiagram
    participant C as Cliente
    participant G as API Gateway
    participant RL as RateLimitMiddleware
    participant A as AuthMiddleware
    participant P as Proxy Router
    participant S as Microservicio

    C->>G: Request /api/v1/products/
    G->>RL: Verifica limite por IP
    RL->>A: Continua si no excede el limite
    A->>A: Valida Authorization: Bearer token
    A->>P: Guarda user_id y user_email en request.state
    P->>S: Reenvia request con X-User-Id y X-User-Email
    S-->>P: Respuesta JSON
    P-->>G: Respuesta original del servicio
    G-->>C: Respuesta final
```

## Enrutamiento dinamico

El gateway usa un router generico con prefijo `/api/v1`:

```python
@router.get("/{service_name}/{path:path}")
@router.post("/{service_name}/{path:path}")
@router.put("/{service_name}/{path:path}")
@router.patch("/{service_name}/{path:path}")
@router.delete("/{service_name}/{path:path}")
async def proxy(service_name: str, path: str, request: Request):
    client = get_service_client(service_name)
    return await client.forward(request.method, f"/{path}", request)
```

Esto significa que el primer segmento despues de `/api/v1/` decide el microservicio:

| Ruta en gateway | Servicio elegido | Ruta enviada internamente |
|---|---|---|
| `/api/v1/users/auth/login` | `users` | `/auth/login` |
| `/api/v1/users/me` | `users` | `/me` |
| `/api/v1/products/` | `products` | `/` |
| `/api/v1/products/{id}` | `products` | `/{id}` |
| `/api/v1/orders/` | `orders` | `/` |
| `/api/v1/orders/{id}` | `orders` | `/{id}` |

El mapa de servicios esta en `gateway/app/config.py`:

```python
SERVICE_MAP = {
    "users": settings.users_service_url,
    "products": settings.products_service_url,
    "orders": settings.orders_service_url,
}
```

En local apunta a:

```text
users    -> http://localhost:8001
products -> http://localhost:8002
orders   -> http://localhost:8003
```

En Docker, las URLs se cambian por nombres de servicios internos:

```text
users    -> http://users-service:8001
products -> http://products-service:8002
orders   -> http://orders-service:8003
```

## Autenticacion

El servicio de usuarios es el encargado de registrar usuarios, autenticar credenciales y emitir tokens JWT.

Rutas publicas:

| Metodo | Ruta |
|---|---|
| `POST` | `/api/v1/users/auth/register` |
| `POST` | `/api/v1/users/auth/login` |
| `POST` | `/api/v1/users/auth/refresh` |
| `GET` | `/health` |
| `GET` | `/` |

Todas las demas rutas deben enviar:

```http
Authorization: Bearer <access_token>
```

Flujo de login:

```mermaid
sequenceDiagram
    participant C as Cliente
    participant G as API Gateway
    participant U as Users Service
    participant DB as users.db

    C->>G: POST /api/v1/users/auth/login
    G->>G: Detecta ruta publica
    G->>U: POST /auth/login
    U->>DB: Busca usuario por email
    DB-->>U: Usuario
    U->>U: Verifica password
    U->>U: Crea access_token y refresh_token
    U-->>G: Tokens JWT
    G-->>C: Tokens JWT
```

Flujo de una ruta protegida:

```mermaid
sequenceDiagram
    participant C as Cliente
    participant G as API Gateway
    participant S as Servicio interno

    C->>G: GET /api/v1/orders/ + Bearer token
    G->>G: Decodifica JWT con SECRET_KEY
    G->>G: Extrae sub y email
    G->>S: GET / con X-User-Id y X-User-Email
    S->>S: Usa X-User-Id como usuario autenticado
    S-->>G: Ordenes del usuario
    G-->>C: Ordenes del usuario
```

### Punto importante sobre `SECRET_KEY`

El `Users Service` firma los tokens JWT. El `API Gateway` valida esos tokens. Por eso ambos deben usar el mismo `SECRET_KEY` para que la autenticacion funcione.

Si Users firma con una clave y Gateway intenta validar con otra, el gateway respondera:

```json
{
  "detail": "Invalid or expired token"
}
```

## Headers internos

Despues de validar el JWT, el gateway agrega headers internos antes de reenviar la solicitud:

```http
X-User-Id: <id-del-usuario>
X-User-Email: <email-del-usuario>
```

Los microservicios confian en esos headers porque, segun la arquitectura, solo el gateway deberia estar expuesto hacia los clientes externos.

Ejemplo en `Products Service` y `Orders Service`:

```python
def _get_user_id(x_user_id: str = Header(...)) -> str:
    if not x_user_id:
        raise UnauthorizedError("Missing user ID")
    return x_user_id
```

## Rate limiting

El gateway tiene un middleware que limita la cantidad de peticiones por IP. Por defecto permite 60 peticiones por minuto.

```mermaid
flowchart TD
    A[Request entrante] --> B{Es /health?}
    B -- Si --> F[Continuar]
    B -- No --> C[Obtener IP del cliente]
    C --> D[Eliminar requests viejos de la ventana de 60s]
    D --> E{Supero el limite?}
    E -- Si --> G[Responder 429 Rate limit exceeded]
    E -- No --> H[Guardar timestamp y continuar]
```

Respuesta cuando se supera el limite:

```json
{
  "detail": "Rate limit exceeded. Try again later."
}
```

## Servicios del dominio

### Users Service

Responsabilidades:

| Funcion | Descripcion |
|---|---|
| Registro | Crea usuario y guarda password hasheado |
| Login | Valida email/password y devuelve tokens |
| Refresh | Recibe refresh token y emite nuevos tokens |
| Perfil | Permite consultar y actualizar `/me` |
| Admin | Lista, consulta, actualiza y desactiva usuarios |

Endpoints principales a traves del gateway:

```text
POST /api/v1/users/auth/register
POST /api/v1/users/auth/login
POST /api/v1/users/auth/refresh
GET  /api/v1/users/me
PUT  /api/v1/users/me
GET  /api/v1/users/
GET  /api/v1/users/{user_id}
PUT  /api/v1/users/{user_id}
DELETE /api/v1/users/{user_id}
```

### Products Service

Responsabilidades:

| Funcion | Descripcion |
|---|---|
| Crear productos | Requiere `X-User-Id`, agregado por gateway |
| Listar productos | Permite paginacion y filtro por categoria |
| Consultar producto | Busca producto activo por ID |
| Actualizar producto | Cambia nombre, descripcion, precio, stock, categoria o estado |
| Eliminar producto | Hace borrado logico con `is_active = False` |

Endpoints principales:

```text
POST   /api/v1/products/
GET    /api/v1/products/
GET    /api/v1/products/{product_id}
PUT    /api/v1/products/{product_id}
DELETE /api/v1/products/{product_id}
```

### Orders Service

Responsabilidades:

| Funcion | Descripcion |
|---|---|
| Crear orden | Usa `X-User-Id` para asociar la orden al usuario |
| Validar productos | Consulta Products Service para obtener nombre y precio |
| Calcular total | Multiplica precio por cantidad y suma subtotales |
| Listar ordenes | Devuelve ordenes del usuario autenticado |
| Consultar orden | Verifica que la orden pertenezca al usuario |
| Actualizar orden | Permite cambiar estado o direccion |
| Orquestar SAGA | Reserva inventario, crea orden y ejecuta compensaciones si un paso posterior falla |

Endpoints principales:

```text
POST /api/v1/orders/
GET  /api/v1/orders/
GET  /api/v1/orders/all
GET  /api/v1/orders/{order_id}
GET  /api/v1/orders/{order_id}/saga
GET  /api/v1/orders/sagas/{saga_id}
PUT  /api/v1/orders/{order_id}
```

## Patron SAGA aplicado

En un monolito, una transaccion de base de datos puede envolver todo el proceso: si un paso falla, la base de datos hace `ROLLBACK`. En microservicios cada servicio tiene su propia base de datos, asi que `orders.db` no puede hacer rollback automatico de un cambio ya confirmado en `products.db`.

Por eso este proyecto usa una SAGA orquestada:

| Paso | Servicio | Transaccion local | Compensacion |
|---|---|---|---|
| Crear SAGA | Orders | Guarda `saga_transactions` con `started` | Marcar fallo si no puede avanzar |
| Reservar inventario | Products | Descuenta stock y guarda `inventory_reservations` | Liberar reserva y devolver stock |
| Crear orden | Orders | Guarda `orders` y `order_items` | Si falla, pedir a Products liberar la reserva |
| Cancelar orden | Orders + Products | Cambia orden a `cancelled` | Libera inventario reservado |

Se eligio **orquestacion** porque `orders` es el servicio que conoce el proceso completo de compra. En una **coreografia**, cada servicio publicaria eventos como `OrderCreated`, `InventoryReserved` o `InventoryRejected`, y otros servicios reaccionarian sin un coordinador central. Esa opcion escala bien para flujos grandes con mensajeria, pero aqui la orquestacion HTTP mantiene el ejemplo mas claro y auditable.

Tablas nuevas:

| Tabla | Servicio | Uso |
|---|---|---|
| `saga_transactions` | Orders | Guarda `saga_id`, `order_id`, estado actual, pasos completados y errores de compensacion |
| `inventory_reservations` | Products | Guarda reservas por `saga_id` y `product_id`; evita descontar dos veces la misma SAGA |

Estados comunes de una SAGA:

```text
started -> inventory_reserved -> completed
completed -> compensated
completed -> compensation_failed
```

Flujo actual de creacion de orden con SAGA:

```mermaid
sequenceDiagram
    participant C as Cliente
    participant G as API Gateway
    participant O as Orders Service
    participant P as Products Service
    participant ODB as orders.db
    participant PDB as products.db

    C->>G: POST /api/v1/orders/
    G->>G: Valida JWT
    G->>O: POST / con X-User-Id
    O->>ODB: Crea saga_transactions(started)
    O->>P: GET /{product_id}
    P-->>O: Datos del producto
    O->>O: Calcula subtotal y total
    O->>P: POST /inventory/reservations
    P->>PDB: Descuenta stock y guarda reserva
    P-->>O: Inventario reservado
    O->>ODB: Guarda orden e items
    O->>ODB: Marca SAGA completed
    O-->>G: Orden creada
    G-->>C: Orden creada
```

Si `orders` no puede guardar la orden despues de reservar inventario, ejecuta esta compensacion:

```mermaid
sequenceDiagram
    participant O as Orders Service
    participant P as Products Service
    participant ODB as orders.db
    participant PDB as products.db

    O->>P: POST /inventory/reservations/{saga_id}/release
    P->>PDB: Devuelve stock y marca reserva released
    P-->>O: Reserva liberada
    O->>ODB: Marca SAGA compensated
```

Tambien se puede consultar el estado auditado:

```powershell
$headers = @{Authorization = "Bearer <token>"}
Invoke-RestMethod -Uri http://localhost:8000/api/v1/orders/<order-id>/saga -Headers $headers
```

## Ejemplos de uso

### 1. Registrar usuario

```powershell
curl -X POST http://localhost:8000/api/v1/users/auth/register `
  -H "Content-Type: application/json" `
  -d '{
    "email": "ana@example.com",
    "username": "ana123",
    "password": "password123",
    "full_name": "Ana Perez"
  }'
```

Respuesta esperada:

```json
{
  "access_token": "...",
  "refresh_token": "...",
  "token_type": "bearer"
}
```

### 2. Iniciar sesion

```powershell
curl -X POST http://localhost:8000/api/v1/users/auth/login `
  -H "Content-Type: application/json" `
  -d '{
    "email": "ana@example.com",
    "password": "password123"
  }'
```

### 3. Crear producto

```powershell
curl -X POST http://localhost:8000/api/v1/products/ `
  -H "Authorization: Bearer <access_token>" `
  -H "Content-Type: application/json" `
  -d '{
    "name": "Teclado mecanico",
    "description": "Teclado compacto",
    "price": 89.99,
    "stock": 15,
    "category": "tecnologia"
  }'
```

### 4. Listar productos

```powershell
curl http://localhost:8000/api/v1/products/ `
  -H "Authorization: Bearer <access_token>"
```

Con filtro:

```powershell
curl "http://localhost:8000/api/v1/products/?category=tecnologia&limit=10" `
  -H "Authorization: Bearer <access_token>"
```

### 5. Crear orden

```powershell
curl -X POST http://localhost:8000/api/v1/orders/ `
  -H "Authorization: Bearer <access_token>" `
  -H "Content-Type: application/json" `
  -d '{
    "items": [
      {
        "product_id": "<product_id>",
        "quantity": 2
      }
    ],
    "shipping_address": "Calle 123, Bogota"
  }'
```

Respuesta esperada:

```json
{
  "id": "...",
  "user_id": "...",
  "status": "pending",
  "total_amount": 179.98,
  "shipping_address": "Calle 123, Bogota",
  "items": [
    {
      "id": "...",
      "product_id": "...",
      "product_name": "Teclado mecanico",
      "quantity": 2,
      "unit_price": 89.99,
      "subtotal": 179.98
    }
  ],
  "created_at": "...",
  "updated_at": "..."
}
```

## Como correr el proyecto

Instalar dependencias:

```powershell
uv sync --all-packages
```

Ejecutar servicios en terminales separadas:

```powershell
uv run python -m uvicorn services.users.app.main:app --port 8001 --reload
uv run python -m uvicorn services.products.app.main:app --port 8002 --reload
uv run python -m uvicorn services.orders.app.main:app --port 8003 --reload
uv run python -m uvicorn gateway.app.main:app --port 8000 --reload
```

O con Docker:

```powershell
docker compose up --build
```

Verificar gateway:

```powershell
curl http://localhost:8000/health
```

Respuesta:

```json
{
  "service": "API Gateway",
  "status": "healthy",
  "services": ["users", "products", "orders"]
}
```

## Ciclo completo de una compra

```mermaid
flowchart TD
    A[Cliente se registra o inicia sesion] --> B[Users Service devuelve JWT]
    B --> C[Cliente guarda access_token]
    C --> D[Cliente crea producto o lista productos]
    D --> E[Gateway valida JWT]
    E --> F[Products Service responde productos]
    F --> G[Cliente crea orden con product_id]
    G --> H[Gateway valida JWT y agrega X-User-Id]
    H --> I[Orders Service valida producto en Products Service]
    I --> J[Orders Service calcula total]
    J --> K[Orders Service guarda orden]
    K --> L[Cliente recibe orden creada]
```

## Como agregar un nuevo endpoint

Patron recomendado:

1. Crear o actualizar el schema de Pydantic en `schemas.py`.
2. Implementar la logica de negocio en `services/{nombre}_service.py`.
3. Registrar la ruta en `routers/{nombre}.py`.
4. Si la ruta requiere usuario autenticado, depender de `X-User-Id` o de las dependencias de autenticacion del servicio.
5. Probar la ruta entrando por el gateway, no directamente por el servicio.

Ejemplo conceptual para Products:

```text
services/products/app/schemas.py
services/products/app/services/product_service.py
services/products/app/routers/products.py
```

La ruta nueva quedaria disponible automaticamente a traves del gateway si pertenece a un servicio existente:

```text
GET /api/v1/products/nueva-ruta
```

## Como agregar un nuevo microservicio

Pasos principales:

1. Crear `services/{nuevo}/` con una estructura similar a `users`, `products` u `orders`.
2. Agregar la URL en `gateway/app/config.py`.
3. Agregar el servicio al `SERVICE_MAP`.
4. Agregar el servicio a `docker-compose.yml`.
5. Agregar el paquete al workspace si aplica.
6. Probar usando una ruta tipo `/api/v1/{nuevo}/...`.

Ejemplo de `SERVICE_MAP`:

```python
SERVICE_MAP = {
    "users": settings.users_service_url,
    "products": settings.products_service_url,
    "orders": settings.orders_service_url,
    "payments": settings.payments_service_url,
}
```

Entonces el gateway podria enrutar:

```text
/api/v1/payments/checkout -> http://payments-service:8004/checkout
```

## Resumen

Este proyecto separa responsabilidades en microservicios:

| Capa | Responsabilidad |
|---|---|
| Cliente | Consume solamente el gateway |
| API Gateway | Seguridad, rate limit, logging y proxy |
| Users | Identidad, autenticacion y tokens |
| Products | Catalogo e inventario |
| Orders | Ordenes y calculo de compras |
| Shared | Codigo comun reutilizable |

La ventaja del API Gateway es que centraliza preocupaciones comunes. En lugar de repetir autenticacion, limites y enrutamiento en cada servicio, el gateway actua como una puerta principal que protege y organiza el trafico hacia los microservicios internos.
