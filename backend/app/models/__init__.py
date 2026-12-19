"""ORM models.

Import this package before using or autogenerating the schema so that every
model is registered on ``Base.metadata``.
"""

from app.models.company import Company
from app.models.conversation import Conversation
from app.models.knowledge_chunk import KnowledgeChunk
from app.models.knowledge_document import KnowledgeDocument
from app.models.login_rate_limit import LoginRateLimit
from app.models.message import Message
from app.models.ticket import Ticket
from app.models.user import User

__all__ = [
    "Company",
    "Conversation",
    "KnowledgeChunk",
    "KnowledgeDocument",
    "LoginRateLimit",
    "Message",
    "Ticket",
    "User",
]
