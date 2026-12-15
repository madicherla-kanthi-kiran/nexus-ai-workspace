from collections import defaultdict
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import ApiKey, ChatSession, Document, DocumentChunk, UsageEvent, User, WorkspaceMember
from app.security import assert_workspace_role, get_current_user

router = APIRouter(prefix="/api/workspaces/{workspace_id}/analytics", tags=["analytics"])


@router.get("")
def workspace_analytics(
    workspace_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    assert_workspace_role(db, workspace_id, current_user.id, "viewer")

    doc_count = db.query(Document).filter(Document.workspace_id == workspace_id).count()
    chunk_count = db.query(DocumentChunk).filter(DocumentChunk.workspace_id == workspace_id).count()
    session_count = db.query(ChatSession).filter(ChatSession.workspace_id == workspace_id).count()
    member_count = db.query(WorkspaceMember).filter(WorkspaceMember.workspace_id == workspace_id).count()
    active_keys = (
        db.query(ApiKey)
        .filter(ApiKey.workspace_id == workspace_id, ApiKey.is_revoked.is_(False))
        .count()
    )

    events = (
        db.query(UsageEvent)
        .filter(UsageEvent.workspace_id == workspace_id)
        .order_by(UsageEvent.created_at.asc())
        .all()
    )
    chat_events = [e for e in events if e.event_type == "chat"]
    search_events = [e for e in events if e.event_type == "search"]
    ingest_events = [e for e in events if e.event_type == "ingest"]

    grounded_chats = sum(1 for e in chat_events if e.grounded)
    grounded_rate = round((grounded_chats / len(chat_events)) * 100.0, 1) if chat_events else 100.0
    latencies = [e.latency_ms for e in chat_events + search_events if e.latency_ms >= 0]
    avg_latency_ms = round(sum(latencies) / len(latencies), 2) if latencies else 0.0
    total_tokens = sum(e.tokens_processed for e in events)

    by_day: dict[str, dict[str, int]] = defaultdict(lambda: {"chat": 0, "search": 0, "ingest": 0})
    for ev in events:
        day_str = ev.created_at.strftime("%Y-%m-%d")
        if ev.event_type in by_day[day_str]:
            by_day[day_str][ev.event_type] += 1

    series = [
        {"date": day, **counts}
        for day, counts in sorted(by_day.items())
    ]

    docs = db.query(Document).filter(Document.workspace_id == workspace_id).order_by(Document.chunk_count.desc()).limit(5).all()
    top_documents = [
        {"id": d.id, "title": d.title, "chunks": d.chunk_count, "chars": d.char_count}
        for d in docs
    ]

    return {
        "summary": {
            "documents": doc_count,
            "chunks": chunk_count,
            "sessions": session_count,
            "members": member_count,
            "active_api_keys": active_keys,
            "chat_queries": len(chat_events),
            "search_queries": len(search_events),
            "ingests": len(ingest_events),
            "grounded_rate_pct": grounded_rate,
            "avg_latency_ms": avg_latency_ms,
            "total_tokens_processed": total_tokens,
        },
        "daily_series": series,
        "top_documents": top_documents,
    }
