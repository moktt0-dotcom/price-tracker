"""Local SQLite database layer for Amazon.sa Price Tracker."""

from __future__ import annotations

import csv
import io
import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config import (
    DB_PATH,
    DEFAULT_INTERVAL_SECONDS,
    DEFAULT_LLM_MODEL,
    DEFAULT_PRODUCTS,
    DEFAULT_REPLICATE_API_TOKEN,
    DEFAULT_TELEGRAM_BOT_TOKEN,
    DEFAULT_TELEGRAM_CHAT_ID,
)


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class Database:
    """Thread-safe SQLite persistence for products, price history, alerts, and pipeline runs."""

    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_schema()
        self._seed_defaults()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS stores (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    domain TEXT UNIQUE NOT NULL,
                    base_url TEXT NOT NULL,
                    currency TEXT DEFAULT 'SAR',
                    color TEXT DEFAULT '#F97316',
                    pattern_json TEXT DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    asin TEXT UNIQUE NOT NULL,
                    url TEXT NOT NULL,
                    title TEXT NOT NULL,
                    image_url TEXT DEFAULT '',
                    currency TEXT DEFAULT 'SAR',
                    target_price REAL DEFAULT NULL,
                    drop_threshold_pct REAL DEFAULT 1.0,
                    rating REAL DEFAULT NULL,
                    review_count INTEGER DEFAULT NULL,
                    availability TEXT DEFAULT 'Unknown',
                    store_id INTEGER DEFAULT 1,
                    store_domain TEXT DEFAULT 'amazon.sa',
                    is_active INTEGER DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS price_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    product_id INTEGER NOT NULL,
                    price REAL NOT NULL,
                    list_price REAL DEFAULT NULL,
                    currency TEXT DEFAULT 'SAR',
                    availability TEXT DEFAULT 'Unknown',
                    source TEXT DEFAULT 'live',
                    scraped_at TEXT NOT NULL,
                    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_price_history_product_time
                    ON price_history(product_id, scraped_at);

                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    product_id INTEGER NOT NULL,
                    channel TEXT NOT NULL,
                    old_price REAL NOT NULL,
                    new_price REAL NOT NULL,
                    drop_amount REAL NOT NULL,
                    drop_pct REAL NOT NULL,
                    message TEXT NOT NULL,
                    status TEXT NOT NULL,
                    error_message TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_alerts_created_at
                    ON alerts(created_at DESC);

                CREATE TABLE IF NOT EXISTS pipeline_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trigger_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    products_checked INTEGER DEFAULT 0,
                    products_succeeded INTEGER DEFAULT 0,
                    drops_detected INTEGER DEFAULT 0,
                    alerts_sent INTEGER DEFAULT 0,
                    duration_ms INTEGER DEFAULT 0,
                    summary TEXT DEFAULT '',
                    started_at TEXT NOT NULL,
                    finished_at TEXT DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            # Safe migration for existing DBs
            cols = {r["name"] for r in conn.execute("PRAGMA table_info(products)").fetchall()}
            if "store_id" not in cols:
                conn.execute("ALTER TABLE products ADD COLUMN store_id INTEGER DEFAULT 1;")
            if "store_domain" not in cols:
                conn.execute("ALTER TABLE products ADD COLUMN store_domain TEXT DEFAULT 'amazon.sa';")

    def _seed_defaults(self) -> None:
        now = utc_now_iso()
        default_settings = {
            "scheduler_enabled": "true",
            "interval_seconds": str(DEFAULT_INTERVAL_SECONDS),
            "telegram_enabled": "true",
            "telegram_bot_token": DEFAULT_TELEGRAM_BOT_TOKEN,
            "telegram_chat_id": DEFAULT_TELEGRAM_CHAT_ID,
            "email_enabled": "false",
            "smtp_host": "",
            "smtp_port": "587",
            "smtp_user": "",
            "smtp_password": "",
            "email_to": "",
            "notify_on_target_hit": "true",
            "llm_provider_model": DEFAULT_LLM_MODEL,
            "llm_api_key": DEFAULT_REPLICATE_API_TOKEN,
        }
        with self._lock, self._connect() as conn:
            for key, val in default_settings.items():
                conn.execute(
                    "INSERT OR IGNORE INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
                    (key, val, now),
                )
            # Upgrade existing blank LLM settings to configured Replicate AI model
            cur_key = conn.execute("SELECT value FROM settings WHERE key = 'llm_api_key'").fetchone()
            if cur_key and not cur_key["value"] and DEFAULT_REPLICATE_API_TOKEN:
                conn.execute(
                    "UPDATE settings SET value = ?, updated_at = ? WHERE key = 'llm_api_key'",
                    (DEFAULT_REPLICATE_API_TOKEN, now),
                )
                conn.execute(
                    "UPDATE settings SET value = ?, updated_at = ? WHERE key = 'llm_provider_model'",
                    (DEFAULT_LLM_MODEL, now),
                )

            amazon_pattern = json.dumps(
                {
                    "title_selectors": ["#productTitle", "h1"],
                    "price_selectors": [
                        "#corePrice_feature_div .a-price .a-offscreen",
                        "#corePriceDisplay_desktop_feature_div .a-price.priceToPay .a-offscreen",
                        ".a-price .a-offscreen",
                    ],
                    "availability_selectors": ["#availability span", "#availability"],
                    "image_selectors": ["#landingImage", "#imgBlkFront"],
                    "uses_json_ld": False,
                    "uses_browser": False,
                    "learned_method": "preconfigured",
                    "learned_at": now,
                }
            )
            conn.execute(
                """
                INSERT OR IGNORE INTO stores (name, domain, base_url, currency, color, pattern_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                ("Amazon.sa", "amazon.sa", "https://www.amazon.sa", "SAR", "#F97316", amazon_pattern, now, now),
            )

            existing = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
            if existing == 0:
                for p in DEFAULT_PRODUCTS:
                    conn.execute(
                        """
                        INSERT INTO products (asin, url, title, target_price, drop_threshold_pct, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            p["asin"],
                            p["url"],
                            p["title"],
                            p["target_price"],
                            p["drop_threshold_pct"],
                            now,
                            now,
                        ),
                    )

    # --- Settings ---
    def get_settings(self) -> dict[str, str]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT key, value FROM settings").fetchall()
            return {r["key"]: r["value"] for r in rows}

    def update_settings(self, updates: dict[str, Any]) -> dict[str, str]:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            for key, value in updates.items():
                conn.execute(
                    """
                    INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at
                    """,
                    (str(key), str(value), now),
                )
        return self.get_settings()

    # --- Stores ---
    def list_stores(self) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT s.*, COUNT(p.id) AS product_count
                FROM stores s
                LEFT JOIN products p ON p.store_domain = s.domain
                GROUP BY s.id
                ORDER BY s.id ASC
                """
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                try:
                    d["pattern"] = json.loads(d.get("pattern_json") or "{}")
                except Exception:
                    d["pattern"] = {}
                out.append(d)
            return out

    def get_store_by_domain(self, domain: str) -> dict[str, Any] | None:
        clean = domain.lower().removeprefix("www.")
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM stores WHERE domain = ?", (clean,)).fetchone()
            if not row:
                return None
            d = dict(row)
            try:
                d["pattern"] = json.loads(d.get("pattern_json") or "{}")
            except Exception:
                d["pattern"] = {}
            return d

    def get_store(self, store_id: int) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM stores WHERE id = ?", (store_id,)).fetchone()
            if not row:
                return None
            d = dict(row)
            try:
                d["pattern"] = json.loads(d.get("pattern_json") or "{}")
            except Exception:
                d["pattern"] = {}
            return d

    def upsert_store(
        self,
        name: str,
        domain: str,
        base_url: str,
        currency: str = "SAR",
        color: str = "#4F46E5",
        pattern: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        clean_domain = domain.lower().removeprefix("www.")
        pat_str = json.dumps(pattern or {}, ensure_ascii=False)
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO stores (name, domain, base_url, currency, color, pattern_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(domain) DO UPDATE SET
                    name=excluded.name,
                    base_url=excluded.base_url,
                    currency=excluded.currency,
                    pattern_json=excluded.pattern_json,
                    updated_at=excluded.updated_at
                """,
                (name, clean_domain, base_url, currency, color, pat_str, now, now),
            )
        return self.get_store_by_domain(clean_domain)  # type: ignore[return-value]

    def delete_store(self, store_id: int) -> bool:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT domain FROM stores WHERE id = ?", (store_id,)).fetchone()
            if not row or row["domain"] == "amazon.sa":
                return False
            cur = conn.execute("DELETE FROM stores WHERE id = ?", (store_id,))
            return cur.rowcount > 0

    # --- Products ---
    def list_products(self, active_only: bool = False) -> list[dict[str, Any]]:
        query = "SELECT * FROM products"
        if active_only:
            query += " WHERE is_active = 1"
        query += " ORDER BY id ASC"
        with self._lock, self._connect() as conn:
            rows = conn.execute(query).fetchall()
            return [dict(r) for r in rows]

    def get_product(self, product_id: int) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
            return dict(row) if row else None

    def get_product_by_asin(self, asin: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM products WHERE asin = ?", (asin,)).fetchone()
            return dict(row) if row else None

    def add_product(
        self,
        asin: str,
        url: str,
        title: str,
        target_price: float | None = None,
        drop_threshold_pct: float = 1.0,
        image_url: str = "",
        currency: str = "SAR",
        rating: float | None = None,
        review_count: int | None = None,
        availability: str = "Unknown",
        store_id: int = 1,
        store_domain: str = "amazon.sa",
    ) -> dict[str, Any]:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO products (
                    asin, url, title, image_url, currency, target_price, drop_threshold_pct,
                    rating, review_count, availability, store_id, store_domain, is_active, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                ON CONFLICT(asin) DO UPDATE SET
                    url=excluded.url,
                    title=CASE WHEN excluded.title != '' THEN excluded.title ELSE products.title END,
                    store_id=excluded.store_id,
                    store_domain=excluded.store_domain,
                    is_active=1,
                    updated_at=excluded.updated_at
                """,
                (
                    asin,
                    url,
                    title,
                    image_url,
                    currency,
                    target_price,
                    drop_threshold_pct,
                    rating,
                    review_count,
                    availability,
                    store_id,
                    store_domain,
                    now,
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM products WHERE asin = ?", (asin,)).fetchone()
            return dict(row)

    def update_product(self, product_id: int, fields: dict[str, Any]) -> dict[str, Any] | None:
        allowed = {
            "title",
            "url",
            "image_url",
            "currency",
            "target_price",
            "drop_threshold_pct",
            "rating",
            "review_count",
            "availability",
            "store_id",
            "store_domain",
            "is_active",
        }
        clean = {k: v for k, v in fields.items() if k in allowed}
        if not clean:
            return self.get_product(product_id)
        clean["updated_at"] = utc_now_iso()
        assignments = ", ".join(f"{k} = ?" for k in clean)
        values = list(clean.values()) + [product_id]
        with self._lock, self._connect() as conn:
            conn.execute(f"UPDATE products SET {assignments} WHERE id = ?", values)
        return self.get_product(product_id)

    def delete_product(self, product_id: int) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
            return cur.rowcount > 0

    # --- Price History ---
    def get_latest_price(self, product_id: int, include_simulated: bool = True) -> dict[str, Any] | None:
        clause = "" if include_simulated else "AND source = 'live'"
        with self._lock, self._connect() as conn:
            row = conn.execute(
                f"""
                SELECT * FROM price_history
                WHERE product_id = ? {clause}
                ORDER BY scraped_at DESC, id DESC
                LIMIT 1
                """,
                (product_id,),
            ).fetchone()
            return dict(row) if row else None

    def get_previous_price(self, product_id: int, before_id: int | None = None) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            if before_id is not None:
                row = conn.execute(
                    """
                    SELECT * FROM price_history
                    WHERE product_id = ? AND id < ?
                    ORDER BY scraped_at DESC, id DESC
                    LIMIT 1
                    """,
                    (product_id, before_id),
                ).fetchone()
            else:
                row = conn.execute(
                    """
                    SELECT * FROM price_history
                    WHERE product_id = ?
                    ORDER BY scraped_at DESC, id DESC
                    LIMIT 1 OFFSET 1
                    """,
                    (product_id,),
                ).fetchone()
            return dict(row) if row else None

    def record_price(
        self,
        product_id: int,
        price: float,
        list_price: float | None = None,
        currency: str = "SAR",
        availability: str = "Unknown",
        source: str = "live",
        scraped_at: str | None = None,
    ) -> dict[str, Any]:
        ts = scraped_at or utc_now_iso()
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO price_history (product_id, price, list_price, currency, availability, source, scraped_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (product_id, float(price), list_price, currency, availability, source, ts),
            )
            row = conn.execute("SELECT * FROM price_history WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

    def get_price_history(
        self,
        product_id: int | None = None,
        limit: int = 500,
        include_simulated: bool = True,
    ) -> list[dict[str, Any]]:
        conditions = []
        params: list[Any] = []
        if product_id is not None:
            conditions.append("ph.product_id = ?")
            params.append(product_id)
        if not include_simulated:
            conditions.append("ph.source = 'live'")
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        params.append(limit)
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT ph.*, p.asin, p.title AS product_title
                FROM price_history ph
                JOIN products p ON p.id = ph.product_id
                {where}
                ORDER BY ph.scraped_at ASC, ph.id ASC
                LIMIT ?
                """,
                params,
            ).fetchall()
            return [dict(r) for r in rows]

    def get_product_stats(self, product_id: int) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            agg = conn.execute(
                """
                SELECT
                    COUNT(*) AS sample_count,
                    MIN(price) AS min_price,
                    MAX(price) AS max_price,
                    AVG(price) AS avg_price
                FROM price_history
                WHERE product_id = ?
                """,
                (product_id,),
            ).fetchone()
            latest = self.get_latest_price(product_id)
            previous = self.get_previous_price(product_id)
            first = conn.execute(
                "SELECT price, scraped_at FROM price_history WHERE product_id = ? ORDER BY scraped_at ASC, id ASC LIMIT 1",
                (product_id,),
            ).fetchone()

            current_price = latest["price"] if latest else None
            prev_price = previous["price"] if previous else None
            change_amount = round(current_price - prev_price, 2) if (current_price is not None and prev_price is not None) else 0.0
            change_pct = round((change_amount / prev_price) * 100, 2) if prev_price else 0.0

            return {
                "sample_count": agg["sample_count"] or 0,
                "min_price": round(agg["min_price"], 2) if agg["min_price"] is not None else None,
                "max_price": round(agg["max_price"], 2) if agg["max_price"] is not None else None,
                "avg_price": round(agg["avg_price"], 2) if agg["avg_price"] is not None else None,
                "current_price": current_price,
                "previous_price": prev_price,
                "list_price": latest["list_price"] if latest else None,
                "first_price": first["price"] if first else None,
                "last_scraped_at": latest["scraped_at"] if latest else None,
                "last_source": latest["source"] if latest else None,
                "change_amount": change_amount,
                "change_pct": change_pct,
            }

    # --- Alerts ---
    def record_alert(
        self,
        product_id: int,
        channel: str,
        old_price: float,
        new_price: float,
        message: str,
        status: str,
        error_message: str = "",
    ) -> dict[str, Any]:
        drop_amount = round(old_price - new_price, 2)
        drop_pct = round((drop_amount / old_price) * 100, 2) if old_price > 0 else 0.0
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO alerts (
                    product_id, channel, old_price, new_price, drop_amount, drop_pct,
                    message, status, error_message, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    product_id,
                    channel,
                    old_price,
                    new_price,
                    drop_amount,
                    drop_pct,
                    message,
                    status,
                    error_message,
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM alerts WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

    def list_alerts(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT a.*, p.asin, p.title AS product_title
                FROM alerts a
                JOIN products p ON p.id = a.product_id
                ORDER BY a.created_at DESC, a.id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    # --- Pipeline Runs ---
    def start_pipeline_run(self, trigger_type: str) -> int:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO pipeline_runs (trigger_type, status, started_at)
                VALUES (?, 'running', ?)
                """,
                (trigger_type, now),
            )
            return int(cur.lastrowid)

    def finish_pipeline_run(
        self,
        run_id: int,
        status: str,
        products_checked: int,
        products_succeeded: int,
        drops_detected: int,
        alerts_sent: int,
        duration_ms: int,
        summary: str,
    ) -> None:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                UPDATE pipeline_runs
                SET status = ?, products_checked = ?, products_succeeded = ?,
                    drops_detected = ?, alerts_sent = ?, duration_ms = ?,
                    summary = ?, finished_at = ?
                WHERE id = ?
                """,
                (
                    status,
                    products_checked,
                    products_succeeded,
                    drops_detected,
                    alerts_sent,
                    duration_ms,
                    summary,
                    now,
                    run_id,
                ),
            )

    def list_pipeline_runs(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM pipeline_runs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_db_overview(self) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            counts = {}
            for tbl in ("products", "price_history", "alerts", "pipeline_runs"):
                counts[tbl] = conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        size_bytes = self.db_path.stat().st_size if self.db_path.exists() else 0
        return {
            "db_path": str(self.db_path),
            "size_bytes": size_bytes,
            "counts": counts,
        }

    def export_table_csv(self, table: str) -> str:
        allowed = {"products", "price_history", "alerts", "pipeline_runs"}
        if table not in allowed:
            raise ValueError(f"Unsupported table: {table}")
        with self._lock, self._connect() as conn:
            rows = conn.execute(f"SELECT * FROM {table} ORDER BY id DESC LIMIT 2000").fetchall()
            if not rows:
                return ""
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(rows[0].keys())
            for r in rows:
                writer.writerow(tuple(r))
            return buf.getvalue()
