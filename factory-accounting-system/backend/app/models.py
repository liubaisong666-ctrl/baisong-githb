from datetime import datetime

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class TimestampMixin:
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_by: Mapped[str | None] = mapped_column(String(80), default="", index=True)


class User(TimestampMixin, Base):
    __tablename__ = "users"

    username: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    display_name: Mapped[str | None] = mapped_column(String(80), default="")
    role: Mapped[str] = mapped_column(String(20), default="operator", index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False)


class Customer(TimestampMixin, Base):
    __tablename__ = "customers"

    name: Mapped[str] = mapped_column(String(120), index=True)
    contact: Mapped[str | None] = mapped_column(String(80), default="")
    phone: Mapped[str | None] = mapped_column(String(50), index=True, default="")
    address: Mapped[str | None] = mapped_column(String(255), default="")
    customer_type: Mapped[str | None] = mapped_column(String(40), default="其他")
    remark: Mapped[str | None] = mapped_column(Text, default="")


class WebsiteLead(TimestampMixin, Base):
    __tablename__ = "website_leads"

    company: Mapped[str | None] = mapped_column(String(120), default="", index=True)
    contact_name: Mapped[str] = mapped_column(String(80), index=True)
    contact_method: Mapped[str] = mapped_column(String(80), index=True)
    product: Mapped[str] = mapped_column(String(80), index=True)
    quantity: Mapped[str] = mapped_column(String(80), default="")
    destination: Mapped[str | None] = mapped_column(String(120), default="")
    message: Mapped[str | None] = mapped_column(Text, default="")
    source_url: Mapped[str | None] = mapped_column(String(255), default="")
    ip_address: Mapped[str | None] = mapped_column(String(80), default="")
    email_status: Mapped[str] = mapped_column(String(30), default="pending", index=True)
    email_error: Mapped[str | None] = mapped_column(Text, default="")


class Supplier(TimestampMixin, Base):
    __tablename__ = "suppliers"

    name: Mapped[str] = mapped_column(String(120), index=True)
    contact: Mapped[str | None] = mapped_column(String(80), default="")
    phone: Mapped[str | None] = mapped_column(String(50), index=True, default="")
    address: Mapped[str | None] = mapped_column(String(255), default="")
    remark: Mapped[str | None] = mapped_column(Text, default="")


class InboundOrder(TimestampMixin, Base):
    __tablename__ = "inbound_orders"

    batch_no: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    raw_shipment_no: Mapped[str | None] = mapped_column(String(32), default="", index=True)
    status: Mapped[str] = mapped_column(String(20), default="Draft", index=True)
    allocation_method: Mapped[str] = mapped_column(String(30), default="按重量分摊")
    inbound_date: Mapped[datetime] = mapped_column(Date)
    supplier_name: Mapped[str] = mapped_column(String(120), index=True)
    material_name: Mapped[str] = mapped_column(String(80), default="大豆")
    origin: Mapped[str | None] = mapped_column(String(120), default="")
    protein: Mapped[float] = mapped_column(Float, default=0)
    moisture: Mapped[float] = mapped_column(Float, default=0)
    gross_weight: Mapped[float] = mapped_column(Float, default=0)
    tare_weight: Mapped[float] = mapped_column(Float, default=0)
    net_weight: Mapped[float] = mapped_column(Float, default=0)
    unit_price: Mapped[float] = mapped_column(Float, default=0)
    material_amount: Mapped[float] = mapped_column(Float, default=0)
    freight_fee: Mapped[float] = mapped_column(Float, default=0)
    freight_payment_method: Mapped[str] = mapped_column(String(20), default="我方支付")
    freight_payment_date: Mapped[datetime | None] = mapped_column(Date, nullable=True)
    carrier_name: Mapped[str | None] = mapped_column(String(120), default="")
    freight_remark: Mapped[str | None] = mapped_column(Text, default="")
    loading_fee: Mapped[float] = mapped_column(Float, default=0)
    other_fee: Mapped[float] = mapped_column(Float, default=0)
    payment_status: Mapped[str] = mapped_column(String(20), default="未付")
    paid_amount: Mapped[float] = mapped_column(Float, default=0)
    weighbridge_image: Mapped[str | None] = mapped_column(String(255), default="")
    remark: Mapped[str | None] = mapped_column(Text, default="")


