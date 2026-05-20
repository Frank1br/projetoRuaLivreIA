"""
Servico de altitude e cotas altimetricas para Praia Grande-SP.

Baseado nos dados do IBGE (altitude media 3m), estudo SciELO sobre
Praia Grande (altitudes maximas 15-19m na planicie) e cenarios do
NPH-UNISANTA sobre elevacao do nivel do mar na Baixada Santista.

Hierarquia de busca de altitude (da mais para a menos confiavel):
  1. Campo altitude_m do objeto Camera (banco de dados)
  2. Google Elevation API (se GOOGLE_ELEVATION_API_KEY configurada)
  3. Open-Elevation API (gratuita, sem chave)
  4. Altitude de referencia por bairro de Praia Grande
  5. Dicionario legado ALTITUDES_CAMERAS
  6. ALTITUDE_PADRAO (3m — altitude media do IBGE para Praia Grande)
"""

import logging
import requests
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

# Altitude media do IBGE para Praia Grande (3m)
ALTITUDE_PADRAO = 3.0

# Limites geograficos do municipio de Praia Grande-SP
PRAIA_GRANDE_BOUNDS = {
    "lat_min": -24.08,
    "lat_max": -23.95,
    "lon_min": -46.48,
    "lon_max": -46.35,
}

# Altitudes de referencia por bairro (metros acima do nivel do mar).
# Fonte: dados topograficos municipais e estudos da Baixada Santista.
ALTITUDES_BAIRROS_PG: dict[str, float] = {
    # Orla (muito baixo — 0-3m)
    "boqueirão":        2.0,
    "boqueirao":        2.0,
    "guilhermina":      2.0,
    "ocian":            2.0,
    "aviação":          2.0,
    "aviacao":          2.0,
    "tupi":             2.0,
    "mirim":            2.0,
    "canto do forte":   2.0,
    "real":             2.5,
    # Intermediario (3-6m)
    "solemar":          3.0,
    "florida":          3.0,
    "flórida":          3.0,
    "cidade ocian":     3.5,
    "maracanã":         4.0,
    "maracana":         4.0,
    "melvi":            4.0,
    "samambaia":        4.5,
    "ribeirao":         5.0,
    "ribeirópolis":     5.0,
    "ribeiropolis":     5.0,
    "quietude":         5.0,
    "jardim quietude":  5.5,
    # Afastado da orla (6-10m)
    "tude bastos":      7.0,
    "jequitibá":        9.0,
    "jequitiba":        9.0,
    "campo verde":      8.0,
    "forte":            6.0,
    "caiçara":          6.5,
    "caicara":          6.5,
}

# Dicionario legado de cameras cadastradas manualmente.
# Mantido para compatibilidade, mas a fonte primaria e o banco de dados.
ALTITUDES_CAMERAS: dict[int, dict] = {
    2: {
        "altitude_m": 2.0,
        "descricao":  "Av. Presidente Kennedy - Boqueirao",
        "bairro":     "Boqueirao",
        "municipio":  "Praia Grande",
        "latitude":   -24.0055,
        "longitude":  -46.4022,
    },
    3: {
        "altitude_m": 1.8,
        "descricao":  "Av. Ayrton Senna - Guilhermina",
        "bairro":     "Guilhermina",
        "municipio":  "Praia Grande",
        "latitude":   -24.0183,
        "longitude":  -46.4201,
    },
}


# ---------------------------------------------------------------------------
# Busca de altitude via API externa
# ---------------------------------------------------------------------------

def buscar_altitude_google(lat: float, lon: float, api_key: str) -> float | None:
    """Busca altitude via Google Elevation API."""
    try:
        url = (
            f"https://maps.googleapis.com/maps/api/elevation/json"
            f"?locations={lat},{lon}&key={api_key}"
        )
        resp = requests.get(url, timeout=5)
        data = resp.json()
        if data.get("status") == "OK" and data.get("results"):
            return round(data["results"][0]["elevation"], 2)
    except Exception as e:
        logger.warning(f"Google Elevation API falhou: {e}")
    return None


def buscar_altitude_open_elevation(lat: float, lon: float) -> float | None:
    """Busca altitude via Open-Elevation API (gratuita, sem chave)."""
    try:
        url = f"https://api.open-elevation.com/api/v1/lookup?locations={lat},{lon}"
        resp = requests.get(url, timeout=10)
        data = resp.json()
        if data.get("results"):
            return round(data["results"][0]["elevation"], 2)
    except Exception as e:
        logger.warning(f"Open-Elevation API falhou: {e}")
    return None


def buscar_altitude_api(lat: float, lon: float, google_api_key: str | None = None) -> float | None:
    """
    Busca altitude pelas APIs externas, com fallback automatico.
    Tenta Google primeiro (se chave disponivel), depois Open-Elevation.
    """
    if google_api_key:
        resultado = buscar_altitude_google(lat, lon, google_api_key)
        if resultado is not None:
            return resultado

    return buscar_altitude_open_elevation(lat, lon)


def estimar_altitude_por_bairro(bairro: str | None) -> float | None:
    """Retorna altitude de referencia pelo nome do bairro de Praia Grande."""
    if not bairro:
        return None
    chave = bairro.lower().strip()
    return ALTITUDES_BAIRROS_PG.get(chave)


def is_within_praia_grande(lat: float, lon: float) -> bool:
    """Verifica se as coordenadas estao dentro dos limites de Praia Grande-SP."""
    b = PRAIA_GRANDE_BOUNDS
    return b["lat_min"] <= lat <= b["lat_max"] and b["lon_min"] <= lon <= b["lon_max"]


# ---------------------------------------------------------------------------
# Busca de altitude consolidada (hierarquia completa)
# ---------------------------------------------------------------------------

def get_altitude(camera_id: int) -> float:
    """Retorna altitude via dicionario legado. Usar get_altitude_from_camera() quando possivel."""
    dados = ALTITUDES_CAMERAS.get(camera_id)
    if dados:
        return dados["altitude_m"]
    return ALTITUDE_PADRAO


def get_dados_camera(camera_id: int) -> dict:
    """Retorna dados geograficos do dicionario legado."""
    dados = ALTITUDES_CAMERAS.get(camera_id)
    if dados:
        return dados
    return {
        "altitude_m": ALTITUDE_PADRAO,
        "descricao":  "Camera sem cadastro de altitude",
        "bairro":     None,
        "municipio":  None,
        "latitude":   None,
        "longitude":  None,
    }


def get_altitude_from_camera(camera, google_api_key: str | None = None) -> float:
    """
    Retorna a altitude do objeto Camera seguindo a hierarquia:
      1. Campo altitude_m do banco
      2. API de altitude (Google ou Open-Elevation) se tiver lat/lon
      3. Estimativa por bairro
      4. Dicionario legado
      5. ALTITUDE_PADRAO
    """
    if camera is None:
        return ALTITUDE_PADRAO

    if camera.altitude_m is not None:
        return camera.altitude_m

    if camera.latitude is not None and camera.longitude is not None:
        altitude_api = buscar_altitude_api(camera.latitude, camera.longitude, google_api_key)
        if altitude_api is not None:
            return altitude_api

    altitude_bairro = estimar_altitude_por_bairro(camera.bairro)
    if altitude_bairro is not None:
        return altitude_bairro

    dados_legado = ALTITUDES_CAMERAS.get(camera.id)
    if dados_legado:
        return dados_legado["altitude_m"]

    return ALTITUDE_PADRAO


def get_altitude_com_cache(
    db: Session,
    camera,
    google_api_key: str | None = None,
) -> float:
    """
    Igual a get_altitude_from_camera, mas persiste no banco o resultado
    obtido via API externa. Na proxima chamada o valor ja estara em
    camera.altitude_m e a API nao sera consultada novamente.

    Apenas resultados de API sao cacheados. Estimativas por bairro e
    o valor padrao nao sao persistidos, permitindo nova tentativa futura.
    """
    if camera is None:
        return ALTITUDE_PADRAO

    if camera.altitude_m is not None:
        return camera.altitude_m

    if camera.latitude is not None and camera.longitude is not None:
        altitude_api = buscar_altitude_api(camera.latitude, camera.longitude, google_api_key)
        if altitude_api is not None:
            camera.altitude_m = altitude_api
            db.add(camera)
            db.commit()
            logger.info(f"Altitude cacheada para camera {camera.id}: {altitude_api}m")
            return altitude_api

    altitude_bairro = estimar_altitude_por_bairro(camera.bairro)
    if altitude_bairro is not None:
        return altitude_bairro

    dados_legado = ALTITUDES_CAMERAS.get(camera.id)
    if dados_legado:
        return dados_legado["altitude_m"]

    return ALTITUDE_PADRAO


# ---------------------------------------------------------------------------
# Classificacao de risco altimetrico
# ---------------------------------------------------------------------------

def calcular_fator_risco_altimetrico(altitude_m: float) -> float:
    """
    Calcula o fator de risco baseado na altitude do terreno.

    Fatores calibrados para a Baixada Santista:
    - 0-3m:  CRITICO  (2.5) — Orla, bairros Boqueirao/Guilhermina/Ocian
    - 3-6m:  ALTO     (2.0) — Altitude media Praia Grande (3m IBGE)
    - 6-10m: MODERADO (1.5) — Areas afastadas da orla
    - 10-20m: BAIXO   (1.0) — Altitudes maximas da planicie (rios Branco/Boturoca)
    - 20m+:  MINIMO   (0.7) — Setor serrano, Parque Estadual Serra do Mar
    """
    if altitude_m <= 3:
        return 2.5
    elif altitude_m <= 6:
        return 2.0
    elif altitude_m <= 10:
        return 1.5
    elif altitude_m <= 20:
        return 1.0
    else:
        return 0.7


def classificar_risco_altimetrico(altitude_m: float) -> dict:
    """Classifica o risco baseado na altitude."""
    if altitude_m <= 3:
        return {
            "nivel":    "CRITICO",
            "cor":      "vermelho",
            "descricao": "Area muito baixa, alto risco de alagamento",
        }
    elif altitude_m <= 6:
        return {
            "nivel":    "ALTO",
            "cor":      "laranja",
            "descricao": "Area baixa, risco elevado de alagamento",
        }
    elif altitude_m <= 10:
        return {
            "nivel":    "MODERADO",
            "cor":      "amarelo",
            "descricao": "Area intermediaria, risco moderado",
        }
    elif altitude_m <= 20:
        return {
            "nivel":    "BAIXO",
            "cor":      "verde",
            "descricao": "Area elevada, baixo risco",
        }
    else:
        return {
            "nivel":    "MINIMO",
            "cor":      "cinza",
            "descricao": "Area de morro, risco minimo",
        }
