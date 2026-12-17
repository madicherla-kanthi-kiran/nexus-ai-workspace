import json
import time
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import ApiKey, ChatMessage, ChatSession, Document, DocumentChunk, UsageEvent, User
from app.rag import ChunkRecord, hybrid_search, parse_embedding, synthesize_grounded_answer
from app.schemas import (
    ChatMessageOut,
    ChatRequest,
    ChatResponse,
    CitationOut,
    SessionCreate,
    SessionOut,
)
from app.security import assert_workspace_role, get_current_user, resolve_chat_actor

router = APIRouter(prefix="/api/workspaces/{workspace_id}", tags=["chat"])


def _serialize_message(msg: ChatMessage) -> ChatMessageOut:
    try:
        raw_cites = json.loads(msg.citations_json or "[]")
    except json.JSONDecodeError:
        raw_cites = []
    return ChatMessageOut(
        id=msg.id,
        role=msg.role,
        content=msg.content,
        citations=[CitationOut(**c) for c in raw_cites],
        grounded=msg.grounded,
        latency_ms=msg.latency_ms,
        created_at=msg.created_at,
    )


def _execute_grounded_chat(
    workspace_id: int,
    payload: ChatRequest,
    user: User | None,
    db: Session,
) -> tuple[int, ChatMessage, ChatMessage, str]:
    started = time.perf_counter()

    if payload.session_id is not None:
        session = (
            db.query(ChatSession)
            .filter(ChatSession.id == payload.session_id, ChatSession.workspace_id == workspace_id)
            .first()
        )
        if not session:
            raise HTTPException(status_code=404, detail="Chat session not found")
    else:
        session = ChatSession(
            workspace_id=workspace_id,
            user_id=user.id if user else None,
            title=payload.query[:72],
        )
        db.add(session)
        db.flush()

    rows = (
        db.query(DocumentChunk, Document.title)
        .join(Document, DocumentChunk.document_id == Document.id)
        .filter(DocumentChunk.workspace_id == workspace_id)
        .all()
    )
    records = [
        ChunkRecord(
            chunk_id=chunk.id,
            document_id=chunk.document_id,
            document_title=doc_title,
            chunk_index=chunk.chunk_index,
            content=chunk.content,
            embedding=parse_embedding(chunk.embedding_json),
        )
        for chunk, doc_title in rows
    ]

    hits = hybrid_search(payload.query, records, top_k=payload.top_k)
    answer_text, citations, grounded, synthesis_mode = synthesize_grounded_answer(
        payload.query,
        hits,
        use_local_llm=payload.use_local_llm,
    )
    elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)

    user_msg = ChatMessage(
        session_id=session.id,
        role="user",
        content=payload.query,
        citations_json="[]",
        grounded=True,
        latency_ms=0.0,
    )
    assistant_msg = ChatMessage(
        session_id=session.id,
        role="assistant",
        content=answer_text,
        citations_json=json.dumps(citations),
        grounded=grounded,
        latency_ms=elapsed_ms,
    )
    db.add(user_msg)
    db.add(assistant_msg)
    db.add(
        UsageEvent(
            workspace_id=workspace_id,
            event_type="chat",
            grounded=grounded,
            tokens_processed=len(payload.query.split()) + len(answer_text.split()),
            latency_ms=elapsed_ms,
            meta_json=json.dumps({"mode": synthesis_mode, "citations": len(citations)}),
        )
    )
    db.commit()
    db.refresh(user_msg)
    db.refresh(assistant_msg)
    return session.id, user_msg, assistant_msg, synthesis_mode


