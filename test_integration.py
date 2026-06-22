import subprocess
import sys
import time
import httpx
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))

SERVICES = [
    ("users", 8151, "services.users.app.main:app", {}),
    ("products", 8152, "services.products.app.main:app", {}),
    ("orders", 8153, "services.orders.app.main:app",
     {"PRODUCTS_SERVICE_URL": "http://localhost:8152", "USERS_SERVICE_URL": "http://localhost:8151"}),
    ("gateway", 8150, "gateway.app.main:app",
     {"USERS_SERVICE_URL": "http://localhost:8151",
      "PRODUCTS_SERVICE_URL": "http://localhost:8152",
      "ORDERS_SERVICE_URL": "http://localhost:8153",
      "SECRET_KEY": "users-secret-key-change-in-production"}),
]

processes = []


def start_services():
    base_env = os.environ.copy()
    for name, port, module, extra_env in SERVICES:
        env = base_env.copy()
        env.update(extra_env)
        p = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", module, "--port", str(port)],
            cwd=HERE,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        processes.append(p)
        print(f"Started {name} on port {port} (PID {p.pid})")
    time.sleep(6)


def stop_services():
    for p in processes:
        try:
            p.terminate()
        except Exception:
            pass
    for p in processes:
        try:
            p.wait(timeout=3)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass


def test():
    base = "http://localhost:8150"
    suffix = str(random.randint(10000, 99999))
    email = f"e2e{suffix}@test.com"
    username = f"user{suffix}"
    errors = []

    # 1. Health
    r = httpx.get(f"{base}/health", timeout=5)
    assert r.status_code == 200, f"Health: {r.status_code}"
    print("[1/11] Health check")

    # 2. Register
    r = httpx.post(
        f"{base}/api/v1/users/auth/register",
        json={"email": email, "username": username, "password": "TestPass123!", "full_name": "E2E User"},
        timeout=10,
    )
    assert r.status_code == 201, f"Register: {r.status_code} {r.text[:100]}"
    token = r.json()["access_token"]
    print("[2/11] User registration")

    # 3. Login
    headers = {"Authorization": f"Bearer {token}"}
    r = httpx.post(
        f"{base}/api/v1/users/auth/login",
        json={"email": email, "password": "TestPass123!"},
        timeout=5,
    )
    assert r.status_code == 200, f"Login: {r.status_code}"
    print("[3/11] User login")

    # 4. Get profile
    r = httpx.get(        f"{base}/api/v1/users/me", headers=headers, timeout=5)
    assert r.status_code == 200, f"Profile: {r.status_code}"
    assert r.json()["email"] == email
    print("[4/11] Get profile")

    # 5. Create product
    r = httpx.post(
        f"{base}/api/v1/products/",
        json={"name": f"Laptop{suffix}", "price": 999.99, "stock": 10, "category": "electronics"},
        headers=headers,
        timeout=5,
    )
    assert r.status_code == 201, f"Product: {r.status_code} {r.text[:100]}"
    product_id = r.json()["id"]
    print("[5/11] Create product")

    # 6. Create order
    r = httpx.post(
        f"{base}/api/v1/orders/",
        json={"items": [{"product_id": product_id, "quantity": 2}], "shipping_address": "123 Test St"},
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 201, f"Order: {r.status_code} {r.text[:200]}"
    order = r.json()
    assert order["status"] == "pending"
    assert order["items"][0]["product_name"] == f"Laptop{suffix}"
    order_id = order["id"]
    print("[6/11] Create order")

    # 7. Inventory reserved by the order SAGA
    r = httpx.get(f"{base}/api/v1/products/{product_id}", headers=headers, timeout=5)
    assert r.status_code == 200, f"Get product after order: {r.status_code}"
    assert r.json()["stock"] == 8
    print("[7/11] Inventory reserved by SAGA")

    # 8. Get order by ID
    r = httpx.get(        f"{base}/api/v1/orders/{order_id}", headers=headers, timeout=5)
    assert r.status_code == 200, f"Get order: {r.status_code}"
    assert r.json()["id"] == order_id
    print("[8/11] Get order by ID")

    # 9. Cancel order and compensate inventory reservation
    r = httpx.put(
        f"{base}/api/v1/orders/{order_id}",
        json={"status": "cancelled"},
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 200, f"Cancel order: {r.status_code} {r.text[:200]}"
    assert r.json()["status"] == "cancelled"
    r = httpx.get(f"{base}/api/v1/products/{product_id}", headers=headers, timeout=5)
    assert r.status_code == 200, f"Get product after compensation: {r.status_code}"
    assert r.json()["stock"] == 10
    print("[9/11] Compensating transaction released inventory")

    # 10. Query SAGA state by order
    r = httpx.get(f"{base}/api/v1/orders/{order_id}/saga", headers=headers, timeout=5)
    assert r.status_code == 200, f"Get order saga: {r.status_code} {r.text[:200]}"
    assert r.json()["status"] == "compensated"
    print("[10/11] SAGA audit state")

    # 11. Unauthenticated request blocked
    r = httpx.get(f"{base}/api/v1/users/me", timeout=5)
    assert r.status_code == 401, f"Unauthorized: {r.status_code}"
    print("[11/11] Unauthenticated request blocked")

    print("\n=== ALL 11 END-TO-END TESTS PASSED ===")


if __name__ == "__main__":
    try:
        start_services()
        test()
    finally:
        stop_services()
