# Configuración global usando Pydantic
from pydantic import BaseSettings

class Settings(BaseSettings):
    app_name: str = "Mi API"

settings = Settings()
