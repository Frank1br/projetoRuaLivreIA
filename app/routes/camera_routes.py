from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Camera
from app.schemas import CameraCreate, CameraResponse
from app.auth.dependencies import get_current_user, require_admin

router = APIRouter(prefix="/cameras", tags=["Câmeras"])


@router.get("/", response_model=list[CameraResponse])
def listar_cameras(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Lista todas as câmeras cadastradas."""
    return db.query(Camera).all()


@router.get("/{camera_id}", response_model=CameraResponse)
def detalhe_camera(
    camera_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Retorna detalhes de uma câmera."""
    camera = db.query(Camera).filter_by(id=camera_id).first()
    if not camera:
        raise HTTPException(404, "Câmera não encontrada")
    return camera


@router.post("/", response_model=CameraResponse, status_code=201)
def criar_camera(
    dados: CameraCreate,
    db: Session = Depends(get_db),
    user=Depends(require_admin),
):
    """Cadastra uma nova câmera. Requer permissão de admin."""
    camera = Camera(
        regiao_id=dados.regiao_id,
        endereco_rtsp=dados.endereco_rtsp,
        localizacao=dados.localizacao,
    )
    db.add(camera)
    db.commit()
    db.refresh(camera)
    return camera


@router.patch("/{camera_id}/status")
def atualizar_status_camera(
    camera_id: int,
    status: str,
    db: Session = Depends(get_db),
    user=Depends(require_admin),
):
    """Ativa ou desativa uma câmera. Requer permissão de admin."""
    camera = db.query(Camera).filter_by(id=camera_id).first()
    if not camera:
        raise HTTPException(404, "Câmera não encontrada")

    if status not in ("ativo", "inativo", "manutencao"):
        raise HTTPException(400, "Status deve ser: ativo, inativo ou manutencao")

    camera.status = status
    db.commit()

    return {"message": f"Câmera {camera_id} atualizada para {status}"}
