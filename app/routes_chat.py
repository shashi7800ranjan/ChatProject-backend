import json
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_

from app.deps import get_db, get_current_user
from app.models import Message
from app.chat_service import chat_key
from app.redis_client import redis_client

router = APIRouter(prefix="/chat", tags=["Chat"])

@router.get("/history/{other_user_id}")
async def chat_history(
    other_user_id: int,
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    key = chat_key(current_user.id, other_user_id)

    cached = await redis_client.lrange(key, 0, limit - 1)
    if cached:
        # cached is newest-first because we LPUSH
        msgs = [json.loads(x) for x in cached]
        msgs.reverse()
        return {"source": "redis", "messages": msgs}

    # fallback DB
    messages = (
        db.query(Message)
        .filter(
            or_(
                and_(Message.sender_id == current_user.id, Message.receiver_id == other_user_id),
                and_(Message.sender_id == other_user_id, Message.receiver_id == current_user.id),
            )
        )
        .order_by(Message.created_at.desc())
        .limit(limit)
        .all()
    )

    # convert to response format
    result = []
    for m in messages:
        result.append(
            {
                "type": "message",
                "id": m.id,
                "sender_id": m.sender_id,
                "receiver_id": m.receiver_id,
                "content": m.content,
                "created_at": str(m.created_at),
            }
        )

    result.reverse()  # oldest-first
    return {"source": "db", "messages": result}
