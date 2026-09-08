from fastapi import APIRouter, Depends, HTTPException, status, Request, Form, Header
from fastapi.responses import JSONResponse
from ..schemas.user import OAuth2PasswordRequestFormEmail
from ..services import session

router = APIRouter(
    prefix="/user",
    tags=["user"]
)

@router.post("/register", status_code=201)
async def register_user(user_data: dict):
    required_fields = ["email", "password", "first_name", "last_name", "account_name"]
    for field in required_fields:
        if field not in user_data:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Missing field: {field}"
            )
    success, msg = session.register_user(user_data)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=msg
        )
    return {"msg": "usuario registrado correctamente. Revisa tu correo para activar la cuenta."}

@router.post("/login")
async def login(form_data: OAuth2PasswordRequestFormEmail = Depends()):
    token, error = session.login_user(form_data.email, form_data.password)
    if error == "Usuario inactivo o no permitido":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=error,
        )
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=error,
            headers={"WWW-Authenticate": "Bearer"},
        )
    return {"access_token": token, "token_type": "bearer"}

@router.post("/recover-password", status_code=200)
async def recover_password(email: str = Form(...)):
    success, msg = session.generate_recovery_token(email)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=msg
        )
    return {"msg": msg}

@router.post("/change-password", status_code=200)
async def change_password(
    new_password: str = Form(...),
    code: str = Form(...)
):
    success, msg = session.change_password(new_password, code)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=msg
        )
    return {"msg": msg}

@router.post("/activate-account")
async def activate_account(code: str = Form(...)):
    print("Recibí code:", code)
    success, msg = session.activate_account(code)
    if not success:
        raise HTTPException(status_code=400, detail=msg)
    return {"msg": msg}

@router.post("/resend-activation", status_code=200)
async def resend_activation(email: str = Form(...)):
    success, msg = session.resend_activation_email(email)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=msg
        )
    return {"msg": msg}

@router.post("/google/register")
async def google_register(request: Request):
    """
    Endpoint que registra un usuario nuevo con datos de Google.
    """
    try:
        google_user_info = await request.json()

        if not google_user_info.get("email"):
            raise HTTPException(status_code=400, detail="Correo de Google no proporcionado")

        user = session.register_google_user(google_user_info)
        if not user:
            raise HTTPException(status_code=500, detail="No se pudo registrar el usuario de Google")

        return JSONResponse(
            {
                "msg": "Usuario registrado con éxito mediante Google.",
                "status": "registered",
                "user": user.to_dict(),
            },
            status_code=201,
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error en registro con Google: {e}")

@router.post("/google/login")
async def google_login(request: Request):
    """
    Endpoint que inicia sesión de usuario usando Google.
    """
    try:
        google_user_info = await request.json()

        if not google_user_info.get("email"):
            raise HTTPException(
                status_code=400, detail="Correo de Google no proporcionado"
            )

        result = session.login_google(google_user_info)

        if result.get("status") == "not_found":
            raise HTTPException(
                status_code=404,
                detail=result.get("msg"),
            )

        if result.get("status") == "inactive":
            raise HTTPException(
                status_code=403,
                detail=result.get("msg"),
            )

        if result.get("status") == "error":
            raise HTTPException(
                status_code=500,
                detail=result.get("msg"),
            )

        if result.get("status") == "active":
            return JSONResponse(
                {
                    "status": result["status"],
                    "access_token": result["token"],
                    "token_type": "bearer",
                    "user": result["user"],
                },
                status_code=200,
            )

        raise HTTPException(
            status_code=500,
            detail="Error desconocido procesando autenticación con Google.",
        )

    except HTTPException as e:
        raise e

    except Exception as e:
        print(f"[ERROR] /google/login -> {e}")
        raise HTTPException(
            status_code=500,
            detail="Error inesperado al procesar autenticación con Google.",
        )
