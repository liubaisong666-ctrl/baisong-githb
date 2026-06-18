import json
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from threading import RLock
from typing import Any

from fastapi import HTTPException
from openpyxl import Workbook
from sqlalchemy import delete, or_
from sqlalchemy.orm import Session

from . import models


PRODUCT_RAW = "原料"
PRODUCT_55 = "五五瓣"
PRODUCT_46 = "四六瓣"
PRODUCT_37 = "三七瓣"
PRODUCT_WASTE = "下料"
PRODUCT_OIL = "豆油"
PRODUCT_CAKE = "豆饼"
PRODUCTS = [PRODUCT_RAW, PRODUCT_55, PRODUCT_46, PRODUCT_37, PRODUCT_WASTE, PRODUCT_OIL, PRODUCT_CAKE]
BUSINESS_TIMEZONE_NAME = "Asia/Shanghai"
BUSINESS_TIMEZONE = timezone(timedelta(hours=8), BUSINESS_TIMEZONE_NAME)
INVENTORY_RECOMPUTE_LOCK = RLock()
OIL_INPUT_PRODUCTS = {PRODUCT_37, PRODUCT_WASTE}
PRODUCT_OUTPUT_FIELDS = {
    PRODUCT_55: "output_55",
    PRODUCT_46: "output_46",
    PRODUCT_37: "output_37",
    PRODUCT_WASTE: "output_waste",
}
EPS = 1e-6
STATUS_LABELS = {
    "Draft": "草稿",
    "Confirmed": "已确认",
    "Approved": "已审核",
    "Voided": "已作废",
}
STATUS_ALIASES = {
    "草稿": "Draft",
    "已确认": "Confirmed",
    "已审核": "Approved",
    "已作废": "Voided",
}
VALID_STATUSES = set(STATUS_LABELS)
VOIDED_STATUS = "Voided"
FREIGHT_OWN_PAY = "我方支付"


def round2(value: float | None) -> float:
    return round(float(value or 0), 2)


def round4(value: float | None) -> float:
    return round(float(value or 0), 4)


def business_now() -> datetime:
    return datetime.now(BUSINESS_TIMEZONE)


def business_today() -> date:
    return business_now().date()


def model_dict(obj: Any) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for column in obj.__table__.columns:
        value = getattr(obj, column.name)
        if isinstance(value, (datetime, date)):
            value = value.isoformat()
        result[column.name] = value
    return result


def normalize_status(status: str | None) -> str:
    status = (status or "Draft").strip()
    return status if status in VALID_STATUSES else STATUS_ALIASES.get(status, status)


def add_audit(
    db: Session,
    table_name: str,
    record_id: int,
    action: str,
    before: Any,
    after: Any,
    username: str = "system",
    operation_type: str | None = None,
    document_type: str | None = None,
    document_no: str | None = None,
    ip_address: str | None = "",
    reason: str | None = "",
) -> None:
    db.add(
        models.AuditLog(
            table_name=table_name,
            record_id=record_id,
            action=action,
            username=username,
            operation_type=operation_type or action,
            document_type=document_type or table_name,
            document_no=document_no or "",
            ip_address=ip_address or "",
            reason=reason or "",
            before_json=json.dumps(before, ensure_ascii=False) if before is not None else "",
            after_json=json.dumps(after, ensure_ascii=False) if after is not None else "",
        )
    )


def apply_inbound_calculations(order: models.InboundOrder) -> None:
    if not order.net_weight and order.gross_weight and order.tare_weight:
        order.net_weight = max(order.gross_weight - order.tare_weight, 0)
    order.material_amount = round2(order.net_weight * order.unit_price)
    payable = inbound_payable_amount(order)
    order.paid_amount = min(round2(order.paid_amount), max(payable, 0))
    if order.payment_status == "已付":
        order.paid_amount = payable
    elif order.payment_status == "未付":
        order.paid_amount = 0


def apply_raw_grain_shipment_calculations(order: models.RawGrainShipment) -> None:
    if not order.net_weight and order.gross_weight and order.tare_weight:
        order.net_weight = max(order.gross_weight - order.tare_weight, 0)
    if order.inbound_net_weight:
        order.weight_difference = round4((order.net_weight or 0) - order.inbound_net_weight)
    else:
        order.weight_difference = 0


def sync_raw_shipment_from_inbound(db: Session, inbound: models.InboundOrder) -> None:
    if not getattr(inbound, "raw_shipment_no", ""):
        return
    shipment = db.query(models.RawGrainShipment).filter_by(shipment_no=inbound.raw_shipment_no, is_deleted=False).first()
    if not shipment:
        raise HTTPException(status_code=400, detail=f"关联原粮发货单不存在：{inbound.raw_shipment_no}")
    shipment.inbound_batch_no = inbound.batch_no
    shipment.inbound_net_weight = inbound.net_weight or 0
    apply_raw_grain_shipment_calculations(shipment)


def inbound_payable_amount(order: models.InboundOrder) -> float:
    return round2(order.material_amount + inbound_freight_cost(order) + order.loading_fee + order.other_fee)


def inbound_freight_cost(order: models.InboundOrder) -> float:
    return order.freight_fee if order.freight_payment_method == FREIGHT_OWN_PAY else 0


def inbound_paid_amount(order: models.InboundOrder) -> float:
    payable = inbound_payable_amount(order)
    if order.payment_status == "已付":
        return payable
    if order.payment_status == "未付":
        return 0
    return min(round2(order.paid_amount), max(payable, 0))


def apply_processing_calculations(order: models.ProcessingOrder) -> None:
    order.total_processing_fee = round2(order.input_tons * order.fee_per_ton)
    output_total = order.output_55 + order.output_46 + order.output_37 + order.output_waste
    order.loss_tons = round4(order.input_tons - output_total)
    order.loss_rate = round4(order.loss_tons / order.input_tons if order.input_tons else 0)


def apply_oil_calculations(order: models.OilPressingOrder, inputs: list[models.OilPressingInput]) -> None:
    order.total_input_tons = round4(sum(item.input_tons for item in inputs))
    order.total_processing_fee = round2(order.total_input_tons * order.fee_per_ton)
    output_total = order.oil_output_tons + order.cake_output_tons
    order.loss_tons = round4(order.total_input_tons - output_total)
    order.oil_yield_rate = round4(order.oil_output_tons / order.total_input_tons if order.total_input_tons else 0)
    order.cake_yield_rate = round4(order.cake_output_tons / order.total_input_tons if order.total_input_tons else 0)
    order.loss_rate = round4(order.loss_tons / order.total_input_tons if order.total_input_tons else 0)


def apply_sales_calculations(order: models.SalesOrder) -> None:
    order.sales_amount = round2(order.tons * order.unit_price)
    additions = (order.short_weight_adjustment or 0) + (order.price_adjustment or 0) + (order.other_adjustment or 0)
    deductions = (order.quality_deduction or 0) + (order.moisture_deduction or 0) + (order.discount_amount or 0) + (order.rounding_amount or 0)
    order.settlement_amount = round2(order.sales_amount + additions - deductions)
    order.received_amount = min(round2(order.received_amount), max(order.settlement_amount, 0))
    if order.payment_status == "已收":
        order.received_amount = order.settlement_amount
    elif order.payment_status == "未收":
        order.received_amount = 0
    order.unreceived_amount = round2(order.settlement_amount - order.received_amount)


def is_effective(obj: Any) -> bool:
    return not getattr(obj, "is_deleted", False) and normalize_status(getattr(obj, "status", "Draft")) in {"Confirmed", "Approved"}


def effective_expenses(db: Session) -> list[models.Expense]:
    return [
        expense
        for expense in db.query(models.Expense).filter_by(is_deleted=False).all()
        if is_effective(expense)
    ]


def expense_totals(db: Session) -> dict[str, Any]:
    by_batch: dict[str, float] = defaultdict(float)
    by_month: dict[str, float] = defaultdict(float)
    unlinked_total = 0.0
    total = 0.0
    for expense in effective_expenses(db):
        amount = float(expense.amount or 0)
        total += amount
        by_month[expense.expense_date.isoformat()[:7]] += amount
        if expense.related_batch_no:
            by_batch[expense.related_batch_no] += amount
        else:
            unlinked_total += amount
    return {
        "by_batch": by_batch,
        "by_month": by_month,
        "unlinked_total": round2(unlinked_total),
        "total": round2(total),
    }


def generate_no(db: Session, model: Any, field: str, prefix: str, target_date: date) -> str:
    day = target_date.strftime("%Y%m%d")
    stem = f"{prefix}{day}"
    latest = (
        db.query(model)
        .filter(getattr(model, field).like(f"{stem}%"))
        .order_by(getattr(model, field).desc())
        .first()
    )
    next_no = 1
    if latest:
        next_no = int(getattr(latest, field)[-3:]) + 1
    return f"{stem}{next_no:03d}"


def stock_snapshot(db: Session) -> dict[tuple[str, str], dict[str, float]]:
    stocks: dict[tuple[str, str], dict[str, float]] = defaultdict(lambda: {"quantity": 0.0, "amount": 0.0})
    txs = db.query(models.InventoryTransaction).order_by(models.InventoryTransaction.id.asc()).all()
    for tx in txs:
        key = (tx.batch_no, tx.product_type)
        sign = 1 if tx.direction == "IN" else -1
        stocks[key]["quantity"] += sign * tx.quantity
        stocks[key]["amount"] += sign * tx.total_cost
    return stocks


def _available(stocks: dict[tuple[str, str], dict[str, float]], batch_no: str, product_type: str) -> tuple[float, float, float]:
    stock = stocks[(batch_no, product_type)]
    qty = stock["quantity"]
    amount = stock["amount"]
    unit_cost = amount / qty if qty > EPS else 0
    return qty, unit_cost, amount


def recompute_inventory(db: Session) -> None:
    db.execute(delete(models.InventoryTransaction))
    db.execute(delete(models.OilPressingOutput))
    db.execute(delete(models.BatchLink))
    db.flush()
    stocks: dict[tuple[str, str], dict[str, float]] = defaultdict(lambda: {"quantity": 0.0, "amount": 0.0})
    sale_unit_costs: dict[int, float] = {}

    inbounds = [x for x in db.query(models.InboundOrder).filter_by(is_deleted=False).order_by(models.InboundOrder.inbound_date, models.InboundOrder.id).all() if is_effective(x)]
    processings = [x for x in db.query(models.ProcessingOrder).filter_by(is_deleted=False).order_by(models.ProcessingOrder.processing_date, models.ProcessingOrder.id).all() if is_effective(x)]
    oils = [x for x in db.query(models.OilPressingOrder).filter_by(is_deleted=False).order_by(models.OilPressingOrder.oil_date, models.OilPressingOrder.id).all() if is_effective(x)]
    sales = [x for x in db.query(models.SalesOrder).filter_by(is_deleted=False).order_by(models.SalesOrder.sale_date, models.SalesOrder.id).all() if is_effective(x)]
    returns = [x for x in db.query(models.SalesReturn).filter_by(is_deleted=False).order_by(models.SalesReturn.return_date, models.SalesReturn.id).all() if is_effective(x)]

    priority = {"inbound": 0, "processing": 1, "oil": 2, "sale": 3}
    events: list[tuple[date, int, int, str, Any]] = []
    events += [(i.inbound_date, priority["inbound"], i.id, "inbound", i) for i in inbounds]
    events += [(p.processing_date, priority["processing"], p.id, "processing", p) for p in processings]
    events += [(o.oil_date, priority["oil"], o.id, "oil", o) for o in oils]
    events += [(s.sale_date, priority["sale"], s.id, "sale", s) for s in sales]
    events += [(r.return_date, priority["sale"] + 1, r.id, "return", r) for r in returns]

    for _, _, _, event_type, obj in sorted(events, key=lambda item: (item[0], item[1], item[2])):
        if event_type == "inbound":
            unit_cost = (obj.material_amount + inbound_freight_cost(obj) + obj.loading_fee + obj.other_fee) / obj.net_weight if obj.net_weight else 0
            _add_tx(db, stocks, "inbound", obj.id, obj.inbound_date, obj.batch_no, PRODUCT_RAW, "IN", obj.net_weight, unit_cost, "采购入库")
            _add_link(db, obj.batch_no, "inbound", obj.id, obj.batch_no, PRODUCT_RAW, obj.net_weight, obj.inbound_date, "原粮入库")
        elif event_type == "processing":
            available_qty, raw_unit_cost, _ = _available(stocks, obj.inbound_batch_no, PRODUCT_RAW)
            if obj.input_tons - available_qty > EPS:
                raise HTTPException(status_code=400, detail=f"加工投入超过原料库存：{obj.inbound_batch_no} 可用 {round4(available_qty)} 吨")
            raw_cost = obj.input_tons * raw_unit_cost
            _add_tx(db, stocks, "processing", obj.id, obj.processing_date, obj.inbound_batch_no, PRODUCT_RAW, "OUT", obj.input_tons, raw_unit_cost, "加工消耗原料")
            _add_link(db, obj.inbound_batch_no, "processing", obj.id, obj.processing_no, PRODUCT_RAW, -obj.input_tons, obj.processing_date, "一次加工投入")
            total_output = obj.output_55 + obj.output_46 + obj.output_37 + obj.output_waste
            unit_cost = (raw_cost + obj.total_processing_fee) / total_output if total_output else 0
            for product, field in PRODUCT_OUTPUT_FIELDS.items():
                qty = getattr(obj, field)
                if qty > EPS:
                    _add_tx(db, stocks, "processing", obj.id, obj.processing_date, obj.inbound_batch_no, product, "IN", qty, unit_cost, f"加工产出{product}")
                    _add_link(db, obj.inbound_batch_no, "processing", obj.id, obj.processing_no, product, qty, obj.processing_date, f"一次加工产出{product}")
        elif event_type == "oil":
            _handle_oil_event(db, stocks, obj)
        elif event_type == "sale":
            available_qty, unit_cost, _ = _available(stocks, obj.batch_no, obj.product_spec)
            if obj.tons - available_qty > EPS:
                raise HTTPException(status_code=400, detail=f"销售超过库存：{obj.batch_no} {obj.product_spec} 可用 {round4(available_qty)} 吨")
            _add_tx(db, stocks, "sale", obj.id, obj.sale_date, obj.batch_no, obj.product_spec, "OUT", obj.tons, unit_cost, "销售出库")
            sale_unit_costs[obj.id] = unit_cost
            _add_link(db, obj.batch_no, "sale", obj.id, obj.sales_no, obj.product_spec, -obj.tons, obj.sale_date, "销售出库")
        elif event_type == "return":
            sale = db.query(models.SalesOrder).filter_by(sales_no=obj.original_sales_no).first()
            if not sale:
                raise HTTPException(status_code=400, detail=f"退货关联的原销售单不存在：{obj.original_sales_no}")
            sale_unit_cost = sale_unit_costs.get(sale.id, _sale_unit_cost(db, sale.id, sale.tons))
            _add_tx(db, stocks, "sales_return", obj.id, obj.return_date, obj.batch_no, obj.product_spec, "IN", obj.tons, sale_unit_cost, "客户退货入库")
            _add_link(db, obj.batch_no, "sales_return", obj.id, obj.return_no, obj.product_spec, obj.tons, obj.return_date, "客户退货")


def _sale_unit_cost(db: Session, sale_id: int, sale_tons: float) -> float:
    tx = db.query(models.InventoryTransaction).filter_by(source_type="sale", source_id=sale_id, direction="OUT").first()
    if not tx or sale_tons <= EPS:
        return 0
    return tx.total_cost / sale_tons


def _handle_oil_event(db: Session, stocks: dict[tuple[str, str], dict[str, float]], oil: models.OilPressingOrder) -> None:
    inputs = db.query(models.OilPressingInput).filter_by(oil_order_id=oil.id).all()
    apply_oil_calculations(oil, inputs)
    output_total = oil.oil_output_tons + oil.cake_output_tons
    if output_total <= EPS:
        raise HTTPException(status_code=400, detail="榨油产出必须大于 0")

    input_cost_parts: list[dict[str, float | str]] = []
    total_input_cost = 0.0
    for item in inputs:
        if item.product_type not in OIL_INPUT_PRODUCTS:
            raise HTTPException(status_code=400, detail="榨油投入只能选择三七瓣或下料")
        available_qty, unit_cost, _ = _available(stocks, item.batch_no, item.product_type)
        if item.input_tons - available_qty > EPS:
            raise HTTPException(status_code=400, detail=f"榨油投入超过库存：{item.batch_no} {item.product_type} 可用 {round4(available_qty)} 吨")
        input_cost = item.input_tons * unit_cost
        total_input_cost += input_cost
        input_cost_parts.append({"batch_no": item.batch_no, "product_type": item.product_type, "tons": item.input_tons, "unit_cost": unit_cost, "cost": input_cost})
        _add_tx(db, stocks, "oil_pressing", oil.id, oil.oil_date, item.batch_no, item.product_type, "OUT", item.input_tons, unit_cost, "榨油投入")
        _add_link(db, item.batch_no, "oil_pressing", oil.id, oil.oil_no, item.product_type, -item.input_tons, oil.oil_date, "榨油投入")

    total_oil_cost = total_input_cost + oil.total_processing_fee + oil.other_fee
    total_input_tons = sum(float(part["tons"]) for part in input_cost_parts)
    output_specs = [(PRODUCT_OIL, oil.oil_output_tons, oil.oil_yield_rate), (PRODUCT_CAKE, oil.cake_output_tons, oil.cake_yield_rate)]

    for part in input_cost_parts:
        batch_share = float(part["cost"]) / total_input_cost if total_input_cost > EPS else float(part["tons"]) / total_input_tons
        for product, total_qty, yield_rate in output_specs:
            qty = total_qty * batch_share
            allocated_cost = total_oil_cost * (total_qty / output_total) * batch_share
            unit_cost = allocated_cost / qty if qty > EPS else 0
            if qty > EPS:
                db.add(
                    models.OilPressingOutput(
                        oil_order_id=oil.id,
                        batch_no=str(part["batch_no"]),
                        product_type=product,
                        output_tons=round4(qty),
                        allocated_cost=round2(allocated_cost),
                        yield_rate=yield_rate,
                    )
                )
                _add_tx(db, stocks, "oil_pressing", oil.id, oil.oil_date, str(part["batch_no"]), product, "IN", qty, unit_cost, f"榨油产出{product}")
                _add_link(db, str(part["batch_no"]), "oil_pressing", oil.id, oil.oil_no, product, qty, oil.oil_date, f"榨油产出{product}")


def _add_tx(
    db: Session,
    stocks: dict[tuple[str, str], dict[str, float]],
    source_type: str,
    source_id: int,
    happened_at: date,
    batch_no: str,
    product_type: str,
    direction: str,
    quantity: float,
    unit_cost: float,
    note: str,
) -> None:
    quantity = round4(quantity)
    unit_cost = round4(unit_cost)
    total_cost = round2(quantity * unit_cost)
    db.add(
        models.InventoryTransaction(
            source_type=source_type,
            source_id=source_id,
            happened_at=happened_at,
            batch_no=batch_no,
            product_type=product_type,
            direction=direction,
            quantity=quantity,
            unit_cost=unit_cost,
            total_cost=total_cost,
            note=note,
        )
    )
    sign = 1 if direction == "IN" else -1
    key = (batch_no, product_type)
    stocks[key]["quantity"] += sign * quantity
    stocks[key]["amount"] += sign * total_cost
    if stocks[key]["quantity"] < EPS:
        stocks[key]["quantity"] = max(stocks[key]["quantity"], 0)
        stocks[key]["amount"] = max(stocks[key]["amount"], 0)


