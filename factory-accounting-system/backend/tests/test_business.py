from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app import auth, models, services
from backend.app.database import Base, get_db
from backend.app.main import app


engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(autouse=True)
def db_session():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session):
    db_session.add(
        models.User(
            username="admin",
            display_name="老板账号",
            role="owner",
            password_hash=auth.hash_password("changed-password"),
            is_active=True,
        )
    )
    db_session.commit()

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    login = client.post("/api/auth/login", json={"username": "admin", "password": "changed-password"})
    client.headers.update({"Authorization": f"Bearer {login.json()['token']}"})
    yield client
    app.dependency_overrides.clear()


@pytest.fixture()
def unauth_client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def login_as(client, db_session, username: str, role: str):
    db_session.add(
        models.User(
            username=username,
            display_name=username,
            role=role,
            password_hash=auth.hash_password("changed-password"),
            is_active=True,
        )
    )
    db_session.commit()
    login = client.post("/api/auth/login", json={"username": username, "password": "changed-password"})
    return {"Authorization": f"Bearer {login.json()['token']}"}


def test_permission_wall(unauth_client, db_session):
    assert unauth_client.get("/api/inventory").status_code == 401

    operator_headers = login_as(unauth_client, db_session, "operator", "operator")
    assert unauth_client.get("/api/customers", headers=operator_headers).status_code == 403
    assert unauth_client.get("/api/reports/sales-profit", headers=operator_headers).status_code == 403
    assert unauth_client.delete("/api/inbounds/1", headers=operator_headers).status_code == 403

    admin_headers = login_as(unauth_client, db_session, "manager", "admin")
    assert unauth_client.get("/api/customers", headers=admin_headers).status_code == 403


def test_public_website_lead_is_saved_without_login(unauth_client, db_session, monkeypatch):
    monkeypatch.delenv("SMTP_HOST", raising=False)
    response = unauth_client.post(
        "/api/public/leads",
        json={
            "company": "测试食品厂",
            "name": "张经理",
            "contact": "13800000000",
            "product": "四六瓣",
            "quantity": "30吨",
            "destination": "齐齐哈尔讷河市",
            "message": "想了解当日报价和发货周期",
            "source_url": "http://127.0.0.1:8080/",
        },
    )

    assert response.status_code == 200
    row = db_session.query(models.WebsiteLead).one()
    assert row.company == "测试食品厂"
    assert row.contact_name == "张经理"
    assert row.contact_method == "13800000000"
    assert row.product == "四六瓣"
    assert row.quantity == "30吨"
    assert row.email_status == "email_skipped"
    assert unauth_client.get("/api/inventory").status_code == 401


def test_raw_grain_shipment_records_origin_loading_without_inventory(client):
    response = client.post(
        "/api/raw-grain-shipments",
        json={
            "shipment_date": date.today().isoformat(),
            "status": "Confirmed",
            "supplier_name": "货源地供应商",
            "material_name": "大豆",
            "origin": "黑河",
            "vehicle_no": "黑A12345",
            "driver_name": "王师傅",
            "driver_phone": "13800000000",
            "gross_weight": 32,
            "tare_weight": 2,
            "unit_price": 0,
        },
    )

    assert response.status_code == 200
    row = response.json()
    assert row["shipment_no"].startswith("FH")
    assert row["net_weight"] == 30

    inventory = client.get("/api/inventory")
    assert inventory.status_code == 200
    assert inventory.json()["items"] == []

    list_response = client.get("/api/raw-grain-shipments", params={"search": "黑A12345"})
    assert list_response.status_code == 200
    assert list_response.json()["total"] == 1
    assert "shipment_summary" in list_response.json()["items"][0]

    inbound = client.post(
        "/api/inbounds",
        json={
            "raw_shipment_no": row["shipment_no"],
            "inbound_date": date.today().isoformat(),
            "status": "Confirmed",
            "supplier_name": row["supplier_name"],
            "material_name": row["material_name"],
            "gross_weight": 31,
            "tare_weight": 2,
            "net_weight": 29,
            "unit_price": 4000,
            "payment_status": "未付",
            "paid_amount": 0,
        },
    )
    assert inbound.status_code == 200
    inbound_row = inbound.json()

    linked_response = client.get("/api/raw-grain-shipments", params={"search": row["shipment_no"]})
    linked = linked_response.json()["items"][0]
    assert linked["inbound_batch_no"] == inbound_row["batch_no"]
    assert linked["inbound_net_weight"] == 29
    assert linked["weight_difference"] == 1

    trace = client.get("/api/batch-trace", params={"keyword": inbound_row["batch_no"]})
    assert trace.status_code == 200
    assert any(item["source_type"] == "raw_grain_shipment" for item in trace.json()["items"][0]["timeline"])

    alerts = client.get("/api/alerts")
    assert alerts.status_code == 200
    assert any(item["type"] == "发货到厂差异" for item in alerts.json()["items"])


