from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Camera
from app.schemas import CameraCreate, CameraResponse
from app.auth.dependencies import get_current_user, require_admin

router = APIRouter(prefix="/cameras", tags=["Cameras"])


# =========================================
# LISTAR CAMERAS
# =========================================
@router.get("/", response_model=list[CameraResponse])
def listar_cameras(
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    return db.query(Camera).all()


# =========================================
# DETALHE CAMERA
# =========================================
@router.get("/{camera_id}", response_model=CameraResponse)
def detalhe_camera(
    camera_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    camera = db.query(Camera).filter(Camera.id == camera_id).first()

    if not camera:
        raise HTTPException(status_code=404, detail="Camera nao encontrada")

    return camera


# =========================================
# CRIAR CAMERA (ADMIN)
# =========================================
@router.post("/", response_model=CameraResponse, status_code=201)
def criar_camera(
    dados: CameraCreate,
    db: Session = Depends(get_db),
    user=Depends(require_admin)
):
    try:
        camera = Camera(
            regiao_id=dados.regiao_id,
            endereco_rtsp=dados.endereco_rtsp,
            localizacao=dados.localizacao,
            status="ativo"
        )

        db.add(camera)
        db.commit()
        db.refresh(camera)

        return camera

    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao criar camera: {str(e)}"
        )


# =========================================
# ATUALIZAR CAMERA (PUT COMPLETO)
# =========================================
@router.put("/{camera_id}", response_model=CameraResponse)
def atualizar_camera(
    camera_id: int,
    dados: CameraCreate,
    db: Session = Depends(get_db),
    user=Depends(require_admin)
):
    camera = db.query(Camera).filter(Camera.id == camera_id).first()

    if not camera:
        raise HTTPException(status_code=404, detail="Camera nao encontrada")

    try:
        camera.regiao_id = dados.regiao_id
        camera.endereco_rtsp = dados.endereco_rtsp
        camera.localizacao = dados.localizacao

        db.commit()
        db.refresh(camera)

        return camera

    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao atualizar camera: {str(e)}"
        )


# =========================================
# ALTERAR STATUS (PATCH - PARCIAL)
# =========================================
@router.patch("/{camera_id}/status")
def atualizar_status(
    camera_id: int,
    status: str,
    db: Session = Depends(get_db),
    user=Depends(require_admin)
):
    camera = db.query(Camera).filter(Camera.id == camera_id).first()

    if not camera:
        raise HTTPException(status_code=404, detail="Camera nao encontrada")

    status_validos = ["ativo", "inativo", "manutencao"]

    if status not in status_validos:
        raise HTTPException(
            status_code=400,
            detail=f"Status deve ser: {', '.join(status_validos)}"
        )

    camera.status = status

    try:
        db.commit()
        return {
            "message": f"Camera {camera_id} atualizada para {status}"
        }

    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao atualizar status: {str(e)}"
        )


# =========================================
# DELETAR CAMERA
# =========================================
@router.delete("/{camera_id}")
def deletar_camera(
    camera_id: int,
    db: Session = Depends(get_db),
    user=Depends(require_admin)
):
    camera = db.query(Camera).filter(Camera.id == camera_id).first()

    if not camera:
        raise HTTPException(status_code=404, detail="Camera nao encontrada")

    try:
        db.delete(camera)
        db.commit()

        return {"message": "Camera deletada com sucesso"}

    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao deletar camera: {str(e)}"
        )