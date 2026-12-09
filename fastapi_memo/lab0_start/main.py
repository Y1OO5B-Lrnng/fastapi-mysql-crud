"""
[LAB 0] FastAPI 시작하기 — 첫 웹 서버와 첫 페이지
=====================================================================
목표
  - FastAPI 앱 객체를 만들고 '경로(URL) → 함수' 를 연결(라우팅)한다.
  - JSON 을 돌려주는 API 와, HTML 페이지(Jinja2 템플릿)를 돌려주는 경로를 구분한다.
  - 경로 매개변수(/hello/{name})와 쿼리 매개변수(?age=20)를 받아 본다.

실행 (이 폴더 안에서)
  uvicorn main:app --reload
    main  = main.py 파일,  app = 그 안의 FastAPI 객체,  --reload = 저장하면 자동 재시작
  브라우저:  http://127.0.0.1:8000/        홈 페이지
             http://127.0.0.1:8000/about   JSON 응답
             http://127.0.0.1:8000/docs    자동 생성되는 API 문서(Swagger UI)

점검
  python check_lab.py
=====================================================================
"""
from datetime import date

from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates

# FastAPI 앱 객체: 이 객체에 경로들을 등록합니다. uvicorn 은 이 객체를 실행합니다.
app = FastAPI(title="마이 메모 앱")

# templates 폴더의 HTML 파일을 Jinja2 문법으로 채워서 돌려주는 도우미
templates = Jinja2Templates(directory="templates")

# ---------------------------------------------------------------
# [STEP 1] JSON 을 돌려주는 API
# ---------------------------------------------------------------
@app.get("/about")
async def about():
    return {"message": "이것은 마이 메모 앱의 소개 페이지입니다."}

# ---------------------------------------------------------------
# [STEP 2] HTML 페이지를 돌려주는 경로
# ---------------------------------------------------------------
@app.get("/")
async def read_root(request: Request):
    # 도전 과제: 오늘 날짜를 파이썬에서 넘김 → home.html 의 {{ today }}
    return templates.TemplateResponse(
        request, "home.html", {"app_name": "마이 메모 앱", "today": date.today().isoformat()}
    )

# ---------------------------------------------------------------
# [STEP 3] 경로 매개변수 + 쿼리 매개변수
# ---------------------------------------------------------------
@app.get("/hello/{name}")
async def hello(name: str, age: int | None = None):
    return {"greeting": f"안녕하세요, {name}님!", "age": age}

# ---------------------------------------------------------------
# [도전 과제] 서버 상태 확인
#   GET /health  →  {"status": "ok"}
# ---------------------------------------------------------------
@app.get("/health")
async def health():
    return {"status": "ok"}
