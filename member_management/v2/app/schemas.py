from datetime import datetime

from pydantic import BaseModel, Field

PHONE_PATTERN = r"^010-\d{4}-\d{4}$"

class UserCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=50, examples=["홍길동"])
    phone: str = Field(..., pattern=PHONE_PATTERN, examples=["010-1234-5678"])
    password: str = Field(..., min_length=8, max_length=20, examples=["pass1234"])

class UserOut(BaseModel):    # password는 빼서 응답에 안 나가게 함
    id: int
    name: str
    phone: str
    created_at: datetime

class PasswordUpdate(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8, max_length=20)

class UserDelete(BaseModel):
    password: str

class MessageOut(BaseModel):
    message: str

# ---- [실습 과제 5] v2에 1·4번 추가 — 요청·응답 모델 ----------------------
class NameUpdate(BaseModel):            # 과제 1 이름 수정 요청
    password: str
    new_name: str = Field(..., min_length=1, max_length=50, examples=["홍길순"])

class LoginRequest(BaseModel):          # 과제 4 로그인 요청
    phone: str = Field(..., examples=["010-1234-5678"])
    password: str = Field(..., examples=["pass1234"])

class LoginOut(BaseModel):              # 과제 4 로그인 응답
    message: str
    user_id: int
