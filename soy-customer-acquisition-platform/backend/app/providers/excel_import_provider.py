from app.providers.base import LeadSourceProvider
from app.services.import_service import parse_tabular_bytes


class ExcelImportProvider(LeadSourceProvider):
    name = "excel"

    def extract(self, content: bytes) -> list[dict]:
        return parse_tabular_bytes(content, "excel")

