"""Rotas para alagamentos reportados pelos usuários via foto.

Diferente de /flood/alagamentos (detectado por IA via câmera), aqui o
usuário comum tira foto de um ponto alagado fora da cobertura de câmera.
Cada report tem TTL de 24h e some do mapa automaticamente.
"""

import os
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, require_admin
from app.database import get_db
from app.limiter import limiter
from app.models import AlagamentoReportado, Usuario
from app.schemas import AlagamentoReportadoResponse

router = APIRouter(prefix="/reports", tags=["Reports de Usuario"])

# Diretório local onde as fotos vão parar. Servido por StaticFiles em main.py.
UPLOAD_DIR = Path("static/reports")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

REPORT_TTL_HOURS = 24
MAX_FOTO_BYTES = 5 * 1024 * 1024   # 5 MB
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}


def _build_response(report: AlagamentoReportado, request: Request) -> dict:
    """Monta o response transformando foto_path em URL absoluta."""
    return {
        "id": report.id,
        "usuario_id": report.usuario_id,
        "latitude": report.latitude,
        "longitude": report.longitude,
        "descricao": report.descricao,
        "foto_url": str(request.base_url).rstrip("/") + "/" + report.foto_path.lstrip("/"),
        "criado_em": report.criado_em,
        "expira_em": report.expira_em,
        "status": report.status,
    }


@router.post("/alagamentos", response_model=AlagamentoReportadoResponse, status_code=201)
@limiter.limit("10/hour")
async def criar_report(
    request: Request,
    latitude: float = Form(...),
    longitude: float = Form(...),
    descricao: Optional[str] = Form(None),
    foto: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: Usuario = Depends(get_current_user),
):
    # Validação de coordenadas
    if not (-90.0 <= latitude <= 90.0) or not (-180.0 <= longitude <= 180.0):
        raise HTTPException(400, "Coordenadas fora do intervalo geográfico válido")

    # Validação do tipo de imagem
    if foto.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(400, f"Tipo de arquivo não suportado: {foto.content_type}")

    # Lê o conteúdo respeitando o limite — UploadFile não impõe sozinho
    conteudo = await foto.read()
    if len(conteudo) > MAX_FOTO_BYTES:
        raise HTTPException(413, "Foto excede 5 MB")
    if len(conteudo) == 0:
        raise HTTPException(400, "Foto vazia")

    # Nome do arquivo é gerado pelo servidor — nunca usar o do cliente
    ext = ".jpg"
    if foto.content_type == "image/png":
        ext = ".png"
    elif foto.content_type == "image/webp":
        ext = ".webp"

    nome_arquivo = f"{uuid.uuid4().hex}{ext}"
    destino = UPLOAD_DIR / nome_arquivo
    with open(destino, "wb") as fh:
        fh.write(conteudo)

    agora = datetime.utcnow()
    report = AlagamentoReportado(
        usuario_id=user.id,
        latitude=latitude,
        longitude=longitude,
        descricao=(descricao or "").strip()[:500] or None,
        foto_path=f"static/reports/{nome_arquivo}",
        criado_em=agora,
        expira_em=agora + timedelta(hours=REPORT_TTL_HOURS),
        status="ativo",
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    return _build_response(report, request)


@router.get("/alagamentos", response_model=list[AlagamentoReportadoResponse])
def listar_reports_ativos(
    request: Request,
    db: Session = Depends(get_db),
    user: Usuario = Depends(get_current_user),
):
    """Lista reports ainda dentro do TTL. Expirados são filtrados na query."""
    agora = datetime.utcnow()
    reports = (
        db.query(AlagamentoReportado)
        .filter(
            AlagamentoReportado.status == "ativo",
            AlagamentoReportado.expira_em > agora,
        )
        .order_by(AlagamentoReportado.criado_em.desc())
        .limit(200)
        .all()
    )
    return [_build_response(r, request) for r in reports]


@router.get("/alagamentos/meus", response_model=list[AlagamentoReportadoResponse])
def listar_meus_reports(
    request: Request,
    db: Session = Depends(get_db),
    user: Usuario = Depends(get_current_user),
):
    """Lista os reports do próprio usuário, ativos e expirados. Reports
    cujo TTL passou são devolvidos com status 'expirado'."""
    agora = datetime.utcnow()
    reports = (
        db.query(AlagamentoReportado)
        .filter(AlagamentoReportado.usuario_id == user.id)
        .order_by(AlagamentoReportado.criado_em.desc())
        .limit(100)
        .all()
    )
    resultado = []
    for r in reports:
        item = _build_response(r, request)
        if r.status == "ativo" and r.expira_em <= agora:
            item["status"] = "expirado"
        resultado.append(item)
    return resultado


@router.delete("/alagamentos/{report_id}", status_code=204)
def remover_report(
    report_id: int,
    db: Session = Depends(get_db),
    user: Usuario = Depends(get_current_user),
):
    """Remove um report. Permitido para o dono ou para admin."""
    report = db.query(AlagamentoReportado).filter_by(id=report_id).first()
    if not report:
        raise HTTPException(404, "Report não encontrado")

    is_owner = report.usuario_id == user.id
    is_admin = user.nivel_acesso == "admin"
    if not (is_owner or is_admin):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Sem permissão para remover este report")

    # Best-effort: apaga o arquivo também
    if report.foto_path:
        try:
            Path(report.foto_path).unlink(missing_ok=True)
        except OSError:
            pass

    db.delete(report)
    db.commit()
    return None
