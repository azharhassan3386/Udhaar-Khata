import datetime
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from models import Customer, Transaction, engine

app = FastAPI(title="Udhaar Khata")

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


def get_customer(session, customer_id):
    customer = session.get(Customer, customer_id)
    if not customer:
        raise HTTPException(404, "Customer nahi mila")
    return customer


def balance(session, customer_id):
    query = select(func.coalesce(func.sum(signed), 0)).where(
        Transaction.customer_id == customer_id)
    return session.scalar(query)


@app.get("/customers")
def customers(search: str = ""):
    query = (
        select(Customer.id, Customer.name, Customer.phone,
               func.coalesce(func.sum(signed), 0).label("baqaya"))
        .outerjoin(Transaction, Transaction.customer_id == Customer.id)
        .group_by(Customer.id)
        .order_by(Customer.id)
    )
    if search:
        query = query.where(Customer.name.ilike(f"%{search}%"))
    with Session(engine) as session:
        return [dict(row) for row in session.execute(query).mappings()]


@app.post("/customers", status_code=201)
def add_customer(new: NewCustomer):
    with Session(engine) as session:
        customer = Customer(**new.model_dump())
        session.add(customer)
        session.commit()
        return {"id": customer.id, "name": customer.name}


@app.post("/transactions", status_code=201)
def add_entry(new: NewEntry):
    with Session(engine) as session:
        get_customer(session, new.customer_id)
        current = balance(session, new.customer_id)
        if new.type == "wapsi" and new.amount > current:
            raise HTTPException(400, f"Wapsi baqaya (Rs {current}) se zyada hai")
        entry = Transaction(**new.model_dump())
        session.add(entry)
        session.commit()
        return {"id": entry.id, "baqaya": balance(session, new.customer_id)}


@app.get("/customers/{customer_id}/ledger")
def ledger(customer_id: int):
    with Session(engine) as session:
        customer = get_customer(session, customer_id)
        query = (select(Transaction)
                 .where(Transaction.customer_id == customer_id)
                 .order_by(Transaction.date, Transaction.id))
        running, entries = 0, []
        for t in session.scalars(query):
            running += t.amount if t.type == "udhaar" else -t.amount
            entries.append({"date": t.date, "type": t.type, "amount": t.amount,
                            "note": t.note, "baqaya": running})
        return {"name": customer.name, "baqaya": running, "entries": entries}


@app.get("/summary")
def summary():
    with Session(engine) as session:
        return {"kul_baqaya": session.scalar(select(func.coalesce(func.sum(signed), 0)))}