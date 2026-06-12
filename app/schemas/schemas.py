from pydantic import BaseModel, EmailStr, Field
from datetime import datetime
from typing import Optional


# ==================== DETECÇÃO IA ====================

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


# ==================== ALAGAMENTO ====================

class AlagamentoCreate(BaseModel):
    camera_id: int
    regiao_id: int
    deteccao_id: int
    risco_id: Optional[int] = None
    nivel_agua: float = Field(ge=0, le=100)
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
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    bairro: Optional[str] = None
    municipio: Optional[str] = None

    class Config:
        from_attributes = True


# ==================== ALERTA ====================

class AlertaResponse(BaseModel):
    id: int
    alagamento_id: int
    nivel_risco_id: Optional[int]
    mensagem: str
    enviado: bool
    data_envio: Optional[datetime]

    class Config:
        from_attributes = True


# ==================== CÂMERA ====================

class CameraCreate(BaseModel):
    regiao_id:     int
    endereco_rtsp: str
    localizacao:   Optional[str] = None
    latitude:      Optional[float] = None
    longitude:     Optional[float] = None
    altitude_m:    Optional[float] = None
    bairro:        Optional[str] = None
    municipio:     Optional[str] = None

class CameraResponse(BaseModel):
    id:            int
    regiao_id:     int
    endereco_rtsp: str
    localizacao:   Optional[str]
    status:        str
    latitude:      Optional[float]
    longitude:     Optional[float]
    altitude_m:    Optional[float]
    bairro:        Optional[str]
    municipio:     Optional[str]
    fonte_tipo:    Optional[str] = None
    detectavel:    Optional[bool] = None

    class Config:
        from_attributes = True

# ==================== DASHBOARD ====================

class DashboardStats(BaseModel):
    total_alagamentos_ativos: int
    total_cameras_ativas: int
    total_alertas_hoje: int
    total_bairros_monitorados: int
    alagamentos_por_regiao: list[dict]


# ==================== USUÁRIO ====================

class UsuarioCreate(BaseModel):
    nome: str = Field(min_length=2, max_length=100)
    email: EmailStr
    senha: str = Field(min_length=6)


class PromocaoUsuario(BaseModel):
    nivel_acesso: str = Field(pattern="^(usuario|admin)$")


class UsuarioResponse(BaseModel):
    id: int
    nome: str
    email: str
    nivel_acesso: str
    status: str
    avatar_url: Optional[str] = None

    class Config:
        from_attributes = True


# ==================== AUTH ====================

class LoginRequest(BaseModel):
    email: EmailStr
    senha: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    codigo: str = Field(min_length=6, max_length=6)
    nova_senha: str = Field(min_length=6)


class ChangePasswordRequest(BaseModel):
    senha_atual: str
    nova_senha: str = Field(min_length=6)


class UpdatePerfilRequest(BaseModel):
    nome: Optional[str] = Field(default=None, min_length=2, max_length=100)
    avatar_url: Optional[str] = Field(default=None, max_length=400)


class AvatarPadrao(BaseModel):
    id: str
    nome: str
    url: str


# ==================== ALAGAMENTO REPORTADO ====================

class AlagamentoReportadoResponse(BaseModel):
    id: int
    usuario_id: int
    latitude: float
    longitude: float
    descricao: Optional[str] = None
    foto_url: str
    criado_em: datetime
    expira_em: datetime
    status: str

    class Config:
        from_attributes = True