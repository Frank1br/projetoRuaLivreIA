import asyncio
import logging
from pathlib import Path

from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.config import get_settings
from app.database import get_db
from app.limiter import limiter
from app.routes import auth_routes, flood_routes, camera_routes, dashboard_routes, report_routes, profile_routes

logger = logging.getLogger(__name__)
settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    description="API para monitoramento de alagamentos urbanos com IA",
    version="1.0.0",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS: o app mobile não usa CORS (só navegadores). Lista estrita para dashboards web futuros.
# Com credentials=False, podemos manter desenvolvimento permissivo sem brecha de credenciais.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_routes.router)
app.include_router(flood_routes.router)
app.include_router(camera_routes.router)
app.include_router(dashboard_routes.router)
app.include_router(report_routes.router)
app.include_router(profile_routes.router)

# Fotos dos reports de usuário. Diretório criado em report_routes.py.
Path("static/reports").mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.on_event("startup")
def migrar_colunas_camera():
    """Garante as colunas de fonte/identificação externa da câmera (adicionadas
    para integrar as câmeras públicas de Praia Grande). Idempotente."""
    from app.database import SessionLocal
    db = SessionLocal()
    try:
        db.execute(text(
            "ALTER TABLE camera "
            "ADD COLUMN IF NOT EXISTS fonte_tipo VARCHAR(20) DEFAULT 'rtsp', "
            "ADD COLUMN IF NOT EXISTS external_id VARCHAR(64), "
            "ADD COLUMN IF NOT EXISTS external_name VARCHAR(200), "
            "ADD COLUMN IF NOT EXISTS external_server VARCHAR(50), "
            "ADD COLUMN IF NOT EXISTS detectavel BOOLEAN DEFAULT TRUE"
        ))
        db.commit()
    finally:
        db.close()


@app.on_event("startup")
def migrar_avatar3_para_avatar1():
    """Avatar3.jpeg foi removido (era duplicata do Avatar1). Usuários que tinham
    escolhido Avatar3 são realocados para Avatar1 — mesma imagem, sem mudança visual."""
    from app.database import SessionLocal
    db = SessionLocal()
    try:
        db.execute(text(
            "UPDATE usuarios SET avatar_url = REPLACE(avatar_url, 'Avatar3.jpeg', 'Avatar1.jpeg') "
            "WHERE avatar_url LIKE '%Avatar3.jpeg'"
        ))
        db.commit()
    finally:
        db.close()


@app.on_event("startup")
async def iniciar_worker_ingestao():
    """Inicia o worker de ingestao das cameras de Praia Grande, se habilitado."""
    if not settings.camera_ingest_enabled:
        logger.info("Worker de ingestao desabilitado (CAMERA_INGEST_ENABLED=false)")
        return
    from app.workers.camera_ingest import loop_ingestao
    app.state.ingest_task = asyncio.create_task(loop_ingestao())


@app.on_event("shutdown")
async def parar_worker_ingestao():
    task = getattr(app.state, "ingest_task", None)
    if task:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


@app.get("/", tags=["Health"])
def root():
    return {"app": settings.app_name, "status": "online"}


@app.get("/health/db", tags=["Health"])
def health_db(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"database": "conectado"}
    except Exception as e:
        return {"database": "erro", "detalhe": str(e)}