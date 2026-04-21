import time
import tempfile
import os
import logging
from fastapi import UploadFile
from app.services.ai_service import predict

logger = logging.getLogger(__name__)


async def analyze_frame(image: UploadFile) -> dict:
    start_time = time.time()

    suffix = os.path.splitext(image.filename or "img.jpg")[1]
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        content = await image.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        results = predict(tmp_path)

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
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def classify_flood_level(coverage_percent: float) -> tuple[str, str]:
    if coverage_percent < 5:
        return "SEM_ALAGAMENTO", "cinza"
    elif coverage_percent < 20:
        return "LEVE", "verde"
    elif coverage_percent < 50:
        return "MODERADO", "amarelo"
    else:
        return "SEVERO", "vermelho"