from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import ApiKey, User
from app.schemas import ApiKeyCreate, ApiKeyCreatedResponse, ApiKeyOut
from app.security import assert_workspace_role, generate_api_key, get_current_user

router = APIRouter(prefix="/api/workspaces/{workspace_id}/api-keys", tags=["api_keys"])


@router.get("", response_model=list[ApiKeyOut])
def list_api_keys(
    workspace_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[ApiKeyOut]:
    assert_workspace_role(db, workspace_id, current_user.id, "admin")
    keys = (
        db.query(ApiKey)
        .filter(ApiKey.workspace_id == workspace_id)
        .order_by(ApiKey.created_at.desc())
        .all()
    )
    return [
        ApiKeyOut(
            id=k.id,
            name=k.name,
            key_prefix=k.key_prefix,
            is_revoked=k.is_revoked,
            last_used_at=k.last_used_at,
            created_at=k.created_at,
        )
        for k in keys
    ]


@router.post("", response_model=ApiKeyCreatedResponse, status_code=status.HTTP_201_CREATED)
def create_api_key(
    workspace_id: int,
    payload: ApiKeyCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ApiKeyCreatedResponse:
    assert_workspace_role(db, workspace_id, current_user.id, "admin")
    raw_key, key_prefix, key_hash = generate_api_key()
    key = ApiKey(
        workspace_id=workspace_id,
        created_by=current_user.id,
        name=payload.name,
        key_prefix=key_prefix,
        key_hash=key_hash,
    )
    db.add(key)
    db.commit()
    db.refresh(key)
    return ApiKeyCreatedResponse(
        api_key=ApiKeyOut(
            id=key.id,
            name=key.name,
            key_prefix=key.key_prefix,
            is_revoked=key.is_revoked,
            last_used_at=key.last_used_at,
            created_at=key.created_at,
        ),
        raw_key=raw_key,
    )


@router.post("/{key_id}/revoke", response_model=ApiKeyOut)
def revoke_api_key(
    workspace_id: int,
    key_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ApiKeyOut:
    assert_workspace_role(db, workspace_id, current_user.id, "admin")
    key = (
        db.query(ApiKey)
        .filter(ApiKey.id == key_id, ApiKey.workspace_id == workspace_id)
        .first()
    )
    if not key:
        raise HTTPException(status_code=404, detail="API key not found")
    key.is_revoked = True
    db.commit()
    db.refresh(key)
    return ApiKeyOut(
        id=key.id,
        name=key.name,
        key_prefix=key.key_prefix,
        is_revoked=key.is_revoked,
        last_used_at=key.last_used_at,
        created_at=key.created_at,
    )