def test_full_business_chain(client):
    inbound = client.post(
        "/api/inbounds",
        json={
            "inbound_date": date.today().isoformat(),
            "status": "Confirmed",
            "supplier_name": "测试供应商",
            "material_name": "大豆",
            "gross_weight": 12,
            "tare_weight": 2,
            "net_weight": 10,
            "unit_price": 4000,
            "freight_fee": 500,
            "loading_fee": 100,
            "other_fee": 50,
            "paid_amount": 10000,
        },
    )
    assert inbound.status_code == 200
    inbound_row = inbound.json()
    assert inbound_row["material_amount"] == 40000
    assert inbound_row["net_weight"] == 10

    processing = client.post(
        "/api/processings",
        json={
            "inbound_batch_no": inbound_row["batch_no"],
            "status": "Confirmed",
            "processing_date": date.today().isoformat(),
            "input_tons": 8,
            "fee_per_ton": 100,
            "output_55": 3,
            "output_46": 2,
            "output_37": 1,
            "output_waste": 1,
        },
    )
    assert processing.status_code == 200
    assert processing.json()["loss_tons"] == 1
    assert processing.json()["loss_rate"] == 0.125

    over_sale = client.post(
        "/api/sales",
        json={
            "sale_date": date.today().isoformat(),
            "customer_name": "测试客户",
            "product_spec": "五五瓣",
            "status": "Confirmed",
            "batch_no": inbound_row["batch_no"],
            "tons": 20,
            "unit_price": 5800,
        },
    )
    assert over_sale.status_code == 400

    sale = client.post(
        "/api/sales",
        json={
            "sale_date": date.today().isoformat(),
            "customer_name": "测试客户",
            "product_spec": "五五瓣",
            "status": "Confirmed",
            "batch_no": inbound_row["batch_no"],
            "tons": 2,
            "unit_price": 5800,
            "freight_fee": 100,
            "other_fee": 50,
            "payment_status": "部分收",
            "received_amount": 6000,
        },
    )
    assert sale.status_code == 200
    assert sale.json()["sales_amount"] == 11600
    assert sale.json()["unreceived_amount"] == 5600

    collect_sale = client.post(
        "/api/sales",
        json={
            "status": "Confirmed",
            "sale_date": date.today().isoformat(),
            "customer_name": "到付客户",
            "product_spec": "四六瓣",
            "batch_no": inbound_row["batch_no"],
            "tons": 1,
            "unit_price": 5600,
            "freight_fee": 500,
            "freight_payment_method": "客户到付",
        },
    )
    assert collect_sale.status_code == 200

    inventory = client.get("/api/inventory").json()["items"]
    product_row = [row for row in inventory if row["product_type"] == "五五瓣"][0]
    assert product_row["current_tons"] == 1

    report = client.get("/api/reports/sales-profit").json()["items"]
    assert report[0]["profit"] > 0
    collect_profit = [row for row in report if row["sales_no"] == collect_sale.json()["sales_no"]][0]
    assert collect_profit["freight_fee"] == 0
    assert collect_profit["freight_recorded_amount"] == 500

    ar_ap = client.get("/api/receivables-payables").json()
    assert ar_ap["receivables"][0]["unreceived_amount"] == 5600


