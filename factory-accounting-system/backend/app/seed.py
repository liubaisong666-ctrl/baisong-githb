from datetime import date

from . import auth, models, services
from .database import SessionLocal, init_db


def reset_and_seed() -> None:
    init_db()
    db = SessionLocal()
    try:
        for model in [
            models.AuditLog,
            models.BatchLink,
            models.InventoryTransaction,
            models.OilPressingOutput,
            models.OilPressingInput,
            models.OilPressingOrder,
            models.SalesReturn,
            models.OcrTask,
            models.UploadedFile,
            models.FreightRecord,
            models.Payment,
            models.Expense,
            models.SalesOrder,
            models.ProcessingOrder,
            models.InboundOrder,
            models.Supplier,
            models.Customer,
            models.User,
        ]:
            db.query(model).delete()

        db.add_all(
            [
                models.User(username="admin", display_name="老板账号", role="owner", password_hash=auth.hash_password("admin123"), is_active=True, must_change_password=True),
                models.User(username="operator", display_name="操作员", role="operator", password_hash=auth.hash_password("operator123"), is_active=True, must_change_password=True),
                models.Customer(name="哈尔滨某食品厂", contact="张经理", phone="13800000001", address="哈尔滨市", customer_type="食品厂", remark="常采购五五瓣"),
                models.Customer(name="齐齐哈尔油脂客户", contact="李老板", phone="13800000002", address="齐齐哈尔市", customer_type="批发商", remark="采购豆油和豆饼"),
                models.Supplier(name="黑河大豆合作社", contact="王主任", phone="13900000001", address="黑河市", remark="蛋白稳定"),
                models.Supplier(name="绥化粮贸公司", contact="赵经理", phone="13900000002", address="绥化市", remark="可供应高蛋白豆"),
            ]
        )
        db.flush()

        inbound = models.InboundOrder(
            batch_no="RK20260605001",
            status="Approved",
            inbound_date=date(2026, 6, 5),
            supplier_name="黑河大豆合作社",
            material_name="黑龙江大豆",
            origin="黑河",
            protein=40.5,
            moisture=12.8,
            gross_weight=32.4,
            tare_weight=2.4,
            net_weight=30,
            unit_price=4280,
            freight_fee=1800,
            loading_fee=450,
            other_fee=200,
            paid_amount=60000,
            remark="示例入库批次",
        )
        services.apply_inbound_calculations(inbound)
        db.add(inbound)
        db.flush()

        processing = models.ProcessingOrder(
            processing_no="JG20260606001",
            status="Approved",
            inbound_batch_no=inbound.batch_no,
            processing_date=date(2026, 6, 6),
            input_tons=20,
            fee_per_ton=120,
            output_55=8.2,
            output_46=6.1,
            output_37=3.9,
            output_waste=1.3,
            remark="示例一次加工单",
        )
        services.apply_processing_calculations(processing)
        db.add(processing)
        db.flush()

        sale = models.SalesOrder(
            sales_no="XS20260607001",
            status="Approved",
            freight_payment_method="我方支付",
            carrier_name="示例物流",
            sale_date=date(2026, 6, 7),
            customer_name="哈尔滨某食品厂",
            product_spec="五五瓣",
            batch_no=inbound.batch_no,
            tons=5,
            unit_price=5850,
            freight_fee=600,
            other_fee=100,
            payment_status="部分收",
            received_amount=15000,
            remark="示例销售单",
        )
        services.apply_sales_calculations(sale)
        db.add(sale)
        db.flush()

        oil = models.OilPressingOrder(
            oil_no="ZY20260608001",
            status="Approved",
            oil_date=date(2026, 6, 8),
            factory_name="自有炼油厂",
            fee_per_ton=180,
            other_fee=150,
            oil_output_tons=0.72,
            cake_output_tons=4.05,
            remark="三七瓣和下料压榨示例",
        )
        oil_inputs = [
            models.OilPressingInput(batch_no=inbound.batch_no, product_type="三七瓣", input_tons=3.0),
            models.OilPressingInput(batch_no=inbound.batch_no, product_type="下料", input_tons=1.0),
        ]
        services.apply_oil_calculations(oil, oil_inputs)
        db.add(oil)
        db.flush()
        for item in oil_inputs:
            item.oil_order_id = oil.id
            db.add(item)
        db.flush()

        oil_sale = models.SalesOrder(
            sales_no="XS20260609001",
            status="Confirmed",
            sale_date=date(2026, 6, 9),
            customer_name="齐齐哈尔油脂客户",
            product_spec="豆油",
            batch_no=inbound.batch_no,
            tons=0.3,
            unit_price=8200,
            payment_status="未收",
            received_amount=0,
            remark="豆油销售示例",
        )
        services.apply_sales_calculations(oil_sale)
        db.add(oil_sale)
        db.flush()

        ret = models.SalesReturn(
            return_no="TH20260610001",
            status="Confirmed",
            return_date=date(2026, 6, 10),
            original_sales_no=sale.sales_no,
            customer_name=sale.customer_name,
            product_spec=sale.product_spec,
            batch_no=sale.batch_no,
            tons=0.5,
            settlement_amount=2925,
            reason="客户退回少量",
            remark="示例退货单",
        )
        db.add(ret)

        db.add(models.Expense(expense_date=date(2026, 6, 7), status="Confirmed", expense_type="包装费", amount=520, related_batch_no=inbound.batch_no, remark="示例包装费用"))
        db.flush()
        services.recompute_inventory(db)
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    reset_and_seed()
    print("示例数据初始化完成。默认账号：admin / admin123，操作员账号：operator / operator123。首次登录请修改密码。")
