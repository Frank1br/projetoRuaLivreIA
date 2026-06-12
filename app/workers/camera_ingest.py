"""
Worker de ingestao das cameras de Praia Grande.

Loop assincrono que, a cada CAMERA_POLL_INTERVAL_SECONDS, captura o snapshot
de cada camera detectavel, roda o YOLO e persiste a deteccao reutilizando a
mesma logica da rota POST /flood/analyze (processar_deteccao).

Opt-in via CAMERA_INGEST_ENABLED=true. Iniciado no startup do FastAPI.
"""

import asyncio
import logging
import time

from app.config import get_settings
from app.database import SessionLocal
from app.models import Camera, LogIA
from app.services.praia_grande_client import capturar_snapshot
from app.services.detection_service import analyze_frame_bytes, processar_deteccao

logger = logging.getLogger(__name__)


def _processar_camera_sync(camera_id: int) -> None:
    """Captura + inferencia + persistencia de UMA camera. Bloqueante —
    chamado via executor. Cada chamada usa sua propria sessao de banco."""
    db = SessionLocal()
    try:
        camera = db.query(Camera).filter_by(id=camera_id).first()
        if not camera:
            return

        imagem = capturar_snapshot(camera.external_name, camera.external_server)
        if imagem is None:
            db.add(LogIA(
                camera_id=camera.id,
                tempo_processamento=0,
                erro=True,
                descricao="Snapshot indisponivel",
            ))
            db.commit()
            return

        start = time.time()
        try:
            resultado = analyze_frame_bytes(imagem)
            processar_deteccao(db, camera, resultado)
        except Exception as e:
            db.rollback()
            db.add(LogIA(
                camera_id=camera.id,
                tempo_processamento=(time.time() - start) * 1000,
                erro=True,
                descricao=f"Erro na inferencia: {e}",
            ))
            db.commit()
            logger.exception("Erro processando camera %s", camera.id)
    finally:
        db.close()


def _listar_cameras_detectaveis() -> list[int]:
    db = SessionLocal()
    try:
        rows = (
            db.query(Camera.id)
            .filter(
                Camera.fonte_tipo == "snapshot",
                Camera.status == "ativo",
                Camera.detectavel.is_(True),
            )
            .all()
        )
        return [r.id for r in rows]
    finally:
        db.close()


async def loop_ingestao() -> None:
    settings = get_settings()
    intervalo = settings.camera_poll_interval_seconds
    loop = asyncio.get_running_loop()

    logger.info("Worker de ingestao iniciado (intervalo=%ss)", intervalo)
    while True:
        ciclo_inicio = time.time()
        try:
            camera_ids = await loop.run_in_executor(None, _listar_cameras_detectaveis)
            logger.info("Ingestao: %d cameras detectaveis neste ciclo", len(camera_ids))
            # Serializado para nao martelar o portal nem saturar a GPU/CPU.
            for camera_id in camera_ids:
                await loop.run_in_executor(None, _processar_camera_sync, camera_id)
        except asyncio.CancelledError:
            logger.info("Worker de ingestao cancelado")
            raise
        except Exception:
            logger.exception("Falha no ciclo de ingestao")

        decorrido = time.time() - ciclo_inicio
        await asyncio.sleep(max(1.0, intervalo - decorrido))
