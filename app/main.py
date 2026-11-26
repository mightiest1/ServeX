"""ServeX: QR-first restaurant ordering demo backend."""
from __future__ import annotations

import hmac
import re
import sqlite3
import uuid
from io import BytesIO
from urllib.parse import urlencode
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict, field_validator
import qrcode

from .config import ADMIN_KEY, APP_TIMEZONE, CURRENCY, PUBLIC_BASE_URL, RESTAURANT_NAME, RESTAURANT_SLUG, TAX_RATE
from .database import connection, initialize_database
from .menu_seed import MENU

BASE_DIR = Path(__file__).resolve().parent
STATUSES = ("placed", "accepted", "preparing", "ready", "served", "cancelled")
NEXT_STATUSES = {
    "placed": {"accepted", "cancelled"},
    "accepted": {"preparing", "cancelled"},
    "preparing": {"ready", "cancelled"},
    "ready": {"served"},
    "served": set(),
    "cancelled": set(),
}

app = FastAPI(
    title="ServeX API",
    version="1.0.0",
    description="A QR-first restaurant ordering and operations MVP. Demo payments are intentionally not processed.",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")


class OrderLineIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    item_id: str = Field(min_length=1, max_length=80)
    quantity: int = Field(ge=1, le=20)


class OrderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    restaurant: str = Field(default=RESTAURANT_SLUG, min_length=1, max_length=80)
    customer_name: str = Field(min_length=2, max_length=80)
    table_number: str = Field(min_length=1, max_length=16)
    notes: str = Field(default="", max_length=300)
    items: list[OrderLineIn] = Field(min_length=1, max_length=30)

    @field_validator("customer_name")
    @classmethod
    def validate_customer_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Please enter a name with at least two characters.")
        return value

    @field_validator("table_number")
    @classmethod
    def validate_table_number(cls, value: str) -> str:
        value = value.strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,16}", value):
            raise ValueError("Table number may contain only letters, numbers, hyphens or underscores.")
        return value

    @field_validator("notes")
    @classmethod
    def normalize_notes(cls, value: str) -> str:
        return value.strip()


class StatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["accepted", "preparing", "ready", "served", "cancelled"]


def now_iso() -> str:
    return datetime.now(APP_TIMEZONE).isoformat(timespec="seconds")


def money(paise: int) -> float:
    return round(paise / 100, 2)


def admin_guard(x_servex_admin_key: str | None = Header(default=None)) -> None:
    if not x_servex_admin_key or not hmac.compare_digest(x_servex_admin_key, ADMIN_KEY):
        raise HTTPException(status_code=401, detail="Dashboard key is missing or incorrect.")


def seed_demo_data() -> None:
    with connection() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO restaurants (id, slug, name, tagline, currency, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("rest_demo", RESTAURANT_SLUG, RESTAURANT_NAME, "Good food. Easy ordering.", CURRENCY, now_iso()),
        )
        for index, row in enumerate(MENU, start=1):
            category, item_id, name, description, rupees, emoji, veg, spicy = row
            conn.execute(
                """INSERT OR IGNORE INTO menu_items
                (id, restaurant_id, category, name, description, price_paise, emoji, is_veg, is_spicy, is_available, sort_order)
                VALUES (?, 'rest_demo', ?, ?, ?, ?, ?, ?, ?, 1, ?)""",
                (item_id, category, name, description, rupees * 100, emoji, veg, spicy, index),
            )


@app.on_event("startup")
def startup() -> None:
    initialize_database()
    seed_demo_data()


@app.get("/", include_in_schema=False)
def customer_page() -> FileResponse:
    return FileResponse(BASE_DIR / "static" / "index.html")


@app.get("/qr", include_in_schema=False)
def qr_page() -> FileResponse:
    return FileResponse(BASE_DIR / "static" / "qr.html")


@app.get("/dashboard", include_in_schema=False)
def dashboard_page() -> FileResponse:
    return FileResponse(BASE_DIR / "static" / "dashboard.html")


