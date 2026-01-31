from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends
from sqlalchemy.orm import Session

from app.database import Base, engine, SessionLocal
from app.routes_auth import router as auth_router
from app.websocket_manager import manager
from app.auth import decode_token
from app.chat_service import save_message, cache_message
from app.redis_client import redis_client
from app.routes_chat import router as chat_router
from app.routes_users import router as users_router


app = FastAPI(title="Real-time Chat App")

@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)

app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(users_router)


def get_db():
    db = SessionLocal()
    try:
        return db
    finally:
        db.close()

@app.get("/health")
def health():
    return {"status": "ok"}

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=1008)
        return

    payload = decode_token(token)
    user_id = payload.get("user_id")
    if not user_id:
        await websocket.close(code=1008)
        return

    await manager.connect(user_id, websocket)

    # set online status
    await redis_client.set(f"user:{user_id}:online", "1", ex=60)

    try:
        while True:
            data = await websocket.receive_json()
            # expected: {"receiver_id": 2, "content": "hello"}
            await redis_client.expire(f"user:{user_id}:online", 60)
            receiver_id = int(data["receiver_id"])
            content = data["content"]

            db: Session = SessionLocal()

            msg = save_message(db, user_id, receiver_id, content)

            response = {
                "type": "message",
                "id": msg.id,
                "sender_id": user_id,
                "receiver_id": receiver_id,
                "content": content,
            }

            await cache_message(user_id, receiver_id, response)

            # send to receiver if online
            await manager.send_to_user(receiver_id, response)

            # echo back to sender
            await manager.send_to_user(user_id, response)

    except WebSocketDisconnect:
        manager.disconnect(user_id)
