from datetime import date
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CustomerIn(BaseModel):
    name: str
    contact: str | None = ""
    phone: str | None = ""
    address: str | None = ""
    customer_type: str | None = "其他"
    remark: str | None = ""


class SupplierIn(BaseModel):
    name: str
    contact: str | None = ""
    phone: str | None = ""
    address: str | None = ""
    remark: str | None = ""


class WebsiteLeadIn(BaseModel):
    company: str | None = Field(default="", max_length=120)
    name: str = Field(min_length=1, max_length=80)
    contact: str = Field(min_length=1, max_length=80)
    product: str = Field(min_length=1, max_length=80)
    quantity: str = Field(min_length=1, max_length=80)
    destination: str | None = Field(default="", max_length=120)
    message: str | None = Field(default="", max_length=1000)
    source_url: str | None = Field(default="", max_length=255)


class LoginIn(BaseModel):
    username: str
    password: str


class StatusIn(BaseModel):
    status: str
    reason: str | None = ""


class UserIn(BaseModel):
    username: str
    password: str | None = None
    display_name: str | None = ""
    role: str = "operator"
    is_active: bool = True


class ChangePasswordIn(BaseModel):
    old_password: str
    new_password: str


class InboundIn(BaseModel):
    status: str = "Draft"
    allocation_method: str = "按重量分摊"
    raw_shipment_no: str | None = ""
    inbound_date: date
    supplier_name: str
    material_name: str = "大豆"
    origin: str | None = ""
    protein: float = 0
    moisture: float = 0
    gross_weight: float = 0
    tare_weight: float = 0
    net_weight: float = 0
    unit_price: float = 0
    freight_fee: float = 0
    freight_payment_method: str = "我方支付"
    freight_payment_date: date | None = None
    carrier_name: str | None = ""
    freight_remark: str | None = ""
    loading_fee: float = 0
    other_fee: float = 0
    payment_status: str = "未付"
    paid_amount: float = 0
    weighbridge_image: str | None = ""
    remark: str | None = ""


class RawGrainShipmentIn(BaseModel):
    status: str = "Draft"
    shipment_date: date
    supplier_name: str
    material_name: str = "大豆"
    origin: str | None = ""
    vehicle_no: str | None = ""
    driver_name: str | None = ""
    driver_phone: str | None = ""
    gross_weight: float = 0
    tare_weight: float = 0
    net_weight: float = 0
    inbound_batch_no: str | None = ""
    inbound_net_weight: float = 0
    weight_difference: float = 0
    weighbridge_image: str | None = ""
    remark: str | None = ""


class ProcessingIn(BaseModel):
    status: str = "Draft"
    allocation_method: str = "按重量分摊"
    inbound_batch_no: str
    processing_date: date
    input_tons: float = 0
    fee_per_ton: float = 0
    output_55: float = 0
    output_46: float = 0
    output_37: float = 0
    output_waste: float = 0
    remark: str | None = ""


class OilPressingInputIn(BaseModel):
    batch_no: str
    product_type: str
    input_tons: float = 0


class OilPressingIn(BaseModel):
    status: str = "Draft"
    allocation_method: str = "按重量分摊"
    oil_date: date
    factory_name: str | None = ""
    fee_per_ton: float = 0
    other_fee: float = 0
    oil_output_tons: float = 0
    cake_output_tons: float = 0
    inputs: list[OilPressingInputIn]
    remark: str | None = ""


class SalesIn(BaseModel):
    status: str = "Draft"
    sale_date: date
    customer_name: str
    product_spec: str
    batch_no: str
    processing_no: str | None = ""
    tons: float = 0
    unit_price: float = 0
    quality_deduction: float = 0
    moisture_deduction: float = 0
    short_weight_adjustment: float = 0
    price_adjustment: float = 0
    discount_amount: float = 0
    rounding_amount: float = 0
    other_adjustment: float = 0
    freight_fee: float = 0
    freight_payment_method: str = "我方支付"
    freight_payment_date: date | None = None
    freight_remark: str | None = ""
    carrier_name: str | None = ""
    other_fee: float = 0
    payment_status: str = "未收"
    received_amount: float = 0
    outbound_image: str | None = ""
    remark: str | None = ""


class SalesReturnIn(BaseModel):
    status: str = "Draft"
    return_date: date
    original_sales_no: str
    customer_name: str
    product_spec: str
    batch_no: str
    tons: float = 0
    settlement_amount: float = 0
    reason: str | None = ""
    remark: str | None = ""


class ExpenseIn(BaseModel):
    status: str = "Draft"
    expense_date: date
    expense_type: str
    amount: float = 0
    related_batch_no: str | None = ""
    remark: str | None = ""


class PaymentIn(BaseModel):
    status: str = "Draft"
    payment_date: date
    party_type: str
    party_name: str
    direction: str
    amount: float = 0
    related_order_type: str | None = ""
    related_order_no: str | None = ""
    remark: str | None = ""


class OCRPreviewIn(BaseModel):
    file_id: int | None = None
    image_path: str | None = ""
    module: str | None = ""


class FreightIn(BaseModel):
    freight_date: date
    sales_no: str | None = ""
    customer_name: str | None = ""
    payment_method: str = "我方支付"
    amount: float = 0
    payment_date: date | None = None
    carrier_name: str | None = ""
    remark: str | None = ""


class BatchTraceQuery(BaseModel):
    keyword: str | None = ""


class ListResponse(BaseModel):
    items: list[dict[str, Any]]
    total: int
