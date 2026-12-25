import csv
import datetime

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from models import Customer, Transaction, engine


def check_type(row):
    if row["type"] not in ("udhaar", "wapsi"):
        raise SystemExit(f"txn {row['txn_id']}: type udhaar ya wapsi honi chahiye")
    return row["type"]


def check_amount(row):
    amount = int(row["amount"])
    if not 0 < amount <= 1_000_000:
        raise SystemExit(f"txn {row['txn_id']}: raqam ghalat hai")
    return amount


with Session(engine) as session:
    with open("customers.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            session.merge(Customer(
                id=int(row["customer_id"]),
                name=row["name"],
                phone=row["phone"],
                area=row["area"],
            ))

    with open("transactions.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            session.merge(Transaction(
                id=int(row["txn_id"]),
                customer_id=int(row["customer_id"]),
                date=datetime.date.fromisoformat(row["date"]),
                type=check_type(row),
                amount=check_amount(row),
                note=row["note"],
            ))

    # kisi ka baqaya minus ho to kuch bhi save nahi hota
    session.flush()
    signed = case((Transaction.type == "udhaar", Transaction.amount), else_=-Transaction.amount)
    negative = session.scalars(
        select(Transaction.customer_id)
        .group_by(Transaction.customer_id)
        .having(func.sum(signed) < 0)).all()
    if negative:
        raise SystemExit(f"Import ruk gaya, in customers ka baqaya minus hota hai: {negative}")

    session.commit()
    print("Customers:", session.scalar(select(func.count(Customer.id))))
    print("Transactions:", session.scalar(select(func.count(Transaction.id))))