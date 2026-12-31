"""Start here: this file only connects the parts together."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

import database
from auth import protect
from routes import columns, pages, rows

database.setup()

app = FastAPI()
protect(app)                                    # nothing opens without login
app.include_router(pages.router)
app.include_router(rows.router)
app.include_router(columns.router)
app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")
