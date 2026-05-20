import time
import logging
from datetime import datetime, timedelta
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload
from app.database import get_db
from app.models import Camera, DeteccaoIA, Alagamento, NivelRisco, LogIA
from app.schemas import AlagamentoResponse
from app.services.detection_service import analyze_frame
from app.services.alert_service import criar_alerta
from app.services.validators import validar_camera_existe
from app.auth.dependencies import get_current_user, require_admin
from app.config import get_settings
from app.services.altitude_service import (
    get_altitude_com_cache,
    classificar_risco_altimetrico,
    calcular_fator_risco_altimetrico,
)
from app.services.ipp_service import calcular_ipp, calcular_ipp_todas_cameras
from app.services.paraconsistent import MonitorAlagamentoParaconsistente

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/flood", tags=["Deteccao de Alagamento"])

# Instancia unica do monitor paraconsistente
monitor_lpa = MonitorAlagamentoParaconsistente()


@router.post("/analyze/{camera_id}")
async def analyze_camera_frame(
    camera_id: int,
    image: UploadFile = File(...),
    db: Session = Depends(get_db),
    user=Depends(require_admin),
):
    start = time.time()
    camera = validar_camera_existe(db, camera_id)

    # 1. Rodar IA
    try:
        resultado = await analyze_frame(image)
    except Exception as e:
        log = LogIA(
            camera_id=camera_id,
            tempo_processamento=(time.time() - start) * 1000,
            erro=True,
            descricao=f"Erro na inferencia: {str(e)}"
        )
        db.add(log)
        db.commit()
        raise HTTPException(500, f"Erro ao processar imagem: {str(e)}")

    # 2. Salvar deteccao
    deteccao = DeteccaoIA(
        camera_id=camera_id,
        confianca=resultado["confidence"],
        nivel_agua_estimado=resultado["coverage_percent"],
    )
    db.add(deteccao)
    db.flush()

    # 3. Registrar alagamento se detectado
    if resultado["nivel"] != "SEM_ALAGAMENTO":
        risco = db.query(NivelRisco).filter(
            NivelRisco.limite_min <= resultado["coverage_percent"],
            NivelRisco.limite_max >= resultado["coverage_percent"],
        ).first()

        alagamento = Alagamento(
            camera_id=camera_id,
            regiao_id=camera.regiao_id,
            deteccao_id=deteccao.id,
            risco_id=risco.id if risco else None,
            nivel_agua=resultado["coverage_percent"],
            confianca=resultado["confidence"],
            localizacao=camera.localizacao,
            status="ativo",
        )
        db.add(alagamento)
        db.flush()
        criar_alerta(db, alagamento.id, resultado["nivel"])

    # 4. Log de processamento
    log = LogIA(
        camera_id=camera_id,
        tempo_processamento=resultado["tempo_processamento_ms"],
        erro=False,
        descricao=f"Nivel: {resultado['nivel']}, Cobertura: {resultado['coverage_percent']}%"
    )
    db.add(log)
    db.commit()

    # 5. Altitude com cache — persiste no banco se vier da API externa
    settings       = get_settings()
    altitude       = get_altitude_com_cache(db, camera, google_api_key=settings.google_elevation_api_key)
    risco_alt      = classificar_risco_altimetrico(altitude)
    fator_risco    = calcular_fator_risco_altimetrico(altitude)
    score_ajustado = resultado["coverage_percent"] * fator_risco

    # 6. Historico para analise paraconsistente
    trinta_dias = datetime.utcnow() - timedelta(days=30)
    total_ocorrencias = (
        db.query(Alagamento)
        .filter(
            Alagamento.camera_id == camera_id,
            Alagamento.data_hora >= trinta_dias,
        )
        .count()
    )

    # 7. Analise paraconsistente
    analise_lpa = monitor_lpa.analisar_ponto(
        coverage_percent=resultado["coverage_percent"],
        confidence=resultado["confidence"],
        total_ocorrencias=total_ocorrencias,
        dias_historico=30,
    )

    # 8. IPP ajustado pelo grau de certeza da LPA2v
    ipp_data  = calcular_ipp(db, camera_id, dias=30)
    ipp_aj    = ipp_data["ipp"] * (1 + analise_lpa["grau_certeza"])

    return {
        "camera_id":               camera_id,
        "coverage_percent":        resultado["coverage_percent"],
        "confidence":              resultado["confidence"],
        "regions_detected":        resultado["regions_detected"],
        "nivel":                   resultado["nivel"],
        "cor":                     resultado["cor"],
        "tempo_processamento_ms":  resultado["tempo_processamento_ms"],
        "analise_paraconsistente": analise_lpa,
        "altitude": {
            "metros":        altitude,
            "fator_risco":   fator_risco,
            "classificacao": risco_alt["nivel"],
            "descricao":     risco_alt["descricao"],
        },
        "score_ajustado": round(score_ajustado, 2),
        "ipp": {
            "base":          ipp_data["ipp"],
            "ajustado":      round(ipp_aj, 4),
            "classificacao": ipp_data["classificacao"],
        },
    }


