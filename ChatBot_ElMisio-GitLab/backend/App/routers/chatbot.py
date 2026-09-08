from fastapi import APIRouter, Body, Depends
from App.schemas.chatbot import DataAnswer, DataQuestion
from App.services.rag_engine_chat import process_chain, rag_memory
from App.routers.auth import get_current_user
from collections import Counter

router = APIRouter()

@router.post("/answer/", response_model=DataAnswer)
async def answer(
    data: DataQuestion = Body(...),
    current_user: str = Depends(get_current_user),
):
    result = process_chain(
        question=data.question,
        user_id=int(current_user),             
        conversation_id=data.conversation_id,
    )

    rag_memory.setdefault(int(current_user), []).append((data.question, result["answer"]))
    return result

@router.post("/generate_report/")
async def generate_report(
    user_id: str = None,
    current_user: str = Depends(get_current_user)
):
    # Si se pasa user_id, el reporte es por usuario; si no, es global
    if user_id:
        qa_pairs = rag_memory.get(user_id, [])
    else:
        # Global: juntar todas las preguntas y respuestas de todos los usuarios
        qa_pairs = [pair for history in rag_memory.values() for pair in history]
    if not qa_pairs:
        return {"report": "No hay preguntas registradas aún."}
    # Contar las preguntas más frecuentes y recuperar su respuesta asociada (la más reciente)
    question_counter = Counter([q for q, _ in qa_pairs])
    top_questions = [q for q, _ in question_counter.most_common(10)]
    # Buscar la respuesta más reciente para cada pregunta top
    top_qa = []
    for q in top_questions:
        # Buscar la última respuesta asociada a esa pregunta
        for question, answer in reversed(qa_pairs):
            if question == q:
                top_qa.append((q, answer))
                break
    preguntas_str = "\n".join([f"{i+1}. {q}\nRespuesta: {a}" for i, (q, a) in enumerate(top_qa)])
    consulta = (
        "Estas son las 10 preguntas más frecuentes y sus respuestas:\n"
        f"{preguntas_str}\n"
        "¿Puedes hacer un breve reporte sobre estas preguntas frecuentes y sus respuestas?"
    )
    respuesta = process_chain(consulta, user_id or "reporte_global")
    return {
        "top_questions": [q for q, _ in top_qa],
        "top_answers": [a for _, a in top_qa],
        "bot_report": respuesta
    }