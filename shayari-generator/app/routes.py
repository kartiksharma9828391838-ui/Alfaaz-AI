from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from app.auth_routes import get_current_user
from app.models import ShayariRequest, ShayariResponse
from app.shayari_service import (
    ShayariConfigurationError,
    ShayariGenerationError,
    generate_shayari,
)


router = APIRouter()
history: list[ShayariResponse] = []
generation_history: list[dict[str, str]] = []


def _normalize_key(value: str | None) -> str:
    return (value or "").strip().lower()


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/generate-shayari", response_model=ShayariResponse)
async def create_shayari(
    payload: ShayariRequest, username: str = Depends(get_current_user)
) -> ShayariResponse:
    mood = payload.mood.strip()
    keywords_key = _normalize_key(payload.keywords)
    language_key = payload.language_style
    recent_same_mood = [
        item["shayari"]
        for item in generation_history
        if item["mood"] == mood.lower()
        and item["keywords"] == keywords_key
        and item["language_style"] == language_key
    ]
    try:
        shayari = generate_shayari(
            mood=mood,
            keywords=payload.keywords,
            language_style=payload.language_style,
            previous_shayaris=recent_same_mood,
        )
    except ShayariConfigurationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except ShayariGenerationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    response = ShayariResponse(
        shayari=shayari,
        mood=mood,
        timestamp=datetime.now(timezone.utc),
    )
    history.insert(0, response)
    del history[10:]
    generation_history.insert(
        0,
        {
            "shayari": shayari,
            "mood": mood.lower(),
            "keywords": keywords_key,
            "language_style": language_key,
        },
    )
    del generation_history[50:]
    return response


@router.get("/history", response_model=list[ShayariResponse])
async def get_history(username: str = Depends(get_current_user)) -> list[ShayariResponse]:
    return history