def test_inbound_freight_appears_in_freight_detail_and_costs_only_when_own_pay(client):
    own_pay_inbound = client.post(
        "/api/inbounds",
        json={
            "inbound_date": date.today().isoformat(),
            "status": "Confirmed",
            "supplier_name": "采购运费供应商",
            "material_name": "大豆",
            "net_weight": 10,
            "unit_price": 4000,
            "freight_fee": 500,
            "freight_payment_method": "我方支付",
            "freight_payment_date": date.today().isoformat(),
            "carrier_name": "测试物流",
            "freight_remark": "采购装车到厂运费",
        },
    )
    assert own_pay_inbound.status_code == 200
    own_pay_row = own_pay_inbound.json()

    collect_pay_inbound = client.post(
        "/api/inbounds",
        json={
            "inbound_date": date.today().isoformat(),
            "status": "Confirmed",
            "supplier_name": "到付供应商",
            "material_name": "大豆",
            "net_weight": 10,
            "unit_price": 4000,
            "freight_fee": 500,
            "freight_payment_method": "客户到付",
            "carrier_name": "到付物流",
        },
    )
    assert collect_pay_inbound.status_code == 200
    collect_pay_row = collect_pay_inbound.json()

    freights = client.get("/api/freights").json()["items"]
    own_freight = [row for row in freights if row["sales_no"] == own_pay_row["batch_no"]][0]
    assert own_freight["source"] == "采购入库"
    assert own_freight["customer_name"] == "采购运费供应商"
    assert own_freight["amount"] == 500
    assert own_freight["payment_method"] == "我方支付"
    assert own_freight["profit_effect"] == 500

    collect_freight = [row for row in freights if row["sales_no"] == collect_pay_row["batch_no"]][0]
    assert collect_freight["source"] == "采购入库"
    assert collect_freight["amount"] == 500
    assert collect_freight["profit_effect"] == 0

    inventory = client.get("/api/inventory").json()["items"]
    own_inventory = [row for row in inventory if row["batch_no"] == own_pay_row["batch_no"]][0]
    collect_inventory = [row for row in inventory if row["batch_no"] == collect_pay_row["batch_no"]][0]
    assert own_inventory["average_cost"] == 4050
    assert collect_inventory["average_cost"] == 4000


def test_oil_pressing_return_and_status_flow(client):
    inbound = client.post(
        "/api/inbounds",
        json={
            "status": "Confirmed",
            "inbound_date": date.today().isoformat(),
            "supplier_name": "测试供应商",
            "material_name": "大豆",
            "net_weight": 10,
            "unit_price": 4000,
        },
    ).json()

    client.post(
        "/api/processings",
        json={
            "status": "Confirmed",
            "inbound_batch_no": inbound["batch_no"],
            "processing_date": date.today().isoformat(),
            "input_tons": 8,
            "fee_per_ton": 100,
            "output_55": 3,
            "output_46": 2,
            "output_37": 2,
            "output_waste": 1,
        },
    )

    draft_sale = client.post(
        "/api/sales",
        json={
            "status": "Draft",
            "sale_date": date.today().isoformat(),
            "customer_name": "草稿客户",
            "product_spec": "五五瓣",
            "batch_no": inbound["batch_no"],
            "tons": 1,
            "unit_price": 1,
        },
    )
    assert draft_sale.status_code == 200

    oil = client.post(
        "/api/oil-pressings",
        json={
            "status": "Confirmed",
            "oil_date": date.today().isoformat(),
            "factory_name": "测试炼油厂",
            "fee_per_ton": 100,
            "other_fee": 50,
            "oil_output_tons": 0.4,
            "cake_output_tons": 2.3,
            "inputs": [
                {"batch_no": inbound["batch_no"], "product_type": "三七瓣", "input_tons": 2},
                {"batch_no": inbound["batch_no"], "product_type": "下料", "input_tons": 1},
            ],
        },
    )
    assert oil.status_code == 200
    assert oil.json()["oil_yield_rate"] > 0

    oil_sale = client.post(
        "/api/sales",
        json={
            "status": "Confirmed",
            "sale_date": date.today().isoformat(),
            "customer_name": "油脂客户",
            "product_spec": "豆油",
            "batch_no": inbound["batch_no"],
            "tons": 0.2,
            "unit_price": 8000,
            "quality_deduction": 50,
            "price_adjustment": 100,
            "payment_status": "部分收",
            "received_amount": 500,
        },
    )
    assert oil_sale.status_code == 200
    assert oil_sale.json()["settlement_amount"] == 1650
    assert oil_sale.json()["unreceived_amount"] == 1150

    ret = client.post(
        "/api/sales-returns",
        json={
            "status": "Confirmed",
            "return_date": date.today().isoformat(),
            "original_sales_no": oil_sale.json()["sales_no"],
            "customer_name": "油脂客户",
            "product_spec": "豆油",
            "batch_no": inbound["batch_no"],
            "tons": 0.05,
            "settlement_amount": 400,
            "reason": "测试退货",
        },
    )
    assert ret.status_code == 200

    txs = client.get("/api/inventory-transactions").json()["items"]
    assert any(tx["source_type"] == "oil_pressing" and tx["product_type"] == "豆油" for tx in txs)
    assert any(tx["source_type"] == "sales_return" and tx["direction"] == "IN" for tx in txs)

    trace = client.get(f"/api/batch-trace?keyword={inbound['batch_no']}").json()["items"]
    assert trace and any(item["source_type"] == "sales_return" for item in trace[0]["timeline"])


