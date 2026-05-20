from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Usuario
from app.schemas import UsuarioCreate, UsuarioResponse, LoginRequest, TokenResponse, PromocaoUsuario
from app.auth.jwt_handler import hash_password, verify_password, create_access_token
from app.auth.dependencies import get_current_user, require_admin
from app.limiter import limiter

router = APIRouter(prefix="/auth", tags=["Autenticacao"])


@router.post("/register", response_model=UsuarioResponse, status_code=201)
@limiter.limit("10/minute")
def register(request: Request, dados: UsuarioCreate, db: Session = Depends(get_db)):
    existente = db.query(Usuario).filter_by(email=dados.email).first()
    if existente:
        raise HTTPException(400, "Email ja cadastrado")

    usuario = Usuario(
        nome=dados.nome,
        email=dados.email,
        senha_hash=hash_password(dados.senha),
        nivel_acesso="usuario",
    )
    db.add(usuario)
    db.commit()
    db.refresh(usuario)
    return usuario


@router.post("/login", response_model=TokenResponse)
@limiter.limit("5/minute")
def login(request: Request, dados: LoginRequest, db: Session = Depends(get_db)):
    usuario = db.query(Usuario).filter_by(email=dados.email).first()

    if not usuario or not verify_password(dados.senha, usuario.senha_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Email ou senha incorretos")

    if usuario.status != "ativo":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Usuario inativo")

    token = create_access_token(data={"sub": usuario.email})
    return TokenResponse(access_token=token)


@router.get("/me", response_model=UsuarioResponse)
def get_me(user: Usuario = Depends(get_current_user)):
    return user


@router.get("/users", response_model=list[UsuarioResponse])
def listar_usuarios(db: Session = Depends(get_db), user=Depends(require_admin)):
    """Lista todos os usuarios. Requer admin."""
    return db.query(Usuario).order_by(Usuario.id).all()


@router.patch("/users/{usuario_id}/nivel-acesso", response_model=UsuarioResponse)
def promover_usuario(
    usuario_id: int,
    dados: PromocaoUsuario,
    db: Session = Depends(get_db),
    user=Depends(require_admin),
):
    """Promove ou rebaixa o nivel de acesso de um usuario. Requer admin."""
    usuario = db.query(Usuario).filter_by(id=usuario_id).first()
    if not usuario:
        raise HTTPException(404, "Usuario nao encontrado")
    if usuario.id == user.id:
        raise HTTPException(400, "Voce nao pode alterar seu proprio nivel de acesso")

    usuario.nivel_acesso = dados.nivel_acesso
    db.commit()
    db.refresh(usuario)
    return usuario
