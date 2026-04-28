from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func, text

from app.database import get_db
from app.models import Alagamento, Camera, Alerta, Regiao
from app.schemas import DashboardStats, DashboardCompleto
from app.auth.dependencies import get_current_user

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


# ======================================
# STATS
# ======================================
@router.get("/stats", response_model=DashboardStats)
def get_stats(
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    hoje = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)

    total_alagamentos = db.query(Alagamento).filter_by(status="ativo").count()
    total_cameras = db.query(Camera).filter_by(status="ativo").count()
    total_alertas = db.query(Alerta).filter(Alerta.data_envio >= hoje).count()

    alagamentos_regiao = (
        db.query(Regiao.nome, func.count(Alagamento.id))
        .join(Alagamento, Alagamento.regiao_id == Regiao.id)
        .filter(Alagamento.status == "ativo")
        .group_by(Regiao.nome)
        .all()
    )

    return DashboardStats(
        total_alagamentos_ativos=total_alagamentos,
        total_cameras_ativas=total_cameras,
        total_alertas_hoje=total_alertas,
        alagamentos_por_regiao=[
            {"regiao": nome, "total": total}
            for nome, total in alagamentos_regiao
        ],
    )


# ======================================
# HISTÓRICO
# ======================================
@router.get("/historico")
def get_historico(
    dias: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    desde = datetime.utcnow() - timedelta(days=dias)

    registros = (
        db.query(
            func.date(Alagamento.data_hora).label("data"),
            func.count(Alagamento.id),
            func.avg(Alagamento.nivel_agua),
        )
        .filter(Alagamento.data_hora >= desde)
        .group_by(func.date(Alagamento.data_hora))
        .order_by(func.date(Alagamento.data_hora))
        .all()
    )

    return [
        {
            "data": str(r[0]),
            "total_ocorrencias": r[1],
            "nivel_agua_medio": round(float(r[2] or 0), 2),
        }
        for r in registros
    ]


# ======================================
# ALERTAS
# ======================================
@router.get("/alertas")
def get_alertas_recentes(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    alertas = (
        db.query(Alerta)
        .order_by(Alerta.data_envio.desc())
        .limit(limit)
        .all()
    )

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


# ======================================
# DASHBOARD COMPLETO (ROBUSTO)
# ======================================
@router.get("/completo", response_model=DashboardCompleto)
def dashboard_completo(
    data_inicio: datetime = None,
    data_fim: datetime = None,
    regiao_id: int = None,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):

    # ======================================
    # CONSTRUÇÃO SEGURA DO WHERE
    # ======================================
    filtros = ["1=1"]
    params = {}

    if data_inicio:
        filtros.append("a.data_hora >= :data_inicio")
        params["data_inicio"] = data_inicio

    if data_fim:
        filtros.append("a.data_hora <= :data_fim")
        params["data_fim"] = data_fim

    if regiao_id:
        filtros.append("a.regiao_id = :regiao_id")
        params["regiao_id"] = regiao_id

    where_clause = "WHERE " + " AND ".join(filtros)

    # ======================================
    # RESUMO
    # ======================================
    resumo = db.execute(text(f"""
        SELECT
            COUNT(*) FILTER (WHERE status = 'ativo') AS ativos,
            COUNT(*) FILTER (WHERE status = 'monitorando') AS monitorando,
            COUNT(*) FILTER (WHERE status = 'resolvido') AS resolvidos,
            COUNT(*) FILTER (WHERE status = 'falso_positivo') AS falsos,
            COUNT(*) AS total
        FROM alagamento a
        {where_clause}
    """), params).first()

    # ======================================
    # BAIRROS
    # ======================================
    bairros = db.execute(text(f"""
        SELECT COUNT(DISTINCT regiao_id) AS total
        FROM alagamento a
        {where_clause}
    """), params).first()

    # ======================================
    # MÉDIA
    # ======================================
    media = db.execute(text(f"""
        SELECT COALESCE(AVG(nivel_agua), 0) AS media
        FROM alagamento a
        {where_clause}
    """), params).first()

    # ======================================
    # RISCO (CORRIGIDO COM FILTRO)
    # ======================================
    percentual = db.execute(text(f"""
        SELECT 
            nr.descricao AS risco,
            COUNT(*) * 100.0 / NULLIF((SELECT COUNT(*) FROM alagamento a {where_clause}), 0) AS percentual
        FROM alagamento a
        LEFT JOIN nivel_risco nr ON nr.id = a.risco_id
        {where_clause}
        GROUP BY nr.descricao
    """), params).fetchall()

    # ======================================
    # EVOLUÇÃO
    # ======================================
    evolucao = db.execute(text(f"""
        SELECT DATE(a.data_hora) AS data, COUNT(*) AS quantidade
        FROM alagamento a
        {where_clause}
        GROUP BY DATE(a.data_hora)
        ORDER BY DATE(a.data_hora)
    """), params).fetchall()

    # ======================================
    # RECENTES
    # ======================================
    recentes = db.execute(text(f"""
        SELECT 
            a.id,
            a.nivel_agua,
            a.status,
            nr.descricao AS risco,
            r.nome AS regiao,
            a.data_hora
        FROM alagamento a
        LEFT JOIN nivel_risco nr ON nr.id = a.risco_id
        LEFT JOIN regiao r ON r.id = a.regiao_id
        {where_clause}
        ORDER BY a.data_hora DESC
        LIMIT 10
    """), params).fetchall()

    # ======================================
    # MAPA (CORRIGIDO GEOMETRY + WHERE)
    # ======================================
    mapa = db.execute(text(f"""
        SELECT 
            a.id,
            a.nivel_agua,
            a.status,
            nr.descricao AS risco,
            r.nome AS regiao,
            ST_AsText(a.localizacao) AS localizacao
        FROM alagamento a
        LEFT JOIN nivel_risco nr ON nr.id = a.risco_id
        LEFT JOIN regiao r ON r.id = a.regiao_id
        {where_clause}
        AND a.localizacao IS NOT NULL
    """), params).fetchall()

    # ======================================
    # RESPONSE
    # ======================================
    return {
        "resumo": {
            "total": resumo.total,
            "ativos": resumo.ativos,
            "monitorando": resumo.monitorando,
            "resolvidos": resumo.resolvidos,
            "falsos": resumo.falsos,
        },
        "bairros_afetados": bairros.total,
        "media_nivel_agua": float(media.media or 0),

        "percentual_risco": [
            {"risco": r[0], "percentual": float(r[1] or 0)}
            for r in percentual
        ],

        "evolucao": [
            {"data": str(r[0]), "quantidade": r[1]}
            for r in evolucao
        ],

        "recentes": [
            {
                "id": r[0],
                "nivel_agua": r[1],
                "status": r[2],
                "risco": r[3],
                "regiao": r[4],
                "data": str(r[5]),
            }
            for r in recentes
        ],

        "mapa": [
            {
                "id": r[0],
                "nivel_agua": r[1],
                "status": r[2],
                "risco": r[3],
                "regiao": r[4],
                "localizacao": r[5],
            }
            for r in mapa
        ],
    }