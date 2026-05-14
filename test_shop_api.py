"""Pytest test suite for Shop API using requests."""

from __future__ import annotations

import threading

import pytest
import requests

import shop_api
from shop_api import HTTPServer, ShopAPIHandler


@pytest.fixture(scope="session")
def base_url(tmp_path_factory):
    """Start API server once for the whole test session on a random free port."""
    test_dir = tmp_path_factory.mktemp("shop_api")
    shop_api.DB_FILE = str(test_dir / "shop_test.db")
    shop_api.init_database()

    server = HTTPServer(("127.0.0.1", 0), ShopAPIHandler)
    host, port = server.server_address
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    yield f"http://{host}:{port}"

    server.shutdown()
    server.server_close()
    thread.join(timeout=2)


@pytest.fixture(autouse=True)
def clean_database():
    """Reset data between tests to keep tests independent."""
    with shop_api.get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM order_items")
        cursor.execute("DELETE FROM orders")
        cursor.execute("DELETE FROM cart")
        cursor.execute("DELETE FROM products")


# =========================
# PRODUCTS
# =========================
def create_product(base_url, **overrides):
    payload = {
        "name": "Laptop",
        "description": "High-performance laptop",
        "price": 999.99,
        "stock": 10,
    }
    payload.update(overrides)
    response = requests.post(f"{base_url}/api/products", json=payload, timeout=3)
    assert response.status_code == 201
    return response.json()["id"]


def test_create_and_get_product(base_url):
    """Product can be created and then retrieved by ID."""

    response = requests.post(
        f"{base_url}/api/products", json={"name": "Mouse", "price": 29.99, "stock": 50}, timeout=3,
)
    assert response.status_code == 201
    product_id = response.json()["id"]

    get_response = requests.get(f"{base_url}/api/products/{product_id}", timeout=3)
    assert get_response.status_code == 200
    product = get_response.json()["product"]
    assert product["name"] == "Mouse"
    assert product["price"] == 29.99
    assert product["stock"] == 50


def test_create_product_missing_required_fields(base_url):
    """Creating product without required fields returns 400."""

    response = requests.post(
        f"{base_url}/api/products", json={"description": "No name and price"}, timeout=3
    )
    assert response.status_code == 400
    assert "Missing required fields" in response.json()["error"]


def test_update_product(base_url):
    """Existing product can be updated."""

    product_id = create_product(base_url)

    update = requests.put(
        f"{base_url}/api/products/{product_id}", json={"price": 899.99, "stock": 7}, timeout=3,
    )
    assert update.status_code == 200

    fetched = requests.get(f"{base_url}/api/products/{product_id}", timeout=3)
    product = fetched.json()["product"]
    assert product["price"] == 899.99
    assert product["stock"] == 7


def test_delete_product(base_url):
    """Existing product can be deleted."""

    product_id = create_product(base_url)

    delete_response = requests.delete(
        f"{base_url}/api/products/{product_id}", timeout=3
    )
    assert delete_response.status_code == 200

    get_response = requests.get(f"{base_url}/api/products/{product_id}", timeout=3)
    assert get_response.status_code == 404


def test_get_products_empty(base_url):
    """Returns empty product list when no products exist."""

    get_response = requests.get(f"{base_url}/api/products")
    assert get_response.status_code == 200
    assert get_response.json()["products"] == []


def test_get_products_count(base_url):
    """Count field matches number of products."""
    create_product(base_url)
    create_product(base_url)
    create_product(base_url)

    get_response = requests.get(f"{base_url}/api/products")
    assert get_response.status_code == 200

    data = get_response.json()

    assert data["count"] == 3
    assert len(data["products"]) == 3


def test_get_product_fields(base_url):
    """Returned product contains all expected fields."""

    product_id = create_product(base_url)

    response = requests.get(f"{base_url}/api/products/{product_id}")
    product = response.json()["product"]

    assert "id" in product
    assert "name" in product
    assert "description" in product
    assert "price" in product
    assert "stock" in product


