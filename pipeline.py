"""Complete scraping -> storage -> drop detection -> alerting pipeline."""

from __future__ import annotations

import threading
import time
from collections import deque
from typing import Any

from crawler_ai import scrape_product_with_store
from database import Database, utc_now_iso
from notifier import format_drop_telegram_message, send_email_alert, send_telegram_message
from scraper import cache_product_image


class PipelineRunner:
    """Orchestrates Amazon.sa scraping, SQLite persistence, drop analysis, and alerts."""

    STAGES = ("trigger", "scrape", "database", "analyze", "notify")

    def __init__(self, db: Database) -> None:
        self.db = db
        self._run_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._live_logs: deque[dict[str, str]] = deque(maxlen=40)
        self._state: dict[str, Any] = {
            "running": False,
            "current_stage": "idle",
            "stage_statuses": {s: "idle" for s in self.STAGES},
            "detail": "Waiting for next scheduled check or manual trigger",
            "last_run_at": None,
            "last_status": "idle",
        }

    def get_live_state(self) -> dict[str, Any]:
        with self._state_lock:
            return {
                **self._state,
                "stage_statuses": dict(self._state["stage_statuses"]),
                "logs": list(self._live_logs),
            }

    def _log(self, level: str, stage: str, message: str) -> None:
        with self._state_lock:
            self._live_logs.appendleft(
                {
                    "timestamp": utc_now_iso(),
                    "level": level,
                    "stage": stage,
                    "message": message,
                }
            )

    def _set_stage(self, stage: str, status: str, detail: str) -> None:
        with self._state_lock:
            self._state["current_stage"] = stage
            if stage in self._state["stage_statuses"]:
                self._state["stage_statuses"][stage] = status
            self._state["detail"] = detail

    def _reset_stages(self, trigger_type: str) -> None:
        with self._state_lock:
            self._state["running"] = True
            self._state["current_stage"] = "trigger"
            self._state["stage_statuses"] = {s: "pending" for s in self.STAGES}
            self._state["stage_statuses"]["trigger"] = "success"
            self._state["detail"] = f"Pipeline triggered ({trigger_type})"

    def _finish_live_state(self, overall_status: str, detail: str) -> None:
        with self._state_lock:
            self._state["running"] = False
            self._state["current_stage"] = "idle"
            self._state["last_run_at"] = utc_now_iso()
            self._state["last_status"] = overall_status
            self._state["detail"] = detail

    def _evaluate_and_notify(
        self,
        product: dict[str, Any],
        previous_price: float | None,
        new_price: float,
        is_test: bool = False,
    ) -> tuple[bool, int]:
        """Evaluate price drop / target conditions and dispatch Telegram + Email alerts."""
        settings = self.db.get_settings()
        threshold_pct = float(product.get("drop_threshold_pct") or 1.0)
        target_price = product.get("target_price")
        notify_target = settings.get("notify_on_target_hit", "true").lower() == "true"

        reasons: list[str] = []
        drop_pct = 0.0
        if previous_price is not None and previous_price > 0 and new_price < previous_price:
            drop_pct = ((previous_price - new_price) / previous_price) * 100.0
            if drop_pct >= threshold_pct or is_test:
                reasons.append(f"Price Dropped {drop_pct:.2f}%")

        if notify_target and target_price is not None and new_price <= float(target_price):
            if previous_price is None or previous_price > float(target_price) or is_test:
                reasons.append(f"Target Price SAR {float(target_price):,.2f} Reached")

        if not reasons:
            return False, 0

        baseline = previous_price if (previous_price is not None and previous_price > new_price) else new_price
        reason_text = " & ".join(reasons)
        html_msg = format_drop_telegram_message(
            product=product,
            old_price=baseline,
            new_price=new_price,
            reason=reason_text,
            is_test=is_test,
        )

        alerts_sent = 0
        if settings.get("telegram_enabled", "true").lower() == "true":
            ok, err = send_telegram_message(
                bot_token=settings.get("telegram_bot_token", ""),
                chat_id=settings.get("telegram_chat_id", ""),
                html_text=html_msg,
            )
            self.db.record_alert(
                product_id=product["id"],
                channel="telegram",
                old_price=baseline,
                new_price=new_price,
                message=f"{reason_text}: {product['title']}",
                status="sent" if ok else "failed",
                error_message=err,
            )
            if ok:
                alerts_sent += 1
                self._log("success", "notify", f"Telegram alert sent for {product['asin']} (SAR {new_price:,.2f})")
            else:
                self._log("error", "notify", f"Telegram alert failed for {product['asin']}: {err}")

        if settings.get("email_enabled", "false").lower() == "true":
            plain_body = (
                f"{reason_text}\n\n"
                f"Product: {product['title']} ({product['asin']})\n"
                f"Old Price: SAR {baseline:,.2f}\n"
                f"New Price: SAR {new_price:,.2f}\n"
                f"URL: {product['url']}\n"
            )
            ok, err = send_email_alert(
                settings=settings,
                subject=f"[Amazon.sa Alert] {reason_text} - {product['asin']}",
                body_text=plain_body,
            )
            self.db.record_alert(
                product_id=product["id"],
                channel="email",
                old_price=baseline,
                new_price=new_price,
                message=f"{reason_text}: {product['title']}",
                status="sent" if ok else "failed",
                error_message=err,
            )
            if ok:
                alerts_sent += 1
                self._log("success", "notify", f"Email alert sent for {product['asin']}")
            else:
                self._log("error", "notify", f"Email alert failed for {product['asin']}: {err}")

        return True, alerts_sent

    def run_all(self, trigger_type: str = "manual") -> dict[str, Any]:
        """Run the full 5-stage pipeline across all active tracked products."""
        if not self._run_lock.acquire(blocking=False):
            return {"started": False, "reason": "Pipeline is already running."}

        started_ts = time.perf_counter()
        run_id = self.db.start_pipeline_run(trigger_type)
        self._reset_stages(trigger_type)
        self._log("info", "trigger", f"Pipeline run #{run_id} started via {trigger_type}")

        products = self.db.list_products(active_only=True)
        checked = len(products)
        succeeded = 0
        drops_detected = 0
        alerts_sent = 0
        errors: list[str] = []

        try:
            self._set_stage("scrape", "running", f"Scraping {checked} product(s) across stores...")
            scraped_results: list[tuple[dict[str, Any], Any]] = []

            for idx, product in enumerate(products):
                if idx > 0:
                    time.sleep(0.8)
                try:
                    store_domain = product.get("store_domain") or "amazon.sa"
                    store = self.db.get_store_by_domain(store_domain)
                    self._set_stage("scrape", "running", f"Crawling {product['asin']} ({store_domain})...")
                    scraped = scrape_product_with_store(product["url"], store)
                    scraped_results.append((product, scraped))
                    succeeded += 1
                    self._log(
                        "success",
                        "scrape",
                        f"{scraped.asin}: {scraped.currency} {scraped.price:,.2f} ({scraped.availability})",
                    )
                except Exception as exc:
                    err_msg = str(exc)
                    errors.append(f"{product['asin']}: {err_msg}")
                    self._log("error", "scrape", err_msg)

            self._set_stage(
                "scrape",
                "success" if succeeded > 0 else "failed",
                f"Crawled {succeeded}/{checked} products",
            )

            # Stage 3: Write to SQLite
            self._set_stage("database", "running", "Saving price snapshots to local SQLite...")
            persisted: list[tuple[dict[str, Any], float | None, float]] = []
            for product, scraped in scraped_results:
                prev_row = self.db.get_latest_price(product["id"], include_simulated=False)
                prev_price = float(prev_row["price"]) if prev_row else None

                local_img = cache_product_image(scraped.asin, scraped.image_url)
                updated_prod = self.db.update_product(
                    product["id"],
                    {
                        "title": scraped.title,
                        "url": scraped.url,
                        "image_url": local_img or scraped.image_url,
                        "currency": scraped.currency,
                        "rating": scraped.rating,
                        "review_count": scraped.review_count,
                        "availability": scraped.availability,
                    },
                )
                self.db.record_price(
                    product_id=product["id"],
                    price=scraped.price,
                    list_price=scraped.list_price,
                    currency=scraped.currency,
                    availability=scraped.availability,
                    source="live",
                )
                persisted.append((updated_prod or product, prev_price, scraped.price))
            self._set_stage("database", "success", f"Stored {len(persisted)} snapshot(s) in SQLite")
            self._log("info", "database", f"Persisted {len(persisted)} live price records to SQLite")

            # Stage 4: Drop Analysis
            self._set_stage("analyze", "running", "Evaluating price drops and target thresholds...")
            drop_candidates: list[tuple[dict[str, Any], float | None, float]] = []
            for product, prev_price, new_price in persisted:
                threshold_pct = float(product.get("drop_threshold_pct") or 1.0)
                target_price = product.get("target_price")
                is_drop = prev_price is not None and prev_price > 0 and ((prev_price - new_price) / prev_price * 100.0) >= threshold_pct
                is_target = target_price is not None and new_price <= float(target_price) and (prev_price is None or prev_price > float(target_price))
                if is_drop or is_target:
                    drops_detected += 1
                    drop_candidates.append((product, prev_price, new_price))
            self._set_stage(
                "analyze",
                "success",
                f"Analyzed {len(persisted)} item(s); {drops_detected} drop/target event(s)",
            )

            # Stage 5: Notifications
            if drop_candidates:
                self._set_stage("notify", "running", f"Sending alerts for {len(drop_candidates)} price drop(s)...")
                for product, prev_price, new_price in drop_candidates:
                    _, sent = self._evaluate_and_notify(product, prev_price, new_price, is_test=False)
                    alerts_sent += sent
                self._set_stage("notify", "success", f"Dispatched {alerts_sent} alert(s)")
            else:
                self._set_stage("notify", "success", "No price drops exceeding threshold; alerts idle")
                self._log("info", "notify", "All prices checked; no drops exceeded alert threshold")

            duration_ms = int((time.perf_counter() - started_ts) * 1000)
            if succeeded == checked and checked > 0:
                status = "completed"
            elif succeeded > 0:
                status = "partial"
            else:
                status = "failed"

            summary = (
                f"Checked {checked}, succeeded {succeeded}, drops {drops_detected}, alerts {alerts_sent}"
                + (f" | Errors: {'; '.join(errors)}" if errors else "")
            )
            self.db.finish_pipeline_run(
                run_id=run_id,
                status=status,
                products_checked=checked,
                products_succeeded=succeeded,
                drops_detected=drops_detected,
                alerts_sent=alerts_sent,
                duration_ms=duration_ms,
                summary=summary,
            )
            self._finish_live_state(status, f"Last run {status} in {duration_ms} ms")
            return {
                "started": True,
                "run_id": run_id,
                "status": status,
                "products_checked": checked,
                "products_succeeded": succeeded,
                "drops_detected": drops_detected,
                "alerts_sent": alerts_sent,
                "duration_ms": duration_ms,
                "errors": errors,
            }
        finally:
            self._run_lock.release()

    def scrape_product_now(self, product_id: int) -> dict[str, Any]:
        """Scrape a single product immediately and persist its snapshot."""
        product = self.db.get_product(product_id)
        if not product:
            raise ValueError(f"Product {product_id} not found")

        with self._run_lock:
            started_ts = time.perf_counter()
            run_id = self.db.start_pipeline_run("single_product")
            self._reset_stages("single_product")
            self._set_stage("scrape", "running", f"Crawling {product['asin']}...")
            try:
                store = self.db.get_store_by_domain(product.get("store_domain") or "amazon.sa")
                scraped = scrape_product_with_store(product["url"], store)
                self._set_stage("scrape", "success", f"Fetched {scraped.asin}: SAR {scraped.price:,.2f}")
                self._set_stage("database", "running", "Writing snapshot to SQLite...")
                prev_row = self.db.get_latest_price(product["id"], include_simulated=False)
                prev_price = float(prev_row["price"]) if prev_row else None
                local_img = cache_product_image(scraped.asin, scraped.image_url)
                updated = self.db.update_product(
                    product["id"],
                    {
                        "title": scraped.title,
                        "url": scraped.url,
                        "image_url": local_img or scraped.image_url,
                        "currency": scraped.currency,
                        "rating": scraped.rating,
                        "review_count": scraped.review_count,
                        "availability": scraped.availability,
                    },
                )
                entry = self.db.record_price(
                    product_id=product["id"],
                    price=scraped.price,
                    list_price=scraped.list_price,
                    currency=scraped.currency,
                    availability=scraped.availability,
                    source="live",
                )
                self._set_stage("database", "success", "Snapshot saved")
                self._set_stage("analyze", "running", "Checking thresholds...")
                dropped, sent = self._evaluate_and_notify(updated or product, prev_price, scraped.price, is_test=False)
                self._set_stage("analyze", "success", "Threshold evaluation complete")
                self._set_stage("notify", "success", f"Sent {sent} alert(s)" if sent else "No alert triggered")
                duration_ms = int((time.perf_counter() - started_ts) * 1000)
                self.db.finish_pipeline_run(
                    run_id=run_id,
                    status="completed",
                    products_checked=1,
                    products_succeeded=1,
                    drops_detected=1 if dropped else 0,
                    alerts_sent=sent,
                    duration_ms=duration_ms,
                    summary=f"Single scrape {scraped.asin}: SAR {scraped.price:,.2f}",
                )
                self._finish_live_state("completed", f"Scraped {scraped.asin} in {duration_ms} ms")
                self._log("success", "scrape", f"Manual scrape {scraped.asin}: SAR {scraped.price:,.2f}")
                return {"product": updated, "entry": entry, "alerts_sent": sent}
            except Exception as exc:
                duration_ms = int((time.perf_counter() - started_ts) * 1000)
                self._set_stage("scrape", "failed", str(exc))
                self.db.finish_pipeline_run(
                    run_id=run_id,
                    status="failed",
                    products_checked=1,
                    products_succeeded=0,
                    drops_detected=0,
                    alerts_sent=0,
                    duration_ms=duration_ms,
                    summary=str(exc),
                )
                self._finish_live_state("failed", str(exc))
                self._log("error", "scrape", str(exc))
                raise

    def simulate_drop_test(self, product_id: int, drop_pct: float = 8.0) -> dict[str, Any]:
        """Record a clearly labeled test_drop point and dispatch a real Telegram/Email alert."""
        product = self.db.get_product(product_id)
        if not product:
            raise ValueError(f"Product {product_id} not found")

        latest = self.db.get_latest_price(product_id)
        base_price = float(latest["price"]) if latest else float(product.get("target_price") or 1000.0)
        sim_price = round(base_price * (1.0 - max(1.0, min(drop_pct, 50.0)) / 100.0), 2)

        with self._run_lock:
            started_ts = time.perf_counter()
            run_id = self.db.start_pipeline_run("test_drop")
            self._reset_stages("test_drop")
            self._set_stage("scrape", "success", f"Baseline price SAR {base_price:,.2f} loaded")
            self._set_stage("database", "running", "Recording test_drop event in SQLite...")
            entry = self.db.record_price(
                product_id=product_id,
                price=sim_price,
                list_price=base_price,
                currency=product.get("currency", "SAR"),
                availability=product.get("availability", "In Stock"),
                source="test_drop",
            )
            self._set_stage("database", "success", f"Saved test_drop SAR {sim_price:,.2f}")
            self._set_stage("analyze", "success", f"Detected -{drop_pct:.1f}% simulated drop")
            self._set_stage("notify", "running", "Sending real Telegram/Email alert...")
            _, sent = self._evaluate_and_notify(product, base_price, sim_price, is_test=True)
            self._set_stage("notify", "success" if sent > 0 else "failed", f"Sent {sent} test alert(s)")
            duration_ms = int((time.perf_counter() - started_ts) * 1000)
            self.db.finish_pipeline_run(
                run_id=run_id,
                status="completed",
                products_checked=1,
                products_succeeded=1,
                drops_detected=1,
                alerts_sent=sent,
                duration_ms=duration_ms,
                summary=f"Test drop {product['asin']}: SAR {base_price:,.2f} -> SAR {sim_price:,.2f}",
            )
            self._finish_live_state("completed", f"Test drop alert dispatched in {duration_ms} ms")
            return {
                "entry": entry,
                "old_price": base_price,
                "new_price": sim_price,
                "alerts_sent": sent,
            }
