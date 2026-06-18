import shutil
import os
import smtplib
import zipfile
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path
from uuid import uuid4

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.orm import Session

from . import auth, models, schemas, services
from .database import ROOT_DIR, UPLOAD_DIR, SessionLocal, get_db, init_db

init_db()
with SessionLocal() as startup_db:
    auth.ensure_default_admin(startup_db)

app = FastAPI(title="大豆加工贸易进销存与利润核算系统 V2.0", debug=False)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080,http://127.0.0.1:8080,http://localhost:8081,http://127.0.0.1:8081",
        ).split(",")
        if origin.strip()
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


PUBLIC_API_PATHS = {"/api/health", "/api/time", "/api/auth/login", "/api/auth/logout", "/api/auth/me", "/api/public/leads"}
BUSINESS_TIMEZONE_NAME = "Asia/Shanghai"
BUSINESS_TIMEZONE = timezone(timedelta(hours=8), BUSINESS_TIMEZONE_NAME)
APP_VERSION = "2026.06.14-timefix"


@app.middleware("http")
async def require_login_middleware(request: Request, call_next):
    if request.url.path.startswith("/api/") and request.url.path not in PUBLIC_API_PATHS:
        override = request.app.dependency_overrides.get(get_db)
        if override:
            db_gen = override()
            try:
                db = next(db_gen)
                request.state.user = auth.authenticate_request(request, db)
            except HTTPException as exc:
                return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
            finally:
                try:
                    next(db_gen)
                except StopIteration:
                    pass
        else:
            with SessionLocal() as db:
                try:
                    request.state.user = auth.authenticate_request(request, db)
                except HTTPException as exc:
                    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
    return await call_next(request)


def _user(request: Request) -> models.User:
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(status_code=401, detail="请先登录")
    return user


def _role(request: Request) -> str:
    return auth.normalize_role(_user(request).role)


def _ip(request: Request) -> str:
    return request.client.host if request.client else ""


def _require_owner(request: Request) -> models.User:
    user = _user(request)
    auth.ensure_owner(user)
    return user


def _require_admin_or_owner(request: Request) -> models.User:
    user = _user(request)
    auth.ensure_admin_or_owner(user)
    return user


def _require_auditor(request: Request) -> models.User:
    user = _user(request)
    if not auth.can_audit(user):
        raise HTTPException(status_code=403, detail="权限不足")
    return user


def _require_delete(request: Request) -> models.User:
    user = _user(request)
    if not auth.can_delete(user):
        raise HTTPException(status_code=403, detail="权限不足")
    return user


def _ensure_operator_owns(request: Request, item) -> None:
    if _role(request) == auth.ROLE_OPERATOR and getattr(item, "created_by", "") != _user(request).username:
        raise HTTPException(status_code=403, detail="只能访问自己录入的数据")


def _ensure_can_update_business(request: Request, item) -> None:
    _ensure_operator_owns(request, item)
    if _role(request) == auth.ROLE_OPERATOR and services.normalize_status(getattr(item, "status", "Draft")) != "Draft":
        raise HTTPException(status_code=403, detail="操作员只能修改自己的草稿单据")


def _stamp_created_by(item, user: models.User) -> None:
    if hasattr(item, "created_by") and not getattr(item, "created_by", ""):
        item.created_by = user.username


def _commit_with_inventory(db: Session) -> None:
    with services.INVENTORY_RECOMPUTE_LOCK:
        try:
            services.recompute_inventory(db)
            db.commit()
        except HTTPException:
            db.rollback()
            raise
        except Exception as exc:
            db.rollback()
            raise HTTPException(status_code=400, detail=str(exc)) from exc


def _refresh_inventory(db: Session) -> None:
    with services.INVENTORY_RECOMPUTE_LOCK:
        try:
            services.recompute_inventory(db)
            db.commit()
        except HTTPException:
            db.rollback()
            raise
        except Exception as exc:
            db.rollback()
            raise HTTPException(status_code=400, detail=str(exc)) from exc


def _not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="记录不存在")


def _set_status(request: Request, db: Session, item, table_name: str, status: str, document_no: str = "", reason: str = ""):
    _require_auditor(request)
    if not item or item.is_deleted:
        raise _not_found()
    status = services.normalize_status(status)
    current = services.normalize_status(item.status)
    if status not in services.VALID_STATUSES:
        raise HTTPException(status_code=400, detail="不支持的单据状态")
    if current == "Approved" and status not in {"Confirmed", "Voided"}:
        raise HTTPException(status_code=400, detail="已审核单据只能反审核为已确认或作废")
    before = services.model_dict(item)
    item.status = status
    db.flush()
    services.add_audit(
        db,
        table_name,
        item.id,
        "status",
        before,
        services.model_dict(item),
        operation_type="状态变更",
        document_no=document_no,
        username=_user(request).username,
        ip_address=_ip(request),
        reason=reason,
    )
    _commit_with_inventory(db)
    return services.model_dict(item)


@app.get("/api/health")
def health():
    return {"status": "ok", "version": APP_VERSION}


@app.get("/api/time")
def server_time():
    now = datetime.now(BUSINESS_TIMEZONE)
    return {
        "now": now.isoformat(),
        "date": now.date().isoformat(),
        "month": now.strftime("%Y-%m"),
        "timezone": BUSINESS_TIMEZONE_NAME,
    }


def _clean_text(value: str | None, max_length: int) -> str:
    return (value or "").strip()[:max_length]


def _send_lead_email(lead: models.WebsiteLead) -> tuple[str, str]:
    smtp_host = os.getenv("SMTP_HOST", "").strip()
    smtp_port = int(os.getenv("SMTP_PORT", "465"))
    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_password = os.getenv("SMTP_PASSWORD", "").strip()
    notify_to = os.getenv("LEAD_NOTIFY_TO", "").strip()
    smtp_from = os.getenv("SMTP_FROM", smtp_user).strip()

    if not all([smtp_host, smtp_port, smtp_user, smtp_password, notify_to, smtp_from]):
        return "email_skipped", "SMTP not configured"

    subject_parts = [lead.product, lead.quantity, lead.destination or ""]
    subject = " / ".join(part for part in subject_parts if part)
    message = EmailMessage()
    message["Subject"] = f"【官网采购询盘】{subject}"
    message["From"] = smtp_from
    message["To"] = notify_to
    message.set_content(
        "\n".join(
            [
                "官网收到新的采购询盘，请尽快跟进。",
                "",
                f"公司名称：{lead.company or '未填写'}",
                f"联系人：{lead.contact_name}",
                f"手机/微信：{lead.contact_method}",
                f"采购品类：{lead.product}",
                f"采购数量：{lead.quantity}",
                f"到货地区：{lead.destination or '未填写'}",
                f"补充说明：{lead.message or '未填写'}",
                f"来源页面：{lead.source_url or '未记录'}",
                f"提交 IP：{lead.ip_address or '未记录'}",
                f"提交时间：{lead.created_at.strftime('%Y-%m-%d %H:%M:%S')}",
            ]
        )
    )

    try:
        if smtp_port == 465:
            with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=12) as smtp:
                smtp.login(smtp_user, smtp_password)
                smtp.send_message(message)
        else:
            with smtplib.SMTP(smtp_host, smtp_port, timeout=12) as smtp:
                if os.getenv("SMTP_USE_TLS", "true").lower() not in {"0", "false", "no"}:
                    smtp.starttls()
                smtp.login(smtp_user, smtp_password)
                smtp.send_message(message)
    except Exception as exc:
        return "email_failed", str(exc)[:1000]

    return "email_sent", ""


