# App/services/user_management.py
from typing import Optional
from fastapi import HTTPException, status
import bcrypt
from sqlalchemy import text
from App.config import jwtSecurity
from App.database.connection import SessionLocal
from App.models.tables import Role, User

##-------------------------------------------------------------------------------------------------

# Listar los usuarios con filtros (search, role, is_suspended)
def get_users_filtered(
    limit: int = 10,
    offset: int = 0,
    search: Optional[str] = None,
    role_name: Optional[str] = None,
    is_suspended: Optional[bool] = None,
):
    base = """
    SELECT 
        u.id,
        u.first_name, 
        u.last_name, 
        u.email, 
        u.account_name,
        r.name AS role_name,
        u.is_active,
        NOT(u.is_active) AS is_suspended
    FROM public.users AS u
    JOIN public.roles AS r
        ON r.id = u.role_id
    """
    where = []
    params = {"limit": limit, "offset": offset}

    # Si se definio un texto de busqueda
    if search and search.strip():
        where.append("(concat_ws(' ', u.first_name, u.last_name) ILIKE :q_like OR u.email ILIKE :q_like)")
        params["q_like"] = f"%{search.strip()}%"

    # Si se definio un rol
    if role_name and role_name.strip():
        where.append("LOWER(r.name) = LOWER(:role_name)")
        params["role_name"] = role_name.strip()

    # Si se definio si el usuario esta suspendido o no
    if is_suspended is not None:
        if is_suspended:
            where.append("u.is_active = false")
        else:
            where.append("u.is_active = true")

    where_sql = f"WHERE {' AND '.join(where)}" if where else ""

    order_limit = """
    ORDER BY u.id DESC
    LIMIT :limit OFFSET :offset
    """

    sql = f"{base}\n{where_sql}\n{order_limit}"

    with SessionLocal() as db:
        rows = db.execute(text(sql), params).mappings().all()
        return [dict(r) for r in rows]

##-------------------------------------------------------------------------------------------------

# Crear un nuevo usuario
def create_user(
    user_first_name: str, 
    user_last_name: str, 
    user_email: str, 
    user_account_name: str, 
    user_role: int, 
    user_password: str
) -> tuple[bool, str, User]:
    
    if not user_first_name or not user_last_name or not user_email or not user_account_name or not user_role:
        return False, "Los datos de usuario no pueden estar vacíos."

    if not user_password:
        return False, "La nueva contraseña no puede estar vacia."

    hashed_password = bcrypt.hashpw(user_password.encode(), bcrypt.gensalt()).decode()

    with SessionLocal() as db:
        try:

            # Verificar que el email y el nombre de cuenta no esten en uso por otro usuario
            email = db.query(User).filter(User.email == user_email.strip()).first()
            if email:
                return False, f"El email {user_email} ya está en uso por otro usuario.", None

            account_name = db.query(User).filter(User.account_name == user_account_name.strip()).first()
            if account_name:
                return False, f"El nombre de cuenta {user_account_name} ya está en uso por otro usuario.", None
            
            # Verificar que el rol exista
            role = db.query(Role).filter(Role.name == user_role).first()
            if not role:
                return False, f"El rol {user_role} no existe.", None
            
            user = User(
                email=user_email,
                password=hashed_password,
                first_name=user_first_name,
                last_name=user_last_name,
                account_name=user_account_name,
                role_id=role.id,
                is_active=True
            )

            db.add(user)
            db.commit()
            db.refresh(user)

            return True, f"Usuario ID: {user.id} creado correctamente.", user
        
        except Exception as e:
            db.rollback()
            return False, f"Error creando Usuario: {e}", None

