import os
from contextlib import asynccontextmanager
from datetime import datetime
from typing import List

import bcrypt
import pymysql
from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field, ValidationError

# ---------------------------------------------------------------------
# STEP 1. DB 접속 정보
# ---------------------------------------------------------------------
DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 3306,
    "user": "root",
    "password": os.getenv("DB_PASSWORD", ""),    # 비밀번호는 환경변수로 받게 함
    "database": "fastapi_db",
    "charset": "utf8mb4",
    "cursorclass": pymysql.cursors.DictCursor,
}

def get_connection():
    return pymysql.connect(**DB_CONFIG)    # **로 dict를 키=값 인자로 풀어 넘김

# ---------------------------------------------------------------------
# STEP 2. DB와 user 테이블 만들기 (서버 시작 시 자동 실행)
# ---------------------------------------------------------------------
CREATE_USER_TABLE = """
CREATE TABLE IF NOT EXISTS user (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    name       VARCHAR(50)  NOT NULL,
    phone      VARCHAR(13)  NOT NULL UNIQUE,
    password   VARCHAR(255) NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
)
"""

def init_db():
    config = {k: v for k, v in DB_CONFIG.items() if k != "database"}   # DB가 아직 없을 수 있어서 database 빼고 접속
    with pymysql.connect(**config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS {DB_CONFIG['database']} "
                "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        conn.commit()

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(CREATE_USER_TABLE)
        conn.commit()

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()      # 서버가 켜질 때 1번 실행
    yield

app = FastAPI(title="회원 관리 v1", lifespan=lifespan)
templates = Jinja2Templates(directory="templates")

# ---------------------------------------------------------------------
# STEP 3. 비밀번호 암호화 (bcrypt)
# ---------------------------------------------------------------------
def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")    # bcrypt는 bytes만 받아서 encode, DB엔 문자열로 넣으려고 decode

def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))

# ---------------------------------------------------------------------
# STEP 4. Pydantic 모델 (요청 검증 / 응답 형식)
# ---------------------------------------------------------------------
PHONE_PATTERN = r"^010-\d{4}-\d{4}$"   # 010-1234-5678 형식만 허용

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

# ---------------------------------------------------------------------
# STEP 5. DB 함수 (SQL 직접 작성)
# ---------------------------------------------------------------------
#  📌 공통 패턴
#    with get_connection() as conn:          ← 블록이 끝나면 연결 자동 종료
#            cur.execute("SQL ... %s", (값,))  ← 값은 반드시 %s 로! (SQL 인젝션 방지)
#            결과 = cur.fetchone() / cur.fetchall()
#        conn.commit()                       ← INSERT/UPDATE/DELETE만 필요
#
#  ⚠️ 값이 1개일 때 튜플은 (user_id,) 처럼 쉼표 필수!
# ---------------------------------------------------------------------
def db_create_user(name: str, phone: str, hashed_pw: str) -> int:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO user (name, phone, password) VALUES (%s, %s, %s)",
                (name, phone, hashed_pw),
            )
            new_id = cur.lastrowid    # AUTO_INCREMENT로 받은 새 회원 id
        conn.commit()
    return new_id

def db_get_users() -> list:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, name, phone, created_at FROM user ORDER BY id DESC")
            return cur.fetchall()

def db_get_user(user_id: int):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, name, phone, created_at FROM user WHERE id = %s", (user_id,))
            return cur.fetchone()

def db_get_password_hash(user_id: int):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT password FROM user WHERE id = %s", (user_id,))
            row = cur.fetchone()
            return row["password"] if row else None

def db_update_password(user_id: int, hashed_pw: str) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE user SET password = %s WHERE id = %s", (hashed_pw, user_id))
        conn.commit()

def db_delete_user(user_id: int) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM user WHERE id = %s", (user_id,))
        conn.commit()

# ---------------------------------------------------------------------
# STEP 6. 업무 로직 (API와 HTML 화면이 함께 사용)
#   문제가 있으면 raise HTTPException(status_code=..., detail="...")
# ---------------------------------------------------------------------
def signup(data: UserCreate) -> int:
    try:
        return db_create_user(data.name, data.phone, hash_password(data.password))
    except pymysql.err.IntegrityError:    # phone UNIQUE 위반 = 중복 가입
        raise HTTPException(status_code=409, detail="이미 가입된 휴대폰 번호입니다.")

def check_password(user_id: int, password: str) -> None:
    hashed = db_get_password_hash(user_id)
    if hashed is None:
        raise HTTPException(status_code=404, detail="회원을 찾을 수 없습니다.")
    if not verify_password(password, hashed):
        raise HTTPException(status_code=401, detail="비밀번호가 일치하지 않습니다.")

