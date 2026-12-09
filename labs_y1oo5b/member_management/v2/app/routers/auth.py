from fastapi import APIRouter, Depends

from app import services
from app.database import get_db
from app.schemas import LoginOut, LoginRequest

router = APIRouter(prefix="/api", tags=["로그인"])

# ---- [실습 과제 5] 4번 로그인 확인 -------------------------------------
@router.post("/login", response_model=LoginOut, summary="로그인 확인")
def api_login(body: LoginRequest, conn=Depends(get_db)):
    user_id = services.login(conn, body.phone, body.password)
    return {"message": "로그인 성공", "user_id": user_id}
