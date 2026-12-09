import pymysql
from fastapi import HTTPException

from app import crud
from app.schemas import UserCreate
from app.security import hash_password, verify_password

def signup(conn, data: UserCreate) -> int:
    try:
        return crud.create_user(conn, data.name, data.phone, hash_password(data.password))
    except pymysql.err.IntegrityError:
        conn.rollback()    # 실패한 INSERT를 취소해 연결을 깨끗하게 돌려놓음
        raise HTTPException(status_code=409, detail="이미 가입된 휴대폰 번호입니다.")

def get_user_or_404(conn, user_id: int) -> dict:
    user = crud.get_user(conn, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="회원을 찾을 수 없습니다.")
    return user

def check_password(conn, user_id: int, password: str) -> None:
    hashed = crud.get_password_hash(conn, user_id)
    if hashed is None:
        raise HTTPException(status_code=404, detail="회원을 찾을 수 없습니다.")
    if not verify_password(password, hashed):
        raise HTTPException(status_code=401, detail="비밀번호가 일치하지 않습니다.")

def change_password(conn, user_id: int, current_pw: str, new_pw: str) -> None:
    check_password(conn, user_id, current_pw)
    if current_pw == new_pw:
        raise HTTPException(status_code=400, detail="새 비밀번호가 현재 비밀번호와 같습니다.")
    crud.update_password(conn, user_id, hash_password(new_pw))

def withdraw(conn, user_id: int, password: str) -> None:
    check_password(conn, user_id, password)
    crud.delete_user(conn, user_id)

# ---- [실습 과제 5] v2에 1·3·4번 추가 — 업무 규칙 -------------------------
def change_name(conn, user_id: int, password: str, new_name: str) -> None:     # 과제 1
    check_password(conn, user_id, password)
    crud.update_name(conn, user_id, new_name)

def get_user_by_phone_or_404(conn, phone: str) -> dict:                       # 과제 3
    user = crud.get_user_by_phone(conn, phone)
    if user is None:
        raise HTTPException(status_code=404, detail="회원을 찾을 수 없습니다.")
    return user

def login(conn, phone: str, password: str) -> int:                            # 과제 4
    row = crud.get_login_info(conn, phone)
    # 없는 번호와 틀린 비밀번호를 같은 문구로 막음 (어느 쪽이 틀렸는지 알려 주지 않기)
    if row is None or not verify_password(password, row["password"]):
        raise HTTPException(status_code=401, detail="휴대폰 번호 또는 비밀번호가 일치하지 않습니다.")
    return row["id"]