def _add_link(db: Session, root_batch_no: str, source_type: str, source_id: int, source_no: str, product_type: str, quantity: float, happened_at: date, note: str) -> None:
    db.add(
        models.BatchLink(
            root_batch_no=root_batch_no,
            source_type=source_type,
            source_id=source_id,
            source_no=source_no,
            product_type=product_type,
            quantity=round4(quantity),
            happened_at=happened_at,
            note=note,
        )
    )


def list_query(db: Session, model: Any, search: str | None = None, fields: list[str] | None = None) -> dict[str, Any]:
    query = db.query(model).filter(model.is_deleted == False)  # noqa: E712
    if search and fields:
        clauses = [getattr(model, field).like(f"%{search}%") for field in fields]
        query = query.filter(or_(*clauses))
    items = query.order_by(model.id.desc()).all()
    return {"items": [model_dict(item) for item in items], "total": len(items)}


def inventory_rows(db: Session) -> list[dict[str, Any]]:
    rows = []
    for (batch_no, product_type), stock in sorted(stock_snapshot(db).items()):
        qty = round4(stock["quantity"])
        if qty <= EPS:
            continue
        amount = round2(stock["amount"])
        rows.append(
            {
                "batch_no": batch_no,
                "product_type": product_type,
                "current_tons": qty,
                "average_cost": round4(amount / qty if qty else 0),
                "inventory_amount": amount,
            }
        )
    return rows


def inbound_batch_options(db: Session) -> list[dict[str, Any]]:
    inbound_by_batch = {
        inbound.batch_no: inbound
        for inbound in db.query(models.InboundOrder).filter_by(is_deleted=False).all()
        if is_effective(inbound)
    }
    rows = [row for row in inventory_rows(db) if row["product_type"] == PRODUCT_RAW]
    return [
        {
            "label": f"入库批次号 {row['batch_no']}｜原粮库存 {row['current_tons']} 吨｜{inbound_by_batch.get(row['batch_no']).supplier_name if inbound_by_batch.get(row['batch_no']) else ''}",
            "value": row["batch_no"],
            "batch_no": row["batch_no"],
            "product_type": row["product_type"],
            "current_tons": row["current_tons"],
            "average_cost": row["average_cost"],
        }
        for row in rows
    ]


def inventory_batch_options(db: Session, product_type: str | None = None) -> list[dict[str, Any]]:
    source_by_stock: dict[tuple[str, str], str] = {}
    links = (
        db.query(models.BatchLink)
        .filter(models.BatchLink.quantity > 0)
        .order_by(models.BatchLink.happened_at.desc(), models.BatchLink.id.desc())
        .all()
    )
    for link in links:
        key = (link.root_batch_no, link.product_type or "")
        if key not in source_by_stock:
            source_by_stock[key] = link.source_no

    rows = inventory_rows(db)
    if product_type:
        rows = [row for row in rows if row["product_type"] == product_type]
    options = []
    for row in rows:
        source_no = source_by_stock.get((row["batch_no"], row["product_type"]), "")
        label_prefix = f"{source_no}｜" if source_no and source_no != row["batch_no"] else ""
        options.append(
            {
                "label": f"{label_prefix}入库批次号 {row['batch_no']}｜{row['product_type']}｜可用 {row['current_tons']} 吨",
                "value": row["batch_no"],
                "batch_no": row["batch_no"],
                "source_no": source_no,
                "product_type": row["product_type"],
                "current_tons": row["current_tons"],
                "average_cost": row["average_cost"],
            }
        )
    return options


def sales_source_options(db: Session) -> list[dict[str, Any]]:
    source_by_stock: dict[tuple[str, str], str] = {}
    links = (
        db.query(models.BatchLink)
        .filter(models.BatchLink.quantity > 0)
        .order_by(models.BatchLink.happened_at.desc(), models.BatchLink.id.desc())
        .all()
    )
    for link in links:
        key = (link.root_batch_no, link.product_type or "")
        if link.source_type in {"processing", "oil_pressing"} and key not in source_by_stock:
            source_by_stock[key] = link.source_no

    options = []
    for row in inventory_rows(db):
        if row["product_type"] == PRODUCT_RAW:
            continue
        source_no = source_by_stock.get((row["batch_no"], row["product_type"]), "")
        label_prefix = f"{source_no}｜" if source_no else ""
        options.append(
            {
                "label": f"{label_prefix}入库批次号 {row['batch_no']}｜{row['product_type']}｜可用 {row['current_tons']} 吨",
                "value": f"{source_no}|{row['batch_no']}|{row['product_type']}",
                "processing_no": source_no,
                "batch_no": row["batch_no"],
                "product_spec": row["product_type"],
                "current_tons": row["current_tons"],
                "average_cost": row["average_cost"],
            }
        )
    return options


def oil_pressing_rows(db: Session, search: str | None = None) -> dict[str, Any]:
    query = db.query(models.OilPressingOrder).filter_by(is_deleted=False)
    if search:
        query = query.filter(or_(models.OilPressingOrder.oil_no.like(f"%{search}%"), models.OilPressingOrder.factory_name.like(f"%{search}%")))
    orders = query.order_by(models.OilPressingOrder.id.desc()).all()
    rows = []
    for order in orders:
        row = model_dict(order)
        row["inputs"] = [model_dict(item) for item in db.query(models.OilPressingInput).filter_by(oil_order_id=order.id).all()]
        row["outputs"] = [model_dict(item) for item in db.query(models.OilPressingOutput).filter_by(oil_order_id=order.id).all()]
        rows.append(row)
    return {"items": rows, "total": len(rows)}


