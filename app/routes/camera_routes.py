import time

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Camera, Regiao
from app.schemas import CameraCreate, CameraResponse
from app.auth.dependencies import get_current_user, require_admin
from app.services.altitude_service import (
    buscar_altitude_api,
    get_altitude_com_cache,
    classificar_risco_altimetrico,
    is_within_praia_grande,
)
from app.services.praia_grande_client import listar_cameras_pg, capturar_snapshot
from app.config import get_settings
from app.limiter import limiter

router = APIRouter(prefix="/cameras", tags=["Cameras"])

# Cache curto dos snapshots: o proxy faz uma requisicao externa ao portal por
# chamada, entao varios viewers do mapa abrindo a mesma camera colapsam num
# unico fetch dentro da janela de TTL. Reduz amplificacao contra o portal e
# carga no nosso threadpool.
_SNAPSHOT_TTL = 15  # segundos
_snapshot_cache: dict[int, tuple[float, bytes]] = {}


@router.get("/", response_model=list[CameraResponse])
def listar_cameras(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return db.query(Camera).all()


@router.get("/{camera_id}", response_model=CameraResponse)
def detalhe_camera(camera_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    camera = db.query(Camera).filter_by(id=camera_id).first()
    if not camera:
        raise HTTPException(404, "Camera nao encontrada")
    return camera


@router.post("/", response_model=CameraResponse, status_code=201)
def criar_camera(dados: CameraCreate, db: Session = Depends(get_db), user=Depends(require_admin)):
    altitude = dados.altitude_m

    # Auto-busca de altitude quando lat/lon informados e altitude ausente
    if altitude is None and dados.latitude is not None and dados.longitude is not None:
        settings = get_settings()
        altitude = buscar_altitude_api(
            dados.latitude,
            dados.longitude,
            google_api_key=settings.google_elevation_api_key,
        )

    camera = Camera(
        regiao_id=dados.regiao_id,
        endereco_rtsp=dados.endereco_rtsp,
        localizacao=dados.localizacao,
        latitude=dados.latitude,
        longitude=dados.longitude,
        altitude_m=altitude,
        bairro=dados.bairro,
        municipio=dados.municipio,
    )
    db.add(camera)
    db.commit()
    db.refresh(camera)
    return camera


@router.post("/importar-praia-grande")
@limiter.limit("5/hour")
def importar_cameras_praia_grande(request: Request, db: Session = Depends(get_db), user=Depends(require_admin)):
    """
    Importa/atualiza as cameras publicas da Prefeitura de Praia Grande.
    Faz upsert por external_id: cria as novas e atualiza lat/lng/descricao
    das existentes. Cameras viradas para o mar entram com detectavel=False.
    Requer admin.
    """
    try:
        cameras_pg = listar_cameras_pg()
    except Exception as e:
        raise HTTPException(503, f"Nao foi possivel acessar o portal de Praia Grande: {e}")

    if not cameras_pg:
        raise HTTPException(503, "Portal de Praia Grande nao retornou cameras")

    # Garante a regiao "Praia Grande"
    regiao = db.query(Regiao).filter_by(nome="Praia Grande").first()
    if not regiao:
        regiao = Regiao(nome="Praia Grande", descricao="Cameras publicas da Prefeitura de Praia Grande")
        db.add(regiao)
        db.flush()

    settings = get_settings()
    criadas = atualizadas = 0

    for cam in cameras_pg:
        snapshot_url = settings.pg_snapshot_url_base + cam["name"]
        existente = db.query(Camera).filter_by(external_id=cam["external_id"]).first()

        if existente:
            existente.latitude        = cam["latitude"]
            existente.longitude       = cam["longitude"]
            existente.localizacao     = cam["description"] or cam["name"]
            existente.external_name   = cam["name"]
            existente.external_server = cam["server"]
            existente.endereco_rtsp   = snapshot_url
            existente.detectavel      = cam["detectavel"]
            atualizadas += 1
        else:
            db.add(Camera(
                regiao_id=regiao.id,
                endereco_rtsp=snapshot_url,
                localizacao=cam["description"] or cam["name"],
                latitude=cam["latitude"],
                longitude=cam["longitude"],
                municipio="Praia Grande",
                fonte_tipo="snapshot",
                external_id=cam["external_id"],
                external_name=cam["name"],
                external_server=cam["server"],
                detectavel=cam["detectavel"],
            ))
            criadas += 1

    db.commit()

    return {
        "total_no_portal": len(cameras_pg),
        "criadas":         criadas,
        "atualizadas":     atualizadas,
        "detectaveis":     sum(1 for c in cameras_pg if c["detectavel"]),
    }


@router.get("/{camera_id}/snapshot")
@limiter.limit("60/minute")
def snapshot_camera(request: Request, camera_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    """
    Proxy do snapshot JPEG ao vivo de uma camera de Praia Grande.
    Evita CORS no app e mantem a origem do portal oculta.

    Protegido por rate-limit (proxy externo) e cache TTL curto: o snapshot
    so e buscado no portal a cada _SNAPSHOT_TTL segundos por camera.
    """
    camera = db.query(Camera).filter_by(id=camera_id).first()
    if not camera:
        raise HTTPException(404, "Camera nao encontrada")
    if camera.fonte_tipo != "snapshot" or not camera.external_name:
        raise HTTPException(400, "Camera nao possui fonte de snapshot")

    agora = time.monotonic()
    cache = _snapshot_cache.get(camera_id)
    if cache and (agora - cache[0]) < _SNAPSHOT_TTL:
        imagem = cache[1]
    else:
        imagem = capturar_snapshot(camera.external_name, camera.external_server)
        if imagem is None:
            raise HTTPException(503, "Camera temporariamente indisponivel")
        _snapshot_cache[camera_id] = (agora, imagem)

    return Response(
        content=imagem,
        media_type="image/jpeg",
        headers={"Cache-Control": f"private, max-age={_SNAPSHOT_TTL}"},
    )


@router.patch("/{camera_id}/status")
def atualizar_status(camera_id: int, status: str, db: Session = Depends(get_db), user=Depends(require_admin)):
    camera = db.query(Camera).filter_by(id=camera_id).first()
    if not camera:
        raise HTTPException(404, "Camera nao encontrada")
    if status not in ("ativo", "inativo", "manutencao"):
        raise HTTPException(400, "Status deve ser: ativo, inativo ou manutencao")
    camera.status = status
    db.commit()
    return {"message": f"Camera {camera_id} atualizada para {status}"}


@router.patch("/{camera_id}/localizacao")
def atualizar_localizacao(
    camera_id: int,
    latitude: float,
    longitude: float,
    altitude_m: float | None = None,
    bairro: str | None = None,
    municipio: str | None = None,
    db: Session = Depends(get_db),
    user=Depends(require_admin),
):
    """Atualiza as coordenadas geograficas de uma camera. Requer admin."""
    camera = db.query(Camera).filter_by(id=camera_id).first()
    if not camera:
        raise HTTPException(404, "Camera nao encontrada")

    camera.latitude  = latitude
    camera.longitude = longitude
    if altitude_m is not None:
        camera.altitude_m = altitude_m
    if bairro is not None:
        camera.bairro = bairro
    if municipio is not None:
        camera.municipio = municipio

    db.commit()
    db.refresh(camera)
    return {
        "message":    f"Localizacao da camera {camera_id} atualizada",
        "camera_id":  camera_id,
        "latitude":   camera.latitude,
        "longitude":  camera.longitude,
        "altitude_m": camera.altitude_m,
        "bairro":     camera.bairro,
        "municipio":  camera.municipio,
    }


@router.post("/{camera_id}/sync-altitude")
def sync_altitude_camera(
    camera_id: int,
    db: Session = Depends(get_db),
    user=Depends(require_admin),
):
    """
    Busca e salva a altitude real da camera via API externa.
    Requer que a camera tenha latitude e longitude cadastradas.
    """
    camera = db.query(Camera).filter_by(id=camera_id).first()
    if not camera:
        raise HTTPException(404, "Camera nao encontrada")
    if camera.latitude is None or camera.longitude is None:
        raise HTTPException(400, "Camera sem coordenadas geograficas — informe latitude e longitude primeiro")

    settings = get_settings()
    altitude = buscar_altitude_api(
        camera.latitude,
        camera.longitude,
        google_api_key=settings.google_elevation_api_key,
    )
    if altitude is None:
        raise HTTPException(503, "Nao foi possivel obter altitude via API — tente novamente mais tarde")

    camera.altitude_m = altitude
    db.commit()

    risco = classificar_risco_altimetrico(altitude)
    dentro_pg = is_within_praia_grande(camera.latitude, camera.longitude)

    return {
        "camera_id":          camera_id,
        "altitude_m":         altitude,
        "risco_altimetrico":  risco,
        "dentro_praia_grande": dentro_pg,
    }


@router.post("/sync-altitudes")
def sync_altitudes_bulk(
    db: Session = Depends(get_db),
    user=Depends(require_admin),
):
    """
    Busca e salva altitudes para todas as cameras que possuem lat/lon
    mas ainda nao tem altitude_m cadastrada. Util no primeiro deploy.
    """
    cameras = (
        db.query(Camera)
        .filter(
            Camera.latitude.isnot(None),
            Camera.longitude.isnot(None),
            Camera.altitude_m.is_(None),
        )
        .all()
    )

    if not cameras:
        return {"message": "Nenhuma camera precisa de sincronizacao", "resultados": []}

    settings = get_settings()
    resultados = []

    for camera in cameras:
        altitude = buscar_altitude_api(
            camera.latitude,
            camera.longitude,
            google_api_key=settings.google_elevation_api_key,
        )
        if altitude is not None:
            camera.altitude_m = altitude
            resultados.append({"camera_id": camera.id, "altitude_m": altitude, "status": "ok"})
        else:
            resultados.append({"camera_id": camera.id, "altitude_m": None, "status": "erro_api"})

    db.commit()

    ok = [r for r in resultados if r["status"] == "ok"]
    return {
        "sincronizadas": len(ok),
        "com_erro":      len(resultados) - len(ok),
        "resultados":    resultados,
    }


@router.get("/{camera_id}/altitude")
def altitude_camera(
    camera_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Retorna os dados altimetricos e de risco de uma camera."""
    camera = db.query(Camera).filter_by(id=camera_id).first()
    if not camera:
        raise HTTPException(404, "Camera nao encontrada")

    settings = get_settings()
    altitude = get_altitude_com_cache(db, camera, google_api_key=settings.google_elevation_api_key)
    risco = classificar_risco_altimetrico(altitude)

    dentro_pg = None
    if camera.latitude is not None and camera.longitude is not None:
        dentro_pg = is_within_praia_grande(camera.latitude, camera.longitude)

    return {
        "camera_id":           camera_id,
        "altitude_m":          altitude,
        "altitude_no_banco":   camera.altitude_m,
        "risco_altimetrico":   risco,
        "dentro_praia_grande": dentro_pg,
        "latitude":            camera.latitude,
        "longitude":           camera.longitude,
        "bairro":              camera.bairro,
        "municipio":           camera.municipio,
    }
