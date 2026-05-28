"""
RuaLivreIA - Cliente de Captura com Segmentacao Visual (modo local)
====================================================================

Roda o YOLO localmente para desenhar as mascaras de segmentacao
sobre o frame em tempo real. Modo 100% offline — nao envia nada
para a API.

Uso:
    python camera_client.py                          # Webcam padrao
    python camera_client.py --camera 1               # Segunda webcam
    python camera_client.py --rtsp rtsp://IP:554/... # Camera RTSP
    python camera_client.py --check                  # Lista cameras
    python camera_client.py --no-model               # Sem YOLO local

Requisitos:
    pip install opencv-python ultralytics numpy

Autor: RuaLivreIA - FATEC Praia Grande, DSM 2026
"""

import cv2
import time
import argparse
import sys
import numpy as np
from datetime import datetime

try:
    from ultralytics import YOLO
    YOLO_DISPONIVEL = True
except ImportError:
    YOLO_DISPONIVEL = False


# ================================================================
# CONFIGURACAO
# ================================================================
MODEL_PATH  = "ml_models/rualivreia_flood_v1.pt"
CONFIDENCE  = 0.25
# ================================================================


CORES_NIVEL = {
    "SEM_ALAGAMENTO": (0, 200, 0),
    "LEVE":           (0, 230, 230),
    "MODERADO":       (0, 140, 255),
    "SEVERO":         (0, 0, 255),
}


def checar_cameras():
    print("\nVerificando cameras disponíveis...\n")
    encontradas = []
    for i in range(6):
        cap = cv2.VideoCapture(i)
        if cap.isOpened():
            ret, _ = cap.read()
            if ret:
                w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                print(f"  [OK] Camera {i}: {w}x{h}")
                encontradas.append(i)
            cap.release()
        else:
            print(f"  [--] Camera {i}: nao encontrada")
    if encontradas:
        print(f"\nUse: python camera_client.py --camera {encontradas[0]}")
    return encontradas


def desenhar_mascaras(frame, results) -> tuple:
    """
    Desenha as mascaras de segmentacao do YOLO sobre o frame.
    Cada regiao de agua recebe:
    - Preenchimento semi-transparente laranja
    - Contorno azul
    - Label com porcentagem de confianca
    """
    h, w = frame.shape[:2]

    coverage   = 0.0
    confidence = 0.0
    regions    = 0
    nivel      = "SEM_ALAGAMENTO"

    if results and results[0].masks is not None:
        masks = results[0].masks.data.cpu().numpy()
        boxes = results[0].boxes

        total_pixels = h * w
        agua_pixels  = 0

        for i, mask in enumerate(masks):
            mask_resized = cv2.resize(
                mask.astype(np.uint8), (w, h),
                interpolation=cv2.INTER_NEAREST
            )

            conf = float(boxes.conf[i]) if boxes is not None else 0.5

            alpha = 0.35 + (conf * 0.3)
            overlay = frame.copy()
            overlay[mask_resized == 1] = (0, 120, 255)
            cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0, frame)

            contornos, _ = cv2.findContours(
                mask_resized, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )
            cv2.drawContours(frame, contornos, -1, (0, 60, 200), 2)

            if contornos:
                M = cv2.moments(contornos[0])
                if M["m00"] > 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])
                    label = f"agua {conf*100:.0f}%"
                    (lw, lh), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 2)
                    cv2.rectangle(frame, (cx - 4, cy - lh - 4), (cx + lw + 4, cy + 4), (0, 0, 0), -1)
                    cv2.putText(frame, label, (cx, cy), cv2.FONT_HERSHEY_SIMPLEX,
                                0.55, (255, 255, 255), 2, cv2.LINE_AA)

            agua_pixels += int(mask_resized.sum())

        coverage = min(100.0, (agua_pixels / total_pixels) * 100)
        regions  = len(masks)
        if boxes is not None and len(boxes.conf) > 0:
            confidence = float(boxes.conf.mean())

        if coverage < 5:
            nivel = "SEM_ALAGAMENTO"
        elif coverage < 20:
            nivel = "LEVE"
        elif coverage < 50:
            nivel = "MODERADO"
        else:
            nivel = "SEVERO"

    return frame, {
        "coverage": round(coverage, 2),
        "confidence": round(confidence, 4),
        "regions": regions,
        "nivel": nivel,
    }


