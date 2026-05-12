"""
Servico de altitude e cotas altimetricas para Praia Grande-SP.

Baseado nos dados do IBGE (altitude media 3m), estudo SciELO sobre
Praia Grande (altitudes maximas 15-19m na planicie) e cenarios do
NPH-UNISANTA sobre elevacao do nivel do mar na Baixada Santista.
"""


# Cadastro de altitudes por camera (em metros acima do nivel do mar)
# Os valores devem ser atualizados com dados reais obtidos via
# Google Elevation API ou levantamento topografico municipal.
ALTITUDES_CAMERAS = {
    1: {
        "altitude_m": 3.0,
        "descricao":  "Câmera de teste - Santos",
        "bairro":     "Zona Noroeste",
        "municipio":  "Santos",
        "latitude":   -23.9450,
        "longitude":  -46.3380,
    },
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

ALTITUDE_PADRAO = 5.0


def get_altitude(camera_id: int) -> float:
    """Retorna a altitude em metros de uma camera."""
    dados = ALTITUDES_CAMERAS.get(camera_id)
    if dados:
        return dados["altitude_m"]
    return ALTITUDE_PADRAO


def get_dados_camera(camera_id: int) -> dict:
    """Retorna todos os dados geograficos de uma camera."""
    dados = ALTITUDES_CAMERAS.get(camera_id)
    if dados:
        return dados
    return {
        "altitude_m": ALTITUDE_PADRAO,
        "descricao": "Camera sem cadastro de altitude",
        "bairro": None,
        "municipio": None,
        "latitude": None,
        "longitude": None,
    }


def calcular_fator_risco_altimetrico(altitude_m: float) -> float:
    """
    Calcula o fator de risco baseado na altitude do terreno.

    Fatores calibrados para a Baixada Santista:
    - 0-3m:  CRITICO (2.5)  - Sede Praia Grande (3m IBGE), orla, bairros Boqueirao/Guilhermina/Ocian
    - 3-6m:  ALTO    (2.0)  - Altitude media Praia Grande (5m), bairros intermediarios
    - 6-10m: MODERADO (1.5) - Areas afastadas da orla
    - 10-20m: BAIXO (1.0)   - Altitudes maximas da planicie (15-19m, rios Branco e Boturoca)
    - 20m+:  MINIMO (0.7)   - Setor serrano, Parque Estadual Serra do Mar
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
            "nivel": "CRITICO",
            "cor": "vermelho",
            "descricao": "Area muito baixa, alto risco de alagamento",
        }
    elif altitude_m <= 6:
        return {
            "nivel": "ALTO",
            "cor": "laranja",
            "descricao": "Area baixa, risco elevado de alagamento",
        }
    elif altitude_m <= 10:
        return {
            "nivel": "MODERADO",
            "cor": "amarelo",
            "descricao": "Area intermediaria, risco moderado",
        }
    elif altitude_m <= 20:
        return {
            "nivel": "BAIXO",
            "cor": "verde",
            "descricao": "Area elevada, baixo risco",
        }
    else:
        return {
            "nivel": "MINIMO",
            "cor": "cinza",
            "descricao": "Area de morro, risco minimo",
        }
    
def get_altitude_from_camera(camera) -> float:
    """
    Lê a altitude diretamente do objeto Camera do banco.
    Se não tiver, cai para o dicionário ALTITUDES_CAMERAS.
    Se não tiver no dicionário, usa o padrão.
    """
    if camera.altitude_m is not None:
        return camera.altitude_m
    dados = ALTITUDES_CAMERAS.get(camera.id)
    if dados:
        return dados["altitude_m"]
    return ALTITUDE_PADRAO