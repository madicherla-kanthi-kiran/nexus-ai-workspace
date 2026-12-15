import hashlib
import json
import re
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Document, DocumentChunk, UsageEvent, User, Workspace, WorkspaceMember
from app.rag import SAMPLE_DOCUMENTS, chunk_text, compute_embedding
from app.schemas import (
    DocumentOut,
    MemberInviteRequest,
    MemberOut,
    MemberRoleUpdate,
    WorkspaceCreate,
    WorkspaceOut,
)
from app.security import assert_workspace_role, get_current_user

router = APIRouter(prefix="/api/workspaces", tags=["workspaces"])


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return base or "workspace"


@router.get("", response_model=list[WorkspaceOut])
def list_workspaces(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[WorkspaceOut]:
    rows = (
        db.query(Workspace, WorkspaceMember.role)
        .join(WorkspaceMember, Workspace.id == WorkspaceMember.workspace_id)
        .filter(WorkspaceMember.user_id == current_user.id)
        .order_by(Workspace.created_at.asc())
        .all()
    )
    return [
        WorkspaceOut(
            id=ws.id,
            name=ws.name,
            slug=ws.slug,
            description=ws.description,
            role=role,
            owner_id=ws.owner_id,
            created_at=ws.created_at,
        )
        for ws, role in rows
    ]


@router.post("", response_model=WorkspaceOut, status_code=status.HTTP_201_CREATED)
def create_workspace(
    payload: WorkspaceCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> WorkspaceOut:
    base_slug = _slugify(payload.name)
    slug = base_slug
    idx = 1
    while db.query(Workspace).filter(Workspace.slug == slug).first():
        idx += 1
        slug = f"{base_slug}-{idx}"

    ws = Workspace(
        name=payload.name,
        slug=slug,
        description=payload.description,
        owner_id=current_user.id,
    )
    db.add(ws)
    db.flush()
    db.add(WorkspaceMember(workspace_id=ws.id, user_id=current_user.id, role="owner"))
    db.commit()
    db.refresh(ws)
    return WorkspaceOut(
        id=ws.id,
        name=ws.name,
        slug=ws.slug,
        description=ws.description,
        role="owner",
        owner_id=ws.owner_id,
        created_at=ws.created_at,
    )


@router.get("/{workspace_id}/members", response_model=list[MemberOut])
def list_members(
    workspace_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[MemberOut]:
    assert_workspace_role(db, workspace_id, current_user.id, "viewer")
    rows = (
        db.query(WorkspaceMember, User)
        .join(User, WorkspaceMember.user_id == User.id)
        .filter(WorkspaceMember.workspace_id == workspace_id)
        .order_by(WorkspaceMember.created_at.asc())
        .all()
    )
    return [
        MemberOut(
            user_id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=member.role,
            created_at=member.created_at,
        )
        for member, user in rows
    ]


@router.post("/{workspace_id}/members", response_model=MemberOut, status_code=status.HTTP_201_CREATED)
def add_member(
    workspace_id: int,
    payload: MemberInviteRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MemberOut:
    assert_workspace_role(db, workspace_id, current_user.id, "admin")
    target = db.query(User).filter(User.email == payload.email.lower()).first()
    if not target:
        raise HTTPException(status_code=404, detail="Target user not found")
    existing = (
        db.query(WorkspaceMember)
        .filter(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == target.id)
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="User is already a workspace member")

    member = WorkspaceMember(workspace_id=workspace_id, user_id=target.id, role=payload.role)
    db.add(member)
    db.commit()
    db.refresh(member)
    return MemberOut(
        user_id=target.id,
        email=target.email,
        full_name=target.full_name,
        role=member.role,
        created_at=member.created_at,
    )


@router.patch("/{workspace_id}/members/{target_user_id}", response_model=MemberOut)
def update_member_role(
    workspace_id: int,
    target_user_id: int,
    payload: MemberRoleUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MemberOut:
    assert_workspace_role(db, workspace_id, current_user.id, "admin")
    member = (
        db.query(WorkspaceMember)
        .filter(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == target_user_id)
        .first()
    )
    if not member:
        raise HTTPException(status_code=404, detail="Workspace member not found")
    if member.role == "owner":
        raise HTTPException(status_code=400, detail="Cannot downgrade workspace owner")
    member.role = payload.role
    db.commit()
    target = db.get(User, target_user_id)
    return MemberOut(
        user_id=target.id,
        email=target.email,
        full_name=target.full_name,
        role=member.role,
        created_at=member.created_at,
    )


@router.delete("/{workspace_id}/members/{target_user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(
    workspace_id: int,
    target_user_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    assert_workspace_role(db, workspace_id, current_user.id, "admin")
    member = (
        db.query(WorkspaceMember)
        .filter(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == target_user_id)
        .first()
    )
    if not member:
        raise HTTPException(status_code=404, detail="Workspace member not found")
    if member.role == "owner":
        raise HTTPException(status_code=400, detail="Cannot remove workspace owner")
    db.delete(member)
    db.commit()


@router.post("/{workspace_id}/seed", response_model=list[DocumentOut])
def seed_sample_docs(
    workspace_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[DocumentOut]:
    assert_workspace_role(db, workspace_id, current_user.id, "member")
    existing_titles = {
        row[0]
        for row in db.query(Document.title).filter(Document.workspace_id == workspace_id).all()
    }
    created_docs: list[Document] = []
    for sample in SAMPLE_DOCUMENTS:
        if sample["title"] in existing_titles:
            continue
        chunks = chunk_text(sample["content"])
        content_hash = hashlib.sha256(sample["content"].encode("utf-8")).hexdigest()
        doc = Document(
            workspace_id=workspace_id,
            uploaded_by=current_user.id,
            title=sample["title"],
            source_type=sample["source_type"],
            content_hash=content_hash,
            char_count=len(sample["content"]),
            chunk_count=len(chunks),
        )
        db.add(doc)
        db.flush()
        for idx, text_slice in enumerate(chunks):
            emb = compute_embedding(text_slice)
            db.add(
                DocumentChunk(
                    workspace_id=workspace_id,
                    document_id=doc.id,
                    chunk_index=idx,
                    content=text_slice,
                    token_count=len(text_slice.split()),
                    embedding_json=json.dumps(emb),
                )
            )
        db.add(
            UsageEvent(
                workspace_id=workspace_id,
                event_type="ingest",
                grounded=True,
                tokens_processed=sum(len(c.split()) for c in chunks),
                latency_ms=4.0,
                meta_json=json.dumps({"document_title": doc.title, "seeded": True}),
            )
        )
        created_docs.append(doc)
    db.commit()
    for d in created_docs:
        db.refresh(d)
    return [DocumentOut.model_validate(d) for d in created_docs]
