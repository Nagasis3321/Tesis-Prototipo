from pydantic import BaseModel
from fastapi import Form

class UserSchema(BaseModel):
    username: str

class OAuth2PasswordRequestFormEmail:
    def __init__(
        self,
        email: str = Form(...),
        password: str = Form(...),
    ):
        self.email = email
        self.password = password