@app.post("/api/public/leads")
def create_website_lead(payload: schemas.WebsiteLeadIn, request: Request, db: Session = Depends(get_db)):
    contact_name = _clean_text(payload.name, 80)
    contact_method = _clean_text(payload.contact, 80)
    product = _clean_text(payload.product, 80)
    quantity = _clean_text(payload.quantity, 80)
    if not all([contact_name, contact_method, product, quantity]):
        raise HTTPException(status_code=400, detail="请填写联系人、手机/微信、采购品类和采购数量")

    item = models.WebsiteLead(
        company=_clean_text(payload.company, 120),
        contact_name=contact_name,
        contact_method=contact_method,
        product=product,
        quantity=quantity,
        destination=_clean_text(payload.destination, 120),
        message=_clean_text(payload.message, 1000),
        source_url=_clean_text(payload.source_url or request.headers.get("referer"), 255),
        ip_address=_ip(request),
        email_status="pending",
    )
    db.add(item)
    db.flush()
    item.email_status, item.email_error = _send_lead_email(item)
    db.commit()
    return {"ok": True, "id": item.id, "email_status": item.email_status}


@app.post("/api/auth/login")
def login(payload: schemas.LoginIn, response: Response, db: Session = Depends(get_db)):
    user = db.query(models.User).filter_by(username=payload.username, is_deleted=False).first()
    if not user or not user.is_active or not auth.verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="账号或密码错误")
    token = auth.create_token(user)
    response.set_cookie("soy_session", token, httponly=True, samesite="lax")
    return {"token": token, "user": auth.user_public(user)}


@app.post("/api/auth/logout")
def logout(response: Response):
    response.delete_cookie("soy_session")
    return {"ok": True}


@app.get("/api/auth/me")
def me(request: Request, token: str | None = Query(default=None), db: Session = Depends(get_db)):
    token = token or auth.extract_token(request)
    if not token:
        return {"user": None}
    payload = auth.decode_token(token)
    user = db.get(models.User, int(payload["sub"]))
    return {"user": auth.user_public(user) if user else None}


@app.post("/api/auth/change-password")
def change_password(payload: schemas.ChangePasswordIn, request: Request, db: Session = Depends(get_db)):
    user = db.get(models.User, _user(request).id)
    if not user or not auth.verify_password(payload.old_password, user.password_hash):
        raise HTTPException(status_code=400, detail="旧密码不正确")
    if len(payload.new_password) < 8:
        raise HTTPException(status_code=400, detail="新密码至少 8 位")
    user.password_hash = auth.hash_password(payload.new_password)
    user.must_change_password = False
    db.commit()
    return {"user": auth.user_public(user)}


@app.get("/api/users")
def list_users(request: Request, db: Session = Depends(get_db)):
    _require_owner(request)
    return {"items": [auth.user_public(user) for user in db.query(models.User).filter_by(is_deleted=False).order_by(models.User.id).all()]}


@app.post("/api/users")
def create_user(payload: schemas.UserIn, request: Request, db: Session = Depends(get_db)):
    user = _require_owner(request)
    item = models.User(
        username=payload.username,
        display_name=payload.display_name or payload.username,
        role=auth.normalize_role(payload.role),
        password_hash=auth.hash_password(payload.password or "123456"),
        is_active=payload.is_active,
        must_change_password=True,
        created_by=user.username,
    )
    db.add(item)
    db.flush()
    services.add_audit(db, "users", item.id, "create", None, auth.user_public(item), document_type="users", document_no=item.username, username=user.username, ip_address=_ip(request))
    db.commit()
    return auth.user_public(item)


@app.put("/api/users/{item_id}")
def update_user(item_id: int, payload: schemas.UserIn, request: Request, db: Session = Depends(get_db)):
    user = _require_owner(request)
    item = db.get(models.User, item_id)
    if not item or item.is_deleted:
        raise _not_found()
    before = auth.user_public(item)
    new_role = auth.normalize_role(payload.role)
    if item.role == auth.ROLE_OWNER and new_role != auth.ROLE_OWNER:
        owner_count = db.query(models.User).filter_by(role=auth.ROLE_OWNER, is_deleted=False, is_active=True).count()
        if owner_count <= 1:
            raise HTTPException(status_code=400, detail="不能移除最后一个 Owner")
    item.username = payload.username
    item.display_name = payload.display_name or payload.username
    item.role = new_role
    item.is_active = payload.is_active
    if payload.password:
        item.password_hash = auth.hash_password(payload.password)
        item.must_change_password = True
    db.flush()
    services.add_audit(db, "users", item.id, "update", before, auth.user_public(item), document_type="users", document_no=item.username, username=user.username, ip_address=_ip(request))
    db.commit()
    return auth.user_public(item)


@app.delete("/api/users/{item_id}")
def delete_user(item_id: int, request: Request, db: Session = Depends(get_db)):
    user = _require_owner(request)
    item = db.get(models.User, item_id)
    if not item or item.is_deleted:
        raise _not_found()
    if item.id == user.id:
        raise HTTPException(status_code=400, detail="不能删除当前登录账号")
    if item.role == auth.ROLE_OWNER:
        owner_count = db.query(models.User).filter_by(role=auth.ROLE_OWNER, is_deleted=False, is_active=True).count()
        if owner_count <= 1:
            raise HTTPException(status_code=400, detail="不能删除最后一个 Owner")
    before = auth.user_public(item)
    item.is_deleted = True
    item.is_active = False
    db.flush()
    services.add_audit(db, "users", item.id, "delete", before, auth.user_public(item), document_type="users", document_no=item.username, username=user.username, ip_address=_ip(request))
    db.commit()
    return {"ok": True}


def _crud_list(db: Session, model, search: str | None, fields: list[str], user: models.User | None = None):
    rows = services.list_query(db, model, search, fields)
    if user and auth.normalize_role(user.role) == auth.ROLE_OPERATOR:
        rows["items"] = [row for row in rows["items"] if row.get("created_by") == user.username]
        rows["total"] = len(rows["items"])
    return rows


@app.get("/api/customers")
def list_customers(request: Request, search: str | None = None, db: Session = Depends(get_db)):
    _require_owner(request)
    return _crud_list(db, models.Customer, search, ["name", "phone", "contact"])


@app.post("/api/customers")
def create_customer(payload: schemas.CustomerIn, request: Request, db: Session = Depends(get_db)):
    user = _require_owner(request)
    item = models.Customer(**payload.model_dump())
    _stamp_created_by(item, user)
    db.add(item)
    db.flush()
    services.add_audit(db, "customers", item.id, "create", None, services.model_dict(item), username=user.username, ip_address=_ip(request))
    db.commit()
    return services.model_dict(item)


