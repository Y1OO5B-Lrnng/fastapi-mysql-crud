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
    client.post("/signup", json={"username": "net", "email": "n@t.com", "password": "pw"})
    assert client.post("/login", json={"username": "net", "password": "pw"}).status_code == 200, "로그인 실패"
    client.post("/memos/", json={"title": "첫 메모", "content": "내용"})
    r = client.get("/memos/")
    assert r.status_code == 200, f"상태 코드 {r.status_code}"
    assert 'id="title-1"' in r.text, "메모 카드가 렌더링되지 않았습니다"
    head = r.text[r.text.index('class="header-bar"'):r.text.index('class="header-bar"') + 600]
    assert "net" in head, "헤더에 사용자 이름이 보이지 않습니다 (username 을 context 에 넘겼나요?)"


def t2_3():
    code = js_code("templates/home.html")
    assert "fetch('/login'" in code or 'fetch("/login"' in code, "home.html: POST /login fetch 가 없습니다"
    assert "fetch('/signup'" in code or 'fetch("/signup"' in code, "home.html: POST /signup fetch 가 없습니다"
    assert code.count("JSON.stringify(data)") >= 2, "home.html: body 에 JSON.stringify(data) 가 필요합니다"


def t4_7():
    code = js_code("templates/memos.html")
    need = {"추가 POST /memos/": "fetch('/memos/'", "수정 PUT": "'PUT'", "삭제 DELETE": "'DELETE'", "로그아웃": "fetch('/logout'"}
    missing = [k for k, v in need.items() if v not in code]
    assert not missing, f"memos.html 에 없는 동작: {missing}"


check("STEP 1  헤더에 username 표시", t1)
check("STEP 2~3  home.html 로그인·회원가입 fetch", t2_3)
check("STEP 4~7  memos.html 추가·수정·삭제·로그아웃 fetch", t4_7)
report()
print("※ 화면 동작은 브라우저에서 직접 확인하세요: 회원가입 → 로그인 → 내 메모 보기 → 추가·수정·삭제 → 로그아웃")
