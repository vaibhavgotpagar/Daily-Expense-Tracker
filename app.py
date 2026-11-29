
import os
import sqlite3
import csv
import calendar

from io import StringIO, BytesIO
from datetime import date, timedelta

import psycopg
from psycopg.rows import dict_row

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, make_response, send_file
)

from werkzeug.security import generate_password_hash, check_password_hash

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
)
from reportlab.lib.styles import getSampleStyleSheet


# ========================================
# FLASK CONFIGURATION
# ========================================

app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "development-only-secret-key"
)

DATABASE = "expenses.db"


# ========================================
# DATABASE CONNECTION
# LOCAL = SQLITE
# RENDER = POSTGRESQL
# ========================================

class PostgresConnection:

    def __init__(self, connection):
        self.connection = connection

    def execute(self, query, params=()):
        query = query.replace("?", "%s")
        return self.connection.execute(query, params)

    def commit(self):
        self.connection.commit()

    def close(self):
        self.connection.close()


def get_db():

    database_url = os.environ.get("DATABASE_URL", "").strip()

    if database_url:

        # Support postgres:// URLs as well
        if database_url.startswith("postgres://"):
            database_url = database_url.replace(
                "postgres://",
                "postgresql://",
                1
            )

        connection = psycopg.connect(
            database_url,
            row_factory=dict_row,
            connect_timeout=15
        )

        return PostgresConnection(connection)

    # LOCAL SQLITE DATABASE
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row

    return conn


# ========================================
# CREATE DATABASE TABLES
# ========================================

def create_table():

    conn = get_db()

    try:

        database_url = os.environ.get("DATABASE_URL", "").strip()

        if database_url:

            # POSTGRESQL TABLES

            conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id BIGSERIAL PRIMARY KEY,
                    username TEXT UNIQUE NOT NULL,
                    password TEXT NOT NULL
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS expenses (
                    id BIGSERIAL PRIMARY KEY,
                    description TEXT NOT NULL,
                    amount DOUBLE PRECISION NOT NULL,
                    category TEXT NOT NULL,
                    date TEXT NOT NULL,
                    user_id BIGINT
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS budgets (
                    id BIGSERIAL PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    month TEXT NOT NULL,
                    amount DOUBLE PRECISION NOT NULL,
                    UNIQUE(user_id, month)
                )
            """)

            conn.execute("""
                ALTER TABLE expenses
                ADD COLUMN IF NOT EXISTS user_id BIGINT
            """)

        else:

            # SQLITE TABLES

            conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password TEXT NOT NULL
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS expenses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    description TEXT NOT NULL,
                    amount REAL NOT NULL,
                    category TEXT NOT NULL,
                    date TEXT NOT NULL,
                    user_id INTEGER
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS budgets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    month TEXT NOT NULL,
                    amount REAL NOT NULL,
                    UNIQUE(user_id, month)
                )
            """)

            columns = [
                row["name"]
                for row in conn.execute(
                    "PRAGMA table_info(expenses)"
                ).fetchall()
            ]

            if "user_id" not in columns:
                conn.execute("""
                    ALTER TABLE expenses
                    ADD COLUMN user_id INTEGER
                """)

        conn.commit()

    finally:
        conn.close()


# ========================================
# FILTER EXPENSES
# ========================================

def get_filtered_expenses(user_id):

    search = request.args.get("search", "").strip()
    category = request.args.get("category", "").strip()
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()

    query = "SELECT * FROM expenses WHERE user_id = ?"
    params = [user_id]

    if search:
        query += " AND description LIKE ?"
        params.append("%" + search + "%")

    if category:
        query += " AND category = ?"
        params.append(category)

    if start_date:
        query += " AND date >= ?"
        params.append(start_date)

    if end_date:
        query += " AND date <= ?"
        params.append(end_date)

    query += " ORDER BY date DESC, id DESC"

    conn = get_db()

    try:
        expenses = conn.execute(query, params).fetchall()
    finally:
        conn.close()

    return expenses


