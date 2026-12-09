"""LAB 자동 점검 (완성본 · 수정하지 않음)   실행: 이 폴더에서  python check_lab.py
점검용 임시 DB(_check.db)를 새로 만들어 사용하므로 실제 memo.db 에는 영향이 없습니다."""
import os
import warnings

warnings.filterwarnings("ignore")
os.environ["DATABASE_URL"] = "sqlite:///./_check.db"
if os.path.exists("_check.db"):
    os.remove("_check.db")

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402

results = []


def check(name, fn):
    try:
        fn()
        results.append((name, True, ""))
    except NotImplementedError as e:
        results.append((name, False, f"미완성: {e}"))
    except AssertionError as e:
        results.append((name, False, str(e)))
    except Exception as e:  # noqa: BLE001
        results.append((name, False, f"{type(e).__name__}: {e}"))


def report():
    for name, ok, msg in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"\n      → {msg}"))
    print(f"\n결과: {sum(ok for _, ok, _ in results)} / {len(results)} 통과")
    try:
        main.engine.dispose()
        os.remove("_check.db")
    except Exception:  # noqa: BLE001
        pass

# ----------------------------------------------------------------------


def js_code(path):
    """템플릿에서 // 주석 줄을 뺀 코드만 (설명 주석 속 예시 코드에 속지 않도록)"""
    text = open(path, encoding="utf-8").read()
    return "\n".join(l for l in text.splitlines() if not l.strip().startswith("//"))

client = TestClient(main.app)


def t1():
    r = client.post("/signup", json={"username": "net", "email": "n@t.com", "password": "pw"})
    assert r.status_code == 200 and r.json()["message"] == "회원가입을 성공했습니다", f"첫 가입 {r.status_code} {r.text}"
    r = client.post("/signup", json={"username": "net", "email": "x@t.com", "password": "pw2"})
    assert r.status_code == 400, f"중복 가입은 400 이어야 합니다 (현재 {r.status_code})"
    assert r.json()["detail"] == "이미 동일 사용자 이름이 가입되어 있습니다.", f"detail {r.json()}"


def t2():
    src = open("main.py", encoding="utf-8").read()
    body = src[src.index("def signup"):src.index('@app.post("/login")')]
    assert "rollback()" in body and "except" in body, "signup 에 try/except + db.rollback() 이 없습니다"


def t3():
    r = client.post("/login", json={"username": "net", "password": "bad"})
    assert r.status_code == 401 and r.json()["detail"] == "로그인을 실패했습니다.", f"응답 {r.status_code} {r.text}"


def t4():
    anon = TestClient(main.app)
    r = anon.get("/memos/", follow_redirects=False)
    assert r.status_code == 303 and r.headers.get("location") == "/", f"비로그인 접근: {r.status_code} {r.headers.get('location')}"
    assert client.post("/login", json={"username": "net", "password": "pw"}).status_code == 200
    r = client.get("/memos/")
    assert r.status_code == 200 and "나의 메모" in r.text, "로그인 후 메모 페이지가 열리지 않습니다"


def t5_6():
    code = js_code("templates/home.html")
    assert code.count("response.status") >= 2, "home.html: 두 폼 모두 response.status 를 확인해야 합니다"
    assert "result.body.detail" in code or ".detail" in code, "home.html: 실패 시 detail 메시지를 보여 줘야 합니다"
    assert "/memos" in code.split("function submitSignupForm")[0], "로그인 성공 시 /memos/ 로 이동해야 합니다"


check("STEP 1  중복 가입 400", t1)
check("STEP 2  commit 실패 시 rollback", t2)
check("STEP 3  로그인 실패 메시지", t3)
check("STEP 4  비로그인 /memos/ → 303 홈", t4)
check("STEP 5~6  화면에서 상태 코드 처리", t5_6)
report()
