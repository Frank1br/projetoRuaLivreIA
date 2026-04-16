from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Usuario
from app.schemas import UsuarioCreate, UsuarioResponse, LoginRequest, TokenResponse
from app.auth.jwt_handler import hash_password, verify_password, create_access_token
from app.auth.dependencies import get_current_user, require_admin

router = APIRouter(prefix="/auth", tags=["Autenticação"])


@router.post("/register", response_model=UsuarioResponse, status_code=201)
def register(
    dados: UsuarioCreate,
    db: Session = Depends(get_db),
):
    """Registra um novo usuário."""
    # Verificar se email já existe
    existente = db.query(Usuario).filter_by(email=dados.email).first()
    if existente:
        raise HTTPException(400, "Email já cadastrado")

    usuario = Usuario(
        nome=dados.nome,
        email=dados.email,
        senha_hash=hash_password(dados.senha),
        nivel_acesso=dados.nivel_acesso,
    )
    db.add(usuario)
    db.commit()
    db.refresh(usuario)

    return usuario


@router.post("/login", response_model=TokenResponse)
def login(
    dados: LoginRequest,
    db: Session = Depends(get_db),
):
    """Autentica um usuário e retorna um token JWT."""
    usuario = db.query(Usuario).filter_by(email=dados.email).first()

    if not usuario or not verify_password(dados.senha, usuario.senha_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou senha incorretos",
        )

    if usuario.status != "ativo":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Usuário inativo",
        )

    token = create_access_token(data={"sub": usuario.email})

    return TokenResponse(access_token=token)


@router.get("/me", response_model=UsuarioResponse)
def get_me(user: Usuario = Depends(get_current_user)):
    """Retorna dados do usuário autenticado."""
    return user
