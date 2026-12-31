"""Checks and tidies values before they are saved."""
import math
import re
from datetime import date

from fastapi import HTTPException

from database import run

MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()

def to_date(text, month_first=False):
    """Work out which date was typed and return it as YYYY-MM-DD, or None."""
    parts = re.findall(r"\d+|[a-zA-Z]+", text)
    # ignore day names such as "Mon": the date itself is enough
    parts = [p for p in parts if p[:3].lower() not in "mon tue wed thu fri sat sun".split()]
    words = [p for p in parts if p.isalpha()]
    if len(parts) != 3:
        return None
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
