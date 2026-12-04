import pytest
from fastapi.testclient import TestClient

from laba_06.app import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "heroes.json")) as client:
        yield client


def test_read_created_hero(client):
    request = {"name": "Маг Артур", "heroClassCode": "mage"}

    created = client.post("/api/v1/heroes", json=request)
    location = created.headers["Location"]
    loaded = client.get(location)

    assert created.status_code == 201
    assert location.startswith("/api/v1/heroes/%D0%9C")
    assert "%20" in location
    assert loaded.status_code == 200
    assert loaded.json() == created.json()
    assert loaded.json()["name"] == "Маг Артур"


def test_blank_name(client):
    request = {"name": " ", "heroClassCode": "mage"}

    response = client.post("/api/v1/heroes", json=request)

    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert response.json()["fields"][0]["field"] == "name"


def test_invalid_index_keeps_item(client):
    created = client.post("/api/v1/heroes", json={"name": "Merlin", "heroClassCode": "mage"})
    location = created.headers["Location"]
    bought = client.post(f"{location}/purchases", json={"itemCode": "chainmail"})
    assert bought.status_code == 200

    sale = client.post(f"{location}/sales", json={"inventoryIndex": 1})
    hero = client.get(location)

    assert sale.status_code == 400
    assert sale.json()["code"] == "INVALID_INVENTORY_INDEX"
    assert hero.status_code == 200
    assert hero.json() == bought.json()["hero"]
    assert hero.json()["inventory"][0]["item"]["code"] == "chainmail"
