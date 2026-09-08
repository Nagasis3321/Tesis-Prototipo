
from fastapi import APIRouter, Depends, Form, HTTPException, Query, status

from App.config.jwtSecurity import verify_token
from App.services.faqs import *
from App.services.logs import add_entry_log

router = APIRouter(
    prefix="/faqs",
    tags=["faqs"]
)

##--------------------------------------------------------

# Roles permitidos para utilizar los Endpoints de 'management.py'
allowed_roles = ["admin"]

##--------------------------------------------------------

# Genera FAQs para una categoría dada, pero no los guarda en la BD
@router.get("/generate_faqs", status_code=201)
async def generate_faqs_endpoint(
    category_name: str = Query(..., description="Nombre de la categoría"),
    token_data: dict = Depends(verify_token)
):
    
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )

    success, faqs = generate_faqs(category_name)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=faqs
        )

    return {"msg": faqs}

# Genera FAQs para una categoría dada y las guarda en la BD (reemplazando las actuales)
@router.post("/replace_faqs", status_code=201)
async def replace_faqs_endpoint(
    category_name: str = Form(...),
    token_data: dict = Depends(verify_token)
):
    
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )

    success, faqs = generate_faqs(category_name)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=faqs
        )
    
    success, msg = replace_faqs(category_name, faqs)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=msg
        )

    add_entry_log(token_data['nick'], token_data["role"],'UPDATE FAQS', f'- {category_name}')
    return {"created_faqs": faqs}

##--------------------------------------------------------------------------------------

@router.get("/get_faqs", status_code=201)
async def get_faqs_endpoint(
    category_name: str = Query(..., description="Nombre de la categoria"),
):

    success, faqs = get_all_faqs_in_category(category_name)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=faqs
        )

    return {"msg": faqs}

# Actualiza una FAQ específica
@router.post("/update_faq", status_code=201)
async def update_faq_endpoint(
    faq_id: int = Form(...),
    question: str = Form(...),
    answer: str = Form(...),
    is_locked: bool = Form(...),
    token_data: dict = Depends(verify_token)
):
    
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )

    success, msg = update_faq(faq_id, question, answer, is_locked)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=msg
        )

    add_entry_log(token_data['nick'], token_data["role"],'UPDATE FAQ', f'- {faq_id}')
    return {"msg": msg}

# Actualiza una FAQ específica
@router.delete("/delete_faq", status_code=201)
async def delete_faq_endpoint(
    faq_id: int = Query(..., description="FAQ ID a eliminar"),
    token_data: dict = Depends(verify_token)
):
    
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )

    success, msg = delete_faq(faq_id)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=msg
        )

    add_entry_log(token_data['nick'], token_data["role"],'DELETE FAQ', f'- {faq_id}')
    return {"msg": msg}



