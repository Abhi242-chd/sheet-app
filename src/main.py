import sqlite3
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

BASE = Path(__file__).parent      # the src folder
DB_FILE = BASE / "sheets.db"

app = FastAPI()


class Row(BaseModel):
    name: str
    quantity: int


def get_db():
    return sqlite3.connect(DB_FILE)


# create the table if it doesn't exist
db = get_db()
db.execute("CREATE TABLE IF NOT EXISTS rows (id INTEGER PRIMARY KEY, name TEXT, quantity INTEGER)")
db.close()


@app.get("/")
def home_page():
    return FileResponse(BASE / "static" / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/rows")
def read_rows():
    db = get_db()
    result = db.execute("SELECT id, name, quantity FROM rows").fetchall()
    db.close()
    return [{"id": r[0], "name": r[1], "quantity": r[2]} for r in result]


@app.post("/rows")
def add_row(row: Row):
    db = get_db()
    cur = db.execute("INSERT INTO rows (name, quantity) VALUES (?, ?)", (row.name, row.quantity))
    db.commit()
    db.close()
    return {"id": cur.lastrowid, "name": row.name, "quantity": row.quantity}

@app.put("/rows/{row_id}")      # edit
def edit_row(row_id: int, row: Row):
    db = get_db()
    db.execute("UPDATE rows SET name = ?, quantity = ? WHERE id = ?",
               (row.name, row.quantity, row_id))
    db.commit()
    db.close()
    return row
