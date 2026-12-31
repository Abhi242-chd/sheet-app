import json
import math
import os
import re
import sqlite3
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

BASE = Path(__file__).parent
DB_FILE = os.getenv("DB_FILE", BASE / "sheets.db")   # tests use their own file

app = FastAPI()
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()


class Column(BaseModel):
    name: str


class Row(BaseModel):
    data: dict          # {column id: value}
    month_first: bool = False


def run(sql, values=()):
    """Open the database, run one SQL command, save, close."""
    db = sqlite3.connect(DB_FILE)
    cur = db.execute(sql, values)
    result = cur.fetchall()
    new_id = cur.lastrowid
    db.commit()
    db.close()
    return result, new_id


def setup():
    run("CREATE TABLE IF NOT EXISTS cols (id INTEGER PRIMARY KEY, name TEXT)")
    run("CREATE TABLE IF NOT EXISTS records (id INTEGER PRIMARY KEY, data TEXT)")
    # "position" remembers the order after you drag rows or columns
    for table in ("cols", "records"):
        if "position" not in [c[1] for c in run(f"PRAGMA table_info({table})")[0]]:
            run(f"ALTER TABLE {table} ADD COLUMN position INTEGER")
            run(f"UPDATE {table} SET position = id")
    if "type" not in [c[1] for c in run("PRAGMA table_info(cols)")[0]]:
        run("ALTER TABLE cols ADD COLUMN type TEXT DEFAULT 'text'")
    if "align" not in [c[1] for c in run("PRAGMA table_info(cols)")[0]]:
        run("ALTER TABLE cols ADD COLUMN align TEXT DEFAULT 'center'")
    if run("SELECT id FROM cols")[0]:
        return                       # already set up
    run("INSERT INTO cols (id, name, position) VALUES (1, 'Name', 1), (2, 'Quantity', 2)")
    # copy the rows from your old table (the old table is left as it is)
    if run("SELECT name FROM sqlite_master WHERE name = 'rows'")[0]:
        for id, name, quantity in run("SELECT id, name, quantity FROM rows")[0]:
            data = json.dumps({"1": name, "2": quantity})
            run("INSERT INTO records (id, data, position) VALUES (?, ?, ?)", (id, data, id))


setup()


