import secrets
from threading import Lock

SESSION_COOKIE_NAME = "shayari_session"

_sessions: dict[str, str] = {}
_lock = Lock()


def create_session(username: str) -> str:
    token = secrets.token_hex(32)
    with _lock:
        _sessions[token] = username
    return token


def get_username(token: str | None) -> str | None:
    if not token:
        return None
    with _lock:
        return _sessions.get(token)


def destroy_session(token: str | None) -> None:
    if not token:
        return
    with _lock:
        _sessions.pop(token, None)