@app.put("/api/customers/{item_id}")
def update_customer(item_id: int, payload: schemas.CustomerIn, request: Request, db: Session = Depends(get_db)):
    user = _require_owner(request)
    item = db.get(models.Customer, item_id)
    if not item or item.is_deleted:
        raise _not_found()
    before = services.model_dict(item)
    for key, value in payload.model_dump().items():
        setattr(item, key, value)
    db.flush()
    services.add_audit(db, "customers", item.id, "update", before, services.model_dict(item), username=user.username, ip_address=_ip(request))
    db.commit()
    return services.model_dict(item)


@app.delete("/api/customers/{item_id}")
def delete_customer(item_id: int, request: Request, db: Session = Depends(get_db)):
    user = _require_owner(request)
    item = db.get(models.Customer, item_id)
    if not item or item.is_deleted:
        raise _not_found()
    before = services.model_dict(item)
    item.is_deleted = True
    db.flush()
    services.add_audit(db, "customers", item.id, "delete", before, services.model_dict(item), username=user.username, ip_address=_ip(request))
    db.commit()
    return {"ok": True}


@app.get("/api/suppliers")
def list_suppliers(request: Request, search: str | None = None, db: Session = Depends(get_db)):
    _require_owner(request)
    return _crud_list(db, models.Supplier, search, ["name", "phone", "contact"])


@app.post("/api/suppliers")
def create_supplier(payload: schemas.SupplierIn, request: Request, db: Session = Depends(get_db)):
    user = _require_owner(request)
    item = models.Supplier(**payload.model_dump())
    _stamp_created_by(item, user)
    db.add(item)
    db.flush()
    services.add_audit(db, "suppliers", item.id, "create", None, services.model_dict(item), username=user.username, ip_address=_ip(request))
    db.commit()
    return services.model_dict(item)


@app.put("/api/suppliers/{item_id}")
def update_supplier(item_id: int, payload: schemas.SupplierIn, request: Request, db: Session = Depends(get_db)):
    user = _require_owner(request)
    item = db.get(models.Supplier, item_id)
    if not item or item.is_deleted:
        raise _not_found()
    before = services.model_dict(item)
    for key, value in payload.model_dump().items():
        setattr(item, key, value)
    db.flush()
    services.add_audit(db, "suppliers", item.id, "update", before, services.model_dict(item), username=user.username, ip_address=_ip(request))
    db.commit()
    return services.model_dict(item)


@app.delete("/api/suppliers/{item_id}")
def delete_supplier(item_id: int, request: Request, db: Session = Depends(get_db)):
    user = _require_owner(request)
    item = db.get(models.Supplier, item_id)
    if not item or item.is_deleted:
        raise _not_found()
    before = services.model_dict(item)
    item.is_deleted = True
    db.flush()
    services.add_audit(db, "suppliers", item.id, "delete", before, services.model_dict(item), username=user.username, ip_address=_ip(request))
    db.commit()
    return {"ok": True}


@app.get("/api/inbounds")
def list_inbounds(request: Request, search: str | None = None, db: Session = Depends(get_db)):
    return _crud_list(db, models.InboundOrder, search, ["batch_no", "supplier_name", "material_name", "origin"], _user(request))


@app.post("/api/inbounds")
def create_inbound(payload: schemas.InboundIn, request: Request, db: Session = Depends(get_db)):
    user = _user(request)
    item = models.InboundOrder(**payload.model_dump())
    item.status = services.normalize_status(item.status)
    _stamp_created_by(item, user)
    item.batch_no = services.generate_no(db, models.InboundOrder, "batch_no", "RK", item.inbound_date)
    services.apply_inbound_calculations(item)
    db.add(item)
    db.flush()
    services.sync_raw_shipment_from_inbound(db, item)
    services.add_audit(db, "inbound_orders", item.id, "create", None, services.model_dict(item), document_no=item.batch_no, username=user.username, ip_address=_ip(request))
    _commit_with_inventory(db)
    return services.model_dict(item)


@app.put("/api/inbounds/{item_id}")
def update_inbound(item_id: int, payload: schemas.InboundIn, request: Request, db: Session = Depends(get_db)):
    user = _user(request)
    item = db.get(models.InboundOrder, item_id)
    if not item or item.is_deleted:
        raise _not_found()
    _ensure_can_update_business(request, item)
    if services.normalize_status(item.status) == "Approved":
        raise HTTPException(status_code=400, detail="已审核单据不能直接修改，请先反审核")
    before = services.model_dict(item)
    for key, value in payload.model_dump().items():
        setattr(item, key, value)
    item.status = services.normalize_status(item.status)
    services.apply_inbound_calculations(item)
    db.flush()
    services.sync_raw_shipment_from_inbound(db, item)
    services.add_audit(db, "inbound_orders", item.id, "update", before, services.model_dict(item), document_no=item.batch_no, username=user.username, ip_address=_ip(request))
    _commit_with_inventory(db)
    return services.model_dict(item)


@app.delete("/api/inbounds/{item_id}")
def delete_inbound(item_id: int, request: Request, db: Session = Depends(get_db)):
    user = _require_delete(request)
    item = db.get(models.InboundOrder, item_id)
    if not item or item.is_deleted:
        raise _not_found()
    if services.normalize_status(item.status) == "Approved":
        raise HTTPException(status_code=400, detail="已审核单据不能删除，只能反审核或作废")
    before = services.model_dict(item)
    item.is_deleted = True
    db.flush()
    services.add_audit(db, "inbound_orders", item.id, "delete", before, services.model_dict(item), document_no=item.batch_no, username=user.username, ip_address=_ip(request))
    _commit_with_inventory(db)
    return {"ok": True}


@app.put("/api/inbounds/{item_id}/status")
def set_inbound_status(item_id: int, payload: schemas.StatusIn, request: Request, db: Session = Depends(get_db)):
    item = db.get(models.InboundOrder, item_id)
    return _set_status(request, db, item, "inbound_orders", payload.status, item.batch_no if item else "", payload.reason or "")


@app.get("/api/raw-grain-shipments")
def list_raw_grain_shipments(request: Request, search: str | None = None, db: Session = Depends(get_db)):
    result = _crud_list(db, models.RawGrainShipment, search, ["shipment_no", "supplier_name", "material_name", "origin", "vehicle_no", "driver_name", "inbound_batch_no"], _user(request))
    for row in result["items"]:
        row["shipment_summary"] = (
            f"发货单 {row.get('shipment_no') or ''}｜车号 {row.get('vehicle_no') or ''}｜"
            f"装车净重 {services.round4(row.get('net_weight') or 0)} 吨｜到厂净重 {services.round4(row.get('inbound_net_weight') or 0)} 吨｜"
            f"差异 {services.round4(row.get('weight_difference') or 0)} 吨"
        )
    return result


@app.post("/api/raw-grain-shipments")
def create_raw_grain_shipment(payload: schemas.RawGrainShipmentIn, request: Request, db: Session = Depends(get_db)):
    user = _user(request)
    item = models.RawGrainShipment(**payload.model_dump())
    item.status = services.normalize_status(item.status)
    _stamp_created_by(item, user)
    item.shipment_no = services.generate_no(db, models.RawGrainShipment, "shipment_no", "FH", item.shipment_date)
    services.apply_raw_grain_shipment_calculations(item)
    db.add(item)
    db.flush()
    services.add_audit(db, "raw_grain_shipments", item.id, "create", None, services.model_dict(item), document_no=item.shipment_no, username=user.username, ip_address=_ip(request))
    db.commit()
    return services.model_dict(item)