def test_effective_expenses_reduce_batch_and_summary_profit(client):
    inbound = client.post(
        "/api/inbounds",
        json={
            "status": "Confirmed",
            "inbound_date": "2026-06-01",
            "supplier_name": "费用测试供应商",
            "material_name": "大豆",
            "net_weight": 10,
            "unit_price": 100,
            "payment_status": "未付",
            "paid_amount": 0,
        },
    ).json()

    for status, amount in [("Confirmed", 100), ("Draft", 50), ("Voided", 80)]:
        response = client.post(
            "/api/expenses",
            json={
                "status": status,
                "expense_date": "2026-06-02",
                "expense_type": "包装费",
                "amount": amount,
                "related_batch_no": inbound["batch_no"],
            },
        )
        assert response.status_code == 200

    batch_rows = client.get("/api/reports/batch-profit").json()["items"]
    batch_row = [row for row in batch_rows if row["batch_no"] == inbound["batch_no"]][0]
    assert batch_row["expense_amount"] == 100
    assert batch_row["batch_profit"] == -100

    summary = client.get("/api/reports/profit-summary").json()
    assert summary["expense_amount"] == 100
    assert summary["expected_total_profit"] == 900


def test_unlinked_expense_reduces_month_and_full_chain_without_batch(client):
    inbound = client.post(
        "/api/inbounds",
        json={
            "status": "Confirmed",
            "inbound_date": "2026-06-01",
            "supplier_name": "未关联费用供应商",
            "material_name": "大豆",
            "net_weight": 10,
            "unit_price": 100,
            "payment_status": "未付",
            "paid_amount": 0,
        },
    ).json()
    expense = client.post(
        "/api/expenses",
        json={
            "status": "Approved",
            "expense_date": "2026-06-03",
            "expense_type": "人工费",
            "amount": 75,
            "related_batch_no": "",
        },
    )
    assert expense.status_code == 200

    batch_row = [row for row in client.get("/api/reports/batch-profit").json()["items"] if row["batch_no"] == inbound["batch_no"]][0]
    assert batch_row["batch_profit"] == 0

    full_chain = client.get("/api/reports/full-chain-profit").json()["items"]
    unlinked = [row for row in full_chain if row["batch_no"] == "未关联费用"][0]
    assert unlinked["batch_profit"] == -75

    monthly = client.get("/api/reports/monthly-profit").json()["items"]
    june = [row for row in monthly if row["month"] == "2026-06"][0]
    assert june["profit"] == -75


def test_inbound_payment_status_drives_payables(client):
    unpaid = client.post(
        "/api/inbounds",
        json={
            "status": "Confirmed",
            "inbound_date": "2026-06-04",
            "supplier_name": "payable supplier",
            "material_name": "soy",
            "net_weight": 10,
            "unit_price": 100,
            "freight_fee": 20,
            "loading_fee": 5,
            "other_fee": 1,
            "payment_status": "未付",
            "paid_amount": 9999,
        },
    )
    assert unpaid.status_code == 200
    assert unpaid.json()["paid_amount"] == 0

    paid = client.post(
        "/api/inbounds",
        json={
            "status": "Confirmed",
            "inbound_date": "2026-06-05",
            "supplier_name": "paid supplier",
            "material_name": "soy",
            "net_weight": 10,
            "unit_price": 100,
            "freight_fee": 20,
            "loading_fee": 5,
            "other_fee": 1,
            "payment_status": "已付",
            "paid_amount": 0,
        },
    )
    assert paid.status_code == 200
    assert paid.json()["paid_amount"] == 1026

    partial = client.post(
        "/api/inbounds",
        json={
            "status": "Confirmed",
            "inbound_date": "2026-06-06",
            "supplier_name": "partial supplier",
            "material_name": "soy",
            "net_weight": 10,
            "unit_price": 100,
            "payment_status": "部分已付",
            "paid_amount": 300,
        },
    )
    assert partial.status_code == 200

    payables = client.get("/api/receivables-payables").json()["payables"]
    by_supplier = {row["supplier_name"]: row for row in payables}
    assert by_supplier["payable supplier"]["unpaid_amount"] == 1026
    assert by_supplier["paid supplier"]["unpaid_amount"] == 0
    assert by_supplier["partial supplier"]["unpaid_amount"] == 700