def test_get_product_not_found(base_url):
    """Getting non-existing product returns 404."""

    get_response = requests.get(f"{base_url}/api/products/9999")

    assert get_response.status_code == 404
    data = get_response.json()
    assert "error" in data
    assert data["error"] == "Product not found"


# =========================
# CART
# =========================

def test_add_to_cart(base_url):
    """Product can be added to the cart"""
    product_id = create_product(base_url)

    post_response = requests.post(
        f"{base_url}/api/cart", json={"product_id": product_id, "quantity": 2}, timeout=3,
    )

    assert post_response.status_code == 201
    data = post_response.json()
    assert data["product_id"] == product_id
    assert data["quantity"] == 2


def test_add_multiple_products_to_cart(base_url):
    """Multiple different products can be added to the cart."""

    product_1 = create_product(base_url)
    product_2 = create_product(base_url)

    post_response_1 = requests.post(
        f"{base_url}/api/cart", json={"product_id": product_1, "quantity": 2}, timeout=3,
    )
    post_response_2 = requests.post(
        f"{base_url}/api/cart", json={"product_id": product_2, "quantity": 2}, timeout=3,
    )

    assert post_response_1.status_code == 201
    assert post_response_2.status_code == 201

    data_1 = post_response_1.json()
    data_2 = post_response_2.json()

    assert data_1["product_id"] == product_1
    assert data_1["quantity"] == 2

    assert data_2["product_id"] == product_2
    assert data_2["quantity"] == 2

    response_get = requests.get(f"{base_url}/api/cart", timeout=3)
    assert response_get.status_code == 200

    cart = response_get.json()
    assert cart["count"] == 2

    items = cart["items"]
    total_quantity = sum(item["quantity"] for item in items)
    assert total_quantity == 4


def test_add_same_product_multiple_times(base_url):
    """The same product can be added multiple times."""

    product_id = create_product(base_url)

    response_post_1 = requests.post(
        f"{base_url}/api/cart", json={"product_id": product_id, "quantity": 1}, timeout=3,
    )
    response_post_2 = requests.post(
        f"{base_url}/api/cart", json={"product_id": product_id, "quantity": 2}, timeout=3,
    )

    assert response_post_1.status_code == 201
    assert response_post_2.status_code == 201

    data_1 = response_post_1.json()
    data_2 = response_post_2.json()

    assert data_1["product_id"] == product_id
    assert data_1["quantity"] == 1

    assert data_2["product_id"] == product_id
    assert data_2["quantity"] == 2

    response_get = requests.get(f"{base_url}/api/cart", timeout=3)
    assert response_get.status_code == 200

    cart = response_get.json()
    assert cart["count"] == 2

    items = cart["items"]
    total_quantity = sum(item["quantity"] for item in items)
    assert total_quantity == 3

    # Wielokrotne dodanie tego samego produktu nie merdżuje rekordów w koszyku (count=2)
    # Brak typowego zachowania koszyka, ale błędem to nie jest


def test_add_to_cart_product_not_found(base_url):
    """Adding a non-existing product returns a 404 error."""
    response_post = requests.post(
        f"{base_url}/api/cart", json={"product_id": 9999, "quantity": 1}, timeout=3,
    )

    assert response_post.status_code == 404

    data = response_post.json()
    assert "error" in data
    assert data["error"] == "Product not found"


def test_add_to_cart_insufficient_stock(base_url):
    """Error when requested quantity exceeds available stock."""
    product_id = create_product(base_url, stock=1)

    response = requests.post(
        f"{base_url}/api/cart", json={"product_id": product_id, "quantity": 2}, timeout=3,
    )
    assert response.status_code == 400
    assert "Insufficient stock" in response.json()["error"]


def test_add_to_cart_zero_quantity(base_url):
    """Adding a product with zero quantity is allowed."""
    product_id = create_product(base_url, stock=10)

    response_post = requests.post(
        f"{base_url}/api/cart", json={"product_id": product_id, "quantity": 0}, timeout=3,
    )

    assert response_post.status_code == 201

    data = response_post.json()
    assert data["quantity"] == 0

    # Pozwala na dodanie produktu z quantity=0
    # Brak typowego zachowania koszyka, ale błędem to nie jest


