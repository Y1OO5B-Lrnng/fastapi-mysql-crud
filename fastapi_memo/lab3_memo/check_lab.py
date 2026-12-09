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
alice = TestClient(main.app)
bob = TestClient(main.app)
state = {}


def setup():
    for c, name in ((alice, "alice"), (bob, "bob")):
        c.post("/signup", json={"username": name, "email": f"{name}@t.com", "password": "pw"})
        r = c.post("/login", json={"username": name, "password": "pw"})
        assert r.status_code == 200, f"{name} 로그인 실패 (LAB 2 코드 확인)"


def t1():
    cols = {c.name: c for c in main.Memo.__table__.columns}
    assert "user_id" in cols, "memo 에 user_id 컬럼이 없습니다"
    fks = [fk.target_fullname for fk in cols["user_id"].foreign_keys]
    assert fks == ["users.id"], f"user_id 외래 키 대상: {fks}"
    assert cols["title"].nullable is False, "title 은 nullable=False 여야 합니다"
    assert hasattr(main.Memo, "user"), "relationship('User') 가 없습니다"


def t2():
    anon = TestClient(main.app)
    r = anon.post("/memos/", json={"title": "x", "content": "y"})
    assert r.status_code == 401, f"로그인 없이 생성하면 401 이어야 합니다 (현재 {r.status_code})"


def t3():
    r = alice.post("/memos/", json={"title": "앨리스 메모", "content": "비밀"})
    assert r.status_code == 200, f"상태 코드 {r.status_code} {r.text}"
    state["alice_memo"] = r.json()["id"]
    assert r.json()["user_id"] is not None, "user_id 가 저장되지 않았습니다"
    bob.post("/memos/", json={"title": "밥 메모", "content": "공개"})


def t4():
    r = alice.get("/memos/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"], f"HTML 응답이 아닙니다 {r.status_code}"
    assert "앨리스 메모" in r.text, "내 메모가 목록에 없습니다 (memos.html for 문 확인)"
    assert "밥 메모" not in r.text, "남의 메모가 보입니다! user_id 필터 확인"


def t5():
    mid = state["alice_memo"]
    r = bob.put(f"/memos/{mid}", json={"title": "해킹"})
    assert r.status_code == 404, f"남의 메모 수정은 404 여야 합니다 (현재 {r.status_code})"
    assert bob.delete(f"/memos/{mid}").status_code == 404, "남의 메모 삭제는 404 여야 합니다"
    r = alice.put(f"/memos/{mid}", json={"content": "수정됨"})
    assert r.status_code == 200 and r.json()["content"] == "수정됨", f"내 메모 수정 실패 {r.text}"
    assert alice.delete(f"/memos/{mid}").status_code == 200, "내 메모 삭제 실패"


check("준비    회원가입·로그인 2명", setup)
check("STEP 1  Memo.user_id 외래 키", t1)
check("STEP 2  get_current_user (401)", t2)
check("STEP 3  작성자 기록하며 생성", t3)
check("STEP 4  내 메모만 HTML 로", t4)
check("STEP 5  남의 메모 수정/삭제 차단", t5)
report()
