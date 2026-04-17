from fastapi import FastAPI
from app.config import get_settings

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    description="API para monitoramento de alagamentos urbanos com IA",
    version="1.0.0",
)

@app.get("/")
def root():
    return {
        "app": settings.app_name,
        "status": "online",
        "debug": settings.debug,
    }