def test_draft_documents_do_not_affect_inventory_or_alerts(client):
    draft = client.post(
        "/api/inbounds",
        json={
            "status": "Draft",
            "inbound_date": "2026-06-07",
            "supplier_name": "draft supplier",
            "material_name": "soy",
            "net_weight": 99,
            "unit_price": 100,
            "payment_status": "未付",
            "paid_amount": 0,
        },
    )
    assert draft.status_code == 200

    inventory = client.get("/api/inventory").json()["items"]
    assert not any(row["batch_no"] == draft.json()["batch_no"] for row in inventory)

    payables = client.get("/api/receivables-payables").json()["payables"]
    assert not any(row["supplier_name"] == "draft supplier" for row in payables)

    alerts = client.get("/api/alerts").json()["items"]
    assert not any("draft supplier" in row["message"] for row in alerts)


def test_sales_source_link_and_option_endpoints(client):
    inbound = client.post(
        "/api/inbounds",
        json={
            "status": "Confirmed",
            "inbound_date": date.today().isoformat(),
            "supplier_name": "下拉测试供应商",
            "material_name": "大豆",
            "net_weight": 10,
            "unit_price": 100,
            "payment_status": "未付",
            "paid_amount": 0,
        },
    ).json()
    draft_inbound = client.post(
        "/api/inbounds",
        json={
            "status": "Draft",
            "inbound_date": date.today().isoformat(),
            "supplier_name": "草稿供应商",
            "material_name": "大豆",
            "net_weight": 5,
            "unit_price": 100,
            "payment_status": "未付",
            "paid_amount": 0,
        },
    ).json()

    processing = client.post(
        "/api/processings",
        json={
            "status": "Confirmed",
            "inbound_batch_no": inbound["batch_no"],
            "processing_date": date.today().isoformat(),
            "input_tons": 8,
            "fee_per_ton": 10,
            "output_55": 3,
            "output_46": 2,
            "output_37": 1,
            "output_waste": 1,
        },
    ).json()

    inbound_options = client.get("/api/options/inbound-batches").json()["items"]
    assert any(option["batch_no"] == inbound["batch_no"] for option in inbound_options)
    assert not any(option["batch_no"] == draft_inbound["batch_no"] for option in inbound_options)

    source_options = client.get("/api/options/sales-sources").json()["items"]
    source = [
        option
        for option in source_options
        if option["processing_no"] == processing["processing_no"] and option["product_spec"] == services.PRODUCT_55
    ][0]

    sale = client.post(
        "/api/sales",
        json={
            "status": "Confirmed",
            "sale_date": date.today().isoformat(),
            "customer_name": "下拉销售客户",
            "processing_no": source["processing_no"],
            "product_spec": source["product_spec"],
            "batch_no": source["batch_no"],
            "tons": 1,
            "unit_price": 200,
            "payment_status": "部分收",
            "received_amount": 100,
        },
    )
    assert sale.status_code == 200
    assert sale.json()["processing_no"] == processing["processing_no"]

    over_sale = client.post(
        "/api/sales",
        json={
            "status": "Confirmed",
            "sale_date": date.today().isoformat(),
            "customer_name": "超卖客户",
            "processing_no": source["processing_no"],
            "product_spec": source["product_spec"],
            "batch_no": source["batch_no"],
            "tons": 99,
            "unit_price": 200,
            "payment_status": "未收",
            "received_amount": 0,
        },
    )
    assert over_sale.status_code == 400
