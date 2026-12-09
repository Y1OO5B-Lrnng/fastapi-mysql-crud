# fastapi-mysql-crud

> 7. AI 서비스 백엔드 개발 › 3-2 FastAPI_FullStack · 2026-11-30
> 실습 원본: [thatzcool/AIservice-fastapi_basic](https://github.com/thatzcool/AIservice-fastapi_basic) `step_user_mysql/`, [thatzcool/fastapi_memo](https://github.com/thatzcool/fastapi_memo) `labs/student/`, 상품 재고 관리 과제(zip)

- FastAPI로 MySQL에 회원, 상품, 메모를 저장하고 고치고 지우는 API와 화면을 만든 실습.
- SQL 직접 실행(pymysql)부터 파일 나누기, 로그인 세션, fetch 화면까지 CRUD 서비스 한 벌을 끝까지 만들어 보는 것이 목표.

## 폴더 구조

| 폴더 | 실습 내용 |
|---|---|
| labs_y1oo5b/member_management/v1 | • pymysql로 SQL을 직접 써서 회원가입, 목록, 상세, 비밀번호 수정, 탈퇴 (main.py 한 파일)<br>• bcrypt로 비밀번호 해시 저장, phone UNIQUE 위반은 409<br>• Jinja2 템플릿 화면 + JSON API<br>• 실습 과제: 이름 수정, 휴대폰 가리기, 휴대폰으로 찾기, 로그인 |
| labs_y1oo5b/member_management/v2 | • v1과 같은 기능을 config, database, schemas, security, crud, services, routers로 나눔<br>• `Depends(get_db)`로 요청마다 연결 하나, `APIRouter`로 주소 묶기<br>• 실습 과제 로그인은 `routers/auth.py` 새 파일 |
| labs_y1oo5b/member_management/sql | • `schema.sql`: user 테이블 SQL과 확인용 SELECT (강사 제공) |
| labs_y1oo5b/inventory_control | • 상품 재고 관리 실무 과제 (v1 구조 그대로)<br>• 상품 코드 형식 검사, 이름 LIKE 검색, 입고, 출고(`stock = stock ± %s`), 가격 수정<br>• 409 중복, 404 없음, 400 같은 가격, 재고 부족, 재고 남은 상품 삭제<br>• `test_product.py` 53개 (강사 제공) |
| labs_y1oo5b/fastapi_memo/lab0_start | • FastAPI 첫 서버, 템플릿 화면, 경로 매개변수 |
| labs_y1oo5b/fastapi_memo/lab1_db | • SQLAlchemy로 memo 테이블 CRUD<br>• `reset_db.py`: 테이블 다시 만들기 (강사 제공) |
| labs_y1oo5b/fastapi_memo/lab2_login | • passlib bcrypt 회원가입, `SessionMiddleware` 쿠키 로그인, `/me`, 로그아웃 |
| labs_y1oo5b/fastapi_memo/lab3_memo | • 메모에 `user_id` 외래 키를 달아 내 메모만 보기, 남의 메모는 404<br>• `memos.html`에 Jinja2 for 문으로 카드 출력 |
| labs_y1oo5b/fastapi_memo/lab4_ui | • 화면 버튼에서 fetch로 로그인, 가입, 메모 추가, 수정, 삭제, 로그아웃 |
| labs_y1oo5b/fastapi_memo/lab5_final | • 중복 가입 400, 저장 실패 시 rollback, 로그인 안 하면 303으로 홈<br>• fetch에서 응답 코드를 보고 성공, 실패 나누기 |

각 lab의 `check_lab.py`는 강사가 준 자동 점검 스크립트 (임시 DB `_check.db`를 만들어 씀).

### 폴더 사이 관계

코드 의존 (실선: import, 굵은 선: 같은 코드 복사)

```mermaid
flowchart LR
    subgraph MM["member_management"]
        V1["v1/main.py<br>한 파일"]
        subgraph V2["v2"]
            M2["main.py"] --> R["routers<br>api_users, pages, auth"]
            R --> SV["services"] --> CR["crud"] --> DBP["database"] --> CF["config"]
            R --> SC["schemas"]
            SV --> SE["security"]
        end
    end
    INV["inventory_control/main.py"]
    subgraph MEMO["fastapi_memo"]
        L0["lab0"] ==> L1["lab1"] ==> L2["lab2"] ==> L3["lab3"] ==> L4["lab4"] ==> L5["lab5"]
    end
    V1 ==>|STEP별로 나눠 옮김| V2
    V1 ==>|DB_CONFIG, 구조| INV
```

실행할 때 접속 (점선 라벨: 포트)

```mermaid
flowchart LR
    U["브라우저, Postman, /docs"] -.->|8000| S1["member v1"]
    U -.->|8001| S2["member v2"]
    U -.->|8000| S3["inventory"]
    U -.->|8000| S4["memo lab0~5"]
    T["pytest test_product.py"] --> S3
    C["python check_lab.py"] --> S4
    S1 -.->|3306| DB[("MySQL fastapi_db<br>user, product")]
    S2 -.->|3306| DB
    S3 -.->|3306| DB
    S4 --> SQ[("SQLite memo.db")]
```

- 폴더끼리 서로 import하지 않음. v2와 inventory는 v1 코드를 복사해 옮기거나 고쳐 씀.
- v1과 v2는 같은 `user` 테이블을 씀. 비교하려고 v2를 8001로 같이 켬. 나머지는 8000이라 하나씩 켬.
- MySQL을 쓰는 member, inventory는 비밀번호를 환경변수 `DB_PASSWORD`로 받음.
- memo 앱은 기본이 SQLite `memo.db`. `DATABASE_URL`을 주면 MySQL(`setup_mysql.sql`의 `my_memo_app`)로 바꿀 수 있음.

## [이론 요약](https://claude.ai/artifact/NGH1hQfe4Hz85TfHEHD6Qg)

### FastAPI와 MySQL 연결

- pymysql: 파이썬에서 MySQL에 접속해 SQL 문자열을 그대로 보내는 드라이버
    - `pymysql.connect(**DB_CONFIG)`로 연결 → `conn.cursor()`로 커서 → `cur.execute(SQL, 값)` → `conn.commit()`
        - `cursorclass=DictCursor`면 결과 행이 dict로 옴 (`row["password"]`)
        - `charset="utf8mb4"`라야 한글, 이모지가 깨지지 않음
    - 값은 SQL에 직접 이어 붙이지 않고 `%s` 자리에 튜플로 넘김. pymysql이 따옴표를 처리해서 SQL injection을 막음
- 서버가 켜질 때 DB와 테이블 만들기 (`lifespan` → `init_db`)
    - DB가 없을 수도 있어서 처음엔 `database` 없이 접속해 `CREATE DATABASE IF NOT EXISTS`
    - 그다음 DB를 넣어 접속해 `CREATE TABLE IF NOT EXISTS`
- 테이블 설계 (user)
    - `phone VARCHAR(13) NOT NULL UNIQUE`: 같은 번호 중복 가입을 DB가 막음
    - `password VARCHAR(255)`: 평문이 아니라 bcrypt 해시(60자)를 저장
    - `updated_at ... ON UPDATE CURRENT_TIMESTAMP`: 행이 바뀔 때 MySQL이 시각을 자동으로 고침
- bcrypt
    - `hashpw(평문, gensalt())`: 소금(salt)을 섞어 매번 다른 해시가 나옴. 되돌릴 수 없음
    - `checkpw(평문, 해시)`: 해시 안의 소금으로 다시 계산해 같은지 비교
- v2에서 바뀐 연결 방식
    - v1은 함수마다 `with get_connection()`으로 열고 닫음. 가입 한 번에 연결 2번(INSERT, 조회)
    - v2는 `get_db`가 `yield conn`으로 요청당 연결 하나를 넘기고 응답 뒤 `finally`에서 닫음
        - `Depends(get_db)`에 괄호를 붙이면(`get_db()`) 서버 시작 때 TypeError
    - 접속 정보는 `config.py`에서 `os.getenv`로 읽음. 포트는 문자열로 와서 `int()`로 바꿈

### CRUD API 설계

- 계층 나누기 (v2)
    - routers: 주소와 요청, 응답 → services: 업무 규칙(중복, 본인 확인, 404) → crud: SQL만 → database: 연결
        - import 방향은 위에서 아래 한쪽만
    - crud 함수는 `conn`을 매개변수로 받아서, 한 요청 안의 SQL이 모두 같은 연결을 씀
- 상태 코드
    - 201 가입, 404 없는 회원·상품, 401 비밀번호 틀림, 409 중복, 400 업무 규칙 위반(같은 비밀번호, 재고 부족), 422 형식 오류(Pydantic)
    - IntegrityError(UNIQUE 위반)를 잡아 409로 바꾸고, v2는 `conn.rollback()`으로 실패한 작업을 취소함
- 요청, 응답 모델 (Pydantic)
    - `UserCreate`: `Field(min_length, max_length, pattern)`으로 형식 검사. 어기면 422
    - `UserOut`: password를 빼 두면 `response_model`로 쓸 때 응답에서 자동으로 빠짐
- 주소 선언 순서
    - `/api/users/search`를 `/api/users/{user_id}`보다 위에 둠. 아래면 search를 user_id(int)로 바꾸려다 422
- `APIRouter(prefix="/api/users", tags=[...])`로 주소를 묶고 `main.py`에서 `app.include_router()`
    - `@router.get("")`처럼 빈 문자열로 써야 `/api/users`. `"/"`면 `/api/users/`가 되어 슬래시 없는 요청은 307
    - 화면 주소는 `include_in_schema=False`로 /docs에서 숨김
- 재고 변경은 SQL 한 줄로: `UPDATE product SET stock = stock - %s WHERE id = %s AND stock >= %s`
    - `rowcount`가 0이면 없는 상품이거나 재고 부족

### 템플릿으로 화면 붙이기

- Jinja2 템플릿: HTML 안에 `{{ 값 }}`, `{% for %}`, `{% if %}`로 서버 데이터를 끼워 넣음
    - `base.html`을 `{% extends %}`해서 공통 틀을 씀
    - 필터: `{{ memos|length }}`, inventory는 직접 만든 `won`, `stock_status` 필터
- 폼(form) 방식 (member, inventory)
    - `Form(...)`으로 값을 받아 처리하고 `RedirectResponse(..., status_code=303)`로 다른 화면으로 보냄
        - 303이라 새로고침해도 POST가 다시 가지 않음
    - Pydantic 검증 실패(ValidationError)는 화면에 한글 안내 문구로 바꿔 보여 줌
- fetch 방식 (memo lab4, lab5)
    - 버튼을 누르면 JavaScript `fetch`가 JSON으로 API를 부르고, 응답을 보고 alert 또는 이동
    - fetch는 401, 400이 와도 실패로 치지 않음. `response.status`를 직접 보고 나눠야 함
- 로그인 세션 (memo lab2~)
    - `SessionMiddleware`가 `request.session` 내용을 서명한 쿠키로 브라우저에 줌
        - 서버 메모리가 아니라 쿠키 안에 있어서 같은 `SECRET_KEY`면 서버를 다시 켜도 로그인이 유지됨
        - 서명이라 위조는 막지만 암호화는 아님. 내용은 base64로 풀면 보임

## 생각해 본 것

**1. (/member_management/v1) 비밀번호를 바꾸면 DB에서 무엇이 바뀌나? 중복 가입 뒤에는?**

비밀번호 해시는 바뀌고 created_at은 그대로, updated_at만 수정한 시각으로 바뀜. `ON UPDATE CURRENT_TIMESTAMP` 덕분이라 UPDATE문에 updated_at을 안 써도 됨.
중복 가입(409) 뒤에는 다음 가입자 번호가 하나 건너뜀. INSERT가 실패해도 AUTO_INCREMENT 번호는 써 버린 걸로 처리됨.

**2. (/member_management/v1) 이름을 수정하면 updated_at이 바뀌나?**

이름을 바꾸면 updated_at도 그 시각으로 바뀜.
같은 이름으로 한 번 더 수정하면 응답은 200인데 updated_at은 안 바뀜. 값이 실제로 달라진 행만 수정한 걸로 쳐서 그런 것.

**3. (/member_management/v1) 목록에서 휴대폰 번호는 어떻게 가렸나?**

`templates/index.html`에서 `user.phone[:4] ~ '****' ~ user.phone[8:]`로 바꿈. `010-****-5678`처럼 보임.

**4. (/member_management/v1) /search를 /api/users/{user_id}보다 위에 둬야 하는 이유는?**

FastAPI는 등록된 순서대로 위에서부터 주소를 맞춰 보고 처음 맞는 함수를 실행함.
{user_id}가 위에 있으면 search를 user_id 값으로 받아 버리고, int로 바꾸다 실패해서 422가 남.
직접 순서를 바꿔 보니 {user_id}가 위면 422(loc: path, user_id), /search가 위면 200.

**5. (/member_management/v1) 로그인에서 없는 번호와 틀린 비밀번호를 왜 같은 401 문구로 하나?**

없는 번호라고 따로 알려 주면 남의 번호를 넣어 보고 가입했는지 알아낼 수 있음.
과제 문구가 "아니면 401"이라 phone 형식 검사(422)는 안 넣음.

**6. (/member_management/v2) 실습 과제 1~4를 v2에서는 어느 파일에 넣었나?**

- 이름 수정: schemas `NameUpdate`, crud `update_name`, services `change_name`, api_users `PUT /{user_id}/name`, pages `POST /users/{user_id}/name`, detail.html 폼.
- 휴대폰 가리기: `templates/index.html`만 고침.
- 휴대폰으로 찾기: crud `get_user_by_phone`, services `get_user_by_phone_or_404`, api_users `GET /search` (`/{user_id}`보다 위).
- 로그인: schemas `LoginRequest`, `LoginOut`, crud `get_login_info`, services `login`, `routers/auth.py` 새 파일 `POST /api/login`.
    - 로그인 주소는 /api/users 아래가 아니라서 `prefix="/api/users"` 라우터에 못 넣고 `prefix="/api"` 라우터를 따로 만듦.

**7. (/member_management/v2) v1과 결과가 같은가?**

v1(:8000)과 v2(:8001)에 같은 검사 42개를 돌려서 둘 다 전부 통과.
/docs에는 API 8개만 보이고 화면 주소는 안 보임(`include_in_schema=False`).
v2는 commit이 빠져도 같은 연결로 다시 조회해서 201이 나옴. 연결이 닫힐 때 롤백돼서 다음 조회는 404.

**8. (/fastapi_memo/lab0_start) uvicorn은 어디서 요청을 기다리나?**

netstat으로 보니 uvicorn은 `127.0.0.1:8000`에서 LISTENING. 브라우저 요청이 끝난 연결은 TIME_WAIT로 남음.

```text
  TCP    127.0.0.1:8000         0.0.0.0:0              LISTENING
  TCP    127.0.0.1:55530        127.0.0.1:8000         TIME_WAIT
```

**9. (/fastapi_memo/lab1_db) 처음에 POST가 500이 난 이유는?**

STEP 1을 채우기 전에 원본을 실행해서 memo 테이블이 `id` 컬럼 하나로 만들어져 있었음. `create_all`은 이미 있는 테이블을 고치지 않음.
`python reset_db.py`로 다시 만들어 해결. 제목 검색은 `Memo.title.contains(q)`로 붙임.

**10. (/fastapi_memo/lab2_login) 서버를 다시 켜면 로그인이 풀리나?**

같은 SECRET_KEY로 재시작하면 예전 쿠키로 `/me`가 그대로 200, 키를 바꾸고 재시작하면 401.
세션이 서버 메모리가 아니라 쿠키 안에 있어서 서명 키만 같으면 재시작해도 유지됨.

**11. (/fastapi_memo/lab2_login) 세션 쿠키에 비밀번호를 넣어도 되나?**

안 됨. 쿠키 앞부분을 base64로 풀면 `{"username": "y1oo5b"}`가 그대로 보임. 서명이라 위조는 막지만 암호화는 아님.
DB의 hashed_password는 `$2b$12$`로 시작하는 60자라 평문 비밀번호는 어디에도 없음.
가입할 때만 username을 `strip()`하면 공백을 넣고 로그인할 때 못 찾아서 login에도 붙임.

**12. (/fastapi_memo/lab3_memo) 남의 메모 번호로 수정, 삭제하면?**

bob이 alice 메모 번호로 PUT, DELETE하면 404. 없는 번호(999)와 응답이 똑같아서 남의 메모가 있는지조차 알 수 없음.
MemoOut에 username을 더할 때 memo 테이블엔 username 컬럼이 없어서 `AliasPath("user", "username")`로 `memo.user.username`을 따라가 읽음.

**13. (/fastapi_memo/lab4_ui) 틀린 비밀번호로 로그인하면 alert에 왜 undefined가 뜨나?**

실패 응답에는 message 없이 detail만 있어서 `data.message`가 undefined. lab5에서 상태 코드를 보고 나누게 고침.
로그인 응답의 `Set-Cookie: session=…`이 그 뒤 요청마다 `Cookie: session=…`으로 자동으로 붙고, 로그아웃 응답은 `expires=Thu, 01 Jan 1970`으로 쿠키를 지움 (Edge 디버깅 프로토콜로 헤더 확인).

**14. (/fastapi_memo/lab5_final) fetch에서 401, 400은 왜 catch로 안 가나?**

fetch는 응답을 받기만 하면 성공으로 침. 네트워크가 끊겼을 때만 catch로 감.
그래서 `response.status`로 직접 나누고, 실패면 throw해서 catch의 `alert(error.message)`로 보냄.
같은 이름 다시 가입은 lab2에서 500, lab5에서 400 + 안내 문구.

**15. (/fastapi_memo/lab5_final) 저장이 실패하면 rollback이 제대로 되나?**

SQLite 트리거로 일부러 저장을 실패시켜 확인함. 500 + 안내 문구가 오고, 바로 다음 가입은 200.
rollback을 안 하면 세션이 실패 상태로 남아 다음 요청까지 막힘.

## 실행 방법

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1

$env:DB_PASSWORD = "내 MySQL root 비밀번호"   # member, inventory

# 회원 관리 v1, v2 (DB와 테이블은 서버가 켜질 때 만듦)
cd labs_y1oo5b\member_management\v1
pip install -r requirements.txt
uvicorn main:app --reload                       # http://127.0.0.1:8000

cd labs_y1oo5b\member_management\v2             # 꼭 v2 폴더에서 실행 (아니면 No module named 'app')
uvicorn main:app --reload --port 8001

# 상품 재고 관리
cd labs_y1oo5b\inventory_control
pip install -r requirements.txt
pytest test_product.py -v                       # 53개
uvicorn main:app --reload

# 메모 앱 (SQLite)
cd labs_y1oo5b\fastapi_memo
pip install -r requirements.txt
cd lab3_memo                                    # lab0~lab5 모두 같은 방법
python check_lab.py                             # 자동 점검
uvicorn main:app --reload
```

- MySQL 계정은 `root@127.0.0.1:3306`, DB는 `fastapi_db`로 코드에 정해져 있음. `DB_PASSWORD`가 없으면 `(1045, "Access denied for user 'root'@'localhost' (using password: NO)")`.
- inventory 테스트는 실제 MySQL에 넣고, 끝나면 테스트가 넣은 상품만 지움.
- memo 앱에서 테이블 모양을 바꿨으면 `lab1_db`의 `python reset_db.py`로 다시 만듦.

## 헷갈렸던 개념

- **의존성 주입(Dependency Injection)**
    - 함수가 필요한 값(DB 연결, 로그인 정보)을 직접 만들지 않고 바깥(FastAPI)이 만들어 넣어 주는 방식. `Depends()`로 선언함.
        - v2에서는 `conn=Depends(get_db)`로 요청마다 연결 하나를 받음.
- **ORM과 DB 연결에서 스레드가 중요한 까닭**
    - 웹 서버는 요청마다 스레드로 처리함. DB 세션과 연결은 스레드끼리 같이 쓰면 안 됨.
        - 그래서 요청마다 연결을 따로 받고 응답 뒤 닫음. 이게 `get_db`.
- **`@`(데코레이터)와 `def` 끝 콜론**
    - `@`는 바로 아래 함수를 다른 함수에 넘겨 기능을 덧붙이는 문법.
        - `@router.get("")`는 아래 함수를 그 주소의 처리 함수로 등록함.
    - 콜론은 함수 머리가 끝나고 들여 쓴 본문이 시작된다는 표시.
- **uvicorn과 ASGI**
    - FastAPI는 ASGI 앱이라 ASGI 서버가 있어야 돌아감. uvicorn이 공식 문서 기본이고 `--reload`로 코드를 고치면 바로 다시 켜짐.
    - WSGI는 요청 하나를 동기로 끝까지 처리하는 옛 규격, ASGI는 기다리는 동안 다른 요청을 처리하는 async 규격.
