"""Pydantic schemas describing request and response payloads."""

from app.schemas.auth import AuthResponse, LoginRequest, MeResponse, SignupRequest
from app.schemas.company import CompanyCreate, CompanyRead, CompanyUpdate
from app.schemas.conversation import (
    ConversationCreate,
    ConversationRead,
    ConversationStatus,
    ConversationUpdate,
)
from app.schemas.knowledge_document import (
    DocumentStatus,
    KnowledgeDocumentCreate,
    KnowledgeDocumentRead,
    KnowledgeDocumentUpdate,
    KnowledgeDocumentUpload,
)
from app.schemas.message import (
    MessageCreate,
    MessageRead,
    MessageSend,
    MessageUpdate,
    SenderType,
)
from app.schemas.ticket import (
    TicketCreate,
    TicketPriority,
    TicketRead,
    TicketStatus,
    TicketUpdate,
)
from app.schemas.user import UserCreate, UserRead, UserRole, UserUpdate

__all__ = [
    "AuthResponse",
    "LoginRequest",
    "MeResponse",
    "SignupRequest",
    "CompanyCreate",
    "CompanyRead",
    "CompanyUpdate",
    "ConversationCreate",
    "ConversationRead",
    "ConversationStatus",
    "ConversationUpdate",
    "DocumentStatus",
    "KnowledgeDocumentCreate",
    "KnowledgeDocumentRead",
    "KnowledgeDocumentUpdate",
    "KnowledgeDocumentUpload",
    "MessageCreate",
    "MessageRead",
    "MessageSend",
    "MessageUpdate",
    "SenderType",
    "TicketCreate",
    "TicketPriority",
    "TicketRead",
    "TicketStatus",
    "TicketUpdate",
    "UserCreate",
    "UserRead",
    "UserRole",
    "UserUpdate",
]
