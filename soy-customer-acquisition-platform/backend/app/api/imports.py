from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session
from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import Lead, User
from app.providers.csv_import_provider import CsvImportProvider
from app.providers.excel_import_provider import ExcelImportProvider
from app.schemas import LeadOut


router = APIRouter(prefix="/import", tags=["import"])


async def _import_file(db: Session, file: UploadFile, kind: str) -> dict:
    content = await file.read()
    provider = ExcelImportProvider() if kind == "excel" else CsvImportProvider()
    rows = provider.extract(content)
    leads = [Lead(**row) for row in rows]
    db.add_all(leads)
    db.commit()
    for lead in leads:
        db.refresh(lead)
    return {"imported": len(leads), "leads": [LeadOut.model_validate(lead) for lead in leads]}


@router.post("/excel")
async def import_excel(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return await _import_file(db, file, "excel")


@router.post("/csv")
async def import_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return await _import_file(db, file, "csv")