def sales_profit_rows(db: Session) -> list[dict[str, Any]]:
    cost_by_sale = {
        tx.source_id: tx.total_cost
        for tx in db.query(models.InventoryTransaction).filter_by(source_type="sale", direction="OUT").all()
    }
    rows = []
    for sale in db.query(models.SalesOrder).filter_by(is_deleted=False).order_by(models.SalesOrder.sale_date.desc()).all():
        if not is_effective(sale):
            continue
        product_cost = round2(cost_by_sale.get(sale.id, 0))
        settlement = sale.settlement_amount or sale.sales_amount
        freight_cost = sale.freight_fee if sale.freight_payment_method == FREIGHT_OWN_PAY else 0
        profit = round2(settlement - product_cost - freight_cost - sale.other_fee)
        rows.append(
            {
                "sales_no": sale.sales_no,
                "sale_date": sale.sale_date.isoformat(),
                "customer_name": sale.customer_name,
                "batch_no": sale.batch_no,
                "processing_no": sale.processing_no or "",
                "product_spec": sale.product_spec,
                "tons": sale.tons,
                "sales_amount": settlement,
                "base_sales_amount": sale.sales_amount,
                "product_cost": product_cost,
                "freight_fee": freight_cost,
                "freight_recorded_amount": sale.freight_fee,
                "freight_payment_method": sale.freight_payment_method,
                "carrier_name": sale.carrier_name,
                "other_fee": sale.other_fee,
                "profit": profit,
            }
        )
    return_cost_by_return = {
        tx.source_id: tx.total_cost
        for tx in db.query(models.InventoryTransaction).filter_by(source_type="sales_return", direction="IN").all()
    }
    for ret in db.query(models.SalesReturn).filter_by(is_deleted=False).order_by(models.SalesReturn.return_date.desc()).all():
        if not is_effective(ret):
            continue
        returned_cost = round2(return_cost_by_return.get(ret.id, 0))
        profit = round2(-ret.settlement_amount + returned_cost)
        rows.append(
            {
                "sales_no": ret.return_no,
                "sale_date": ret.return_date.isoformat(),
                "customer_name": ret.customer_name,
                "batch_no": ret.batch_no,
                "processing_no": "",
                "product_spec": f"{ret.product_spec}退货",
                "tons": -ret.tons,
                "sales_amount": -ret.settlement_amount,
                "base_sales_amount": -ret.settlement_amount,
                "product_cost": -returned_cost,
                "freight_fee": 0,
                "other_fee": 0,
                "profit": profit,
            }
        )
    return rows


def batch_profit_rows(db: Session) -> list[dict[str, Any]]:
    sales_rows = sales_profit_rows(db)
    stock_rows = inventory_rows(db)
    expenses = expense_totals(db)
    sales_by_batch: dict[str, dict[str, float]] = defaultdict(lambda: {"income": 0.0, "profit": 0.0})
    for row in sales_rows:
        sales_by_batch[row["batch_no"]]["income"] += row["sales_amount"]
        sales_by_batch[row["batch_no"]]["profit"] += row["profit"]
    stock_by_batch: dict[str, float] = defaultdict(float)
    for row in stock_rows:
        stock_by_batch[row["batch_no"]] += row["inventory_amount"]
    expenses_by_batch: dict[str, float] = expenses["by_batch"]

    rows = []
    for inbound in db.query(models.InboundOrder).filter_by(is_deleted=False).order_by(models.InboundOrder.inbound_date.desc()).all():
        if not is_effective(inbound):
            continue
        expense_amount = expenses_by_batch[inbound.batch_no]
        processing_fee = sum(
            p.total_processing_fee
            for p in db.query(models.ProcessingOrder).filter_by(is_deleted=False, inbound_batch_no=inbound.batch_no).all()
            if is_effective(p)
        )
        oil_fee = sum(
            o.total_processing_fee + o.other_fee
            for o in db.query(models.OilPressingOrder).filter_by(is_deleted=False).all()
            if is_effective(o) and any(i.batch_no == inbound.batch_no for i in db.query(models.OilPressingInput).filter_by(oil_order_id=o.id).all())
        )
        batch_cost = inbound.material_amount + inbound_freight_cost(inbound) + inbound.loading_fee + inbound.other_fee + processing_fee + oil_fee + expense_amount
        income = sales_by_batch[inbound.batch_no]["income"]
        remaining = stock_by_batch[inbound.batch_no]
        profit = round2(income + remaining - batch_cost)
        rows.append(
            {
                "batch_no": inbound.batch_no,
                "supplier_name": inbound.supplier_name,
                "batch_cost": round2(batch_cost),
                "expense_amount": round2(expense_amount),
                "sold_income": round2(income),
                "remaining_inventory_value": round2(remaining),
                "batch_profit": profit,
                "is_loss": profit < 0,
            }
        )
    return rows


def full_chain_profit_rows(db: Session) -> list[dict[str, Any]]:
    rows = batch_profit_rows(db)
    unlinked_expense = expense_totals(db)["unlinked_total"]
    if unlinked_expense > EPS:
        rows.append(
            {
                "batch_no": "未关联费用",
                "supplier_name": "",
                "batch_cost": round2(unlinked_expense),
                "expense_amount": round2(unlinked_expense),
                "sold_income": 0,
                "remaining_inventory_value": 0,
                "batch_profit": round2(-unlinked_expense),
                "is_loss": True,
            }
        )
    return rows


def oil_profit_rows(db: Session) -> list[dict[str, Any]]:
    sales_rows = sales_profit_rows(db)
    oil_products = {PRODUCT_OIL, PRODUCT_CAKE}
    rows = []
    for order in db.query(models.OilPressingOrder).filter_by(is_deleted=False).order_by(models.OilPressingOrder.oil_date.desc()).all():
        inputs = db.query(models.OilPressingInput).filter_by(oil_order_id=order.id).all()
        batches = sorted({item.batch_no for item in inputs})
        outputs = db.query(models.OilPressingOutput).filter_by(oil_order_id=order.id).all()
        output_value = sum(item.allocated_cost for item in outputs)
        related_sales = [row for row in sales_rows if row["batch_no"] in batches and row["product_spec"] in oil_products]
        income = sum(row["sales_amount"] for row in related_sales)
        cost = sum(row["product_cost"] for row in related_sales)
        profit = sum(row["profit"] for row in related_sales)
        rows.append(
            {
                "oil_no": order.oil_no,
                "oil_date": order.oil_date.isoformat(),
                "factory_name": order.factory_name,
                "source_batches": "、".join(batches),
                "input_tons": order.total_input_tons,
                "oil_output_tons": order.oil_output_tons,
                "cake_output_tons": order.cake_output_tons,
                "oil_yield_rate": order.oil_yield_rate,
                "cake_yield_rate": order.cake_yield_rate,
                "allocated_output_cost": round2(output_value),
                "sold_income": round2(income),
                "sold_cost": round2(cost),
                "oil_profit": round2(profit),
            }
        )
    return rows


