# App/routers/user_management.py
from fastapi import APIRouter, Depends, Form, HTTPException, Query, status, Body, Header

from App.config.jwtSecurity import verify_token
from App.services.logs import *
from App.services.user_management import *
from App.database.connection import SessionLocal
from App.config import jwtSecurity
from App.models.tables import User

router = APIRouter(
    prefix="/user_management",
    tags=["user_management"],
)

##--------------------------------------------------------

# Roles permitidos para utilizar los Endpoints de 'user_management.py'
allowed_roles = ["admin"]

# Limite de cuantos usuarios se reciben por defecto
default_limit = 20

##--------------------------------------------------------

# Listar todos los usuarios
@router.get("/list_users", status_code=200)
async def list_users_endpoint(
    token_data: dict = Depends(verify_token),
    offset: int = Query(0, ge=0)
):
    
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )
    
    users = get_users_filtered(
        limit=default_limit,
        offset=offset,
        search=None,
        role_name=None,
        is_suspended=None
    )
    
    if not users:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontraron usuarios."
        )
    
    return {"count": len(users), "rows": users}

# Listar usuarios con filtros (search, role, is_suspended)
@router.get("/list_users_filtered", status_code=200)
async def list_users_filtered_endpoint(
    token_data: dict = Depends(verify_token),
    search: Optional[str] = Query(None, description="Texto a buscar: nombre apellido o email"),
    role_name: Optional[str] = Query(None, description="Rol a buscar"),
    is_suspended: Optional[bool] = Query(None, description="El usuario esta suspendido?"),
    offset: int = Query(0, ge=0),
):
    
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )
    
    users = get_users_filtered(
        limit=default_limit,
        offset=offset,
        search=search,
        role_name=role_name,
        is_suspended=is_suspended
    )
    
    if not users:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontraron usuarios."
        )
    
    return {"count": len(users), "rows": users}

##--------------------------------------------------------

# Crear un nuevo usuario
@router.post("/create_user", status_code=200)
async def create_user_endpoint(
    token_data: dict = Depends(verify_token),
    user_first_name: str = Form(...),
    user_last_name: str = Form(...),
    user_email: str = Form(...),
    user_account_name: str = Form(...),
    user_role: str = Form(...),
    user_password: str = Form(...)
):
    
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )
    
    success, msg, user = create_user(
        user_first_name, 
        user_last_name, 
        user_email, 
        user_account_name, 
        user_role,
        user_password
        )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=msg
        )

    add_entry_log(token_data['nick'], token_data["role"],'CREATE NEW USER', f'{user.id}')
    return {"msg": msg}

# Actualizar datos de un usuario
@router.post("/update_user_data", status_code=200)
async def update_user_data_endpoint(
    token_data: dict = Depends(verify_token),
    user_id: int = Form(...),
    user_first_name: str = Form(...),
    user_last_name: str = Form(...),
    user_email: str = Form(...),
    user_account_name: str = Form(...),
    user_role: str = Form(...),
    user_is_active: bool = Form(...),
):
    
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )
    
    success, msg = update_user_data(
        user_id, 
        user_first_name, 
        user_last_name, 
        user_email, 
        user_account_name, 
        user_role, 
        user_is_active
        )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=msg
        )

    add_entry_log(token_data['nick'], token_data["role"],'UPDATE USER DATA', f'{user_id}')
    return {"msg": msg}

# Actualizar contraseña de un usuario
@router.post("/update_user_password", status_code=200)
async def update_user_password_endpoint(
    token_data: dict = Depends(verify_token),
    user_id: int = Form(...),
    user_password: str = Form(...),
):
    
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )
    
    success, msg = update_user_password(
        user_id, 
        user_password
        )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=msg
        )

    add_entry_log(token_data['nick'], token_data["role"],'UPDATE USER PASSWORD', f'{user_id}')
    return {"msg": msg}

# Eliminar a un usuario existente
@router.delete("/delete_user", status_code=200)
async def delete_user_endpoint(
    token_data: dict = Depends(verify_token),
    user_id: int = Query(..., description="Usuario a eliminar"),
):
    
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )
    
    success, msg = delete_user(user_id)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=msg
        )

    add_entry_log(token_data['nick'], token_data["role"],'DELETE USER', f'{user_id}')
    return {"msg": msg}


@router.patch("/change_isActive", status_code=200)
async def change_is_acitve_endpoint(
   token_data: dict = Depends(verify_token),
   user_id: int = Query(..., description="Usuario a modificar"),
):
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenes permiso para realizar esta acción"
        )

    current_user_id = token_data["idUser"]

    success, msg = patch_activation_user(user_id, current_user_id)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=msg
        )
    
    add_entry_log(token_data['nick'], token_data["role"], 'Modify User', f'{user_id}')
    return {"msg": msg}

@router.put("/me/password")
def change_me_password(
    new_password: str = Body(..., embed=True),
    authorization: str = Header(..., alias="Authorization")
):
    """
    Cambia la contraseña del usuario autenticado usando JWT en el header.
    """
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token inválido")

    jwt_token = authorization[7:]

    token_data = jwtSecurity.decode_jwt_token(jwt_token)
    if not token_data:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token inválido o expirado")

    user_id_from_token = token_data.get("idUser")
    if not user_id_from_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token sin información de usuario")

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id_from_token).first()
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")

        hashed_password = bcrypt.hashpw(new_password.encode("utf-8"), bcrypt.gensalt())
        user.password = hashed_password.decode("utf-8")

        db.commit()

        return {"message": "Contraseña actualizada correctamente"}

    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error al cambiar la contraseña: {str(e)}")
    finally:
        db.close()