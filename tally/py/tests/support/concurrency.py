"""A small concurrency harness: start N calls at the same instant and collect what happened."""

from __future__ import annotations

import threading
from typing import Any, Callable


def run_together(calls: list[Callable[[], Any]], timeout: float = 30) -> list[Any]:
    """Run every call in its own thread, released together by a barrier.

    Returns each call's result (or the exception it raised), in the order given.
    """
    barrier = threading.Barrier(len(calls))
    results: list[Any] = [None] * len(calls)

    def worker(i: int, call: Callable[[], Any]) -> None:
        barrier.wait()
        try:
            results[i] = call()
        except Exception as e:  # noqa: BLE001 - the caller decides what an exception means
            results[i] = e

    threads = [threading.Thread(target=worker, args=(i, c)) for i, c in enumerate(calls)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout)
    return results
