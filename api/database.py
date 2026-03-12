import os
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv()

# Conexión asíncrona a MongoDB
client = AsyncIOMotorClient(os.getenv("MONGODB_URI"))
db = client.dry_bean_db

async def get_db():
    return db