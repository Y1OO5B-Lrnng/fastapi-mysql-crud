"""
[LAB 1] 데이터베이스 연결과 메모 CRUD API
=====================================================================
목표
  - SQLAlchemy 로 DB 에 연결하고, 파이썬 클래스(모델)로 테이블을 정의한다.
  - Pydantic 스키마로 '요청에 들어올 데이터 모양'을 검증한다.
  - Depends(get_db) 로 요청마다 DB 세션을 열고 닫는다.
  - 메모 CRUD:  POST 생성 / GET 조회 / PUT 수정 / DELETE 삭제

DB 선택
  기본값은 파일 하나로 동작하는 SQLite(memo.db) 입니다. 설치할 것이 없습니다.
  MySQL 을 쓰려면 실행 전에 환경 변수를 지정하세요. (DB 와 계정은 미리 만들어 둡니다)
    PowerShell:  $env:DATABASE_URL = "mysql+pymysql://funcoding:funcoding@localhost/my_memo_app"
    mac/Linux :  export DATABASE_URL="mysql+pymysql://funcoding:funcoding@localhost/my_memo_app"

실행
  uvicorn main:app --reload   →  http://127.0.0.1:8000/docs 에서 직접 호출해 보기
점검
  python check_lab.py
=====================================================================
"""
import os

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ConfigDict
from sqlalchemy import Column, Integer, String, create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

app = FastAPI(title="마이 메모 앱")
templates = Jinja2Templates(directory="templates")

# ---------------------------------------------------------------
# DB 연결 설정 (완성되어 있음)
#   engine       : DB 와 실제로 통신하는 객체 (연결 풀 관리)
#   SessionLocal : 요청마다 '작업 단위(세션)'를 만들어 주는 공장
#   Base         : 모든 모델 클래스의 부모. Base 를 상속하면 테이블이 된다
# ---------------------------------------------------------------
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./memo.db")
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# ---------------------------------------------------------------
# [STEP 1] 모델: memo 테이블
# ---------------------------------------------------------------
class Memo(Base):
    __tablename__ = "memo"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(100))
    content = Column(String(1000))

# ---------------------------------------------------------------
# [STEP 2] 스키마: 요청/응답 데이터의 모양 (Pydantic)
# ---------------------------------------------------------------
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

# 정의한 모델대로 테이블 생성 (이미 있으면 그대로 둠)
Base.metadata.create_all(bind=engine)

# ---------------------------------------------------------------
# [STEP 3] DB 세션 의존성
# ---------------------------------------------------------------
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ---------------------------------------------------------------
# [STEP 4] 메모 생성   POST /memos/   body: {"title": "...", "content": "..."}
# ---------------------------------------------------------------
@app.post("/memos/", response_model=MemoOut)
def create_memo(memo: MemoCreate, db: Session = Depends(get_db)):
    new_memo = Memo(title=memo.title, content=memo.content)
    db.add(new_memo)
    db.commit()
    db.refresh(new_memo)
    return new_memo

# ---------------------------------------------------------------
# [STEP 5] 메모 목록   GET /memos/
# ---------------------------------------------------------------
@app.get("/memos/", response_model=list[MemoOut])
def list_memos(q: str | None = None, db: Session = Depends(get_db)):
    query = db.query(Memo)
    # 도전 과제: ?q=회의 → 제목에 q 가 들어간 메모만
    if q:
        query = query.filter(Memo.title.contains(q))
    return query.all()

# ---------------------------------------------------------------
# [도전 과제] 메모 단건 조회   GET /memos/{memo_id}   (없으면 404)
# ---------------------------------------------------------------
@app.get("/memos/{memo_id}", response_model=MemoOut)
def read_memo(memo_id: int, db: Session = Depends(get_db)):
    db_memo = db.query(Memo).filter(Memo.id == memo_id).first()
    if db_memo is None:
        raise HTTPException(status_code=404, detail="메모를 찾을 수 없습니다")
    return db_memo

# ---------------------------------------------------------------
# [STEP 6] 메모 수정   PUT /memos/{memo_id}   body: {"title": "..."} (일부만 보내도 됨)
# ---------------------------------------------------------------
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

# ---------------------------------------------------------------
# [STEP 7] 메모 삭제   DELETE /memos/{memo_id}
# ---------------------------------------------------------------
@app.delete("/memos/{memo_id}")
def delete_memo(memo_id: int, db: Session = Depends(get_db)):
    db_memo = db.query(Memo).filter(Memo.id == memo_id).first()
    if db_memo is None:
        raise HTTPException(status_code=404, detail="메모를 찾을 수 없습니다")
    db.delete(db_memo)
    db.commit()
    return {"message": "메모가 삭제되었습니다"}

# ---------------------------------------------------------------
# LAB 0 에서 만든 경로 (완성되어 있음)
# ---------------------------------------------------------------
@app.get("/")
async def read_root(request: Request):
    return templates.TemplateResponse(request, "home.html", {"app_name": "마이 메모 앱"})

@app.get("/about")
async def about():
    return {"message": "이것은 마이 메모 앱의 소개 페이지입니다."}
