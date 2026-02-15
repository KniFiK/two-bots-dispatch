"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-02-12
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tg_id", sa.BigInteger(), nullable=False),
        sa.Column("role", sa.Enum("CLIENT", "WORKER", "ADMIN", name="userrole"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("tg_id"),
    )

    op.create_table(
        "clients",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), unique=True),
        sa.Column("name", sa.String(length=255), nullable=True),
        sa.Column("phone", sa.String(length=32), nullable=True),
    )

    op.create_table(
        "workers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), unique=True),
        sa.Column("fio", sa.String(length=255), nullable=False),
        sa.Column("phone", sa.String(length=32), nullable=False),
        sa.Column("dob", sa.Date(), nullable=False),
        sa.Column("citizenship", sa.String(length=32), nullable=False),
        sa.Column("city", sa.String(length=128), nullable=False),
        sa.Column("photo_file_id", sa.String(length=512), nullable=True),
        sa.Column("passport_file_id", sa.String(length=512), nullable=True),

        # FIX: JSONB + default empty array, needed for contains()
        sa.Column(
            "skills",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),

        sa.Column("is_self_employed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("status", sa.Enum("NEW", "ON_REVIEW", "VERIFIED", "BLOCKED", name="workerprofilestatus"), nullable=False),
        sa.Column("xp", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("level", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("rating_avg", sa.Float(), nullable=False, server_default="5"),
        sa.Column("reliability_score", sa.Float(), nullable=False, server_default="1"),
        sa.Column("strikes_count_30d", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_on_shift", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("blocked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "orders",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("client_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("category", sa.Enum("LOADERS", "HANDYMAN", name="ordercategory"), nullable=False),
        sa.Column("address_text", sa.Text(), nullable=False),
        sa.Column("geo_lat", sa.Float(), nullable=True),
        sa.Column("geo_lon", sa.Float(), nullable=True),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_urgent", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("people_count", sa.Integer(), nullable=False),
        sa.Column("hours", sa.Integer(), nullable=False),
        sa.Column("client_rate", sa.Integer(), nullable=False),
        sa.Column("service_fee_per_hour", sa.Integer(), nullable=False),
        sa.Column("worker_rate", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "DRAFT",
                "PENDING_CONFIRM",
                "PUBLISHED",
                "COLLECTING",
                "ASSIGNING",
                "ASSIGNED",
                "EN_ROUTE",
                "ON_SITE",
                "IN_PROGRESS",
                "COMPLETED",
                "PAID_OUT",
                "CANCELLED",
                "FAILED",
                "DISPUTE",
                name="orderstatus",
            ),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "order_responses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id"), nullable=False),
        sa.Column("worker_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("response_type", sa.Enum("SOLO", "DUO", "QUESTION", name="orderresponsetype"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("order_id", "worker_user_id", name="uq_response_order_worker"),
    )

    op.create_table(
        "assignments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id"), nullable=False),
        sa.Column("worker_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("role", sa.Enum("MAIN", "RESERVE", "COORDINATOR", name="assignmentrole"), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column(
            "status",
            sa.Enum("ASSIGNED", "DECLINED", "EN_ROUTE", "ON_SITE", "COMPLETED", "NO_SHOW", name="assignmentstatus"),
            nullable=False,
        ),
    )

    op.create_table(
        "order_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id"), nullable=False),
        sa.Column("type", sa.String(length=64), nullable=False),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "strikes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("worker_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id"), nullable=True),
        sa.Column("type", sa.Enum("NO_SHOW", name="striketype"), nullable=False),
        sa.Column("penalty_paid", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "payouts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id"), nullable=False),
        sa.Column("worker_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("amount", sa.Numeric(10, 2), nullable=False),
        sa.Column("status", sa.Enum("PENDING", "PAID", name="payoutstatus"), nullable=False),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("manager_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
    )


def downgrade() -> None:
    for table in ["payouts", "strikes", "order_events", "assignments", "order_responses", "orders", "workers", "clients", "users"]:
        op.drop_table(table)
