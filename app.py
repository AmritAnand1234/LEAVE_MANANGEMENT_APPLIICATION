import os
import sqlite3
import click
from datetime import date, datetime
from functools import wraps

from flask import Flask, flash, redirect, render_template, request, session, url_for
from flask_wtf import CSRFProtect, FlaskForm
from werkzeug.security import check_password_hash, generate_password_hash
from wtforms import PasswordField, StringField, TextAreaField
from wtforms.fields import DateField
from wtforms.validators import DataRequired, EqualTo, Length

from database import (
    check_leave_overlap,
    get_db_connection,
    get_user_by_id,
    get_user_by_username,
    init_db,
    register_failed_login,
    reset_failed_login,
)
from utils.leave_utils import calculate_leave_days
from utils.sample_data import SAMPLE_EMPLOYEES

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get(
    "LEAVE_MANAGER_SECRET",
    "leave-manager-local-development-key-change-in-production",
)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
CSRFProtect(app)


class LoginForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired()])
    password = PasswordField("Password", validators=[DataRequired()])


class LeaveForm(FlaskForm):
    start_date = DateField("From Date", validators=[DataRequired()],
                           format="%Y-%m-%d")
    end_date = DateField("To Date", validators=[DataRequired()],
                         format="%Y-%m-%d")
    reason = TextAreaField("Reason", validators=[DataRequired()])


class SignupForm(FlaskForm):
    full_name = StringField("Full Name", validators=[
        DataRequired(), Length(min=2, max=100)
    ])
    username = StringField("Username", validators=[
        DataRequired(), Length(min=3, max=50)
    ])
    password = PasswordField("Password", validators=[
        DataRequired(), Length(min=8)
    ])
    confirm_password = PasswordField("Confirm Password", validators=[
        DataRequired(), EqualTo("password", message="Passwords must match.")
    ])


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def role_required(role):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if "user_id" not in session:
                flash("Please log in to continue.", "warning")
                return redirect(url_for("login"))
            if session.get("role") != role:
                flash("You are not authorized to access that page.", "danger")
                if session["role"] == "manager":
                    return redirect(url_for("manager_dashboard"))
                return redirect(url_for("employee_dashboard"))
            return view(*args, **kwargs)
        return wrapped
    return decorator


@app.route("/")
def login():
    if "user_id" in session:
        if session["role"] == "manager":
            return redirect(url_for("manager_dashboard"))
        return redirect(url_for("employee_dashboard"))
    return render_template("login.html")


@app.route("/employee/login", methods=["GET", "POST"])
def employee_login():
    return role_login("employee")


@app.route("/manager/login", methods=["GET", "POST"])
def manager_login():
    return role_login("manager")


def role_login(expected_role):
    if "user_id" in session:
        if session["role"] == "manager":
            return redirect(url_for("manager_dashboard"))
        return redirect(url_for("employee_dashboard"))

    form = LoginForm()
    if form.validate_on_submit():
        username = form.username.data.strip()
        password = form.password.data
        user = get_user_by_username(username)

        if not user:
            flash("Invalid username or password.", "danger")
            return render_template(
                "role_login.html",
                form=form,
                role=expected_role,
            )
        if user["is_locked"]:
            flash("This account is locked. Contact an administrator.", "danger")
            return render_template(
                "role_login.html",
                form=form,
                role=expected_role,
            )
        if user["role"] != expected_role:
            flash(
                f"This account does not belong to the {expected_role} portal.",
                "danger",
            )
            return render_template(
                "role_login.html",
                form=form,
                role=expected_role,
            )
        if not check_password_hash(user["password"], password):
            register_failed_login(username)
            refreshed = get_user_by_username(username)
            if refreshed["is_locked"]:
                flash("Account locked after 3 failed login attempts.", "danger")
            else:
                remaining = 3 - refreshed["failed_attempts"]
                flash(
                    f"Invalid username or password. {remaining} attempt(s) remaining.",
                    "danger",
                )
            return render_template(
                "role_login.html",
                form=form,
                role=expected_role,
            )

        reset_failed_login(username)
        session.clear()
        session["user_id"] = user["id"]
        session["username"] = user["username"]
        session["full_name"] = user["full_name"]
        session["role"] = user["role"]
        flash("Login successful.", "success")
        if user["role"] == "manager":
            return redirect(url_for("manager_dashboard"))
        return redirect(url_for("employee_dashboard"))

    return render_template(
        "role_login.html",
        form=form,
        role=expected_role,
    )


@app.route("/signup", methods=["GET", "POST"])
def signup():
    return signup_role("employee")


@app.route("/manager/signup", methods=["GET", "POST"])
def manager_signup():
    return signup_role("manager")


