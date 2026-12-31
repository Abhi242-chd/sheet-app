"""The shapes of the data the browser sends."""
from typing import Literal

from pydantic import BaseModel

class Column(BaseModel):
    name: str


class Row(BaseModel):
    data: dict          # {column id: value}
    month_first: bool = False


class Order(BaseModel):
    rows: list[int] = []
    columns: list[int] = []


class ColumnType(BaseModel):
    type: Literal["text", "number", "code", "id", "date"]
    month_first: bool = False


class Align(BaseModel):
    align: Literal["left", "center", "right"]
