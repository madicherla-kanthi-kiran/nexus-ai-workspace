import hashlib
import json
import time
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import Document, DocumentChunk, UsageEvent, User
from app.rag import ChunkRecord, chunk_text, compute_embedding, hybrid_search, parse_embedding
from app.schemas import ChunkOut, DocumentCreateText, DocumentOut, SearchHitOut, SearchRequest, SearchResponse
from app.security import assert_workspace_role, get_current_user

router = APIRouter(prefix="/api/workspaces/{workspace_id}", tags=["documents"])

ALLOWED_EXTENSIONS = {".txt", ".md", ".markdown", ".json", ".csv"}


def _ingest_document(
    db: Session,
    workspace_id: int,
    user_id: int,
    title: str,
    raw_content: str,
    source_type: str,
) -> Document:
    started = time.perf_counter()
    chunks = chunk_text(raw_content)
    if not chunks:
        raise HTTPException(status_code=422, detail="Document has no indexable text")
    content_hash = hashlib.sha256(raw_content.encode("utf-8")).hexdigest()
    doc = Document(
        workspace_id=workspace_id,
        uploaded_by=user_id,
        title=title[:200],
        source_type=source_type,
        content_hash=content_hash,
        char_count=len(raw_content),
        chunk_count=len(chunks),
    )
    db.add(doc)
    db.flush()

    total_tokens = 0
    for idx, text_slice in enumerate(chunks):
        tokens = len(text_slice.split())
        total_tokens += tokens
        emb = compute_embedding(text_slice)
        db.add(
            DocumentChunk(
                workspace_id=workspace_id,
                document_id=doc.id,
                chunk_index=idx,
                content=text_slice,
                token_count=tokens,
                embedding_json=json.dumps(emb),
            )
        )

    elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
    db.add(
        UsageEvent(
            workspace_id=workspace_id,
            event_type="ingest",
            grounded=True,
            tokens_processed=total_tokens,
            latency_ms=elapsed_ms,
            meta_json=json.dumps({"document_title": title[:80]}),
        )
    )
    db.commit()
    db.refresh(doc)
    return doc


@router.get("/documents", response_model=list[DocumentOut])
def list_documents(
    workspace_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[DocumentOut]:
    assert_workspace_role(db, workspace_id, current_user.id, "viewer")
    docs = (
        db.query(Document)
        .filter(Document.workspace_id == workspace_id)
        .order_by(Document.created_at.desc())
        .all()
    )
    return [DocumentOut.model_validate(d) for d in docs]


@router.post("/documents", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
def create_text_document(
    workspace_id: int,
    payload: DocumentCreateText,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DocumentOut:
    assert_workspace_role(db, workspace_id, current_user.id, "member")
    doc = _ingest_document(db, workspace_id, current_user.id, payload.title, payload.content, payload.source_type)
    return DocumentOut.model_validate(doc)


@router.post("/documents/upload", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document_file(
    workspace_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
) -> DocumentOut:
    assert_workspace_role(db, workspace_id, current_user.id, "member")
    settings = get_settings()
    filename = (file.filename or "uploaded.txt").strip()
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file extension. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )
    raw_bytes = await file.read(settings.max_upload_bytes + 1)
    if len(raw_bytes) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="Uploaded file exceeds 5 MB limit")
    try:
        decoded = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=422, detail="File must be valid UTF-8 text") from exc

    doc_title = (title or filename).strip()
    source_type = "markdown" if ext in {".md", ".markdown"} else ("json" if ext == ".json" else "text")
    doc = _ingest_document(db, workspace_id, current_user.id, doc_title, decoded, source_type)
    return DocumentOut.model_validate(doc)


@router.get("/documents/{document_id}/chunks", response_model=list[ChunkOut])
def get_document_chunks(
    workspace_id: int,
    document_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[ChunkOut]:
    assert_workspace_role(db, workspace_id, current_user.id, "viewer")
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.workspace_id == workspace_id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    chunks = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.chunk_index.asc())
        .all()
    )
    return [
        ChunkOut(id=c.id, chunk_index=c.chunk_index, content=c.content, token_count=c.token_count)
        for c in chunks
    ]


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    workspace_id: int,
    document_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    assert_workspace_role(db, workspace_id, current_user.id, "member")
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.workspace_id == workspace_id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    db.delete(doc)
    db.commit()


@router.post("/search", response_model=SearchResponse)
def search_workspace_chunks(
    workspace_id: int,
    payload: SearchRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SearchResponse:
    assert_workspace_role(db, workspace_id, current_user.id, "viewer")
    started = time.perf_counter()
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
    elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
    db.add(
        UsageEvent(
            workspace_id=workspace_id,
            event_type="search",
            grounded=bool(hits),
            tokens_processed=len(payload.query.split()),
            latency_ms=elapsed_ms,
        )
    )
    db.commit()
    return SearchResponse(
        query=payload.query,
        hits=[SearchHitOut(**hit.__dict__) for hit in hits],
        latency_ms=elapsed_ms,
    )
