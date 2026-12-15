"""Every static file says Cache-Control: no-cache, and a browser's copy is still checked with a
304, so a returning visitor gets the new CSS and scripts right after a deploy (B125, #79)."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.routing import Mount

from verdikt.main import app
from verdikt.page import STATIC_CACHE_CONTROL, NoCacheStaticFiles

# One stylesheet, the page scripts' entry points and a module only imported by another module,
# so the header is checked on the files a page links and on the ones it reaches through imports.
APP_FILES = [
    "/static/tokens.css",
    "/static/page.css",
    "/static/js/start/main.js",
    "/static/js/hearing/main.js",
    "/static/js/hearing/state.js",
    # The snow (#99): the site script, the button's module and one tile.
    "/static/js/site/main.js",
    "/static/js/snow/toggle.js",
    "/static/snow/far.svg",
]


def get(path: str, headers: dict[str, str] | None = None):
    """GET a path from the real app, with its lifespan run as the server does."""
    with TestClient(app) as client:
        return client.get(path, headers=headers)


def test_static_cache_control_is_no_cache_and_never_no_store():
    assert STATIC_CACHE_CONTROL == "no-cache"
    assert "no-store" not in STATIC_CACHE_CONTROL


def test_the_app_mounts_the_no_cache_static_files():
    mounts = [route for route in app.routes if isinstance(route, Mount)]
    static = [mount for mount in mounts if mount.path == "/static"]

    assert len(static) == 1
    assert isinstance(static[0].app, NoCacheStaticFiles)


@pytest.mark.parametrize("path", APP_FILES)
def test_a_static_file_says_no_cache_and_keeps_its_validators(path):
    response = get(path)

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["etag"]
    assert response.headers["last-modified"]


def test_the_content_types_are_unchanged():
    assert get("/static/page.css").headers["content-type"].startswith("text/css")
    assert get("/static/js/start/main.js").headers["content-type"].startswith("text/javascript")


def test_a_snow_tile_is_served_as_svg():
    assert get("/static/snow/far.svg").headers["content-type"].startswith("image/svg+xml")


@pytest.mark.parametrize("path", ["/static/page.css", "/static/js/start/main.js"])
def test_an_unchanged_file_gets_304_with_no_cache_by_etag(path):
    etag = get(path).headers["etag"]

    response = get(path, headers={"If-None-Match": etag})

    assert response.status_code == 304
    assert response.content == b""
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["etag"] == etag


@pytest.mark.parametrize("path", ["/static/page.css", "/static/js/start/main.js"])
def test_an_unchanged_file_gets_304_with_no_cache_by_date(path):
    last_modified = get(path).headers["last-modified"]

    response = get(path, headers={"If-Modified-Since": last_modified})

    assert response.status_code == 304
    assert response.content == b""
    assert response.headers["cache-control"] == "no-cache"


def test_a_changed_file_is_sent_again():
    response = get("/static/page.css", headers={"If-None-Match": '"not-the-current-etag"'})

    assert response.status_code == 200
    assert response.content
    assert response.headers["cache-control"] == "no-cache"


def test_a_missing_static_file_is_still_404():
    assert get("/static/no-such-file.css").status_code == 404


# --- Avatars: a tiny app serves a scratch folder, so each picture type is tried --------------


@pytest.fixture
def avatar_client(tmp_path):
    avatars = tmp_path / "avatars"
    avatars.mkdir()
    (avatars / "a.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
    (avatars / "b.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (avatars / "c.jpg").write_bytes(b"\xff\xd8\xff\xd9")
    tiny = FastAPI()
    tiny.mount("/static", NoCacheStaticFiles(directory=tmp_path), name="static")
    with TestClient(tiny) as client:
        yield client


@pytest.mark.parametrize(
    ("path", "content_type"),
    [
        ("/static/avatars/a.svg", "image/svg+xml"),
        ("/static/avatars/b.png", "image/png"),
        ("/static/avatars/c.jpg", "image/jpeg"),
    ],
)
def test_an_avatar_says_no_cache(avatar_client, path, content_type):
    response = avatar_client.get(path)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith(content_type)
    assert response.headers["cache-control"] == "no-cache"

    again = avatar_client.get(path, headers={"If-None-Match": response.headers["etag"]})

    assert again.status_code == 304
    assert again.headers["cache-control"] == "no-cache"
