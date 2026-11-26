from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    abort
)

from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash
from functools import wraps

from database import get_db
from config import Config


app = Flask(__name__)

from routes.inventory import inventory
from routes.production import production
from routes.sales import sales
from routes.billing import billing
from routes.reports import reports_bp

app.register_blueprint(inventory)
app.register_blueprint(production)
app.register_blueprint(sales)
app.register_blueprint(billing)
app.register_blueprint(reports_bp)


app.config.from_object(Config)

csrf = CSRFProtect(app)


# -------------------------
# LOGIN REQUIRED DECORATOR
# -------------------------

def login_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if "user_id" not in session:

            flash("Please login first.", "warning")

            return redirect(url_for("login"))

        return function(*args, **kwargs)

    return wrapper


# -------------------------
# ROLE REQUIRED DECORATOR
# -------------------------

def role_required(*allowed_roles):

    def decorator(function):

        @wraps(function)
        def wrapper(*args, **kwargs):

            if "user_id" not in session:
                return redirect(url_for("login"))

            if session.get("role") not in allowed_roles:
                abort(403)

            return function(*args, **kwargs)

        return wrapper

    return decorator


# -------------------------
# LOGIN PAGE
# -------------------------

@app.route("/", methods=["GET", "POST"])
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()

        password = request.form.get("password", "")

        if not email or not password:

            flash("Enter email and password.", "danger")

            return redirect(url_for("login"))

        connection = get_db()

        cursor = connection.cursor(dictionary=True)

        try:

            cursor.execute(
                """
                SELECT user_id, full_name, email,
                       password_hash, role
                FROM users
                WHERE email = %s
                AND is_active = TRUE
                """,
                (email,)
            )

            user = cursor.fetchone()

        finally:

            cursor.close()

            connection.close()

        if user and check_password_hash(
            user["password_hash"], password
        ):

            session.clear()

            session["user_id"] = user["user_id"]

            session["name"] = user["full_name"]

            session["email"] = user["email"]

            session["role"] = user["role"]

            flash("Login successful!", "success")

            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "danger")

    return render_template("login.html")


# -------------------------
# DASHBOARD
# -------------------------

@app.route("/dashboard")
@login_required
def dashboard():

    return render_template(
        "dashboard.html",
        name=session["name"],
        role=session["role"]
    )


# -------------------------
# ADMIN ONLY TEST PAGE
# -------------------------

@app.route("/admin-check")
@role_required("admin")
def admin_check():

    return "Admin access verified!"


# -------------------------
# LOGOUT
# -------------------------

@app.route("/logout")
@login_required
def logout():

    session.clear()

    flash("You have logged out.", "info")

    return redirect(url_for("login"))


# -------------------------
# ACCESS DENIED
# -------------------------

@app.errorhandler(403)
def forbidden(error):

    return render_template(
        "dashboard.html",
        name=session.get("name", "User"),
        role=session.get("role", ""),
        access_denied=True
    ), 403


# -------------------------
# RUN APPLICATION
# -------------------------
print(app.url_map)
if __name__ == "__main__":

    app.run(
        debug=True,
        host="127.0.0.1",
        port=5000
    )
