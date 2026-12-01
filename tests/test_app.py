from fastapi.testclient import TestClient
from markupsafe import escape

from verdikt.case import CASE
from verdikt.main import app

client = TestClient(app)


def test_healthz_reports_ok():
    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_index_shows_the_charge_sheet():
    response = client.get("/")
    sheet = CASE.charge_sheet

    assert response.status_code == 200
    texts = (sheet.case_id, sheet.title, sheet.defendant, sheet.deceased, sheet.what_happened)
    for text in (*texts, CASE.about_the_judges):
        assert escape(text) in response.text


def test_index_shows_every_agreed_fact():
    response = client.get("/")

    assert len(CASE.agreed_facts) == 8
    for fact in CASE.agreed_facts:
        assert escape(fact) in response.text


def test_index_shows_the_question_and_status():
    response = client.get("/")

    assert escape(CASE.charge_sheet.question) in response.text
    assert "Hearings are not available yet." in response.text


def test_stylesheet_is_served():
    response = client.get("/static/style.css")

    assert response.status_code == 200
