import hashlib
import json
import secrets
from pathlib import Path
from threading import Lock

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
USERS_FILE = DATA_DIR / "users.json"

_lock = Lock()

DEFAULT_USERNAME = "CPU26"
DEFAULT_PASSWORD = "cpur.in"


def _hash_password(password: str, salt: str) -> str:
    return hashlib.sha256((salt + password).encode("utf-8")).hexdigest()


def _seed_default_user() -> dict:
    salt = secrets.token_hex(16)
    return {
        "salt": salt,
        "password_hash": _hash_password(DEFAULT_PASSWORD, salt),
        "contact": "",
    }


def _save_users(users: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=2)


def _load_users() -> dict:
    if not USERS_FILE.exists():
        users = {DEFAULT_USERNAME: _seed_default_user()}
        _save_users(users)
        return users
    with open(USERS_FILE, "r", encoding="utf-8") as f:
        users = json.load(f)
    if DEFAULT_USERNAME not in users:
        users[DEFAULT_USERNAME] = _seed_default_user()
        _save_users(users)
    return users


def verify_user(username: str, password: str) -> bool:
    with _lock:
        users = _load_users()
    user = users.get(username)
    if not user:
        return False
    return _hash_password(password, user["salt"]) == user["password_hash"]


def user_exists(username: str) -> bool:
    with _lock:
        users = _load_users()
    return username in users


def create_user(username: str, password: str, contact: str) -> None:
    with _lock:
        users = _load_users()
        if username in users:
            raise ValueError("Username already exists")
        salt = secrets.token_hex(16)
        users[username] = {
            "salt": salt,
            "password_hash": _hash_password(password, salt),
            "contact": contact,
        }
        _save_users(users)
