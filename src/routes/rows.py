"""Read the table; add, edit, delete and reorder rows."""
import json

from fastapi import APIRouter, HTTPException

from database import run
from models import Order, Row
from validation import check_row

router = APIRouter()

@router.get("/table")
def read_table():
    cols = run("SELECT id, name, type, align FROM cols ORDER BY position, id")[0]
    rows = run("SELECT id, data FROM records ORDER BY position, id")[0]
    return {
        "columns": [{"id": c[0], "name": c[1], "type": c[2], "align": c[3]} for c in cols],
        "rows": [{"id": r[0], "data": json.loads(r[1])} for r in rows],
    }


@router.post("/rows")
def add_row(row: Row):
    _, new_id = run("INSERT INTO records (data, position) VALUES (?, (SELECT IFNULL(MAX(position), 0) + 1 FROM records))", (json.dumps(check_row(row.data, row.month_first)),))
    return {"id": new_id, "data": row.data}


@router.put("/rows/{row_id}")
def edit_row(row_id: int, row: Row):
    found = run("SELECT data FROM records WHERE id = ?", (row_id,))[0]
    if not found:
        raise HTTPException(404, "That row was deleted. Refresh the page.")
    # only the cells that were sent change, so other people's cells are kept
    data = {**json.loads(found[0][0]), **check_row(row.data, row.month_first)}
    run("UPDATE records SET data = ? WHERE id = ?", (json.dumps(data), row_id))
    return {"id": row_id, "data": data}


@router.delete("/rows/{row_id}")
def delete_row(row_id: int):
    run("DELETE FROM records WHERE id = ?", (row_id,))
    return {"id": row_id}


@router.put("/order")
def save_order(order: Order):
    for position, row_id in enumerate(order.rows, 1):
        run("UPDATE records SET position = ? WHERE id = ?", (position, row_id))
    for position, column_id in enumerate(order.columns, 1):
        run("UPDATE cols SET position = ? WHERE id = ?", (position, column_id))
    return {"ok": True}
