import os
import tempfile

# use a throwaway database, so your real data is never touched
folder = tempfile.mkdtemp()
os.environ["DB_FILE"] = os.path.join(folder, "test.db")
os.environ["PASS_FILE"] = os.path.join(folder, ".pass")
with open(os.environ["PASS_FILE"], "w") as file:
    file.write("admin:secret\nadmin2:secret\n")

import pytest
from fastapi.testclient import TestClient

import database
import main
import validation

client = TestClient(main.app)
LOGIN = {"username": "admin", "password": "secret"}


@pytest.fixture(autouse=True)
def empty_database():
    """Every test starts with a fresh database."""
    if os.path.exists(database.DB_FILE):
        os.remove(database.DB_FILE)
    database.setup()
    client.post("/login", json=LOGIN)


def column_names():
    return [c["name"] for c in client.get("/table").json()["columns"]]


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_starts_with_two_columns():
    assert column_names() == ["Name", "Quantity"]


def test_add_column():
    assert client.post("/columns", json={"name": " Price "}).status_code == 200
    assert column_names() == ["Name", "Quantity", "Price"]


@pytest.mark.parametrize("name", ["Name", "name", " QUANTITY "])
def test_duplicate_column_is_rejected(name):
    assert client.post("/columns", json={"name": name}).status_code == 409
    assert len(column_names()) == 2


def test_empty_column_is_rejected():
    assert client.post("/columns", json={"name": "   "}).status_code == 400


def test_add_and_edit_row():
    row_id = client.post("/rows", json={"data": {"1": "pen"}}).json()["id"]
    client.put(f"/rows/{row_id}", json={"data": {"1": "pen", "2": "5"}})
    assert client.get("/table").json()["rows"] == [
        {"id": row_id, "data": {"1": "pen", "2": "5"}}
    ]


def test_bad_row_is_rejected():
    assert client.post("/rows", json={"data": "not a row"}).status_code == 422


def test_rename_column_keeps_data():
    client.post("/rows", json={"data": {"1": "pen"}})
    assert client.put("/columns/1", json={"name": "Item"}).status_code == 200
    assert column_names() == ["Item", "Quantity"]
    assert client.get("/table").json()["rows"][0]["data"] == {"1": "pen"}


def test_rename_to_existing_name_is_rejected():
    assert client.put("/columns/1", json={"name": "quantity"}).status_code == 409


def test_rename_missing_column():
    assert client.put("/columns/99", json={"name": "Other"}).status_code == 404


def add(name):
    return client.post("/rows", json={"data": {"1": name}}).json()["id"]


def row_names():
    return [r["data"]["1"] for r in client.get("/table").json()["rows"]]


def test_delete_row():
    row_id = add("pen")
    add("book")
    client.delete(f"/rows/{row_id}")
    assert row_names() == ["book"]


def test_delete_column_removes_its_values():
    client.post("/rows", json={"data": {"1": "pen", "2": "5"}})
    client.delete("/columns/2")
    assert column_names() == ["Name"]
    assert client.get("/table").json()["rows"][0]["data"] == {"1": "pen"}
    assert client.delete("/columns/1").status_code == 400


def test_order_is_saved():
    a, b = add("a"), add("b")
    client.put("/order", json={"rows": [b, a], "columns": [2, 1]})
    assert row_names() == ["b", "a"]
    assert column_names() == ["Quantity", "Name"]


def set_type(column_id, kind):
    return client.put(f"/columns/{column_id}/type", json={"type": kind})


def test_date_is_stored_as_iso():
    set_type(2, "date")
    saved = client.post("/rows", json={"data": {"2": "31-12-2026"}}).json()
    assert saved["data"]["2"] == "2026-12-31"


@pytest.mark.parametrize("bad", ["31-02-2026", "13-13-2026", "31-12-6", "hello"])
def test_bad_date_is_refused(bad):
    set_type(2, "date")
    assert client.post("/rows", json={"data": {"2": bad}}).status_code == 422


def test_code_keeps_zeros_and_refuses_spaces():
    set_type(1, "code")
    assert client.post("/rows", json={"data": {"1": "007"}}).json()["data"]["1"] == "007"
    assert client.post("/rows", json={"data": {"1": "a b"}}).status_code == 422


def test_type_change_is_refused_if_data_does_not_fit():
    add("pen")
    assert set_type(1, "date").status_code == 422
    assert client.get("/table").json()["columns"][0]["type"] == "text"


@pytest.mark.parametrize("typed", ["31-12-2026", "12/31/2026", "2026.12.31", "31 Dec 2026", "December 31, 2026"])
def test_date_is_detected(typed):
    assert validation.to_date(typed) == "2026-12-31"


def test_unclear_date_follows_the_users_format():
    assert validation.to_date("03/04/2026") == "2026-04-03"
    assert validation.to_date("03/04/2026", month_first=True) == "2026-03-04"


def test_id_allows_spaces():
    set_type(1, "id")
    assert client.post("/rows", json={"data": {"1": "AB 007"}}).json()["data"]["1"] == "AB 007"


def test_two_digit_year():
    assert validation.to_date("10/9/25") == "2025-09-10"


def test_numbers_are_stored_as_numbers():
    set_type(2, "number")
    for typed, stored in [("5", 5), ("2.5", 2.5), ("=B1*2", "=B1*2")]:
        assert client.post("/rows", json={"data": {"2": typed}}).json()["data"]["2"] == stored
    assert client.post("/rows", json={"data": {"2": "abc"}}).status_code == 422


def test_alignment_is_saved():
    client.put("/columns/1/align", json={"align": "right"})
    assert client.get("/table").json()["columns"][0]["align"] == "right"


@pytest.mark.parametrize("path", ["/table", "/health", "/docs", "/openapi.json"])
def test_nothing_opens_without_login(path):
    assert TestClient(main.app).get(path).status_code == 401


def test_wrong_password_is_refused():
    wrong = {"username": "admin", "password": "nope"}
    assert TestClient(main.app).post("/login", json=wrong).status_code == 401


def test_editing_one_cell_keeps_the_others():
    row_id = client.post("/rows", json={"data": {"1": "pen", "2": "5"}}).json()["id"]
    client.put(f"/rows/{row_id}", json={"data": {"2": "6"}})
    assert client.get("/table").json()["rows"][0]["data"] == {"1": "pen", "2": "6"}


def test_day_name_is_ignored():
    assert validation.to_date("Thursday 31-December-2026") == "2026-12-31"


def test_second_user_can_log_in():
    other = TestClient(main.app)
    assert other.post("/login", json={"username": "admin2", "password": "secret"}).status_code == 200
    assert other.get("/session").json() == {"user": "admin2"}
