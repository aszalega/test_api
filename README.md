# Shop REST API & Test Suite

This project is a simple e-commerce REST API implemented in Python. It provides functionality for managing:

  - Products
  - Shopping cart
  - Orders

The API is backed by a SQLite database and uses Python’s built-in HTTP server.
Additionally, the project includes a comprehensive pytest test suite that verifies the correctness of all endpoints.

# Features

Products
  - Create, read, update, and delete products
  - Store product details: name, description, price, stock

Shopping Cart
  - Add products to cart
  - Update quantities
  - Remove items
  - View cart summary (total price, item count)

Orders
  - Create orders from cart
  - Validate stock before purchase
  - Store order details and items
  - Automatically update stock and clear cart


# Tech Stack
- Python 3
- SQLite
- http.server (built-in)
- pytest
- requests


# Running the API

Install dependencies
```bash
pip install -r requirements.txt
```

Start the server
```bash
python3 shop_api.py
```

By default, the API runs at: `http://localhost:8000`

# Test Suite

The project includes a full pytest-based test suite that validates API behavior.

Products
  - Creating products
  - Retrieving products
  - Updating and deleting
  - Validation of required fields
  - Handling non-existent products
Cart
  - Adding items (including edge cases)
  - Updating quantities
  - Removing items
  - Cart totals and subtotals
  - Error handling (stock, missing data)
Orders
  - Creating orders from cart
  - Stock validation
  - Handling empty cart
  - Ensuring no side effects on failure
  - Retrieving order details

# Running Tests

```bash
pytest test_shop_api.py -q
```

# Project Structure

.

├──  shop_api.py        # API server

├──  test_shop_api.py   # pytest test suite

├──  shop.db            # SQLite database (auto-created)

├──  index.html

└──  README.md