"""ToDo-сервис: CRUD для списка задач с хранением в SQLite."""

import os
import sqlite3
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response, status
from pydantic import BaseModel, Field

DATA_DIR = Path(os.getenv("DATA_DIR", Path(__file__).parent / "data"))
DB_PATH = DATA_DIR / "todo.db"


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
            CREATE TABLE IF NOT EXISTS items (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                title       TEXT    NOT NULL,
                description TEXT,
                completed   INTEGER NOT NULL DEFAULT 0
            )
            """
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="ToDo Service",
    description="CRUD-операции для списка задач. Данные хранятся в SQLite.",
    version="1.0.0",
    lifespan=lifespan,
)


class ItemCreate(BaseModel):
    title: str = Field(..., min_length=1, examples=["Купить молоко"])
    description: str | None = Field(None, examples=["2 литра"])
    completed: bool = False


class ItemUpdate(BaseModel):
    title: str | None = Field(None, min_length=1)
    description: str | None = None
    completed: bool | None = None


class Item(BaseModel):
    id: int
    title: str
    description: str | None
    completed: bool


def row_to_item(row: sqlite3.Row) -> Item:
    return Item(
        id=row["id"],
        title=row["title"],
        description=row["description"],
        completed=bool(row["completed"]),
    )


def fetch_item(conn: sqlite3.Connection, item_id: int) -> Item:
    row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    return row_to_item(row)


@app.post("/items", response_model=Item, status_code=status.HTTP_201_CREATED)
def create_item(item: ItemCreate) -> Item:
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO items (title, description, completed) VALUES (?, ?, ?)",
            (item.title, item.description, int(item.completed)),
        )
        return fetch_item(conn, cur.lastrowid)


@app.get("/items", response_model=list[Item])
def list_items() -> list[Item]:
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM items ORDER BY id").fetchall()
    return [row_to_item(r) for r in rows]


@app.get("/items/{item_id}", response_model=Item)
def get_item(item_id: int) -> Item:
    with get_connection() as conn:
        return fetch_item(conn, item_id)


@app.put("/items/{item_id}", response_model=Item)
def update_item(item_id: int, item: ItemUpdate) -> Item:
    with get_connection() as conn:
        current = fetch_item(conn, item_id)
        changes = item.model_dump(exclude_unset=True)
        updated = current.model_copy(update=changes)
        conn.execute(
            "UPDATE items SET title = ?, description = ?, completed = ? WHERE id = ?",
            (updated.title, updated.description, int(updated.completed), item_id),
        )
        return fetch_item(conn, item_id)


@app.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(item_id: int) -> Response:
    with get_connection() as conn:
        fetch_item(conn, item_id)
        conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
