from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app import auth_store, session_store
from app.models import LoginRequest, SignupRequest

router = APIRouter()

COOKIE_MAX_AGE = 60 * 60 * 8  # 8 hours


def get_current_user(request: Request) -> str:
    token = request.cookies.get(session_store.SESSION_COOKIE_NAME)
    username = session_store.get_username(token)
    if not username:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return username


def _set_session_cookie(response: Response, username: str) -> None:
    token = session_store.create_session(username)
    response.set_cookie(
        key=session_store.SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=COOKIE_MAX_AGE,
        path="/",
    )


@router.post("/login")
async def login(payload: LoginRequest, response: Response) -> dict:
    if not auth_store.verify_user(payload.username, payload.password):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    _set_session_cookie(response, payload.username)
    return {"ok": True, "username": payload.username}


@router.post("/signup")
async def signup(payload: SignupRequest, response: Response) -> dict:
    if auth_store.user_exists(payload.username):
        raise HTTPException(status_code=400, detail="That username is already taken")
    auth_store.create_user(payload.username, payload.password, payload.contact)
    _set_session_cookie(response, payload.username)
    return {"ok": True, "username": payload.username}


@router.post("/logout")
async def logout(request: Request, response: Response) -> dict:
    token = request.cookies.get(session_store.SESSION_COOKIE_NAME)
    session_store.destroy_session(token)
    response.delete_cookie(session_store.SESSION_COOKIE_NAME, path="/")
    return {"ok": True}


@router.get("/me")
async def me(username: str = Depends(get_current_user)) -> dict:
    return {"username": username}
