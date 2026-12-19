"""Portable SQLite-first models (separate Base from the PostgreSQL chain; see ADR-0016).
Every domain row carries tenant_id. Source transaction rows are never updated; corrections
live in transaction_corrections."""
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, String, UniqueConstraint, Text, Integer
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from app.local.config import LOCAL_TENANT_ID
from app.local.db import DecimalText


def _id() -> str: return str(uuid.uuid4())
def _now() -> datetime: return datetime.now(timezone.utc)


class LocalBase(DeclarativeBase):
    pass


class User(LocalBase):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(String(36), default=LOCAL_TENANT_ID, index=True)
    username: Mapped[str] = mapped_column(String(80), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    failed_logins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AuthSession(LocalBase):
    __tablename__ = "auth_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)  # sha256 of token; raw token never stored
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    csrf_token: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Account(LocalBase):
    __tablename__ = "accounts"
    __table_args__ = (CheckConstraint("kind IN ('bank','credit_card','cash','investment','property','mortgage')", name="ck_account_kind"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(String(36), default=LOCAL_TENANT_ID, index=True)
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(20))
    currency: Mapped[str] = mapped_column(String(3), default="CAD")
    opening_balance: Mapped[Decimal] = mapped_column(DecimalText, default=Decimal("0"))


class ImportBatch(LocalBase):
    __tablename__ = "import_batches"
    __table_args__ = (UniqueConstraint("tenant_id", "account_id", "file_sha256", name="uq_import_file_once"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(String(36), default=LOCAL_TENANT_ID)
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"))
    file_sha256: Mapped[str] = mapped_column(String(64))
    filename: Mapped[str] = mapped_column(String(255))
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Transaction(LocalBase):
    """Immutable source record (amount > 0 inflow, < 0 outflow)."""
    __tablename__ = "transactions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(String(36), default=LOCAL_TENANT_ID, index=True)
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"), index=True)
    batch_id: Mapped[str | None] = mapped_column(ForeignKey("import_batches.id"), nullable=True)
    day: Mapped[date] = mapped_column(Date, index=True)
    amount: Mapped[Decimal] = mapped_column(DecimalText)
    description: Mapped[str] = mapped_column(String(500), default="")
    external_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    raw_json: Mapped[str | None] = mapped_column(Text, nullable=True)   # original imported values


class TransactionCorrection(LocalBase):
    __tablename__ = "transaction_corrections"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(String(36), default=LOCAL_TENANT_ID)
    transaction_id: Mapped[str] = mapped_column(ForeignKey("transactions.id"), unique=True)
    category: Mapped[str | None] = mapped_column(String(80), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_transfer: Mapped[bool] = mapped_column(default=False)


class AuditLog(LocalBase):
    __tablename__ = "audit_log"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(String(36), default=LOCAL_TENANT_ID)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    actor: Mapped[str] = mapped_column(String(80))
    action: Mapped[str] = mapped_column(String(80))
    detail: Mapped[str] = mapped_column(String(500), default="")   # never put secrets or full financial data here


class CategoryRule(LocalBase):
    __tablename__ = "category_rules"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(String(36), default=LOCAL_TENANT_ID)
    priority: Mapped[int] = mapped_column(Integer, default=100)
    keyword: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(80))


class Budget(LocalBase):
    __tablename__ = "budgets"
    __table_args__ = (UniqueConstraint("tenant_id", "category", name="uq_budget_category"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(String(36), default=LOCAL_TENANT_ID)
    category: Mapped[str] = mapped_column(String(80))
    monthly_amount: Mapped[Decimal] = mapped_column(DecimalText)


class Document(LocalBase):
    """Vault metadata. The encrypted blob lives on disk under the data dir; originals are never altered."""
    __tablename__ = "documents"
    __table_args__ = (UniqueConstraint("tenant_id", "sha256", name="uq_document_sha"),
                      CheckConstraint("status IN ('imported','extracted','approved','rejected')", name="ck_doc_status"))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(String(36), default=LOCAL_TENANT_ID, index=True)
    filename: Mapped[str] = mapped_column(String(255))
    ext: Mapped[str] = mapped_column(String(8))
    sha256: Mapped[str] = mapped_column(String(64))
    size_bytes: Mapped[int] = mapped_column(Integer)
    classification: Mapped[str] = mapped_column(String(40), default="unclassified")
    status: Mapped[str] = mapped_column(String(12), default="imported")
    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)   # untrusted data for user review
    retention_until: Mapped[date | None] = mapped_column(Date, nullable=True)   # retention control: no deletion before this date
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Property(LocalBase):
    __tablename__ = "properties"
    __table_args__ = (CheckConstraint("kind IN ('principal','rental')", name="ck_property_kind"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(String(36), default=LOCAL_TENANT_ID, index=True)
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(10))
    purchase_price: Mapped[Decimal] = mapped_column(DecimalText)
    purchase_date: Mapped[date] = mapped_column(Date)
    current_value: Mapped[Decimal] = mapped_column(DecimalText)
    valued_on: Mapped[date] = mapped_column(Date)


class Mortgage(LocalBase):
    __tablename__ = "mortgages"
    __table_args__ = (CheckConstraint("rate_type IN ('fixed','variable')", name="ck_mortgage_rate_type"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(String(36), default=LOCAL_TENANT_ID)
    property_id: Mapped[str] = mapped_column(ForeignKey("properties.id"), index=True)
    original_principal: Mapped[Decimal] = mapped_column(DecimalText)
    annual_rate: Mapped[Decimal] = mapped_column(DecimalText)
    rate_type: Mapped[str] = mapped_column(String(8))
    amort_years: Mapped[int] = mapped_column(Integer)
    frequency: Mapped[str] = mapped_column(String(24), default="monthly")
    start_date: Mapped[date] = mapped_column(Date)
    term_end: Mapped[date] = mapped_column(Date)       # renewal date


class RentalEntry(LocalBase):
    __tablename__ = "rental_entries"
    __table_args__ = (CheckConstraint("kind IN ('income','expense')", name="ck_rental_kind"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(String(36), default=LOCAL_TENANT_ID)
    property_id: Mapped[str] = mapped_column(ForeignKey("properties.id"), index=True)
    day: Mapped[date] = mapped_column(Date)
    kind: Mapped[str] = mapped_column(String(8))
    description: Mapped[str] = mapped_column(String(300), default="")
    amount: Mapped[Decimal] = mapped_column(DecimalText)
    user_class: Mapped[str | None] = mapped_column(String(30), nullable=True)


class InvestmentAccountInfo(LocalBase):
    __tablename__ = "investment_account_info"
    __table_args__ = (CheckConstraint("tax_type IN ('TFSA','RRSP','FHSA','NONREG','OTHER')", name="ck_inv_tax_type"),)
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), default=LOCAL_TENANT_ID)
    tax_type: Mapped[str] = mapped_column(String(8))
    broker: Mapped[str] = mapped_column(String(40), default="")


class InvestmentEvent(LocalBase):
    __tablename__ = "investment_events"
    __table_args__ = (CheckConstraint("kind IN ('buy','sell','reinvest','roc','split','dividend','interest','fee')", name="ck_inv_kind"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(String(36), default=LOCAL_TENANT_ID)
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"), index=True)
    symbol: Mapped[str] = mapped_column(String(20))
    kind: Mapped[str] = mapped_column(String(12))
    day: Mapped[date] = mapped_column(Date)
    quantity: Mapped[Decimal] = mapped_column(DecimalText, default=Decimal("0"))
    amount: Mapped[Decimal] = mapped_column(DecimalText, default=Decimal("0"))
    fees: Mapped[Decimal] = mapped_column(DecimalText, default=Decimal("0"))
    ratio: Mapped[Decimal] = mapped_column(DecimalText, default=Decimal("1"))


class Goal(LocalBase):
    __tablename__ = "goals"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(String(36), default=LOCAL_TENANT_ID)
    name: Mapped[str] = mapped_column(String(120))
    target_amount: Mapped[Decimal] = mapped_column(DecimalText)
    current_amount: Mapped[Decimal] = mapped_column(DecimalText, default=Decimal("0"))
    monthly_contribution: Mapped[Decimal] = mapped_column(DecimalText, default=Decimal("0"))
    target_date: Mapped[date] = mapped_column(Date)


class RecurringBill(LocalBase):
    """User-confirmed recurring bill (detect_recurring only proposes candidates)."""
    __tablename__ = "recurring_bills"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(String(36), default=LOCAL_TENANT_ID)
    description: Mapped[str] = mapped_column(String(200))
    amount: Mapped[Decimal] = mapped_column(DecimalText)
    next_due: Mapped[date] = mapped_column(Date)
    every_days: Mapped[int] = mapped_column(Integer, default=30)


class AiConsent(LocalBase):
    """Per-provider, per-category consent to send data to a CLOUD provider. Empty by default; local Ollama needs none."""
    __tablename__ = "ai_consents"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(String(36), default=LOCAL_TENANT_ID)
    provider: Mapped[str] = mapped_column(String(20))
    categories: Mapped[str] = mapped_column(String(200))     # comma-separated
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
