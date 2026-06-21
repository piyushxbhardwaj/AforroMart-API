# AforroMart API: Grocery Inventory and Order Management System

![Python](https://img.shields.io/badge/Python-3.11-blue)
![Django](https://img.shields.io/badge/Django-5.x-green)
![DRF](https://img.shields.io/badge/DRF-3.x-red)
![Docker](https://img.shields.io/badge/Docker-Supported-blue)

A production-ready Django REST Framework (DRF) backend for a grocery inventory and order management system, built using Django 5.x, PostgreSQL, Redis, Celery, and Docker.

---

## Architecture Diagram

```text
Client
   |
Django REST API
   |
-------------------------
|           |           |
Postgres   Redis     Celery
(Database) (Cache)   (Worker)
```

---

## Technical Stack
- **Core Framework**: Django 5.x, Django REST Framework (DRF)
- **Database**: PostgreSQL serves as the primary production database, while SQLite is used as a lightweight local development fallback.
- **Caching & Broker**: Redis
- **Background Tasks**: Celery & Celery Beat
- **Documentation**: drf-spectacular (OpenAPI 3.0 / Swagger / Redoc)
- **Environment Management**: django-environ
- **Containerization**: Docker & Docker Compose
- **Mock Data Seeding**: Faker


---

## Key Features & Architecture

### 1. Real-time Concurrency & Lock Handling (`POST /orders/`)
- Uses `transaction.atomic()` to ensure order creations and stock updates succeed or fail as a single unit.
- Implements `select_for_update()` to lock database inventory rows during stock verification, preventing double-selling/concurrency race conditions.
- **Deadlock Avoidance**: Sorts requested product IDs prior to fetching to guarantee a consistent lock acquisition order.
- **Bulk Database Writes**: Saves network round-trips by using `OrderItem.objects.bulk_create` for order items and `Inventory.objects.bulk_update` to update stock levels in one SQL query.

### 2. Smart Caching Layer (`GET /stores/<store_id>/inventory/`)
- Implements **Read-Through Caching** in Redis.
- Caches inventory lists per store under `store_inventory:<store_id>` for 1 hour.
- **Active Invalidation**: Uses Django signals (`post_save`, `post_delete` on `Inventory`) to delete store cache keys immediately when quantities change, ensuring inventory matches database status.

### 3. Prefix-first Search & Suggestions (`GET /api/search/suggest/`)
- Implements custom autocomplete. Rejects search queries under 3 characters.
- Orders results such that prefix matches (e.g. titles starting with query) appear before generic middle matches (e.g. title contains query).
- Done directly inside the database using Django `Case` / `When` annotations to ensure high query performance.

### 4. Asynchronous Task Worker (`Celery`)
- Integrates Celery using Redis as a message broker.
- Uses `transaction.on_commit()` to dispatch the `send_order_confirmation` task only *after* the database transaction commits successfully, avoiding race conditions where workers start before records exist in PostgreSQL.

---

## Local Setup & Development

### 1. Prerequisites
- Python 3.11+
- Redis (optional for local, defaults to local memory cache if absent)

### 2. Installation
1. Clone the project and navigate to the directory:
   ```bash
   cd "d:/Project/AforroMart API"
   ```
2. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   # On Windows:
   .\venv\Scripts\activate
   # On Linux/macOS:
   source venv/bin/activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Copy the environment template:
   ```bash
   cp .env.example .env
   ```

### 3. Run Migrations & Seed Data
```bash
python manage.py makemigrations
python manage.py migrate
python manage.py seed_data
```
The `seed_data` command will automatically generate:
- 12 Categories
- 1050 Products using Faker
- 25 Stores
- 320 unique inventory entries per store (8000+ total rows)

### 4. Running the Tests
Run the local suite checking APIs, stock locks, cache invalidations, and search/suggest operations:
```bash
python manage.py test
```

---

## Run Using Docker Compose (Recommended)

1. Boot all services (Web, DB, Redis, Celery worker, and Celery beat scheduler):
   ```bash
   docker-compose up --build
   ```
   *The container automatically runs database migrations on startup.*

2. Run the seed data command inside the running web container:
   ```bash
   docker-compose exec web python manage.py seed_data
   ```

3. Run tests in Docker:
   ```bash
   docker-compose exec web python manage.py test
   ```

---

## API Endpoints & Sample Requests

### 1. Swagger / OpenAPI Documentation
- **Swagger Interactive UI**: `http://localhost:8000/api/docs/`
- **Redoc UI**: `http://localhost:8000/api/redoc/`
- **Raw OpenAPI Schema (YAML)**: `http://localhost:8000/api/schema/`

### 2. System Health Check
- **Endpoint**: `GET http://localhost:8000/health/`
- **Response**:
  ```json
  {
    "status": "healthy"
  }
  ```

### 3. Store Inventory API
- **Endpoint**: `GET http://localhost:8000/stores/<store_id>/inventory/`
- **Sample**: `GET http://localhost:8000/stores/1/inventory/`
- **Response**:
  ```json
  [
    {
      "product_title": "Apple Juice",
      "price": "2.00",
      "category_name": "Beverages",
      "quantity": 100
    },
    {
      "product_title": "Banana Milkshake",
      "price": "3.50",
      "category_name": "Beverages",
      "quantity": 50
    }
  ]
  ```

### 4. Order Creation API
- **Endpoint**: `POST http://localhost:8000/orders/`
- **Sample Request Body (Adequate Stock)**:
  ```json
  {
    "store_id": 1,
    "items": [
      {
        "product_id": 1,
        "quantity_requested": 5
      }
    ]
  }
  ```
- **Response (CONFIRMED)**:
  ```json
  {
    "id": 1,
    "store": "AforroMart Superstore #1 (Delhi)",
    "store_id": 1,
    "status": "CONFIRMED",
    "created_at": "2026-06-21T09:50:00Z",
    "items": [
      {
        "id": 1,
        "product": {
          "id": 1,
          "title": "Apple Juice",
          "description": "Fruity fresh beverage",
          "price": "2.00",
          "category": {
            "id": 1,
            "name": "Beverages"
          },
          "created_at": "2026-06-21T09:40:00Z"
        },
        "quantity_requested": 5
      }
    ]
  }
  ```

- **Response (REJECTED due to stock out)**:
  ```json
  {
    "id": 2,
    "store": "AforroMart Superstore #1 (Delhi)",
    "store_id": 1,
    "status": "REJECTED",
    "created_at": "2026-06-21T09:51:00Z",
    "items": [
      {
        "id": 2,
        "product": {
          "id": 1,
          "title": "Apple Juice",
          "description": "Fruity fresh beverage",
          "price": "2.00",
          "category": {
            "id": 1,
            "name": "Beverages"
          },
          "created_at": "2026-06-21T09:40:00Z"
        },
        "quantity_requested": 99999
      }
    ]
  }
  ```

### 5. Order Listing API
- **Endpoint**: `GET http://localhost:8000/stores/<store_id>/orders/`
- **Sample**: `GET http://localhost:8000/stores/1/orders/`
- **Response**:
  ```json
  {
    "count": 2,
    "total_pages": 1,
    "current_page": 1,
    "links": {
      "next": null,
      "previous": null
    },
    "results": [
      {
        "id": 2,
        "status": "REJECTED",
        "created_at": "2026-06-21T09:51:00Z",
        "total_items": 1
      },
      {
        "id": 1,
        "status": "CONFIRMED",
        "created_at": "2026-06-21T09:50:00Z",
        "total_items": 1
      }
    ]
  }
  ```

### 6. Product Search API
- **Endpoint**: `GET http://localhost:8000/api/search/products/`
- **Query Params**:
  - `q`: Matches keyword in title, description, or category name.
  - `category`: Matches Category ID or Category Name.
  - `min_price` / `max_price`: Prices filter range.
  - `store_id`: Returns `inventory_quantity` for that store on products.
  - `in_stock`: Only returns in-stock items (quantity > 0). If `store_id` is supplied, checks store stock, otherwise checks general stock.
  - `ordering`: `price` (price asc), `-price` (price desc), `newest` (creation time desc), or `relevance` (keyword match match-relevance desc).
- **Sample**: `GET http://localhost:8000/api/search/products/?q=Apple&store_id=1&in_stock=true&ordering=price`

### 7. Product Autocomplete API
- **Endpoint**: `GET http://localhost:8000/api/search/suggest/`
- **Sample**: `GET http://localhost:8000/api/search/suggest/?q=app`
- **Response**:
  ```json
  [
    {
      "id": 1,
      "title": "Apple Juice"
    },
    {
      "id": 15,
      "title": "Apples Green"
    },
    {
      "id": 110,
      "title": "Pineapple Rings"
    }
  ]
  ```

---

## Caching Strategy
1. **Focus**: Caching is directed on the **Inventory API** as it represents store-level data read frequently but changed only upon checkout, deliveries, or manual adjustments.
2. **Hit Path**: Checks Redis key `store_inventory:<store_id>`. If present, returns in **O(1)** time.
3. **Miss Path**: Queries SQLite/PostgreSQL with joins (`select_related`), builds dictionary, caches the result under key with a 1 hour TTL, and serves client.
4. **Invalidation**: Django's signals listen to any modification/deletion of the `Inventory` model and flush `store_inventory:<store_id>` key instantly.

---

## Scalability and Future Recommendations
To handle enterprise-scale traffic, consider these enhancements:
1. **Read/Write DB Replica Splitting**: Route orders to the Primary/Master DB write instance, and search/listing routes to Postgres Read Replicas.
2. **PostgreSQL Full-Text Search (FTS)**: Currently, we use database-agnostic Q filters and Case-When sorting for local compatibility. In production, we can swap to Postgres `SearchVector` and indexes or integrate **Elasticsearch** for search and fuzzy autocomplete.
3. **Connection Pooling**: Incorporate pgBouncer to handle massive spikes in open database connection sockets.
4. **Distributed Cache Clustering**: Utilize Redis Sentinel or Redis Cluster to scale cache storage and avoid bottlenecking single instances.
