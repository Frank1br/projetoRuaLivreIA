from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import get_db
from app.models import Alagamento, Camera, Alerta, Regiao
from app.schemas import DashboardStats
from app.auth.dependencies import get_current_user

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])

@router.get("/alagamento/media-por-regiao")
def media_por_regiao(db: Session = Depends(get_db)):
    resultado = db.query(
        Regiao.nome,
        func.avg(Alagamento.nivel_agua).label("media")
    ).join(Alagamento).group_by(Regiao.nome).all()
    
    return [{"nome": r.nome, "media": round(r.media, 2)} for r in resultado]

@router.get("/stats", response_model=DashboardStats)
def get_stats(db: Session = Depends(get_db), user=Depends(get_current_user)):
    hoje = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)

    total_alagamentos = db.query(Alagamento).filter_by(status="ativo").count()
    total_cameras = db.query(Camera).filter_by(status="ativo").count()
    total_alertas = db.query(Alerta).filter(Alerta.data_envio >= hoje).count()

    # Bairros distintos monitorados — base para a métrica de cobertura na Home do app.
    total_bairros = (
        db.query(func.count(func.distinct(Camera.bairro)))
        .filter(Camera.bairro.isnot(None), Camera.bairro != "")
        .scalar()
    ) or 0

    alagamentos_regiao = (
        db.query(Regiao.nome, func.count(Alagamento.id).label("total"))
        .join(Alagamento, Alagamento.regiao_id == Regiao.id)
        .filter(Alagamento.status == "ativo")
        .group_by(Regiao.nome)
        .all()
    )

    return DashboardStats(
        total_alagamentos_ativos=total_alagamentos,
        total_cameras_ativas=total_cameras,
        total_alertas_hoje=total_alertas,
        total_bairros_monitorados=total_bairros,
        alagamentos_por_regiao=[{"regiao": nome, "total": total} for nome, total in alagamentos_regiao],
    )


@router.get("/historico")
def get_historico(dias: int = Query(default=30, ge=1, le=365), db: Session = Depends(get_db), user=Depends(get_current_user)):
    desde = datetime.utcnow() - timedelta(days=dias)

    registros = (
        db.query(
            func.date(Alagamento.data_hora).label("data"),
            func.count(Alagamento.id).label("total"),
            func.avg(Alagamento.nivel_agua).label("nivel_medio"),
        )
        .filter(Alagamento.data_hora >= desde)
        .group_by(func.date(Alagamento.data_hora))
        .order_by(func.date(Alagamento.data_hora))
        .all()
    )

    return [
        {"data": str(r.data), "total_ocorrencias": r.total, "nivel_agua_medio": round(float(r.nivel_medio or 0), 2)}
        for r in registros
    ]


@router.get("/alertas")
def get_alertas_recentes(limit: int = Query(default=20, ge=1, le=100), db: Session = Depends(get_db), user=Depends(get_current_user)):
    alertas = db.query(Alerta).order_by(Alerta.data_envio.desc()).limit(limit).all()

    return [
        {
            "id": a.id,
            "alagamento_id": a.alagamento_id,
            "mensagem": a.mensagem,
            "enviado": a.enviado,
            "data_envio": str(a.data_envio) if a.data_envio else None,
        }
        for a in alertas
    ]