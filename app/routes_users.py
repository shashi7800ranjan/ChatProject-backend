from fastapi import APIRouter
from app.redis_client import redis_client

router = APIRouter(prefix="/users", tags=["Users"])

@router.get("/status/{user_id}")
async def user_status(user_id: int):
    val = await redis_client.get(f"user:{user_id}:online")
    return {"user_id": user_id, "online": val == "1"}
