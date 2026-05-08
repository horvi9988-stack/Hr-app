import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class InterviewSession(Base):
    __tablename__ = "interview_sessions"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    application_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("applications.id"), nullable=False, unique=True
    )
    token: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True, default=lambda: uuid.uuid4().hex
    )
    channel: Mapped[str] = mapped_column(
        String(10), nullable=False, default="chat"
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="not_started"
    )
    question_plan: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON
    current_question_index: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    max_questions: Mapped[int] = mapped_column(Integer, nullable=False, default=8)

    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    application: Mapped["Application"] = relationship(
        "Application", back_populates="interview_session", lazy="selectin"
    )
    messages: Mapped[list["InterviewMessage"]] = relationship(
        "InterviewMessage",
        back_populates="session",
        order_by="InterviewMessage.order",
        lazy="selectin",
    )


class InterviewMessage(Base):
    __tablename__ = "interview_messages"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("interview_sessions.id"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # "ai" or "candidate"
    content: Mapped[str] = mapped_column(Text, nullable=False)
    voice_duration_seconds: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )
    order: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    session: Mapped["InterviewSession"] = relationship(
        "InterviewSession", back_populates="messages"
    )
