# Spice Garden — AWS Restaurant Ordering Application

A Flask restaurant web app designed for deployment on AWS EC2 behind an Application Load Balancer and Auto Scaling Group.

## What this application does

- Lists menu items by reading the `RestaurantMenu` DynamoDB table.
- Gets detailed menu data from DynamoDB when a menu item is opened.
- Loads private menu images from S3 using short-lived presigned URLs.
- Saves customer, order, and order-item records in MySQL (RDS in AWS).
- Exposes `/health` for the Application Load Balancer target-group health check.
- Uses the EC2 instance profile for AWS access; no access keys are stored in the code.

## Repository structure

```text
restaurant-app/
├── app.py
├── requirements.txt
├── Procfile
├── schema.sql
├── .env.example
├── templates/
├── static/css/
├── static/js/
└── scripts/
```

## 1. Run locally

Requirements: Python 3.10+.

```bash
python -m venv .venv
# Windows PowerShell:
.venv\\Scripts\\Activate.ps1
# Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env
python app.py
```

The local app uses SQLite by default for order storage. To display menu items locally, configure AWS credentials using a local AWS profile (never commit credentials), create the DynamoDB table, and upload the images to S3. Then open `http://127.0.0.1:5000`.

If AWS resources are not configured, the app still starts, but the menu will show the "menu is getting ready" state.

## 2. AWS resources required

Create these resources in the same AWS Region:

1. **S3 bucket** — keep Block Public Access enabled. Upload images using keys such as:
   - `menu/chicken-biryani.jpg`
   - `menu/margherita-pizza.jpg`
   - `menu/paneer-butter-masala.jpg`
   - `menu/chicken-burger.jpg`
2. **DynamoDB table** — name `RestaurantMenu`, partition key `food_id` (String), on-demand capacity.
3. **RDS MySQL** — create database `restaurant_db` and run `schema.sql`.
4. **EC2 IAM role** — attach permissions for `dynamodb:Scan`, `dynamodb:GetItem` on the menu table and `s3:GetObject` on the image bucket objects. Attach this role as the EC2 instance profile.
5. **EC2 / Auto Scaling** — launch instances with the same application version and environment variables.

Do not make the S3 bucket public. The app generates presigned URLs for private S3 objects.

## 3. Environment variables

Set these on the EC2 instances (for example through your launch template / user data or a secure configuration process):

| Variable | Example | Purpose |
|---|---|---|
| `FLASK_SECRET_KEY` | long random secret | Flask session security |
| `AWS_REGION` | `ap-south-1` | AWS resource region |
| `S3_BUCKET` | `my-restaurant-images` | Private S3 bucket name |
| `DYNAMODB_TABLE` | `RestaurantMenu` | DynamoDB table |
| `DATABASE_URL` | `mysql+pymysql://USER:PASSWORD@HOST:3306/restaurant_db` | RDS connection |

Keep database passwords and Flask secrets in Secrets Manager or Parameter Store (SecureString). Do not commit `.env` files or secrets to GitHub.

## 4. Create DynamoDB table and sample records

Create the table from the AWS Console, or run:

```bash
chmod +x scripts/create_dynamodb_table.sh
./scripts/create_dynamodb_table.sh
python scripts/seed_menu.py
```

The seed script writes sample data. Upload image files with the exact S3 object keys shown above.

## 5. RDS setup

Run `schema.sql` against your RDS MySQL instance. Set `DATABASE_URL` to the RDS endpoint. In the RDS security group, allow MySQL port `3306` only from the application EC2 security group — never from `0.0.0.0/0`.

## 6. ALB health check

Create a target group with:
- Protocol: HTTP
- Port: the application port used by your process (typically 8000 with the Procfile)
- Health check path: `/health`
- Success code: `200`

The app's health endpoint checks database connectivity, so targets are marked unhealthy if RDS cannot be reached.

## 7. GitHub

```bash
git init
git add .
git commit -m "Initial restaurant application"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/restaurant-app.git
git push -u origin main
```

Before pushing, verify `.env` and any credentials are not staged:

```bash
git status
```

## Notes before production

This is a learning-project starter, not a finished commercial ordering platform. Before production, add CSRF protection, robust input validation, database migrations, rate limiting, authentication/admin menu management, payment integration, order idempotency, structured logging, and automated tests. Use HTTPS at the ALB and secure secrets outside source control.