def aging_inventory_rows(db: Session) -> list[dict[str, Any]]:
    inbound_by_batch = {item.batch_no: item for item in db.query(models.InboundOrder).filter_by(is_deleted=False).all()}
    rows = []
    today = business_today()
    for row in inventory_rows(db):
        inbound = inbound_by_batch.get(row["batch_no"])
        if not inbound:
            continue
        age_days = (today - inbound.inbound_date).days
        if age_days >= 30 or row["product_type"] in {PRODUCT_37, PRODUCT_WASTE, PRODUCT_OIL, PRODUCT_CAKE}:
            rows.append({**row, "inbound_date": inbound.inbound_date.isoformat(), "age_days": age_days})
    return rows


def receivables_payables(db: Session) -> dict[str, Any]:
    receivables: dict[str, dict[str, float]] = defaultdict(lambda: {"sales_amount": 0.0, "received_amount": 0.0, "unreceived_amount": 0.0})
    for sale in db.query(models.SalesOrder).filter_by(is_deleted=False).all():
        if not is_effective(sale):
            continue
        row = receivables[sale.customer_name]
        row["sales_amount"] += sale.settlement_amount or sale.sales_amount
        row["received_amount"] += sale.received_amount
        row["unreceived_amount"] += sale.unreceived_amount
    for ret in db.query(models.SalesReturn).filter_by(is_deleted=False).all():
        if not is_effective(ret):
            continue
        row = receivables[ret.customer_name]
        row["sales_amount"] -= ret.settlement_amount
        row["unreceived_amount"] = max(row["sales_amount"] - row["received_amount"], 0)

    payables: dict[str, dict[str, float]] = defaultdict(lambda: {"payable_amount": 0.0, "paid_amount": 0.0, "unpaid_amount": 0.0})
    for inbound in db.query(models.InboundOrder).filter_by(is_deleted=False).all():
        if not is_effective(inbound):
            continue
        payable = inbound_payable_amount(inbound)
        paid = inbound_paid_amount(inbound)
        row = payables[inbound.supplier_name]
        row["payable_amount"] += payable
        row["paid_amount"] += paid
        row["unpaid_amount"] += payable - paid

    return {
        "receivables": [{"customer_name": key, **{k: round2(v) for k, v in value.items()}} for key, value in receivables.items()],
        "payables": [{"supplier_name": key, **{k: round2(v) for k, v in value.items()}} for key, value in payables.items()],
    }


def monthly_profit_rows(db: Session) -> list[dict[str, Any]]:
    grouped: dict[str, dict[str, float]] = defaultdict(lambda: {"sales_amount": 0.0, "profit": 0.0})
    for row in sales_profit_rows(db):
        month = row["sale_date"][:7]
        grouped[month]["sales_amount"] += row["sales_amount"]
        grouped[month]["profit"] += row["profit"]
    for month, expense_amount in expense_totals(db)["by_month"].items():
        grouped[month]["profit"] -= expense_amount
    return [{"month": key, "sales_amount": round2(v["sales_amount"]), "profit": round2(v["profit"])} for key, v in sorted(grouped.items(), reverse=True)]


def dimension_profit_rows(db: Session, dimension: str) -> list[dict[str, Any]]:
    grouped: dict[str, dict[str, float]] = defaultdict(lambda: {"sales_amount": 0.0, "profit": 0.0, "tons": 0.0})
    for row in sales_profit_rows(db):
        key = row[dimension]
        grouped[key]["sales_amount"] += row["sales_amount"]
        grouped[key]["profit"] += row["profit"]
        grouped[key]["tons"] += row["tons"]
    label = "customer_name" if dimension == "customer_name" else "product_spec"
    return [{label: key, "tons": round4(v["tons"]), "sales_amount": round2(v["sales_amount"]), "profit": round2(v["profit"])} for key, v in grouped.items()]


def batch_trace(db: Session, keyword: str | None = "") -> list[dict[str, Any]]:
    keyword = (keyword or "").strip()
    links = db.query(models.BatchLink).order_by(models.BatchLink.happened_at.asc(), models.BatchLink.id.asc()).all()
    shipment_links = []
    for shipment in db.query(models.RawGrainShipment).filter_by(is_deleted=False).all():
        root_batch_no = shipment.inbound_batch_no or shipment.shipment_no
        shipment_links.append(
            {
                "root_batch_no": root_batch_no,
                "source_type": "raw_grain_shipment",
                "source_id": shipment.id,
                "source_no": shipment.shipment_no,
                "product_type": PRODUCT_RAW,
                "quantity": shipment.net_weight,
                "happened_at": shipment.shipment_date,
                "note": f"原粮发货｜车号 {shipment.vehicle_no or ''}｜装车净重 {round4(shipment.net_weight or 0)} 吨｜到厂净重 {round4(shipment.inbound_net_weight or 0)} 吨｜差异 {round4(shipment.weight_difference or 0)} 吨",
            }
        )
    if keyword:
        links = [
            link
            for link in links
            if keyword in link.root_batch_no or keyword in link.source_no or keyword in (link.product_type or "") or keyword in (link.note or "")
        ]
        shipment_links = [
            link
            for link in shipment_links
            if keyword in link["root_batch_no"] or keyword in link["source_no"] or keyword in (link["product_type"] or "") or keyword in (link["note"] or "")
        ]
    grouped: dict[str, list[models.BatchLink]] = defaultdict(list)
    for link in links:
        grouped[link.root_batch_no].append(link)
    extra_grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for link in shipment_links:
        extra_grouped[link["root_batch_no"]].append(link)
        grouped.setdefault(link["root_batch_no"], [])
    profit_by_batch = {row["batch_no"]: row for row in batch_profit_rows(db)}
    inventory_by_batch: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in inventory_rows(db):
        inventory_by_batch[row["batch_no"]].append(row)
    result = []
    for batch_no, batch_links in grouped.items():
        result.append(
            {
                "batch_no": batch_no,
                "summary": profit_by_batch.get(batch_no, {}),
                "inventory": inventory_by_batch.get(batch_no, []),
                "timeline": sorted(
                    extra_grouped.get(batch_no, []) + [model_dict(link) for link in batch_links],
                    key=lambda item: (str(item.get("happened_at") or ""), item.get("source_no") or ""),
                ),
            }
        )
    return result


def profit_summary(db: Session) -> dict[str, float]:
    sales_rows = sales_profit_rows(db)
    inventory_value = sum(row["inventory_amount"] for row in inventory_rows(db))
    ar_ap = receivables_payables(db)
    total_expenses = expense_totals(db)["total"]
    realized_profit = sum(row["profit"] for row in sales_rows) - total_expenses
    received_cash = sum(row["received_amount"] for row in ar_ap["receivables"])
    unreceived = sum(row["unreceived_amount"] for row in ar_ap["receivables"])
    return {
        "realized_profit": round2(realized_profit),
        "inventory_valuation_profit": round2(inventory_value),
        "expected_total_profit": round2(realized_profit + inventory_value),
        "expense_amount": round2(total_expenses),
        "unreceived_amount": round2(unreceived),
        "received_cash": round2(received_cash),
    }


