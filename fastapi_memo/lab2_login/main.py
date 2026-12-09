"""
[LAB 2] 회원가입 · 로그인 · 로그아웃 (비밀번호 해시 + 세션)
=====================================================================
목표
  - 비밀번호를 그대로 저장하지 않고 bcrypt '해시'로 저장한다.
  - 로그인에 성공하면 서버가 세션에 username 을 기록하고,
    브라우저는 세션 쿠키를 받아 다음 요청부터 자동으로 함께 보낸다.
  - HTTPException 으로 401(인증 실패) 같은 상태 코드를 돌려준다.

새로 쓰는 것
  passlib(bcrypt)            : 비밀번호 해시/검증
  SessionMiddleware          : 서명된 쿠키에 세션 데이터를 저장 (itsdangerous 필요)
  request.session["key"]     : 세션 읽기/쓰기 (dict 처럼 사용)

실행
  uvicorn main:app --reload  →  /docs 에서 signup → login → me → logout 순서로 호출
  (Swagger UI 는 같은 브라우저라 쿠키가 자동으로 유지됩니다)
점검
  python check_lab.py
=====================================================================
"""
import os

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.templating import Jinja2Templates
from passlib.context import CryptContext
from pydantic import BaseModel, ConfigDict
from sqlalchemy import Column, Integer, String, create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker
from starlette.middleware.sessions import SessionMiddleware

app = FastAPI(title="마이 메모 앱")
templates = Jinja2Templates(directory="templates")

# ---------------------------------------------------------------
# [STEP 1] 세션 미들웨어 등록
# ---------------------------------------------------------------
SECRET_KEY = os.getenv("SECRET_KEY", "change-this-secret-key")
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)

# ---------------------------------------------------------------
# [STEP 2] 비밀번호 해시 도우미
# ---------------------------------------------------------------
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

# DB 연결 (LAB 1 과 동일)
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./memo.db")
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# ---------------------------------------------------------------
# [STEP 3] User 모델과 스키마
# ---------------------------------------------------------------
class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(100), unique=True, index=True)
    email = Column(String(200))
    hashed_password = Column(String(512))

class UserCreate(BaseModel):
    username: str
    email: str
    password: str

class UserLogin(BaseModel):
    username: str
    password: str

# 메모 모델과 스키마 (LAB 1 과 동일)
class Memo(Base):
    __tablename__ = "memo"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(100))
    content = Column(String(1000))

class MemoCreate(BaseModel):
    title: str
    content: str

class MemoUpdate(BaseModel):
    title: str | None = None
    content: str | None = None

class MemoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    content: str

Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ---------------------------------------------------------------
# [STEP 4] 회원가입   POST /signup   body: {"username", "email", "password"}
# ---------------------------------------------------------------
@app.post("/signup")
def signup(signup_data: UserCreate, db: Session = Depends(get_db)):
    hashed = get_password_hash(signup_data.password)
    # 도전 과제: username 앞뒤 공백을 지우고 저장
    new_user = User(username=signup_data.username.strip(), email=signup_data.email,
                    hashed_password=hashed)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return {"message": "Account created successfully", "user_id": new_user.id}

# ---------------------------------------------------------------
# [STEP 5] 로그인   POST /login   body: {"username", "password"}
# ---------------------------------------------------------------
@app.post("/login")
def login(request: Request, signin_data: UserLogin, db: Session = Depends(get_db)):
    # 도전 과제: 가입 때 strip() 했으니 로그인도 같은 기준으로 찾음
    user = db.query(User).filter(User.username == signin_data.username.strip()).first()
    if user and verify_password(signin_data.password, user.hashed_password):
        request.session["username"] = user.username
        return {"message": "Logged in successfully"}
    raise HTTPException(status_code=401, detail="Invalid credentials")

# ---------------------------------------------------------------
# [STEP 6] 로그아웃   POST /logout
# ---------------------------------------------------------------
@app.post("/logout")
async def logout(request: Request):
    request.session.pop("username", None)
    return {"message": "Logged out successfully"}

# ---------------------------------------------------------------
# [STEP 7] 내 정보   GET /me   (로그인 상태 확인용)
# ---------------------------------------------------------------
@app.get("/me")
async def me(request: Request):
    username = request.session.get("username")
    if username is None:
        raise HTTPException(status_code=401, detail="Not authorized")
    return {"username": username}

# ---------------------------------------------------------------
# 메모 CRUD (LAB 1 과 동일 · 아직 로그인과 연결되지 않음 → LAB 3)
# ---------------------------------------------------------------
@app.post("/memos/", response_model=MemoOut)
def create_memo(memo: MemoCreate, db: Session = Depends(get_db)):
    new_memo = Memo(title=memo.title, content=memo.content)
    db.add(new_memo)
    db.commit()
    db.refresh(new_memo)
    return new_memo

@app.get("/memos/", response_model=list[MemoOut])
def list_memos(db: Session = Depends(get_db)):
    return db.query(Memo).all()

@app.put("/memos/{memo_id}", response_model=MemoOut)
def update_memo(memo_id: int, memo: MemoUpdate, db: Session = Depends(get_db)):
    db_memo = db.query(Memo).filter(Memo.id == memo_id).first()
    if db_memo is None:
        raise HTTPException(status_code=404, detail="메모를 찾을 수 없습니다")
    if memo.title is not None:
        db_memo.title = memo.title
    if memo.content is not None:
        db_memo.content = memo.content
    db.commit()
    db.refresh(db_memo)
    return db_memo

@app.delete("/memos/{memo_id}")
def delete_memo(memo_id: int, db: Session = Depends(get_db)):
    db_memo = db.query(Memo).filter(Memo.id == memo_id).first()
    if db_memo is None:
        raise HTTPException(status_code=404, detail="메모를 찾을 수 없습니다")
    db.delete(db_memo)
    db.commit()
    return {"message": "메모가 삭제되었습니다"}

@app.get("/")
async def read_root(request: Request):
    return templates.TemplateResponse(request, "home.html", {"app_name": "마이 메모 앱"})

@app.get("/about")
async def about():
    return {"message": "이것은 마이 메모 앱의 소개 페이지입니다."}
