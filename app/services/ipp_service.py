"""
Indice de Periculosidade por Ponto (IPP).

Formula: IPP = (1 / altitude_m) * freq_historica * cobertura_media

Permite comparar e rankear os pontos mais perigosos da cidade,
subsidiando decisoes da Defesa Civil e planejamento de obras de
drenagem pela Sesurb de Praia Grande.

Limiares calibrados para Praia Grande (altitude media 3m):
  - IPP >= 0.15 → CRITICO   (ex: orla 2m, alta frequencia, alta cobertura)
  - IPP >= 0.05 → ALTO
  - IPP >= 0.01 → MODERADO
  - IPP >  0.0  → BAIXO
"""

from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models import Alagamento, Camera
from app.services.altitude_service import (
    get_altitude_com_cache,
    calcular_fator_risco_altimetrico,
    ALTITUDE_PADRAO,
)


def calcular_frequencia_historica(db: Session, camera_id: int, dias: int = 30) -> float:
    """
    Calcula a frequencia de alagamento de uma camera.
    Retorna valor entre 0.0 (nunca alagou) e 1.0 (alaga todo dia).
    """
    desde = datetime.utcnow() - timedelta(days=dias)

    total_ocorrencias = (
        db.query(Alagamento)
        .filter(
            Alagamento.camera_id == camera_id,
            Alagamento.data_hora >= desde,
        )
        .count()
    )

    frequencia = min(1.0, total_ocorrencias / max(1, dias * 0.5))
    return round(frequencia, 4)


def calcular_cobertura_media(db: Session, camera_id: int, dias: int = 30) -> float:
    """
    Calcula a cobertura media de agua detectada pela IA
    nos ultimos N dias para uma camera especifica.
    """
    desde = datetime.utcnow() - timedelta(days=dias)

    resultado = (
        db.query(func.avg(Alagamento.nivel_agua))
        .filter(
            Alagamento.camera_id == camera_id,
            Alagamento.data_hora >= desde,
        )
        .scalar()
    )

    return round(float(resultado or 0), 2)


def calcular_ipp(db: Session, camera_id: int, dias: int = 30) -> dict:
    """
    Calcula o Indice de Periculosidade por Ponto.

    IPP = (1 / altitude_m) * freq_historica * cobertura_media

    A altitude e lida do banco de dados via get_altitude_from_camera,
    garantindo uso das cotas reais cadastradas.
    """
    camera = db.query(Camera).filter_by(id=camera_id).first()
    altitude = get_altitude_com_cache(db, camera)
    frequencia = calcular_frequencia_historica(db, camera_id, dias)
    cobertura = calcular_cobertura_media(db, camera_id, dias)
    fator_risco = calcular_fator_risco_altimetrico(altitude)

    altitude_calc = max(0.1, altitude)
    ipp = (1 / altitude_calc) * frequencia * cobertura

    # Limiares calibrados para Praia Grande.
    # nivel_agua esta em 0-100 (%), logo IPP = (1/alt) * freq * cob_percent.
    # Referencia: orla 2m, freq=1.0, cob=80% → IPP=40 (teto critico).
    if ipp >= 10:
        classificacao = "CRITICO"
        cor = "vermelho"
    elif ipp >= 5:
        classificacao = "ALTO"
        cor = "laranja"
    elif ipp >= 1:
        classificacao = "MODERADO"
        cor = "amarelo"
    elif ipp > 0:
        classificacao = "BAIXO"
        cor = "verde"
    else:
        classificacao = "SEM_DADOS"
        cor = "cinza"

    return {
        "ipp": round(ipp, 4),
        "classificacao": classificacao,
        "cor": cor,
        "fatores": {
            "altitude_m":              altitude,
            "fator_risco_altimetrico": fator_risco,
            "frequencia_historica":    frequencia,
            "cobertura_media_percent": cobertura,
            "dias_analisados":         dias,
        },
    }


def calcular_ipp_todas_cameras(db: Session, camera_ids: list[int], dias: int = 30) -> list[dict]:
    """
    Calcula o IPP de todas as cameras e retorna rankeado
    do mais perigoso para o menos perigoso.
    """
    resultados = []
    for camera_id in camera_ids:
        ipp_data = calcular_ipp(db, camera_id, dias)
        ipp_data["camera_id"] = camera_id
        resultados.append(ipp_data)

    resultados.sort(key=lambda x: x["ipp"], reverse=True)
    return resultados
