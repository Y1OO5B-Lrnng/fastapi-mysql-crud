from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from app import crud, services
from app.database import get_db
from app.schemas import PasswordUpdate, UserCreate

router = APIRouter(include_in_schema=False)
templates = Jinja2Templates(directory="templates")

MESSAGES = {
    "signup": "회원가입이 완료되었습니다.",
    "deleted": "회원 탈퇴가 완료되었습니다.",
    "password": "비밀번호가 변경되었습니다.",
}

FIELD_ERRORS = {
    "name": "이름은 1~50자로 입력하세요.",
    "phone": "휴대폰 번호는 010-1234-5678 형식으로 입력하세요.",
    "password": "비밀번호는 8~20자로 입력하세요.",
    "new_password": "새 비밀번호는 8~20자로 입력하세요.",
}

def validation_message(e: ValidationError) -> str:
    """Pydantic 검증 에러 → 한글 메시지 (완성본 제공)"""
    field = e.errors()[0]["loc"][0]
    return FIELD_ERRORS.get(field, "입력값을 확인하세요.")

def render_detail(request: Request, conn, user_id: int, msg: str = "", error: str = "", status_code: int = 200):
    user = services.get_user_or_404(conn, user_id)
    return templates.TemplateResponse(
        request, "detail.html", {"user": user, "msg": msg, "error": error}, status_code=status_code
    )

@router.get("/")
def page_index(request: Request, msg: str = "", conn=Depends(get_db)):
    return templates.TemplateResponse(
        request, "index.html", {"users": crud.get_users(conn), "msg": MESSAGES.get(msg, "")}
    )

@router.get("/signup")
def page_signup_form(request: Request):
    return templates.TemplateResponse(request, "signup.html", {"error": "", "form": {}})

@router.post("/signup")
def page_signup(
    request: Request,
    name: str = Form(...),
    phone: str = Form(...),
    password: str = Form(...),
    conn=Depends(get_db),
):
    form = {"name": name, "phone": phone}
    try:
        services.signup(conn, UserCreate(name=name, phone=phone, password=password))
    except ValidationError as e:
        return templates.TemplateResponse(
            request, "signup.html", {"error": validation_message(e), "form": form}, status_code=400
        )
    except HTTPException as e:
        return templates.TemplateResponse(
            request, "signup.html", {"error": e.detail, "form": form}, status_code=e.status_code
        )
    return RedirectResponse("/?msg=signup", status_code=303)

@router.get("/users/{user_id}")
def page_detail(request: Request, user_id: int, msg: str = "", conn=Depends(get_db)):
    return render_detail(request, conn, user_id, msg=MESSAGES.get(msg, ""))

@router.post("/users/{user_id}/password")
def page_change_password(
    request: Request,
    user_id: int,
    current_password: str = Form(...),
    new_password: str = Form(...),
    conn=Depends(get_db),
):
    try:
        body = PasswordUpdate(current_password=current_password, new_password=new_password)
        services.change_password(conn, user_id, body.current_password, body.new_password)
    except ValidationError as e:
        return render_detail(request, conn, user_id, error=validation_message(e), status_code=400)
    except HTTPException as e:
        if e.status_code == 404:
            raise
        return render_detail(request, conn, user_id, error=e.detail, status_code=e.status_code)
    return RedirectResponse(f"/users/{user_id}?msg=password", status_code=303)

@router.post("/users/{user_id}/delete")
def page_withdraw(request: Request, user_id: int, password: str = Form(...), conn=Depends(get_db)):
    try:
        services.withdraw(conn, user_id, password)
    except HTTPException as e:
        if e.status_code == 404:
            raise
        return render_detail(request, conn, user_id, error=e.detail, status_code=e.status_code)
    return RedirectResponse("/?msg=deleted", status_code=303)

# ---- [실습 과제 5] 1번 이름 수정 화면 처리 -------------------------------
from app.schemas import NameUpdate

MESSAGES["name"] = "이름이 변경되었습니다."              # 원래 딕셔너리는 그대로 두고 키만 추가
FIELD_ERRORS["new_name"] = "새 이름은 1~50자로 입력하세요."

@router.post("/users/{user_id}/name")
def page_change_name(
    request: Request,
    user_id: int,
    new_name: str = Form(...),
    password: str = Form(...),
    conn=Depends(get_db),
):
    try:
        body = NameUpdate(password=password, new_name=new_name)
        services.change_name(conn, user_id, body.password, body.new_name)
    except ValidationError as e:
        return render_detail(request, conn, user_id, error=validation_message(e), status_code=400)
    except HTTPException as e:
        if e.status_code == 404:
            raise
        return render_detail(request, conn, user_id, error=e.detail, status_code=e.status_code)
    return RedirectResponse(f"/users/{user_id}?msg=name", status_code=303)
