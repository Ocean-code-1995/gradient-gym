"""Read-only provider registry, independent of paid dispatch."""

from collections.abc import Callable
from typing import Any

from gradient_gym.artifacts.storage import Row


def catalogs(sources: dict[str, Callable[[], Row]]) -> Row:
    """Report partial failures without leaking SDK exceptions."""
    from concurrent.futures import ThreadPoolExecutor

    results: dict[str, Any] = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        pending = {name: pool.submit(load) for name, load in sources.items()}
        for name, request in pending.items():
            try:
                results[name] = request.result()
            except Exception:
                results[name] = {
                    "error": "Catalog unavailable. Check network and account permissions."
                }
    return results
