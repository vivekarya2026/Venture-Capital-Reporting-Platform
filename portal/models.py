"""
SQLAlchemy ORM models for the K Street portal.

Entities: Investor, Deal, Commitment, Quarter, Statement, MagicLink, AuditLog
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class Investor(Base):
    __tablename__ = "investors"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    # Nullable: the real workbook carries no email. Emailless investors are
    # PDF-only (delivery via the uploaded email sheet); no magic-link login.
    email: Mapped[str | None] = mapped_column(String(200), nullable=True, unique=True, index=True)
    entity_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    commitments: Mapped[list["Commitment"]] = relationship(back_populates="investor")
    magic_links: Mapped[list["MagicLink"]] = relationship(back_populates="investor")
    statements: Mapped[list["Statement"]] = relationship(back_populates="investor")


class Deal(Base):
    __tablename__ = "deals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    company: Mapped[str] = mapped_column(String(200), nullable=False, unique=True, index=True)
    deal_date: Mapped[str | None] = mapped_column(String(20), nullable=True)
    stage: Mapped[str | None] = mapped_column(String(80), nullable=True)
    spv_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    industry: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str | None] = mapped_column(String(80), nullable=True)
    total_invested: Mapped[float] = mapped_column(Float)
    residual_value: Mapped[float] = mapped_column(Float)
    total_distributions: Mapped[float] = mapped_column(Float)
    cashflows_json: Mapped[str | None] = mapped_column(Text, nullable=True)  # [[year, amount], ...]
    irr_provided: Mapped[float | None] = mapped_column(Float, nullable=True)
    moic_provided: Mapped[float | None] = mapped_column(Float, nullable=True)
    gross_irr: Mapped[float] = mapped_column(Float)   # computed
    gross_moic: Mapped[float] = mapped_column(Float)  # computed
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    commitments: Mapped[list["Commitment"]] = relationship(back_populates="deal")


class Commitment(Base):
    """A single investor's commitment to a single deal."""
    __tablename__ = "commitments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    investor_id: Mapped[str] = mapped_column(ForeignKey("investors.id"), nullable=False, index=True)
    deal_id: Mapped[str] = mapped_column(ForeignKey("deals.id"), nullable=False, index=True)
    commitment: Mapped[float] = mapped_column(Float, nullable=False)
    pct_of_entity: Mapped[float | None] = mapped_column(Float, nullable=True)
    security_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    entity_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str | None] = mapped_column(String(120), nullable=True)
    deal_fee: Mapped[float | None] = mapped_column(Float, nullable=True)  # disclosed, not netted
    # Deprecated (no fee/carry netting in the new methodology); kept nullable for
    # one migration cycle so existing rows don't break.
    management_fee_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    carry_pct: Mapped[float | None] = mapped_column(Float, nullable=True)

    investor: Mapped["Investor"] = relationship(back_populates="commitments")
    deal: Mapped["Deal"] = relationship(back_populates="commitments")


class Quarter(Base):
    """A reporting period. Publishing flips is_published=True, granting investor access."""
    __tablename__ = "quarters"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    label: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)  # e.g. "Q4 2025"
    as_of_date: Mapped[str] = mapped_column(String(20))                          # "2025-12-31"
    vintage_year: Mapped[int | None] = mapped_column(nullable=True)              # 2022 for now
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    workbook_path: Mapped[str] = mapped_column(String(500))
    syndicate_pdf_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    statements: Mapped[list["Statement"]] = relationship(back_populates="quarter")


class Statement(Base):
    """
    A generated investor statement PDF for a specific quarter.
    The pdf_path points to an encrypted file in the output directory.
    Access is enforced server-side: only the owning investor may retrieve it.
    """
    __tablename__ = "statements"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    investor_id: Mapped[str] = mapped_column(ForeignKey("investors.id"), nullable=False, index=True)
    quarter_id: Mapped[str] = mapped_column(ForeignKey("quarters.id"), nullable=False, index=True)
    pdf_path: Mapped[str] = mapped_column(String(500))
    generated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    investor: Mapped["Investor"] = relationship(back_populates="statements")
    quarter: Mapped["Quarter"] = relationship(back_populates="statements")