@router.get("/alagamentos", response_model=list[AlagamentoResponse])
def listar_alagamentos_ativos(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return (
        db.query(Alagamento)
        .options(joinedload(Alagamento.camera))
        .filter_by(status="ativo")
        .order_by(Alagamento.data_hora.desc())
        .limit(50)
        .all()
    )


@router.get("/alagamentos/{alagamento_id}", response_model=AlagamentoResponse)
def detalhe_alagamento(alagamento_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    alagamento = db.query(Alagamento).options(joinedload(Alagamento.camera)).filter_by(id=alagamento_id).first()
    if not alagamento:
        raise HTTPException(404, "Alagamento nao encontrado")
    return alagamento


@router.patch("/alagamentos/{alagamento_id}/resolver")
def resolver_alagamento(alagamento_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    alagamento = db.query(Alagamento).filter_by(id=alagamento_id).first()
    if not alagamento:
        raise HTTPException(404, "Alagamento nao encontrado")
    alagamento.status = "resolvido"
    db.commit()
    return {"message": f"Alagamento {alagamento_id} resolvido"}


@router.get("/ipp/{camera_id}")
def get_ipp_camera(
    camera_id: int,
    dias: int = 30,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Retorna o Indice de Periculosidade por Ponto de uma camera."""
    validar_camera_existe(db, camera_id)
    resultado = calcular_ipp(db, camera_id, dias)
    resultado["camera_id"] = camera_id
    return resultado


@router.get("/ipp")
def get_ipp_ranking(
    dias: int = 30,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Retorna o ranking de periculosidade de todas as cameras ativas."""
    cameras = db.query(Camera.id).filter_by(status="ativo").all()
    camera_ids = [c.id for c in cameras]
    return calcular_ipp_todas_cameras(db, camera_ids, dias)


@router.get("/paraconsistent/{camera_id}")
def analise_paraconsistente_camera(
    camera_id: int,
    dias: int = 30,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Retorna a analise paraconsistente da ultima deteccao da camera."""
    validar_camera_existe(db, camera_id)

    ultima = (
        db.query(DeteccaoIA)
        .filter_by(camera_id=camera_id)
        .order_by(DeteccaoIA.data_hora.desc())
        .first()
    )

    if not ultima:
        raise HTTPException(404, "Nenhuma deteccao encontrada para esta camera")

    desde = datetime.utcnow() - timedelta(days=dias)
    total_ocorrencias = (
        db.query(Alagamento)
        .filter(
            Alagamento.camera_id == camera_id,
            Alagamento.data_hora >= desde,
        )
        .count()
    )

    analise = monitor_lpa.analisar_ponto(
        coverage_percent=ultima.nivel_agua_estimado or 0,
        confidence=ultima.confianca or 0,
        total_ocorrencias=total_ocorrencias,
        dias_historico=dias,
    )

    return {
        "camera_id":   camera_id,
        "deteccao_id": ultima.id,
        "data_hora":   str(ultima.data_hora),
        "analise":     analise,
    }