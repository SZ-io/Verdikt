import os
import socket

import pytest

from verdikt.config import Settings

# Settings that would make tests use real models, the internet, other pools or a database, or
# wait on a pace. A test that needs one sets it itself, with monkeypatch.
CLEARED_SETTINGS = (
    "OPENROUTER_API_KEY",
    "JUDGE_MODELS",
    "REPRESENTATIVE_MODELS",
    "REQUIRE_DISTINCT_FAMILIES",
    "CHECK_CATALOG",
    "HEARING_MODE",
    "SINGLE_MODELS",
    "MAX_RUNNING_HEARINGS",
    "MIN_CREDIT_PER_HEARING_USD",
    "DEMO_PACE_S",
    "DATABASE_URL",
)


@pytest.fixture(autouse=True)
def offline_settings(monkeypatch):
    """Ignore these settings from the terminal or a .env file, so tests run offline and fake,
    and save nothing.

    pydantic-settings matches names in any case, so "judge_models" counts as JUDGE_MODELS.
    """
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    for name in list(os.environ):
        if name.upper() in CLEARED_SETTINGS:
            monkeypatch.delenv(name)


class NetworkBlocked(RuntimeError):
    """A test tried to reach the network. Tests must stay offline: use the fake client or
    httpx.MockTransport instead."""


def _refuse(*args, **kwargs):
    raise NetworkBlocked("Tests may not open network connections.")


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Fail any test that looks up a host name or connects to one (B48).

    Local Unix sockets stay allowed: asyncio uses them internally to wake its event loop.
    """
    original_connect = socket.socket.connect
    original_connect_ex = socket.socket.connect_ex

    def connect(sock, address):
        if sock.family == socket.AF_UNIX:
            return original_connect(sock, address)
        _refuse()

    def connect_ex(sock, address):
        if sock.family == socket.AF_UNIX:
            return original_connect_ex(sock, address)
        _refuse()

    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "connect_ex", connect_ex)
    monkeypatch.setattr(socket, "getaddrinfo", _refuse)
    monkeypatch.setattr(socket, "create_connection", _refuse)
