# SmartCampus — AI-Powered Campus Management & Complaint Resolution System

A centralized web application for reporting, assigning, tracking, and resolving campus complaints. Built with **Python (Flask)**, **SQLAlchemy (SQLite / MySQL)**, **Bootstrap 5**, **Chart.js**, and **Scikit-learn**.

## Features Implemented
- **Role-Based Access:** Student, Staff, and Admin portals with hashed passwords (`Werkzeug` + `Flask-Login`).
- **Full Complaint Lifecycle:** Submit with photo & location → Admin assign → Staff accept/reject (with reason) → Update progress & upload resolution photo → Student confirm/close or reopen → 1–5 star feedback.
- **Monitoring & Analytics:** Search & multi-filter bars, SLA-based overdue highlighting, **Chart.js** charts (Status, Category, Priority, Department Load), and Department Workload table.
- **AI/ML Module:** TF-IDF + Logistic Regression for category & priority suggestions (with human override tracking) + TF-IDF cosine similarity duplicate detection.

## How to Run Locally
```bash
python -m venv .venv
.venv\Scripts\activate          # Windows (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python ai/train_model.py        # Train TF-IDF + Logistic Regression models
python -m database.seed         # Load starter departments, demo accounts & tickets
python app.py                   # Open http://127.0.0.1:5000
```

## Demo Accounts
| Role | Email | Password |
| :--- | :--- | :--- |
| Admin | `admin@smartcampus.edu` | `admin123` |
| Staff (Electrical) | `electrical@smartcampus.edu` | `staff123` |
| Staff (IT / Wi-Fi) | `it@smartcampus.edu` | `staff123` |
| Student | `ananya@smartcampus.edu` | `student123` |

## Switch from SQLite to MySQL
1. Run `database/schema.sql` in MySQL Workbench.
2. Copy `.env.example` to `.env` and set `DATABASE_URL=mysql+pymysql://root:PASSWORD@localhost:3306/smartcampus`.
3. Run `python -m database.seed` and `python app.py`.