def test_add_to_cart_negative_quantity(base_url):
    """Adding negative quantity values not allowed."""
    product_id = create_product(base_url, stock=10)

    response = requests.post(
        f"{base_url}/api/cart",
        json={"product_id": product_id, "quantity": -1}, timeout=3,
    )

    assert response.status_code == 400

    data = response.json()
    assert "error" in data

    # aktualna implementacja pozwala na dodanie produktu z quantity na minusie, bug / brak walidacji


def test_add_to_cart_exact_stock(base_url):
    """Adding quantity equal to available stock."""
    product_id = create_product(base_url, stock=3)

    response_post = requests.post(
        f"{base_url}/api/cart", json={"product_id": product_id, "quantity": 3}, timeout=3,
    )

    assert response_post.status_code == 201

    data = response_post.json()
    assert data["quantity"] == 3


def test_update_cart_item_update_quantity(base_url):
    """Cart item quantity can be updated."""
    product_id = create_product(base_url)

    add = requests.post(
        f"{base_url}/api/cart", json={"product_id": product_id, "quantity": 1}, timeout=3,
    )
    item_id = add.json()["id"]

    cart = requests.get(f"{base_url}/api/cart", timeout=3).json()
    item = cart["items"][0]
    assert item["quantity"] == 1

    requests.put(
        f"{base_url}/api/cart/{item_id}", json={"quantity": 2}, timeout=3,
    )

    cart = requests.get(f"{base_url}/api/cart", timeout=3).json()
    item = cart["items"][0]
    assert item["quantity"] == 2


def test_update_cart_item_not_found(base_url):
    """Updating a non-existing cart item returns 404."""

    response = requests.put(
        f"{base_url}/api/cart/9999", json={"quantity": 2}, timeout=3,
    )

    assert response.status_code == 404
    assert "Cart item not found" in response.json()["error"]


def test_update_cart_item_missing_quantity(base_url):
    """When quantity is missing returns an error."""
    product_id = create_product(base_url)

    add = requests.post(
        f"{base_url}/api/cart", json={"product_id": product_id, "quantity": 1}, timeout=3,
    )
    item_id = add.json()["id"]

    response = requests.put(
        f"{base_url}/api/cart/{item_id}", json={}, timeout=3,
    )

    assert response.status_code == 400
    assert "Missing quantity" in response.json()["error"]


def test_update_cart_item_update_zero_quantity(base_url):
    """Cart item quantity can be updated to 0."""
    product_id = create_product(base_url)

    add = requests.post(
        f"{base_url}/api/cart", json={"product_id": product_id, "quantity": 1}, timeout=3,
    )
    item_id = add.json()["id"]

    cart = requests.get(f"{base_url}/api/cart", timeout=3).json()
    item = cart["items"][0]
    assert item["quantity"] == 1

    requests.put(
        f"{base_url}/api/cart/{item_id}", json={"quantity": 0}, timeout=3,
    )

    cart = requests.get(f"{base_url}/api/cart", timeout=3).json()
    item = cart["items"][0]
    assert item["quantity"] == 0


def test_update_cart_item_negative_quantity(base_url):
    """Cart item quantity can be updated to negative."""
    product_id = create_product(base_url)

    add = requests.post(
        f"{base_url}/api/cart", json={"product_id": product_id, "quantity": 1}, timeout=3,
    )
    item_id = add.json()["id"]

    cart = requests.get(f"{base_url}/api/cart", timeout=3).json()
    item = cart["items"][0]
    assert item["quantity"] == 1

    requests.put(
        f"{base_url}/api/cart/{item_id}", json={"quantity": -2}, timeout=3,
    )

    cart = requests.get(f"{base_url}/api/cart", timeout=3).json()
    item = cart["items"][0]
    assert item["quantity"] == -2


