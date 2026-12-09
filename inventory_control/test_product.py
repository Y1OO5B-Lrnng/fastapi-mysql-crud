# =====================================================================
#  상품 재고 관리 v1 — 채점용 테스트 (pytest)
# =====================================================================
#  ▶ 준비 : pip install pytest httpx
#  ▶ 실행 : main.py 와 같은 폴더에서   pytest test_product.py -v
#
#  - MySQL 서버가 켜져 있어야 합니다. (fastapi_db.product 테이블 사용)
#  - 테스트용 코드(ZZ-xxxx) 상품만 만들고 지우므로 기존 데이터는 건드리지 않습니다.
# =====================================================================
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import main

PREFIX = "ZZ-"


# ---------------------------------------------------------------------
# 공통 준비
# ---------------------------------------------------------------------
@pytest.fixture(scope="session")
def client():
    with TestClient(main.app) as c:     # lifespan(init_db) 실행
        yield c


def delete_test_products():
    with main.get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM product WHERE code LIKE %s", (PREFIX + "%",))
        conn.commit()


@pytest.fixture(autouse=True)
def clean(client):
    delete_test_products()
    yield
    delete_test_products()


def payload(code="ZZ-0001", name="테스트 키보드", price=45000, stock=20):
    return {"code": code, "name": name, "price": price, "stock": stock}


def create(client, **kw) -> dict:
    res = client.post("/api/products", json=payload(**kw))
    assert res.status_code == 201, res.text
    return res.json()


def db_row(product_id):
    with main.get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM product WHERE id = %s", (product_id,))
            return cur.fetchone()


# =====================================================================
# STEP 3. 표시용 함수
# =====================================================================
@pytest.mark.parametrize("value, expected", [(0, "0원"), (1500, "1,500원"), (10000000, "10,000,000원")])
def test_format_won(value, expected):
    assert main.format_won(value) == expected


@pytest.mark.parametrize("stock, expected", [(0, "품절"), (-1, "품절"), (1, "부족"), (9, "부족"), (10, "정상"), (500, "정상")])
def test_stock_status(stock, expected):
    assert main.stock_status(stock) == expected


# =====================================================================
# STEP 4. Pydantic
# =====================================================================
def test_product_create_default_stock_is_0():
    assert main.ProductCreate(code="ZZ-0001", name="a", price=0).stock == 0


def test_product_create_converts_string_numbers():
    # 폼 값은 문자열 → Pydantic이 int로 변환
    p = main.ProductCreate(code="ZZ-0001", name="a", price="1500", stock="3")
    assert p.price == 1500 and p.stock == 3


# =====================================================================
# STEP 7. JSON API — 등록
# =====================================================================
def test_api_create_201(client):
    body = create(client)
    assert set(body) == {"id", "code", "name", "price", "stock", "created_at", "updated_at"}
    assert body["code"] == "ZZ-0001" and body["price"] == 45000 and body["stock"] == 20


def test_api_create_saved_in_db(client):
    body = create(client)
    row = db_row(body["id"])
    assert row["name"] == "테스트 키보드" and row["stock"] == 20


def test_api_create_without_stock_defaults_0(client):
    data = payload()
    del data["stock"]
    res = client.post("/api/products", json=data)
    assert res.status_code == 201 and res.json()["stock"] == 0


def test_api_create_duplicate_code_409(client):
    create(client)
    res = client.post("/api/products", json=payload(name="다른 상품"))
    assert res.status_code == 409
    assert res.json()["detail"] == "이미 등록된 상품 코드입니다."


@pytest.mark.parametrize("field, value", [
    ("code", "zz-0001"), ("code", "Z-0001"), ("code", "ZZ0001"), ("code", "ZZ-001"),
    ("name", ""), ("name", "가" * 101),
    ("price", -1), ("price", 10_000_001), ("price", "abc"),
    ("stock", -1), ("stock", 100_001),
])
def test_api_create_invalid_422(client, field, value):
    res = client.post("/api/products", json=payload(**{field: value}))
    assert res.status_code == 422
    assert res.json()["detail"][0]["loc"] == ["body", field]


