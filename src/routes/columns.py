"""Add, rename, retype, align and delete columns."""
import json

from fastapi import APIRouter, HTTPException

from database import run
from models import Align, Column, ColumnType
from validation import check_value

router = APIRouter()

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


@router.post("/columns")
def add_column(column: Column):
    name = check_name(column.name)
    _, new_id = run("INSERT INTO cols (name, position) VALUES (?, (SELECT IFNULL(MAX(position), 0) + 1 FROM cols))", (name,))
    return {"id": new_id, "name": name}


@router.put("/columns/{column_id}")
def rename_column(column_id: int, column: Column):
    name = check_name(column.name, column_id)
    if not run("SELECT id FROM cols WHERE id = ?", (column_id,))[0]:
        raise HTTPException(404, "Column not found")
    run("UPDATE cols SET name = ? WHERE id = ?", (name, column_id))
    return {"id": column_id, "name": name}


@router.put("/columns/{column_id}/type")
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


@router.put("/columns/{column_id}/align")
def set_align(column_id: int, new: Align):
    run("UPDATE cols SET align = ? WHERE id = ?", (new.align, column_id))
    return {"id": column_id, "align": new.align}


@router.delete("/columns/{column_id}")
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
