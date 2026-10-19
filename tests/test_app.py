from fastapi.testclient import TestClient

from tribunal.main import app

client = TestClient(app)


def test_healthz_reports_ok():
    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_index_shows_the_case():
    response = client.get("/")

    assert response.status_code == 200
    assert "The Realm v. Jon Snow" in response.text


def test_stylesheet_is_served():
    response = client.get("/static/style.css")

    assert response.status_code == 200