def signup_role(role):
    if "user_id" in session:
        if session["role"] == "manager":
            return redirect(url_for("manager_dashboard"))
        return redirect(url_for("employee_dashboard"))

    form = SignupForm()
    if form.validate_on_submit():
        username = form.username.data.strip()
        full_name = form.full_name.data.strip()
        existing = get_user_by_username(username)
        if existing:
            flash("That username is already registered.", "danger")
            return render_template("signup.html", form=form, role=role)

        connection = get_db_connection()
        try:
            connection.execute(
                """
                INSERT INTO users
                    (username, password, full_name, role, leave_balance,
                     failed_attempts, is_locked, created_at)
                VALUES (?, ?, ?, ?, ?, 0, 0, ?)
                """,
                (
                    username,
                    generate_password_hash(form.password.data),
                    full_name,
                    role,
                    12 if role == "employee" else 0,
                    datetime.now().isoformat(sep=" ", timespec="seconds"),
                ),
            )
            connection.commit()
        except sqlite3.Error:
            connection.rollback()
            flash("Account creation failed. Please try again.", "danger")
            return render_template("signup.html", form=form, role=role)
        finally:
            connection.close()

        flash(f"{role.title()} account created. Please sign in.", "success")
        endpoint = "manager_login" if role == "manager" else "employee_login"
        return redirect(url_for(endpoint))

    return render_template("signup.html", form=form, role=role)


@app.route("/logout")
@login_required
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


@app.route("/employee/dashboard")
@role_required("employee")
def employee_dashboard():
    employee = get_user_by_id(session["user_id"])
    connection = get_db_connection()
    requests = connection.execute(
        """
        SELECT * FROM leave_requests
        WHERE employee_id = ?
        ORDER BY applied_at DESC, id DESC
        """,
        (session["user_id"],),
    ).fetchall()
    stats = connection.execute(
        """
        SELECT
            SUM(CASE WHEN status = 'Pending' THEN 1 ELSE 0 END) AS pending,
            SUM(CASE WHEN status = 'Approved' THEN 1 ELSE 0 END) AS approved,
            SUM(CASE WHEN status = 'Rejected' THEN 1 ELSE 0 END) AS rejected
        FROM leave_requests WHERE employee_id = ?
        """,
        (session["user_id"],),
    ).fetchone()
    connection.close()
    return render_template(
        "employee_dashboard.html",
        employee=employee,
        leave_requests=requests,
        stats=stats,
    )


@app.route("/employee/history")
@role_required("employee")
def leave_history():
    return redirect(url_for("employee_dashboard"))


@app.route("/employee/apply", methods=["GET", "POST"])
@role_required("employee")
def apply_leave():
    form = LeaveForm()
    employee = get_user_by_id(session["user_id"])
    calculated_days = 0

    if form.validate_on_submit():
        start_date = form.start_date.data
        end_date = form.end_date.data
        reason = form.reason.data.strip()
        today = date.today()

        if not reason:
            flash("Reason for leave is required.", "danger")
        elif start_date < today:
            flash("From Date cannot be earlier than today.", "danger")
        elif end_date < start_date:
            flash("To Date cannot be earlier than From Date.", "danger")
        else:
            calculated_days = calculate_leave_days(start_date, end_date)
            if calculated_days == 0:
                flash("A leave period containing only Sundays is not valid.", "danger")
            elif calculated_days > employee["leave_balance"]:
                flash("Insufficient leave balance for this request.", "danger")
            elif check_leave_overlap(
                session["user_id"], start_date.isoformat(), end_date.isoformat()
            ):
                flash(
                    "This leave period overlaps with a Pending or Approved request.",
                    "danger",
                )
            else:
                connection = get_db_connection()
                try:
                    connection.execute(
                        """
                        INSERT INTO leave_requests
                            (employee_id, start_date, end_date, total_days, reason,
                             status, applied_at)
                        VALUES (?, ?, ?, ?, ?, 'Pending', ?)
                        """,
                        (
                            session["user_id"],
                            start_date.isoformat(),
                            end_date.isoformat(),
                            calculated_days,
                            reason,
                            datetime.now().isoformat(sep=" ", timespec="seconds"),
                        ),
                    )
                    connection.commit()
                    flash("Leave application submitted successfully.", "success")
                    return redirect(url_for("employee_dashboard"))
                except sqlite3.Error:
                    connection.rollback()
                    flash("The leave request could not be saved. Please try again.", "danger")
                finally:
                    connection.close()

    if form.start_date.data and form.end_date.data:
        calculated_days = calculate_leave_days(
            form.start_date.data, form.end_date.data
        )

    return render_template(
        "apply_leave.html",
        form=form,
        employee=employee,
        calculated_days=calculated_days,
    )


@app.route("/manager/dashboard")
@role_required("manager")
def manager_dashboard():
    connection = get_db_connection()
    stats = connection.execute(
        """
        SELECT
            (SELECT COUNT(*) FROM users WHERE role = 'employee') AS employees,
            SUM(CASE WHEN status = 'Pending' THEN 1 ELSE 0 END) AS pending,
            SUM(CASE WHEN status = 'Approved' THEN 1 ELSE 0 END) AS approved,
            SUM(CASE WHEN status = 'Rejected' THEN 1 ELSE 0 END) AS rejected
        FROM leave_requests
        """
    ).fetchone()
    pending_requests = connection.execute(
        """
        SELECT lr.*, u.full_name, u.username
        FROM leave_requests lr
        JOIN users u ON u.id = lr.employee_id
        WHERE lr.status = 'Pending'
        ORDER BY lr.applied_at ASC, lr.id ASC
        """
    ).fetchall()
    connection.close()
    return render_template(
        "manager_dashboard.html",
        stats=stats,
        pending_requests=pending_requests,
    )