class RawGrainShipment(TimestampMixin, Base):
    __tablename__ = "raw_grain_shipments"

    shipment_no: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="Draft", index=True)
    shipment_date: Mapped[datetime] = mapped_column(Date)
    supplier_name: Mapped[str] = mapped_column(String(120), index=True)
    material_name: Mapped[str] = mapped_column(String(80), default="大豆")
    origin: Mapped[str | None] = mapped_column(String(120), default="")
    vehicle_no: Mapped[str | None] = mapped_column(String(40), default="", index=True)
    driver_name: Mapped[str | None] = mapped_column(String(80), default="")
    driver_phone: Mapped[str | None] = mapped_column(String(50), default="")
    gross_weight: Mapped[float] = mapped_column(Float, default=0)
    tare_weight: Mapped[float] = mapped_column(Float, default=0)
    net_weight: Mapped[float] = mapped_column(Float, default=0)
    inbound_batch_no: Mapped[str | None] = mapped_column(String(32), default="", index=True)
    inbound_net_weight: Mapped[float] = mapped_column(Float, default=0)
    weight_difference: Mapped[float] = mapped_column(Float, default=0)
    weighbridge_image: Mapped[str | None] = mapped_column(String(255), default="")
    remark: Mapped[str | None] = mapped_column(Text, default="")


class ProcessingOrder(TimestampMixin, Base):
    __tablename__ = "processing_orders"

    processing_no: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="Draft", index=True)
    allocation_method: Mapped[str] = mapped_column(String(30), default="按重量分摊")
    inbound_batch_no: Mapped[str] = mapped_column(String(32), index=True)
    processing_date: Mapped[datetime] = mapped_column(Date)
    input_tons: Mapped[float] = mapped_column(Float, default=0)
    fee_per_ton: Mapped[float] = mapped_column(Float, default=0)
    total_processing_fee: Mapped[float] = mapped_column(Float, default=0)
    output_55: Mapped[float] = mapped_column(Float, default=0)
    output_46: Mapped[float] = mapped_column(Float, default=0)
    output_37: Mapped[float] = mapped_column(Float, default=0)
    output_waste: Mapped[float] = mapped_column(Float, default=0)
    loss_tons: Mapped[float] = mapped_column(Float, default=0)
    loss_rate: Mapped[float] = mapped_column(Float, default=0)
    remark: Mapped[str | None] = mapped_column(Text, default="")


class OilPressingOrder(TimestampMixin, Base):
    __tablename__ = "oil_pressing_orders"

    oil_no: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="Draft", index=True)
    allocation_method: Mapped[str] = mapped_column(String(30), default="按重量分摊")
    oil_date: Mapped[datetime] = mapped_column(Date)
    factory_name: Mapped[str | None] = mapped_column(String(120), default="")
    fee_per_ton: Mapped[float] = mapped_column(Float, default=0)
    total_input_tons: Mapped[float] = mapped_column(Float, default=0)
    total_processing_fee: Mapped[float] = mapped_column(Float, default=0)
    other_fee: Mapped[float] = mapped_column(Float, default=0)
    oil_output_tons: Mapped[float] = mapped_column(Float, default=0)
    cake_output_tons: Mapped[float] = mapped_column(Float, default=0)
    loss_tons: Mapped[float] = mapped_column(Float, default=0)
    oil_yield_rate: Mapped[float] = mapped_column(Float, default=0)
    cake_yield_rate: Mapped[float] = mapped_column(Float, default=0)
    loss_rate: Mapped[float] = mapped_column(Float, default=0)
    remark: Mapped[str | None] = mapped_column(Text, default="")


class OilPressingInput(Base):
    __tablename__ = "oil_pressing_inputs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    oil_order_id: Mapped[int] = mapped_column(ForeignKey("oil_pressing_orders.id"), index=True)
    batch_no: Mapped[str] = mapped_column(String(32), index=True)
    product_type: Mapped[str] = mapped_column(String(40), index=True)
    input_tons: Mapped[float] = mapped_column(Float, default=0)