def desenhar_hud(frame, deteccao_local: dict) -> object:
    """Painel lateral com o resultado da deteccao local."""
    h, _       = frame.shape[:2]
    painel_w   = 340
    nivel      = deteccao_local.get("nivel", "?")
    coverage   = deteccao_local.get("coverage", 0)
    confidence = deteccao_local.get("confidence", 0)
    regions    = deteccao_local.get("regions", 0)
    cor_nivel  = CORES_NIVEL.get(nivel, (255, 255, 255))

    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (painel_w, h), (0, 0, 0), -1)
    cv2.addWeighted(overlay, 0.55, frame, 0.45, 0, frame)

    y = 28
    def txt(texto, x=10, cor=(255, 255, 255), escala=0.55, esp=1):
        nonlocal y
        cv2.putText(frame, texto, (x, y), cv2.FONT_HERSHEY_SIMPLEX,
                    escala, cor, esp, cv2.LINE_AA)
        y += 26

    def sep():
        nonlocal y
        cv2.line(frame, (8, y - 8), (painel_w - 8, y - 8), (80, 80, 80), 1)
        y += 4

    txt("RuaLivreIA", escala=0.7, cor=(100, 200, 255), esp=2)
    txt(f"Modo local  |  {datetime.now().strftime('%H:%M:%S')}",
        escala=0.45, cor=(150, 150, 150))
    sep()

    txt("DETECCAO (YOLO local)", escala=0.48, cor=(180, 180, 180))
    txt(f"  {nivel}", escala=0.72, cor=cor_nivel, esp=2)
    txt(f"  Cobertura:  {coverage:.1f}%", escala=0.50)
    txt(f"  Confianca:  {confidence*100:.1f}%", escala=0.50)
    txt(f"  Regioes:    {regions}", escala=0.50)
    sep()

    cv2.rectangle(frame, (10, y), (26, y + 14), (0, 120, 255), -1)
    cv2.putText(frame, "area de agua detectada", (32, y + 12),
                cv2.FONT_HERSHEY_SIMPLEX, 0.42, (200, 200, 200), 1, cv2.LINE_AA)
    y += 22
    cv2.putText(frame, "Pressione Q para sair", (10, h - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.42, (100, 100, 100), 1, cv2.LINE_AA)

    return frame


def iniciar_captura(source, usar_modelo_local: bool):
    tipo = "RTSP" if isinstance(source, str) else f"Webcam (indice {source})"
    print(f"Fonte: {tipo}")
    print(f"YOLO local: {'SIM — mascaras ativas' if usar_modelo_local else 'NAO'}\n")

    model = None
    if usar_modelo_local and YOLO_DISPONIVEL:
        try:
            print(f"Carregando modelo: {MODEL_PATH}")
            model = YOLO(MODEL_PATH)
            print("Modelo carregado. Mascaras de segmentacao ativas.\n")
        except Exception as e:
            print(f"Aviso: nao foi possivel carregar o modelo ({e})")
            print("Continuando sem mascaras locais.\n")

    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        print(f"Erro: nao foi possivel abrir '{source}'")
        sys.exit(1)

    if isinstance(source, str):
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    frames_error = 0

    print("Monitoramento iniciado. Pressione Q para encerrar.\n")

    while True:
        ret, frame = cap.read()
        if not ret:
            frames_error += 1
            if frames_error >= 5:
                print("Reconectando em 5s...")
                time.sleep(5)
                cap.release()
                cap = cv2.VideoCapture(source)
                frames_error = 0
            continue
        frames_error = 0

        deteccao_local = {
            "coverage": 0, "confidence": 0,
            "regions": 0, "nivel": "SEM_ALAGAMENTO"
        }
        if model is not None:
            results = model.predict(
                source=frame, conf=CONFIDENCE,
                save=False, verbose=False
            )
            frame, deteccao_local = desenhar_mascaras(frame, results)

        display = desenhar_hud(frame.copy(), deteccao_local)
        cv2.imshow("RuaLivreIA — Monitoramento Local", display)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()
    print("Encerrado.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="RuaLivreIA — Cliente Local (sem API)",
        formatter_class=argparse.RawTextHelpFormatter,
        epilog="""
Exemplos:
  python camera_client.py                      Webcam 0
  python camera_client.py --camera 1           Segunda webcam
  python camera_client.py --check              Lista cameras
  python camera_client.py --rtsp rtsp://...    Camera RTSP
  python camera_client.py --no-model           Sem mascaras locais
        """
    )
    parser.add_argument("--camera",    type=int, default=0,    help="Indice da webcam (padrao: 0)")
    parser.add_argument("--rtsp",      type=str, default=None, help="URL RTSP da camera")
    parser.add_argument("--check",     action="store_true",    help="Lista cameras e sai")
    parser.add_argument("--no-model",  action="store_true",    help="Desativa YOLO local")

    args = parser.parse_args()

    if args.check:
        checar_cameras()
        sys.exit(0)

    source = args.rtsp if args.rtsp else args.camera
    iniciar_captura(source, not args.no_model)
