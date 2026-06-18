import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy import inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker


ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "data"
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", DATA_DIR / "uploads")).resolve()
DB_PATH = DATA_DIR / "soy_inventory.db"

DATA_DIR.mkdir(exist_ok=True)
UPLOAD_DIR.mkdir(exist_ok=True)

SQLALCHEMY_DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DB_PATH.as_posix()}")

connect_args = {"check_same_thread": False} if SQLALCHEMY_DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    from . import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    ensure_compatible_schema()


def ensure_compatible_schema():
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    boolean_default = "BOOLEAN DEFAULT 0" if engine.dialect.name == "sqlite" else "BOOLEAN DEFAULT false"

    table_columns = {
        table: {column["name"] for column in inspector.get_columns(table)}
        for table in existing_tables
    }

    additions = {
        "inbound_orders": [
            ("status", "VARCHAR(20) DEFAULT 'Draft'"),
            ("allocation_method", "VARCHAR(30) DEFAULT '按重量分摊'"),
            ("payment_status", "VARCHAR(20) DEFAULT '未付'"),
            ("raw_shipment_no", "VARCHAR(32) DEFAULT ''"),
            ("freight_payment_method", "VARCHAR(20) DEFAULT '我方支付'"),
            ("freight_payment_date", "DATE"),
            ("carrier_name", "VARCHAR(120) DEFAULT ''"),
            ("freight_remark", "TEXT DEFAULT ''"),
            ("created_by", "VARCHAR(80) DEFAULT ''"),
        ],
        "raw_grain_shipments": [
            ("status", "VARCHAR(20) DEFAULT 'Draft'"),
            ("created_by", "VARCHAR(80) DEFAULT ''"),
            ("inbound_net_weight", "FLOAT DEFAULT 0"),
            ("weight_difference", "FLOAT DEFAULT 0"),
        ],
        "processing_orders": [
            ("status", "VARCHAR(20) DEFAULT 'Draft'"),
            ("allocation_method", "VARCHAR(30) DEFAULT '按重量分摊'"),
            ("created_by", "VARCHAR(80) DEFAULT ''"),
        ],
        "oil_pressing_orders": [
            ("status", "VARCHAR(20) DEFAULT 'Draft'"),
            ("allocation_method", "VARCHAR(30) DEFAULT '按重量分摊'"),
            ("created_by", "VARCHAR(80) DEFAULT ''"),
        ],
        "sales_orders": [
            ("status", "VARCHAR(20) DEFAULT 'Draft'"),
            ("processing_no", "VARCHAR(32) DEFAULT ''"),
            ("quality_deduction", "FLOAT DEFAULT 0"),
            ("moisture_deduction", "FLOAT DEFAULT 0"),
            ("short_weight_adjustment", "FLOAT DEFAULT 0"),
            ("price_adjustment", "FLOAT DEFAULT 0"),
            ("discount_amount", "FLOAT DEFAULT 0"),
            ("rounding_amount", "FLOAT DEFAULT 0"),
            ("other_adjustment", "FLOAT DEFAULT 0"),
            ("settlement_amount", "FLOAT DEFAULT 0"),
            ("freight_payment_method", "VARCHAR(20) DEFAULT '我方支付'"),
            ("freight_payment_date", "DATE"),
            ("freight_remark", "TEXT DEFAULT ''"),
            ("carrier_name", "VARCHAR(120) DEFAULT ''"),
            ("created_by", "VARCHAR(80) DEFAULT ''"),
        ],
        "expenses": [("status", "VARCHAR(20) DEFAULT 'Draft'"), ("created_by", "VARCHAR(80) DEFAULT ''")],
        "payments": [("status", "VARCHAR(20) DEFAULT 'Draft'"), ("created_by", "VARCHAR(80) DEFAULT ''")],
        "sales_returns": [("status", "VARCHAR(20) DEFAULT 'Draft'"), ("created_by", "VARCHAR(80) DEFAULT ''")],
        "customers": [("created_by", "VARCHAR(80) DEFAULT ''")],
        "suppliers": [("created_by", "VARCHAR(80) DEFAULT ''")],
        "users": [
            ("created_by", "VARCHAR(80) DEFAULT ''"),
            ("must_change_password", boolean_default),
        ],
        "uploaded_files": [("created_by", "VARCHAR(80) DEFAULT ''")],
        "ocr_tasks": [("created_by", "VARCHAR(80) DEFAULT ''")],
        "inventory_transactions": [
            ("root_batch_no", "VARCHAR(32) DEFAULT ''"),
            ("document_no", "VARCHAR(32) DEFAULT ''"),
            ("status_effect", "VARCHAR(20) DEFAULT 'active'"),
        ],
        "audit_logs": [
            ("username", "VARCHAR(80) DEFAULT 'system'"),
            ("operation_type", "VARCHAR(40) DEFAULT ''"),
            ("document_type", "VARCHAR(40) DEFAULT ''"),
            ("document_no", "VARCHAR(32) DEFAULT ''"),
            ("ip_address", "VARCHAR(80) DEFAULT ''"),
            ("reason", "TEXT DEFAULT ''"),
        ],
    }

    with engine.begin() as conn:
        for table, columns in additions.items():
            if table not in existing_tables:
                continue
            existing = table_columns.get(table, set())
            for column_name, definition in columns:
                if column_name not in existing:
                    conn.execute(text(f'ALTER TABLE "{table}" ADD COLUMN "{column_name}" {definition}'))
