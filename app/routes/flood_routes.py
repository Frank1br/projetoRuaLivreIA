import time
import logging
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Camera, DeteccaoIA, Alagamento, NivelRisco, LogIA
from app.schemas import DeteccaoResponse, AlagamentoResponse
from app.services.detection_service import analyze_frame
from app.services.alert_service import criar_alerta
from app.services.validators import validar_camera_existe
from app.auth.dependencies import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/flood", tags=["Deteccao de Alagamento"])


@router.post("/analyze/{camera_id}", response_model=DeteccaoResponse)
async def analyze_camera_frame(
    camera_id: int,
    image: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    start = time.time()
    camera = validar_camera_existe(db, camera_id)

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

    deteccao = DeteccaoIA(
        camera_id=camera_id,
        confianca=resultado["confidence"],
        nivel_agua_estimado=resultado["coverage_percent"],
    )
    db.add(deteccao)
    db.flush()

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

    log = LogIA(
        camera_id=camera_id,
        tempo_processamento=resultado["tempo_processamento_ms"],
        erro=False,
        descricao=f"Nivel: {resultado['nivel']}, Cobertura: {resultado['coverage_percent']}%"
    )
    db.add(log)
    db.commit()

    return DeteccaoResponse(
        camera_id=camera_id,
        coverage_percent=resultado["coverage_percent"],
        confidence=resultado["confidence"],
        regions_detected=resultado["regions_detected"],
        nivel=resultado["nivel"],
        cor=resultado["cor"],
        tempo_processamento_ms=resultado["tempo_processamento_ms"],
    )


@router.get("/alagamentos", response_model=list[AlagamentoResponse])
def listar_alagamentos_ativos(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return db.query(Alagamento).filter_by(status="ativo").order_by(Alagamento.data_hora.desc()).limit(50).all()


@router.get("/alagamentos/{alagamento_id}", response_model=AlagamentoResponse)
def detalhe_alagamento(alagamento_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    alagamento = db.query(Alagamento).filter_by(id=alagamento_id).first()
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