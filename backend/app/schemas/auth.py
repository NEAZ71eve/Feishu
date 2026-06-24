from pydantic import BaseModel


class LoginResult(BaseModel):
    token: str
    name: str
    is_admin: bool
