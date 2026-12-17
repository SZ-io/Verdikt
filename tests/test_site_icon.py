"""The site icon (#103): linked from every page, also at the addresses browsers ask for by
themselves, cached like every static file, and drawn in the home theme's colors."""

import re
import struct
from html.parser import HTMLParser

import pytest
from fastapi.testclient import TestClient
from test_page_style import SRC, tokens

from verdikt.main import app

ICONS = SRC / "static" / "icons"
ROOT_ADDRESSES = {  # address: the file it gives
    "/favicon.ico": "favicon.ico",
    "/apple-touch-icon.png": "apple-touch-icon.png",
    "/apple-touch-icon-precomposed.png": "apple-touch-icon.png",
}


@pytest.fixture
def client():
    with TestClient(app) as running:
        yield running


class IconLinks(HTMLParser):
    """Collects (rel, href, sizes, type) of every icon link, in the page's order."""

    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "link" and "icon" in attrs.get("rel", ""):
            self.links.append(tuple(attrs.get(name) for name in ("rel", "href", "sizes", "type")))


def test_every_page_links_the_icon_three_ways(client):
    hearing = client.post("/hearings", json={"kind": "offline"}).json()["url"]
    pages = {"/": 200, "/characters": 200, "/hearings": 200, hearing: 200, "/hearings/none": 404}

    for page, status in pages.items():
        response = client.get(page)
        assert response.status_code == status, page
        parser = IconLinks()
        parser.feed(response.text)

        base = "http://testserver/static/icons/"
        assert parser.links == [
            ("icon", f"{base}favicon.ico", "32x32", None),
            ("icon", f"{base}icon.svg", None, "image/svg+xml"),
            ("apple-touch-icon", f"{base}apple-touch-icon.png", None, None),
        ], page
        for _, href, _, _ in parser.links:
            icon = client.get(href)
            assert icon.status_code == 200
            assert icon.headers["content-type"].startswith("image/")
            assert icon.headers["cache-control"] == "no-cache"


@pytest.mark.parametrize("address", ROOT_ADDRESSES)
def test_a_root_address_gives_the_icon_and_then_304(client, address):
    first = client.get(address)

    assert first.status_code == 200
    # image/x-icon or image/vnd.microsoft.icon: the .ico type comes from the machine's own table.
    assert first.headers["content-type"].startswith("image/")
    assert first.headers["cache-control"] == "no-cache"
    assert first.content == (ICONS / ROOT_ADDRESSES[address]).read_bytes()

    again = client.get(address, headers={"If-None-Match": first.headers["etag"]})

    assert again.status_code == 304
    assert again.content == b""
    assert again.headers["cache-control"] == "no-cache"


def test_the_root_addresses_are_not_in_the_api_schema():
    assert not set(ROOT_ADDRESSES) & set(app.openapi()["paths"])


def test_the_drawing_uses_exactly_the_home_themes_colors():
    svg = (ICONS / "icon.svg").read_text()
    home = tokens((SRC / "static" / "tokens.css").read_text())

    colors = {v for v in re.findall(r'(?:fill|stroke)="([^"]+)"', svg) if v != "none"}

    assert colors == {home["color-brass"], home["color-bg"]}
    assert set(re.findall(r"#[0-9a-fA-F]{3,8}\b", svg)) == colors


def png_size(data: bytes) -> tuple[int, int]:
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert data[12:16] == b"IHDR"
    return struct.unpack(">II", data[16:24])


def test_the_ico_holds_one_32_px_png():
    data = (ICONS / "favicon.ico").read_bytes()
    reserved, kind, count = struct.unpack("<HHH", data[:6])
    width, height, _, _, _, _, size, offset = struct.unpack("<BBBBHHII", data[6:22])

    assert (reserved, kind, count) == (0, 1, 1)
    assert (width, height) == (32, 32)
    assert offset + size == len(data)
    assert png_size(data[offset:]) == (32, 32)


def test_the_apple_icon_is_180_px():
    assert png_size((ICONS / "apple-touch-icon.png").read_bytes()) == (180, 180)
