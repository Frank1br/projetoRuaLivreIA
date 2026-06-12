from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, ForeignKey, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database.base import Base


class Regiao(Base):
    __tablename__ = "regiao"

    id = Column(Integer, primary_key=True, index=True)
    nome = Column(String(100), nullable=False)
    descricao = Column(Text)
    geom = Column(Text)

    cameras = relationship("Camera", back_populates="regiao")
    alagamentos = relationship("Alagamento", back_populates="regiao")


class Camera(Base):
    __tablename__ = "camera"

    id            = Column(Integer, primary_key=True, index=True)
    regiao_id     = Column(Integer, ForeignKey("regiao.id"), nullable=False)
    endereco_rtsp = Column(String(500), nullable=False)
    localizacao   = Column(String(200))
    status        = Column(String(20), default="ativo")
    criado_em     = Column(DateTime, server_default=func.now())

    # Novos campos geográficos
    latitude   = Column(Float, nullable=True)
    longitude  = Column(Float, nullable=True)
    altitude_m = Column(Float, nullable=True)
    bairro     = Column(String(100), nullable=True)
    municipio  = Column(String(100), nullable=True)

    # Fonte do frame. "rtsp"/"webcam" usam endereco_rtsp; "snapshot" usa
    # external_name/external_server para o polling do portal de Praia Grande.
    fonte_tipo      = Column(String(20), default="rtsp")
    external_id     = Column(String(64), nullable=True, index=True)
    external_name   = Column(String(200), nullable=True)
    external_server = Column(String(50), nullable=True)
    # Câmeras viradas para o mar (POSTE PRAIA) aparecem no mapa mas ficam fora
    # da detecção de alagamento — o modelo leria o oceano como "água".
    detectavel      = Column(Boolean, default=True)

    regiao    = relationship("Regiao", back_populates="cameras")
    deteccoes = relationship("DeteccaoIA", back_populates="camera")
    alagamentos = relationship("Alagamento", back_populates="camera")
    logs      = relationship("LogIA", back_populates="camera")


class DeteccaoIA(Base):
    __tablename__ = "deteccao_ia"

    id = Column(Integer, primary_key=True, index=True)
    camera_id = Column(Integer, ForeignKey("camera.id"), nullable=False)
    data_hora = Column(DateTime, server_default=func.now())
    confianca = Column(Float)
    imagem_url = Column(String(500))
    nivel_agua_estimado = Column(Float)

    camera = relationship("Camera", back_populates="deteccoes")
    alagamentos = relationship("Alagamento", back_populates="deteccao")


class NivelRisco(Base):
    __tablename__ = "nivel_risco"

    id = Column(Integer, primary_key=True, index=True)
    descricao = Column(String(50), nullable=False)
    cor = Column(String(20))
    limite_min = Column(Float)
    limite_max = Column(Float)


class Alagamento(Base):
    __tablename__ = "alagamento"

    id = Column(Integer, primary_key=True, index=True)
    camera_id = Column(Integer, ForeignKey("camera.id"), nullable=False)
    regiao_id = Column(Integer, ForeignKey("regiao.id"), nullable=False)
    deteccao_id = Column(Integer, ForeignKey("deteccao_ia.id"), nullable=False)
    risco_id = Column(Integer, ForeignKey("nivel_risco.id"))
    data_hora = Column(DateTime, server_default=func.now())
    nivel_agua = Column(Float)
    confianca = Column(Float)
    localizacao = Column(String(200))
    status = Column(String(20), default="ativo")
    criado_em = Column(DateTime, server_default=func.now())

    camera = relationship("Camera", back_populates="alagamentos")
    regiao = relationship("Regiao", back_populates="alagamentos")
    deteccao = relationship("DeteccaoIA", back_populates="alagamentos")
    alertas = relationship("Alerta", back_populates="alagamento")
    historicos = relationship("HistoricoAlagamento", back_populates="alagamento")

    @property
    def latitude(self) -> float | None:
        return self.camera.latitude if self.camera else None

    @property
    def longitude(self) -> float | None:
        return self.camera.longitude if self.camera else None

    @property
    def bairro(self) -> str | None:
        return self.camera.bairro if self.camera else None

    @property
    def municipio(self) -> str | None:
        return self.camera.municipio if self.camera else None


class Alerta(Base):
    __tablename__ = "alerta"

    id = Column(Integer, primary_key=True, index=True)
    alagamento_id = Column(Integer, ForeignKey("alagamento.id"), nullable=False)
    nivel_risco_id = Column(Integer, ForeignKey("nivel_risco.id"))
    mensagem = Column(Text)
    enviado = Column(Boolean, default=False)
    data_envio = Column(DateTime)

    alagamento = relationship("Alagamento", back_populates="alertas")


class HistoricoAlagamento(Base):
    __tablename__ = "historico_alagamento"

    id = Column(Integer, primary_key=True, index=True)
    alagamento_id = Column(Integer, ForeignKey("alagamento.id"), nullable=False)
    risco_id = Column(Integer, ForeignKey("nivel_risco.id"))
    nivel_agua = Column(Float)
    data_registro = Column(DateTime, server_default=func.now())

    alagamento = relationship("Alagamento", back_populates="historicos")


class LogIA(Base):
    __tablename__ = "log_ia"

    id = Column(Integer, primary_key=True, index=True)
    camera_id = Column(Integer, ForeignKey("camera.id"), nullable=False)
    data_hora = Column(DateTime, server_default=func.now())
    tempo_processamento = Column(Float)
    erro = Column(Boolean, default=False)
    descricao = Column(Text)

    camera = relationship("Camera", back_populates="logs")


class Usuario(Base):
    __tablename__ = "usuario"

    id = Column(Integer, primary_key=True, index=True)
    nome = Column(String(100), nullable=False)
    email = Column(String(200), unique=True, nullable=False, index=True)
    senha_hash = Column(String(200), nullable=False)
    nivel_acesso = Column(String(20), default="usuario")
    status = Column(String(20), default="ativo")
    avatar_url = Column(String(400), nullable=True)
    criado_em = Column(DateTime, server_default=func.now())


class PasswordResetToken(Base):
    """Código numérico de 6 dígitos enviado por email pra resetar senha.
    TTL de 1h, uso único."""

    __tablename__ = "password_reset_token"

    id          = Column(Integer, primary_key=True, index=True)
    usuario_id  = Column(Integer, ForeignKey("usuario.id"), nullable=False, index=True)
    codigo      = Column(String(10), nullable=False, index=True)
    criado_em   = Column(DateTime, server_default=func.now(), nullable=False)
    expira_em   = Column(DateTime, nullable=False)
    usado_em    = Column(DateTime, nullable=True)

    usuario = relationship("Usuario")


class AlagamentoReportado(Base):
    """Alagamento reportado por um usuário comum via foto.
    Diferente de Alagamento (que vem da câmera + IA), tem ciclo de vida
    curto (24h) e severidade não estimada — só serve para alertar a
    comunidade sobre pontos sem câmera fixa próxima."""

    __tablename__ = "alagamento_reportado"

    id          = Column(Integer, primary_key=True, index=True)
    usuario_id  = Column(Integer, ForeignKey("usuario.id"), nullable=False)
    latitude    = Column(Float, nullable=False)
    longitude   = Column(Float, nullable=False)
    descricao   = Column(Text, nullable=True)
    foto_path   = Column(String(300), nullable=False)
    criado_em   = Column(DateTime, server_default=func.now(), nullable=False)
    expira_em   = Column(DateTime, nullable=False, index=True)
    status      = Column(String(20), default="ativo")   # ativo | expirado | rejeitado

    usuario = relationship("Usuario")