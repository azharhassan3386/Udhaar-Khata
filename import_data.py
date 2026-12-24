import csv
import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from models import Customer, Transaction, engine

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
                type=row["type"],
                amount=int(row["amount"]),
                note=row["note"],
            ))

    session.commit()
    print("Customers:", session.scalar(select(func.count(Customer.id))))
    print("Transactions:", session.scalar(select(func.count(Transaction.id))))