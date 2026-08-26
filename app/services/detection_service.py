import time
import tempfile
import os
import logging
import cv2
import numpy as np
from fastapi import UploadFile
from app.services.ai_service import predict

logger = logging.getLogger(__name__)

def especialista_opencv_desfavoravel(image_path: str) -> float:
    """
    Simula o Especialista 2 (Visão Clássica): Retorna a evidência desfavorável (lambda).
    Em áreas urbanas (asfalto/calçamento), o chão tem alta textura (arestas).
    A água da enchente atua como um espelho liso, escondendo essa textura.
    """
    img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
    if img is None:
        return 1.0 
        
    # Aplica um desfoque leve para ignorar ruídos pequenos da câmera
    blurred = cv2.GaussianBlur(img, (15, 15), 0)
    
    # Aplica o filtro de Canny para detectar arestas (texturas do asfalto)
    edges = cv2.Canny(blurred, 50, 150)
    
    # Calcula a densidade de arestas (percentual de pixels que são linhas/texturas)
    total_pixels = edges.shape[0] * edges.shape[1]
    edge_pixels = np.sum(edges == 255)
    densidade_textura = edge_pixels / total_pixels
    
    # Regra urbana:
    # Se a densidade for alta (ex: > 8% da imagem tem textura asfáltica), não há alagamento severo.
    # Se a densidade for muito baixa (tudo liso), a água cobriu o chão.
    # Lambda = 1 (Muita evidência que NÃO é enchente), Lambda = 0 (Sem textura, logo, suspeito)
    lamb = min(densidade_textura / 0.08, 1.0)
    
    return float(round(lamb, 4))


async def analyze_frame(image: UploadFile) -> dict:
    start_time = time.time()

    suffix = os.path.splitext(image.filename or "img.jpg")[1]
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        content = await image.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        # 1. Especialista 1: YOLOv11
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
                    
        # Para a LPA2v: YOLO define a Evidência Favorável (mu).
        mu_yolo = confidence if coverage > 0 else 0.0

        # 2. Especialista 2: OpenCV Clássico
        lambda_opencv = especialista_opencv_desfavoravel(tmp_path)

        nivel, cor = classify_flood_level(coverage)
        elapsed_ms = (time.time() - start_time) * 1000

        return {
            "coverage_percent": float(round(coverage, 2)),
            "confidence": float(round(confidence, 4)),
            "regions_detected": int(regions),
            "nivel": nivel,
            "cor": cor,
            "tempo_processamento_ms": float(round(elapsed_ms, 1)),
            "mu_yolo": mu_yolo,
            "lambda_opencv": lambda_opencv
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