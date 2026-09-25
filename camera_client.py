"""
RuaLivreIA - Cliente de Captura com Segmentacao Visual
=======================================================

Roda o YOLO localmente para desenhar as mascaras de segmentacao
sobre o frame em tempo real, e envia para a API para registro,
IPP e analise paraconsistente.

Uso:
    python camera_client.py                          # Webcam padrao
    python camera_client.py --camera 1               # Segunda webcam
    python camera_client.py --rtsp rtsp://IP:554/... # Camera RTSP
    python camera_client.py --fps 5                  # Intervalo em segundos
    python camera_client.py --check                  # Lista cameras
    python camera_client.py --no-model               # Sem YOLO local

Requisitos:
    pip install opencv-python requests ultralytics numpy

Autor: RuaLivreIA - FATEC Praia Grande, DSM 2026
"""

import cv2
import requests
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
# CONFIGURACAO — edite antes de rodar
# ================================================================
# API_URL     = "https://projetorualivreia.onrender.com"   # producao (Render)
API_URL     = "http://localhost:8000"
CAMERA_ID   = 1
EMAIL       = "frankoliveiradev@gmail.com"
SENHA       = "Y@smin1706"
MODEL_PATH  = "ml_models/rualivreia_flood_v1.pt"
CONFIDENCE  = 0.25
# ================================================================


CORES_NIVEL = {
    "SEM_ALAGAMENTO": (0, 200, 0),
    "LEVE":           (0, 230, 230),
    "MODERADO":       (0, 140, 255),
    "SEVERO":         (0, 0, 255),
}

CORES_LPA = {
    "VERDADEIRO":                     (0, 0, 255),
    "FALSO":                          (0, 200, 0),
    "INCONSISTENTE":                  (0, 140, 255),
    "PARACOMPLETO":                   (200, 200, 0),
    "QUASE_VERDADEIRO_INCONSISTENTE": (0, 100, 255),
    "QUASE_VERDADEIRO_PARACOMPLETO":  (0, 180, 255),
    "QUASE_FALSO_INCONSISTENTE":      (0, 200, 100),
    "QUASE_FALSO_PARACOMPLETO":       (0, 220, 150),
    "INDETERMINADO":                  (150, 150, 150),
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


def login() -> str:
    print(f"Autenticando em {API_URL}...")
    try:
        res = requests.post(
            f"{API_URL}/auth/login",
            json={"email": EMAIL, "senha": SENHA},
            timeout=10,
        )
        if res.status_code == 401:
            print("Erro: email ou senha incorretos.")
            sys.exit(1)
        res.raise_for_status()
        token = res.json()["access_token"]
        print("Autenticado.\n")
        return token
    except requests.exceptions.ConnectionError:
        print(f"Erro: API nao acessivel em {API_URL}")
        print("Verifique se o uvicorn esta rodando.")
        sys.exit(1)
    except Exception as e:
        print(f"Erro ao autenticar: {e}")
        sys.exit(1)


def renovar_token(token: str, ultimo_login: float) -> tuple[str, float]:
    if time.time() - ultimo_login > 3000:
        print("[Token] Renovando...")
        token = login()
        ultimo_login = time.time()
    return token, ultimo_login


def enviar_frame_api(frame, token: str) -> dict | None:
    """Envia frame para a API e retorna JSON com IPP, LPA2v, altitude."""
    sucesso, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not sucesso:
        return None
    try:
        res = requests.post(
            f"{API_URL}/flood/analyze/{CAMERA_ID}",
            headers={"Authorization": f"Bearer {token}"},
            files={"image": ("frame.jpg", buffer.tobytes(), "image/jpeg")},
            timeout=30,
        )
        res.raise_for_status()
        return res.json()
    except requests.exceptions.Timeout:
        print("  [!] Timeout na API")
        return None
    except Exception as e:
        print(f"  [!] Erro API: {e}")
        return None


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
            # Redimensionar mascara para o tamanho do frame
            mask_resized = cv2.resize(
                mask.astype(np.uint8), (w, h),
                interpolation=cv2.INTER_NEAREST
            )

            conf = float(boxes.conf[i]) if boxes is not None else 0.5

            # Preenchimento semi-transparente (laranja)
            alpha = 0.35 + (conf * 0.3)
            overlay = frame.copy()
            overlay[mask_resized == 1] = (0, 120, 255)
            cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0, frame)

            # Contorno da mascara
            contornos, _ = cv2.findContours(
                mask_resized, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )
            cv2.drawContours(frame, contornos, -1, (0, 60, 200), 2)

            # Label no centroide
            if contornos:
                M = cv2.moments(contornos[0])
                if M["m00"] > 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])
                    label = f"agua {conf*100:.0f}%"
                    # Fundo do label
                    (lw, lh), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 2)
                    cv2.rectangle(frame, (cx - 4, cy - lh - 4), (cx + lw + 4, cy + 4), (0, 0, 0), -1)
                    cv2.putText(frame, label, (cx, cy), cv2.FONT_HERSHEY_SIMPLEX,
                                0.55, (255, 255, 255), 2, cv2.LINE_AA)

            agua_pixels += int(mask_resized.sum())

        # Calcular metricas globais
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


