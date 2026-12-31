"""Stage pre-clip observations and publish only applied optimizer updates."""

import time
from queue import Queue
from threading import Thread
from typing import Any

from gradient_gym.artifacts import ExperimentWriter
from gradient_gym.artifacts.storage import Row
from gradient_gym.config.models.diagnostics import DiagnosticsConfig

from .statistics import capture


class GradientMonitor:
    """Isolate optional observation failures from training and cancellation."""

    def __init__(self, writer: ExperimentWriter, policy: DiagnosticsConfig) -> None:
        """Start a bounded per-attempt queue."""
        self.writer = writer
        self.policy = policy
        self.pending: Row | None = None
        self.queue: Queue[Row | None] = Queue(maxsize=4)
        self.thread = Thread(target=self._write, daemon=True)
        self.dropped = 0
        self.failed = 0
        self.total = 0
        self.elapsed = 0.0
        self.thread.start()

    def _write(self) -> None:
        while (batch := self.queue.get()) is not None:
            try:
                self.writer.log_optimization(batch)
            except Exception:
                self.failed += 1

    def capture_pre_clip(self, model: Any, state: Any) -> None:
        """Observe once after accumulation, before clipping or mutation."""
        step = state.global_step + 1
        self.total = state.max_steps
        self.pending = None
        if not self.policy.scheduled(step, self.total):
            return
        start = time.monotonic()
        try:
            rows = capture(model, self.policy)
            self.pending = {
                "run_id": self.writer.run_id,
                "step": step,
                "total": self.total,
                "interval": self.policy.interval,
                "rows": rows,
                "elapsed": time.monotonic() - start,
            }
        except Exception:
            self.dropped += 1
        finally:
            self.elapsed += time.monotonic() - start

    def commit(self, step: int, skipped: bool) -> None:
        """Discard skipped or mismatched updates as a unit."""
        batch, self.pending = self.pending, None
        if batch is None:
            return
        if skipped or step != batch["step"] or self.queue.full():
            self.dropped += 1
            return
        self.queue.put_nowait(batch)

    def close(self) -> None:
        """Bound the drain and report partial capture without blocking shutdown."""
        self.pending = None
        try:
            self.queue.put(None, timeout=1)
            self.thread.join(timeout=2)
            if self.total:
                self.writer.log_optimization(
                    {
                        "run_id": self.writer.run_id,
                        "step": 0,
                        "total": self.total,
                        "interval": self.policy.interval,
                        "rows": [],
                        "elapsed": self.elapsed,
                        "dropped": self.dropped + self.failed + self.queue.qsize(),
                    }
                )
        except Exception:
            return