# =====================================================================
# STEP 7. JSON API — 조회 / 검색
# =====================================================================
def test_api_list_and_search(client):
    a = create(client, code="ZZ-0001", name="무선 키보드")
    b = create(client, code="ZZ-0002", name="게이밍 마우스")

    ids = [p["id"] for p in client.get("/api/products").json()]
    assert ids.index(b["id"]) < ids.index(a["id"])           # 최신순(id DESC)

    by_name = [p["id"] for p in client.get("/api/products", params={"q": "키보드"}).json()]
    assert a["id"] in by_name and b["id"] not in by_name

    by_code = [p["id"] for p in client.get("/api/products", params={"q": "ZZ-0002"}).json()]
    assert by_code == [b["id"]]


def test_api_search_injection_safe(client):
    create(client)
    res = client.get("/api/products", params={"q": "' OR 1=1 -- "})
    assert res.status_code == 200 and res.json() == []


def test_api_detail_200_404(client):
    body = create(client)
    assert client.get(f"/api/products/{body['id']}").status_code == 200
    res = client.get("/api/products/999999")
    assert res.status_code == 404 and res.json()["detail"] == "상품을 찾을 수 없습니다."


# =====================================================================
# STEP 7. JSON API — 가격 / 입고 / 출고 / 삭제
# =====================================================================
def test_api_change_price(client):
    pid = create(client)["id"]
    res = client.put(f"/api/products/{pid}/price", json={"price": 39000})
    assert res.status_code == 200 and res.json()["price"] == 39000
    assert db_row(pid)["price"] == 39000


def test_api_change_price_same_400(client):
    pid = create(client)["id"]
    res = client.put(f"/api/products/{pid}/price", json={"price": 45000})
    assert res.status_code == 400 and res.json()["detail"] == "현재 가격과 같습니다."


def test_api_change_price_404_422(client):
    assert client.put("/api/products/999999/price", json={"price": 1}).status_code == 404
    pid = create(client)["id"]
    assert client.put(f"/api/products/{pid}/price", json={"price": -5}).status_code == 422


def test_api_stock_in(client):
    pid = create(client, stock=5)["id"]
    res = client.post(f"/api/products/{pid}/stock-in", json={"quantity": 10})
    assert res.status_code == 200 and res.json()["stock"] == 15


def test_api_stock_out(client):
    pid = create(client, stock=5)["id"]
    res = client.post(f"/api/products/{pid}/stock-out", json={"quantity": 5})
    assert res.status_code == 200 and res.json()["stock"] == 0


def test_api_stock_out_insufficient_400(client):
    pid = create(client, stock=3)["id"]
    res = client.post(f"/api/products/{pid}/stock-out", json={"quantity": 4})
    assert res.status_code == 400
    assert res.json()["detail"] == "재고가 부족합니다. (현재 재고: 3개)"
    assert db_row(pid)["stock"] == 3                         # 재고 변화 없음


@pytest.mark.parametrize("qty", [0, -1, 10_001])
def test_api_stock_quantity_422(client, qty):
    pid = create(client)["id"]
    assert client.post(f"/api/products/{pid}/stock-in", json={"quantity": qty}).status_code == 422
    assert client.post(f"/api/products/{pid}/stock-out", json={"quantity": qty}).status_code == 422


def test_api_stock_404(client):
    assert client.post("/api/products/999999/stock-in", json={"quantity": 1}).status_code == 404
    assert client.post("/api/products/999999/stock-out", json={"quantity": 1}).status_code == 404


def test_api_delete_with_stock_400(client):
    pid = create(client, stock=1)["id"]
    res = client.delete(f"/api/products/{pid}")
    assert res.status_code == 400
    assert res.json()["detail"] == "재고가 남아 있는 상품은 삭제할 수 없습니다."
    assert db_row(pid) is not None


def test_api_delete_success_then_404(client):
    pid = create(client, stock=0)["id"]
    res = client.delete(f"/api/products/{pid}")
    assert res.status_code == 200 and res.json() == {"message": "상품이 삭제되었습니다."}
    assert db_row(pid) is None
    assert client.delete(f"/api/products/{pid}").status_code == 404


# =====================================================================
# STEP 6. 업무 로직 직접 호출
# =====================================================================
def test_logic_stock_out_raises_400():
    pid = main.create_product(main.ProductCreate(**payload(stock=2)))
    with pytest.raises(HTTPException) as exc:
        main.stock_out(pid, 3)
    assert exc.value.status_code == 400


