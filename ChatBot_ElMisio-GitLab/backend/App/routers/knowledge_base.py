
from time import sleep
from fastapi import APIRouter, HTTPException, status, Form, UploadFile, Query, Depends, BackgroundTasks
from fastapi.responses import FileResponse
from App.services.alias import get_aliases_json, update_aliases_json
from App.services.knowledge_base import *
from App.services.logs import *
from App.routers.auth import get_current_user
from App.config.jwtSecurity import verify_token
from App.services.rag_engine_chat import reload_knowledge_base

router = APIRouter(
    prefix="/management",
    tags=["management"]
)

##--------------------------------------------------------

# Roles permitidos para utilizar los Endpoints de 'management.py'
allowed_roles = ["admin", "user"]

##--------------------------------------------------------
# Categorias

@router.post("/create_category", status_code=201)
async def create_category_endpoint(
    background_tasks: BackgroundTasks,
    category_name: str = Form(...),
    token_data: dict = Depends(verify_token)
):
    
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )

    success, msg = create_category(category_name)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=msg
        )
    
    background_tasks.add_task(reload_knowledge_base)

    add_entry_log(token_data['nick'], token_data["role"], 'CREATE CATEGORY', category_name)
    return {"msg": msg}

@router.delete("/category", status_code=200)
async def remove_category_endpoint(
    background_tasks: BackgroundTasks,
    category_name: str = Query(..., description="Nombre de la categoría a eliminar"),
    token_data: dict = Depends(verify_token)
):
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )

    success, msg = delete_category(category_name)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=msg
        )
    
    background_tasks.add_task(reload_knowledge_base, True)

    add_entry_log(token_data['nick'], token_data["role"],'DELETE CATEGORY',category_name)
    return {"msg": msg}

@router.get("/categories", status_code=200)
async def get_categories_endpoint(
    token_data: dict = Depends(verify_token)
):
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )
    
    categories = get_all_category_names()
    if not categories:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontraron categorías"
        )
    return {"categories": categories}

##------------------------------------------------------------------
# Documentos

@router.post("/add_document", status_code=201)
async def add_document_to_category_endpoint(
    background_tasks: BackgroundTasks,
    category_name: str = Form(...),
    file: UploadFile = Form(...),
    token_data: dict = Depends(verify_token)
):
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )

    success, msg = add_document(category_name, file)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=msg
        )

    background_tasks.add_task(reload_knowledge_base)

    log_string = f"{category_name} - {file.filename}"
    add_entry_log(token_data['nick'], token_data["role"],'ADD/MODIFY DOCUMENT',log_string)
    return {"msg": msg}

@router.get("/documents", status_code=200)
async def list_documents_endpoint(
    category_name: Optional[str] = Query(None, description="Nombre de la categoría (opcional)"),
    token_data: dict = Depends(verify_token)
):
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )

    if category_name:
        # Traer documentos de una categoría específica
        success, result = get_all_documents_names_in_category(category_name)
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=result
            )
        return {
            "category": category_name,
            "documents": result
        }
    else:
        # Traer todas las categorías y sus documentos
        categories = get_all_category_names()
        if not categories:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No se encontraron categorías"
            )

        data = {}
        for cat in categories:
            success, docs = get_all_documents_names_in_category(cat)
            if success:
                data[cat] = docs
            else:
                data[cat] = []

        return {"categories": data}

@router.get("/document/original", status_code=200)
async def download_original_document_endpoint(
    category_name: str = Query(..., description="Nombre de la categoría"),
    document_name: str = Query(..., description="Nombre del archivo a descargar"),
    token_data: dict = Depends(verify_token)
):
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )

    success, result = get_original_document(category_name, document_name)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=result
        )
    
    return FileResponse(
        result,
        media_type="application/pdf",
        filename=document_name
    )

@router.get("/document/resumed", status_code=200)
async def download_resumed_document_endpoint(
    category_name: str = Query(..., description="Nombre de la categoría"),
    document_name: str = Query(..., description="Nombre del archivo a descargar"),
    token_data: dict = Depends(verify_token)
):
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )
    success, result = get_resumed_document(category_name, document_name)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=result
        )
    
    return FileResponse(
        result,
        media_type="application/pdf",
        filename=document_name
    )

@router.delete("/document", status_code=200)
async def remove_document_endpoint(
    background_tasks: BackgroundTasks,
    category_name: str = Query(..., description="Nombre de la categoría"),
    document_name: str = Query(..., description="Nombre del archivo a eliminar"),
    token_data: dict = Depends(verify_token)
):
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )

    success, msg = delete_document(category_name, document_name)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=msg
        )

    background_tasks.add_task(reload_knowledge_base, True)

    log_string = f"{category_name} - {document_name}"
    add_entry_log(token_data['nick'], token_data["role"],'DELETE DOCUMENT',log_string)
    return {"msg": msg}

##-------------------------------------------------------------------
# Aliases de organismos

@router.get("/aliases_json", status_code=200)
async def get_aliases_json_endpoint(
    token_data: dict = Depends(verify_token)
):
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )

    success, aliases = get_aliases_json()

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Hubo un error al traer el .json de los aliases"
        )
    
    return FileResponse(
        aliases,
        media_type="text/plain",
        filename="aliases_json"
    )

@router.post("/aliases_json", status_code=201)
async def update_classifier_dataset_endpoint(
    background_tasks: BackgroundTasks,
    file: UploadFile = Form(...),
    token_data: dict = Depends(verify_token)
):
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )

    success, msg = update_aliases_json(file)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=msg
        )
    
    background_tasks.add_task(reload_knowledge_base, True)

    #Agregar usuario cuando este hecho
    add_entry_log(token_data['nick'], token_data["role"], 'ADD/MODIFY ALIASES JSON',{file.filename})
    return {"msg": msg}

##------------------------------------------------------------------
# Forzar recarga de la base de conocimiento

@router.post("/reload_knowledge_base", status_code=201)
async def reload_knowledge_base_endpoint(
    force: bool = Form(...),
    token_data: dict = Depends(verify_token)
):
    # Verificar rol admin
    if token_data["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para realizar esta operación."
        )

    reload_knowledge_base(force = force)

    add_entry_log(token_data['nick'], token_data["role"],'RELOAD KNOWLEDGE BASE','')
    return {"msg": "Recarga de la base de conocimiento iniciada."}