def change_password(user_id: int, current_pw: str, new_pw: str) -> None:
    check_password(user_id, current_pw)
    if current_pw == new_pw:
        raise HTTPException(status_code=400, detail="새 비밀번호가 현재 비밀번호와 같습니다.")
    db_update_password(user_id, hash_password(new_pw))

def withdraw(user_id: int, password: str) -> None:
    check_password(user_id, password)
    db_delete_user(user_id)

# =====================================================================
# STEP 7. JSON API (Postman으로 테스트)
# =====================================================================
#  | 기능        | 메서드 | 주소                          | 요청 바디          | 성공 응답
#  | 회원가입    | POST   | /api/users                    | UserCreate         | 201 + UserOut
#  | 목록 조회   | GET    | /api/users                    | -                  | 200 + List[UserOut]
#  | 상세 조회   | GET    | /api/users/{user_id}          | -                  | 200 + UserOut (없으면 404)
#  | 비번 수정   | PUT    | /api/users/{user_id}/password | PasswordUpdate     | 200 + {"message": ...}
#  | 회원 탈퇴   | DELETE | /api/users/{user_id}          | UserDelete         | 200 + {"message": ...}
# =====================================================================
@app.post("/api/users", response_model=UserOut, status_code=201)
def api_signup(user: UserCreate):
    new_id = signup(user)
    return db_get_user(new_id)

@app.get("/api/users", response_model=List[UserOut])
def api_get_users():
    return db_get_users()

# ---- [실습 과제 3] 휴대폰으로 회원 찾기 (교안 9장) ----------------------
# 아래 /api/users/{user_id}보다 위에 둬야 함 (아래에 두면 search를 user_id로 받아서 422)
from fastapi import Query

def db_get_user_by_phone(phone: str):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, name, phone, created_at FROM user WHERE phone = %s", (phone,))
            return cur.fetchone()

@app.get("/api/users/search", response_model=UserOut)
def api_search_user(phone: str = Query(..., pattern=PHONE_PATTERN, examples=["010-1234-5678"])):
    user = db_get_user_by_phone(phone)
    if user is None:
        raise HTTPException(status_code=404, detail="회원을 찾을 수 없습니다.")
    return user

@app.get("/api/users/{user_id}", response_model=UserOut)
def api_get_user(user_id: int):
    user = db_get_user(user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="회원을 찾을 수 없습니다.")
    return user

@app.put("/api/users/{user_id}/password")
def api_change_password(user_id: int, body: PasswordUpdate):
    change_password(user_id, body.current_password, body.new_password)
    return {"message": "비밀번호가 변경되었습니다."}

@app.delete("/api/users/{user_id}")
def api_withdraw(user_id: int, body: UserDelete):
    withdraw(user_id, body.password)
    return {"message": "회원 탈퇴가 완료되었습니다."}

# =====================================================================
# STEP 8. HTML 화면
# =====================================================================
#  📌 HTML <form>은 GET/POST만 보낼 수 있습니다.
#     → 비밀번호 수정·탈퇴도 POST + 별도 주소(/password, /delete)로 받습니다.
#  📌 폼 데이터는 Form(...)으로 받습니다. (python-multipart 설치 필요)
#     input의 name 속성 = 함수 매개변수 이름
#  📌 처리 성공 후에는 RedirectResponse(주소, status_code=303)
#     → POST 후 GET으로 이동 (새로고침해도 중복 전송 안 됨, PRG 패턴)
#  📌 템플릿에 넘기는 값
#     index.html  : users(목록), msg
#     signup.html : error, form({"name":..., "phone":...} 입력값 유지용)
#     detail.html : user, msg, error
# =====================================================================
MESSAGES = {
    "signup": "회원가입이 완료되었습니다.",
    "deleted": "회원 탈퇴가 완료되었습니다.",
    "password": "비밀번호가 변경되었습니다.",
}

FIELD_ERRORS = {
    "name": "이름은 1~50자로 입력하세요.",
    "phone": "휴대폰 번호는 010-1234-5678 형식으로 입력하세요.",
    "password": "비밀번호는 8~20자로 입력하세요.",
    "new_password": "새 비밀번호는 8~20자로 입력하세요.",
}

def validation_message(e: ValidationError) -> str:
    """Pydantic 검증 에러 → 화면에 보여줄 한글 메시지 (완성본 제공)"""
    field = e.errors()[0]["loc"][0]
    return FIELD_ERRORS.get(field, "입력값을 확인하세요.")

@app.get("/")
def page_index(request: Request, msg: str = ""):
    return templates.TemplateResponse(
        request, "index.html", {"users": db_get_users(), "msg": MESSAGES.get(msg, "")}
    )

@app.get("/signup")
def page_signup_form(request: Request):
    return templates.TemplateResponse(request, "signup.html", {"error": "", "form": {}})