def inventory_overview_rows(db: Session) -> list[dict[str, Any]]:
    grouped: dict[str, dict[str, float]] = defaultdict(lambda: {"current_tons": 0.0, "inventory_amount": 0.0})
    for row in inventory_rows(db):
        grouped[row["product_type"]]["current_tons"] += row["current_tons"]
        grouped[row["product_type"]]["inventory_amount"] += row["inventory_amount"]
    return [
        {
            "product_type": product,
            "current_tons": round4(grouped[product]["current_tons"]),
            "inventory_amount": round2(grouped[product]["inventory_amount"]),
            "is_negative": grouped[product]["current_tons"] < 0,
        }
        for product in PRODUCTS
    ]


def alert_rows(db: Session) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []
    for row in inventory_rows(db):
        if row["current_tons"] < 0:
            alerts.append({"level": "danger", "type": "库存为负", "message": f"{row['batch_no']} {row['product_type']} 库存为负"})
    for row in batch_profit_rows(db):
        if row["batch_profit"] < 0:
            alerts.append({"level": "warning", "type": "批次亏损", "message": f"{row['batch_no']} 当前综合利润 {row['batch_profit']}"})
    for row in aging_inventory_rows(db):
        if row.get("age_days", 0) >= 30:
            alerts.append({"level": "warning", "type": "长期未销售库存", "message": f"{row['batch_no']} {row['product_type']} 已 {row['age_days']} 天"})
    for row in receivables_payables(db)["receivables"]:
        if row["unreceived_amount"] > 0:
            alerts.append({"level": "warning", "type": "客户未回款", "message": f"{row['customer_name']} 未收 {row['unreceived_amount']}"})
    for row in receivables_payables(db)["payables"]:
        if row["unpaid_amount"] > 0:
            alerts.append({"level": "info", "type": "供应商应付款", "message": f"{row['supplier_name']} 未付 {row['unpaid_amount']}"})
    for shipment in db.query(models.RawGrainShipment).filter_by(is_deleted=False).all():
        if shipment.inbound_batch_no and abs(shipment.weight_difference or 0) >= 0.1:
            alerts.append({
                "level": "warning",
                "type": "发货到厂差异",
                "message": f"{shipment.shipment_no} 关联 {shipment.inbound_batch_no}，装车净重 {round4(shipment.net_weight or 0)} 吨，到厂净重 {round4(shipment.inbound_net_weight or 0)} 吨，差异 {round4(shipment.weight_difference or 0)} 吨",
            })
    for order in db.query(models.ProcessingOrder).filter_by(is_deleted=False).all():
        if is_effective(order) and (order.loss_rate > 0.08 or order.loss_rate < -0.01):
            alerts.append({"level": "warning", "type": "加工损耗率异常", "message": f"{order.processing_no} 损耗率 {round4(order.loss_rate * 100)}%"})
    for order in db.query(models.OilPressingOrder).filter_by(is_deleted=False).all():
        if is_effective(order) and (order.oil_yield_rate < 0.05 or order.oil_yield_rate > 0.25):
            alerts.append({"level": "warning", "type": "榨油出油率异常", "message": f"{order.oil_no} 出油率 {round4(order.oil_yield_rate * 100)}%"})
    return alerts


def dashboard(db: Session) -> dict[str, Any]:
    def safe(label: str, fallback: Any, fn):
        try:
            return fn()
        except Exception:
            db.rollback()
            warnings.append(label)
            return fallback

    warnings: list[str] = []
    today = business_today().isoformat()
    month = today[:7]
    sales_rows = safe("sales_profit", [], lambda: sales_profit_rows(db))
    inventory = safe("inventory", [], lambda: inventory_rows(db))
    inventory_value = sum(row.get("inventory_amount", 0) for row in inventory)
    ar_ap = safe("receivables_payables", {"receivables": [], "payables": []}, lambda: receivables_payables(db))
    aging = safe("aging_inventory", [], lambda: aging_inventory_rows(db))
    month_expenses = safe("expenses", {"by_month": {month: 0}}, lambda: expense_totals(db))["by_month"].get(month, 0)
    return {
        "inventory_overview": safe("inventory_overview", [], lambda: inventory_overview_rows(db)),
        "business_date": today,
        "business_month": month,
        "business_timezone": BUSINESS_TIMEZONE_NAME,
        "today_sales": round2(sum(r.get("sales_amount", 0) for r in sales_rows if str(r.get("sale_date", "")) == today)),
        "month_sales": round2(sum(r.get("sales_amount", 0) for r in sales_rows if str(r.get("sale_date", "")).startswith(month))),
        "month_profit": round2(sum(r.get("profit", 0) for r in sales_rows if str(r.get("sale_date", "")).startswith(month)) - month_expenses),
        "month_expenses": round2(month_expenses),
        "inventory_value": round2(inventory_value),
        "receivables_total": round2(sum(r.get("unreceived_amount", 0) for r in ar_ap["receivables"])),
        "payables_total": round2(sum(r.get("unpaid_amount", 0) for r in ar_ap["payables"])),
        "aging_inventory_count": len(aging),
        "profit_summary": safe("profit_summary", {"realized_profit": 0, "expense_amount": 0}, lambda: profit_summary(db)),
        "alerts": safe("alerts", [], lambda: alert_rows(db))[:10],
        "recent_inbounds": safe("recent_inbounds", [], lambda: [model_dict(x) for x in db.query(models.InboundOrder).filter_by(is_deleted=False).order_by(models.InboundOrder.id.desc()).limit(5).all()]),
        "recent_sales": safe("recent_sales", [], lambda: [model_dict(x) for x in db.query(models.SalesOrder).filter_by(is_deleted=False).order_by(models.SalesOrder.id.desc()).limit(5).all()]),
        "loss_batches": safe("loss_batches", [], lambda: [row for row in batch_profit_rows(db) if row["is_loss"]])[:5],
        "aging_inventory": aging[:5],
        "dashboard_warnings": warnings,
    }


