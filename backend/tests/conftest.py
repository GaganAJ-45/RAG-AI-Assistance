"""Shared test isolation hooks."""

import pytest

from backend.app.core.rate_limit import reset_rate_limits


@pytest.fixture(autouse=True)
def clear_process_local_rate_limits() -> None:
    """Prevent one isolated test's synthetic client from affecting another."""

    reset_rate_limits()
    yield
    reset_rate_limits()
