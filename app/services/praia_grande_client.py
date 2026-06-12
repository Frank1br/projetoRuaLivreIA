"""
Cliente do portal de câmeras públicas da Prefeitura de Praia Grande.

As câmeras NÃO são RTSP/HLS: o portal expõe a lista (com lat/lng) via uma
API JSON e entrega os frames como snapshots JPEG sob demanda (estilo
slideshow). Este módulo encapsula esses dois acessos.

Fonte: https://cameras.praiagrande.sp.gov.br/aovivo/
"""

import logging
import requests

from app.config import get_settings

logger = logging.getLogger(__name__)

# User-Agent identificável — são câmeras públicas, mas evitamos parecer anônimo.
_USER_AGENT = "RuaLivreIA/1.0 (FATEC Praia Grande; monitoramento de alagamentos)"
_TIMEOUT = 20          # listagem (tolerante)
_TIMEOUT_SNAPSHOT = 10  # proxy/worker — mais curto p/ nao prender thread/conexao


def _is_camera_de_praia(name: str, description: str) -> bool:
    """Câmeras 'POSTE PRAIA' apontam para o mar — o modelo de alagamento leria
    o oceano como água. Marcamos essas como não-detectáveis."""
    texto = f"{name} {description}".upper()
    return "POSTE PRAIA" in texto


def listar_cameras_pg() -> list[dict]:
    """Busca a lista de câmeras no portal e devolve registros normalizados.

    Cada item: name, description, latitude(float), longitude(float),
    server, external_id, detectavel(bool).
    Levanta a exceção do requests em caso de falha de rede/HTTP.
    """
    settings = get_settings()
    resp = requests.get(
        settings.pg_cameras_api_url,
        headers={"User-Agent": _USER_AGENT, "Accept": "application/json"},
        timeout=_TIMEOUT,
    )
    resp.raise_for_status()
    dados = resp.json()

    cameras: list[dict] = []
    for item in dados:
        name = (item.get("Name") or "").strip()
        if not name:
            continue
        try:
            lat = float(item.get("Latitude"))
            lon = float(item.get("Longitude"))
        except (TypeError, ValueError):
            lat = lon = None

        description = (item.get("Description") or "").strip()
        cameras.append({
            "name":        name,
            "description": description,
            "latitude":    lat,
            "longitude":   lon,
            "server":      (item.get("Server") or "").strip(),
            "external_id": (item.get("Id") or "").strip(),
            "detectavel":  not _is_camera_de_praia(name, description),
        })

    logger.info("Portal PG: %d câmeras listadas", len(cameras))
    return cameras


def capturar_snapshot(name: str, server: str) -> bytes | None:
    """Captura um snapshot JPEG da câmera. Retorna os bytes ou None se a
    câmera estiver indisponível (o portal responde com não-JPEG nesse caso)."""
    settings = get_settings()
    url = settings.pg_snapshot_url_base + name
    try:
        resp = requests.post(
            url,
            data={"Server": server, "Name": name},
            headers={
                "User-Agent": _USER_AGENT,
                "Content-type": "application/x-www-form-urlencoded",
                "Referer": "https://cameras.praiagrande.sp.gov.br/aovivo/",
            },
            timeout=_TIMEOUT_SNAPSHOT,
        )
    except requests.RequestException as e:
        logger.warning("Snapshot %s falhou: %s", name, e)
        return None

    content_type = resp.headers.get("Content-Type", "")
    if resp.status_code == 200 and content_type.startswith("image/jpeg") and resp.content:
        return resp.content

    logger.warning("Snapshot %s indisponível (status=%s, type=%s)",
                   name, resp.status_code, content_type)
    return None
