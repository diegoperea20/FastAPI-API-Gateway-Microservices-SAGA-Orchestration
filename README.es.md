# API Gateway con FastAPI + Microservicios SAGA Orquestación

Una arquitectura de microservicios lista para producción construida con **FastAPI**, **SQLAlchemy**, **autenticación JWT** y un **API Gateway**. Este proyecto demuestra un enfoque escalable, seguro y bien estructurado para construir microservicios en Python.

## Arquitectura

```
Cliente (HTTP) → API Gateway (Puerto 8000) → Servicios
                    │
                    ├── Auth (Validación JWT)
                    ├── Rate Limiting (Límite de peticiones)
                    ├── Enrutamiento de solicitudes
                    └── Agregación de respuestas
```

### Servicios

| Servicio | Puerto | Descripción | Base de Datos |
|----------|--------|-------------|---------------|
| API Gateway | 8000 | Punto de entrada: auth, rate limiting, proxy | Ninguna |
| Usuarios | 8001 | Gestión de usuarios, autenticación JWT | SQLite |
| Productos | 8002 | Catálogo de productos e inventario | SQLite |
| Órdenes | 8003 | Gestión de órdenes (enlaza usuarios y productos) | SQLite |

### Patrón de Comunicación

1. El cliente envía la solicitud al API Gateway (`localhost:8000`)
2. El Gateway valida el token JWT (excepto rutas públicas)
3. El Gateway aplica rate limiting
4. El Gateway redirige la solicitud al servicio apropiado con el header `X-User-Id`
5. El servicio procesa la solicitud y devuelve la respuesta a través del gateway

### Patrón SAGA y Transacciones Compensatorias

La creación de órdenes ahora usa una **SAGA orquestada**. El servicio `orders` actúa como orquestador porque es quien conoce el flujo de negocio:

1. `orders` crea un `saga_id` y guarda una fila en `saga_transactions`.
2. `orders` valida los productos consultando `products`.
3. `orders` solicita a `products` reservar inventario con `POST /inventory/reservations`.
4. `products` descuenta stock en su propia transacción local y guarda `inventory_reservations`.
5. `orders` guarda la orden y sus items en su propia transacción local.
6. Si guardar la orden falla después de reservar inventario, `orders` compensa llamando `POST /inventory/reservations/{saga_id}/release`.
7. Si una orden ya creada se cancela, `orders` también libera el inventario reservado como compensación de negocio.

Aquí se usa orquestación en vez de coreografía porque el flujo es pequeño, auditable y centrado en la creación de órdenes. Coreografía encajaría mejor si los servicios hablaran por eventos y ningún servicio coordinara todo el proceso.

## Características

- **Patrón API Gateway**: Punto de entrada único con auth centralizado, rate limiting y logging
- **Autenticación JWT**: Tokens asimétricos RS256 con flujo access/refresh
- **Rate Limiting**: Algoritmo token bucket para prevenir abusos
- **SAGA Orquestada**: Orders reserva inventario y ejecuta compensaciones cuando falla un paso posterior
- **Aislamiento de Microservicios**: Cada servicio tiene su propia base de datos y puede escalar independientemente
- **Validación Pydantic**: Validación type-safe de solicitudes/respuestas
- **SQLAlchemy ORM**: Modelos agnósticos a la base de datos con soporte para migraciones
- **Soporte Docker**: Orquestación completa con Docker Compose
- **Estructura Monorepo**: Código compartido via paquetes workspace

## Requisitos

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) (gestor de paquetes Python rápido)
- Docker (opcional, para despliegue containerizado)

## Inicio Rápido

### Con Docker

```bash
docker compose up --build
```

Todos los servicios inician en sus respectivos puertos. Gateway disponible en `http://localhost:8000`.

### Sin Docker

```powershell
# Instalar dependencias (usar --all-packages para instalar miembros del workspace)
uv sync --all-packages

# Terminal 1: Servicio de Usuarios (puerto 8001)
uv run python -m uvicorn services.users.app.main:app --port 8001 --reload

# Terminal 2: Servicio de Productos (puerto 8002)
uv run python -m uvicorn services.products.app.main:app --port 8002 --reload

# Terminal 3: Servicio de Órdenes (puerto 8003)
uv run python -m uvicorn services.orders.app.main:app --port 8003 --reload

# Terminal 4: API Gateway (puerto 8000)
uv run python -m uvicorn gateway.app.main:app --port 8000 --reload
```

## Uso de la API

### 1. Registrar un Usuario

```bash
curl -X POST http://localhost:8000/api/v1/users/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "username": "johndoe", "password": "securepass123"}'
```

