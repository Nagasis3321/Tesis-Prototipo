from fastapi import APIRouter, Depends, Form, HTTPException, Query, status, UploadFile
from fastapi.responses import FileResponse

from reportlab.lib.pagesizes import A4, landscape

from App.config.jwtSecurity import verify_token
from App.routers.auth import get_current_user
from App.services.faqs import *
from App.services.logs import add_entry_log
from App.services.reports import *

router = APIRouter(
    prefix="/reports",
    tags=["reports"]
)

##--------------------------------------------------------

# Roles permitidos para utilizar los Endpoints de 'reports.py'
allowed_roles = ["admin"]

##--------------------------------------------------------

@router.get("/list_reports", status_code=200)
async def list_reports_endpoint(
    report_type: Optional[str] = Query(..., description="Categoria de los reportes"),
    token_data: dict = Depends(verify_token)
):
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )

    reports_list = get_pdf_report_names(report_type)
    
    if not reports_list:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontraron reportes."
        )
    
    return reports_list

@router.get("/get_report", status_code=200)
async def get_report_endpoint(
    report_type: str = Query(..., description="Tipo del reporte"),
    report_name: str = Query(..., description="Nombre del reporte"),
    token_data: dict = Depends(verify_token)
):
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )

    success, result = get_report(report_type, report_name)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=result
        )
    
    return FileResponse(
        result,
        media_type="application/pdf",
        filename=report_name
    )

##--------------------------------------------------------

# Reporte de FAQs de una categoria en especifico
@router.post("/create_report_faqs_category", status_code=201)
async def create_report_faqs_category_endpoint(
    category_name: str = Form(...),
    period_start: Optional[str] = Form(None),
    period_end: Optional[str] = Form(None),
    token_data: dict = Depends(verify_token)
):
    
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )
    
    if period_start and period_end:
        period = (period_start, period_end)
    else:
        period = None

    success, result, document_name = build_report_faqs_of_category(
        category_name,
        period
        )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result
        )

    add_entry_log(token_data['nick'], token_data["role"],'CREATE FAQS REPORT', f'{category_name}')
    return FileResponse(
        result,
        media_type="application/pdf",
        filename=document_name
    )

# Reporte de FAQs de todas las categorias
@router.post("/create_report_faqs_all_categories", status_code=201)
async def create_report_faqs_category_all_categories(
    period_start: Optional[str] = Form(None),
    period_end: Optional[str] = Form(None),
    token_data: dict = Depends(verify_token)
):
    
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )
    
    if period_start and period_end:
        period = (period_start, period_end)
    else:
        period = None

    success, result, document_name = build_report_faqs_of_all_categories(
        period
        )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result
        )

    add_entry_log(token_data['nick'], token_data["role"],'CREATE FAQS REPORT', 'ALL')
    return FileResponse(
        result,
        media_type="application/pdf",
        filename=document_name
    )

##---------------------------------------------------------------------------------

# Reporte de metricas de conversaciones
@router.post("/create_report_conversations_metrics", status_code=201)
async def create_report_conversation_metrics_endpoint(
    period_start: datetime = Form(...),
    period_end: datetime = Form(...),
    token_data: dict = Depends(verify_token)
):
    
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )

    success, result, document_name = build_report_conversations_metrics(period_start, period_end)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result
        )

    add_entry_log(token_data['nick'], token_data["role"],'CREATE CONVERSATIONS REPORT', f'{period_start:%Y-%m-%d} a {period_end:%Y-%m-%d}')
    return FileResponse(
        result,
        media_type="application/pdf",
        filename=document_name
    )

##---------------------------------------------------------------------------------

# Reporte de categorias de conversaciones
@router.post("/create_report_categories_metrics", status_code=201)
async def create_report_categories_metrics_endpoint(
    period_start: datetime = Form(...),
    period_end: datetime = Form(...),
    token_data: dict = Depends(verify_token)
):
    
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )

    success, result, document_name = build_report_categories_metrics(period_start, period_end)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result
        )

    add_entry_log(token_data['nick'], token_data["role"],'CREATE CATEGORIES REPORT', f'{period_start:%Y-%m-%d} a {period_end:%Y-%m-%d}')
    return FileResponse(
        result,
        media_type="application/pdf",
        filename=document_name
    )