# ========================================
# REGISTER
# ========================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        username = request.form["username"].strip()
        password = request.form["password"]

        if not username or not password:
            flash("Username and password are required!")
            return redirect(url_for("register"))

        hashed_password = generate_password_hash(password)

        conn = get_db()

        try:

            conn.execute(
                """
                INSERT INTO users (username, password)
                VALUES (?, ?)
                """,
                (username, hashed_password)
            )

            conn.commit()

            flash("Registration successful! Please login.")
            return redirect(url_for("login"))

        except (sqlite3.IntegrityError, psycopg.errors.UniqueViolation):

            flash("Username already exists!")
            return redirect(url_for("register"))

        finally:
            conn.close()

    return render_template("register.html")


# ========================================
# LOGIN
# ========================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        username = request.form["username"].strip()
        password = request.form["password"]

        conn = get_db()

        try:

            user = conn.execute(
                """
                SELECT * FROM users
                WHERE username = ?
                """,
                (username,)
            ).fetchone()

        finally:
            conn.close()

        if user and check_password_hash(user["password"], password):

            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]

            return redirect(url_for("index"))

        flash("Invalid username or password!")

    return render_template("login.html")


# ========================================
# LOGOUT
# ========================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


# ========================================
# SET MONTHLY BUDGET
# ========================================

@app.route("/set_budget", methods=["POST"])
def set_budget():

    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = session["user_id"]
    budget_month = date.today().strftime("%Y-%m")

    try:

        budget_amount = float(
            request.form["budget_amount"]
        )

        if budget_amount <= 0:
            flash("Budget must be greater than zero!")
            return redirect(url_for("index"))

    except (ValueError, TypeError):

        flash("Please enter a valid budget amount!")
        return redirect(url_for("index"))

    conn = get_db()

    try:

        conn.execute("""
            INSERT INTO budgets (user_id, month, amount)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id, month)
            DO UPDATE SET amount = excluded.amount
        """, (
            user_id,
            budget_month,
            budget_amount
        ))

        conn.commit()

    finally:
        conn.close()

    flash("Monthly budget saved successfully!")

    return redirect(url_for("index"))


# ========================================
# DASHBOARD
# ========================================

