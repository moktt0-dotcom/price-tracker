"""Local HTTP API and static dashboard server for Amazon.sa Price Tracker."""

from __future__ import annotations

import argparse
import gzip
import json
import mimetypes
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from config import DEFAULT_HOST, DEFAULT_PORT, STATIC_DIR
from crawler_ai import extract_domain, learn_store_with_crawl4ai, make_item_code
from database import Database
from notifier import send_telegram_message
from pipeline import PipelineRunner
from scheduler import PipelineScheduler
from scraper import cache_product_image, normalize_amazon_sa_url


class TrackerContext:
    def __init__(self) -> None:
        self.db = Database()
        self.pipeline = PipelineRunner(self.db)
        self.scheduler = PipelineScheduler(self.db, self.pipeline)


def _mask_settings(settings: dict[str, str]) -> dict[str, str]:
    masked = dict(settings)
    token = masked.get("telegram_bot_token", "")
    if len(token) > 12:
        masked["telegram_bot_token_masked"] = f"{token[:10]}...{token[-4:]}"
    else:
        masked["telegram_bot_token_masked"] = "***" if token else ""
    if masked.get("smtp_password"):
        masked["smtp_password"] = "********"
    if masked.get("llm_api_key"):
        masked["llm_api_key"] = "********"
    return masked


def build_dashboard_payload(ctx: TrackerContext, include_simulated: bool = True) -> dict[str, Any]:
    stores = ctx.db.list_stores()
    products = ctx.db.list_products()
    enriched_products = []
    for prod in products:
        stats = ctx.db.get_product_stats(prod["id"])
        enriched_products.append({**prod, "stats": stats})

    history = ctx.db.get_price_history(limit=1000, include_simulated=include_simulated)
    alerts = ctx.db.list_alerts(limit=100)
    runs = ctx.db.list_pipeline_runs(limit=50)
    db_info = ctx.db.get_db_overview()
    scheduler_state = ctx.scheduler.get_status()
    pipeline_state = ctx.pipeline.get_live_state()
    settings = _mask_settings(ctx.db.get_settings())

    return {
        "stores": stores,
        "products": enriched_products,
        "price_history": history,
        "alerts": alerts,
        "pipeline_runs": runs,
        "db_overview": db_info,
        "scheduler": scheduler_state,
        "pipeline": pipeline_state,
        "settings": settings,
    }


class RobustHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 64


