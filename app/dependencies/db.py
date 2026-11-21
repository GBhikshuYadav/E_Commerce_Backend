from app.core.database import get_db

async def get_database():
    async for session in get_db():
        yield session