@app.route("/", methods=["GET", "POST"])
def index():

    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = session["user_id"]

    # ADD EXPENSE

    if request.method == "POST":

        description = request.form["description"].strip()
        amount = request.form["amount"]
        category = request.form["category"]
        expense_date = request.form["date"]

        try:

            amount = float(amount)

            if amount <= 0:
                flash("Amount must be greater than zero!")
                return redirect(url_for("index"))

            date.fromisoformat(expense_date)

        except (ValueError, TypeError):

            flash("Please enter valid expense details!")
            return redirect(url_for("index"))

        if not description or not category:
            flash("Description and category are required!")
            return redirect(url_for("index"))

        conn = get_db()

        try:

            conn.execute("""
                INSERT INTO expenses
                (description, amount, category, date, user_id)
                VALUES (?, ?, ?, ?, ?)
            """, (
                description,
                amount,
                category,
                expense_date,
                user_id
            ))

            conn.commit()

        finally:
            conn.close()

        flash("Expense added successfully!")

        return redirect(url_for("index"))

    # ALL EXPENSES

    conn = get_db()

    try:

        all_expenses = conn.execute("""
            SELECT * FROM expenses
            WHERE user_id = ?
            ORDER BY date DESC
        """, (user_id,)).fetchall()

        total = sum(
            float(row["amount"])
            for row in all_expenses
        )

        # CURRENT MONTH

        today = date.today()

        current_month = today.strftime("%Y-%m")
        current_month_label = today.strftime("%B %Y")

        current_month_start = today.replace(day=1)

        # MONTHLY EXPENSE TOTAL

        monthly_total = conn.execute("""
            SELECT COALESCE(SUM(amount), 0) AS total
            FROM expenses
            WHERE user_id = ? AND date LIKE ?
        """, (
            user_id,
            current_month + "%"
        )).fetchone()["total"]

        monthly_total = float(monthly_total)

        # CURRENT PERIOD SPENDING

        current_period_total = conn.execute("""
            SELECT COALESCE(SUM(amount), 0) AS total
            FROM expenses
            WHERE user_id = ?
            AND date BETWEEN ? AND ?
        """, (
            user_id,
            current_month_start.isoformat(),
            today.isoformat()
        )).fetchone()["total"]

        current_period_total = float(current_period_total)

        # PREVIOUS MONTH

        previous_month_end = (
            current_month_start - timedelta(days=1)
        )

        previous_month_start = previous_month_end.replace(day=1)

        previous_month_days = calendar.monthrange(
            previous_month_start.year,
            previous_month_start.month
        )[1]

        comparison_days = min(today.day, previous_month_days)

        previous_period_end = previous_month_start.replace(
            day=comparison_days
        )

        previous_month_label = previous_month_start.strftime(
            "%B %Y"
        )

        previous_period_total = conn.execute("""
            SELECT COALESCE(SUM(amount), 0) AS total
            FROM expenses
            WHERE user_id = ?
            AND date BETWEEN ? AND ?
        """, (
            user_id,
            previous_month_start.isoformat(),
            previous_period_end.isoformat()
        )).fetchone()["total"]

        previous_period_total = float(previous_period_total)

        # DAILY AVERAGE

        daily_average = (
            current_period_total / today.day
            if today.day > 0 else 0
        )

        # HIGHEST SPENDING CATEGORY

        monthly_top_category = conn.execute("""
            SELECT category, SUM(amount) AS total
            FROM expenses
            WHERE user_id = ?
            AND date BETWEEN ? AND ?
            GROUP BY category
            ORDER BY total DESC
            LIMIT 1
        """, (
            user_id,
            current_month_start.isoformat(),
            today.isoformat()
        )).fetchone()

        if monthly_top_category:

            top_category_name = monthly_top_category["category"]

            top_category_amount = float(
                monthly_top_category["total"]
            )

        else:

            top_category_name = "No data"
            top_category_amount = 0

        # SPENDING COMPARISON

        comparison_percent = None

        if previous_period_total > 0:

            comparison_percent = (
                (
                    current_period_total - previous_period_total
                ) / previous_period_total
            ) * 100

            if comparison_percent > 0:

                comparison_message = (
                    f"Spending increased by "
                    f"{comparison_percent:.1f}%"
                )

                spending_insight = (
                    "Your spending is higher than the previous period."
                )

                comparison_direction = "increase"

            elif comparison_percent < 0:

                comparison_message = (
                    f"Spending decreased by "
                    f"{abs(comparison_percent):.1f}%"
                )

                spending_insight = (
                    "Great! Your spending is lower than the previous period."
                )

                comparison_direction = "decrease"

            else:

                comparison_message = "Spending remains the same"

                spending_insight = (
                    "Your spending is unchanged compared with the previous period."
                )

                comparison_direction = "same"

        else:

            if current_period_total > 0:

                comparison_message = (
                    "No previous spending available for comparison"
                )

                spending_insight = (
                    "Start tracking your expenses to build spending history."
                )

                comparison_direction = "new"

            else:

                comparison_message = "No spending recorded yet"

                spending_insight = (
                    "Add your first expense to see your spending insights."
                )

                comparison_direction = "none"

        # CATEGORY TOTALS

        category_totals = conn.execute("""
            SELECT category, SUM(amount) AS total
            FROM expenses
            WHERE user_id = ?
            GROUP BY category
        """, (user_id,)).fetchall()

        # MONTHLY BAR CHART DATA

        monthly_data = conn.execute("""
            SELECT
                substr(date, 1, 7) AS month,
                SUM(amount) AS total
            FROM expenses
            WHERE user_id = ?
            GROUP BY substr(date, 1, 7)
            ORDER BY month
        """, (user_id,)).fetchall()

        # MONTHLY BUDGET

        budget_record = conn.execute("""
            SELECT amount FROM budgets
            WHERE user_id = ? AND month = ?
        """, (
            user_id,
            current_month
        )).fetchone()

        monthly_budget = (
            float(budget_record["amount"])
            if budget_record else 0
        )

    finally:
        conn.close()

    # BUDGET CALCULATIONS

    budget_remaining = max(
        0,
        monthly_budget - float(monthly_total)
    )

    budget_percent = (
        (float(monthly_total) / monthly_budget) * 100
        if monthly_budget > 0 else 0
    )

    budget_progress = min(budget_percent, 100)

    budget_exceeded = (
        monthly_budget > 0
        and monthly_total > monthly_budget
    )

    # FILTERED EXPENSES

    expenses = get_filtered_expenses(user_id)

    filtered_total = sum(
        float(row["amount"])
        for row in expenses
    )

    # CHART DATA

    monthly_labels = [
        row["month"] for row in monthly_data
    ]

    monthly_amounts = [
        float(row["total"]) for row in monthly_data
    ]

    return render_template(
        "index.html",

        # EXISTING FEATURES

        expenses=expenses,
        total=total,
        monthly_total=monthly_total,
        category_totals=category_totals,

        monthly_labels=monthly_labels,
        monthly_amounts=monthly_amounts,

        search=request.args.get("search", ""),
        selected_category=request.args.get("category", ""),
        start_date=request.args.get("start_date", ""),
        end_date=request.args.get("end_date", ""),

        filtered_total=filtered_total,

        monthly_budget=monthly_budget,
        budget_remaining=budget_remaining,
        budget_percent=budget_percent,
        budget_progress=budget_progress,
        budget_exceeded=budget_exceeded,

        current_month_label=current_month_label,

        # SMART ANALYTICS

        current_period_total=current_period_total,
        daily_average=daily_average,

        top_category_name=top_category_name,
        top_category_amount=top_category_amount,

        previous_period_total=previous_period_total,
        previous_month_label=previous_month_label,

        comparison_percent=comparison_percent,
        comparison_message=comparison_message,
        comparison_direction=comparison_direction,

        spending_insight=spending_insight
    )