@app.get("/")
def home_page():
    return FileResponse(BASE / "static" / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/table")
def read_table():
    cols = run("SELECT id, name, type, align FROM cols ORDER BY position, id")[0]
    rows = run("SELECT id, data FROM records ORDER BY position, id")[0]
    return {
        "columns": [{"id": c[0], "name": c[1], "type": c[2], "align": c[3]} for c in cols],
        "rows": [{"id": r[0], "data": json.loads(r[1])} for r in rows],
    }


def check_name(name, column_id=None):
    """Reject blank names and names another column already has."""
    name = name.strip()
    if not name:
        raise HTTPException(400, "Column name cannot be empty")
    for other_id, other in run("SELECT id, name FROM cols")[0]:
        # "price" and "Price" count as the same
        if other.lower() == name.lower() and other_id != column_id:
            raise HTTPException(409, "A column with that name already exists")
    return name


def to_date(text, month_first=False):
    """Work out which date was typed and return it as YYYY-MM-DD, or None."""
    parts = re.findall(r"\d+|[a-zA-Z]+", text)
    if len(parts) != 3:
        return None
    words = [p for p in parts if p.isalpha()]
    try:
        if words:                                   # 31 Dec 2026, Dec 31 2026
            month = MONTHS.index(words[0][:3].lower()) + 1
            day, year = [p for p in parts if p.isdigit()]
        elif len(parts[0]) == 4:                    # 2026-12-31
            year, month, day = parts
        else:
            a, b, year = int(parts[0]), int(parts[1]), parts[2]
            # 12/31 can only be month first; 03/04 follows the user's format
            if b > 12 or (month_first and a <= 12):
                month, day = a, b
            else:
                day, month = a, b
        if len(str(year)) == 2:                     # 25 means 2025
            year = "20" + str(year)
        if len(str(year)) != 4:
            return None
        return date(int(year), int(month), int(day)).isoformat()
    except ValueError:
        return None


def check_value(value, kind, column_name, month_first=False):
    """Return the value as it should be stored, or refuse it."""
    text = "" if value is None else str(value).strip()
    if text == "" or kind == "text":
        return value
    if kind == "number":
        if text.startswith("="):                    # a formula, worked out by the grid
            return text
        try:
            return int(text)                        # 5 is stored as a whole number
        except ValueError:
            pass
        try:
            number = float(text)                    # 2.5 is stored as a decimal
        except ValueError:
            number = math.nan
        if not math.isfinite(number):
            raise HTTPException(422, f"{column_name}: '{text}' is not a number")
        return number
    if kind == "id":                                # spaces allowed
        return text
    if kind == "code":                              # no spaces
        if " " in text:
            raise HTTPException(422, f"{column_name}: a code cannot contain spaces")
        return text
    result = to_date(text, month_first)
    if not result:
        raise HTTPException(422, f"{column_name}: '{text}' is not a date")
    return result


def check_row(data, month_first):
    for column_id, name, kind in run("SELECT id, name, type FROM cols")[0]:
        key = str(column_id)
        if key in data:
            data[key] = check_value(data[key], kind, name, month_first)
    return data


class ColumnType(BaseModel):
    type: Literal["text", "number", "code", "id", "date"]
    month_first: bool = False


@app.put("/columns/{column_id}/type")
def set_type(column_id: int, new: ColumnType):
    found = run("SELECT name FROM cols WHERE id = ?", (column_id,))[0]
    if not found:
        raise HTTPException(404, "Column not found")
    key, changed = str(column_id), []
    # check every value first, so nothing changes if one of them is wrong
    for row_id, text in run("SELECT id, data FROM records")[0]:
        data = json.loads(text)
        if key in data:
            data[key] = check_value(data[key], new.type, found[0][0], new.month_first)
            changed.append((json.dumps(data), row_id))
    for values in changed:
        run("UPDATE records SET data = ? WHERE id = ?", values)
    run("UPDATE cols SET type = ? WHERE id = ?", (new.type, column_id))
    return {"id": column_id, "type": new.type}


class Align(BaseModel):
    align: Literal["left", "center", "right"]


@app.put("/columns/{column_id}/align")
def set_align(column_id: int, new: Align):
    run("UPDATE cols SET align = ? WHERE id = ?", (new.align, column_id))
    return {"id": column_id, "align": new.align}


@app.post("/columns")
def add_column(column: Column):
    name = check_name(column.name)
    _, new_id = run("INSERT INTO cols (name, position) VALUES (?, (SELECT IFNULL(MAX(position), 0) + 1 FROM cols))", (name,))
    return {"id": new_id, "name": name}


@app.put("/columns/{column_id}")
def rename_column(column_id: int, column: Column):
    name = check_name(column.name, column_id)
    if not run("SELECT id FROM cols WHERE id = ?", (column_id,))[0]:
        raise HTTPException(404, "Column not found")
    run("UPDATE cols SET name = ? WHERE id = ?", (name, column_id))
    return {"id": column_id, "name": name}


@app.post("/rows")
def add_row(row: Row):
    _, new_id = run("INSERT INTO records (data, position) VALUES (?, (SELECT IFNULL(MAX(position), 0) + 1 FROM records))", (json.dumps(check_row(row.data, row.month_first)),))
    return {"id": new_id, "data": row.data}


@app.put("/rows/{row_id}")
def edit_row(row_id: int, row: Row):
    run("UPDATE records SET data = ? WHERE id = ?", (json.dumps(check_row(row.data, row.month_first)), row_id))
    return {"id": row_id, "data": row.data}


@app.delete("/rows/{row_id}")
def delete_row(row_id: int):
    run("DELETE FROM records WHERE id = ?", (row_id,))
    return {"id": row_id}


@app.delete("/columns/{column_id}")
def delete_column(column_id: int):
    if len(run("SELECT id FROM cols")[0]) <= 1:
        raise HTTPException(400, "You cannot delete the last column")
    run("DELETE FROM cols WHERE id = ?", (column_id,))
    # remove that column's values from every row
    for row_id, text in run("SELECT id, data FROM records")[0]:
        data = json.loads(text)
        data.pop(str(column_id), None)
        run("UPDATE records SET data = ? WHERE id = ?", (json.dumps(data), row_id))
    return {"id": column_id}


class Order(BaseModel):
    rows: list[int] = []
    columns: list[int] = []


@app.put("/order")
def save_order(order: Order):
    for position, row_id in enumerate(order.rows, 1):
        run("UPDATE records SET position = ? WHERE id = ?", (position, row_id))
    for position, column_id in enumerate(order.columns, 1):
        run("UPDATE cols SET position = ? WHERE id = ?", (position, column_id))
    return {"ok": True}
