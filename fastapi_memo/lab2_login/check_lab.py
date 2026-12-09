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
client = TestClient(main.app)


def t1():
    names = [m.cls.__name__ for m in main.app.user_middleware]
    assert "SessionMiddleware" in names, f"등록된 미들웨어: {names}"


def t2():
    h = main.get_password_hash("1234")
    assert h != "1234" and h.startswith("$2"), f"bcrypt 해시가 아닙니다: {h}"
    assert main.get_password_hash("1234") != h, "같은 비밀번호도 해시는 매번 달라야 합니다(salt)"
    assert main.verify_password("1234", h) and not main.verify_password("0000", h), "verify 결과가 이상합니다"


def t3():
    cols = {c.name for c in main.User.__table__.columns}
    assert {"id", "username", "email", "hashed_password"} <= cols, f"users 컬럼: {cols}"
    assert "password" not in cols, "평문 password 컬럼이 있으면 안 됩니다"
    main.UserCreate(username="a", email="a@a.com", password="p")
    main.UserLogin(username="a", password="p")


def t4():
    r = client.post("/signup", json={"username": "net", "email": "net@test.com", "password": "pw1234"})
    assert r.status_code == 200, f"상태 코드 {r.status_code} {r.text}"
    assert r.json().get("user_id"), f"응답 {r.json()}"
    db = main.SessionLocal()
    u = db.query(main.User).filter(main.User.username == "net").first()
    db.close()
    assert u and u.hashed_password != "pw1234", "비밀번호가 해시되지 않고 저장되었습니다"


def t5():
    r = client.post("/login", json={"username": "net", "password": "wrong"})
    assert r.status_code == 401, f"틀린 비밀번호는 401 이어야 합니다 (현재 {r.status_code})"
    r = client.post("/login", json={"username": "nobody", "password": "pw1234"})
    assert r.status_code == 401, "없는 사용자도 401 이어야 합니다"
    r = client.post("/login", json={"username": "net", "password": "pw1234"})
    assert r.status_code == 200, f"로그인 실패 {r.status_code} {r.text}"
    assert "session" in client.cookies, "세션 쿠키가 발급되지 않았습니다"


def t6_7():
    r = client.get("/me")
    assert r.status_code == 200 and r.json() == {"username": "net"}, f"/me 응답 {r.status_code} {r.text}"
    r = client.post("/logout")
    assert r.status_code == 200, f"로그아웃 {r.status_code}"
    assert client.get("/me").status_code == 401, "로그아웃 후 /me 는 401 이어야 합니다"


check("STEP 1  SessionMiddleware 등록", t1)
check("STEP 2  비밀번호 해시/검증", t2)
check("STEP 3  User 모델·스키마", t3)
check("STEP 4  POST /signup", t4)
check("STEP 5  POST /login (세션 쿠키)", t5)
check("STEP 6~7  /me · /logout", t6_7)
report()