def desenhar_hud(frame, deteccao_local: dict, resultado_api: dict | None,
                 offline: bool = False) -> object:
    """Painel lateral com todas as informacoes da analise."""
    h, _       = frame.shape[:2]
    painel_w   = 340
    nivel      = deteccao_local.get("nivel", "?")
    coverage   = deteccao_local.get("coverage", 0)
    confidence = deteccao_local.get("confidence", 0)
    regions    = deteccao_local.get("regions", 0)
    cor_nivel  = CORES_NIVEL.get(nivel, (255, 255, 255))

    # Fundo semi-transparente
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
    txt(f"Cam {CAMERA_ID}  |  {datetime.now().strftime('%H:%M:%S')}",
        escala=0.45, cor=(150, 150, 150))
    sep()

    txt("DETECCAO (YOLO local)", escala=0.48, cor=(180, 180, 180))
    txt(f"  {nivel}", escala=0.72, cor=cor_nivel, esp=2)
    txt(f"  Cobertura:  {coverage:.1f}%", escala=0.50)
    txt(f"  Confianca:  {confidence*100:.1f}%", escala=0.50)
    txt(f"  Regioes:    {regions}", escala=0.50)
    sep()

    if resultado_api:
        altitude_info  = resultado_api.get("altitude", {})
        altitude_m     = altitude_info.get("metros", "?")
        alt_class      = altitude_info.get("classificacao", "?")
        score_ajustado = resultado_api.get("score_ajustado", 0)

        lpa           = resultado_api.get("analise_paraconsistente", {})
        estado_logico = lpa.get("estado_logico", "?")
        grau_certeza  = lpa.get("grau_certeza", 0)
        grau_contra   = lpa.get("grau_contradicao", 0)
        recomendacao  = lpa.get("recomendacao", "")

        ipp_info  = resultado_api.get("ipp", {})
        ipp_aj    = ipp_info.get("ajustado", 0)
        ipp_class = ipp_info.get("classificacao", "?")
        cor_lpa   = CORES_LPA.get(estado_logico, (200, 200, 200))

        txt("COTA ALTIMETRICA", escala=0.48, cor=(180, 180, 180))
        txt(f"  {altitude_m}m — {alt_class}", escala=0.55, cor=(200, 220, 255))
        txt(f"  Score ajustado: {score_ajustado:.1f}", escala=0.50)
        sep()

        txt("LOGICA PARACONSISTENTE", escala=0.48, cor=(180, 180, 180))
        txt(f"  {estado_logico}", escala=0.48, cor=cor_lpa, esp=2)
        txt(f"  Gc:  {grau_certeza:+.4f}", escala=0.48)
        txt(f"  Gct: {grau_contra:+.4f}", escala=0.48)
        if len(recomendacao) > 35:
            meio = recomendacao.rfind(" ", 0, 35)
            txt(f"  {recomendacao[:meio]}", escala=0.42, cor=(180, 220, 180))
            txt(f"  {recomendacao[meio+1:]}", escala=0.42, cor=(180, 220, 180))
        else:
            txt(f"  {recomendacao}", escala=0.42, cor=(180, 220, 180))
        sep()

        txt("INDICE DE PERICULOSIDADE", escala=0.48, cor=(180, 180, 180))
        txt(f"  IPP ajustado: {ipp_aj:.4f}", escala=0.50, cor=cor_nivel)
        txt(f"  Classif.:     {ipp_class}", escala=0.50)

    elif offline:
        txt("MODO OFFLINE", escala=0.48, cor=(180, 180, 180))
        txt("  Sem cota / LPA2v / IPP", escala=0.45, cor=(150, 150, 150))
    else:
        txt("API: aguardando primeiro", escala=0.45, cor=(150, 150, 150))
        txt("envio de frame...",        escala=0.45, cor=(150, 150, 150))

    sep()
    cv2.rectangle(frame, (10, y), (26, y + 14), (0, 120, 255), -1)
    cv2.putText(frame, "area de agua detectada", (32, y + 12),
                cv2.FONT_HERSHEY_SIMPLEX, 0.42, (200, 200, 200), 1, cv2.LINE_AA)
    y += 22
    cv2.putText(frame, "Pressione Q para sair", (10, h - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.42, (100, 100, 100), 1, cv2.LINE_AA)

    return frame


def iniciar_captura(source, intervalo_segundos: float, usar_modelo_local: bool,
                    offline: bool = False):
    tipo = "RTSP" if isinstance(source, str) else f"Webcam (indice {source})"
    print(f"Fonte: {tipo}")
    print(f"Camera ID no banco: {CAMERA_ID}")
    print(f"Intervalo de analise: {intervalo_segundos}s")
    print(f"YOLO local: {'SIM — mascaras ativas' if usar_modelo_local else 'NAO'}")
    print(f"Modo: {'OFFLINE — sem API (so deteccao local)' if offline else 'ONLINE'}\n")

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

    token        = "" if offline else login()
    ultimo_login = time.time()
    ultimo_envio = 0
    ultimo_result = None
    frames_error  = 0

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

        if not offline:
            token, ultimo_login = renovar_token(token, ultimo_login)
        agora = time.time()

        # YOLO local — desenhar mascaras em tempo real
        deteccao_local = {
            "coverage": 0, "confidence": 0,
            "regions": 0, "nivel": "SEM_ALAGAMENTO"
        }
        # Frame limpo para a API: o Especialista 2 (Canny) nao pode medir
        # as mascaras e rotulos desenhados pelo Especialista 1 (YOLO).
        frame_bruto = frame.copy()
        if model is not None:
            results = model.predict(
                source=frame, conf=CONFIDENCE,
                save=False, verbose=False
            )
            frame, deteccao_local = desenhar_mascaras(frame, results)

        # Enviar para API no intervalo definido
        if not offline and agora - ultimo_envio >= intervalo_segundos:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Enviando para API...")
            resultado_api = enviar_frame_api(frame_bruto, token)
            ultimo_envio  = agora

            if resultado_api:
                ultimo_result = resultado_api
                nivel   = resultado_api.get("nivel", "?")
                cov     = resultado_api.get("coverage_percent", 0)
                lpa     = resultado_api.get("analise_paraconsistente", {})
                ipp_aj  = resultado_api.get("ipp", {}).get("ajustado", 0)
                alt_m   = resultado_api.get("altitude", {}).get("metros", "?")
                alt_c   = resultado_api.get("altitude", {}).get("classificacao", "?")
                print(f"  Nivel:    {nivel} ({cov:.1f}%)")
                print(f"  LPA2v:    {lpa.get('estado_logico', '?')}")
                print(f"  Recom.:   {lpa.get('recomendacao', '?')}")
                print(f"  IPP:      {ipp_aj:.4f}")
                print(f"  Altitude: {alt_m}m ({alt_c})")
                print()

        display = desenhar_hud(frame.copy(), deteccao_local, ultimo_result, offline)
        cv2.imshow("RuaLivreIA — Monitoramento ao Vivo", display)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()
    print("Encerrado.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="RuaLivreIA — Cliente com Segmentacao Visual",
        formatter_class=argparse.RawTextHelpFormatter,
        epilog="""
Exemplos:
  python camera_client.py                      Webcam 0
  python camera_client.py --camera 1           Segunda webcam
  python camera_client.py --check              Lista cameras
  python camera_client.py --fps 10             Analisa a cada 10s
  python camera_client.py --rtsp rtsp://...    Camera RTSP
  python camera_client.py --no-model           Sem mascaras locais
  python camera_client.py --offline            So deteccao local, sem API
        """
    )
    parser.add_argument("--camera",    type=int,   default=0,    help="Indice da webcam (padrao: 0)")
    parser.add_argument("--rtsp",      type=str,   default=None, help="URL RTSP da camera")
    parser.add_argument("--fps",       type=float, default=5.0,  help="Intervalo em segundos (padrao: 5)")
    parser.add_argument("--camera-id", type=int,   default=1,    help="ID da camera no banco (padrao: 1)")
    parser.add_argument("--api",       type=str,   default=None, help="URL da API")
    parser.add_argument("--check",     action="store_true",      help="Lista cameras e sai")
    parser.add_argument("--no-model",  action="store_true",      help="Desativa YOLO local")
    parser.add_argument("--offline",   action="store_true",      help="Nao usa a API (sem login, sem cota/LPA2v/IPP)")

    args = parser.parse_args()

    if args.api:
        API_URL = args.api
    CAMERA_ID = args.camera_id

    if args.check:
        checar_cameras()
        sys.exit(0)

    source = args.rtsp if args.rtsp else args.camera
    iniciar_captura(source, args.fps, not args.no_model, args.offline)