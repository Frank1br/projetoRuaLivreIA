from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List


# =====================================================
# DETECÇÃO IA (RESPOSTA DA IA)
# =====================================================
class DeteccaoResponse(BaseModel):
    camera_id: int
    coverage_percent: float
    confidence: float
    regions_detected: int
    nivel: str
    cor: str
    tempo_processamento_ms: float

    class Config:
        from_attributes = True


# =====================================================
# ALAGAMENTO
# =====================================================
class AlagamentoCreate(BaseModel):
    camera_id: int
    regiao_id: int
    deteccao_id: int
    risco_id: Optional[int] = None

    nivel_agua: float = Field(ge=0)
    confianca: float = Field(ge=0, le=1)

    localizacao: Optional[str] = None


class AlagamentoResponse(BaseModel):
    id: int
    camera_id: int
    regiao_id: int
    nivel_agua: float
    confianca: float
    status: str
    data_hora: datetime

    class Config:
        from_attributes = True


# =====================================================
# ALERTA
# =====================================================
class AlertaResponse(BaseModel):
    id: int
    alagamento_id: int
    nivel_risco_id: Optional[int]
    mensagem: Optional[str]
    enviado: bool
    data_envio: Optional[datetime]

    class Config:
        from_attributes = True


# =====================================================
# CÂMERA
# =====================================================
class CameraCreate(BaseModel):
    regiao_id: int
    endereco_rtsp: str
    localizacao: Optional[str] = None


class CameraResponse(BaseModel):
    id: int
    regiao_id: Optional[int]
    endereco_rtsp: str
    localizacao: Optional[str]
    status: str

    class Config:
        from_attributes = True


# =====================================================
# DASHBOARD
# =====================================================
class DashboardStats(BaseModel):
    total_alagamentos_ativos: int
    total_cameras_ativas: int
    total_alertas_hoje: int
    alagamentos_por_regiao: List[dict]


# =====================================================
# USUÁRIO
# =====================================================
class UsuarioCreate(BaseModel):
    nome: str = Field(min_length=2, max_length=100)
    email: str
    senha: str = Field(min_length=6)
    nivel_acesso: str = "cidadao"


class UsuarioResponse(BaseModel):
    id: int
    nome: str
    email: str
    nivel_acesso: str
    status: bool  # corrigido para bater com o model

    class Config:
        from_attributes = True


# =====================================================
# AUTH
# =====================================================
class LoginRequest(BaseModel):
    email: str
    senha: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# =====================================================
# DASHBOARD COMPLETO
# =====================================================
class ResumoDashboard(BaseModel):
    total: int
    ativos: int
    monitorando: int
    resolvidos: int
    falsos: int


class PercentualRisco(BaseModel):
    risco: Optional[str]
    percentual: float


class EvolucaoItem(BaseModel):
    data: str
    quantidade: int


class RecenteItem(BaseModel):
    id: int
    nivel_agua: float
    status: str
    risco: Optional[str]
    regiao: Optional[str]
    data: str


class MapaItem(BaseModel):
    id: int
    nivel_agua: float
    status: str
    risco: Optional[str]
    regiao: Optional[str]
    localizacao: Optional[str]


class DashboardCompleto(BaseModel):
    resumo: ResumoDashboard
    bairros_afetados: int
    media_nivel_agua: float
    percentual_risco: List[PercentualRisco]
    evolucao: List[EvolucaoItem]
    recentes: List[RecenteItem]
    mapa: List[MapaItem]