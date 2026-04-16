from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.utils.logger import setup_logger
from app.routes import flood_routes, auth_routes, camera_routes, dashboard_routes

# Configurar logger
setup_logger()

settings = get_settings()

# Criar app
app = FastAPI(
    title="RuaLivreIA API",
    description="API para monitoramento de alagamentos urbanos com IA",
    version="1.0.0",
    docs_url="/docs",       # Swagger UI
    redoc_url="/redoc",     # ReDoc
)

# CORS - liberar para React (web) e Kotlin (mobile)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",     # React dev
        "http://localhost:5173",     # Vite dev
        "http://localhost:8080",     # Kotlin/Android emulator
        "*",                         # Em produção, trocar por domínios específicos
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Registrar rotas
app.include_router(auth_routes.router)
app.include_router(flood_routes.router)
app.include_router(camera_routes.router)
app.include_router(dashboard_routes.router)


@app.get("/", tags=["Health"])
def root():
    """Health check - verifica se a API está online."""
    return {
        "app": settings.app_name,
        "status": "online",
        "version": "1.0.0",
        "docs": "/docs",
    }


@app.get("/health", tags=["Health"])
def health_check():
    """Health check detalhado."""
    from app.services.ai_service import get_model

    model_loaded = False
    try:
        get_model()
        model_loaded = True
    except Exception:
        pass

    return {
        "api": "online",
        "model_loaded": model_loaded,
        "model_path": settings.model_path,
    }
