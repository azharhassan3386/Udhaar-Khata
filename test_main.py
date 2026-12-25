from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import main
from models import Base, Shop, hash_key


@pytest.fixture
def client(tmp_path, monkeypatch):
    # alag database, asli khata mehfooz rehta hai
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    monkeypatch.setattr(main, "engine", engine)
    main.sync_default_shop()
    client = TestClient(main.app, headers={"X-API-Key": main.API_KEY})
    client.post("/customers", json={"name": "Ali", "phone": "03001234567", "area": "Cantt"})
    yield client
    engine.dispose()


def entry(client, kind, amount):
    return client.post("/transactions", json={"customer_id": 1, "type": kind, "amount": amount})


def test_key_required(client):
    assert client.get("/customers", headers={"X-API-Key": "ghalat"}).status_code == 401


def test_balance_and_ledger(client):
    entry(client, "udhaar", 500)
    assert entry(client, "wapsi", 600).status_code == 400
    assert entry(client, "wapsi", 200).json()["baqaya"] == 300
    assert client.get("/customers/1/ledger").json()["baqaya"] == 300
    assert client.get("/summary").json()["kul_baqaya"] == 300


def test_concurrent_wapsi(client):
    entry(client, "udhaar", 100)

    def pay(_):
        try:
            main.add_entry(main.NewEntry(customer_id=1, type="wapsi", amount=100), shop=1)
            return 1
        except HTTPException:
            return 0

    with ThreadPoolExecutor(12) as pool:
        assert sum(pool.map(pay, range(12))) == 1
    assert client.get("/summary").json()["kul_baqaya"] == 0


def test_duplicate_phone(client):
    again = {"name": "Ali 2", "phone": "0300-1234567", "area": "Cantt"}
    assert client.post("/customers", json=again).status_code == 409


def test_shops_are_separate(client):
    entry(client, "udhaar", 500)
    with Session(main.engine) as session:
        session.add(Shop(name="Doosri", key_hash=hash_key("doosri-key")))
        session.commit()
    other = {"X-API-Key": "doosri-key"}
    assert client.get("/customers", headers=other).json() == []
    assert client.get("/summary", headers=other).json()["kul_baqaya"] == 0
    assert client.get("/customers/1/ledger", headers=other).status_code == 404
    wapsi = {"customer_id": 1, "type": "wapsi", "amount": 100}
    assert client.post("/transactions", headers=other, json=wapsi).status_code == 404