class OilPressingOutput(Base):
    __tablename__ = "oil_pressing_outputs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    oil_order_id: Mapped[int] = mapped_column(ForeignKey("oil_pressing_orders.id"), index=True)
    batch_no: Mapped[str] = mapped_column(String(32), index=True)
    product_type: Mapped[str] = mapped_column(String(40), index=True)
    output_tons: Mapped[float] = mapped_column(Float, default=0)
    allocated_cost: Mapped[float] = mapped_column(Float, default=0)
    yield_rate: Mapped[float] = mapped_column(Float, default=0)


class SalesOrder(TimestampMixin, Base):
    __tablename__ = "sales_orders"

    sales_no: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="Draft", index=True)
    sale_date: Mapped[datetime] = mapped_column(Date)
    customer_name: Mapped[str] = mapped_column(String(120), index=True)
    product_spec: Mapped[str] = mapped_column(String(40), index=True)
    batch_no: Mapped[str] = mapped_column(String(32), index=True)
    processing_no: Mapped[str | None] = mapped_column(String(32), index=True, default="")
    tons: Mapped[float] = mapped_column(Float, default=0)
    unit_price: Mapped[float] = mapped_column(Float, default=0)
    sales_amount: Mapped[float] = mapped_column(Float, default=0)
    quality_deduction: Mapped[float] = mapped_column(Float, default=0)
    moisture_deduction: Mapped[float] = mapped_column(Float, default=0)
    short_weight_adjustment: Mapped[float] = mapped_column(Float, default=0)
    price_adjustment: Mapped[float] = mapped_column(Float, default=0)
    discount_amount: Mapped[float] = mapped_column(Float, default=0)
    rounding_amount: Mapped[float] = mapped_column(Float, default=0)
    other_adjustment: Mapped[float] = mapped_column(Float, default=0)
    settlement_amount: Mapped[float] = mapped_column(Float, default=0)
    freight_fee: Mapped[float] = mapped_column(Float, default=0)
    freight_payment_method: Mapped[str] = mapped_column(String(20), default="我方支付")
    freight_payment_date: Mapped[datetime | None] = mapped_column(Date, nullable=True)
    freight_remark: Mapped[str | None] = mapped_column(Text, default="")
    carrier_name: Mapped[str | None] = mapped_column(String(120), default="")
    other_fee: Mapped[float] = mapped_column(Float, default=0)
    payment_status: Mapped[str] = mapped_column(String(20), default="未收")
    received_amount: Mapped[float] = mapped_column(Float, default=0)
    unreceived_amount: Mapped[float] = mapped_column(Float, default=0)
    outbound_image: Mapped[str | None] = mapped_column(String(255), default="")
    remark: Mapped[str | None] = mapped_column(Text, default="")


class Expense(TimestampMixin, Base):
    __tablename__ = "expenses"

    expense_date: Mapped[datetime] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="Draft", index=True)
    expense_type: Mapped[str] = mapped_column(String(40), index=True)
    amount: Mapped[float] = mapped_column(Float, default=0)
    related_batch_no: Mapped[str | None] = mapped_column(String(32), index=True, default="")
    remark: Mapped[str | None] = mapped_column(Text, default="")


class InventoryTransaction(Base):
    __tablename__ = "inventory_transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    source_type: Mapped[str] = mapped_column(String(32), index=True)
    source_id: Mapped[int] = mapped_column(Integer, index=True)
    happened_at: Mapped[datetime] = mapped_column(Date)
    root_batch_no: Mapped[str] = mapped_column(String(32), index=True, default="")
    document_no: Mapped[str] = mapped_column(String(32), index=True, default="")
    batch_no: Mapped[str] = mapped_column(String(32), index=True)
    product_type: Mapped[str] = mapped_column(String(40), index=True)
    direction: Mapped[str] = mapped_column(String(8))
    quantity: Mapped[float] = mapped_column(Float, default=0)
    unit_cost: Mapped[float] = mapped_column(Float, default=0)
    total_cost: Mapped[float] = mapped_column(Float, default=0)
    status_effect: Mapped[str] = mapped_column(String(20), default="active")
    note: Mapped[str | None] = mapped_column(Text, default="")


