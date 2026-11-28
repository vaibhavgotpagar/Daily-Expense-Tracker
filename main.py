import csv
import os
import re
import hashlib
import secrets
import hmac
from datetime import datetime

USERS_FILE = "users.csv"
OLD_EXPENSES_FILE = "expenses.csv"
ITERATIONS = 300000

def hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode(), salt.encode("utf-8"), ITERATIONS
    ).hex()

def load_users():
    if not os.path.exists(USERS_FILE):
        return {}

    with open(USERS_FILE, "r", newline="") as f:
        return {
            row["username"]: row
            for row in csv.DictReader(f)
        }

def save_user(username, password):
    salt = secrets.token_hex(16)
    password_hash = hash_password(password, salt)
    file_exists = os.path.exists(USERS_FILE)

    with open(USERS_FILE, "a", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["username", "salt", "password_hash"]
        )
        if not file_exists:
            writer.writeheader()

        writer.writerow({
            "username": username,
            "salt": salt,
            "password_hash": password_hash
        })

def expense_file(username):
    return f"expenses_{username}.csv"

def create_expense_file(username):
    filename = expense_file(username)

    if os.path.exists(filename):
        return

    # First account gets a copy of the old expenses.
    users = load_users()
    if len(users) == 1 and os.path.exists(OLD_EXPENSES_FILE):
        with open(OLD_EXPENSES_FILE, "r", newline="") as old:
            rows = list(csv.DictReader(old))
    else:
        rows = []

    with open(filename, "w", newline="") as f:
        fields = ["id", "date", "category", "description", "amount"]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

def read_expenses(username):
    filename = expense_file(username)
    with open(filename, "r", newline="") as f:
        return list(csv.DictReader(f))

