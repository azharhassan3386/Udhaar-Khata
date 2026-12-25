# Udhaar Khata

A small FastAPI app for shopkeepers to record customer credit (udhaar) and repayments (wapsi).

## Features
- Add customers
- Record udhaar and wapsi entries
- A wapsi larger than the outstanding balance is rejected
- Customer list with balances, and search by name or phone
- Web page, with every data request protected by an API key
- Ledger for each customer with a running balance
- Total outstanding amount
- CSV import for sample data

## Tech stack
Python, FastAPI, SQLAlchemy, SQLite, Pydantic

## Setup (Windows)
```powershell
git clone https://github.com/azharhassan3386/Udhaar-Khata.git
cd Udhaar-Khata
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python import_data.py
fastapi dev main.py
```

Open http://127.0.0.1:8000 for the web page, or `/docs` for the API. The key is created in `api_key.txt` on first run (or set `KHATA_API_KEY`). In `/docs`, click Authorize and paste it.

Tests: `pip install -r requirements-dev.txt`, then `python -m pytest -q`.

## API
| Method | Path | Purpose |
|---|---|---|
| GET | `/customers?search=ali` | Customers and balances |
| POST | `/customers` | Add a customer |
| POST | `/transactions` | Add udhaar or wapsi |
| GET | `/customers/{id}/ledger` | One customer's history |
| GET | `/summary` | Total outstanding |

## Design note
Balances are not stored. They are calculated from the entries (udhaar minus wapsi), so they always match the history.

## Sample data
`customers.csv` and `transactions.csv` contain made-up names, phone numbers and amounts. Run `import_data.py` only to set up a new database, because it overwrites records that have the same ID.

## Limitations
- Each shop has its own API key and sees only its own data. Add a shop with `python add_shop.py "Name"`. There are no passwords or key reset.
- Do not put it online without HTTPS.
- The CSV import stops if a balance would go below zero, but it does not check names or phone numbers.