@app.put("/api/raw-grain-shipments/{item_id}")
def update_raw_grain_shipment(item_id: int, payload: schemas.RawGrainShipmentIn, request: Request, db: Session = Depends(get_db)):
    user = _user(request)
    item = db.get(models.RawGrainShipment, item_id)
    if not item or item.is_deleted:
        raise _not_found()
    _ensure_can_update_business(request, item)
    if services.normalize_status(item.status) == "Approved":
        raise HTTPException(status_code=400, detail="已审核单据不能直接修改，请先反审核")
    before = services.model_dict(item)
    for key, value in payload.model_dump().items():
        setattr(item, key, value)
    item.status = services.normalize_status(item.status)
    services.apply_raw_grain_shipment_calculations(item)
    db.flush()
    services.add_audit(db, "raw_grain_shipments", item.id, "update", before, services.model_dict(item), document_no=item.shipment_no, username=user.username, ip_address=_ip(request))
    db.commit()
    return services.model_dict(item)


@app.delete("/api/raw-grain-shipments/{item_id}")
def delete_raw_grain_shipment(item_id: int, request: Request, db: Session = Depends(get_db)):
    user = _require_delete(request)
    item = db.get(models.RawGrainShipment, item_id)
    if not item or item.is_deleted:
        raise _not_found()
    if services.normalize_status(item.status) == "Approved":
        raise HTTPException(status_code=400, detail="已审核单据不能删除，只能反审核或作废")
    before = services.model_dict(item)
    item.is_deleted = True
    db.flush()
    services.add_audit(db, "raw_grain_shipments", item.id, "delete", before, services.model_dict(item), document_no=item.shipment_no, username=user.username, ip_address=_ip(request))
    db.commit()
    return {"ok": True}


@app.put("/api/raw-grain-shipments/{item_id}/status")
def set_raw_grain_shipment_status(item_id: int, payload: schemas.StatusIn, request: Request, db: Session = Depends(get_db)):
    item = db.get(models.RawGrainShipment, item_id)
    return _set_status(request, db, item, "raw_grain_shipments", payload.status, item.shipment_no if item else "", payload.reason or "")


@app.get("/api/processings")
def list_processings(request: Request, search: str | None = None, db: Session = Depends(get_db)):
    return _crud_list(db, models.ProcessingOrder, search, ["processing_no", "inbound_batch_no"], _user(request))


@app.post("/api/processings")
def create_processing(payload: schemas.ProcessingIn, request: Request, db: Session = Depends(get_db)):
    user = _user(request)
    item = models.ProcessingOrder(**payload.model_dump())
    item.status = services.normalize_status(item.status)
    _stamp_created_by(item, user)
    item.processing_no = services.generate_no(db, models.ProcessingOrder, "processing_no", "JG", item.processing_date)
    services.apply_processing_calculations(item)
    db.add(item)
    db.flush()
    services.add_audit(db, "processing_orders", item.id, "create", None, services.model_dict(item), document_no=item.processing_no, username=user.username, ip_address=_ip(request))
    _commit_with_inventory(db)
    return services.model_dict(item)


@app.put("/api/processings/{item_id}")
def update_processing(item_id: int, payload: schemas.ProcessingIn, request: Request, db: Session = Depends(get_db)):
    user = _user(request)
    item = db.get(models.ProcessingOrder, item_id)
    if not item or item.is_deleted:
        raise _not_found()
    _ensure_can_update_business(request, item)
    if services.normalize_status(item.status) == "Approved":
        raise HTTPException(status_code=400, detail="已审核单据不能直接修改，请先反审核")
    before = services.model_dict(item)
    for key, value in payload.model_dump().items():
        setattr(item, key, value)
    item.status = services.normalize_status(item.status)
    services.apply_processing_calculations(item)
    db.flush()
    services.add_audit(db, "processing_orders", item.id, "update", before, services.model_dict(item), document_no=item.processing_no, username=user.username, ip_address=_ip(request))
    _commit_with_inventory(db)
    return services.model_dict(item)


@app.delete("/api/processings/{item_id}")
def delete_processing(item_id: int, request: Request, db: Session = Depends(get_db)):
    user = _require_delete(request)
    item = db.get(models.ProcessingOrder, item_id)
    if not item or item.is_deleted:
        raise _not_found()
    if services.normalize_status(item.status) == "Approved":
        raise HTTPException(status_code=400, detail="已审核单据不能删除，只能反审核或作废")
    before = services.model_dict(item)
    item.is_deleted = True
    db.flush()
    services.add_audit(db, "processing_orders", item.id, "delete", before, services.model_dict(item), document_no=item.processing_no, username=user.username, ip_address=_ip(request))
    _commit_with_inventory(db)
    return {"ok": True}


@app.put("/api/processings/{item_id}/status")
def set_processing_status(item_id: int, payload: schemas.StatusIn, request: Request, db: Session = Depends(get_db)):
    item = db.get(models.ProcessingOrder, item_id)
    return _set_status(request, db, item, "processing_orders", payload.status, item.processing_no if item else "", payload.reason or "")


@app.get("/api/oil-pressings")
def list_oil_pressings(request: Request, search: str | None = None, db: Session = Depends(get_db)):
    rows = services.oil_pressing_rows(db, search)
    user = _user(request)
    if auth.normalize_role(user.role) == auth.ROLE_OPERATOR:
        rows["items"] = [row for row in rows["items"] if row.get("created_by") == user.username]
        rows["total"] = len(rows["items"])
    return rows


@app.post("/api/oil-pressings")
def create_oil_pressing(payload: schemas.OilPressingIn, request: Request, db: Session = Depends(get_db)):
    user = _user(request)
    item = models.OilPressingOrder(**payload.model_dump(exclude={"inputs"}))
    item.status = services.normalize_status(item.status)
    _stamp_created_by(item, user)
    item.oil_no = services.generate_no(db, models.OilPressingOrder, "oil_no", "ZY", item.oil_date)
    inputs = [models.OilPressingInput(batch_no=i.batch_no, product_type=i.product_type, input_tons=i.input_tons) for i in payload.inputs]
    services.apply_oil_calculations(item, inputs)
    db.add(item)
    db.flush()
    for input_item in inputs:
        input_item.oil_order_id = item.id
        db.add(input_item)
    db.flush()
    services.add_audit(db, "oil_pressing_orders", item.id, "create", None, services.model_dict(item), document_no=item.oil_no, username=user.username, ip_address=_ip(request))
    _commit_with_inventory(db)
    return services.model_dict(item)


@app.put("/api/oil-pressings/{item_id}")
def update_oil_pressing(item_id: int, payload: schemas.OilPressingIn, request: Request, db: Session = Depends(get_db)):
    user = _user(request)
    item = db.get(models.OilPressingOrder, item_id)
    if not item or item.is_deleted:
        raise _not_found()
    _ensure_can_update_business(request, item)
    if services.normalize_status(item.status) == "Approved":
        raise HTTPException(status_code=400, detail="已审核单据不能直接修改，请先反审核")
    before = services.model_dict(item)
    for key, value in payload.model_dump(exclude={"inputs"}).items():
        setattr(item, key, value)
    item.status = services.normalize_status(item.status)
    db.query(models.OilPressingInput).filter_by(oil_order_id=item.id).delete()
    inputs = [models.OilPressingInput(oil_order_id=item.id, batch_no=i.batch_no, product_type=i.product_type, input_tons=i.input_tons) for i in payload.inputs]
    services.apply_oil_calculations(item, inputs)
    for input_item in inputs:
        db.add(input_item)
    db.flush()
    services.add_audit(db, "oil_pressing_orders", item.id, "update", before, services.model_dict(item), document_no=item.oil_no, username=user.username, ip_address=_ip(request))
    _commit_with_inventory(db)
    return services.model_dict(item)


@app.delete("/api/oil-pressings/{item_id}")
def delete_oil_pressing(item_id: int, request: Request, db: Session = Depends(get_db)):
    user = _require_delete(request)
    item = db.get(models.OilPressingOrder, item_id)
    if not item or item.is_deleted:
        raise _not_found()
    if services.normalize_status(item.status) == "Approved":
        raise HTTPException(status_code=400, detail="已审核单据不能删除，只能反审核或作废")
    before = services.model_dict(item)
    item.is_deleted = True
    db.flush()
    services.add_audit(db, "oil_pressing_orders", item.id, "delete", before, services.model_dict(item), document_no=item.oil_no, username=user.username, ip_address=_ip(request))
    _commit_with_inventory(db)
    return {"ok": True}


@app.put("/api/oil-pressings/{item_id}/status")
def set_oil_status(item_id: int, payload: schemas.StatusIn, request: Request, db: Session = Depends(get_db)):
    item = db.get(models.OilPressingOrder, item_id)
    return _set_status(request, db, item, "oil_pressing_orders", payload.status, item.oil_no if item else "", payload.reason or "")


@app.get("/api/sales")
def list_sales(request: Request, search: str | None = None, db: Session = Depends(get_db)):
    return _crud_list(db, models.SalesOrder, search, ["sales_no", "customer_name", "product_spec", "batch_no", "processing_no"], _user(request))


@app.post("/api/sales")
def create_sale(payload: schemas.SalesIn, request: Request, db: Session = Depends(get_db)):
    user = _user(request)
    item = models.SalesOrder(**payload.model_dump())
    item.status = services.normalize_status(item.status)
    _stamp_created_by(item, user)
    item.sales_no = services.generate_no(db, models.SalesOrder, "sales_no", "XS", item.sale_date)
    services.apply_sales_calculations(item)
    db.add(item)
    db.flush()
    services.add_audit(db, "sales_orders", item.id, "create", None, services.model_dict(item), document_no=item.sales_no, username=user.username, ip_address=_ip(request))
    _commit_with_inventory(db)
    return services.model_dict(item)


@app.put("/api/sales/{item_id}")
def update_sale(item_id: int, payload: schemas.SalesIn, request: Request, db: Session = Depends(get_db)):
    user = _user(request)
    item = db.get(models.SalesOrder, item_id)
    if not item or item.is_deleted:
        raise _not_found()
    _ensure_can_update_business(request, item)
    if services.normalize_status(item.status) == "Approved":
        raise HTTPException(status_code=400, detail="已审核单据不能直接修改，请先反审核")
    before = services.model_dict(item)
    for key, value in payload.model_dump().items():
        setattr(item, key, value)
    item.status = services.normalize_status(item.status)
    services.apply_sales_calculations(item)
    db.flush()
    services.add_audit(db, "sales_orders", item.id, "update", before, services.model_dict(item), document_no=item.sales_no, username=user.username, ip_address=_ip(request))
    _commit_with_inventory(db)
    return services.model_dict(item)


@app.delete("/api/sales/{item_id}")
def delete_sale(item_id: int, request: Request, db: Session = Depends(get_db)):
    user = _require_delete(request)
    item = db.get(models.SalesOrder, item_id)
    if not item or item.is_deleted:
        raise _not_found()
    if services.normalize_status(item.status) == "Approved":
        raise HTTPException(status_code=400, detail="已审核单据不能删除，只能反审核或作废")
    before = services.model_dict(item)
    item.is_deleted = True
    db.flush()
    services.add_audit(db, "sales_orders", item.id, "delete", before, services.model_dict(item), document_no=item.sales_no, username=user.username, ip_address=_ip(request))
    _commit_with_inventory(db)
    return {"ok": True}


@app.put("/api/sales/{item_id}/status")
def set_sale_status(item_id: int, payload: schemas.StatusIn, request: Request, db: Session = Depends(get_db)):
    item = db.get(models.SalesOrder, item_id)
    return _set_status(request, db, item, "sales_orders", payload.status, item.sales_no if item else "", payload.reason or "")


@app.get("/api/sales-returns")
def list_sales_returns(request: Request, search: str | None = None, db: Session = Depends(get_db)):
    return _crud_list(db, models.SalesReturn, search, ["return_no", "original_sales_no", "customer_name", "product_spec", "batch_no"], _user(request))


@app.post("/api/sales-returns")
def create_sales_return(payload: schemas.SalesReturnIn, request: Request, db: Session = Depends(get_db)):
    user = _user(request)
    item = models.SalesReturn(**payload.model_dump())
    item.status = services.normalize_status(item.status)
    _stamp_created_by(item, user)
    item.return_no = services.generate_no(db, models.SalesReturn, "return_no", "TH", item.return_date)
    db.add(item)
    db.flush()
    services.add_audit(db, "sales_returns", item.id, "create", None, services.model_dict(item), document_no=item.return_no, username=user.username, ip_address=_ip(request))
    _commit_with_inventory(db)
    return services.model_dict(item)


@app.put("/api/sales-returns/{item_id}")
def update_sales_return(item_id: int, payload: schemas.SalesReturnIn, request: Request, db: Session = Depends(get_db)):
    user = _user(request)
    item = db.get(models.SalesReturn, item_id)
    if not item or item.is_deleted:
        raise _not_found()
    _ensure_can_update_business(request, item)
    if services.normalize_status(item.status) == "Approved":
        raise HTTPException(status_code=400, detail="已审核退货单不能直接修改，请先反审核")
    before = services.model_dict(item)
    for key, value in payload.model_dump().items():
        setattr(item, key, value)
    item.status = services.normalize_status(item.status)
    db.flush()
    services.add_audit(db, "sales_returns", item.id, "update", before, services.model_dict(item), document_no=item.return_no, username=user.username, ip_address=_ip(request))
    _commit_with_inventory(db)
    return services.model_dict(item)


@app.delete("/api/sales-returns/{item_id}")
def delete_sales_return(item_id: int, request: Request, db: Session = Depends(get_db)):
    user = _require_delete(request)
    item = db.get(models.SalesReturn, item_id)
    if not item or item.is_deleted:
        raise _not_found()
    if services.normalize_status(item.status) == "Approved":
        raise HTTPException(status_code=400, detail="已审核退货单不能删除，只能反审核或作废")
    before = services.model_dict(item)
    item.is_deleted = True
    db.flush()
    services.add_audit(db, "sales_returns", item.id, "delete", before, services.model_dict(item), document_no=item.return_no, username=user.username, ip_address=_ip(request))
    _commit_with_inventory(db)
    return {"ok": True}


@app.put("/api/sales-returns/{item_id}/status")
def set_sales_return_status(item_id: int, payload: schemas.StatusIn, request: Request, db: Session = Depends(get_db)):
    item = db.get(models.SalesReturn, item_id)
    return _set_status(request, db, item, "sales_returns", payload.status, item.return_no if item else "", payload.reason or "")


@app.get("/api/expenses")
def list_expenses(request: Request, search: str | None = None, db: Session = Depends(get_db)):
    _require_admin_or_owner(request)
    return _crud_list(db, models.Expense, search, ["expense_type", "related_batch_no", "remark"])


@app.post("/api/expenses")
def create_expense(payload: schemas.ExpenseIn, request: Request, db: Session = Depends(get_db)):
    user = _require_admin_or_owner(request)
    item = models.Expense(**payload.model_dump())
    item.status = services.normalize_status(item.status)
    _stamp_created_by(item, user)
    db.add(item)
    db.flush()
    services.add_audit(db, "expenses", item.id, "create", None, services.model_dict(item), username=user.username, ip_address=_ip(request))
    db.commit()
    return services.model_dict(item)


@app.put("/api/expenses/{item_id}")
def update_expense(item_id: int, payload: schemas.ExpenseIn, request: Request, db: Session = Depends(get_db)):
    user = _require_admin_or_owner(request)
    item = db.get(models.Expense, item_id)
    if not item or item.is_deleted:
        raise _not_found()
    before = services.model_dict(item)
    for key, value in payload.model_dump().items():
        setattr(item, key, value)
    item.status = services.normalize_status(item.status)
    db.flush()
    services.add_audit(db, "expenses", item.id, "update", before, services.model_dict(item), username=user.username, ip_address=_ip(request))
    db.commit()
    return services.model_dict(item)


@app.delete("/api/expenses/{item_id}")
def delete_expense(item_id: int, request: Request, db: Session = Depends(get_db)):
    user = _require_delete(request)
    item = db.get(models.Expense, item_id)
    if not item or item.is_deleted:
        raise _not_found()
    before = services.model_dict(item)
    item.is_deleted = True
    db.flush()
    services.add_audit(db, "expenses", item.id, "delete", before, services.model_dict(item), username=user.username, ip_address=_ip(request))
    db.commit()
    return {"ok": True}


@app.put("/api/expenses/{item_id}/status")
def set_expense_status(item_id: int, payload: schemas.StatusIn, request: Request, db: Session = Depends(get_db)):
    item = db.get(models.Expense, item_id)
    return _set_status(request, db, item, "expenses", payload.status, "", payload.reason or "")


@app.get("/api/payments")
def list_payments(request: Request, search: str | None = None, db: Session = Depends(get_db)):
    return _crud_list(db, models.Payment, search, ["party_name", "related_order_no", "remark"], _user(request))


@app.post("/api/payments")
def create_payment(payload: schemas.PaymentIn, request: Request, db: Session = Depends(get_db)):
    user = _user(request)
    item = models.Payment(**payload.model_dump())
    item.status = services.normalize_status(item.status)
    _stamp_created_by(item, user)
    db.add(item)
    db.flush()
    services.add_audit(db, "payments", item.id, "create", None, services.model_dict(item), username=user.username, ip_address=_ip(request))
    db.commit()
    return services.model_dict(item)


@app.put("/api/payments/{item_id}")
def update_payment(item_id: int, payload: schemas.PaymentIn, request: Request, db: Session = Depends(get_db)):
    user = _user(request)
    item = db.get(models.Payment, item_id)
    if not item or item.is_deleted:
        raise _not_found()
    _ensure_can_update_business(request, item)
    before = services.model_dict(item)
    for key, value in payload.model_dump().items():
        setattr(item, key, value)
    item.status = services.normalize_status(item.status)
    db.flush()
    services.add_audit(db, "payments", item.id, "update", before, services.model_dict(item), username=user.username, ip_address=_ip(request))
    db.commit()
    return services.model_dict(item)


@app.delete("/api/payments/{item_id}")
def delete_payment(item_id: int, request: Request, db: Session = Depends(get_db)):
    user = _require_delete(request)
    item = db.get(models.Payment, item_id)
    if not item or item.is_deleted:
        raise _not_found()
    before = services.model_dict(item)
    item.is_deleted = True
    db.flush()
    services.add_audit(db, "payments", item.id, "delete", before, services.model_dict(item), username=user.username, ip_address=_ip(request))
    db.commit()
    return {"ok": True}


@app.put("/api/payments/{item_id}/status")
def set_payment_status(item_id: int, payload: schemas.StatusIn, request: Request, db: Session = Depends(get_db)):
    item = db.get(models.Payment, item_id)
    return _set_status(request, db, item, "payments", payload.status, item.related_order_no if item else "", payload.reason or "")


def _freight_rows(db: Session, user: models.User, date_value: str | None = None, sales_no: str | None = None, customer_name: str | None = None) -> list[dict]:
    rows: list[dict] = []
    sales_query = db.query(models.SalesOrder).filter_by(is_deleted=False)
    if sales_no:
        sales_query = sales_query.filter(models.SalesOrder.sales_no == sales_no)
    if customer_name:
        sales_query = sales_query.filter(models.SalesOrder.customer_name.like(f"%{customer_name}%"))
    for sale in sales_query.order_by(models.SalesOrder.sale_date.desc()).all():
        if auth.normalize_role(user.role) == auth.ROLE_OPERATOR and sale.created_by != user.username:
            continue
        if date_value and sale.sale_date.isoformat() != date_value:
            continue
        if not sale.freight_fee and not sale.carrier_name and not sale.freight_remark:
            continue
        rows.append(
            {
                "freight_date": sale.sale_date.isoformat(),
                "sales_no": sale.sales_no,
                "customer_name": sale.customer_name,
                "payment_method": sale.freight_payment_method,
                "amount": sale.freight_fee,
                "payment_date": sale.freight_payment_date.isoformat() if sale.freight_payment_date else "",
                "carrier_name": sale.carrier_name or "",
                "remark": sale.freight_remark or "",
                "profit_effect": sale.freight_fee if sale.freight_payment_method == services.FREIGHT_OWN_PAY else 0,
                "source": "销售单",
            }
        )

    inbound_query = db.query(models.InboundOrder).filter_by(is_deleted=False)
    if sales_no:
        inbound_query = inbound_query.filter(models.InboundOrder.batch_no == sales_no)
    if customer_name:
        inbound_query = inbound_query.filter(models.InboundOrder.supplier_name.like(f"%{customer_name}%"))
    for inbound in inbound_query.order_by(models.InboundOrder.inbound_date.desc()).all():
        if auth.normalize_role(user.role) == auth.ROLE_OPERATOR and inbound.created_by != user.username:
            continue
        if date_value and inbound.inbound_date.isoformat() != date_value:
            continue
        if not inbound.freight_fee and not inbound.carrier_name and not inbound.freight_remark:
            continue
        rows.append(
            {
                "freight_date": inbound.inbound_date.isoformat(),
                "sales_no": inbound.batch_no,
                "customer_name": inbound.supplier_name,
                "payment_method": inbound.freight_payment_method,
                "amount": inbound.freight_fee,
                "payment_date": inbound.freight_payment_date.isoformat() if inbound.freight_payment_date else "",
                "carrier_name": inbound.carrier_name or "",
                "remark": inbound.freight_remark or "",
                "profit_effect": services.inbound_freight_cost(inbound),
                "source": "采购入库",
            }
        )

    record_query = db.query(models.FreightRecord).filter_by(is_deleted=False)
    if date_value:
        record_query = record_query.filter(models.FreightRecord.freight_date == date_value)
    if sales_no:
        record_query = record_query.filter(models.FreightRecord.sales_no == sales_no)
    if customer_name:
        record_query = record_query.filter(models.FreightRecord.customer_name.like(f"%{customer_name}%"))
    for item in record_query.order_by(models.FreightRecord.freight_date.desc(), models.FreightRecord.id.desc()).all():
        if auth.normalize_role(user.role) == auth.ROLE_OPERATOR and item.created_by != user.username:
            continue
        row = services.model_dict(item)
        row["profit_effect"] = item.amount if item.payment_method == services.FREIGHT_OWN_PAY else 0
        row["source"] = "运费记录"
        rows.append(row)
    return rows


@app.get("/api/freights")
def list_freights(request: Request, date: str | None = None, sales_no: str | None = None, customer_name: str | None = None, db: Session = Depends(get_db)):
    rows = _freight_rows(db, _user(request), date, sales_no, customer_name)
    return {"items": rows, "total": len(rows)}


@app.post("/api/freights")
def create_freight(payload: schemas.FreightIn, request: Request, db: Session = Depends(get_db)):
    user = _user(request)
    item = models.FreightRecord(**payload.model_dump())
    _stamp_created_by(item, user)
    db.add(item)
    db.flush()
    services.add_audit(db, "freight_records", item.id, "create", None, services.model_dict(item), username=user.username, ip_address=_ip(request), document_no=item.sales_no or "")
    db.commit()
    return services.model_dict(item)


@app.put("/api/freights/{item_id}")
def update_freight(item_id: int, payload: schemas.FreightIn, request: Request, db: Session = Depends(get_db)):
    user = _user(request)
    item = db.get(models.FreightRecord, item_id)
    if not item or item.is_deleted:
        raise _not_found()
    _ensure_can_update_business(request, item)
    before = services.model_dict(item)
    for key, value in payload.model_dump().items():
        setattr(item, key, value)
    db.flush()
    services.add_audit(db, "freight_records", item.id, "update", before, services.model_dict(item), username=user.username, ip_address=_ip(request), document_no=item.sales_no or "")
    db.commit()
    return services.model_dict(item)


@app.get("/api/inventory")
def inventory(request: Request, db: Session = Depends(get_db)):
    _refresh_inventory(db)
    rows = services.inventory_rows(db)
    if not auth.can_view_sensitive(_user(request)):
        rows = [{k: v for k, v in row.items() if k not in {"average_cost", "inventory_amount"}} for row in rows]
    return {"items": rows, "total": len(rows)}


def _hide_option_costs_if_needed(request: Request, rows: list[dict]) -> list[dict]:
    if auth.can_view_sensitive(_user(request)):
        return rows
    return [{k: v for k, v in row.items() if k != "average_cost"} for row in rows]


@app.get("/api/options/inbound-batches")
def inbound_batch_options(request: Request, db: Session = Depends(get_db)):
    _refresh_inventory(db)
    rows = services.inbound_batch_options(db)
    return {"items": _hide_option_costs_if_needed(request, rows), "total": len(rows)}


@app.get("/api/options/inventory-batches")
def inventory_batch_options(request: Request, product_type: str | None = None, db: Session = Depends(get_db)):
    _refresh_inventory(db)
    rows = services.inventory_batch_options(db, product_type)
    return {"items": _hide_option_costs_if_needed(request, rows), "total": len(rows)}


@app.get("/api/options/sales-sources")
def sales_source_options(request: Request, db: Session = Depends(get_db)):
    _refresh_inventory(db)
    rows = services.sales_source_options(db)
    return {"items": _hide_option_costs_if_needed(request, rows), "total": len(rows)}


@app.get("/api/inventory-transactions")
def inventory_transactions(request: Request, db: Session = Depends(get_db)):
    _refresh_inventory(db)
    rows = [services.model_dict(item) for item in db.query(models.InventoryTransaction).order_by(models.InventoryTransaction.id.desc()).all()]
    if not auth.can_view_sensitive(_user(request)):
        rows = [{k: v for k, v in row.items() if k not in {"unit_cost", "total_cost"}} for row in rows]
    return {"items": rows}


@app.get("/api/receivables-payables")
def receivables_payables(request: Request, db: Session = Depends(get_db)):
    _require_admin_or_owner(request)
    _refresh_inventory(db)
    return services.receivables_payables(db)


@app.get("/api/reports/sales-profit")
def report_sales_profit(request: Request, db: Session = Depends(get_db)):
    _require_admin_or_owner(request)
    _refresh_inventory(db)
    return {"items": services.sales_profit_rows(db)}


@app.get("/api/reports/batch-profit")
def report_batch_profit(request: Request, db: Session = Depends(get_db)):
    _require_admin_or_owner(request)
    _refresh_inventory(db)
    return {"items": services.batch_profit_rows(db)}


@app.get("/api/reports/monthly-profit")
def report_monthly_profit(request: Request, db: Session = Depends(get_db)):
    _require_admin_or_owner(request)
    _refresh_inventory(db)
    return {"items": services.monthly_profit_rows(db)}


@app.get("/api/reports/customer-profit")
def report_customer_profit(request: Request, db: Session = Depends(get_db)):
    _require_owner(request)
    _refresh_inventory(db)
    return {"items": services.dimension_profit_rows(db, "customer_name")}


@app.get("/api/reports/product-profit")
def report_product_profit(request: Request, db: Session = Depends(get_db)):
    _require_admin_or_owner(request)
    _refresh_inventory(db)
    return {"items": services.dimension_profit_rows(db, "product_spec")}


@app.get("/api/reports/full-chain-profit")
def report_full_chain_profit(request: Request, db: Session = Depends(get_db)):
    _require_admin_or_owner(request)
    _refresh_inventory(db)
    return {"items": services.full_chain_profit_rows(db), "summary": services.profit_summary(db)}


@app.get("/api/reports/oil-profit")
def report_oil_profit(request: Request, db: Session = Depends(get_db)):
    _require_admin_or_owner(request)
    _refresh_inventory(db)
    return {"items": services.oil_profit_rows(db)}


@app.get("/api/reports/aging-inventory")
def report_aging_inventory(request: Request, db: Session = Depends(get_db)):
    _require_admin_or_owner(request)
    _refresh_inventory(db)
    return {"items": services.aging_inventory_rows(db)}


@app.get("/api/reports/profit-summary")
def report_profit_summary(request: Request, db: Session = Depends(get_db)):
    _require_admin_or_owner(request)
    _refresh_inventory(db)
    return services.profit_summary(db)


