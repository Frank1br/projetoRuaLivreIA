from fastapi import FastAPI, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.config import get_settings
from app.database import get_db
from app.models import Regiao, Camera, Usuario
from app.schemas import DeteccaoResponse, LoginRequest
from app.services.ai_service import get_model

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

@app.get("/health/db")
def health_db(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"database": "conectado"}
    except Exception as e:
        return {"database": "erro", "detalhe": str(e)}