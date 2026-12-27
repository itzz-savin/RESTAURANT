"""Insert sample menu records into DynamoDB.
Set AWS_REGION and DYNAMODB_TABLE before running: python scripts/seed_menu.py
S3 image keys are examples; upload matching files to your bucket first.
"""
import os
import boto3
from decimal import Decimal

region = os.getenv("AWS_REGION", "ap-south-1")
table_name = os.getenv("DYNAMODB_TABLE", "RestaurantMenu")
table = boto3.resource("dynamodb", region_name=region).Table(table_name)

items = [
    {"food_id": "F001", "name": "Chicken Biryani", "category": "Biryani",
     "price": Decimal("250.00"), "description": "Fragrant basmati rice layered with spiced chicken.",
     "short_description": "Aromatic dum-style biryani.", "ingredients": ["Chicken", "Basmati rice", "Spices"],
     "preparation_time": "25-30 minutes", "availability": "Available", "image_key": "menu/chicken-biryani.jpg"},
    {"food_id": "F002", "name": "Margherita Pizza", "category": "Pizza",
     "price": Decimal("399.00"), "description": "Classic pizza with tomato, mozzarella and basil.",
     "short_description": "Classic cheese and basil.", "ingredients": ["Tomato", "Mozzarella", "Basil"],
     "preparation_time": "15-20 minutes", "availability": "Available", "image_key": "menu/margherita-pizza.jpg"},
    {"food_id": "F003", "name": "Paneer Butter Masala", "category": "Indian",
     "price": Decimal("220.00"), "description": "Paneer simmered in a creamy tomato and butter gravy.",
     "short_description": "Rich, creamy North Indian curry.", "ingredients": ["Paneer", "Tomato", "Butter", "Cream"],
     "preparation_time": "20 minutes", "availability": "Available", "image_key": "menu/paneer-butter-masala.jpg"},
    {"food_id": "F004", "name": "Chicken Burger", "category": "Burger",
     "price": Decimal("180.00"), "description": "Grilled chicken patty with lettuce and house sauce.",
     "short_description": "Juicy grilled chicken burger.", "ingredients": ["Chicken", "Bun", "Lettuce", "Sauce"],
     "preparation_time": "15 minutes", "availability": "Available", "image_key": "menu/chicken-burger.jpg"},
]
with table.batch_writer() as batch:
    for item in items:
        batch.put_item(Item=item)
print(f"Inserted {len(items)} sample menu items into {table_name}")
