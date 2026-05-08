from datetime import datetime

from pydantic import BaseModel, ConfigDict


class InterviewSessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    application_id: str
    token: str
    channel: str
    status: str
    current_question_index: int
    max_questions: int
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime


class InterviewMessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: str
    role: str
    content: str
    voice_duration_seconds: float | None = None
    order: int
    created_at: datetime


class InterviewMessageCreate(BaseModel):
    content: str


class InterviewStartResponse(BaseModel):
    session: InterviewSessionRead
    first_message: InterviewMessageRead


class InterviewTurnResponse(BaseModel):
    ai_message: InterviewMessageRead
    is_complete: bool
    progress: float
    questions_remaining: int


class InterviewTranscript(BaseModel):
    session: InterviewSessionRead
    messages: list[InterviewMessageRead]
