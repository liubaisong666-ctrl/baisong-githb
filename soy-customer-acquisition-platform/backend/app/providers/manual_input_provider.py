from app.providers.base import LeadSourceProvider


class ManualInputProvider(LeadSourceProvider):
    name = "manual"

    def extract(self, payload: dict) -> list[dict]:
        data = dict(payload)
        data["lead_source"] = "manual"
        return [data]

