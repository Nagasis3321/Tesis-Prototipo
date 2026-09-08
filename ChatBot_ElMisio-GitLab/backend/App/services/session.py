from typing import Optional
import secrets
import bcrypt  
from datetime import datetime, timedelta, timezone
from App.config import jwtSecurity
from App.models.tables import User, Role, OtpCode
from App.database.connection import SessionLocal
from .email_service import send_recovery_email, send_activation_email, generate_code, send_account_activated_email

OTP_EXPIRATION = 600

def login_user(email: str, password: str) -> Optional[tuple]:
    with SessionLocal() as db:
        user = db.query(User).filter(User.email == email).first()

        if not user or not bcrypt.checkpw(password.encode("utf-8"), user.password.encode("utf-8")):
            return None, "Credenciales incorrectas"

        if not user.is_active:
            return None, "Usuario inactivo o comunicate con un administrador para activar tu cuenta"

        role_name = user.role.name if user.role else "user"

        payload = {
            "sub": str(user.id),
            "email": user.email,
            "role": role_name,
            "nick": user.account_name,
            "idRol": user.role_id,
            "idUser": user.id
        }

        token = jwtSecurity.create_jwt_token(payload)
        
        return token, None
    
def create_otp(db, email: str, scope: str, expires_in: int = OTP_EXPIRATION) -> OtpCode:
    code = generate_code()
    otp = OtpCode(
        email=email,
        code=code,
        scope=scope,
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=expires_in)
    )
    db.add(otp)
    return otp
   
def register_user(user_data: dict) -> tuple[bool, str]:
    email = user_data.get("email")
    account_name = user_data.get("account_name")

    if not email:
        return False, "El correo electrónico es requerido"

    with SessionLocal() as db:
        try:
            if db.query(User).filter_by(email=email).first():
                return False, "El correo electrónico ya está registrado"
            if db.query(User).filter_by(account_name=account_name).first():
                return False, "Ya existe un usuario con ese nombre de usuario"
            
            password = user_data.get("password")
            hashed_password = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
            
            user = User(
                email=email,
                password=hashed_password,
                first_name=user_data.get("first_name"),
                last_name=user_data.get("last_name"),
                account_name=account_name,
                role_id=2,   
                is_active=False  
            )
            db.add(user)

            otp = create_otp(db, email, scope="account_activation")
            db.add(otp)

            db.commit()
            db.refresh(user)

            send_activation_email(email, otp.code)  

            return True, "Usuario registrado correctamente. Revisa tu correo para activar la cuenta."
        except Exception as e:
            db.rollback()
            return False, f"Error al registrar usuario: {str(e)}"

    db = SessionLocal()
    try:
        if db.query(User).filter_by(email=email).first():
            return False, "El correo electrónico ya está registrado"
        if db.query(User).filter_by(account_name=account_name).first():
            return False, "Ya existe un usuario con ese nombre de usuario"
        password = user_data.get("password")
        hashed_password = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
        user = User(
            email=email,
            password=hashed_password,
            first_name=user_data.get("first_name"),
            last_name=user_data.get("last_name"),
            account_name=user_data.get("account_name"),
            role_id=2,
            is_active=False  
        )
        db.add(user)
        otp = create_otp(db, email, scope="account_activation")
        db.add(otp)

        db.commit()
        db.refresh(user)
        
        send_activation_email(email, otp.code)  
        
        return True, "Usuario registrado correctamente. Revisa tu correo para activar la cuenta."
    except Exception as e:
        db.rollback()
        return False, f"Error al registrar usuario: {str(e)}"
    finally:
        db.close()

def generate_recovery_token(email: str) -> tuple[bool, str]:
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(email=email).first()
        if not user:
            return False, "Usuario no encontrado"

        db.query(OtpCode).filter(
            OtpCode.email == email,
            OtpCode.scope == "password_recovery",
            OtpCode.expires_at > datetime.now(timezone.utc)
        ).delete(synchronize_session=False)

        otp = create_otp(db, email, scope="password_recovery")
        db.add(otp)
        db.flush()
        print(f"DEBUG: Nuevo OTP generado id={otp.id}, code={otp.code}")

        db.commit()
        print("DEBUG: OTP commit confirmado")

        email_sent = send_recovery_email(email, otp.code)
        if email_sent:
            return True, "Correo de recuperación enviado correctamente"
        else:
            return False, "No se pudo enviar el correo de recuperación. Intenta más tarde."
    except Exception as e:
        db.rollback()
        return False, f"Error al generar OTP: {str(e)}"
    finally:
        db.close()

