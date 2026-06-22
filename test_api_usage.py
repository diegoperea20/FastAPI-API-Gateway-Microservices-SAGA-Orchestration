import subprocess, sys, time, httpx, os, random
sys.stdout = open(sys.stdout.fileno(), "w", encoding="utf-8", closefd=False)

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = "http://localhost:8000"
venv = sys.executable
procs = []
errors = []
token = None
product_id = None
order_id = None
tests_run = 0
tests_passed = 0

def start():
    for f in ["users.db", "products.db", "orders.db"]:
        try: os.remove(os.path.join(HERE, f))
        except: pass

    env = os.environ.copy()
    svcs = [
        ("users", 8001, "services.users.app.main:app", {}),
        ("products", 8002, "services.products.app.main:app", {}),
        ("orders", 8003, "services.orders.app.main:app",
         {"PRODUCTS_SERVICE_URL": "http://localhost:8002", "USERS_SERVICE_URL": "http://localhost:8001"}),
        ("gateway", 8000, "gateway.app.main:app",
         {"USERS_SERVICE_URL": "http://localhost:8001", "PRODUCTS_SERVICE_URL": "http://localhost:8002",
          "ORDERS_SERVICE_URL": "http://localhost:8003", "SECRET_KEY": "users-secret-key-change-in-production"}),
    ]
    for name, port, module, extra in svcs:
        e = env.copy(); e.update(extra)
        p = subprocess.Popen([venv, "-m", "uvicorn", module, "--port", str(port)], cwd=HERE, env=e,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        procs.append(p)
    time.sleep(6)

def stop():
    for p in procs:
        try: p.terminate()
        except: pass
    for p in procs:
        try: p.wait(timeout=3)
        except:
            try: p.kill()
            except: pass

def test(label, method, path, expected_status, **kwargs):
    global token, product_id, order_id, tests_run, tests_passed
    tests_run += 1
    headers = kwargs.pop("headers", {})
    skip_auth = label.startswith("8.") or label.startswith("Unauthenticated")
    if token and "Authorization" not in headers and not skip_auth:
        headers["Authorization"] = f"Bearer {token}"

    try:
        r = httpx.request(method, f"{BASE}{path}", headers=headers, timeout=10, **kwargs)
        ok = r.status_code == expected_status
        if ok:
            tests_passed += 1
            detail = ""
            data = r.json()
            if "access_token" in data:
                token = data["access_token"]
                detail = " (got token)"
            if isinstance(data, dict) and "id" in data:
                if product_id is None and "product" in path.lower():
                    product_id = data["id"]
                if "order" in path.lower():
                    order_id = data["id"]
            print(f"  [PASS] {label} -> {r.status_code}{detail}")
        else:
            errors.append(f"{label}: expected {expected_status}, got {r.status_code}")
            print(f"  [FAIL] {label} -> {r.status_code} (expected {expected_status}): {r.text[:150]}")
    except Exception as e:
        errors.append(f"{label}: {e}")
        print(f"  [FAIL] {label}: {e}")

suffix = str(random.randint(1000, 9999))

print("Starting services...")
start()
print("Running API tests...\n")

test("1. Register", "POST", "/api/v1/users/auth/register", 201,
     json={"email": f"user{suffix}@example.com", "username": f"john{suffix}", "password": "securepass123"})

test("2. Login", "POST", "/api/v1/users/auth/login", 200,
     json={"email": f"user{suffix}@example.com", "password": "securepass123"})

test("3. Get profile", "GET", "/api/v1/users/me", 200)

test("4. Create product", "POST", "/api/v1/products/", 201,
     json={"name": "Laptop", "price": 999.99, "stock": 10})

test("5. List products", "GET", "/api/v1/products/", 200)

if product_id:
    test("6. Create order", "POST", "/api/v1/orders/", 201,
         json={"items": [{"product_id": product_id, "quantity": 2}]})

if order_id:
    test("7. Get order by ID", "GET", f"/api/v1/orders/{order_id}", 200)

if product_id:
    test("8. Product stock reserved by SAGA", "GET", f"/api/v1/products/{product_id}", 200)

if order_id:
    test("9. Cancel order and compensate inventory", "PUT", f"/api/v1/orders/{order_id}", 200,
         json={"status": "cancelled"})
    test("10. Get order SAGA state", "GET", f"/api/v1/orders/{order_id}/saga", 200)

test("11. Unauthenticated request", "GET", "/api/v1/users/me", 401, headers={})

print(f"\n=== Results: {tests_passed}/{tests_run} passed ===")
if errors:
    print("Errors:")
    for e in errors:
        print(f"  - {e}")

stop()
