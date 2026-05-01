from sqlmodel import SQLModel, Field, create_engine, Session, select
from datetime import datetime
from typing import Optional
import os

class ChatSession(SQLModel, table=True):
    __tablename__ = "chat_sessions"
    id: Optional[int] = Field(default=None, primary_key=True)
    session_id: str = Field(index=True)
    platform: str = Field(default="website")  # website, whatsapp, email
    customer_name: Optional[str] = None
    customer_email: Optional[str] = None
    product_interest: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

class ChatMessage(SQLModel, table=True):
    __tablename__ = "chat_messages"
    id: Optional[int] = Field(default=None, primary_key=True)
    session_id: str = Field(index=True)
    role: str  # user / assistant
    content: str
    product_detected: Optional[str] = None
    needs_approval: bool = Field(default=False)
    approved: bool = Field(default=False)
    platform: str = Field(default="website")
    created_at: datetime = Field(default_factory=datetime.utcnow)

class EmailDraft(SQLModel, table=True):
    __tablename__ = "email_drafts"
    id: Optional[int] = Field(default=None, primary_key=True)
    from_email: str
    subject: str
    original_message: str
    ai_draft_reply: str
    status: str = Field(default="pending")  # pending / approved / sent / rejected
    created_at: datetime = Field(default_factory=datetime.utcnow)

# SQLite for dev (Supabase for prod)
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./fatima_ai.db")
engine = create_engine(DATABASE_URL, echo=False)

def create_db():
    SQLModel.metadata.create_all(engine)

def get_session():
    with Session(engine) as session:
        yield session
