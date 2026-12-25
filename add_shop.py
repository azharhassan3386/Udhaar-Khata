"""Nayi dukaan banayein: python add_shop.py "Bilal Store" """
import secrets
import sys

from sqlalchemy.orm import Session

from models import Shop, engine, hash_key

if len(sys.argv) != 2:
    raise SystemExit('Istemal: python add_shop.py "Dukaan ka naam"')

# pehli dukaan (id 1) main.py ki hai, is liye pehle woh bane
import main  # noqa: E402,F401

key = secrets.token_urlsafe(24)
with Session(engine) as session:
    session.add(Shop(name=sys.argv[1], key_hash=hash_key(key)))
    session.commit()
print("Is dukaan ki API key (dobara nahi dikhegi):", key)
