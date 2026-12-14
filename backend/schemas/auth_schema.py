
# from pydantic import BaseModel, Field, EmailStr
# from typing import Optional

# from pydantic import BaseModel, Field, EmailStr


# class LoginRequest(BaseModel):
#     username: str
#     password: str


# class LoginResponse(BaseModel):
#     access_token: str
#     token_type: str
#     user_id: int
#     full_name: str
#     username: str
#     role: str


# class EmployeeCreate(BaseModel):
#     full_name: str = Field(min_length=2, max_length=150)
#     username: str = Field(min_length=3, max_length=100)
#     email: EmailStr
#     password: str = Field(min_length=8)
#     designation: str


# class EmployeeUpdate(BaseModel):
#     full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
#     username: Optional[str] = Field(default=None, min_length=3, max_length=100)
#     email: Optional[EmailStr] = None
#     password: Optional[str] = Field(default=None, min_length=8)
#     designation: Optional[str] = None



from pydantic import BaseModel


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str
    user_id: int
    full_name: str
    username: str
    role: str