def change_password(new_password: str, code: str) -> tuple[bool, str]:
    db = SessionLocal()
    try:
        otp = db.query(OtpCode).filter_by(code=code, scope="password_recovery").first()
        if not otp or otp.expires_at < datetime.now(timezone.utc):
            return False, "Código de activación inválido o expirado"

        user = db.query(User).filter_by(email=otp.email).first()
        if not user:
            return False, "Usuario no encontrado"
        if otp.used_at:
           return False, "El código ya fue utilizado"


        hashed_password = bcrypt.hashpw(new_password.encode(), bcrypt.gensalt()).decode()
        user.password = hashed_password
        otp.used_at = datetime.now(timezone.utc)
        db.commit()
        return True, "Contraseña cambiada correctamente"
    except Exception as e:
        db.rollback()
        return False, f"Error al cambiar la contraseña: {str(e)}"
    finally:
        db.close()

def activate_account(code: str) -> tuple[bool, str]:
    db = SessionLocal()
    try:
        otp = db.query(OtpCode).filter_by(code=code, scope="account_activation").first()
        if not otp or otp.expires_at < datetime.now(timezone.utc):
            return False, "Código de activación inválido o expirado"

        user = db.query(User).filter_by(email=otp.email).first()
        if not user:
            return False, "Usuario no encontrado"
        if user.is_active:
            return False, "La cuenta ya está activada"
        if otp.used_at:
            return False, "El código ya fue utilizado"

        user.is_active = 1
        otp.used_at = datetime.now(timezone.utc)
        user.is_active = True
        db.commit()

        send_account_activated_email(
            username=user.first_name or user.account_name,
            email=user.email,
            used_at=otp.used_at
        )

        return True, "Cuenta activada correctamente"
    except Exception as e:
        db.rollback()
        return False, f"Error al activar la cuenta: {str(e)}"
    finally:
        db.close()

def resend_activation_email(email: str) -> tuple[bool, str]:
    with SessionLocal() as db:
        try:
            user = db.query(User).filter_by(email=email).first()
            if not user:
                return False, "Usuario no encontrado"
            if user.is_active:
                return False, "La cuenta ya está activada"

            otp = create_otp(db, email, scope="account_activation")
            db.add(otp)
            db.commit()

            send_activation_email(email, otp.code)
            return True, "Correo de activación reenviado correctamente"
        except Exception as e:
            db.rollback()
            return False, f"Error al reenviar correo de activación: {str(e)}"

def register_google_user(google_user_info: dict):
    """Crea un nuevo usuario a partir de los datos de Google."""
    random_password = secrets.token_hex(32)
    user = User(
        email=google_user_info["email"],
        password=random_password,  
        first_name=google_user_info.get("first_name"),
        last_name=google_user_info.get("last_name"),
        account_name=google_user_info.get("account_name") 
                      or google_user_info["email"].split("@")[0],
        role_id=2,
        is_active=True,
    )

    with SessionLocal() as db:
        try:
            db.add(user)
            db.commit()
            db.refresh(user)
            return user
        except Exception as e:
            db.rollback()
            print(f"Error al registrar usuario de Google: {e}")
            return None


def login_google(google_user_info: dict):
    """Inicia sesión con una cuenta de Google existente (sin registrar nuevos usuarios)."""
    with SessionLocal() as db:
        try:
            user = db.query(User).filter(User.email == google_user_info["email"]).first()

            if not user:
                return {
                    "status": "not_found",
                    "msg": "No hay una cuenta asociada a esa cuenta de Google en el sistema.",
                }

            if not user.is_active:
                return {
                    "status": "inactive",
                    "msg": "La cuenta está desactivada. Contacta al administrador.",
                }

            role_name = user.role.name if user.role else "user"

            payload = {
                "sub": str(user.id),
                "email": user.email,
                "role": role_name,
                "nick": user.account_name,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "idRol": user.role_id,
                "idUser": user.id,
            }

            token = jwtSecurity.create_jwt_token(payload)

            return {
                "status": "active",
                "user": user.to_dict(),
                "token": token,
            }

        except Exception as e:
            db.rollback()
            print(f"[ERROR] login_google: {e}")
            return {
                "status": "error",
                "msg": "Error interno al procesar la autenticación con Google.",
            }
