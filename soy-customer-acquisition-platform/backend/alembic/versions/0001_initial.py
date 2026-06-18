"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-05-31
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_users_username", "users", ["username"], unique=True)
    op.create_table(
        "leads",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_name", sa.String(length=255), nullable=False),
        sa.Column("contact_name", sa.String(length=120)),
        sa.Column("phone", sa.String(length=120)),
        sa.Column("wechat", sa.String(length=120)),
        sa.Column("email", sa.String(length=255)),
        sa.Column("province", sa.String(length=80)),
        sa.Column("city", sa.String(length=80)),
        sa.Column("address", sa.String(length=500)),
        sa.Column("website", sa.String(length=500)),
        sa.Column("business_scope", sa.Text()),
        sa.Column("customer_type", sa.String(length=120)),
        sa.Column("lead_source", sa.String(length=80), nullable=False),
        sa.Column("source_url", sa.String(length=1000)),
        sa.Column("raw_text", sa.Text()),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("score", sa.Integer()),
        sa.Column("tier", sa.String(length=8)),
        sa.Column("industry_match", sa.Boolean()),
        sa.Column("purchase_probability", sa.String(length=40)),
        sa.Column("company_authenticity", sa.String(length=40)),
        sa.Column("contact_completeness", sa.String(length=40)),
        sa.Column("ai_reason", sa.Text()),
        sa.Column("recommended_next_action", sa.Text()),
        sa.Column("last_follow_up_at", sa.DateTime()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    for column in ["company_name", "phone", "email", "province", "city", "customer_type", "lead_source", "status", "score", "tier", "created_at"]:
        op.create_index(f"ix_leads_{column}", "leads", [column])
    op.create_table(
        "follow_ups",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("lead_id", sa.Integer(), sa.ForeignKey("leads.id", ondelete="CASCADE"), nullable=False),
        sa.Column("follow_up_type", sa.String(length=80), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("result", sa.Text()),
        sa.Column("next_action", sa.Text()),
        sa.Column("next_follow_up_date", sa.Date()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_follow_ups_lead_id", "follow_ups", ["lead_id"])
    op.create_table(
        "ai_scripts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("lead_id", sa.Integer(), sa.ForeignKey("leads.id", ondelete="CASCADE"), nullable=False),
        sa.Column("scenario", sa.String(length=80), nullable=False),
        sa.Column("wechat_script", sa.Text()),
        sa.Column("phone_script", sa.Text()),
        sa.Column("sms_script", sa.Text()),
        sa.Column("email_subject", sa.String(length=255)),
        sa.Column("email_body", sa.Text()),
        sa.Column("follow_up_script", sa.Text()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_ai_scripts_lead_id", "ai_scripts", ["lead_id"])
    op.create_table(
        "system_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("key", sa.String(length=120), nullable=False),
        sa.Column("value", sa.Text()),
        sa.Column("is_secret", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_system_settings_key", "system_settings", ["key"], unique=True)
    op.create_table(
        "ai_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("agent_name", sa.String(length=120), nullable=False),
        sa.Column("lead_id", sa.Integer(), sa.ForeignKey("leads.id", ondelete="SET NULL")),
        sa.Column("prompt", sa.Text()),
        sa.Column("response", sa.Text()),
        sa.Column("tokens_used", sa.Integer()),
        sa.Column("success", sa.Boolean(), nullable=False),
        sa.Column("error_message", sa.Text()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_ai_logs_agent_name", "ai_logs", ["agent_name"])
    op.create_index("ix_ai_logs_lead_id", "ai_logs", ["lead_id"])


def downgrade() -> None:
    op.drop_table("ai_logs")
    op.drop_table("system_settings")
    op.drop_table("ai_scripts")
    op.drop_table("follow_ups")
    op.drop_table("leads")
    op.drop_table("users")

