import sqlite3
from pathlib import Path
from datetime import datetime
from werkzeug.security import generate_password_hash

DATABASE = str(Path(__file__).resolve().parent / "leave_manager.db")


def get_db_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db():
    connection = get_db_connection()
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            full_name TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('employee', 'manager')),
            leave_balance INTEGER NOT NULL DEFAULT 12,
            failed_attempts INTEGER NOT NULL DEFAULT 0,
            is_locked INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMP NOT NULL
        );

        CREATE TABLE IF NOT EXISTS leave_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL,
            start_date DATE NOT NULL,
            end_date DATE NOT NULL,
            total_days INTEGER NOT NULL,
            reason TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('Pending', 'Approved', 'Rejected')),
            applied_at TIMESTAMP NOT NULL,
            reviewed_at TIMESTAMP,
            reviewed_by INTEGER,
            FOREIGN KEY(employee_id) REFERENCES users(id),
            FOREIGN KEY(reviewed_by) REFERENCES users(id)
        );

        CREATE INDEX IF NOT EXISTS idx_leave_employee_status
            ON leave_requests(employee_id, status);
        """
    )

    now = datetime.now().isoformat(sep=" ", timespec="seconds")
    demo_users = [
        ("manager", "Manager@123", "Manager Admin", "manager", 12),
        ("employee1", "Employee@123", "Aarav Sharma", "employee", 12),
        ("employee2", "Employee@123", "Meera Patel", "employee", 12),
    ]

    for username, password, full_name, role, balance in demo_users:
        exists = connection.execute(
            "SELECT id FROM users WHERE username = ?", (username,)
        ).fetchone()
        if not exists:
            connection.execute(
                """
                INSERT INTO users
                    (username, password, full_name, role, leave_balance,
                     failed_attempts, is_locked, created_at)
                VALUES (?, ?, ?, ?, ?, 0, 0, ?)
                """,
                (username, generate_password_hash(password), full_name,
                 role, balance, now),
            )
    connection.commit()
    connection.close()


def check_leave_overlap(employee_id, start_date, end_date):
    connection = get_db_connection()
    overlap = connection.execute(
        """
        SELECT id FROM leave_requests
        WHERE employee_id = ?
          AND status IN ('Pending', 'Approved')
          AND ? <= end_date
          AND ? >= start_date
        LIMIT 1
        """,
        (employee_id, start_date, end_date),
    ).fetchone()
    connection.close()
    return overlap is not None


def get_user_by_username(username):
    connection = get_db_connection()
    user = connection.execute(
        "SELECT * FROM users WHERE username = ?", (username,)
    ).fetchone()
    connection.close()
    return user


def get_user_by_id(user_id):
    connection = get_db_connection()
    user = connection.execute(
        "SELECT * FROM users WHERE id = ?", (user_id,)
    ).fetchone()
    connection.close()
    return user


def reset_failed_login(username):
    connection = get_db_connection()
    connection.execute(
        "UPDATE users SET failed_attempts = 0, is_locked = 0 WHERE username = ?",
        (username,),
    )
    connection.commit()
    connection.close()


def register_failed_login(username):
    connection = get_db_connection()
    user = connection.execute(
        "SELECT failed_attempts FROM users WHERE username = ?", (username,)
    ).fetchone()
    attempts = (user["failed_attempts"] + 1) if user else 1
    connection.execute(
        "UPDATE users SET failed_attempts = ?, is_locked = ? WHERE username = ?",
        (attempts, 1 if attempts >= 3 else 0, username),
    )
    connection.commit()
    connection.close()
