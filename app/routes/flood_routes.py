import time
import logging
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Camera, DeteccaoIA, Alagamento, NivelRisco, LogIA
from app.schemas import DeteccaoResponse, AlagamentoResponse
from app.services.detection_service import analyze_frame
from app.services.alert_service import criar_alerta
from app.services.validators import validar_camera_existe, validar_consistencia_alagamento
from app.auth.dependencies import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/flood", tags=["Detecção de Alagamento"])


@router.post("/analyze/{camera_id}", response_model=DeteccaoResponse)
async def analyze_camera_frame(
    camera_id: int,
    image: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """
    Endpoint principal: recebe um frame de câmera e retorna a análise de alagamento.

    Fluxo:
    1. Valida se a câmera existe
    2. Roda inferência YOLO
    3. Salva detecção no banco
    4. Se detectou alagamento, cria registro e alerta
    5. Registra log de processamento
    """
    start = time.time()

    # 1. Validar câmera
    camera = validar_camera_existe(db, camera_id)

    # 2. Rodar IA
    try:
        resultado = await analyze_frame(image)
    except Exception as e:
        # Registrar erro no log
        log = LogIA(
            camera_id=camera_id,
            tempo_processamento=(time.time() - start) * 1000,
            erro=True,
            descricao=f"Erro na inferência: {str(e)}"
        )
        db.add(log)
        db.commit()
        logger.error(f"Erro ao analisar frame da câmera {camera_id}: {e}")
        raise HTTPException(500, f"Erro ao processar imagem: {str(e)}")

    # 3. Salvar detecção
    deteccao = DeteccaoIA(
        camera_id=camera_id,
        confianca=resultado["confidence"],
        nivel_agua_estimado=resultado["coverage_percent"],
    )
    db.add(deteccao)
    db.flush()  # Gera o ID sem commitar ainda

    # 4. Se detectou alagamento, criar registro
    alagamento_id = None
    if resultado["nivel"] != "SEM_ALAGAMENTO":
        # Buscar nível de risco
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
        alagamento_id = alagamento.id

        # Criar alerta se necessário
        criar_alerta(db, alagamento.id, resultado["nivel"])

    # 5. Registrar log de processamento
    log = LogIA(
        camera_id=camera_id,
        tempo_processamento=resultado["tempo_processamento_ms"],
        erro=False,
        descricao=f"Nível: {resultado['nivel']}, Cobertura: {resultado['coverage_percent']}%"
    )
    db.add(log)

    # Commitar tudo junto (transação única)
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
def listar_alagamentos_ativos(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Lista todos os alagamentos ativos."""
    alagamentos = (
        db.query(Alagamento)
        .filter_by(status="ativo")
        .order_by(Alagamento.data_hora.desc())
        .limit(50)
        .all()
    )
    return alagamentos


@router.get("/alagamentos/{alagamento_id}", response_model=AlagamentoResponse)
def detalhe_alagamento(
    alagamento_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Retorna detalhes de um alagamento específico."""
    alagamento = db.query(Alagamento).filter_by(id=alagamento_id).first()
    if not alagamento:
        raise HTTPException(404, "Alagamento não encontrado")
    return alagamento


@router.patch("/alagamentos/{alagamento_id}/resolver")
def resolver_alagamento(
    alagamento_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Marca um alagamento como resolvido."""
    alagamento = db.query(Alagamento).filter_by(id=alagamento_id).first()
    if not alagamento:
        raise HTTPException(404, "Alagamento não encontrado")

    alagamento.status = "resolvido"
    db.commit()

    return {"message": f"Alagamento {alagamento_id} marcado como resolvido"}