@app.get("/kitchen", include_in_schema=False)
def kitchen_page() -> FileResponse:
    return FileResponse(BASE_DIR / "static" / "kitchen.html")


def build_table_url(table: str, restaurant: str) -> str:
    with connection() as conn:
        venue = conn.execute("SELECT slug FROM restaurants WHERE slug = ?", (restaurant,)).fetchone()
    if not venue:
        raise HTTPException(status_code=404, detail="Restaurant not found.")
    return f"{PUBLIC_BASE_URL}/?{urlencode({'restaurant': restaurant, 'table': table})}"


@app.get("/api/v1/qr-link")
def table_qr_link(
    table: str = Query(default="T01", min_length=1, max_length=16, pattern=r"^[A-Za-z0-9_-]+$"),
    restaurant: str = Query(default=RESTAURANT_SLUG, min_length=1, max_length=80),
) -> dict:
    return {"url": build_table_url(table, restaurant), "table": table, "restaurant": restaurant}


@app.get("/api/v1/qr", response_class=StreamingResponse)
def table_qr(
    table: str = Query(default="T01", min_length=1, max_length=16, pattern=r"^[A-Za-z0-9_-]+$"),
    restaurant: str = Query(default=RESTAURANT_SLUG, min_length=1, max_length=80),
) -> StreamingResponse:
    target = build_table_url(table, restaurant)
    qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=4)
    qr.add_data(target)
    qr.make(fit=True)
    image = qr.make_image(fill_color="#111713", back_color="#ffffff")
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)
    return StreamingResponse(buffer, media_type="image/png", headers={"Cache-Control": "no-store"})


@app.get("/api/v1/health")
def health() -> dict:
    return {"status": "ok", "service": "ServeX API", "version": app.version}


