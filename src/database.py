"""Everything that touches the database file."""
import json
import os
import sqlite3
from pathlib import Path

DB_FILE = os.getenv("DB_FILE", Path(__file__).parent / "sheets.db")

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
