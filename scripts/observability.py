#!/usr/bin/env python3
"""
Clara AI - Observability and Run Summary Module

Provides structured logging, per-run summaries, and metrics tracking.
"""

import json
import logging
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any
from contextlib import contextmanager
from dataclasses import dataclass, field, asdict
import traceback


# ============================================================================
# Structured Logging Setup
# ============================================================================

class StructuredFormatter(logging.Formatter):
    """
    JSON-structured log formatter for better parseability.
    """

    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno
        }

        # Add extra fields if present
        if hasattr(record, 'account_id'):
            log_entry['account_id'] = record.account_id
        if hasattr(record, 'version'):
            log_entry['version'] = record.version
        if hasattr(record, 'operation'):
            log_entry['operation'] = record.operation
        if hasattr(record, 'duration_ms'):
            log_entry['duration_ms'] = record.duration_ms

        # Add exception info if present
        if record.exc_info:
            log_entry['exception'] = {
                'type': record.exc_info[0].__name__ if record.exc_info[0] else None,
                'message': str(record.exc_info[1]) if record.exc_info[1] else None,
                'traceback': traceback.format_exception(*record.exc_info) if record.exc_info[0] else None
            }

        return json.dumps(log_entry)


class HumanReadableFormatter(logging.Formatter):
    """
    Human-readable log formatter with colors for terminal output.
    """

    COLORS = {
        'DEBUG': '\033[36m',     # Cyan
        'INFO': '\033[32m',      # Green
        'WARNING': '\033[33m',   # Yellow
        'ERROR': '\033[31m',     # Red
        'CRITICAL': '\033[35m',  # Magenta
    }
    RESET = '\033[0m'

    def format(self, record: logging.LogRecord) -> str:
        color = self.COLORS.get(record.levelname, '')
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        # Build prefix with optional context
        prefix_parts = [f"{color}[{record.levelname}]{self.RESET}"]
        if hasattr(record, 'account_id'):
            prefix_parts.append(f"[{record.account_id}]")
        if hasattr(record, 'operation'):
            prefix_parts.append(f"[{record.operation}]")

        prefix = ' '.join(prefix_parts)
        message = record.getMessage()

        # Add duration if present
        if hasattr(record, 'duration_ms'):
            message += f" ({record.duration_ms:.0f}ms)"

        return f"{timestamp} {prefix} {message}"


def setup_logging(
    level: str = "INFO",
    log_file: Optional[str] = None,
    structured: bool = False
) -> logging.Logger:
    """
    Set up logging with appropriate formatter.

    Args:
        level: Log level (DEBUG, INFO, WARNING, ERROR)
        log_file: Optional file to write logs to
        structured: Use JSON structured logging

    Returns:
        Configured root logger
    """
    root_logger = logging.getLogger("clara")
    root_logger.setLevel(getattr(logging, level.upper()))

    # Clear existing handlers
    root_logger.handlers = []

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    if structured:
        console_handler.setFormatter(StructuredFormatter())
    else:
        console_handler.setFormatter(HumanReadableFormatter())
    root_logger.addHandler(console_handler)

    # File handler (always structured JSON)
    if log_file:
        file_handler = logging.FileHandler(log_file)
        file_handler.setFormatter(StructuredFormatter())
        root_logger.addHandler(file_handler)

    return root_logger


# ============================================================================
# Run Summary
# ============================================================================

@dataclass
class AccountResult:
    """Result for a single account processing."""
    account_id: str
    status: str  # success, failed, skipped
    version: str  # v1, v2
    duration_ms: float = 0
    output_files: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    questions_flagged: int = 0
    changes_count: int = 0


@dataclass
class RunSummary:
    """Summary of a pipeline run."""
    run_id: str
    started_at: str
    completed_at: Optional[str] = None
    status: str = "running"  # running, success, partial, failed
    pipeline: str = ""  # demo, onboarding, batch
    total_accounts: int = 0
    successful: int = 0
    failed: int = 0
    skipped: int = 0
    total_duration_ms: float = 0
    accounts: List[AccountResult] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    config: Dict[str, Any] = field(default_factory=dict)


