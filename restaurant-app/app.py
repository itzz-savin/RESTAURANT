import os
import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

import boto3
from botocore.exceptions import ClientError, BotoCoreError
from flask import Flask, abort, flash, redirect, render_template, request, url_for
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY", "dev-only-change-me")
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
    "DATABASE_URL", "sqlite:///restaurant_dev.db"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
S3_BUCKET = os.getenv("S3_BUCKET", "")
DYNAMODB_TABLE = os.getenv("DYNAMODB_TABLE", "RestaurantMenu")
IMAGE_URL_EXPIRY = int(os.getenv("IMAGE_URL_EXPIRY", "3600"))

# In AWS, boto3 automatically uses the EC2 instance profile. Never hardcode AWS keys.
dynamodb = boto3.resource("dynamodb", region_name=AWS_REGION)
s3 = boto3.client("s3", region_name=AWS_REGION)


class Customer(db.Model):
    __tablename__ = "customers"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), nullable=False)
    phone = db.Column(db.String(30), nullable=False)
    address = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    orders = db.relationship("Order", backref="customer", lazy=True)


class Order(db.Model):
    __tablename__ = "orders"
    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(36), unique=True, nullable=False)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False)
    total_amount = db.Column(db.Numeric(10, 2), nullable=False)
    status = db.Column(db.String(30), default="PLACED", nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    items = db.relationship("OrderItem", backref="order", cascade="all, delete-orphan")


class OrderItem(db.Model):
    __tablename__ = "order_items"
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id"), nullable=False)
    food_id = db.Column(db.String(80), nullable=False)
    food_name = db.Column(db.String(160), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)


def get_menu_table():
    if not DYNAMODB_TABLE:
        raise RuntimeError("DYNAMODB_TABLE environment variable is not configured")
    return dynamodb.Table(DYNAMODB_TABLE)


def image_url_for_item(item):
    """Return a short-lived S3 presigned URL for a private image."""
    key = item.get("image_key") or item.get("image")
    if not key:
        return ""
    if key.startswith("http://") or key.startswith("https://"):
        # Prefer S3 object keys. Direct URLs are accepted for local/demo seed data.
        return key
    if not S3_BUCKET:
        return ""
    try:
        return s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": S3_BUCKET, "Key": key},
            ExpiresIn=IMAGE_URL_EXPIRY,
        )
    except (ClientError, BotoCoreError):
        app.logger.exception("Could not create S3 image URL for key %s", key)
        return ""


def get_menu_items():
    """Read menu data from DynamoDB; return an empty list if AWS is not configured."""
    try:
        response = get_menu_table().scan()
        items = response.get("Items", [])
        while response.get("LastEvaluatedKey"):
            response = get_menu_table().scan(ExclusiveStartKey=response["LastEvaluatedKey"])
            items.extend(response.get("Items", []))
        for item in items:
            item["display_image_url"] = image_url_for_item(item)
            item["price"] = str(item.get("price", "0"))
        return sorted(items, key=lambda x: str(x.get("food_id", x.get("menu_id", ""))))
    except Exception:
        app.logger.exception("Unable to load menu from DynamoDB")
        return []


def get_menu_item(food_id):
    try:
        response = get_menu_table().get_item(Key={"food_id": food_id})
        item = response.get("Item")
        if not item:
            return None
        item["display_image_url"] = image_url_for_item(item)
        item["price"] = str(item.get("price", "0"))
        return item
    except Exception:
        app.logger.exception("Unable to load menu item %s", food_id)
        return None


@app.get("/")
def index():
    return render_template("index.html", menu_items=get_menu_items())


@app.get("/menu/<food_id>")
def menu_detail(food_id):
    item = get_menu_item(food_id)
    if item is None:
        abort(404)
    return render_template("detail.html", item=item)


@app.post("/orders")
def place_order():
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip()
    phone = request.form.get("phone", "").strip()
    address = request.form.get("address", "").strip()
    food_id = request.form.get("food_id", "").strip()

    try:
        quantity = int(request.form.get("quantity", "1"))
    except ValueError:
        quantity = 0

    if not all([name, email, phone, address, food_id]) or quantity < 1 or quantity > 20:
        flash("Please complete all fields and choose a quantity between 1 and 20.", "error")
        return redirect(url_for("menu_detail", food_id=food_id))

    item = get_menu_item(food_id)
    if not item:
        flash("That menu item is currently unavailable. Please try again.", "error")
        return redirect(url_for("index"))

    try:
        price = Decimal(str(item.get("price", "0")))
        if price <= 0:
            raise InvalidOperation()
    except (InvalidOperation, ValueError):
        app.logger.error("Invalid price for menu item %s", food_id)
        flash("This item cannot currently be ordered. Please contact the restaurant.", "error")
        return redirect(url_for("menu_detail", food_id=food_id))

    try:
        customer = Customer(name=name, email=email, phone=phone, address=address)
        db.session.add(customer)
        db.session.flush()

        order = Order(
            order_number=str(uuid.uuid4()),
            customer_id=customer.id,
            total_amount=price * quantity,
            status="PLACED",
        )
        db.session.add(order)
        db.session.flush()

        db.session.add(OrderItem(
            order_id=order.id,
            food_id=food_id,
            food_name=str(item.get("name", item.get("food_name", food_id))),
            quantity=quantity,
            unit_price=price,
        ))
        db.session.commit()
        return render_template("confirmation.html", order=order, customer=customer)
    except Exception:
        db.session.rollback()
        app.logger.exception("Failed to save order in RDS")
        flash("We could not save your order. Please try again later.", "error")
        return redirect(url_for("menu_detail", food_id=food_id))


@app.get("/health")
def health():
    """ALB target group health check endpoint."""
    try:
        db.session.execute(text("SELECT 1"))
        return {"status": "ok", "database": "reachable"}, 200
    except Exception:
        app.logger.exception("Health check database query failed")
        return {"status": "degraded", "database": "unreachable"}, 503


@app.errorhandler(404)
def not_found(_error):
    return render_template("404.html"), 404


with app.app_context():
    # Creates tables for local development. For production, use controlled DB migrations.
    db.create_all()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)
