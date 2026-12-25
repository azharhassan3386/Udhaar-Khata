import datetime
import os
import secrets
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import case, func, or_, select, text
from sqlalchemy.orm import Session

from models import Customer, Shop, Transaction, engine, hash_key

HERE = Path(__file__).parent


def load_key():
    """Pehli dukaan ki key: KHATA_API_KEY, warna api_key.txt (khud banti hai)."""
    if os.getenv("KHATA_API_KEY"):
        return os.environ["KHATA_API_KEY"]
    path = HERE / "api_key.txt"
    if not path.exists() or not path.read_text().strip():
        path.write_text(secrets.token_urlsafe(24))
    return path.read_text().strip()


API_KEY = load_key()
key_header = APIKeyHeader(name="X-API-Key")


def sync_default_shop():
    with Session(engine) as session:
        shop = session.get(Shop, 1) or Shop(id=1, name="Meri Dukaan")
        shop.key_hash = hash_key(API_KEY)
        session.add(shop)
        session.commit()


sync_default_shop()


def check_key(key: str = Depends(key_header)) -> int:
    """Key se dukaan pehchanein aur us ki id wapas dein."""
    with Session(engine) as session:
        shop_id = session.scalar(select(Shop.id).where(Shop.key_hash == hash_key(key)))
    if shop_id is None:
        raise HTTPException(401, "API key ghalat hai")
    return shop_id


app = FastAPI(title="Udhaar Khata")
router = APIRouter()

# udhaar jama, wapsi manfi
signed = case((Transaction.type == "udhaar", Transaction.amount), else_=-Transaction.amount)


class NewCustomer(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=2, max_length=60)
    phone: str = Field(pattern=r"^03\d{2}-?\d{7}$")
    area: str = Field(min_length=2, max_length=60)


class NewEntry(BaseModel):
    customer_id: int
    type: Literal["udhaar", "wapsi"]
    amount: int = Field(gt=0, le=1_000_000)
    note: str = Field("", max_length=100)
    date: datetime.date = Field(default_factory=datetime.date.today)


def get_customer(session, customer_id, shop):
    customer = session.get(Customer, customer_id)
    # doosri dukaan ka customer bhi "nahi mila"
    if not customer or customer.shop_id != shop:
        raise HTTPException(404, "Customer nahi mila")
    return customer


def balance(session, customer_id):
    query = select(func.coalesce(func.sum(signed), 0)).where(
        Transaction.customer_id == customer_id)
    return session.scalar(query)


@router.get("/customers")
def customers(search: str = "", shop: int = Depends(check_key)):
    query = (
        select(Customer.id, Customer.name, Customer.phone,
               func.coalesce(func.sum(signed), 0).label("baqaya"))
        .outerjoin(Transaction, Transaction.customer_id == Customer.id)
        .where(Customer.shop_id == shop)
        .group_by(Customer.id)
        .order_by(Customer.id)
    )
    if search:
        query = query.where(or_(Customer.name.ilike(f"%{search}%"),
                                Customer.phone.like(f"%{search}%")))
    with Session(engine) as session:
        return [dict(row) for row in session.execute(query).mappings()]


@router.post("/customers", status_code=201)
def add_customer(new: NewCustomer, shop: int = Depends(check_key)):
    with Session(engine) as session:
        session.execute(text("BEGIN IMMEDIATE"))
        # 0300-1234567 aur 03001234567 aik hi number hain
        digits = new.phone.replace("-", "")
        if session.scalar(select(Customer.id).where(Customer.shop_id == shop,
                                                   func.replace(Customer.phone, "-", "") == digits)):
            raise HTTPException(409, "Is phone number ka customer pehle se mojood hai")
        customer = Customer(**new.model_dump(), shop_id=shop)
        session.add(customer)
        session.commit()
        return {"id": customer.id, "name": customer.name}


@router.post("/transactions", status_code=201)
def add_entry(new: NewEntry, shop: int = Depends(check_key)):
    with Session(engine) as session:
        # likhne ka lock pehle lein: check aur insert ke beech koi aur entry nahi aa sakti
        session.execute(text("BEGIN IMMEDIATE"))
        get_customer(session, new.customer_id, shop)
        current = balance(session, new.customer_id)
        if new.type == "wapsi" and new.amount > current:
            raise HTTPException(400, f"Wapsi baqaya (Rs {current}) se zyada hai")
        entry = Transaction(**new.model_dump())
        session.add(entry)
        session.commit()
        return {"id": entry.id, "baqaya": balance(session, new.customer_id)}


@router.get("/customers/{customer_id}/ledger")
def ledger(customer_id: int, shop: int = Depends(check_key)):
    with Session(engine) as session:
        customer = get_customer(session, customer_id, shop)
        query = (select(Transaction)
                 .where(Transaction.customer_id == customer_id)
                 .order_by(Transaction.date, Transaction.id))
        running, entries = 0, []
        for t in session.scalars(query):
            running += t.amount if t.type == "udhaar" else -t.amount
            entries.append({"date": t.date, "type": t.type, "amount": t.amount,
                            "note": t.note, "baqaya": running})
        return {"name": customer.name, "baqaya": running, "entries": entries}


@router.get("/summary")
def summary(shop: int = Depends(check_key)):
    query = (select(func.coalesce(func.sum(signed), 0))
             .join(Customer, Customer.id == Transaction.customer_id)
             .where(Customer.shop_id == shop))
    with Session(engine) as session:
        return {"kul_baqaya": session.scalar(query)}


app.include_router(router)


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(HERE / "index.html")