def test_db_decrease_stock_rowcount():
    pid = main.create_product(main.ProductCreate(**payload(stock=2)))
    assert main.db_decrease_stock(pid, 3) == 0               # 조건 불만족 → 0행
    assert main.db_decrease_stock(pid, 2) == 1               # 성공 → 1행


# =====================================================================
# STEP 8. HTML 화면
# =====================================================================
def test_page_index_and_search(client):
    create(client, code="ZZ-0001", name="무선 키보드", price=45000, stock=0)
    res = client.get("/")
    assert res.status_code == 200
    assert "45,000원" in res.text and "품절" in res.text      # 필터 동작
    res = client.get("/", params={"q": "없는상품xyz"})
    assert "검색 결과가 없습니다" in res.text


def test_page_new_form(client):
    res = client.get("/products/new")
    assert res.status_code == 200
    assert 'action="/products/new"' in res.text


def test_page_create_success_303(client):
    res = client.post("/products/new", data=payload(), follow_redirects=False)
    assert res.status_code == 303 and res.headers["location"] == "/?msg=created"
    assert "상품이 등록되었습니다." in client.get("/?msg=created").text


def test_page_create_invalid_400_keeps_input(client):
    res = client.post("/products/new", data=payload(code="abc", name="유지될 이름"))
    assert res.status_code == 400
    assert "상품 코드는 KB-0001 형식" in res.text
    assert 'value="유지될 이름"' in res.text and 'value="abc"' in res.text


def test_page_create_non_number_price_400(client):
    res = client.post("/products/new", data=payload(price="만원"))
    assert res.status_code == 400
    assert "가격은 0 ~ 10,000,000 사이 숫자로 입력하세요." in res.text


def test_page_create_duplicate_409(client):
    client.post("/products/new", data=payload())
    res = client.post("/products/new", data=payload(name="중복"))
    assert res.status_code == 409 and "이미 등록된 상품 코드입니다." in res.text


def test_page_detail(client):
    pid = create(client, price=1000, stock=5)["id"]
    res = client.get(f"/products/{pid}")
    assert res.status_code == 200
    assert "부족" in res.text and "5,000원" in res.text      # 재고 금액 = 1000 × 5
    assert client.get("/products/999999").status_code == 404


def test_page_price_flow(client):
    pid = create(client)["id"]
    res = client.post(f"/products/{pid}/price", data={"price": "30000"}, follow_redirects=False)
    assert res.status_code == 303 and res.headers["location"] == f"/products/{pid}?msg=price"
    assert client.post(f"/products/{pid}/price", data={"price": "30000"}).status_code == 400
    assert client.post(f"/products/{pid}/price", data={"price": "-1"}).status_code == 400


def test_page_stock_flow(client):
    pid = create(client, stock=2)["id"]
    res = client.post(f"/products/{pid}/stock-in", data={"quantity": "3"}, follow_redirects=False)
    assert res.status_code == 303 and res.headers["location"] == f"/products/{pid}?msg=stock_in"
    res = client.post(f"/products/{pid}/stock-out", data={"quantity": "10"})
    assert res.status_code == 400 and "재고가 부족합니다. (현재 재고: 5개)" in res.text
    res = client.post(f"/products/{pid}/stock-out", data={"quantity": "5"}, follow_redirects=False)
    assert res.status_code == 303 and res.headers["location"] == f"/products/{pid}?msg=stock_out"
    assert db_row(pid)["stock"] == 0
    assert client.post(f"/products/{pid}/stock-in", data={"quantity": "0"}).status_code == 400


def test_page_delete_flow(client):
    pid = create(client, stock=1)["id"]
    res = client.post(f"/products/{pid}/delete")
    assert res.status_code == 400 and "재고가 남아 있는 상품은 삭제할 수 없습니다." in res.text
    client.post(f"/api/products/{pid}/stock-out", json={"quantity": 1})
    res = client.post(f"/products/{pid}/delete", follow_redirects=False)
    assert res.status_code == 303 and res.headers["location"] == "/?msg=deleted"
    assert client.post(f"/products/{pid}/delete").status_code == 404
