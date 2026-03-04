from app import create_app
from models import db
from sqlalchemy import text

app = create_app()

def fix():
    with app.app_context():
        columns = [
            "payment_method VARCHAR(100)",
            "payment_amount DECIMAL(10, 2)",
            "payment_reference VARCHAR(100)",
            "payment_status VARCHAR(50) DEFAULT \"Unpaid\"",
            "payment_submitted_at DATETIME",
            "payment_verified_by VARCHAR(100)",
            "payment_verified_at DATETIME",
            "payment_waiver_reason TEXT",
            "released_by VARCHAR(100)",
            "released_at DATETIME"
        ]
        print("--- Starting Manual Database Patch ---")
        for col in columns:
            col_name = col.split(" ")[0]
            try:
                db.session.execute(text(f"ALTER TABLE body_record ADD COLUMN {col};"))
                db.session.commit()
                print(f"OK: Added {col_name}")
            except Exception as e:
                print(f"SKIP: {col_name} (Already exists)")
        print("--- Patching Complete ---")

if __name__ == "__main__":
    fix()