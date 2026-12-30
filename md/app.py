
from flask import Flask, render_template, request, redirect, url_for, session
from database import init_db, verify_user, get_db_connection
from functools import wraps

app = Flask(__name__)

app.secret_key = "medistock-development-secret"


# Role-based access control
def role_required(required_role):
    def decorator(function):
        @wraps(function)
        def wrapper(*args, **kwargs):

            if "user_id" not in session:
                return redirect(url_for("login"))

            if session.get("role") != required_role:
                return "Access Denied: Unauthorized role", 403

            return function(*args, **kwargs)

        return wrapper
    return decorator


# Home route
@app.route("/")
def home():
    return redirect(url_for("login"))


# Login route
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        user = verify_user(username, password)

        if user:
            session["user_id"] = user["user_id"]
            session["username"] = user["username"]
            session["role"] = user["role"]

            if user["role"] == "admin":
                return redirect(url_for("admin_dashboard"))

            elif user["role"] == "staff":
                return redirect(url_for("staff_dashboard"))

        return render_template(
            "login.html",
            error="Invalid username or password"
        )

    return render_template("login.html")


# Administrator dashboard
@app.route("/admin")
@role_required("admin")
def admin_dashboard():
    return render_template("admin_dashboard.html")


# Staff dashboard
@app.route("/staff")
@role_required("staff")
def staff_dashboard():
    return render_template("staff_dashboard.html")


# Inventory viewing
@app.route("/inventory")
def inventory():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:
        items = connection.execute(
            "SELECT * FROM inventory ORDER BY item_name"
        ).fetchall()

    finally:
        connection.close()

    return render_template("inventory.html", items=items)


# Logout
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# Add inventory item (Admin only)
@app.route("/inventory/add", methods=["GET", "POST"])
@role_required("admin")
def add_inventory():

    if request.method == "POST":

        item_name = request.form.get("item_name", "").strip()
        category = request.form.get("category", "").strip()
        quantity = request.form.get("quantity", "")
        expiry_date = request.form.get("expiry_date", "")
        supplier = request.form.get("supplier", "").strip()

        # Validate input
        if not item_name or not category or not quantity:
            return render_template(
                "add_inventory.html",
                error="Please fill in all required fields."
            )

        try:
            quantity = int(quantity)

            if quantity < 0:
                raise ValueError

        except ValueError:
            return render_template(
                "add_inventory.html",
                error="Quantity must be a non-negative number."
            )

        connection = get_db_connection()

        try:
            connection.execute(
                """
                INSERT INTO inventory
                (item_name, category, quantity, expiry_date, supplier)
                VALUES (?, ?, ?, ?, ?)
                """,
                (item_name, category, quantity, expiry_date, supplier)
            )

            connection.commit()

        finally:
            connection.close()

        return redirect(url_for("inventory"))

    return render_template("add_inventory.html")

@app.route("/inventory/update/<int:item_id>", methods=["GET", "POST"])
@role_required("admin")
def update_inventory(item_id):

    connection = get_db_connection()

    try:
        item = connection.execute(
            "SELECT * FROM inventory WHERE item_id = ?",
            (item_id,)
        ).fetchone()

        if item is None:
            return "Inventory item not found", 404

        if request.method == "POST":

            item_name = request.form.get("item_name", "").strip()
            category = request.form.get("category", "").strip()
            quantity = request.form.get("quantity", "")
            expiry_date = request.form.get("expiry_date", "")
            supplier = request.form.get("supplier", "").strip()

            if not item_name or not category or not quantity:
                return render_template(
                    "update_inventory.html",
                    item=item,
                    error="Please fill in all required fields."
                )

            try:
                quantity = int(quantity)

                if quantity < 0:
                    raise ValueError

            except ValueError:
                return render_template(
                    "update_inventory.html",
                    item=item,
                    error="Quantity must be a non-negative number."
                )

            connection.execute(
                """
                UPDATE inventory
                SET item_name = ?, category = ?, quantity = ?,
                    expiry_date = ?, supplier = ?
                WHERE item_id = ?
                """,
                (
                    item_name, category, quantity,
                    expiry_date, supplier, item_id
                )
            )

            connection.commit()
            return redirect(url_for("inventory"))

    finally:
        connection.close()

    return render_template("update_inventory.html", item=item)
# Issue stock (Staff only)
@app.route("/inventory/issue/<int:item_id>", methods=["GET", "POST"])
@role_required("staff")
def issue_stock(item_id):

    connection = get_db_connection()

    try:
        item = connection.execute(
            "SELECT * FROM inventory WHERE item_id = ?",
            (item_id,)
        ).fetchone()

        if item is None:
            return "Inventory item not found", 404

        if request.method == "POST":

            issue_quantity = request.form.get("quantity", "")

            try:
                issue_quantity = int(issue_quantity)

                if issue_quantity <= 0:
                    raise ValueError

                if issue_quantity > item["quantity"]:
                    return render_template(
                        "issue_stock.html",
                        item=item,
                        error="Insufficient stock available."
                    )

            except ValueError:
                return render_template(
                    "issue_stock.html",
                    item=item,
                    error="Enter a valid positive quantity."
                )

            connection.execute(
                """
                UPDATE inventory
                SET quantity = quantity - ?
                WHERE item_id = ?
                """,
                (issue_quantity, item_id)
            )

            connection.commit()

            return redirect(url_for("inventory"))

    finally:
        connection.close()

    return render_template("issue_stock.html", item=item)
# Delete inventory item (Admin only)
@app.route("/inventory/delete/<int:item_id>", methods=["POST"])
@role_required("admin")
def delete_inventory(item_id):

    connection = get_db_connection()

    try:
        connection.execute(
            "DELETE FROM inventory WHERE item_id = ?",
            (item_id,)
        )
        connection.commit()

    finally:
        connection.close()

    return redirect(url_for("inventory"))
# Start application
if __name__ == "__main__":
    init_db()
    app.run(debug=True)