@app.get("/api/alerts")
def alerts(request: Request, db: Session = Depends(get_db)):
    _refresh_inventory(db)
    if not auth.can_view_sensitive(_user(request)):
        return {"items": [row for row in services.alert_rows(db) if row.get("type") == "库存为负"]}
    return {"items": services.alert_rows(db)}


@app.get("/api/batch-trace")
def batch_trace(request: Request, keyword: str | None = None, db: Session = Depends(get_db)):
    _require_admin_or_owner(request)
    _refresh_inventory(db)
    return {"items": services.batch_trace(db, keyword)}


@app.get("/api/dashboard")
def get_dashboard(request: Request, db: Session = Depends(get_db)):
    _refresh_inventory(db)
    data = services.dashboard(db)
    if not auth.can_view_sensitive(_user(request)):
        allowed = {"inventory_overview", "alerts", "recent_inbounds", "recent_sales", "business_date", "business_month", "business_timezone"}
        data = {key: value for key, value in data.items() if key in allowed}
        data["inventory_overview"] = [{k: v for k, v in row.items() if k != "inventory_amount"} for row in data.get("inventory_overview", [])]
    return data


@app.get("/api/audit-logs")
def audit_logs(request: Request, table_name: str | None = None, db: Session = Depends(get_db)):
    _require_owner(request)
    query = db.query(models.AuditLog)
    if table_name:
        query = query.filter(models.AuditLog.table_name == table_name)
    items = query.order_by(models.AuditLog.id.desc()).limit(300).all()
    return {"items": [services.model_dict(item) for item in items]}


@app.post("/api/uploads")
def upload_file(request: Request, module: str = Query(default="common"), file: UploadFile = File(...), db: Session = Depends(get_db)):
    user = _user(request)
    suffix = Path(file.filename or "").suffix
    stored_name = f"{uuid4().hex}{suffix}"
    target = UPLOAD_DIR / stored_name
    with target.open("wb") as out:
        shutil.copyfileobj(file.file, out)
    item = models.UploadedFile(
        original_name=file.filename or stored_name,
        stored_name=stored_name,
        file_path="",
        content_type=file.content_type or "",
        module=module,
        created_by=user.username,
    )
    db.add(item)
    db.flush()
    item.file_path = f"/api/files/{item.id}"
    db.commit()
    result = services.model_dict(item)
    result["file_path"] = f"/api/files/{item.id}"
    return result


@app.get("/api/files/{file_id}")
def read_uploaded_file(file_id: int, request: Request, db: Session = Depends(get_db)):
    user = _user(request)
    item = db.get(models.UploadedFile, file_id)
    if not item or item.is_deleted:
        raise _not_found()
    if auth.normalize_role(user.role) == auth.ROLE_OPERATOR and item.created_by != user.username:
        raise HTTPException(status_code=403, detail="权限不足")
    target = UPLOAD_DIR / item.stored_name
    if not target.exists():
        raise _not_found()
    return FileResponse(target, media_type=item.content_type or None, filename=item.original_name)


@app.post("/api/ocr/weight-ticket-preview")
def ocr_preview(payload: schemas.OCRPreviewIn, request: Request, db: Session = Depends(get_db)):
    user = _user(request)
    task = models.OcrTask(file_id=payload.file_id, status="manual_pending", extracted_json="{}", confirmed=False, remark="V1.0 仅预留接口：请人工录入并确认后入账。", created_by=user.username)
    db.add(task)
    db.flush()
    db.commit()
    return {"task_id": task.id, "status": task.status, "fields": {}, "message": "OCR/AI 识别将在 V2 接入；V1 已保存任务，请人工录入确认。"}


def _export_mapping(db: Session, user: models.User):
    return {
        "users": lambda: [auth.user_public(item) for item in db.query(models.User).filter_by(is_deleted=False).order_by(models.User.id).all()],
        "customers": lambda: services.list_query(db, models.Customer)["items"],
        "suppliers": lambda: services.list_query(db, models.Supplier)["items"],
        "inbounds": lambda: services.list_query(db, models.InboundOrder)["items"],
        "raw-grain-shipments": lambda: services.list_query(db, models.RawGrainShipment)["items"],
        "processings": lambda: services.list_query(db, models.ProcessingOrder)["items"],
        "oil-pressings": lambda: services.oil_pressing_rows(db)["items"],
        "inventory-transactions": lambda: [services.model_dict(item) for item in db.query(models.InventoryTransaction).all()],
        "inventory": lambda: services.inventory_rows(db),
        "sales": lambda: services.list_query(db, models.SalesOrder)["items"],
        "sales-returns": lambda: services.list_query(db, models.SalesReturn)["items"],
        "freights": lambda: _freight_rows(db, user),
        "expenses": lambda: services.list_query(db, models.Expense)["items"],
        "payments": lambda: services.list_query(db, models.Payment)["items"],
        "sales-profit": lambda: services.sales_profit_rows(db),
        "batch-profit": lambda: services.batch_profit_rows(db),
        "full-chain-profit": lambda: services.full_chain_profit_rows(db),
        "oil-profit": lambda: services.oil_profit_rows(db),
        "monthly-profit": lambda: services.monthly_profit_rows(db),
        "customer-profit": lambda: services.dimension_profit_rows(db, "customer_name"),
        "product-profit": lambda: services.dimension_profit_rows(db, "product_spec"),
        "audit-logs": lambda: [services.model_dict(item) for item in db.query(models.AuditLog).order_by(models.AuditLog.id.desc()).all()],
    }


@app.get("/api/export/{module}")
def export_module(module: str, request: Request, db: Session = Depends(get_db)):
    user = _user(request)
    auth.ensure_can_export(user, module)
    _refresh_inventory(db)
    mappings = _export_mapping(db, user)
    if module not in mappings:
        raise HTTPException(status_code=404, detail="不支持的导出模块")
    rows = mappings[module]()
    export_dir = ROOT_DIR / "data" / "exports"
    export_dir.mkdir(exist_ok=True)
    file_path = export_dir / services.export_filename(module)
    services.export_rows(rows, file_path, module)
    return FileResponse(file_path, filename=services.export_filename(module))


@app.get("/api/export-all")
def export_all(request: Request, db: Session = Depends(get_db)):
    user = _require_owner(request)
    _refresh_inventory(db)
    export_dir = ROOT_DIR / "data" / "exports"
    export_dir.mkdir(exist_ok=True)
    timestamp = services.business_now().strftime("%Y%m%d%H%M%S")
    modules = [
        "inbounds",
        "processings",
        "oil-pressings",
        "inventory-transactions",
        "inventory",
        "sales",
        "sales-returns",
        "freights",
        "payments",
        "sales-profit",
        "full-chain-profit",
        "oil-profit",
        "audit-logs",
    ]
    mappings = _export_mapping(db, user)
    generated: list[Path] = []
    for module in modules:
        file_path = export_dir / f"{services.export_filename(module).replace('.xlsx', '')}-{timestamp}.xlsx"
        services.export_rows(mappings[module](), file_path, module)
        generated.append(file_path)
    zip_path = export_dir / f"全量数据-{timestamp}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for file_path in generated:
            archive.write(file_path, arcname=file_path.name)
    return FileResponse(zip_path, filename=zip_path.name)
