from pydantic import BaseModel, EmailStr, Field

class UserCreateSchema(BaseModel):
    username: str = Field(..., min_length=3, max_length=20, description="sAMAccountName, Nombre de usuario único")
    givenName: str = Field(..., min_length=2, max_length=50)
    sn: str = Field(..., min_length=2, max_length=50)
    mail: EmailStr
    ou_dn: str = Field(..., description="Distinguished Name (DN) de la Unidad Organizativa donde se creará el usuario")
    
class UserDisableSchema(BaseModel):
    username: str = Field(..., min_length=3, max_length=20, description="sAMAccountName del usuario a deshabilitar")