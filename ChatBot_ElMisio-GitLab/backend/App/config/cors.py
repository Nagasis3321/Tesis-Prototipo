import os
from dotenv import load_dotenv

load_dotenv()

CONECTION_FRONT = os.getenv("CONECTION_FRONT")

origins = [
    f"{CONECTION_FRONT}",
]

print(f"[CORS] Origins configurados: {origins}")