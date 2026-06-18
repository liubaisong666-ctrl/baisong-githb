from datetime import date, datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class LoginRequest(BaseModel):
    username: str
    password: str


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    password: str = Field(..., min_length=6, max_length=128)
    role: str = "user"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    role: str


class LeadBase(BaseModel):
    company_name: str = Field(..., min_length=1)
    contact_name: str | None = None
    phone: str | None = None
    wechat: str | None = None
    email: str | None = None
    province: str | None = None
    city: str | None = None
    address: str | None = None
    website: str | None = None
    business_scope: str | None = None
    customer_type: str | None = None
    lead_source: str = "manual"
    source_url: str | None = None
    raw_text: str | None = None
    status: str = "new"


class LeadCreate(LeadBase):
    pass


class LeadUpdate(BaseModel):
    company_name: str | None = None
    contact_name: str | None = None
    phone: str | None = None
    wechat: str | None = None
    email: str | None = None
    province: str | None = None
    city: str | None = None
    address: str | None = None
    website: str | None = None
    business_scope: str | None = None
    customer_type: str | None = None
    lead_source: str | None = None
    source_url: str | None = None
    raw_text: str | None = None
    status: str | None = None


class LeadOut(LeadBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    score: int | None = None
    tier: str | None = None
    industry_match: bool | None = None
    purchase_probability: str | None = None
    company_authenticity: str | None = None
    contact_completeness: str | None = None
    ai_reason: str | None = None
    recommended_next_action: str | None = None
    last_follow_up_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class FollowUpCreate(BaseModel):
    follow_up_type: str = "电话"
    content: str
    result: str | None = None
    next_action: str | None = None
    next_follow_up_date: date | None = None
    status: str | None = None


class FollowUpOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    lead_id: int
    follow_up_type: str
    content: str
    result: str | None = None
    next_action: str | None = None
    next_follow_up_date: date | None = None
    created_at: datetime
    updated_at: datetime


class PublicUrlRequest(BaseModel):
    url: HttpUrl


class GenerateScriptRequest(BaseModel):
    scenario: str = "首次开发"


class DiscoveryRequest(BaseModel):
    provinces: list[str] = Field(default_factory=lambda: ["山东", "河南", "河北", "江苏", "浙江", "广东", "四川", "辽宁", "吉林", "黑龙江"])
    customer_types: list[str] = Field(default_factory=lambda: ["豆腐厂", "豆制品厂", "腐竹厂", "豆浆厂", "食品加工厂", "植物蛋白企业"])
    product_keywords: list[str] = Field(default_factory=lambda: ["大豆豆瓣", "脱皮豆瓣", "豆腐专用豆瓣", "40蛋白豆瓣", "45蛋白豆瓣", "食品级大豆", "大豆原料"])
    seed_urls: list[HttpUrl] = Field(default_factory=list)
    social_comments: str | None = None
    max_results: int = Field(default=10, ge=1, le=30)
    auto_score: bool = False


class BatchScoreRequest(BaseModel):
    lead_ids: list[int] | None = None
    limit: int = 20


class SettingsUpdate(BaseModel):
    settings: dict[str, Any]


class AiScriptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    lead_id: int
    scenario: str
    wechat_script: str | None = None
    phone_script: str | None = None
    sms_script: str | None = None
    email_subject: str | None = None
    email_body: str | None = None
    follow_up_script: str | None = None
    created_at: datetime
