from fastapi import APIRouter
from app.core.config import settings

router = APIRouter()

@router.get("/health", status_code=200)
def health_check():
    return {
        "status": "online",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "supabase_configured": bool(settings.SUPABASE_URL and settings.SUPABASE_ANON_KEY),
        "gateway": "ready"
    }
