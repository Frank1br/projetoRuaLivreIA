from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Camera
from app.schemas import CameraCreate, CameraResponse
from app.auth.dependencies import get_current_user, require_admin

router = APIRouter(prefix="/cameras", tags=["Cameras"])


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
    camera = Camera(
        regiao_id=dados.regiao_id,
        endereco_rtsp=dados.endereco_rtsp,
        localizacao=dados.localizacao,
        latitude=dados.latitude,
        longitude=dados.longitude,
        altitude_m=dados.altitude_m,
        bairro=dados.bairro,
        municipio=dados.municipio,
    )
    db.add(camera)
    db.commit()
    db.refresh(camera)
    return camera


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
    """Atualiza as coordenadas geográficas de uma câmera. Requer admin."""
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