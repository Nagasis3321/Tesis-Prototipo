import os
from dotenv import load_dotenv 
import jwt 
from datetime import datetime, timedelta, timezone
from typing import Optional
import hashlib
import json
from fastapi import Depends, HTTPException, status 
from fastapi.security import OAuth2PasswordBearer 

load_dotenv()

with open(os.getenv("PRIVATE_KEY_PATH"), "r") as f:
    PRIVATE_KEY = f.read()

with open(os.getenv("PUBLIC_KEY_PATH"), "r") as f:
    PUBLIC_KEY = f.read()

JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "RS256")
JWT_EXP_DELTA_SECONDS = int(os.getenv("JWT_EXP_DELTA_SECONDS"))

def generar_hash_integridad(payload: dict) -> str:
    campos_clave = {
        "username": payload.get("username"),
        "idRol": str(payload.get("role_id")),
        "rol": payload.get("rol"),
        "userId": payload.get("idUser"),
        "first_name": payload.get("first_name"),
        "last_name": payload.get("last_name"),
        "iat": payload.get("iat").isoformat() if isinstance(payload.get("iat"), datetime) else payload.get("iat"),
        "exp": payload.get("exp").isoformat() if isinstance(payload.get("exp"), datetime) else payload.get("exp"),
        "nbf": payload.get("nbf").isoformat() if isinstance(payload.get("nbf"), datetime) else payload.get("nbf")
    }
    
    cadena = json.dumps(campos_clave, sort_keys=True)
    return hashlib.sha256(cadena.encode('utf-8')).hexdigest()

def create_jwt_token(payload: dict, expires_in: int = None) -> str:
    payload_copy = payload.copy()
    now_utc = datetime.now(timezone.utc)
    exp_seconds = expires_in if expires_in is not None else JWT_EXP_DELTA_SECONDS

    payload_copy["iat"] = now_utc
    payload_copy["nbf"] = now_utc
    payload_copy["exp"] = now_utc + timedelta(seconds=exp_seconds)

    payload_copy["hash_integridad"] = generar_hash_integridad(payload_copy)
    token = jwt.encode(payload_copy, PRIVATE_KEY, algorithm=JWT_ALGORITHM)
    return token
def decode_jwt_token(token: str) -> Optional[dict]:
    try:
        decoded = jwt.decode(token, PUBLIC_KEY, algorithms=[JWT_ALGORITHM])
        ## print("Token decodificado:", decoded)
        return decoded
    except jwt.ExpiredSignatureError:
        ## print("Token expirado")
        return None
    except jwt.InvalidTokenError:
        ## print("Token inválido")
        return None

##---------------------------------------------------------------------------------------

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login") 

def verify_token(token: str = Depends(oauth2_scheme)):
    payload = decode_jwt_token(token)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido o expirado",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload  