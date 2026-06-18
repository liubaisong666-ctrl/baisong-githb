import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from . import models
from .database import get_db


SECRET_KEY = os.getenv("SECRET_KEY", "change-this-secret-before-cloud-deploy")
TOKEN_TTL_SECONDS = int(os.getenv("TOKEN_TTL_SECONDS", str(60 * 60 * 24 * 7)))
ENVIRONMENT = os.getenv("ENVIRONMENT", "development").lower()
if ENVIRONMENT == "production" and SECRET_KEY == "change-this-secret-before-cloud-deploy":
    raise RuntimeError("生产环境必须通过 SECRET_KEY 配置强密钥。")
ROLE_OWNER = "owner"
ROLE_ADMIN = "admin"
ROLE_OPERATOR = "operator"
ROLES = {ROLE_OWNER, ROLE_ADMIN, ROLE_OPERATOR}
ROLE_LABELS = {
    ROLE_OWNER: "Owner（老板）",
    ROLE_ADMIN: "Admin（管理员）",
    ROLE_OPERATOR: "Operator（操作员）",
}
ROLE_ALIASES = {
    "老板": ROLE_OWNER,
    "管理员": ROLE_ADMIN,
    "录入员": ROLE_OPERATOR,
    "操作员": ROLE_OPERATOR,
    "只读查看": ROLE_OPERATOR,
    "viewer": ROLE_OPERATOR,
    "Viewer": ROLE_OPERATOR,
    "partner": ROLE_OPERATOR,
    "Partner": ROLE_OPERATOR,
}


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"{salt}${digest.hex()}"


def verify_password(password: str, password_hash: str) -> bool:
    try:
        salt, digest = password_hash.split("$", 1)
    except ValueError:
        return False
    return hmac.compare_digest(hash_password(password, salt).split("$", 1)[1], digest)


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _unb64(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def create_token(user: models.User) -> str:
    payload = {
        "sub": user.id,
        "username": user.username,
        "role": normalize_role(user.role),
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
    }
    body = _b64(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(SECRET_KEY.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest()
    return f"{body}.{_b64(sig)}"


def decode_token(token: str) -> dict[str, Any]:
    try:
        body, sig = token.split(".", 1)
        expected = _b64(hmac.new(SECRET_KEY.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, expected):
            raise ValueError("bad signature")
        payload = json.loads(_unb64(body))
    except Exception as exc:
        raise HTTPException(status_code=401, detail="登录已失效，请重新登录") from exc
    if int(payload.get("exp", 0)) < int(time.time()):
        raise HTTPException(status_code=401, detail="登录已过期，请重新登录")
    return payload


def user_public(user: models.User) -> dict[str, Any]:
    role = normalize_role(user.role)
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "role": role,
        "role_label": ROLE_LABELS.get(role, role),
        "is_active": user.is_active,
        "must_change_password": bool(getattr(user, "must_change_password", False)),
    }


def normalize_role(role: str | None) -> str:
    role = (role or "").strip()
    return role if role in ROLES else ROLE_ALIASES.get(role, ROLE_OPERATOR)


def extract_token(request: Request) -> str | None:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return request.cookies.get("soy_session") or request.query_params.get("token")


def authenticate_request(request: Request, db: Session) -> models.User:
    token = extract_token(request)
    if not token:
        raise HTTPException(status_code=401, detail="请先登录")
    payload = decode_token(token)
    user = db.get(models.User, int(payload["sub"]))
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="账号不可用")
    normalized = normalize_role(user.role)
    if user.role != normalized:
        user.role = normalized
        db.flush()
    return user


def require_user(request: Request, db: Session = Depends(get_db)) -> models.User:
    return authenticate_request(request, db)


def ensure_roles(user: models.User, roles: set[str]) -> None:
    if normalize_role(user.role) not in roles:
        raise HTTPException(status_code=403, detail="权限不足")


def ensure_owner(user: models.User) -> None:
    ensure_roles(user, {ROLE_OWNER})


def ensure_admin_or_owner(user: models.User) -> None:
    ensure_roles(user, {ROLE_OWNER, ROLE_ADMIN})


def ensure_operator_or_above(user: models.User) -> None:
    ensure_roles(user, ROLES)


def can_view_sensitive(user: models.User) -> bool:
    return normalize_role(user.role) in {ROLE_OWNER, ROLE_ADMIN}


def can_modify_business(user: models.User) -> bool:
    return normalize_role(user.role) in ROLES


def can_audit(user: models.User) -> bool:
    return normalize_role(user.role) in {ROLE_OWNER, ROLE_ADMIN}


def can_delete(user: models.User) -> bool:
    return normalize_role(user.role) in {ROLE_OWNER, ROLE_ADMIN}


def can_export_module(user: models.User, module: str) -> bool:
    role = normalize_role(user.role)
    if role == ROLE_OWNER:
        return True
    admin_modules = {
        "inbounds",
        "raw-grain-shipments",
        "processings",
        "oil-pressings",
        "inventory-transactions",
        "inventory",
        "sales",
        "sales-returns",
        "freights",
        "payments",
        "expenses",
        "sales-profit",
        "batch-profit",
        "full-chain-profit",
        "oil-profit",
        "monthly-profit",
        "product-profit",
    }
    return role == ROLE_ADMIN and module in admin_modules


def ensure_can_export(user: models.User, module: str) -> None:
    if not can_export_module(user, module):
        raise HTTPException(status_code=403, detail="无权导出该数据")


def ensure_default_admin(db: Session) -> None:
    users = db.query(models.User).all()
    if not users:
        db.add(
            models.User(
                username="admin",
                display_name="老板账号",
                role=ROLE_OWNER,
                password_hash=hash_password("admin123"),
                is_active=True,
                must_change_password=True,
            )
        )
        db.commit()
        if ENVIRONMENT == "production":
            raise RuntimeError("生产环境禁止使用默认账号 admin/admin123，请先修改密码。")
        return

    for user in users:
        user.role = normalize_role(user.role)
        if user.username == "admin":
            user.role = ROLE_OWNER
            if verify_password("admin123", user.password_hash):
                user.must_change_password = True
                if ENVIRONMENT == "production":
                    raise RuntimeError("生产环境检测到默认密码 admin/admin123，已阻止启动。")
        if user.username == "viewer":
            if verify_password("viewer123", user.password_hash) and ENVIRONMENT == "production":
                raise RuntimeError("生产环境检测到默认密码 viewer/viewer123，已阻止启动。")
            user.is_active = False
            user.must_change_password = True
    db.commit()