# Actualizar datos de un usuario   
def update_user_data(
    user_id: int,
    user_first_name: str, 
    user_last_name: str, 
    user_email: str, 
    user_account_name: str, 
    user_role: int, 
    user_is_active: bool
) -> tuple[bool, str]:

    if not user_id or user_id <= 0:
        return False, "El ID de usuario no es válido."
    
    if not user_first_name or not user_last_name or not user_email or not user_account_name or not user_role or not user_is_active:
        return False, "Los datos de usuario no pueden estar vacíos."

    with SessionLocal() as db:
        try:
            # Verificar que el usuario exista
            user = db.query(User).filter(User.id == user_id).first()
            if not user:
                return False, f"No se encontró un usuario con ID {user_id}."

            # Verificar que el email y el nombre de cuenta no esten en uso por otro usuario
            email = db.query(User).filter(User.email == user_email.strip(), User.id != user_id).first()
            if email:
                return False, f"El email {user_email} ya está en uso por otro usuario."

            account_name = db.query(User).filter(User.account_name == user_account_name.strip(), User.id != user_id).first()
            if account_name:
                return False, f"El nombre de cuenta {user_account_name} ya está en uso por otro usuario."
            
            # Verificar que el rol exista
            role = db.query(Role).filter(Role.name == user_role).first()
            if not role:
                return False, f"El rol {user_role} no existe."
            
            user.first_name = user_first_name.strip()
            user.last_name = user_last_name.strip()
            user.email = user_email.strip()
            user.account_name = user_account_name.strip()
            user.role_id = role.id
            user.is_active = user_is_active

            db.commit()
            return True, "Usuario actualizado correctamente."
        except Exception as e:
            db.rollback()
            return False, f"Error actualizando Usuario: {e}"

# Actualizar contraseña de un usuario
def update_user_password(
    user_id: int,
    user_password: str, 
) -> tuple[bool, str]:

    if not user_id or user_id <= 0:
        return False, "El ID de usuario no es válido."
    
    if not user_password:
        return False, "La nueva contraseña no puede estar vacia."

    hashed_password = bcrypt.hashpw(user_password.encode(), bcrypt.gensalt()).decode()

    with SessionLocal() as db:
        try:
            user = db.query(User).filter(User.id == user_id).first()
            if not user:
                return False, f"No se encontró un usuario con ID {user_id}."

            user.password = hashed_password

            db.commit()
            return True, "Contraseña actualizada correctamente."
        except Exception as e:
            db.rollback()
            return False, f"Error actualizando contraseña: {e}"

# Borrar un usuario existente
def delete_user(
    user_id: int
) -> tuple[bool, str]:
    
    if not user_id or user_id <= 0:
        return False, "El ID de usuario no es válido."

    with SessionLocal() as db:
        try:
            # Verificar que el usuario exista
            user = db.query(User).filter(User.id == user_id).first()
            if not user:
                return False, f"No se encontró un usuario con ID {user_id}."

            db.delete(user)

            db.commit()
            return True, "Usuario eliminado correctamente."
        except Exception as e:
            db.rollback()
            return False, f"Error eliminando Usuario: {e}"

##-------------------------------------------------------------------------------------------------

def patch_activation_user(user_id: int, current_user_id: int) -> tuple[bool, str]:
    if not user_id or user_id <= 0:
        return False, "El ID del usuario no es válido o no existe"
    
    if user_id == current_user_id:
        return False, "No puedes desactivar tu propia cuenta."
    
    with SessionLocal() as db:
        try:
            user = db.query(User).filter(User.id == user_id).first()
            if not user:
                return False, f"No se encontró un usuario con ID {user_id}."

            user.is_active = not user.is_active
            
            db.commit()
            db.refresh(user)

            status = "activó" if user.is_active else "desactivó"
            return True, f"Al usuario con ID {user_id} se le {status} su cuenta exitosamente."
        
        except Exception as e:
            db.rollback()
            return False, f"Error al actualizar Usuario: {e}"

##-------------------------------------------------------------------------------------------------

def Change_Me_Password(jwt_token: str, new_password: str) -> tuple[bool, str]:
    """
    Permite cambiar la contraseña solo si el JWT pertenece al mismo usuario.
    """
    decoded = jwtSecurity.decode_jwt_token(jwt_token)
    if not decoded:
        return False, "Token inválido o expirado"

    user_id_from_token = decoded.get("idUser")
    if not user_id_from_token:
        return False, "Token sin información de usuario"

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id_from_token).first()
        if not user:
            return False, "Usuario no encontrado"
        user.password = bcrypt.hash(new_password)
        db.commit()

        return True, "Contraseña actualizada correctamente"
    except Exception as e:
        db.rollback()
        return False, f"Error al cambiar la contraseña: {str(e)}"
    finally:
        db.close()