class TrackerHandler(BaseHTTPRequestHandler):
    ctx: TrackerContext  # attached by factory
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args: Any) -> None:
        # Keep console output clean and concise
        return

    def _safe_write(self, data: bytes) -> None:
        try:
            view = memoryview(data)
            chunk_size = 65536
            for offset in range(0, len(data), chunk_size):
                self.wfile.write(view[offset : offset + chunk_size])
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def _send_json(self, status: int, data: Any) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self._safe_write(raw)

    def _send_text(self, status: int, content: str, content_type: str, filename: str | None = None) -> None:
        raw = content.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self._safe_write(raw)

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def _serve_static(self, rel_path: str) -> None:
        clean = rel_path.lstrip("/") or "index.html"
        target = (STATIC_DIR / clean).resolve()
        if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
            return
        mime, _ = mimetypes.guess_type(str(target))
        data = target.read_bytes()
        accept_enc = self.headers.get("Accept-Encoding", "").lower()
        use_gzip = "gzip" in accept_enc and target.suffix.lower() in {".js", ".css", ".html", ".svg"}
        if use_gzip:
            data = gzip.compress(data, compresslevel=6)
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", mime or "application/octet-stream")
        if use_gzip:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(data)))
        if clean.startswith(("vendor/", "cache/")):
            self.send_header("Cache-Control", "public, max-age=86400")
        else:
            self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self._safe_write(data)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == "/api/dashboard":
            include_sim = qs.get("include_simulated", ["true"])[0].lower() != "false"
            self._send_json(HTTPStatus.OK, build_dashboard_payload(self.ctx, include_simulated=include_sim))
            return

        if path == "/api/status":
            self._send_json(
                HTTPStatus.OK,
                {
                    "scheduler": self.ctx.scheduler.get_status(),
                    "pipeline": self.ctx.pipeline.get_live_state(),
                },
            )
            return

        m_export = re.fullmatch(r"/api/export/(products|price_history|alerts|pipeline_runs)", path)
        if m_export:
            table = m_export.group(1)
            csv_data = self.ctx.db.export_table_csv(table)
            self._send_text(
                HTTPStatus.OK,
                csv_data,
                "text/csv; charset=utf-8",
                filename=f"{table}.csv",
            )
            return

        if path.startswith("/api/"):
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "API endpoint not found"})
            return

        self._serve_static(path)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            body = self._read_json_body()
        except Exception:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON payload"})
            return

        try:
            if path == "/api/pipeline/run":
                sync = bool(body.get("sync", False))
                if sync:
                    result = self.ctx.pipeline.run_all(trigger_type="manual")
                    self._send_json(HTTPStatus.OK, result)
                else:
                    started = self.ctx.scheduler.trigger_now_async(trigger_type="manual")
                    self._send_json(HTTPStatus.ACCEPTED, {"started": started})
                return

            if path == "/api/stores/crawl-learn":
                store_url = str(body.get("store_url", "")).strip()
                sample_url = str(body.get("sample_product_url", "")).strip()
                store_name = str(body.get("store_name", "")).strip()
                currency = str(body.get("currency", "SAR") or "SAR").strip().upper()
                save_store = bool(body.get("save", True))
                track_sample = bool(body.get("track_sample", True))

                if not (store_url or sample_url):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Provide a store URL or sample product URL."})
                    return

                settings = self.ctx.db.get_settings()
                learned = learn_store_with_crawl4ai(
                    store_url=store_url or sample_url,
                    store_name=store_name,
                    sample_product_url=sample_url,
                    currency=currency,
                    llm_api_key=settings.get("llm_api_key", ""),
                    llm_model=settings.get("llm_provider_model", "replicate/openai/gpt-5.6-sol"),
                )

                store_rec = None
                tracked_prod = None
                if save_store:
                    palette = ["#4F46E5", "#0EA5E9", "#10B981", "#EC4899", "#F59E0B", "#8B5CF6"]
                    existing_stores = self.ctx.db.list_stores()
                    color = "#F97316" if "amazon." in learned.domain else palette[len(existing_stores) % len(palette)]
                    store_rec = self.ctx.db.upsert_store(
                        name=learned.name,
                        domain=learned.domain,
                        base_url=learned.base_url,
                        currency=learned.currency,
                        color=color,
                        pattern=learned.pattern,
                    )
                    if track_sample and learned.sample_product:
                        sp = learned.sample_product
                        local_img = cache_product_image(sp.asin, sp.image_url)
                        tracked_prod = self.ctx.db.add_product(
                            asin=sp.asin,
                            url=sp.url,
                            title=sp.title,
                            image_url=local_img or sp.image_url,
                            currency=sp.currency,
                            availability=sp.availability,
                            store_id=store_rec["id"],
                            store_domain=store_rec["domain"],
                        )
                        self.ctx.db.record_price(
                            product_id=tracked_prod["id"],
                            price=sp.price,
                            currency=sp.currency,
                            availability=sp.availability,
                            source="live",
                        )

                self._send_json(
                    HTTPStatus.OK,
                    {
                        "store": store_rec or {
                            "name": learned.name,
                            "domain": learned.domain,
                            "base_url": learned.base_url,
                            "currency": learned.currency,
                            "pattern": learned.pattern,
                        },
                        "sample_product": {
                            "asin": learned.sample_product.asin,
                            "url": learned.sample_product.url,
                            "title": learned.sample_product.title,
                            "price": learned.sample_product.price,
                            "currency": learned.sample_product.currency,
                            "availability": learned.sample_product.availability,
                            "image_url": learned.sample_product.image_url,
                        },
                        "discovered_from_homepage": learned.discovered_from_homepage,
                        "tracked_product": tracked_prod,
                    },
                )
                return

            if path == "/api/products":
                raw_url = str(body.get("url", "")).strip()
                domain, _ = extract_domain(raw_url)
                target_price = body.get("target_price")
                drop_pct = float(body.get("drop_threshold_pct") or 1.0)
                title = str(body.get("title", "")).strip()

                if "amazon.sa" in domain:
                    item_code, canonical = normalize_amazon_sa_url(raw_url)
                else:
                    canonical = raw_url if raw_url.startswith(("http://", "https://")) else f"https://{raw_url}"
                    item_code = make_item_code(canonical, domain)

                store = self.ctx.db.get_store_by_domain(domain)
                auto_learned_store = False

                # If store doesn't exist yet, use Crawl4AI to learn the store pattern and create it!
                if not store:
                    settings = self.ctx.db.get_settings()
                    learned = learn_store_with_crawl4ai(
                        store_url=canonical,
                        sample_product_url=canonical,
                        llm_api_key=settings.get("llm_api_key", ""),
                        llm_model=settings.get("llm_provider_model", "replicate/openai/gpt-5.6-sol"),
                    )
                    palette = ["#4F46E5", "#0EA5E9", "#10B981", "#EC4899", "#F59E0B", "#8B5CF6"]
                    existing_stores = self.ctx.db.list_stores()
                    store = self.ctx.db.upsert_store(
                        name=learned.name,
                        domain=learned.domain,
                        base_url=learned.base_url,
                        currency=learned.currency,
                        color=palette[len(existing_stores) % len(palette)],
                        pattern=learned.pattern,
                    )
                    auto_learned_store = True
                    sp = learned.sample_product
                    local_img = cache_product_image(sp.asin, sp.image_url)
                    prod = self.ctx.db.add_product(
                        asin=sp.asin,
                        url=sp.url,
                        title=title or sp.title,
                        target_price=float(target_price) if target_price not in (None, "") else None,
                        drop_threshold_pct=drop_pct,
                        image_url=local_img or sp.image_url,
                        currency=sp.currency,
                        availability=sp.availability,
                        store_id=store["id"],
                        store_domain=store["domain"],
                    )
                    self.ctx.db.record_price(
                        product_id=prod["id"],
                        price=sp.price,
                        currency=sp.currency,
                        availability=sp.availability,
                        source="live",
                    )
                    self._send_json(
                        HTTPStatus.CREATED,
                        {
                            "product": prod,
                            "scraped": True,
                            "auto_learned_store": store["name"],
                        },
                    )
                    return

                prod = self.ctx.db.add_product(
                    asin=item_code,
                    url=canonical,
                    title=title or f"{store['name']} Item {item_code}",
                    target_price=float(target_price) if target_price not in (None, "") else None,
                    drop_threshold_pct=drop_pct,
                    currency=store.get("currency", "SAR"),
                    store_id=store["id"],
                    store_domain=store["domain"],
                )
                try:
                    scrape_res = self.ctx.pipeline.scrape_product_now(prod["id"])
                    self._send_json(
                        HTTPStatus.CREATED,
                        {
                            "product": scrape_res["product"],
                            "scraped": True,
                            "auto_learned_store": auto_learned_store,
                        },
                    )
                except Exception as exc:
                    self._send_json(
                        HTTPStatus.CREATED,
                        {"product": prod, "scraped": False, "warning": str(exc)},
                    )
                return

            m_scrape = re.fullmatch(r"/api/products/(\d+)/scrape", path)
            if m_scrape:
                pid = int(m_scrape.group(1))
                res = self.ctx.pipeline.scrape_product_now(pid)
                self._send_json(HTTPStatus.OK, res)
                return

            m_sim = re.fullmatch(r"/api/products/(\d+)/simulate-drop", path)
            if m_sim:
                pid = int(m_sim.group(1))
                drop_pct = float(body.get("drop_pct", 8.0))
                res = self.ctx.pipeline.simulate_drop_test(pid, drop_pct=drop_pct)
                self._send_json(HTTPStatus.OK, res)
                return

            if path == "/api/scheduler":
                enabled = body.get("enabled")
                interval_seconds = body.get("interval_seconds")
                state = self.ctx.scheduler.configure(
                    enabled=bool(enabled) if enabled is not None else None,
                    interval_seconds=int(interval_seconds) if interval_seconds is not None else None,
                )
                self._send_json(HTTPStatus.OK, state)
                return

            if path == "/api/alerts/test-telegram":
                settings = self.ctx.db.get_settings()
                token = str(body.get("bot_token") or settings.get("telegram_bot_token", "")).strip()
                chat_id = str(body.get("chat_id") or settings.get("telegram_chat_id", "")).strip()
                msg = (
                    "✅ <b>Amazon.sa PricePulse Connected!</b>\n\n"
                    "Your local SQLite pipeline &amp; scheduled price-drop alerts are active and ready."
                )
                ok, err = send_telegram_message(token, chat_id, msg)
                if ok:
                    self._send_json(HTTPStatus.OK, {"ok": True, "message": "Telegram test ping delivered!"})
                else:
                    self._send_json(HTTPStatus.BAD_GATEWAY, {"ok": False, "error": err})
                return

            if path == "/api/settings":
                allowed_keys = {
                    "telegram_enabled",
                    "telegram_bot_token",
                    "telegram_chat_id",
                    "email_enabled",
                    "smtp_host",
                    "smtp_port",
                    "smtp_user",
                    "smtp_password",
                    "email_to",
                    "notify_on_target_hit",
                    "scheduler_enabled",
                    "interval_seconds",
                    "llm_api_key",
                    "llm_provider_model",
                }
                updates = {}
                for k, v in body.items():
                    if k in allowed_keys:
                        if k in ("smtp_password", "llm_api_key") and v == "********":
                            continue
                        updates[k] = v
                updated = self.ctx.db.update_settings(updates)
                if "scheduler_enabled" in updates or "interval_seconds" in updates:
                    self.ctx.scheduler.configure()
                self._send_json(HTTPStatus.OK, _mask_settings(updated))
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "API endpoint not found"})
        except Exception as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})

    def do_PATCH(self) -> None:
        parsed = urlparse(self.path)
        m_prod = re.fullmatch(r"/api/products/(\d+)", parsed.path)
        if not m_prod:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "API endpoint not found"})
            return
        pid = int(m_prod.group(1))
        try:
            body = self._read_json_body()
            fields: dict[str, Any] = {}
            if "target_price" in body:
                tp = body["target_price"]
                fields["target_price"] = float(tp) if tp not in (None, "") else None
            if "drop_threshold_pct" in body:
                fields["drop_threshold_pct"] = float(body["drop_threshold_pct"])
            if "is_active" in body:
                fields["is_active"] = 1 if body["is_active"] else 0
            if "title" in body and str(body["title"]).strip():
                fields["title"] = str(body["title"]).strip()
            updated = self.ctx.db.update_product(pid, fields)
            if not updated:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Product not found"})
                return
            self._send_json(HTTPStatus.OK, updated)
        except Exception as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        m_prod = re.fullmatch(r"/api/products/(\d+)", parsed.path)
        if m_prod:
            pid = int(m_prod.group(1))
            ok = self.ctx.db.delete_product(pid)
            self._send_json(HTTPStatus.OK if ok else HTTPStatus.NOT_FOUND, {"deleted": ok})
            return

        m_store = re.fullmatch(r"/api/stores/(\d+)", parsed.path)
        if m_store:
            sid = int(m_store.group(1))
            ok = self.ctx.db.delete_store(sid)
            self._send_json(HTTPStatus.OK if ok else HTTPStatus.BAD_REQUEST, {"deleted": ok})
            return

        if parsed.path == "/api/price-history/simulated":
            with self.ctx.db._lock, self.ctx.db._connect() as conn:
                cur = conn.execute("DELETE FROM price_history WHERE source != 'live'")
                deleted = cur.rowcount
            self._send_json(HTTPStatus.OK, {"deleted": deleted})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "API endpoint not found"})


def make_handler(ctx: TrackerContext) -> type[TrackerHandler]:
    class BoundHandler(TrackerHandler):
        pass

    BoundHandler.ctx = ctx
    return BoundHandler


def main() -> None:
    parser = argparse.ArgumentParser(description="Amazon.sa Price Tracker Server")
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args()

    ctx = TrackerContext()
    ctx.scheduler.start(run_initial_if_empty=True)

    server = RobustHTTPServer((args.host, args.port), make_handler(ctx))
    print(f"Amazon.sa PricePulse running at http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        ctx.scheduler.stop()
        server.server_close()


if __name__ == "__main__":
    main()
