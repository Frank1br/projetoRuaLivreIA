from sqlalchemy import (
    Column, Integer, Float, String, ForeignKey,
    DateTime, Boolean, Text, func
)
from sqlalchemy.orm import relationship
from app.database.base import Base
from geoalchemy2 import Geometry


# =========================================
# MIXIN DE TIMESTAMP (evita repetição)
# =========================================
class TimestampMixin:
    criado_em = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


# =========================================
# REGIAO
# =========================================
class Regiao(Base):
    __tablename__ = "regiao"

    id = Column(Integer, primary_key=True)
    nome = Column(String(100), nullable=False)
    descricao = Column(Text)

    geom = Column(Geometry("POLYGON", srid=4326))

    cameras = relationship("Camera", back_populates="regiao")
    alagamentos = relationship("Alagamento", back_populates="regiao")


# =========================================
# CAMERA
# =========================================
class Camera(Base, TimestampMixin):
    __tablename__ = "camera"

    id = Column(Integer, primary_key=True)

    regiao_id = Column(Integer, ForeignKey("regiao.id", ondelete="SET NULL"))
    endereco_rtsp = Column(String(500), nullable=False)

    localizacao = Column(Geometry("POINT", srid=4326))

    status = Column(String(20), default="ativo")

    regiao = relationship("Regiao", back_populates="cameras")

    deteccoes = relationship(
        "DeteccaoIA",
        back_populates="camera"
    )

    alagamentos = relationship(
        "Alagamento",
        back_populates="camera"
    )

    logs = relationship(
        "LogIA",
        back_populates="camera"
    )


# =========================================
# DETECCAO IA
# =========================================
class DeteccaoIA(Base):
    __tablename__ = "deteccao_ia"

    id = Column(Integer, primary_key=True)

    camera_id = Column(Integer, ForeignKey("camera.id", ondelete="CASCADE"))

    data_hora = Column(DateTime, server_default=func.now())

    confianca = Column(Float, nullable=False)
    imagem_url = Column(Text)

    nivel_agua_estimado = Column(Float, nullable=False)

    camera = relationship("Camera", back_populates="deteccoes")

    alagamentos = relationship("Alagamento", back_populates="deteccao")


# =========================================
# NIVEL DE RISCO
# =========================================
class NivelRisco(Base):
    __tablename__ = "nivel_risco"

    id = Column(Integer, primary_key=True)

    descricao = Column(String(50), unique=True, nullable=False)
    cor = Column(String(20))

    limite_min = Column(Float)
    limite_max = Column(Float)


# =========================================
# ALAGAMENTO (ENTIDADE CENTRAL)
# =========================================
class Alagamento(Base, TimestampMixin):
    __tablename__ = "alagamento"

    id = Column(Integer, primary_key=True)

    camera_id = Column(Integer, ForeignKey("camera.id", ondelete="CASCADE"))
    regiao_id = Column(Integer, ForeignKey("regiao.id", ondelete="SET NULL"))
    deteccao_id = Column(Integer, ForeignKey("deteccao_ia.id", ondelete="SET NULL"))

    data_hora = Column(DateTime, server_default=func.now())

    nivel_agua = Column(Float, nullable=False)
    confianca = Column(Float, nullable=False)

    risco_id = Column(Integer, ForeignKey("nivel_risco.id"))

    localizacao = Column(Geometry("POINT", srid=4326))

    status = Column(String(20), default="ativo")

    camera = relationship("Camera", back_populates="alagamentos")
    regiao = relationship("Regiao", back_populates="alagamentos")
    deteccao = relationship("DeteccaoIA", back_populates="alagamentos")

    risco = relationship("NivelRisco")

    historico = relationship(
        "HistoricoAlagamento",
        back_populates="alagamento"
    )

    alertas = relationship(
        "Alerta",
        back_populates="alagamento"
    )


# =========================================
# HISTORICO ALAGAMENTO
# =========================================
class HistoricoAlagamento(Base):
    __tablename__ = "historico_alagamento"

    id = Column(Integer, primary_key=True)

    alagamento_id = Column(Integer, ForeignKey("alagamento.id", ondelete="CASCADE"))

    nivel_agua = Column(Float, nullable=False)
    risco_id = Column(Integer, ForeignKey("nivel_risco.id"))

    data_registro = Column(DateTime, server_default=func.now())

    alagamento = relationship("Alagamento", back_populates="historico")


# =========================================
# ALERTA
# =========================================
class Alerta(Base):
    __tablename__ = "alerta"

    id = Column(Integer, primary_key=True)

    alagamento_id = Column(Integer, ForeignKey("alagamento.id", ondelete="CASCADE"))
    nivel_risco_id = Column(Integer, ForeignKey("nivel_risco.id"))

    mensagem = Column(Text)
    enviado = Column(Boolean, default=False)

    data_envio = Column(DateTime)

    alagamento = relationship("Alagamento", back_populates="alertas")


# =========================================
# LOG DA IA
# =========================================
class LogIA(Base):
    __tablename__ = "log_ia"

    id = Column(Integer, primary_key=True)

    camera_id = Column(Integer, ForeignKey("camera.id", ondelete="SET NULL"))

    data_hora = Column(DateTime, server_default=func.now())

    tempo_processamento = Column(Float)
    erro = Column(Boolean, default=False)

    descricao = Column(Text)

    camera = relationship("Camera", back_populates="logs")


# =========================================
# USUARIO
# =========================================
class Usuario(Base, TimestampMixin):
    __tablename__ = "usuario"

    id = Column(Integer, primary_key=True)

    nome = Column(String(100), nullable=False)
    email = Column(String(200), unique=True, nullable=False)
    senha_hash = Column(String(255), nullable=False)

    nivel_acesso = Column(String(20), default="cidadao")
    status = Column(Boolean, default=True)