EXPORT_CONFIG: dict[str, dict[str, Any]] = {
    "inbounds": {"filename": "采购入库", "sheet": "采购入库"},
    "raw-grain-shipments": {"filename": "原粮发货", "sheet": "原粮发货"},
    "processings": {"filename": "一次加工", "sheet": "一次加工"},
    "oil-pressings": {"filename": "榨油加工", "sheet": "榨油加工"},
    "sales": {"filename": "销售出库", "sheet": "销售出库"},
    "sales-returns": {"filename": "客户退货", "sheet": "客户退货"},
    "inventory-transactions": {"filename": "库存流水", "sheet": "库存流水"},
    "inventory": {"filename": "当前库存", "sheet": "当前库存"},
    "freights": {"filename": "运费明细", "sheet": "运费明细"},
    "payments": {"filename": "回款明细", "sheet": "回款明细"},
    "expenses": {"filename": "费用明细", "sheet": "费用明细"},
    "sales-profit": {"filename": "利润报表", "sheet": "销售利润"},
    "batch-profit": {"filename": "批次利润", "sheet": "批次利润"},
    "full-chain-profit": {"filename": "全链路利润", "sheet": "全链路利润"},
    "oil-profit": {"filename": "榨油利润", "sheet": "榨油利润"},
    "monthly-profit": {"filename": "月度利润", "sheet": "月度利润"},
    "customer-profit": {"filename": "客户利润", "sheet": "客户利润"},
    "product-profit": {"filename": "产品利润", "sheet": "产品利润"},
    "batch-trace": {"filename": "批次追踪", "sheet": "批次追踪"},
    "audit-logs": {"filename": "操作日志", "sheet": "操作日志"},
}

FIELD_LABELS = {
    "id": "ID",
    "created_at": "创建时间",
    "updated_at": "更新时间",
    "created_by": "录入人",
    "is_deleted": "是否删除",
    "status": "状态",
    "batch_no": "批次号",
    "raw_shipment_no": "关联原粮发货单",
    "shipment_no": "发货单号",
    "shipment_date": "发货日期",
    "inbound_date": "入库日期",
    "supplier_name": "供应商",
    "material_name": "原料名称",
    "origin": "产地",
    "protein": "蛋白",
    "moisture": "水分",
    "gross_weight": "毛重",
    "tare_weight": "皮重",
    "net_weight": "净重吨数",
    "inbound_net_weight": "到厂净重",
    "weight_difference": "途中差异",
    "unit_price": "单价",
    "material_amount": "原料金额",
    "freight_fee": "利润计入运费",
    "freight_recorded_amount": "记录运费金额",
    "freight_payment_method": "运费支付方式",
    "freight_payment_date": "运费付款日期",
    "freight_remark": "运费备注",
    "carrier_name": "承运人/物流公司",
    "vehicle_no": "车号",
    "driver_name": "司机",
    "driver_phone": "司机电话",
    "loading_fee": "装卸费",
    "other_fee": "其他费用",
    "paid_amount": "已付金额",
    "processing_no": "加工单号",
    "processing_date": "加工日期",
    "inbound_batch_no": "入库批次",
    "input_tons": "投入吨数",
    "fee_per_ton": "每吨加工费",
    "total_processing_fee": "总加工费",
    "output_55": "五五瓣产出",
    "output_46": "四六瓣产出",
    "output_37": "三七瓣产出",
    "output_waste": "下料产出",
    "loss_tons": "损耗吨数",
    "loss_rate": "损耗率",
    "oil_no": "榨油单号",
    "oil_date": "榨油日期",
    "factory_name": "榨油厂",
    "oil_output_tons": "豆油产出",
    "cake_output_tons": "豆饼产出",
    "oil_yield_rate": "出油率",
    "cake_yield_rate": "豆饼率",
    "sales_no": "关联单据",
    "sale_date": "销售日期",
    "customer_name": "客户/供应商",
    "product_spec": "产品规格",
    "product_type": "产品类型",
    "tons": "吨数",
    "sales_amount": "销售金额",
    "settlement_amount": "结算金额",
    "received_amount": "已收金额",
    "unreceived_amount": "未收金额",
    "payment_status": "收/付款状态",
    "return_no": "退货单号",
    "return_date": "退货日期",
    "original_sales_no": "原销售单号",
    "reason": "原因",
    "expense_date": "费用日期",
    "expense_type": "费用类型",
    "payment_date": "付款/收款日期",
    "party_type": "对象类型",
    "party_name": "对象名称",
    "direction": "方向",
    "amount": "金额",
    "expense_amount": "费用金额",
    "related_batch_no": "关联批次",
    "related_order_type": "关联单据类型",
    "related_order_no": "关联单据号",
    "happened_at": "发生日期",
    "document_no": "单据号",
    "quantity": "数量",
    "unit_cost": "单位成本",
    "total_cost": "总成本",
    "current_tons": "当前吨数",
    "average_cost": "平均成本",
    "inventory_amount": "库存金额",
    "profit": "利润",
    "batch_profit": "批次利润",
    "batch_cost": "批次总成本",
    "sold_income": "已销售收入",
    "remaining_inventory_value": "剩余库存价值",
    "table_name": "数据表",
    "record_id": "记录ID",
    "action": "操作",
    "username": "操作人",
    "operation_type": "操作内容",
    "ip_address": "IP地址",
    "before_json": "修改前",
    "after_json": "修改后",
    "remark": "备注",
}


def export_filename(module: str, suffix: str = "xlsx") -> str:
    return f"{EXPORT_CONFIG.get(module, {}).get('filename', module)}.{suffix}"


def _format_export_value(key: str, value: Any) -> Any:
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    if value is None:
        return ""
    if "date" in key and isinstance(value, str):
        return value[:10]
    if key in {"amount", "material_amount", "sales_amount", "settlement_amount", "received_amount", "unreceived_amount", "profit", "batch_profit", "batch_cost", "inventory_amount", "unit_price", "unit_cost", "total_cost", "freight_fee", "freight_recorded_amount", "other_fee", "paid_amount"}:
        return round2(value)
    if key.endswith("tons") or key in {"quantity", "net_weight", "gross_weight", "tare_weight", "inbound_net_weight", "weight_difference", "current_tons"}:
        return round4(value)
    return value


def export_rows(rows: list[dict[str, Any]], file_path: Path, module: str = "export") -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = EXPORT_CONFIG.get(module, {}).get("sheet", "导出数据")[:31]
    if rows:
        headers = list(rows[0].keys())
        ws.append([FIELD_LABELS.get(header, header) for header in headers])
        for row in rows:
            ws.append([_format_export_value(header, row.get(header)) for header in headers])
    else:
        ws.append(["无数据"])
    wb.save(file_path)
