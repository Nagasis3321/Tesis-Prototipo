
from typing import List
from fastapi import APIRouter, HTTPException, status, Form, UploadFile, Query, Depends
from fastapi.responses import FileResponse
from App.services.chat_history import *
from App.services.logs import *
from App.routers.auth import get_current_user
from App.config.jwtSecurity import verify_token

router = APIRouter(
    prefix="/chat_history",
    tags=["chat_history"],
)

##--------------------------------------------------------

# Roles permitidos para utilizar los Endpoints de 'chat_history.py'
allowed_roles = ["admin", "user"]

# Limite de cuantos chats se reciben por defecto
default_limit = 20

##--------------------------------------------------------

@router.get("/last_chats", status_code=200)
async def get_last_chats_endpoint(
    token_data: dict = Depends(verify_token),
    offset: int = Query(0, ge=0)
):
    
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )
    
    chats = get_last_chats_filtered(
        limit=default_limit,
        offset=offset,
        search=None,
        start_at=None,
        end_at=None,
        categories=None
    )
    
    if not chats:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontraron conversaciones."
        )
    
    return {"count": len(chats), "rows": chats}

@router.get("/last_chats_filtered", status_code=200)
async def get_last_chats_filtered_endpoint(
    token_data: dict = Depends(verify_token),
    search: Optional[str] = Query(None, description="Texto a buscar: nombre apellido o email"),
    start_at: Optional[datetime] = Query(None, description="Inicio"),
    end_at: Optional[datetime] = Query(None, description="Fin"),
    categories: Optional[List[str]] = Query(None, description="Categorias a buscar"),
    offset: int = Query(0, ge=0),
):
    
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )
    
    chats = get_last_chats_filtered(
        limit=default_limit,
        offset=offset,
        search=search,
        start_at=start_at,
        end_at=end_at,
        categories=categories
    )

    if not chats:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontraron conversaciones."
        )

    return {"count": len(chats), "rows": chats}

@router.get("/chat", status_code=200)
async def get_chat_endpoint(
    token_data: dict = Depends(verify_token),
    conversation_id: int = Query(..., description="ID de la conversación"),
    offset: int = Query(0, ge=0),
):
    
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )
    
    chat = get_chat_by_id(
        conversation_id=conversation_id,
        limit=default_limit,
        offset=offset
    )

    if not chat:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontro la conversacion."
        )

    return chat

##