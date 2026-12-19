"""Background interval scheduler for automated Amazon.sa price checks."""

from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from database import Database
from pipeline import PipelineRunner


class PipelineScheduler:
    """Daemon thread scheduler with live countdown and dynamic interval updates."""

    def __init__(self, db: Database, pipeline: PipelineRunner) -> None:
        self.db = db
        self.pipeline = pipeline
        self._wakeup = threading.Event()
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._next_run_epoch: float | None = None

    def start(self, run_initial_if_empty: bool = True) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._schedule_next_from_settings()
        self._thread = threading.Thread(
            target=self._loop,
            args=(run_initial_if_empty,),
            name="PriceTrackerScheduler",
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        self._wakeup.set()

    def _get_config(self) -> tuple[bool, int]:
        settings = self.db.get_settings()
        enabled = settings.get("scheduler_enabled", "true").lower() == "true"
        try:
            interval = max(30, int(settings.get("interval_seconds", "1800")))
        except ValueError:
            interval = 1800
        return enabled, interval

    def _schedule_next_from_settings(self) -> None:
        enabled, interval = self._get_config()
        with self._lock:
            self._next_run_epoch = time.time() + interval if enabled else None

    def configure(self, enabled: bool | None = None, interval_seconds: int | None = None) -> dict[str, Any]:
        updates: dict[str, str] = {}
        if enabled is not None:
            updates["scheduler_enabled"] = "true" if enabled else "false"
        if interval_seconds is not None:
            updates["interval_seconds"] = str(max(30, int(interval_seconds)))
        if updates:
            self.db.update_settings(updates)
        self._schedule_next_from_settings()
        self._wakeup.set()
        return self.get_status()

    def trigger_now_async(self, trigger_type: str = "manual") -> bool:
        """Launch a pipeline run in a background worker thread and reset countdown."""
        self._schedule_next_from_settings()
        self._wakeup.set()
        if self.pipeline.get_live_state()["running"]:
            return False
        t = threading.Thread(
            target=self.pipeline.run_all,
            args=(trigger_type,),
            name="ManualPipelineRun",
            daemon=True,
        )
        t.start()
        return True

    def get_status(self) -> dict[str, Any]:
        enabled, interval = self._get_config()
        with self._lock:
            next_epoch = self._next_run_epoch
        now = time.time()
        seconds_remaining = max(0, int(next_epoch - now)) if (enabled and next_epoch) else None
        next_run_iso = (
            datetime.fromtimestamp(next_epoch, tz=timezone.utc).replace(microsecond=0).isoformat()
            if (enabled and next_epoch)
            else None
        )
        return {
            "enabled": enabled,
            "interval_seconds": interval,
            "next_run_at": next_run_iso,
            "seconds_remaining": seconds_remaining,
        }

    def _loop(self, run_initial_if_empty: bool) -> None:
        if run_initial_if_empty:
            history = self.db.get_price_history(limit=1)
            if not history:
                self.pipeline.run_all(trigger_type="startup")
                self._schedule_next_from_settings()

        while not self._stop_event.is_set():
            enabled, interval = self._get_config()
            if not enabled:
                with self._lock:
                    self._next_run_epoch = None
                self._wakeup.wait(timeout=5.0)
                self._wakeup.clear()
                continue

            with self._lock:
                if self._next_run_epoch is None:
                    self._next_run_epoch = time.time() + interval
                wait_sec = self._next_run_epoch - time.time()

            if wait_sec <= 0:
                self.pipeline.run_all(trigger_type="scheduled")
                with self._lock:
                    _, new_interval = self._get_config()
                    self._next_run_epoch = time.time() + new_interval
                continue

            self._wakeup.wait(timeout=min(wait_sec, 5.0))
            self._wakeup.clear()
