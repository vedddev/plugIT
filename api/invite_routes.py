from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from api.auth import require_owner
from database.invites import create_invite, list_invites, revoke_invite

router = APIRouter(prefix="/admin/invites", tags=["Invites"])


class CreateInviteRequest(BaseModel):
    note: str | None = Field(default=None, max_length=120)


@router.post("", status_code=201)
def create(request: CreateInviteRequest, user=Depends(require_owner)):
    """Create a single-use invite. Its token is only returned here."""
    invite, token = create_invite(user["id"], (request.note or "").strip() or None)
    return {**invite, "token": token}


@router.get("")
def list_all(_=Depends(require_owner)):
    return {"data": list_invites()}


@router.post("/{invite_id}/revoke")
def revoke(invite_id: str, _=Depends(require_owner)):
    invite = revoke_invite(invite_id)
    if not invite:
        raise HTTPException(status_code=404, detail="Invite not found.")
    return invite
