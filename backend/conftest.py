"""Pytest fixtures for RetentionPilot AI backend test suites."""
import pytest

from app.security import get_login_rate_limiter


@pytest.fixture(autouse=True)
def _reset_rate_limiter_between_tests():
    """Keep sliding-window login rate limiter isolated across independent test functions."""
    limiter = get_login_rate_limiter()
    limiter.reset()
    yield
    limiter.reset()
