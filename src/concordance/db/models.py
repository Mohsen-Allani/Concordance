"""Relational model: six tables (L9).

Relational columns hold what is filtered and compared. JSONB columns hold what is
archived and replayed (raw output of the model, validation report, full detail of
the comparison), so they can change with the prompts without a migration.

Amounts are NUMERIC, never float.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# JSONB on PostgreSQL (production); generic JSON elsewhere, which makes it possible
# to test the application on SQLite.
JsonType = JSON().with_variant(JSONB(), "postgresql")


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))      # bcrypt
    role: Mapped[str] = mapped_column(String(30), default="user")

    analyses: Mapped[list["Analysis"]] = relationship(back_populates="user")


class Analysis(Base):
    __tablename__ = "analyses"

    analysis_id: Mapped[int] = mapped_column(primary_key=True)
    file_name: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),
                                                 server_default=func.now())
    # completed | needs_review | out_of_scope
    status: Mapped[str] = mapped_column(String(30))
    confidence: Mapped[float | None] = mapped_column(Numeric(4, 3))
    page_count: Mapped[int | None] = mapped_column(Integer)
    # Full detail of L8 (products, pairs, axes, ambiguities)
    comparison: Mapped[dict | None] = mapped_column(JsonType)
    # The operator's corrections and matches. `comparison` is the result of applying
    # them: keeping both makes the analysis replayable and the human work auditable.
    revisions: Mapped[dict | None] = mapped_column(JsonType)
    errors: Mapped[list | None] = mapped_column(JsonType)

    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"))

    user: Mapped["User | None"] = relationship(back_populates="analyses")
    documents: Mapped[list["Document"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan")
    results: Mapped[list["Result"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan")
    report: Mapped["Report | None"] = relationship(
        back_populates="analysis", uselist=False, cascade="all, delete-orphan")


class Document(Base):
    __tablename__ = "documents"

    document_id: Mapped[int] = mapped_column(primary_key=True)
    document_type: Mapped[str] = mapped_column(String(10))       # PO | DN | Invoice
    number: Mapped[str | None] = mapped_column(String(80))
    document_date: Mapped[date | None] = mapped_column(Date)
    supplier: Mapped[str | None] = mapped_column(String(200))
    customer: Mapped[str | None] = mapped_column(String(200))
    currency: Mapped[str | None] = mapped_column(String(10))
    is_scanned: Mapped[bool | None] = mapped_column(Boolean)
    verdict: Mapped[str | None] = mapped_column(String(20))      # ok | corrected | review
    confidence: Mapped[float | None] = mapped_column(Numeric(4, 3))
    raw_extraction: Mapped[dict | None] = mapped_column(JsonType)    # output of L5
    validation: Mapped[dict | None] = mapped_column(JsonType)        # report of L7

    analysis_id: Mapped[int] = mapped_column(ForeignKey("analyses.analysis_id"))

    analysis: Mapped["Analysis"] = relationship(back_populates="documents")
    lines: Mapped[list["ProductLine"]] = relationship(
        back_populates="document", cascade="all, delete-orphan")


class ProductLine(Base):
    __tablename__ = "product_lines"

    line_id: Mapped[int] = mapped_column(primary_key=True)
    position: Mapped[int] = mapped_column(Integer)               # order in the document
    reference: Mapped[str | None] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    unit: Mapped[str | None] = mapped_column(String(30))
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    unit_price: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    discount_rate: Mapped[Decimal | None] = mapped_column(Numeric(7, 4))
    amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    # Human correction: the original value stays next to the new one
    corrected: Mapped[bool] = mapped_column(Boolean, default=False)
    original_values: Mapped[dict | None] = mapped_column(JsonType)

    document_id: Mapped[int] = mapped_column(ForeignKey("documents.document_id"))

    document: Mapped["Document"] = relationship(back_populates="lines")


class Result(Base):
    __tablename__ = "results"

    result_id: Mapped[int] = mapped_column(primary_key=True)
    product_key: Mapped[str] = mapped_column(String(40))          # e.g. PO:3
    reference: Mapped[str | None] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    # match | mismatch | ambiguous | missing | extra | not_comparable
    status: Mapped[str] = mapped_column(String(30))
    pairs: Mapped[dict | None] = mapped_column(JsonType)          # pairs and axes

    analysis_id: Mapped[int] = mapped_column(ForeignKey("analyses.analysis_id"))

    analysis: Mapped["Analysis"] = relationship(back_populates="results")


class Report(Base):
    __tablename__ = "reports"

    report_id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),
                                                 server_default=func.now())
    file_path: Mapped[str] = mapped_column(String(500))
    match_count: Mapped[int | None] = mapped_column(Integer)
    mismatch_count: Mapped[int | None] = mapped_column(Integer)
    ambiguous_count: Mapped[int | None] = mapped_column(Integer)

    analysis_id: Mapped[int] = mapped_column(ForeignKey("analyses.analysis_id"),
                                             unique=True)

    analysis: Mapped["Analysis"] = relationship(back_populates="report")
