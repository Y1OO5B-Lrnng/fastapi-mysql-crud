import os
from contextlib import asynccontextmanager
from datetime import datetime
from typing import List

import pymysql
from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field, ValidationError

# ---------------------------------------------------------------------
# STEP 1. DB 접속 정보  (회원 관리 v1과 동일)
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
    return pymysql.connect(**DB_CONFIG)

# ---------------------------------------------------------------------
# STEP 2. product 테이블 만들기 (서버 시작 시 자동 실행)
# ---------------------------------------------------------------------
CREATE_PRODUCT_TABLE = """
CREATE TABLE IF NOT EXISTS product (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    code        VARCHAR(7)   NOT NULL UNIQUE,
    name        VARCHAR(100) NOT NULL,
    price       INT          NOT NULL,
    stock       INT          NOT NULL DEFAULT 0,
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at  DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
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
            cur.execute(CREATE_PRODUCT_TABLE)
        conn.commit()

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(title="상품 재고 관리 v1", lifespan=lifespan)
templates = Jinja2Templates(directory="templates")

# ---------------------------------------------------------------------
# STEP 3. 화면 표시용 함수 (Jinja2 필터)
# ---------------------------------------------------------------------
#  📌 필터 : 템플릿에서 {{ 값|필터이름 }} 으로 값을 가공해서 출력
#     templates.env.filters["won"] = format_won  로 등록하면
#     {{ p.price|won }}  →  format_won(p.price) 결과가 출력됩니다.
# ---------------------------------------------------------------------
LOW_STOCK = 10   # 이 수량 미만이면 "부족"

def format_won(value: int) -> str:
    return f"{value:,}원"

def stock_status(stock: int) -> str:
    if stock <= 0:
        return "품절"
    if stock < LOW_STOCK:
        return "부족"
    return "정상"

# 템플릿에서 {{ p.price|won }}, {{ p.stock|stock_status }} 로 사용 (완성본 제공)
templates.env.filters["won"] = format_won
templates.env.filters["stock_status"] = stock_status

# ---------------------------------------------------------------------
# STEP 4. 상품 코드 정규식 + Pydantic 모델
# ---------------------------------------------------------------------
# CODE_PATTERN = r""
CODE_PATTERN = r"^[A-Z]{2}-\d{4}$"

class ProductCreate(BaseModel):
    code: str = Field(..., pattern=CODE_PATTERN)
    name: str = Field(..., min_length=1, max_length=100)
    price: int = Field(..., ge=0, le=10_000_000)
    stock: int = Field(0, ge=0, le=100_000)

class ProductOut(BaseModel):
    id: int
    code: str
    name: str
    price: int
    stock: int
    created_at: datetime
    updated_at: datetime

class PriceUpdate(BaseModel):
    price: int = Field(..., ge=0, le=10_000_000)

class StockChange(BaseModel):
    quantity: int = Field(..., ge=1, le=10_000)

# ---------------------------------------------------------------------
# STEP 5. DB 함수 (SQL 직접 작성)
# ---------------------------------------------------------------------
#  📌 공통 패턴 (회원 관리 v1과 동일)
#    with get_connection() as conn:
#        with conn.cursor() as cur:
#            cur.execute("SQL ... %s", (값,))
#        conn.commit()                      ← INSERT/UPDATE/DELETE만
#
#  📌 SELECT 컬럼 목록은 아래 상수를 f-string으로 사용하세요.
#     cur.execute(f"SELECT {SELECT_COLUMNS} FROM product WHERE id = %s", (product_id,))
# ---------------------------------------------------------------------
SELECT_COLUMNS = "id, code, name, price, stock, created_at, updated_at"

def db_create_product(code: str, name: str, price: int, stock: int) -> int:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO product (code, name, price, stock) VALUES (%s, %s, %s, %s)",
                (code, name, price, stock),
            )
            new_id = cur.lastrowid
        conn.commit()
    return new_id

def db_get_products(keyword: str = "") -> list:
    like = f"%{keyword}%"
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT {SELECT_COLUMNS} FROM product "
                "WHERE name LIKE %s OR code LIKE %s ORDER BY id DESC",
                (like, like),
            )
            return cur.fetchall()

def db_get_product(product_id: int):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT {SELECT_COLUMNS} FROM product WHERE id = %s", (product_id,))
            return cur.fetchone()

def db_update_price(product_id: int, price: int) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE product SET price = %s WHERE id = %s", (price, product_id))
        conn.commit()

def db_increase_stock(product_id: int, quantity: int) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE product SET stock = stock + %s WHERE id = %s", (quantity, product_id))
        conn.commit()

def db_decrease_stock(product_id: int, quantity: int) -> int:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE product SET stock = stock - %s WHERE id = %s AND stock >= %s",
                (quantity, product_id, quantity),
            )
            count = cur.rowcount
        conn.commit()
    return count

def db_delete_product(product_id: int) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM product WHERE id = %s", (product_id,))
        conn.commit()

# ---------------------------------------------------------------------
# STEP 6. 업무 로직 (API와 HTML 화면이 함께 사용)
#   문제가 있으면 raise HTTPException(status_code=..., detail="...")
# ---------------------------------------------------------------------
def create_product(data: ProductCreate) -> int:
    try:
        return db_create_product(data.code, data.name, data.price, data.stock)
    except pymysql.err.IntegrityError:
        raise HTTPException(status_code=409, detail="이미 등록된 상품 코드입니다.")

def get_product_or_404(product_id: int) -> dict:
    product = db_get_product(product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="상품을 찾을 수 없습니다.")
    return product

def change_price(product_id: int, price: int) -> None:
    product = get_product_or_404(product_id)
    if product["price"] == price:
        raise HTTPException(status_code=400, detail="현재 가격과 같습니다.")
    db_update_price(product_id, price)

def stock_in(product_id: int, quantity: int) -> None:
    get_product_or_404(product_id)
    db_increase_stock(product_id, quantity)

def stock_out(product_id: int, quantity: int) -> None:
    product = get_product_or_404(product_id)
    if db_decrease_stock(product_id, quantity) == 0:
        raise HTTPException(status_code=400, detail=f"재고가 부족합니다. (현재 재고: {product['stock']}개)")

def delete_product(product_id: int) -> None:
    product = get_product_or_404(product_id)
    if product["stock"] > 0:
        raise HTTPException(status_code=400, detail="재고가 남아 있는 상품은 삭제할 수 없습니다.")
    db_delete_product(product_id)

# =====================================================================
# STEP 7. JSON API (Postman으로 테스트)
# =====================================================================
#  | 기능      | 메서드 | 주소                                  | 요청 바디      | 성공 응답
#  | 등록      | POST   | /api/products                         | ProductCreate  | 201 + ProductOut
#  | 목록·검색 | GET    | /api/products?q=키보드                | -              | 200 + List[ProductOut]
#  | 상세      | GET    | /api/products/{product_id}            | -              | 200 + ProductOut / 404
#  | 가격 수정 | PUT    | /api/products/{product_id}/price      | PriceUpdate    | 200 + ProductOut
#  | 입고      | POST   | /api/products/{product_id}/stock-in   | StockChange    | 200 + ProductOut
#  | 출고      | POST   | /api/products/{product_id}/stock-out  | StockChange    | 200 + ProductOut
#  | 삭제      | DELETE | /api/products/{product_id}            | -              | 200 + {"message": ...}
#
#  📌 수정·입고·출고 후에는 db_get_product(product_id)로 "바뀐 상품"을 다시 조회해 반환
#  📌 q: str = "" 처럼 경로에 없는 매개변수 = 쿼리 파라미터 (?q=...)
# =====================================================================
@app.post("/api/products", response_model=ProductOut, status_code=201)
def api_create_product(body: ProductCreate):
    new_id = create_product(body)
    return db_get_product(new_id)

@app.get("/api/products", response_model=List[ProductOut])
def api_get_products(q: str = ""):
    return db_get_products(q)

@app.get("/api/products/{product_id}", response_model=ProductOut)
def api_get_product(product_id: int):
    return get_product_or_404(product_id)

@app.put("/api/products/{product_id}/price", response_model=ProductOut)
def api_change_price(product_id: int, body: PriceUpdate):
    change_price(product_id, body.price)
    return db_get_product(product_id)

@app.post("/api/products/{product_id}/stock-in", response_model=ProductOut)
def api_stock_in(product_id: int, body: StockChange):
    stock_in(product_id, body.quantity)
    return db_get_product(product_id)

@app.post("/api/products/{product_id}/stock-out", response_model=ProductOut)
def api_stock_out(product_id: int, body: StockChange):
    stock_out(product_id, body.quantity)
    return db_get_product(product_id)

@app.delete("/api/products/{product_id}")
def api_delete_product(product_id: int):
    delete_product(product_id)
    return {"message": "상품이 삭제되었습니다."}

# =====================================================================
# STEP 8. HTML 화면
# =====================================================================
#  📌 회원 관리 v1 STEP 8과 같은 패턴 : Form(...) / ValidationError / HTTPException / 303 PRG
#  📌 폼으로 들어오는 값은 "모두 문자열"입니다.
#     price: str = Form(...) 로 받고 → PriceUpdate(price=price) 를 만들면
#     Pydantic이 "1500" → 1500 으로 변환하고, "abc"면 ValidationError를 냅니다.
#  📌 템플릿에 넘기는 값
#     index.html  : products(목록), q(검색어), msg
#     new.html    : error, form({"code":..., "name":..., "price":..., "stock":...} 입력값 유지용)
#     detail.html : product, msg, error
#  ⚠️ 경로 순서 : @app.get("/products/new") 가 @app.get("/products/{product_id}") 보다
#               "먼저" 선언되어야 합니다. (순서가 바뀌면 "new"를 숫자로 바꾸려다 422)
# =====================================================================
MESSAGES = {
    "created": "상품이 등록되었습니다.",
    "deleted": "상품이 삭제되었습니다.",
    "price": "가격이 변경되었습니다.",
    "stock_in": "입고 처리되었습니다.",
    "stock_out": "출고 처리되었습니다.",
}

FIELD_ERRORS = {
    "code": "상품 코드는 KB-0001 형식(영문 대문자 2자-숫자 4자리)으로 입력하세요.",
    "name": "상품명은 1~100자로 입력하세요.",
    "price": "가격은 0 ~ 10,000,000 사이 숫자로 입력하세요.",
    "stock": "재고는 0 ~ 100,000 사이 숫자로 입력하세요.",
    "quantity": "수량은 1 ~ 10,000 사이 숫자로 입력하세요.",
}

def validation_message(e: ValidationError) -> str:
    """Pydantic 검증 에러 → 화면에 보여줄 한글 메시지 (완성본 제공)"""
    field = e.errors()[0]["loc"][0]
    return FIELD_ERRORS.get(field, "입력값을 확인하세요.")

@app.get("/")
def page_index(request: Request, q: str = "", msg: str = ""):
    return templates.TemplateResponse(
        request, "index.html", {"products": db_get_products(q), "q": q, "msg": MESSAGES.get(msg, "")}
    )

@app.get("/products/new")
def page_new_form(request: Request):
    return templates.TemplateResponse(request, "new.html", {"error": "", "form": {}})

@app.post("/products/new")
def page_create(
    request: Request,
    code: str = Form(...),
    name: str = Form(...),
    price: str = Form(...),
    stock: str = Form("0"),
):
    form = {"code": code, "name": name, "price": price, "stock": stock}
    try:
        create_product(ProductCreate(code=code, name=name, price=price, stock=stock))
    except ValidationError as e:
        return templates.TemplateResponse(
            request, "new.html", {"error": validation_message(e), "form": form}, status_code=400
        )
    except HTTPException as e:
        return templates.TemplateResponse(
            request, "new.html", {"error": e.detail, "form": form}, status_code=e.status_code
        )
    return RedirectResponse("/?msg=created", status_code=303)

def render_detail(request: Request, product_id: int, msg: str = "", error: str = "", status_code: int = 200):
    product = get_product_or_404(product_id)
    return templates.TemplateResponse(
        request, "detail.html", {"product": product, "msg": msg, "error": error}, status_code=status_code
    )

@app.get("/products/{product_id}")
def page_detail(request: Request, product_id: int, msg: str = ""):
    return render_detail(request, product_id, msg=MESSAGES.get(msg, ""))

@app.post("/products/{product_id}/price")
def page_change_price(request: Request, product_id: int, price: str = Form(...)):
    try:
        body = PriceUpdate(price=price)
        change_price(product_id, body.price)
    except ValidationError as e:
        return render_detail(request, product_id, error=validation_message(e), status_code=400)
    except HTTPException as e:
        if e.status_code == 404:
            raise
        return render_detail(request, product_id, error=e.detail, status_code=e.status_code)
    return RedirectResponse(f"/products/{product_id}?msg=price", status_code=303)

# ✅ 예시 (완성본 제공) — 입고 처리
#    입고는 404 말고는 업무 에러가 없어서 HTTPException을 따로 잡지 않습니다.
#    (404는 잡지 않으면 FastAPI가 그대로 404 응답)
@app.post("/products/{product_id}/stock-in")
def page_stock_in(request: Request, product_id: int, quantity: str = Form(...)):
    try:
        body = StockChange(quantity=quantity)
        stock_in(product_id, body.quantity)
    except ValidationError as e:
        return render_detail(request, product_id, error=validation_message(e), status_code=400)
    return RedirectResponse(f"/products/{product_id}?msg=stock_in", status_code=303)

@app.post("/products/{product_id}/stock-out")
def page_stock_out(request: Request, product_id: int, quantity: str = Form(...)):
    try:
        body = StockChange(quantity=quantity)
        stock_out(product_id, body.quantity)
    except ValidationError as e:
        return render_detail(request, product_id, error=validation_message(e), status_code=400)
    except HTTPException as e:
        if e.status_code == 404:
            raise
        return render_detail(request, product_id, error=e.detail, status_code=e.status_code)
    return RedirectResponse(f"/products/{product_id}?msg=stock_out", status_code=303)

@app.post("/products/{product_id}/delete")
def page_delete(request: Request, product_id: int):
    try:
        delete_product(product_id)
    except HTTPException as e:
        if e.status_code == 404:
            raise
        return render_detail(request, product_id, error=e.detail, status_code=e.status_code)
    return RedirectResponse("/?msg=deleted", status_code=303)
