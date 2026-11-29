
import sqlite3
from datetime import date

import pytest
import app as app_module


# CREATE A TEMPORARY DATABASE FOR EVERY TEST
@pytest.fixture
def client(tmp_path, monkeypatch):

    test_database = tmp_path / "test_expenses.db"

    # Never use the real expenses.db during tests
    monkeypatch.setattr(
        app_module,
        "DATABASE",
        str(test_database)
    )

    app_module.app.config.update(
        TESTING=True
    )

    app_module.create_table()

    with app_module.app.test_client() as test_client:
        yield test_client


# HELPER: REGISTER AND LOGIN
def register_and_login(client, username="testuser"):

    client.post(
        "/register",
        data={
            "username": username,
            "password": "Test12345"
        },
        follow_redirects=True
    )

    response = client.post(
        "/login",
        data={
            "username": username,
            "password": "Test12345"
        },
        follow_redirects=False
    )

    assert response.status_code == 302


# HELPER: ADD EXPENSE
def add_test_expense(client):

    client.post(
        "/",
        data={
            "description": "Test Food",
            "amount": "250",
            "category": "Food",
            "date": date.today().isoformat()
        },
        follow_redirects=True
    )


# TEST 1: USER REGISTRATION
def test_user_registration(client):

    response = client.post(
        "/register",
        data={
            "username": "vaibhav",
            "password": "Test12345"
        },
        follow_redirects=True
    )

    assert response.status_code == 200

    conn = app_module.get_db()

    user = conn.execute(
        "SELECT * FROM users WHERE username = ?",
        ("vaibhav",)
    ).fetchone()

    conn.close()

    assert user is not None


# TEST 2: USER LOGIN
def test_user_login(client):

    client.post(
        "/register",
        data={
            "username": "loginuser",
            "password": "Test12345"
        }
    )

    response = client.post(
        "/login",
        data={
            "username": "loginuser",
            "password": "Test12345"
        }
    )

    assert response.status_code == 302
    assert response.location.endswith("/")


# TEST 3: DASHBOARD ACCESS
def test_dashboard_access(client):

    register_and_login(client)

    response = client.get("/")

    assert response.status_code == 200

    assert b"Daily Expense Tracker" in response.data


# TEST 4: ADD EXPENSE
def test_add_expense(client):

    register_and_login(client)

    add_test_expense(client)

    conn = app_module.get_db()

    expense = conn.execute(
        "SELECT * FROM expenses WHERE description = ?",
        ("Test Food",)
    ).fetchone()

    conn.close()

    assert expense is not None
    assert expense["category"] == "Food"
    assert float(expense["amount"]) == 250


# TEST 5: EDIT EXPENSE
def test_edit_expense(client):

    register_and_login(client)

    add_test_expense(client)

    conn = app_module.get_db()

    expense = conn.execute(
        "SELECT * FROM expenses"
    ).fetchone()

    conn.close()

    response = client.post(
        f"/edit/{expense['id']}",
        data={
            "description": "Updated Food",
            "amount": "400",
            "category": "Food",
            "date": date.today().isoformat()
        },
        follow_redirects=True
    )

    assert response.status_code == 200

    conn = app_module.get_db()

    updated = conn.execute(
        "SELECT * FROM expenses WHERE id = ?",
        (expense["id"],)
    ).fetchone()

    conn.close()

    assert updated["description"] == "Updated Food"
    assert float(updated["amount"]) == 400


# TEST 6: DELETE EXPENSE
def test_delete_expense(client):

    register_and_login(client)

    add_test_expense(client)

    conn = app_module.get_db()

    expense = conn.execute(
        "SELECT * FROM expenses"
    ).fetchone()

    conn.close()

    response = client.get(
        f"/delete/{expense['id']}",
        follow_redirects=True
    )

    assert response.status_code == 200

    conn = app_module.get_db()

    deleted = conn.execute(
        "SELECT * FROM expenses WHERE id = ?",
        (expense["id"],)
    ).fetchone()

    conn.close()

    assert deleted is None


# TEST 7: MONTHLY BUDGET
def test_monthly_budget(client):

    register_and_login(client)

    response = client.post(
        "/set_budget",
        data={
            "budget_amount": "10000"
        },
        follow_redirects=True
    )

    assert response.status_code == 200

    conn = app_module.get_db()

    user_id = conn.execute(
        "SELECT id FROM users WHERE username = ?",
        ("testuser",)
    ).fetchone()["id"]

    budget = conn.execute(
        """
        SELECT * FROM budgets
        WHERE user_id = ? AND month = ?
        """,
        (
            user_id,
            date.today().strftime("%Y-%m")
        )
    ).fetchone()

    conn.close()

    assert budget is not None
    assert float(budget["amount"]) == 10000


# TEST 8: SMART ANALYTICS
def test_smart_expense_analytics(client):

    register_and_login(client)

    add_test_expense(client)

    response = client.get("/")

    assert response.status_code == 200

    assert b"Daily Average Expense" in response.data
    assert b"Highest Spending Category" in response.data
    assert b"Monthly Spending Comparison" in response.data
    assert b"Smart Spending Insight" in response.data

    assert b"Food" in response.data