class Payment(TimestampMixin, Base):
    __tablename__ = "payments"

    payment_date: Mapped[datetime] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="Draft", index=True)
    party_type: Mapped[str] = mapped_column(String(20))
    party_name: Mapped[str] = mapped_column(String(120), index=True)
    direction: Mapped[str] = mapped_column(String(20))
    amount: Mapped[float] = mapped_column(Float, default=0)
    related_order_type: Mapped[str | None] = mapped_column(String(30), default="")
    related_order_no: Mapped[str | None] = mapped_column(String(32), default="")
    remark: Mapped[str | None] = mapped_column(Text, default="")


class SalesReturn(TimestampMixin, Base):
    __tablename__ = "sales_returns"

    return_no: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="Draft", index=True)
    return_date: Mapped[datetime] = mapped_column(Date)
    original_sales_no: Mapped[str] = mapped_column(String(32), index=True)
    customer_name: Mapped[str] = mapped_column(String(120), index=True)
    product_spec: Mapped[str] = mapped_column(String(40), index=True)
    batch_no: Mapped[str] = mapped_column(String(32), index=True)
    tons: Mapped[float] = mapped_column(Float, default=0)
    settlement_amount: Mapped[float] = mapped_column(Float, default=0)
    reason: Mapped[str | None] = mapped_column(Text, default="")
    remark: Mapped[str | None] = mapped_column(Text, default="")


class FreightRecord(TimestampMixin, Base):
    __tablename__ = "freight_records"

    freight_date: Mapped[datetime] = mapped_column(Date, index=True)
    sales_no: Mapped[str | None] = mapped_column(String(32), index=True, default="")
    customer_name: Mapped[str | None] = mapped_column(String(120), index=True, default="")
    payment_method: Mapped[str] = mapped_column(String(20), default="我方支付", index=True)
    amount: Mapped[float] = mapped_column(Float, default=0)
    payment_date: Mapped[datetime | None] = mapped_column(Date, nullable=True)
    carrier_name: Mapped[str | None] = mapped_column(String(120), default="")
    remark: Mapped[str | None] = mapped_column(Text, default="")


class UploadedFile(TimestampMixin, Base):
    __tablename__ = "uploaded_files"

    original_name: Mapped[str] = mapped_column(String(255))
    stored_name: Mapped[str] = mapped_column(String(255))
    file_path: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str | None] = mapped_column(String(80), default="")
    module: Mapped[str | None] = mapped_column(String(40), default="")


class OcrTask(TimestampMixin, Base):
    __tablename__ = "ocr_tasks"

    file_id: Mapped[int | None] = mapped_column(ForeignKey("uploaded_files.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="manual_pending")
    extracted_json: Mapped[str | None] = mapped_column(Text, default="{}")
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    remark: Mapped[str | None] = mapped_column(Text, default="")


class BatchLink(Base):
    __tablename__ = "batch_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    root_batch_no: Mapped[str] = mapped_column(String(32), index=True)
    source_type: Mapped[str] = mapped_column(String(32), index=True)
    source_id: Mapped[int] = mapped_column(Integer, index=True)
    source_no: Mapped[str] = mapped_column(String(32), index=True)
    product_type: Mapped[str | None] = mapped_column(String(40), default="")
    quantity: Mapped[float] = mapped_column(Float, default=0)
    happened_at: Mapped[datetime] = mapped_column(Date)
    note: Mapped[str | None] = mapped_column(Text, default="")


class BackupLog(Base):
    __tablename__ = "backup_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    backup_type: Mapped[str] = mapped_column(String(40), default="database")
    file_path: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(30), default="success")
    message: Mapped[str | None] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    table_name: Mapped[str] = mapped_column(String(80), index=True)
    record_id: Mapped[int] = mapped_column(Integer, index=True)
    action: Mapped[str] = mapped_column(String(20))
    username: Mapped[str] = mapped_column(String(80), default="system", index=True)
    operation_type: Mapped[str] = mapped_column(String(40), default="")
    document_type: Mapped[str] = mapped_column(String(40), default="", index=True)
    document_no: Mapped[str] = mapped_column(String(32), default="", index=True)
    ip_address: Mapped[str | None] = mapped_column(String(80), default="")
    reason: Mapped[str | None] = mapped_column(Text, default="")
    before_json: Mapped[str | None] = mapped_column(Text, default="")
    after_json: Mapped[str | None] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
