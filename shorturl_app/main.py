"""Сервис сокращения URL: создаёт короткие ссылки, редиректит и отдаёт статистику."""

import os
import secrets
import sqlite3
import string
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field, HttpUrl

DATA_DIR = Path(os.getenv("DATA_DIR", Path(__file__).parent / "data"))
DB_PATH = DATA_DIR / "shorturl.db"

ALPHABET = string.ascii_letters + string.digits
SHORT_ID_LENGTH = 6


@contextmanager
def get_connection():
    """Открывает соединение, коммитит транзакцию при успехе и всегда закрывает."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS urls (
                short_id   TEXT    PRIMARY KEY,
                full_url   TEXT    NOT NULL,
                created_at TEXT    NOT NULL,
                clicks     INTEGER NOT NULL DEFAULT 0
            )
            """
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Short URL Service",
    description="Сокращение ссылок. Данные (short_id -> full_url) хранятся в SQLite.",
    version="1.0.0",
    lifespan=lifespan,
)


class ShortenRequest(BaseModel):
    url: HttpUrl = Field(..., examples=["https://fastapi.tiangolo.com/tutorial/"])


class ShortenResponse(BaseModel):
    short_id: str
    short_url: str
    full_url: str


class UrlStats(BaseModel):
    short_id: str
    full_url: str
    created_at: str
    clicks: int


def generate_short_id() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(SHORT_ID_LENGTH))


@app.post("/shorten", response_model=ShortenResponse, status_code=status.HTTP_201_CREATED)
def shorten(body: ShortenRequest, request: Request) -> ShortenResponse:
    full_url = str(body.url)
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with get_connection() as conn:
        for _ in range(10):
            short_id = generate_short_id()
            try:
                conn.execute(
                    "INSERT INTO urls (short_id, full_url, created_at) VALUES (?, ?, ?)",
                    (short_id, full_url, created_at),
                )
                break
            except sqlite3.IntegrityError:
                continue
        else:
            raise HTTPException(status_code=500, detail="Не удалось сгенерировать short_id")
    return ShortenResponse(
        short_id=short_id,
        short_url=str(request.base_url) + short_id,
        full_url=full_url,
    )


@app.get("/stats/{short_id}", response_model=UrlStats)
def stats(short_id: str) -> UrlStats:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM urls WHERE short_id = ?", (short_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Короткая ссылка не найдена")
    return UrlStats(**dict(row))


@app.get("/{short_id}", status_code=status.HTTP_307_TEMPORARY_REDIRECT)
def redirect(short_id: str) -> RedirectResponse:
    with get_connection() as conn:
        row = conn.execute("SELECT full_url FROM urls WHERE short_id = ?", (short_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Короткая ссылка не найдена")
        conn.execute("UPDATE urls SET clicks = clicks + 1 WHERE short_id = ?", (short_id,))
    return RedirectResponse(url=row["full_url"], status_code=status.HTTP_307_TEMPORARY_REDIRECT)
