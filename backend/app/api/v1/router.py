"""Aggregate router for API v1.

Feature routers (auth, conversations, chat, knowledge base) are mounted here as
they are implemented. Health is intentionally mounted at the application root
instead, so monitors can reach it without knowing the API version.
"""

from fastapi import APIRouter

from app.api.v1.routes import (
    auth,
    conversations,
    knowledge_documents,
    tickets,
    users,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(conversations.router)
api_router.include_router(knowledge_documents.router)
api_router.include_router(tickets.router)
api_router.include_router(users.router)
