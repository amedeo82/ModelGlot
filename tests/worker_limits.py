"""Shared pytest worker policy for local test trees."""

import os

WINDOWS_MAX_XDIST_WORKERS = 4
XDIST_WORKER_ENV_VAR = "PYTEST_XDIST_AUTO_NUM_WORKERS"


def windows_xdist_worker_cap() -> int | None:
    """Return the Windows worker cap, or None when no cap applies."""
    if os.name != "nt":
        return None
    override = os.environ.get(XDIST_WORKER_ENV_VAR)
    if override:
        try:
            return int(override)
        except ValueError:
            pass
    return WINDOWS_MAX_XDIST_WORKERS
