import datetime
import hashlib
from sqlalchemy import ForeignKey, create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

engine = create_engine("sqlite:///khata.db")


class Base(DeclarativeBase):
    pass


class Shop(Base):
    __tablename__ = "shops"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    key_hash: Mapped[str] = mapped_column(unique=True)  # asli key save nahi hoti


def hash_key(key):
    return hashlib.sha256(key.encode()).hexdigest()


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    phone: Mapped[str]
    area: Mapped[str]
    shop_id: Mapped[int] = mapped_column(ForeignKey("shops.id"), default=1)


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"))
    date: Mapped[datetime.date]
    type: Mapped[str]  # udhaar ya wapsi
    amount: Mapped[int]
    note: Mapped[str]
    # entry kab save hui (purani entries mein khali)
    created_at: Mapped[datetime.datetime | None] = mapped_column(default=datetime.datetime.now)


Base.metadata.create_all(engine)

# purane khata.db mein naya column add karein, data waisa hi rehta hai
if "created_at" not in [c["name"] for c in inspect(engine).get_columns("transactions")]:
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE transactions ADD COLUMN created_at DATETIME"))
# purane customers pehli dukaan (id 1) ke hain
if "shop_id" not in [c["name"] for c in inspect(engine).get_columns("customers")]:
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE customers ADD COLUMN shop_id INTEGER NOT NULL DEFAULT 1"))
