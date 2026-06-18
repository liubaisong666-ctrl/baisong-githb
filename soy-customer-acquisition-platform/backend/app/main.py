from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api import ai, auth, dashboard, debug, discovery, followups, imports, leads, public_web, settings, wechat
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models import User


def create_default_admin() -> None:
    settings_obj = get_settings()
    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.username == settings_obj.default_admin_username).first()
        if not existing:
            db.add(
                User(
                    username=settings_obj.default_admin_username,
                    password_hash=hash_password(settings_obj.default_admin_password),
                    role="admin",
                )
            )
            db.commit()
    finally:
        db.close()


settings_obj = get_settings()
app = FastAPI(title=settings_obj.app_name)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings_obj.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup() -> None:
    Base.metadata.create_all(bind=engine)
    create_default_admin()


@app.get("/api/health")
def health():
    return {"status": "ok", "app": settings_obj.app_name}


app.include_router(auth.router, prefix="/api")
app.include_router(leads.router, prefix="/api")
app.include_router(imports.router, prefix="/api")
app.include_router(public_web.router, prefix="/api")
app.include_router(discovery.router, prefix="/api")
app.include_router(ai.router, prefix="/api")
app.include_router(followups.router, prefix="/api")
app.include_router(dashboard.router, prefix="/api")
app.include_router(settings.router, prefix="/api")
app.include_router(wechat.router, prefix="/api")
app.include_router(debug.router, prefix="/api")
