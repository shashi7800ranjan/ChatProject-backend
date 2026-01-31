import json
from sqlalchemy.orm import Session
from app.models import Message
from app.redis_client import redis_client

CHAT_CACHE_TTL = 60 * 5  # 5 min

def chat_key(u1: int, u2: int):
    a, b = sorted([u1, u2])
    return f"chat:{a}:{b}:recent"

async def cache_message(sender_id: int, receiver_id: int, msg: dict):
    key = chat_key(sender_id, receiver_id)
    await redis_client.lpush(key, json.dumps(msg))
    await redis_client.ltrim(key, 0, 49)  # keep last 50
    await redis_client.expire(key, CHAT_CACHE_TTL)

def save_message(db: Session, sender_id: int, receiver_id: int, content: str):
    msg = Message(sender_id=sender_id, receiver_id=receiver_id, content=content)
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg
