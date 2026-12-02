"""The test suite cannot reach the network by mistake (B48)."""

import socket

import httpx
import pytest

BLOCKED = "Tests may not open network connections"


def test_a_host_name_cannot_be_looked_up():
    with pytest.raises(RuntimeError, match=BLOCKED):
        socket.getaddrinfo("openrouter.ai", 443)


def test_a_socket_cannot_connect():
    with (
        socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock,
        pytest.raises(RuntimeError, match=BLOCKED),
    ):
        sock.connect(("127.0.0.1", 9))


async def test_a_real_http_request_fails():
    async with httpx.AsyncClient() as client:
        with pytest.raises(RuntimeError, match=BLOCKED):
            await client.get("https://openrouter.ai/api/v1/models")