```powershell
$body = @{email="user@example.com"; username="johndoe"; password="securepass123"} | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8000/api/v1/users/auth/register -Method Post -Body $body -ContentType "application/json"
```

### 2. Iniciar Sesión

```bash
curl -X POST http://localhost:8000/api/v1/users/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "securepass123"}'
```

```powershell
$body = @{email="user@example.com"; password="securepass123"} | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8000/api/v1/users/auth/login -Method Post -Body $body -ContentType "application/json"
```

### 3. Crear un Producto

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

### 4. Crear una Orden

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

Crear una orden reserva inventario en Products. Por ejemplo, comprar cantidad `2` de un producto con stock `10` deja el stock en `8`.

### 5. Cancelar una Orden y Liberar Inventario

```powershell
$headers = @{Authorization = "Bearer <token>"}
$body = @{status="cancelled"} | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8000/api/v1/orders/<order-id> -Method Put -Body $body -ContentType "application/json" -Headers $headers
```

Cancelar una orden ejecuta la transacción compensatoria y devuelve el stock reservado al producto.

### 6. Consultar el Estado de la SAGA de una Orden

```powershell
$headers = @{Authorization = "Bearer <token>"}
Invoke-RestMethod -Uri http://localhost:8000/api/v1/orders/<order-id>/saga -Headers $headers
```

Estados comunes: `started`, `inventory_reserved`, `completed`, `compensated` y `compensation_failed`.

### 7. Listar Productos

```bash
curl http://localhost:8000/api/v1/products/ \
  -H "Authorization: Bearer <token>"
```

```powershell
Invoke-RestMethod -Uri http://localhost:8000/api/v1/products/ -Headers @{Authorization = "Bearer <token>"}
```

### 8. Obtener Orden por ID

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

## Estructura del Proyecto

```
fastapigateway/
├── shared/                  # Librería compartida (config, db, security)
├── services/
│   ├── users/               # Microservicio de usuarios
│   │   ├── app/
│   │   │   ├── auth/        # Lógica JWT, dependencias
│   │   │   ├── routers/     # Endpoints de la API
│   │   │   ├── services/    # Lógica de negocio
│   │   │   ├── models.py    # Modelos SQLAlchemy
│   │   │   ├── schemas.py   # Esquemas Pydantic
│   │   │   └── main.py      # App FastAPI
│   │   └── Dockerfile
│   ├── products/            # Microservicio de productos
│   └── orders/              # Microservicio de órdenes
├── gateway/                 # API Gateway
│   ├── app/
│   │   ├── middleware/      # Auth, rate limit, logging
│   │   ├── routers/         # Proxy, health
│   │   ├── services/        # Cliente de servicios
│   │   └── main.py
│   └── Dockerfile
├── docker-compose.yml
├── AGENTS.md                # Instrucciones para agentes IA
├── PLAN.md                  # Plan de implementación
└── README.md
```

## Seguridad

- **JWT con RS256**: Claves asimétricas para firma segura de tokens
- **Tokens Access/Refresh**: Access de corta duración (15min) + Refresh de larga duración (7 días)
- **Hashing de Contraseñas**: bcrypt via passlib
- **Rate Limiting**: 60 peticiones/minuto por IP a nivel de gateway
- **Validación de Entradas**: Todas las entradas validadas via esquemas Pydantic
- **Prevención SQL Injection**: Consultas parametrizadas via SQLAlchemy ORM
- **CORS**: Orígenes permitidos configurables

## Escalabilidad

- **Servicios Stateless**: Cada servicio puede escalar horizontalmente
- **Base de Datos por Servicio**: Almacenes de datos independientes previenen contención
- **Gateway como Punto de Entrada**: Gestión centralizada del tráfico
- **Aislamiento de Servicios**: Patrón circuit breaker previene fallos en cascada
- **Consistencia Eventual**: Los cambios entre servicios se coordinan con estado de SAGA y acciones compensatorias, no con una transacción distribuida de base de datos
- **Monorepo pero Desplegable por Separado**: Cada servicio tiene su propio Dockerfile

## Pruebas

Ejecutar el test end-to-end a través del gateway con PowerShell:

```powershell
uv sync --all-packages
uv run python test_integration.py
```

El test de integración levanta los cuatro servicios en los puertos `8150` a `8153`, crea una orden, verifica reserva de inventario, cancela la orden, verifica compensación de inventario y consulta el estado auditado de la SAGA.

### 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

## 👨‍💻 Author / Autor

**Diego Ivan Perea Montealegre**

- GitHub: [@diegoperea20](https://github.com/diegoperea20)

---

Created by [Diego Ivan Perea Montealegre](https://github.com/diegoperea20)
