from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from App.routers import chatbot, chat_history, knowledge_base, metrics, faqs, reports, user_auth, user_management
from App.config.cors import origins 
from App.models.tables import create_tables_and_default_roles
from App.database.connection import engine
import os

app = FastAPI(
    title="Mi API",
    description="Chat-Bot Conversacional",
    version="1.0.0",
    docs_url="/mi-swagger",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chatbot.router)
app.include_router(user_auth.router) 
app.include_router(knowledge_base.router)
app.include_router(chat_history.router)
app.include_router(metrics.router)
app.include_router(faqs.router)
app.include_router(reports.router)
app.include_router(user_management.router)

create_tables_and_default_roles(engine)

CONECTION_BACK = os.getenv("CONECTION_BACK")
CONECTION_BACK_PORT = os.getenv("CONECTION_BACK_PORT")

@app.get("/")
async def root():
    swagger_url = f"{CONECTION_BACK}:{CONECTION_BACK_PORT}/mi-swagger/"
    return {"message": f"La API funciona. Prueba por el swagger {swagger_url}"}
