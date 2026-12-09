from typing import List

from fastapi import APIRouter, Depends

from app import crud, services
from app.database import get_db
from app.schemas import MessageOut, PasswordUpdate, UserCreate, UserDelete, UserOut

router = APIRouter(prefix="/api/users", tags=["회원 API"])

@router.post("", response_model=UserOut, status_code=201, summary="회원가입")
def api_signup(user: UserCreate, conn=Depends(get_db)):
    new_id = services.signup(conn, user)
    return crud.get_user(conn, new_id)

@router.get("", response_model=List[UserOut], summary="회원 목록 조회")
def api_get_users(conn=Depends(get_db)):
    return crud.get_users(conn)

# ---- [실습 과제 5] 3번 휴대폰으로 회원 찾기 — /{user_id}보다 위에 둬야 함 ----
from fastapi import Query

from app.schemas import PHONE_PATTERN

@router.get("/search", response_model=UserOut, summary="휴대폰으로 회원 찾기")
def api_search_user(
    phone: str = Query(..., pattern=PHONE_PATTERN, examples=["010-1234-5678"]),
    conn=Depends(get_db),
):
    return services.get_user_by_phone_or_404(conn, phone)

@router.get("/{user_id}", response_model=UserOut, summary="회원 상세 조회")
def api_get_user(user_id: int, conn=Depends(get_db)):
    return services.get_user_or_404(conn, user_id)

@router.put("/{user_id}/password", response_model=MessageOut, summary="비밀번호 수정")
def api_change_password(user_id: int, body: PasswordUpdate, conn=Depends(get_db)):
    services.change_password(conn, user_id, body.current_password, body.new_password)
    return {"message": "비밀번호가 변경되었습니다."}

@router.delete("/{user_id}", response_model=MessageOut, summary="회원 탈퇴")
def api_withdraw(user_id: int, body: UserDelete, conn=Depends(get_db)):
    services.withdraw(conn, user_id, body.password)
    return {"message": "회원 탈퇴가 완료되었습니다."}

# ---- [실습 과제 5] 1번 이름 수정 ---------------------------------------
from app.schemas import NameUpdate

@router.put("/{user_id}/name", response_model=MessageOut, summary="이름 수정")
def api_change_name(user_id: int, body: NameUpdate, conn=Depends(get_db)):
    services.change_name(conn, user_id, body.password, body.new_name)
    return {"message": "이름이 변경되었습니다."}
