from sqlalchemy import create_engine
from dotenv import load_dotenv
import os

load_dotenv()

private_key_path = os.getenv("PRIVATE_KEY_PATH")

with open(private_key_path, "r", encoding="utf-8") as f:
    private_key = f.read()
