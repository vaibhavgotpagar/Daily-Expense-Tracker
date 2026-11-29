
# 💰 Daily Expense Tracker

[![Daily Expense Tracker Tests](https://github.com/vaibhavgotpagar/Daily-Expense-Tracker/actions/workflows/python-tests.yml/badge.svg)](https://github.com/vaibhavgotpagar/Daily-Expense-Tracker/actions/workflows/python-tests.yml)

🚀 **Live Demo:** https://daily-expense-tracker-k1h5.onrender.com

A professional web-based application to manage daily expenses, track monthly budgets, analyze spending habits, and generate expense reports.

## ✨ Features

- User Registration and Secure Login
- Add, Edit and Delete Expenses
- Search and Filter Expenses
- Monthly Budget Management
- Budget Alerts and Progress Tracking
- Category-wise Expense Analysis
- Interactive Pie Chart and Bar Chart
- Smart Expense Analytics
- Daily Average Expense Calculation
- Highest Spending Category
- Monthly Spending Comparison
- CSV and PDF Report Export
- Dark Mode and Light Mode
- Mobile Responsive Design
- PostgreSQL Database Support

## 🛠️ Technology Stack

**Frontend**
- HTML5
- CSS3
- JavaScript
- Chart.js

**Backend**
- Python
- Flask
- SQLite (Local Development)
- PostgreSQL (Production)

**Tools and Deployment**
- Git and GitHub
- GitHub Actions
- Pytest
- Render
- Neon PostgreSQL
- Gunicorn

## 📊 Smart Expense Analytics

The application provides useful insights into spending patterns:

- Daily Average Spending
- Highest Spending Category
- Current Month Spending
- Previous Period Spending
- Monthly Spending Comparison
- Smart Spending Insights

## 🧪 Automated Testing

The project includes 8 automated tests using Pytest.

| Test Case | Status |
|---|---|
| User Registration | ✅ Passed |
| User Login | ✅ Passed |
| Dashboard Access | ✅ Passed |
| Add Expense | ✅ Passed |
| Edit Expense | ✅ Passed |
| Delete Expense | ✅ Passed |
| Monthly Budget | ✅ Passed |
| Smart Expense Analytics | ✅ Passed |

Run tests locally:

```bash
python -m pytest -v
```

## ⚙️ Installation and Setup

### 1. Clone Repository

```bash
git clone https://github.com/vaibhavgotpagar/Daily-Expense-Tracker.git
```

### 2. Open Project Folder

```bash
cd Daily-Expense-Tracker
```

### 3. Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Run Application

```bash
python app.py
```

### 5. Open Browser

```text
http://127.0.0.1:5000
```

By default, local development uses SQLite. Set DATABASE_URL to connect to PostgreSQL instead.

## 🌐 Live Deployment

The application is deployed using Render.

- Hosting: Render
- Database: Neon PostgreSQL
- Application Server: Gunicorn
- CI/CD: GitHub Actions

## 🔄 Continuous Integration

GitHub Actions automatically runs automated tests whenever code is pushed to the main branch or a pull request is created.

## 📁 Project Structure

```text
Daily-Expense-Tracker/
│
├── app.py
├── requirements.txt
├── requirements-dev.txt
│
├── templates/
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   └── edit.html
│
├── static/
│   └── style.css
│
├── tests/
│   └── test_app.py
│
├── .github/
│   └── workflows/
│       └── python-tests.yml
│
└── README.md
```

## 🔐 Environment Variables

The application supports:

- `SECRET_KEY` – Flask session security
- `DATABASE_URL` – PostgreSQL connection string

Never commit database passwords or secret keys to GitHub.

## 👨‍💻 Author

**Vaibhav Gotpagar**

GitHub: https://github.com/vaibhavgotpagar

LinkedIn: https://www.linkedin.com/in/vaibhav-gotpagar-021574370


⭐ If you find this project useful, consider giving it a star!
