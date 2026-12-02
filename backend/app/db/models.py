from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def utc_now() -> datetime:
    return datetime.now(UTC)


class TaskRunRecord(Base):
    __tablename__ = "task_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    instruction: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="planned", nullable=False)
    ai_provider: Mapped[str] = mapped_column(String(32), default="rule_based", nullable=False)
    dry_run: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approval_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    files_affected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    edges_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    intent_analysis_json: Mapped[str] = mapped_column(Text, default="", nullable=False)
    semantic_network_json: Mapped[str] = mapped_column(Text, default="", nullable=False)
    recovery_attempts_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    steps: Mapped[list["PlanStepRecord"]] = relationship(
        back_populates="task_run",
        cascade="all, delete-orphan",
        order_by="PlanStepRecord.order_index",
    )
    logs: Mapped[list["ActionLogRecord"]] = relationship(
        back_populates="task_run",
        cascade="all, delete-orphan",
        order_by="ActionLogRecord.id",
    )
    verification: Mapped["VerificationReportRecord | None"] = relationship(
        back_populates="task_run",
        cascade="all, delete-orphan",
        uselist=False,
    )


class PlanStepRecord(Base):
    __tablename__ = "plan_steps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_run_id: Mapped[str] = mapped_column(ForeignKey("task_runs.id"), nullable=False)
    step_key: Mapped[str] = mapped_column(String(64), nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    params_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    depends_on_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    expected_outcome: Mapped[str] = mapped_column(Text, default="", nullable=False)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="planned", nullable=False)

    task_run: Mapped["TaskRunRecord"] = relationship(back_populates="steps")


class ActionLogRecord(Base):
    __tablename__ = "action_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_run_id: Mapped[str] = mapped_column(ForeignKey("task_runs.id"), nullable=False)
    step_key: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    level: Mapped[str] = mapped_column(String(16), default="INFO", nullable=False)
    success: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    dry_run: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    details_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    task_run: Mapped["TaskRunRecord"] = relationship(back_populates="logs")


class VerificationReportRecord(Base):
    __tablename__ = "verification_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_run_id: Mapped[str] = mapped_column(
        ForeignKey("task_runs.id"), nullable=False, unique=True
    )
    passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    checks_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    task_run: Mapped["TaskRunRecord"] = relationship(back_populates="verification")