def write_expenses(username, expenses):
    filename = expense_file(username)
    fields = ["id", "date", "category", "description", "amount"]

    with open(filename, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(expenses)

def register():
    print("\n--- REGISTER ---")
    username = input("Create username: ").strip()

    if not re.fullmatch(r"[A-Za-z0-9_-]{3,20}", username):
        print("Username must be 3-20 letters, numbers, _ or -.")
        return

    users = load_users()
    if username in users:
        print("Username already exists.")
        return

    password = input("Create password (minimum 8 characters): ")
    if len(password) < 8:
        print("Password must be at least 8 characters.")
        return

    confirm = input("Confirm password: ")
    if password != confirm:
        print("Passwords do not match.")
        return

    save_user(username, password)
    create_expense_file(username)
    print("Registration successful!")

def login():
    print("\n--- LOGIN ---")
    username = input("Username: ").strip()
    password = input("Password: ")

    users = load_users()
    user = users.get(username)

    if not user:
        print("Invalid username or password.")
        return None

    entered_hash = hash_password(password, user["salt"])

    if hmac.compare_digest(entered_hash, user["password_hash"]):
        create_expense_file(username)
        print("Login successful! Welcome", username)
        return username

    print("Invalid username or password.")
    return None

def change_password(username):
    users = load_users()
    user = users[username]

    old_password = input("Current password: ")
    old_hash = hash_password(old_password, user["salt"])

    if not hmac.compare_digest(old_hash, user["password_hash"]):
        print("Current password is incorrect.")
        return

    new_password = input("New password (minimum 8 characters): ")
    if len(new_password) < 8:
        print("Password must be at least 8 characters.")
        return

    confirm = input("Confirm new password: ")
    if new_password != confirm:
        print("Passwords do not match.")
        return

    salt = secrets.token_hex(16)
    user["salt"] = salt
    user["password_hash"] = hash_password(new_password, salt)

    with open(USERS_FILE, "w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["username", "salt", "password_hash"]
        )
        writer.writeheader()
        writer.writerows(users.values())

    print("Password changed successfully!")

def add_expense(username):
    print("\n--- ADD EXPENSE ---")
    date = input("Date (YYYY-MM-DD): ").strip()

    try:
        datetime.strptime(date, "%Y-%m-%d")
        category = input("Category: ").strip()
        description = input("Description: ").strip()
        amount = float(input("Amount: "))

        if amount <= 0 or not category:
            print("Enter a valid category and positive amount.")
            return

        expenses = read_expenses(username)
        next_id = max(
            [int(e["id"]) for e in expenses], default=0
        ) + 1

        expenses.append({
            "id": next_id,
            "date": date,
            "category": category,
            "description": description,
            "amount": amount
        })

        write_expenses(username, expenses)
        print("Expense added successfully!")

    except ValueError:
        print("Invalid date or amount.")

def view_expenses(username):
    expenses = read_expenses(username)

    print("\n--- YOUR EXPENSES ---")
    if not expenses:
        print("No expenses found.")
        return

    total = 0
    for e in expenses:
        amount = float(e["amount"])
        total += amount
        print(
            f'{e["id"]} | {e["date"]} | {e["category"]} | '
            f'{e["description"]} | ₹ {amount:.2f}'
        )

    print(f"Total Expenses: ₹ {total:.2f}")

def update_expense(username):
    expenses = read_expenses(username)
    try:
        expense_id = int(input("Enter Expense ID to update: "))
        for e in expenses:
            if int(e["id"]) == expense_id:
                e["date"] = input("New date (YYYY-MM-DD): ").strip()
                datetime.strptime(e["date"], "%Y-%m-%d")
                e["category"] = input("New category: ").strip()
                e["description"] = input("New description: ").strip()
                e["amount"] = float(input("New amount: "))
                if float(e["amount"]) <= 0:
                    print("Amount must be positive.")
                    return
                write_expenses(username, expenses)
                print("Expense updated successfully!")
                return

        print("Expense ID not found.")

    except ValueError:
        print("Invalid ID, date or amount.")

def delete_expense(username):
    expenses = read_expenses(username)
    try:
        expense_id = int(input("Enter Expense ID to delete: "))
        updated = [e for e in expenses if int(e["id"]) != expense_id]

        if len(updated) == len(expenses):
            print("Expense ID not found.")
            return

        write_expenses(username, updated)
        print("Expense deleted successfully!")

    except ValueError:
        print("Invalid ID.")

def search_expenses(username):
    try:
        start = input("Start date (YYYY-MM-DD): ").strip()
        end = input("End date (YYYY-MM-DD): ").strip()
        datetime.strptime(start, "%Y-%m-%d")
        datetime.strptime(end, "%Y-%m-%d")

        if start > end:
            print("Start date must be before end date.")
            return

        expenses = read_expenses(username)
        selected = [e for e in expenses if start <= e["date"] <= end]

        total = 0
        print("\n--- SEARCH RESULTS ---")
        for e in selected:
            amount = float(e["amount"])
            total += amount
            print(
                f'{e["date"]} | {e["category"]} | '
                f'{e["description"]} | ₹ {amount:.2f}'
            )

        print(f"Total Expenses: ₹ {total:.2f}")

    except ValueError:
        print("Please enter valid dates.")

def user_menu(username):
    while True:
        print("\n===== DAILY EXPENSE TRACKER =====")
        print("1. Add Expense")
        print("2. View Expenses")
        print("3. Update Expense")
        print("4. Delete Expense")
        print("5. Search by Date")
        print("6. Change Password")
        print("7. Logout")

        choice = input("Enter your choice: ").strip()

        if choice == "1":
            add_expense(username)
        elif choice == "2":
            view_expenses(username)
        elif choice == "3":
            update_expense(username)
        elif choice == "4":
            delete_expense(username)
        elif choice == "5":
            search_expenses(username)
        elif choice == "6":
            change_password(username)
        elif choice == "7":
            print("Logged out successfully!")
            break
        else:
            print("Invalid choice. Try again.")

def main():
    while True:
        print("\n===== WELCOME =====")
        print("1. Register")
        print("2. Login")
        print("3. Exit")

        choice = input("Enter your choice: ").strip()

        if choice == "1":
            register()
        elif choice == "2":
            username = login()
            if username:
                user_menu(username)
        elif choice == "3":
            print("Thank you for using Daily Expense Tracker!")
            break
        else:
            print("Invalid choice. Try again.")

if __name__ == "__main__":
    main()