def test_update_cart_item_recalculates_total(base_url):
    """Updating quantity updates cart total and subtotal."""
    product_id = create_product(base_url, price=50)

    add = requests.post(
        f"{base_url}/api/cart", json={"product_id": product_id, "quantity": 2}, timeout=3,
    )
    item_id = add.json()["id"]

    cart = requests.get(f"{base_url}/api/cart", timeout=3).json()

    item = cart["items"][0]
    assert item["quantity"] == 2
    assert item["subtotal"] == 100
    assert cart["total"] == 100

    requests.put(
        f"{base_url}/api/cart/{item_id}", json={"quantity": 4}, timeout=3,
    )

    cart = requests.get(f"{base_url}/api/cart", timeout=3).json()

    item = cart["items"][0]
    assert item["quantity"] == 4
    assert item["subtotal"] == 200
    assert cart["total"] == 200


def test_delete_cart_item(base_url):
    """Cart item can be deleted."""
    product_id = create_product(base_url)

    add = requests.post(
        f"{base_url}/api/cart", json={"product_id": product_id, "quantity": 1}, timeout=3,
    )
    item_id = add.json()["id"]

    response = requests.delete(
        f"{base_url}/api/cart/{item_id}", timeout=3,
    )

    assert response.status_code == 200

    data = response.json()
    assert data["id"] == item_id
    assert data["message"] == "Removed from cart"

    cart = requests.get(f"{base_url}/api/cart", timeout=3).json()
    assert cart["count"] == 0


def test_delete_cart_item_not_found(base_url):
    """Deleting a non-existing cart item returns 404."""

    response = requests.delete(
        f"{base_url}/api/cart/9999", timeout=3,
    )

    assert response.status_code == 404
    assert "Cart item not found" in response.json()["error"]


def test_delete_cart_item_updates_total(base_url):
    """Deleting an item updates cart total."""
    product_1 = create_product(base_url, price=100)
    product_2 = create_product(base_url, price=200)

    response_post_1 = requests.post(f"{base_url}/api/cart", json={"product_id": product_1, "quantity": 1}, timeout=3)
    response_post_2 = requests.post(f"{base_url}/api/cart", json={"product_id": product_2, "quantity": 2}, timeout=3)

    item_id = response_post_2.json()["id"]

    requests.delete(f"{base_url}/api/cart/{item_id}", timeout=3)

    cart = requests.get(f"{base_url}/api/cart", timeout=3).json()

    assert cart["count"] == 1
    assert cart["total"] == 100


def test_get_cart(base_url):
    """Cart should return one item with correct subtotal and total."""
    product_id = create_product(base_url, price=100, stock=10)

    requests.post(
        f"{base_url}/api/cart", json={"product_id": product_id, "quantity": 2}, timeout=3,
    )

    response = requests.get(f"{base_url}/api/cart", timeout=3)
    assert response.status_code == 200
    data = response.json()

    assert data["count"] == 1
    assert data["total"] == 200

    items = data["items"]
    assert len(items) == 1

    item = items[0]
    assert item["product_id"] == product_id
    assert item["quantity"] == 2
    assert item["price"] == 100
    assert item["subtotal"] == 200


def test_get_cart_empty(base_url):
    """Empty cart with zero total and count when no items have been added."""
    response = requests.get(f"{base_url}/api/cart", timeout=3)
    assert response.status_code == 200

    data = response.json()
    assert data["items"] == []
    assert data["count"] == 0
    assert data["total"] == 0


def test_get_cart_response_structure(base_url):
    """Response contains required fields."""

    response = requests.get(f"{base_url}/api/cart", timeout=3)
    data = response.json()

    assert "items" in data
    assert "total" in data
    assert "count" in data

    if data["items"]:
        item = data["items"][0]
        assert "id" in item
        assert "product_id" in item
        assert "quantity" in item
        assert "name" in item
        assert "price" in item
        assert "subtotal" in item


# =========================
# ORDERS
# =========================

def test_create_order(base_url):
    """Order can be created."""
    product_id = create_product(base_url, price=50, stock=10)

    requests.post(
        f"{base_url}/api/cart", json={"product_id": product_id, "quantity": 2}, timeout=3,
    )

    response = requests.post(
        f"{base_url}/api/orders", json={"customer_name": "John"}, timeout=3,
    )

    assert response.status_code == 201
    data = response.json()

    assert data["customer_name"] == "John"
    assert data["total_amount"] == 100
    assert data["items_count"] == 1
    assert data["status"] == "completed"