@app.post("/signup")
def page_signup(
    request: Request,
    name: str = Form(...),
    phone: str = Form(...),
    password: str = Form(...),
):
    form = {"name": name, "phone": phone}
    try:
        signup(UserCreate(name=name, phone=phone, password=password))
    except ValidationError as e:
        return templates.TemplateResponse(
            request, "signup.html", {"error": validation_message(e), "form": form}, status_code=400
        )
    except HTTPException as e:
        return templates.TemplateResponse(
            request, "signup.html", {"error": e.detail, "form": form}, status_code=e.status_code
        )
    return RedirectResponse("/?msg=signup", status_code=303)

def render_detail(request: Request, user_id: int, msg: str = "", error: str = "", status_code: int = 200):
    user = db_get_user(user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="회원을 찾을 수 없습니다.")
    return templates.TemplateResponse(
        request, "detail.html", {"user": user, "msg": msg, "error": error}, status_code=status_code
    )

@app.get("/users/{user_id}")
def page_detail(request: Request, user_id: int, msg: str = ""):
    return render_detail(request, user_id, msg=MESSAGES.get(msg, ""))

@app.post("/users/{user_id}/password")
def page_change_password(
    request: Request,
    user_id: int,
    current_password: str = Form(...),
    new_password: str = Form(...),
):
    try:
        body = PasswordUpdate(current_password=current_password, new_password=new_password)
        change_password(user_id, body.current_password, body.new_password)
    except ValidationError as e:
        return render_detail(request, user_id, error=validation_message(e), status_code=400)
    except HTTPException as e:
        if e.status_code == 404:
            raise
        return render_detail(request, user_id, error=e.detail, status_code=e.status_code)
    return RedirectResponse(f"/users/{user_id}?msg=password", status_code=303)

@app.post("/users/{user_id}/delete")
def page_withdraw(request: Request, user_id: int, password: str = Form(...)):
    try:
        withdraw(user_id, password)
    except HTTPException as e:
        if e.status_code == 404:
            raise
        return render_detail(request, user_id, error=e.detail, status_code=e.status_code)
    return RedirectResponse("/?msg=deleted", status_code=303)

# =====================================================================
# 교안 9장 실습 과제 (1·2·4번. 3번은 STEP 7 상세 조회 바로 위)
#   2번(휴대폰 가리기)은 templates/index.html 에서 함
# =====================================================================

# ---- [실습 과제 1] 이름 수정 — API + 상세 화면 폼 ---------------------
class NameUpdate(BaseModel):            # 이름 수정 요청. 비밀번호 수정처럼 본인 확인용 password 받음
    password: str
    new_name: str = Field(..., min_length=1, max_length=50, examples=["홍길순"])

def db_update_name(user_id: int, new_name: str) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE user SET name = %s WHERE id = %s", (new_name, user_id))
        conn.commit()

def change_name(user_id: int, password: str, new_name: str) -> None:
    check_password(user_id, password)   # 없는 회원 404, 비밀번호 틀림 401 은 비밀번호 수정과 같음
    db_update_name(user_id, new_name)

@app.put("/api/users/{user_id}/name")
def api_change_name(user_id: int, body: NameUpdate):
    change_name(user_id, body.password, body.new_name)
    return {"message": "이름이 변경되었습니다."}

MESSAGES["name"] = "이름이 변경되었습니다."              # 원래 딕셔너리는 그대로 두고 키만 추가
FIELD_ERRORS["new_name"] = "새 이름은 1~50자로 입력하세요."

@app.post("/users/{user_id}/name")
def page_change_name(
    request: Request,
    user_id: int,
    new_name: str = Form(...),
    password: str = Form(...),
):
    # 8-6 비밀번호 수정 처리와 같은 모양
    try:
        body = NameUpdate(password=password, new_name=new_name)
        change_name(user_id, body.password, body.new_name)
    except ValidationError as e:
        return render_detail(request, user_id, error=validation_message(e), status_code=400)
    except HTTPException as e:
        if e.status_code == 404:
            raise
        return render_detail(request, user_id, error=e.detail, status_code=e.status_code)
    return RedirectResponse(f"/users/{user_id}?msg=name", status_code=303)

# ---- [실습 과제 4] 로그인 확인 API ------------------------------------
class LoginRequest(BaseModel):
    phone: str
    password: str

def db_get_login_info(phone: str):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, password FROM user WHERE phone = %s", (phone,))
            return cur.fetchone()

def login(phone: str, password: str) -> int:
    row = db_get_login_info(phone)
    # 없는 번호와 틀린 비밀번호를 같은 문구로 막음 (어느 쪽이 틀렸는지 알려 주지 않기)
    if row is None or not verify_password(password, row["password"]):
        raise HTTPException(status_code=401, detail="휴대폰 번호 또는 비밀번호가 일치하지 않습니다.")
    return row["id"]

@app.post("/api/login")
def api_login(body: LoginRequest):
    user_id = login(body.phone, body.password)
    return {"message": "로그인 성공", "user_id": user_id}