@app.get("/api/v1/restaurants/{slug}")
def get_restaurant(slug: str) -> dict:
    with connection() as conn:
        row = conn.execute("SELECT slug, name, tagline, currency FROM restaurants WHERE slug = ?", (slug,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Restaurant not found.")
    return dict(row)


@app.get("/api/v1/menu")
def get_menu(
    restaurant: str = Query(default=RESTAURANT_SLUG, min_length=1, max_length=80),
    category: str | None = Query(default=None, max_length=40),
    search: str | None = Query(default=None, max_length=80),
) -> dict:
    with connection() as conn:
        venue = conn.execute("SELECT id, slug, name, currency FROM restaurants WHERE slug = ?", (restaurant,)).fetchone()
        if not venue:
            raise HTTPException(status_code=404, detail="Restaurant not found.")
        clauses = ["restaurant_id = ?", "is_available = 1"]
        values: list[object] = [venue["id"]]
        if category and category != "All":
            clauses.append("category = ?")
            values.append(category)
        if search:
            clauses.append("(LOWER(name) LIKE ? OR LOWER(description) LIKE ?)")
            needle = f"%{search.strip().lower()}%"
            values.extend([needle, needle])
        rows = conn.execute(
            f"SELECT id, category, name, description, price_paise, emoji, is_veg, is_spicy FROM menu_items WHERE {' AND '.join(clauses)} ORDER BY sort_order",
            values,
        ).fetchall()
        categories = conn.execute(
            "SELECT category FROM menu_items WHERE restaurant_id = ? AND is_available = 1 GROUP BY category ORDER BY MIN(sort_order)",
            (venue["id"],),
        ).fetchall()
    return {
        "restaurant": {"slug": venue["slug"], "name": venue["name"], "currency": venue["currency"]},
        "tax_rate": TAX_RATE,
        "categories": [r["category"] for r in categories],
        "items": [
            {"id": r["id"], "category": r["category"], "name": r["name"], "description": r["description"],
             "price": money(r["price_paise"]), "emoji": r["emoji"], "is_veg": bool(r["is_veg"]), "is_spicy": bool(r["is_spicy"])}
            for r in rows
        ],
    }


def order_payload(conn: sqlite3.Connection, order_id: str) -> dict:
    order = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found.")
    lines = conn.execute(
        "SELECT menu_item_id, item_name, unit_price_paise, quantity, line_total_paise FROM order_items WHERE order_id = ? ORDER BY id",
        (order_id,),
    ).fetchall()
    return {
        "id": order["id"], "restaurant": order["restaurant_id"], "customer_name": order["customer_name"],
        "table_number": order["table_number"], "status": order["status"], "notes": order["notes"],
        "subtotal": money(order["subtotal_paise"]), "tax": money(order["tax_paise"]), "total": money(order["total_paise"]),
        "created_at": order["created_at"], "updated_at": order["updated_at"],
        "items": [{"item_id": r["menu_item_id"], "name": r["item_name"], "unit_price": money(r["unit_price_paise"]),
                   "quantity": r["quantity"], "line_total": money(r["line_total_paise"])} for r in lines],
    }


@app.post("/api/v1/orders", status_code=201)
def create_order(payload: OrderCreate, idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")) -> dict:
    if idempotency_key and (len(idempotency_key) > 120 or len(idempotency_key) < 8):
        raise HTTPException(status_code=422, detail="Idempotency-Key must be 8–120 characters.")
    order_id = str(uuid.uuid4())
    timestamp = now_iso()
    with connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            if idempotency_key:
                previous = conn.execute("SELECT id FROM orders WHERE idempotency_key = ?", (idempotency_key,)).fetchone()
                if previous:
                    return order_payload(conn, previous["id"])
            venue = conn.execute("SELECT id FROM restaurants WHERE slug = ?", (payload.restaurant,)).fetchone()
            if not venue:
                raise HTTPException(status_code=404, detail="Restaurant not found.")
            requested: dict[str, int] = {}
            for line in payload.items:
                requested[line.item_id] = requested.get(line.item_id, 0) + line.quantity
            if any(quantity > 20 for quantity in requested.values()):
                raise HTTPException(status_code=422, detail="Maximum quantity per menu item is 20.")
            placeholders = ",".join("?" for _ in requested)
            rows = conn.execute(
                f"SELECT id, name, price_paise FROM menu_items WHERE restaurant_id = ? AND is_available = 1 AND id IN ({placeholders})",
                [venue["id"], *requested.keys()],
            ).fetchall()
            item_map = {r["id"]: r for r in rows}
            if len(item_map) != len(requested):
                raise HTTPException(status_code=422, detail="One or more items are unavailable. Refresh the menu and try again.")
            subtotal = sum(item_map[item_id]["price_paise"] * quantity for item_id, quantity in requested.items())
            tax = int((Decimal(subtotal) * Decimal(str(TAX_RATE))).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            total = subtotal + tax
            conn.execute(
                """INSERT INTO orders (id, restaurant_id, customer_name, table_number, status, subtotal_paise, tax_paise,
                   total_paise, notes, idempotency_key, created_at, updated_at)
                   VALUES (?, ?, ?, ?, 'placed', ?, ?, ?, ?, ?, ?, ?)""",
                (order_id, venue["id"], payload.customer_name.strip(), payload.table_number.strip(), subtotal, tax,
                 total, payload.notes.strip(), idempotency_key, timestamp, timestamp),
            )
            for item_id, quantity in requested.items():
                item = item_map[item_id]
                line_total = item["price_paise"] * quantity
                conn.execute(
                    "INSERT INTO order_items (order_id, menu_item_id, item_name, unit_price_paise, quantity, line_total_paise) VALUES (?, ?, ?, ?, ?, ?)",
                    (order_id, item_id, item["name"], item["price_paise"], quantity, line_total),
                )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
    with connection() as conn:
        return order_payload(conn, order_id)


@app.get("/api/v1/orders/{order_id}")
def track_order(order_id: str) -> dict:
    with connection() as conn:
        return order_payload(conn, order_id)


def admin_orders_for_restaurant(conn: sqlite3.Connection, restaurant: str, status: str | None, limit: int) -> list[dict]:
    venue = conn.execute("SELECT id FROM restaurants WHERE slug = ?", (restaurant,)).fetchone()
    if not venue:
        raise HTTPException(status_code=404, detail="Restaurant not found.")
    sql = "SELECT id FROM orders WHERE restaurant_id = ?"
    params: list[object] = [venue["id"]]
    if status:
        if status not in STATUSES:
            raise HTTPException(status_code=422, detail="Unknown order status.")
        sql += " AND status = ?"
        params.append(status)
    sql += " ORDER BY created_at DESC LIMIT ?"
    params.append(limit)
    ids = conn.execute(sql, params).fetchall()
    return [order_payload(conn, row["id"]) for row in ids]


@app.get("/api/v1/admin/orders", dependencies=[Depends(admin_guard)])
def admin_orders(
    restaurant: str = Query(default=RESTAURANT_SLUG, min_length=1, max_length=80),
    status: str | None = Query(default=None),
    limit: int = Query(default=60, ge=1, le=200),
) -> dict:
    with connection() as conn:
        return {"orders": admin_orders_for_restaurant(conn, restaurant, status, limit)}


@app.patch("/api/v1/admin/orders/{order_id}/status", dependencies=[Depends(admin_guard)])
def update_order_status(order_id: str, update: StatusUpdate) -> dict:
    with connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            order = conn.execute("SELECT status FROM orders WHERE id = ?", (order_id,)).fetchone()
            if not order:
                raise HTTPException(status_code=404, detail="Order not found.")
            current = order["status"]
            if update.status not in NEXT_STATUSES[current]:
                raise HTTPException(status_code=409, detail=f"Cannot move an order from {current} to {update.status}.")
            conn.execute("UPDATE orders SET status = ?, updated_at = ? WHERE id = ?", (update.status, now_iso(), order_id))
            conn.commit()
        except Exception:
            conn.rollback()
            raise
    with connection() as conn:
        return order_payload(conn, order_id)


@app.get("/api/v1/admin/summary", dependencies=[Depends(admin_guard)])
def admin_summary(restaurant: str = Query(default=RESTAURANT_SLUG, min_length=1, max_length=80)) -> dict:
    with connection() as conn:
        venue = conn.execute("SELECT id FROM restaurants WHERE slug = ?", (restaurant,)).fetchone()
        if not venue:
            raise HTTPException(status_code=404, detail="Restaurant not found.")
        counts = conn.execute(
            "SELECT status, COUNT(*) AS count FROM orders WHERE restaurant_id = ? GROUP BY status", (venue["id"],)
        ).fetchall()
        today = datetime.now(APP_TIMEZONE).date().isoformat()
        totals = conn.execute(
            "SELECT COUNT(*) AS count, COALESCE(SUM(total_paise), 0) AS revenue FROM orders WHERE restaurant_id = ? AND substr(created_at, 1, 10) = ? AND status != 'cancelled'",
            (venue["id"], today),
        ).fetchone()
        menu_count = conn.execute("SELECT COUNT(*) FROM menu_items WHERE restaurant_id = ? AND is_available = 1", (venue["id"],)).fetchone()[0]
    return {"status_counts": {row["status"]: row["count"] for row in counts}, "today_orders": totals["count"],
            "today_revenue": money(totals["revenue"]), "available_menu_items": menu_count}


@app.get("/api/v1/admin/menu", dependencies=[Depends(admin_guard)])
def admin_menu(restaurant: str = Query(default=RESTAURANT_SLUG, min_length=1, max_length=80)) -> dict:
    with connection() as conn:
        venue = conn.execute("SELECT id FROM restaurants WHERE slug = ?", (restaurant,)).fetchone()
        if not venue:
            raise HTTPException(status_code=404, detail="Restaurant not found.")
        rows = conn.execute("SELECT id, category, name, price_paise, is_available FROM menu_items WHERE restaurant_id = ? ORDER BY sort_order", (venue["id"],)).fetchall()
    return {"items": [{"id": r["id"], "category": r["category"], "name": r["name"], "price": money(r["price_paise"]), "is_available": bool(r["is_available"])} for r in rows]}