@app.route("/manager/employees")
@role_required("manager")
def manager_employees():
    return render_template(
        "manager_employees.html",
        employees=SAMPLE_EMPLOYEES,
    )


@app.route("/manager/history")
@role_required("manager")
def manager_history():
    selected_status = request.args.get("status", "all").lower()
    if selected_status not in {"all", "approved", "rejected"}:
        selected_status = "all"

    connection = get_db_connection()
    counts = connection.execute(
        """
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN status = 'Approved' THEN 1 ELSE 0 END) AS approved,
            SUM(CASE WHEN status = 'Rejected' THEN 1 ELSE 0 END) AS rejected
        FROM leave_requests
        WHERE status IN ('Approved', 'Rejected')
        """
    ).fetchone()
    reviewed_requests = connection.execute(
        """
        SELECT lr.*, employee.full_name AS employee_name,
               employee.username AS employee_username,
               reviewer.full_name AS reviewer_name
        FROM leave_requests AS lr
        JOIN users AS employee ON employee.id = lr.employee_id
        LEFT JOIN users AS reviewer ON reviewer.id = lr.reviewed_by
        WHERE lr.status IN ('Approved', 'Rejected')
          AND (? = 'all' OR LOWER(lr.status) = ?)
        ORDER BY lr.reviewed_at DESC, lr.applied_at DESC, lr.id DESC
        """,
        (selected_status, selected_status),
    ).fetchall()
    connection.close()
    return render_template(
        "manager_history.html",
        reviewed_requests=reviewed_requests,
        counts=counts,
        selected_status=selected_status,
    )


@app.route("/manager/request/<int:request_id>/<action>", methods=["POST"])
@role_required("manager")
def review_leave_request(request_id, action):
    if action not in ("approve", "reject"):
        flash("Invalid review action.", "danger")
        return redirect(url_for("manager_dashboard"))

    connection = get_db_connection()
    try:
        connection.execute("BEGIN")
        leave_request = connection.execute(
            "SELECT * FROM leave_requests WHERE id = ?", (request_id,)
        ).fetchone()
        if not leave_request:
            connection.rollback()
            flash("Leave request not found.", "danger")
            return redirect(url_for("manager_dashboard"))
        if leave_request["status"] != "Pending":
            connection.rollback()
            flash("This request has already been reviewed.", "warning")
            return redirect(url_for("manager_dashboard"))

        if action == "reject":
            connection.execute(
                """
                UPDATE leave_requests
                SET status = 'Rejected', reviewed_at = ?, reviewed_by = ?
                WHERE id = ? AND status = 'Pending'
                """,
                (
                    datetime.now().isoformat(sep=" ", timespec="seconds"),
                    session["user_id"],
                    request_id,
                ),
            )
            connection.commit()
            flash("Leave request rejected.", "success")
            return redirect(url_for("manager_dashboard"))

        employee = connection.execute(
            "SELECT * FROM users WHERE id = ?", (leave_request["employee_id"],)
        ).fetchone()
        if employee["leave_balance"] < leave_request["total_days"]:
            connection.rollback()
            flash(
                "Approval blocked: employee does not have sufficient leave balance.",
                "danger",
            )
            return redirect(url_for("manager_dashboard"))

        connection.execute(
            "UPDATE users SET leave_balance = leave_balance - ? WHERE id = ?",
            (leave_request["total_days"], employee["id"]),
        )
        connection.execute(
            """
            UPDATE leave_requests
            SET status = 'Approved', reviewed_at = ?, reviewed_by = ?
            WHERE id = ? AND status = 'Pending'
            """,
            (
                datetime.now().isoformat(sep=" ", timespec="seconds"),
                session["user_id"],
                request_id,
            ),
        )
        connection.commit()
        flash("Leave request approved and balance deducted.", "success")
    except sqlite3.Error:
        connection.rollback()
        flash("The review could not be completed due to a database error.", "danger")
    finally:
        connection.close()
    return redirect(url_for("manager_dashboard"))


@app.cli.command("unlock-account")
@click.argument("username")
def unlock_account_command(username):
    """Reset a locked account and failed login attempts."""
    user = get_user_by_username(username)
    if not user:
        raise click.ClickException("Account not found.")
    reset_failed_login(username)
    click.echo(f"Unlocked account: {username}")


@app.errorhandler(404)
def page_not_found(error):
    return render_template("error.html",
                           title="Page Not Found",
                           message="The page you requested could not be found."), 404


@app.errorhandler(500)
def server_error(error):
    return render_template("error.html",
                           title="Server Error",
                           message="An unexpected error occurred. Please try again."), 500


init_db()

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