class RunTracker:
    """
    Tracks pipeline run metrics and generates summaries.
    """

    def __init__(self, output_dir: str = "outputs/runs"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger("clara.run_tracker")
        self._current_run: Optional[RunSummary] = None
        self._run_start: Optional[float] = None

    def start_run(
        self,
        pipeline: str,
        config: Dict[str, Any] = None
    ) -> RunSummary:
        """Start tracking a new run."""
        run_id = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        self._current_run = RunSummary(
            run_id=run_id,
            started_at=datetime.utcnow().isoformat(),
            pipeline=pipeline,
            config=config or {}
        )
        self._run_start = time.time()

        self.logger.info(
            f"Starting run: {run_id}",
            extra={"operation": "run_start", "run_id": run_id}
        )

        return self._current_run

    def record_account(self, result: AccountResult):
        """Record the result for an account."""
        if not self._current_run:
            raise RuntimeError("No active run. Call start_run() first.")

        self._current_run.accounts.append(result)
        self._current_run.total_accounts += 1

        if result.status == "success":
            self._current_run.successful += 1
        elif result.status == "failed":
            self._current_run.failed += 1
            self._current_run.errors.extend(result.errors)
        elif result.status == "skipped":
            self._current_run.skipped += 1

        self.logger.info(
            f"Processed {result.account_id}: {result.status}",
            extra={
                "operation": "account_processed",
                "account_id": result.account_id,
                "version": result.version,
                "duration_ms": result.duration_ms
            }
        )

    def add_warning(self, message: str):
        """Add a run-level warning."""
        if self._current_run:
            self._current_run.warnings.append(message)
        self.logger.warning(message)

    def add_error(self, message: str):
        """Add a run-level error."""
        if self._current_run:
            self._current_run.errors.append(message)
        self.logger.error(message)

    def finish_run(self) -> RunSummary:
        """Complete the run and save summary."""
        if not self._current_run:
            raise RuntimeError("No active run to finish.")

        # Calculate final metrics
        self._current_run.completed_at = datetime.utcnow().isoformat()
        if self._run_start:
            self._current_run.total_duration_ms = (time.time() - self._run_start) * 1000

        # Determine overall status
        if self._current_run.failed == 0 and self._current_run.successful > 0:
            self._current_run.status = "success"
        elif self._current_run.successful > 0 and self._current_run.failed > 0:
            self._current_run.status = "partial"
        elif self._current_run.failed > 0:
            self._current_run.status = "failed"
        else:
            self._current_run.status = "success"

        # Save summary
        self._save_summary()

        self.logger.info(
            f"Run completed: {self._current_run.status} "
            f"({self._current_run.successful}/{self._current_run.total_accounts} successful)",
            extra={
                "operation": "run_complete",
                "run_id": self._current_run.run_id,
                "duration_ms": self._current_run.total_duration_ms
            }
        )

        run = self._current_run
        self._current_run = None
        self._run_start = None

        return run

    def _save_summary(self):
        """Save the run summary to file."""
        if not self._current_run:
            return

        # Save individual run summary
        run_file = self.output_dir / f"run_{self._current_run.run_id}.json"
        with open(run_file, 'w') as f:
            json.dump(asdict(self._current_run), f, indent=2)

        # Update latest summary
        latest_file = self.output_dir / "latest_run.json"
        with open(latest_file, 'w') as f:
            json.dump(asdict(self._current_run), f, indent=2)

        # Append to history
        self._update_history()

    def _update_history(self):
        """Update the run history file."""
        history_file = self.output_dir / "run_history.json"

        if history_file.exists():
            with open(history_file, 'r') as f:
                history = json.load(f)
        else:
            history = {"runs": []}

        # Add summary (not full details)
        run = self._current_run
        history["runs"].append({
            "run_id": run.run_id,
            "started_at": run.started_at,
            "completed_at": run.completed_at,
            "status": run.status,
            "pipeline": run.pipeline,
            "total": run.total_accounts,
            "successful": run.successful,
            "failed": run.failed,
            "duration_ms": run.total_duration_ms
        })

        # Keep only last 100 runs
        history["runs"] = history["runs"][-100:]
        history["last_updated"] = datetime.utcnow().isoformat()

        with open(history_file, 'w') as f:
            json.dump(history, f, indent=2)

    @contextmanager
    def track_account(self, account_id: str, version: str):
        """
        Context manager to track account processing.

        Usage:
            with tracker.track_account("acme", "v1") as result:
                # process account
                result.output_files.append("output.json")
        """
        start_time = time.time()
        result = AccountResult(
            account_id=account_id,
            version=version,
            status="running"
        )

        try:
            yield result
            result.status = "success"
        except Exception as e:
            result.status = "failed"
            result.errors.append(str(e))
            self.logger.error(
                f"Failed processing {account_id}: {e}",
                extra={"account_id": account_id, "version": version},
                exc_info=True
            )
        finally:
            result.duration_ms = (time.time() - start_time) * 1000
            self.record_account(result)

    def get_latest_summary(self) -> Optional[Dict]:
        """Load the latest run summary."""
        latest_file = self.output_dir / "latest_run.json"
        if latest_file.exists():
            with open(latest_file, 'r') as f:
                return json.load(f)
        return None

    def get_history(self) -> Dict:
        """Load run history."""
        history_file = self.output_dir / "run_history.json"
        if history_file.exists():
            with open(history_file, 'r') as f:
                return json.load(f)
        return {"runs": []}


# ============================================================================
# Metrics Collection
# ============================================================================

class MetricsCollector:
    """
    Collects and aggregates pipeline metrics.
    """

    def __init__(self):
        self.metrics: Dict[str, List[float]] = {}
        self.counters: Dict[str, int] = {}
        self.logger = logging.getLogger("clara.metrics")

    def record_timing(self, name: str, duration_ms: float):
        """Record a timing metric."""
        if name not in self.metrics:
            self.metrics[name] = []
        self.metrics[name].append(duration_ms)

    def increment(self, name: str, value: int = 1):
        """Increment a counter."""
        self.counters[name] = self.counters.get(name, 0) + value

    def get_stats(self, name: str) -> Dict[str, float]:
        """Get statistics for a timing metric."""
        values = self.metrics.get(name, [])
        if not values:
            return {}

        return {
            "count": len(values),
            "total_ms": sum(values),
            "avg_ms": sum(values) / len(values),
            "min_ms": min(values),
            "max_ms": max(values)
        }

    def get_summary(self) -> Dict:
        """Get summary of all metrics."""
        summary = {
            "timing": {},
            "counters": dict(self.counters)
        }

        for name in self.metrics:
            summary["timing"][name] = self.get_stats(name)

        return summary

    @contextmanager
    def time_operation(self, name: str):
        """Context manager to time an operation."""
        start = time.time()
        try:
            yield
        finally:
            duration_ms = (time.time() - start) * 1000
            self.record_timing(name, duration_ms)
            self.logger.debug(
                f"{name}: {duration_ms:.0f}ms",
                extra={"operation": name, "duration_ms": duration_ms}
            )


# ============================================================================
# Global Instances
# ============================================================================

_run_tracker: Optional[RunTracker] = None
_metrics: Optional[MetricsCollector] = None


def get_run_tracker(output_dir: str = "outputs/runs") -> RunTracker:
    """Get or create the run tracker instance."""
    global _run_tracker
    if _run_tracker is None:
        _run_tracker = RunTracker(output_dir)
    return _run_tracker


def get_metrics() -> MetricsCollector:
    """Get or create the metrics collector instance."""
    global _metrics
    if _metrics is None:
        _metrics = MetricsCollector()
    return _metrics


# ============================================================================
# CLI for viewing summaries
# ============================================================================

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="View Clara AI run summaries")
    parser.add_argument("--latest", action="store_true", help="Show latest run summary")
    parser.add_argument("--history", action="store_true", help="Show run history")
    parser.add_argument("--run-id", type=str, help="Show specific run")

    args = parser.parse_args()

    tracker = get_run_tracker()

    if args.latest:
        summary = tracker.get_latest_summary()
        if summary:
            print(json.dumps(summary, indent=2))
        else:
            print("No runs found")

    elif args.history:
        history = tracker.get_history()
        print(f"\nRun History ({len(history.get('runs', []))} runs):")
        print("-" * 80)
        for run in history.get("runs", [])[-10:]:  # Last 10
            status_emoji = "✓" if run["status"] == "success" else "✗" if run["status"] == "failed" else "~"
            print(f"{status_emoji} {run['run_id']} | {run['pipeline']:12} | "
                  f"{run['successful']}/{run['total']} successful | "
                  f"{run['duration_ms']:.0f}ms")

    elif args.run_id:
        run_file = Path(f"outputs/runs/run_{args.run_id}.json")
        if run_file.exists():
            with open(run_file, 'r') as f:
                print(json.dumps(json.load(f), indent=2))
        else:
            print(f"Run not found: {args.run_id}")

    else:
        parser.print_help()