def test_create_order_missing_name(base_url):
    """Returns error when customer_name is missing."""

    response = requests.post(
        f"{base_url}/api/orders", json={}, timeout=3,
    )

    assert response.status_code == 400
    assert "Missing required fields" in response.json()["error"]


def test_create_order_empty_cart(base_url):
    """Creating order with empty cart returns error."""

    response = requests.post(
        f"{base_url}/api/orders", json={"customer_name": "John"}, timeout=3,
    )

    assert response.status_code == 400
    assert "Cart is empty" in response.json()["error"]


def test_create_order_partial_stock_insufficient(base_url):
    """Order fails if ANY product has insufficient stock."""

    product_1 = create_product(base_url, stock=10)
    product_2 = create_product(base_url, stock=10)

    requests.post(f"{base_url}/api/cart", json={"product_id": product_1, "quantity": 2}, timeout=3)
    requests.post(f"{base_url}/api/cart", json={"product_id": product_2, "quantity": 3}, timeout=3)

    requests.put(f"{base_url}/api/products/{product_2}", json={"stock": 0}, timeout=3)

    response = requests.post(
        f"{base_url}/api/orders", json={"customer_name": "Test"}, timeout=3,
    )

    data = response.json()

    assert response.status_code == 400
    assert data["error"] == f"Insufficient stock for product {product_2}"

    orders = requests.get(f"{base_url}/api/orders", timeout=3).json()
    assert orders["count"] == 0


def test_create_order_insufficient_stock(base_url):
    """Rejects order when stock is insufficient after adding to cart. Verifies no side effects on order, stock, cart."""

    product_id = create_product(base_url, stock=10)

    requests.post(
        f"{base_url}/api/cart", json={"product_id": product_id, "quantity": 5}, timeout=3,
    )

    requests.put(
        f"{base_url}/api/products/{product_id}", json={"stock": 0}, timeout=3,
    )

    response = requests.post(
        f"{base_url}/api/orders", json={"customer_name": "Test User"}, timeout=3,
    )

    data = response.json()

    assert response.status_code == 400
    assert data["error"] == f"Insufficient stock for product {product_id}"

    orders = requests.get(f"{base_url}/api/orders", timeout=3).json()
    assert orders["count"] == 0

    cart = requests.get(f"{base_url}/api/cart", timeout=3).json()
    assert cart["count"] == 1
    assert cart["items"][0]["quantity"] == 5

    product = requests.get(f"{base_url}/api/products/{product_id}", timeout=3).json()
    assert product["product"]["stock"] == 0


def test_get_orders_empty(base_url):
    """Returns empty list when no orders exist."""

    response = requests.get(f"{base_url}/api/orders", timeout=3)
    data = response.json()

    assert response.status_code == 200
    assert data["orders"] == []
    assert data["count"] == 0


def test_get_order_response_structure(base_url):
    """Order response contains all required fields."""

    product_id = create_product(base_url)

    requests.post(
        f"{base_url}/api/cart", json={"product_id": product_id, "quantity": 1}, timeout=3,
    )

    create = requests.post(
        f"{base_url}/api/orders", json={"customer_name": "Test"}, timeout=3,
    )

    order_id = create.json()["order_id"]

    response = requests.get(f"{base_url}/api/orders/{order_id}", timeout=3)
    data = response.json()

    order = data["order"]

    assert "id" in order
    assert "customer_name" in order
    assert "total_amount" in order
    assert "status" in order
    assert "items" in order

    if order["items"]:
        item = order["items"][0]
        assert "id" in item
        assert "product_id" in item
        assert "quantity" in item
        assert "price" in item
        assert "name" in item
        assert "subtotal" in item


def test_get_order_not_found(base_url):
    """Should return 404 for non-existing order."""

    response = requests.get(f"{base_url}/api/orders/99999", timeout=3)
    data = response.json()

    assert response.status_code == 404
    assert data["error"] == "Order not found"


