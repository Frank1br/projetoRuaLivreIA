import time
import tempfile
import os
import logging
from datetime import datetime, timedelta

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.models import Camera, DeteccaoIA, Alagamento, NivelRisco, LogIA
from app.services.ai_service import predict
from app.services.alert_service import criar_alerta
from app.config import get_settings
from app.services.altitude_service import (
    get_altitude_com_cache,
    classificar_risco_altimetrico,
    calcular_fator_risco_altimetrico,
)
from app.services.ipp_service import calcular_ipp
from app.services.paraconsistent import MonitorAlagamentoParaconsistente

logger = logging.getLogger(__name__)

# Instancia unica do monitor paraconsistente (stateless — pode ser compartilhada
# entre a rota HTTP e o worker de ingestao).
monitor_lpa = MonitorAlagamentoParaconsistente()


def _run_yolo(image_path: str) -> dict:
    """Roda o YOLO sobre um arquivo de imagem e resume a deteccao."""
    start_time = time.time()
    results = predict(image_path)

    coverage = 0.0
    confidence = 0.0
    regions = 0

    for result in results:
        if result.masks is not None:
            mask = result.masks.data.cpu().numpy()
            total_pixels = mask.shape[1] * mask.shape[2]
            water_pixels = mask.sum()
            coverage = (water_pixels / total_pixels) * 100
            regions = len(result.masks)

            if result.boxes is not None and len(result.boxes.conf) > 0:
                confidence = float(result.boxes.conf.mean())

    nivel, cor = classify_flood_level(coverage)
    elapsed_ms = (time.time() - start_time) * 1000

    return {
        "coverage_percent": float(round(coverage, 2)),
        "confidence": float(round(confidence, 4)),
        "regions_detected": int(regions),
        "nivel": nivel,
        "cor": cor,
        "tempo_processamento_ms": float(round(elapsed_ms, 1)),
    }


def analyze_frame_bytes(image_bytes: bytes, suffix: str = ".jpg") -> dict:
    """Roda o YOLO sobre os bytes de uma imagem (ex.: snapshot de camera)."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(image_bytes)
        tmp_path = tmp.name
    try:
        return _run_yolo(tmp_path)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


async def analyze_frame(image: UploadFile) -> dict:
    suffix = os.path.splitext(image.filename or "img.jpg")[1] or ".jpg"
    content = await image.read()
    return analyze_frame_bytes(content, suffix=suffix)


def classify_flood_level(coverage_percent: float) -> tuple[str, str]:
    if coverage_percent < 5:
        return "SEM_ALAGAMENTO", "cinza"
    elif coverage_percent < 20:
        return "LEVE", "verde"
    elif coverage_percent < 50:
        return "MODERADO", "amarelo"
    else:
        return "SEVERO", "vermelho"


def processar_deteccao(db: Session, camera: Camera, resultado: dict) -> dict:
    """Persiste uma deteccao e deriva alagamento/alerta/risco/IPP/LPA2v.

    Compartilhado entre a rota POST /flood/analyze e o worker de ingestao —
    ambos produzem `resultado` (via analyze_frame/analyze_frame_bytes) e
    delegam a persistencia aqui. Faz commit ao final.
    """
    camera_id = camera.id

    # 1. Salvar deteccao
    deteccao = DeteccaoIA(
        camera_id=camera_id,
        confianca=resultado["confidence"],
        nivel_agua_estimado=resultado["coverage_percent"],
    )
    db.add(deteccao)
    db.flush()

    # 2. Registrar alagamento se detectado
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

    # 3. Log de processamento
    log = LogIA(
        camera_id=camera_id,
        tempo_processamento=resultado["tempo_processamento_ms"],
        erro=False,
        descricao=f"Nivel: {resultado['nivel']}, Cobertura: {resultado['coverage_percent']}%",
    )
    db.add(log)
    db.commit()

    # 4. Altitude com cache — persiste no banco se vier da API externa
    settings       = get_settings()
    altitude       = get_altitude_com_cache(db, camera, google_api_key=settings.google_elevation_api_key)
    risco_alt      = classificar_risco_altimetrico(altitude)
    fator_risco    = calcular_fator_risco_altimetrico(altitude)
    score_ajustado = resultado["coverage_percent"] * fator_risco

    # 5. Historico para analise paraconsistente
    trinta_dias = datetime.utcnow() - timedelta(days=30)
    total_ocorrencias = (
        db.query(Alagamento)
        .filter(
            Alagamento.camera_id == camera_id,
            Alagamento.data_hora >= trinta_dias,
        )
        .count()
    )

    # 6. Analise paraconsistente
    analise_lpa = monitor_lpa.analisar_ponto(
        coverage_percent=resultado["coverage_percent"],
        confidence=resultado["confidence"],
        total_ocorrencias=total_ocorrencias,
        dias_historico=30,
    )

    # 7. IPP ajustado pelo grau de certeza da LPA2v
    ipp_data = calcular_ipp(db, camera_id, dias=30)
    ipp_aj   = ipp_data["ipp"] * (1 + analise_lpa["grau_certeza"])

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
