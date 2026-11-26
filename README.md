# ServeX — QR-first restaurant ordering

ServeX is a polished, runnable restaurant-ordering showcase MVP. Guests scan a table QR link, browse a menu, build a cart and send an order directly to the restaurant. Staff manage incoming orders from the restaurant console, while the kitchen uses a simplified ticket queue.

> **Project status:** working local MVP / portfolio showcase. This is not yet a production SaaS deployment. The demo does not collect online payments, does not issue GST invoices and does not include customer accounts, staff invitations, multi-restaurant onboarding or a production-grade payment/security review.

## What is included

- **Customer ordering:** responsive dark menu, search, categories, veg/non-veg filters, cart quantities, notes, table prefill and order reference.
- **Restaurant console:** today's order count and sales summary, live order list, filters and valid status transitions.
- **Kitchen display:** active ticket cards, item quantities, special notes and next-step actions; refreshes every 12 seconds.
- **Table QR studio:** generate a distinct PNG QR code and print-ready table card for each table; customer order tracking refreshes while the confirmation card is open.
- **Backend API:** FastAPI, SQLite for local development, server-side pricing, request validation, order snapshots and idempotency-key support.
- **Demo menu:** 35 Indian and Indo-Chinese dishes across starters, soups, Chinese, Indian mains, rice & biryani, breads, beverages and desserts.
- **API documentation:** Swagger UI at `/api/docs` and ReDoc at `/api/redoc`.
- **Automated tests:** API integration tests for menu data, price calculation, order creation, idempotency, dashboard access and order lifecycle rules.

## Quick start (Windows / macOS / Linux)

You need Python 3.10 or newer. On Windows, you can also double-click `start_windows.bat`; on macOS/Linux, run `./start_mac_linux.sh`. The first launch installs the Python dependencies.

### 1. Open the project folder

Extract the ZIP, open a terminal in the `ServeX` folder, and run:

**Windows PowerShell**

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Open these addresses in your browser:

| Screen | Local URL |
|---|---|
| Customer menu | http://127.0.0.1:8000/ |
| Example table link | http://127.0.0.1:8000/?table=T04 |
| Restaurant console | http://127.0.0.1:8000/dashboard |
| Kitchen display | http://127.0.0.1:8000/kitchen |
| Table QR studio | http://127.0.0.1:8000/qr |
| API docs | http://127.0.0.1:8000/api/docs |
| Health check | http://127.0.0.1:8000/api/v1/health |

### Optional: run with Docker

After creating `.env` from `.env.example`, run:

```bash
docker compose up --build
```

The SQLite database is kept in a named Docker volume. The default local URL remains `http://127.0.0.1:8000`.

### 2. Demo dashboard key

The example `.env` uses this local-only key:

```text
dev-servex-key-change-me
```

Enter it in the Dashboard access / Staff access box on `/dashboard` or `/kitchen`. The browser stores it in local storage for this demo. Before sharing or deploying the app, replace `SERVEX_ADMIN_KEY` with a long random secret in `.env`. Never commit `.env` to GitHub.

### 3. Run the test suite

With the virtual environment activated:

```bash
python -m unittest discover -s tests -v
```

The tests use a temporary SQLite database and do not overwrite your demo data.

## Example QR/table links

The same customer page can be printed as a QR code for each table. Use a link like:

```text
https://YOUR-HOST/?restaurant=servex-demo&table=T04
```

The app reads the `restaurant` and `table` query parameters. The QR Studio generates print-ready PNG codes. Before printing, set `SERVEX_PUBLIC_BASE_URL` to the actual public HTTPS origin and restart the server; a QR containing localhost will not work on a guest phone. The included seed data creates one sample restaurant (`servex-demo`) named **The Copper Table**. The database schema is restaurant-scoped, but a proper tenant onboarding and isolation layer is still future work before hosting multiple real restaurants.

## Order lifecycle

```text
placed → accepted → preparing → ready → served
   └──────────────→ cancelled (before ready)
```

The API rejects invalid transitions. The kitchen screen shows placed, accepted, preparing and ready tickets. Served and cancelled orders remain visible in the restaurant console.

## Main API routes

