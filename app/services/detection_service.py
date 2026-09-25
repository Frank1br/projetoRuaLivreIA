import time
import tempfile
import os
import logging
import cv2
import numpy as np
from fastapi import UploadFile
from app.config import get_settings
from app.services.ai_service import predict
from app.services.paraconsistent import MonitorAlagamentoParaconsistente

logger = logging.getLogger(__name__)

monitor_lpa = MonitorAlagamentoParaconsistente()


class ImagemIlegivelError(ValueError):
    """A imagem não pôde ser decodificada; nenhum especialista deve opinar sobre ela."""


def especialista_opencv_desfavoravel(image_path: str, kernel_gauss: int | None = 15) -> float:
    """
    Simula o Especialista 2 (Visão Clássica): Retorna a evidência desfavorável (lambda).
    Em áreas urbanas (asfalto/calçamento), o chão tem alta textura (arestas).
    A água da enchente atua como um espelho liso, escondendo essa textura.

    kernel_gauss: tamanho do kernel do filtro Gaussiano (ímpar). None ou 0 = sem filtro.
    """
    img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise ImagemIlegivelError(f"OpenCV nao conseguiu ler a imagem: {image_path}")

    # Aplica um desfoque para ignorar ruídos pequenos da câmera e marolas
    if kernel_gauss:
        img = cv2.GaussianBlur(img, (kernel_gauss, kernel_gauss), 0)

    # Aplica o filtro de Canny para detectar arestas (texturas do asfalto)
    edges = cv2.Canny(img, 50, 150)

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


def analisar_imagem(image_path: str, kernel_gauss: int | None = None) -> dict:
    """
    Pipeline completo do sistema especialista sobre uma imagem:
    YOLO -> mu, OpenCV -> lambda, NAP/ParaExtrctr -> estado lógico.
    Usado pela API, pelo CLI de análise e pelos testes.

    kernel_gauss: None usa o valor configurado (GAUSS_KERNEL); 0 = sem filtro.
    """
    start_time = time.time()
    if kernel_gauss is None:
        kernel_gauss = get_settings().gauss_kernel

    # Os dois especialistas precisam analisar a mesma imagem. O YOLO lê formatos
    # que o OpenCV não lê (ex.: AVIF via Pillow), então a leitura é validada antes.
    if cv2.imread(image_path, cv2.IMREAD_REDUCED_GRAYSCALE_8) is None:
        raise ImagemIlegivelError(
            f"Formato de imagem nao suportado ou arquivo corrompido: {os.path.basename(image_path)}"
        )

    # 1. Especialista 1: YOLOv11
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

    # Para a LPA2v: YOLO define a Evidência Favorável (mu).
    mu_yolo = confidence if coverage > 0 else 0.0

    # 2. Especialista 2: OpenCV Clássico
    lambda_opencv = especialista_opencv_desfavoravel(image_path, kernel_gauss)

    # 3. Nó de Análise Paraconsistente (NAP + ParaExtrctr)
    analise_lpa = monitor_lpa.analisar_ponto(mu_yolo=mu_yolo, lambda_opencv=lambda_opencv)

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
        "lambda_opencv": lambda_opencv,
        "analise_paraconsistente": analise_lpa,
    }


async def analyze_frame(image: UploadFile) -> dict:
    suffix = os.path.splitext(image.filename or "img.jpg")[1]
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        content = await image.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        return analisar_imagem(tmp_path)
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