# ========================================
# EDIT EXPENSE
# ========================================

@app.route("/edit/<int:expense_id>", methods=["GET", "POST"])
def edit_expense(expense_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db()

    try:

        expense = conn.execute("""
            SELECT * FROM expenses
            WHERE id = ? AND user_id = ?
        """, (
            expense_id,
            session["user_id"]
        )).fetchone()

        if expense is None:

            flash("Expense not found!")

            return redirect(url_for("index"))

        if request.method == "POST":

            description = request.form["description"].strip()
            amount = request.form["amount"]
            category = request.form["category"]
            expense_date = request.form["date"]

            try:

                amount = float(amount)

                if amount <= 0:
                    flash("Amount must be greater than zero!")
                    return redirect(
                        url_for("edit_expense", expense_id=expense_id)
                    )

                date.fromisoformat(expense_date)

            except (ValueError, TypeError):

                flash("Please enter valid expense details!")

                return redirect(
                    url_for("edit_expense", expense_id=expense_id)
                )

            conn.execute("""
                UPDATE expenses
                SET description = ?,
                    amount = ?,
                    category = ?,
                    date = ?
                WHERE id = ? AND user_id = ?
            """, (
                description,
                amount,
                category,
                expense_date,
                expense_id,
                session["user_id"]
            ))

            conn.commit()

            flash("Expense updated successfully!")

            return redirect(url_for("index"))

    finally:
        conn.close()

    return render_template("edit.html", expense=expense)


# ========================================
# DELETE EXPENSE
# ========================================

@app.route("/delete/<int:expense_id>")
def delete_expense(expense_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db()

    try:

        conn.execute("""
            DELETE FROM expenses
            WHERE id = ? AND user_id = ?
        """, (
            expense_id,
            session["user_id"]
        ))

        conn.commit()

    finally:
        conn.close()

    flash("Expense deleted successfully!")

    return redirect(url_for("index"))


# ========================================
# EXPORT CSV
# ========================================

@app.route("/export")
def export_expenses():

    if "user_id" not in session:
        return redirect(url_for("login"))

    expenses = get_filtered_expenses(
        session["user_id"]
    )

    output = StringIO()

    writer = csv.writer(output)

    writer.writerow([
        "ID",
        "Date",
        "Category",
        "Description",
        "Amount"
    ])

    for expense in expenses:

        writer.writerow([
            expense["id"],
            expense["date"],
            expense["category"],
            expense["description"],
            expense["amount"]
        ])

    response = make_response(
        "\ufeff" + output.getvalue()
    )

    response.headers["Content-Disposition"] = (
        "attachment; filename=Daily_Expense_Report.csv"
    )

    response.headers["Content-Type"] = (
        "text/csv; charset=utf-8"
    )

    return response


# ========================================
# DOWNLOAD PDF
# ========================================

@app.route("/download_pdf")
def download_pdf():

    if "user_id" not in session:
        return redirect(url_for("login"))

    expenses = get_filtered_expenses(
        session["user_id"]
    )

    total = sum(
        float(row["amount"])
        for row in expenses
    )

    buffer = BytesIO()

    pdf = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=30,
        leftMargin=30,
        topMargin=35,
        bottomMargin=35
    )

    styles = getSampleStyleSheet()

    content = []

    content.append(Paragraph(
        "Daily Expense Tracker - Report",
        styles["Title"]
    ))

    content.append(Spacer(1, 12))

    content.append(Paragraph(
        "User: " + session.get("username", ""),
        styles["Normal"]
    ))

    content.append(Paragraph(
        "Report Date: " + date.today().strftime("%d-%m-%Y"),
        styles["Normal"]
    ))

    content.append(Spacer(1, 20))

    content.append(Paragraph(
        "Expense Details",
        styles["Heading2"]
    ))

    table_data = [
        [
            "ID",
            "Date",
            "Category",
            "Description",
            "Amount (Rs.)"
        ]
    ]

    for expense in expenses:

        table_data.append([
            str(expense["id"]),
            str(expense["date"]),
            str(expense["category"]),
            str(expense["description"])[:40],
            "{:.2f}".format(float(expense["amount"]))
        ])

    table = Table(
        table_data,
        colWidths=[30, 75, 75, 190, 100],
        repeatRows=1
    )

    table.setStyle(TableStyle([

        (
            "BACKGROUND",
            (0, 0),
            (-1, 0),
            colors.HexColor("#6C3CE1")
        ),

        (
            "TEXTCOLOR",
            (0, 0),
            (-1, 0),
            colors.white
        ),

        (
            "FONTNAME",
            (0, 0),
            (-1, 0),
            "Helvetica-Bold"
        ),

        (
            "GRID",
            (0, 0),
            (-1, -1),
            0.5,
            colors.grey
        ),

        (
            "PADDING",
            (0, 0),
            (-1, -1),
            7
        ),

        (
            "VALIGN",
            (0, 0),
            (-1, -1),
            "MIDDLE"
        ),

        (
            "ROWBACKGROUNDS",
            (0, 1),
            (-1, -1),
            [
                colors.white,
                colors.HexColor("#F1ECFF")
            ]
        )

    ]))

    content.append(table)

    content.append(Spacer(1, 20))

    content.append(Paragraph(
        "<b>Total Expenses: Rs. {:.2f}</b>".format(total),
        styles["Heading2"]
    ))

    pdf.build(content)

    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name="Daily_Expense_Report.pdf",
        mimetype="application/pdf"
    )


# ========================================
# INITIALIZE DATABASE
# IMPORTANT FOR GUNICORN / RENDER
# ========================================

create_table()


# ========================================
# LOCAL DEVELOPMENT SERVER
# ========================================

if __name__ == "__main__":

    app.run(
        debug=False,
        host="127.0.0.1",
        port=5000
    )
