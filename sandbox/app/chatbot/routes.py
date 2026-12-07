"""
Chat API Routes — Endpoints for the predictive RAG chatbot.
"""
import os
import sys
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from app.db.database import get_db
from app.db.schemas import User, ChatMessage
from app.admin.auth import get_current_user
from app.chatbot.rag import generate_rag_response

router = APIRouter(prefix="/api/chat", tags=["Chatbot"])


# ─── Schemas ──────────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    platform_filter: Optional[str] = None
    top_k: int = 30


class ChatResponse(BaseModel):
    response: str
    sources: list[dict]
    session_id: str
    sources_count: int
    duration_ms: int


# ─── Endpoints ────────────────────────────────────────────────────────────────

@router.post("/", response_model=ChatResponse)
async def chat(
    data: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Send a query to the predictive intelligence chatbot."""
    session_id = data.session_id or str(uuid.uuid4())

    # Save user message
    user_msg = ChatMessage(
        session_id=session_id,
        user_id=current_user.id,
        role="user",
        content=data.message,
    )
    db.add(user_msg)

    # Generate RAG response
    result = await generate_rag_response(
        query=data.message,
        platform_filter=data.platform_filter,
        top_k=data.top_k,
    )

    # Save assistant response
    assistant_msg = ChatMessage(
        session_id=session_id,
        user_id=current_user.id,
        role="assistant",
        content=result["response"],
        sources=result["sources"],
    )
    db.add(assistant_msg)
    await db.commit()

    return ChatResponse(
        response=result["response"],
        sources=result["sources"],
        session_id=session_id,
        sources_count=result["sources_count"],
        duration_ms=result["duration_ms"],
    )


@router.get("/history/{session_id}")
async def get_chat_history(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get chat history for a session."""
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .where(ChatMessage.user_id == current_user.id)
        .order_by(ChatMessage.created_at)
    )
    messages = result.scalars().all()

    return [
        {
            "role": msg.role,
            "content": msg.content,
            "sources": msg.sources,
            "created_at": msg.created_at.isoformat(),
        }
        for msg in messages
    ]


@router.get("/sessions")
async def list_sessions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all chat sessions for the current user."""
    from sqlalchemy import distinct, func

    result = await db.execute(
        select(
            ChatMessage.session_id,
            func.min(ChatMessage.created_at).label("started_at"),
            func.count(ChatMessage.id).label("message_count"),
        )
        .where(ChatMessage.user_id == current_user.id)
        .group_by(ChatMessage.session_id)
        .order_by(func.min(ChatMessage.created_at).desc())
    )

    sessions = result.all()
    return [
        {
            "session_id": s.session_id,
            "started_at": s.started_at.isoformat() if s.started_at else "",
            "message_count": s.message_count,
        }
        for s in sessions
    ]
