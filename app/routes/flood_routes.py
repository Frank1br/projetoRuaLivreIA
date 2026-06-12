import time
import logging
from datetime import datetime, timedelta
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload
from app.database import get_db
from app.models import Camera, DeteccaoIA, Alagamento, LogIA
from app.schemas import AlagamentoResponse
from app.services.detection_service import analyze_frame, processar_deteccao, monitor_lpa
from app.services.validators import validar_camera_existe
from app.auth.dependencies import get_current_user, require_admin
from app.services.ipp_service import calcular_ipp, calcular_ipp_todas_cameras

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/flood", tags=["Deteccao de Alagamento"])


@router.post("/analyze/{camera_id}")
async def analyze_camera_frame(
    camera_id: int,
    image: UploadFile = File(...),
    db: Session = Depends(get_db),
    user=Depends(require_admin),
):
    start = time.time()
    camera = validar_camera_existe(db, camera_id)

    # Rodar IA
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

    # Persistir deteccao + derivar alagamento/risco/IPP/LPA2v (logica compartilhada
    # com o worker de ingestao das cameras de Praia Grande).
    return processar_deteccao(db, camera, resultado)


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