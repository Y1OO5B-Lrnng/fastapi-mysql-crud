from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import init_db
from app.routers import api_users, pages

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(title="회원 관리 v2", lifespan=lifespan)

app.include_router(api_users.router)
app.include_router(pages.router)

# ---- [실습 과제 5] 4번 로그인 라우터 등록 (routers/auth.py 새 파일) --------
from app.routers import auth

app.include_router(auth.router)
