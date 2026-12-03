"""The fulfillment queue's lag is the wait of the oldest order still waiting (SCN-04)."""

import asyncio

import pytest

from demo_shop import queue as queue_module
from demo_shop.queue import OrderQueue
from demo_shop.telemetry import StructuredLogger


def test_overflow_preserves_the_waiting_order(monkeypatch):
    errors = []
    monkeypatch.setattr(StructuredLogger, "error", lambda **record: errors.append(record))

    async def run():
        queue = OrderQueue(maxsize=1)
        assert await queue.enqueue({"order_id": "first"}) is True
        assert await queue.enqueue({"order_id": "second"}) is False
        assert queue.is_full and queue.size == 1

    asyncio.run(run())
    assert [record["event"] for record in errors] == ["queue.overflow"]


def test_lag_after_a_dequeue_is_the_wait_of_the_next_order(monkeypatch):
    reported = []
    monkeypatch.setattr(queue_module.telemetry, "update_queue_metrics",
                        lambda depth, lag_seconds: reported.append((depth, lag_seconds)))

    async def run():
        queue = OrderQueue()
        await queue.enqueue({"order_id": "older"})
        await asyncio.sleep(0.3)
        await queue.enqueue({"order_id": "newer"})
        reported.clear()
        queue.start()
        for _ in range(100):
            if queue._processed_count >= 1:
                break
            await asyncio.sleep(0.01)
        await queue.stop()

    asyncio.run(run())

    # The first report after the older order left: one order waits, and it has only just arrived.
    depth, lag = next(entry for entry in reported if entry[0] == 1)
    assert lag < 0.15


@pytest.mark.parametrize("waiting_orders", [0, 1])
def test_a_paused_worker_reports_depth_without_fulfilling_orders(monkeypatch, waiting_orders):
    warnings = []
    monkeypatch.setattr(StructuredLogger, "warning", lambda **record: warnings.append(record))

    async def run():
        queue = OrderQueue()
        for _ in range(waiting_orders):
            await queue.enqueue({"order_id": "waiting"})
        queue.pause()
        metrics = []
        updated = asyncio.Event()

        def report(depth, lag_seconds):
            metrics.append((depth, lag_seconds))
            updated.set()

        monkeypatch.setattr(queue_module.telemetry, "update_queue_metrics", report)
        queue.start()
        try:
            worker = queue._worker_task
            queue.start()
            assert queue._worker_task is worker
            await asyncio.wait_for(updated.wait(), timeout=2)
            assert queue.size == waiting_orders
            assert queue._processed_count == 0
            assert metrics[0][0] == waiting_orders
            assert [r["event"] for r in warnings] == (["queue.backlog_warning"] if waiting_orders else [])
        finally:
            await queue.stop()
        assert worker.done()

    asyncio.run(run())


def test_worker_continues_after_metric_reporting_fails(monkeypatch, caplog):
    async def run():
        queue = OrderQueue()
        recovered = asyncio.Event()
        attempts = []

        def report(depth, lag_seconds):
            attempts.append(depth)
            if len(attempts) == 1:
                raise RuntimeError("test meter failure")
            recovered.set()

        monkeypatch.setattr(queue_module.telemetry, "update_queue_metrics", report)
        queue.start()
        try:
            await asyncio.wait_for(recovered.wait(), timeout=2)
        finally:
            await queue.stop()
        assert attempts[:2] == [0, 0]

    asyncio.run(run())
    assert "test meter failure" in caplog.text


def test_stop_before_the_worker_runs_completes_cleanly():
    async def run():
        queue = OrderQueue()
        await queue.stop()
        queue.start()
        worker = queue._worker_task
        await queue.stop()
        assert worker.cancelled()

    asyncio.run(run())
