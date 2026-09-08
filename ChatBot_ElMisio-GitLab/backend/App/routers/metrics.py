
from typing import List
from fastapi import APIRouter, HTTPException, status, Form, UploadFile, Query, Depends
from fastapi.responses import FileResponse
from App.services.metrics import *
from App.services.knowledge_base import *
from App.services.logs import *
from App.routers.auth import get_current_user
from App.config.jwtSecurity import verify_token

router = APIRouter(
    prefix="/metrics",
    tags=["metrics"],
)

##--------------------------------------------------------

# Roles permitidos para utilizar los Endpoints de 'metrics.py'
allowed_roles = ["admin", "user"]

# Limite de cuantos chats se reciben por defecto
default_limit = 20

##---------------------------------------------------------

@router.get("/tokens_per_day", status_code=200)
async def get_metric_tokens_per_day_endpoint(
    token_data: dict = Depends(verify_token),
    start_at: Optional[datetime] = Query(None, description="Inicio"),
    end_at: Optional[datetime] = Query(None, description="Fin"),
):
    
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )
    
    metric = get_metric_tokens_by_day(
        start_at=start_at,
        end_at=end_at
    )

    return metric

@router.get("/categories_frecuency", status_code=200)
async def get_metric_categories_frecuency_endpoint(
    token_data: dict = Depends(verify_token),
):
    
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
        )
    
    metric = get_categories_per_time_period(
        limit=default_limit,
        offset=0
    )

    return metric

@router.get("/conversations_per_day", status_code=200)
async def get_metric_tokens_per_day_endpoint(
    token_data: dict = Depends(verify_token),
):
    
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )
    
    metric = get_metric_conversations_by_day(

    )

    return metric

@router.get("/oldest_documents", status_code=200)
async def get_metric_oldest_documents(
    token_data: dict = Depends(verify_token),
):
    
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )
    
    metric = get_oldest_docs_by_category(
        limit=default_limit
    )

    return metric


