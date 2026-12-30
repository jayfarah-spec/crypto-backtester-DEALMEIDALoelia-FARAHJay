"""Vérifie le nombre de tentatives en cas de limitation des appels."""

import time

import pytest

from crypto_backtester.exceptions import RateLimitError
from crypto_backtester.utils import retry


def make_function(failures: int):
    """Compte les appels avant la première réponse réussie."""
    calls = []

    @retry(attempts=3, wait_seconds=60)
    def unstable():
        calls.append(1)
        if len(calls) <= failures:
            raise RateLimitError("too many calls")
        return "ok"
    return unstable, calls


def test_retry_calls_once_when_it_works(monkeypatch):
    monkeypatch.setattr(time, "sleep", lambda seconds: None)
    function, calls = make_function(failures=0)
    assert function() == "ok"
    assert len(calls) == 1


def test_retry_calls_again_after_a_rate_limit(monkeypatch):
    waits = []
    monkeypatch.setattr(time, "sleep", waits.append)
    function, calls = make_function(failures=2)
    assert function() == "ok"
    assert waits == [60, 60]


def test_retry_gives_up_after_the_last_attempt(monkeypatch):
    monkeypatch.setattr(time, "sleep", lambda seconds: None)
    function, calls = make_function(failures=10)
    with pytest.raises(RateLimitError):
        function()
    assert len(calls) == 3
