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
    r = client.get("/about")
    assert r.status_code == 200, f"상태 코드 {r.status_code}"
    assert r.json() == {"message": "이것은 마이 메모 앱의 소개 페이지입니다."}, f"응답 {r.json()}"


def t2():
    r = client.get("/")
    assert r.status_code == 200, f"상태 코드 {r.status_code}"
    assert "text/html" in r.headers["content-type"], "HTML 이 아닙니다"
    assert "마이 메모 앱에 오신 것을 환영합니다!" in r.text, "app_name 이 템플릿에 들어가지 않았습니다"


def t3():
    r = client.get("/hello/네트")
    assert r.json() == {"greeting": "안녕하세요, 네트님!", "age": None}, f"응답 {r.json()}"
    r = client.get("/hello/네트", params={"age": 20})
    assert r.json()["age"] == 20, "age 가 int 로 오지 않았습니다"
    r = client.get("/hello/네트", params={"age": "abc"})
    assert r.status_code == 422, "잘못된 age 는 422 여야 합니다"


check("STEP 1  GET /about JSON", t1)
check("STEP 2  GET / 템플릿 렌더링", t2)
check("STEP 3  경로·쿼리 매개변수", t3)

report()
