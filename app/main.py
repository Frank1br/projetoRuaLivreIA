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


# @app.on_event("startup")
# def migrar_avatar3_para_avatar1():
#     """Avatar3.jpeg foi removido (era duplicata do Avatar1). Usuários que tinham
#     escolhido Avatar3 são realocados para Avatar1 — mesma imagem, sem mudança visual."""
#     from app.database import SessionLocal
#     db = SessionLocal()
#     try:
#         db.execute(text(
#             "UPDATE usuarios SET avatar_url = REPLACE(avatar_url, 'Avatar3.jpeg', 'Avatar1.jpeg') "
#             "WHERE avatar_url LIKE '%Avatar3.jpeg'"
#         ))
#         db.commit()
#     finally:
#         db.close()


@app.on_event("startup")
def migrar_evidencias_lpa2v():
    """Adiciona as evidencias dos especialistas (mu, lambda) em deteccao_ia,
    para que a analise paraconsistente historica use valores reais."""
    from app.database import SessionLocal
    db = SessionLocal()
    try:
        db.execute(text("ALTER TABLE deteccao_ia ADD COLUMN IF NOT EXISTS mu_yolo DOUBLE PRECISION"))
        db.execute(text("ALTER TABLE deteccao_ia ADD COLUMN IF NOT EXISTS lambda_opencv DOUBLE PRECISION"))
        db.commit()
    finally:
        db.close()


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