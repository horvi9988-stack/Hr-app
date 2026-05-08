import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (
        UniqueConstraint("job_id", "candidate_id", name="uq_job_candidate"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("jobs.id"), nullable=False
    )
    candidate_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("candidates.id"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="applied"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    job: Mapped["Job"] = relationship("Job", back_populates="applications", lazy="selectin")
    candidate: Mapped["Candidate"] = relationship(
        "Candidate", back_populates="applications", lazy="selectin"
    )
    interview_session: Mapped["InterviewSession | None"] = relationship(
        "InterviewSession", back_populates="application", uselist=False, lazy="selectin"
    )
    evaluation: Mapped["Evaluation | None"] = relationship(
        "Evaluation", back_populates="application", uselist=False, lazy="selectin"
    )