class MagicLink(Base):
    """
    Single-use, short-lived authentication token for passwordless login.
    Token is stored hashed. is_used is flipped on first redemption.
    """
    __tablename__ = "magic_links"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    investor_id: Mapped[str] = mapped_column(ForeignKey("investors.id"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    is_used: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    investor: Mapped["Investor"] = relationship(back_populates="magic_links")


class AuditLog(Base):
    """Immutable record of operator actions and generation runs."""
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    actor: Mapped[str] = mapped_column(String(200))           # "operator" or investor email
    quarter_id: Mapped[str | None] = mapped_column(ForeignKey("quarters.id"), nullable=True)
    detail: Mapped[str | None] = mapped_column(Text, nullable=True)   # JSON blob
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)


class LLMConfig(Base):
    """
    The active LLM provider configuration, set from Settings. Singleton by
    convention (one is_active row). The API key is stored ONLY as Fernet
    ciphertext and is never serialized into any response, log, or report.
    """
    __tablename__ = "llm_configs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    provider: Mapped[str] = mapped_column(String(40), default="local")  # local|openai|anthropic|google
    base_url: Mapped[str] = mapped_column(String(300))
    model: Mapped[str] = mapped_column(String(120))
    encrypted_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Tavily web-search key, Fernet-encrypted at rest like encrypted_key. Optional.
    tavily_encrypted_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    def __repr__(self) -> str:  # never leak the keys
        return (
            f"<LLMConfig provider={self.provider!r} model={self.model!r} "
            f"key_set={self.encrypted_key is not None} "
            f"tavily_key_set={self.tavily_encrypted_key is not None}>"
        )


class Run(Base):
    """A generation run: counts, the residual convention, and advisory flags."""
    __tablename__ = "runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(String(40), index=True)
    quarter_id: Mapped[str | None] = mapped_column(ForeignKey("quarters.id"), nullable=True)
    residual_convention: Mapped[str] = mapped_column(String(20), default="year_end")
    all_clear: Mapped[bool] = mapped_column(Boolean, default=True)
    investors_generated: Mapped[int] = mapped_column(default=0)
    reconciliation_flags_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_flags_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)


class ReportArtifact(Base):
    """A generated PDF (investor or syndicate) plus its narrative text."""
    __tablename__ = "report_artifacts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    run_id: Mapped[str | None] = mapped_column(String(40), index=True, nullable=True)
    quarter_id: Mapped[str | None] = mapped_column(ForeignKey("quarters.id"), nullable=True)
    investor_id: Mapped[str | None] = mapped_column(ForeignKey("investors.id"), nullable=True)
    artifact_type: Mapped[str] = mapped_column(String(20))  # "investor" | "syndicate"
    pdf_path: Mapped[str] = mapped_column(String(500))
    narrative_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class BatchJob(Base):
    """Durable progress record for a batch generation (polled by the SPA)."""
    __tablename__ = "batch_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    quarter_id: Mapped[str | None] = mapped_column(ForeignKey("quarters.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)  # queued|running|done|failed
    total: Mapped[int] = mapped_column(default=0)
    completed: Mapped[int] = mapped_column(default=0)
    failed_count: Mapped[int] = mapped_column(default=0)
    failures_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    zip_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    ai_skipped: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class EmailSendJob(Base):
    """Durable progress record for an email-delivery batch (polled by the SPA)."""
    __tablename__ = "email_send_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    quarter_id: Mapped[str | None] = mapped_column(ForeignKey("quarters.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)
    total: Mapped[int] = mapped_column(default=0)
    sent: Mapped[int] = mapped_column(default=0)
    failed: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class EmailDelivery(Base):
    """One report's delivery: matched/sent/failed status for confirm-before-send."""
    __tablename__ = "email_deliveries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    job_id: Mapped[str | None] = mapped_column(ForeignKey("email_send_jobs.id"), nullable=True, index=True)
    quarter_id: Mapped[str | None] = mapped_column(ForeignKey("quarters.id"), nullable=True)
    investor_name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str | None] = mapped_column(String(200), nullable=True)
    pdf_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="matched")  # matched|no_email|queued|sent|failed
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempts: Mapped[int] = mapped_column(default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())