| Method | Route | Purpose |
|---|---|---|
| GET | `/api/v1/health` | Service health |
| GET | `/api/v1/restaurants/{slug}` | Restaurant details |
| GET | `/api/v1/menu?restaurant=servex-demo` | Menu and categories |
| POST | `/api/v1/orders` | Create an order |
| GET | `/api/v1/orders/{order_id}` | Track an order by its reference |
| GET | `/api/v1/admin/orders` | Staff order list (admin key required) |
| GET | `/api/v1/admin/summary` | Staff dashboard metrics (admin key required) |
| GET | `/api/v1/admin/menu` | Read menu data (admin key required) |
| PATCH | `/api/v1/admin/orders/{order_id}/status` | Change an order status (admin key required) |

Staff API calls require the `X-ServeX-Admin-Key` header. Order creation calculates amounts from the database menu; the browser does not submit prices. `Idempotency-Key` may be supplied on order creation to protect a retry from creating a duplicate order.

## Configuration

Copy `.env.example` to `.env` and adjust:

| Variable | Default | Meaning |
|---|---|---|
| `SERVEX_DATABASE_PATH` | `./servex.db` | SQLite database file path |
| `SERVEX_ADMIN_KEY` | `dev-servex-key-change-me` | Staff API key; change it |
| `SERVEX_TAX_RATE` | `0.0` | Optional demo tax rate, from `0` to `1`; set only after venue/accounting review |
| `SERVEX_RESTAURANT_SLUG` | `servex-demo` | Seed restaurant slug |
| `SERVEX_RESTAURANT_NAME` | `The Copper Table` | Seed restaurant name |
| `SERVEX_CURRENCY` | `INR` | Currency label |
| `SERVEX_PUBLIC_BASE_URL` | `http://127.0.0.1:8000` | Public base URL embedded in generated table QR codes |
| `SERVEX_TIMEZONE` | `Asia/Kolkata` | Time zone used for order timestamps and daily totals |

All prices are stored as integer paise. Tax defaults to zero intentionally; tax is venue- and transaction-dependent and must be configured with the restaurant's accountant before real billing.

## Suggested next steps before a real launch

1. Add proper staff authentication (password hashing, sessions/JWT, password reset and role permissions) instead of a shared demo key.
2. Complete multi-tenant onboarding and verify tenant isolation across every database query and background task.
3. Add a payment gateway in test mode first, with signed webhooks, refunds and reconciliation. Do not mark orders paid just because the browser reports success.
4. Add menu editing, inventory/availability controls, GST-compliant invoices and configurable service charges after business review.
5. Move from local SQLite to managed PostgreSQL, add migrations, backups, structured logs, monitoring and rate limits.
6. Deploy behind HTTPS with secure secrets, CORS/CSRF policy as appropriate, privacy notices, data-retention rules and a security review.
7. Run accessibility, load, browser and device testing with an actual restaurant team before taking live orders.

## GitHub checklist

- Create a new **public** repository named `servex` (or your chosen name).
- Upload the contents of this folder, not the outer ZIP itself.
- Confirm `.env` and `servex.db` are not staged; `.gitignore` excludes them.
- Add this README as the repository description/documentation.
- Make the first commit only after reviewing the files and running the test suite locally.

## Stack and structure

```text
ServeX/
├── app/
│   ├── main.py             # FastAPI routes and order workflow
│   ├── config.py           # Environment configuration
│   ├── database.py         # SQLite schema and connections
│   ├── menu_seed.py        # 35 demo menu items
│   └── static/
│       ├── index.html      # Customer ordering screen
│       ├── dashboard.html  # Restaurant console
│       ├── kitchen.html    # Kitchen queue
│       ├── qr.html         # Table QR studio
│       ├── styles.css      # Shared responsive design system
│       ├── customer.js     # Customer interactions
│       ├── ops.js          # Staff console and kitchen interactions
│       ├── qr.js           # QR studio interactions
│       └── favicon.svg
├── tests/test_api.py
├── SECURITY.md
├── .github/workflows/tests.yml
├── Dockerfile / docker-compose.yml
├── start_windows.bat / start_mac_linux.sh
├── .env.example
├── .gitignore
└── requirements.txt
```

## License

MIT — see `LICENSE`.


## Screenshots

### Customer Menu
![Customer Menu](screenshots/customer-menu.png)

### Restaurant Dashboard
![Restaurant Dashboard](screenshots/restaurant-dashboard.png)

### Kitchen Display
![Kitchen Display](screenshots/kitchen-display.png)

### QR Studio
![QR Studio](screenshots/qr-studio.png)
