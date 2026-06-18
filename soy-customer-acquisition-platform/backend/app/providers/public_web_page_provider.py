from app.providers.base import LeadSourceProvider
from app.services.public_web_provider import extract_public_url


class PublicWebPageProvider(LeadSourceProvider):
    name = "public_web"

    def extract(self, url: str) -> list[dict]:
        return [extract_public_url(url)]

