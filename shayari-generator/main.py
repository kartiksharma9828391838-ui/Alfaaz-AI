from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app import session_store
from app.auth_routes import router as auth_router
from app.routes import router as api_router


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"

app = FastAPI(title="Shayari Generator", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.include_router(auth_router, prefix="/api/auth")
app.include_router(api_router, prefix="/api")


def _is_logged_in(request: Request) -> bool:
    token = request.cookies.get(session_store.SESSION_COOKIE_NAME)
    return session_store.get_username(token) is not None


@app.get("/", include_in_schema=False)
async def serve_index(request: Request):
    if not _is_logged_in(request):
        return RedirectResponse(url="/login")
    return FileResponse(TEMPLATES_DIR / "index.html")


@app.get("/login", include_in_schema=False)
async def serve_login(request: Request):
    if _is_logged_in(request):
        return RedirectResponse(url="/")
    return FileResponse(TEMPLATES_DIR / "login.html")