@router.get("/sessions", response_model=list[SessionOut])
def list_sessions(
    workspace_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[SessionOut]:
    assert_workspace_role(db, workspace_id, current_user.id, "viewer")
    sessions = (
        db.query(ChatSession)
        .filter(ChatSession.workspace_id == workspace_id)
        .order_by(ChatSession.created_at.desc())
        .all()
    )
    return [
        SessionOut(
            id=s.id,
            workspace_id=s.workspace_id,
            title=s.title,
            created_at=s.created_at,
            message_count=len(s.messages),
        )
        for s in sessions
    ]


@router.post("/sessions", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
def create_session(
    workspace_id: int,
    payload: SessionCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SessionOut:
    assert_workspace_role(db, workspace_id, current_user.id, "viewer")
    session = ChatSession(workspace_id=workspace_id, user_id=current_user.id, title=payload.title)
    db.add(session)
    db.commit()
    db.refresh(session)
    return SessionOut(
        id=session.id,
        workspace_id=session.workspace_id,
        title=session.title,
        created_at=session.created_at,
        message_count=0,
    )


@router.get("/sessions/{session_id}/messages", response_model=list[ChatMessageOut])
def get_session_messages(
    workspace_id: int,
    session_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[ChatMessageOut]:
    assert_workspace_role(db, workspace_id, current_user.id, "viewer")
    session = (
        db.query(ChatSession)
        .filter(ChatSession.id == session_id, ChatSession.workspace_id == workspace_id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Chat session not found")
    return [_serialize_message(m) for m in session.messages]


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(
    workspace_id: int,
    session_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    assert_workspace_role(db, workspace_id, current_user.id, "member")
    session = (
        db.query(ChatSession)
        .filter(ChatSession.id == session_id, ChatSession.workspace_id == workspace_id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Chat session not found")
    db.delete(session)
    db.commit()


@router.post("/chat", response_model=ChatResponse)
def grounded_chat(
    workspace_id: int,
    payload: ChatRequest,
    actor: Annotated[tuple[User | None, ApiKey | None], Depends(resolve_chat_actor)],
    db: Annotated[Session, Depends(get_db)],
) -> ChatResponse:
    user, _api_key = actor
    session_id, user_msg, assistant_msg, synthesis_mode = _execute_grounded_chat(
        workspace_id=workspace_id, payload=payload, user=user, db=db
    )
    return ChatResponse(
        session_id=session_id,
        user_message=_serialize_message(user_msg),
        assistant_message=_serialize_message(assistant_msg),
        synthesis_mode=synthesis_mode,
    )


@router.post("/chat/stream")
def grounded_chat_stream(
    workspace_id: int,
    payload: ChatRequest,
    actor: Annotated[tuple[User | None, ApiKey | None], Depends(resolve_chat_actor)],
    db: Annotated[Session, Depends(get_db)],
) -> StreamingResponse:
    """Stream grounded RAG tokens, citations, and completion metadata over SSE."""
    user, _api_key = actor
    session_id, user_msg, assistant_msg, synthesis_mode = _execute_grounded_chat(
        workspace_id=workspace_id, payload=payload, user=user, db=db
    )
    user_out = _serialize_message(user_msg)
    assistant_out = _serialize_message(assistant_msg)

    def _event_stream():
        meta_event = {
            "type": "meta",
            "session_id": session_id,
            "user_message": user_out.model_dump(mode="json"),
            "grounded": assistant_out.grounded,
            "citations": [c.model_dump(mode="json") for c in assistant_out.citations],
            "synthesis_mode": synthesis_mode,
        }
        yield f"data: {json.dumps(meta_event)}\n\n"

        words = assistant_out.content.split(" ")
        chunk_size = 4
        for idx in range(0, len(words), chunk_size):
            part = " ".join(words[idx : idx + chunk_size])
            if idx + chunk_size < len(words):
                part += " "
            yield f"data: {json.dumps({'type': 'delta', 'text': part})}\n\n"

        done_event = {
            "type": "done",
            "session_id": session_id,
            "assistant_message": assistant_out.model_dump(mode="json"),
            "synthesis_mode": synthesis_mode,
        }
        yield f"data: {json.dumps(done_event)}\n\n"

    return StreamingResponse(
        _event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
