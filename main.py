import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from typing import Literal

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

DB_PATH = "news.db"


def get_connection():       #데이터베이스에 연결하는 함수
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():      #표 준비 함수
    with closing(get_connection()) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                author TEXT NOT NULL,
                category TEXT NOT NULL,
                createdAt TEXT NOT NULL,
                updatedAt TEXT NOT NULL
            )
        """)
        conn.commit()


init_db()
app = FastAPI()


class ArticleInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=100)
    content: str = Field(min_length=1, max_length=5000)
    author: str = Field(min_length=1, max_length=30)
    category: Literal["TECH", "SOCIETY", "CULTURE"]

    @field_validator("title", "content", "author")
    @classmethod
    def not_blank(cls, value):
        if value.strip() == "":
            raise ValueError("공백만 입력할 수 없습니다.")
        return value


MESSAGES = {
    "title": "title은 1~100자의 문자열이어야 합니다.",
    "content": "content는 1~5000자의 문자열이어야 합니다.",
    "author": "author는 1~30자의 문자열이어야 합니다.",
    "category": "category는 TECH, SOCIETY, CULTURE 중 하나여야 합니다.",
}


@app.exception_handler(RequestValidationError)
def handle_validation_error(request: Request, exc: RequestValidationError):
    field = exc.errors()[0]["loc"][-1]
    message = MESSAGES.get(field, "요청 내용을 확인해 주세요.")
    return JSONResponse(
        status_code=400,
        content={
            "error": "VALIDATION_ERROR",
            "message": message
        },
    )

def now_text():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def find_article(conn, article_id):
    row = conn.execute(
        "SELECT * FROM articles WHERE id = ?", (article_id,)
    ).fetchone()
    if row is None:
        return None
    return dict(row)

@app.post("/api/articles", status_code=201)
def create_article(article: ArticleInput):
    now = now_text()
    with closing(get_connection()) as conn:
        cursor = conn.execute(
            """
            INSERT INTO articles
                (title, content, author, category, createdAt, updatedAt)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (article.title, article.content, article.author, article.category, now, now)
        )
        conn.commit()
        return find_article(conn, cursor.lastrowid)


def not_found():
    return JSONResponse(
        status_code=404,
        content={
            "error": "ARTICLE_NOT_FOUND",
            "message": "해당 기사를 찾을 수 없습니다.",
        },
    )


@app.get("/api/articles")
def list_articles():
    with closing(get_connection()) as conn:
        rows = conn.execute(
            "SELECT * FROM articles ORDER BY id DESC"
        ).fetchall()
    articles = [dict(row) for row in rows]
    return {"articles": articles, "total": len(articles)}


@app.get("/api/articles/{article_id}")
def get_article(article_id: int):
    with closing(get_connection()) as conn:
        article = find_article(conn, article_id)
    if article is None:
        return not_found()
    return article


@app.put("/api/articles/{article_id}")
def update_article(article_id: int, article: ArticleInput):
    with closing(get_connection()) as conn:
        if find_article(conn, article_id) is None:
            return not_found()
        conn.execute(
            """
            UPDATE articles
            SET title = ?, content = ?, author = ?, category = ?, updatedAt = ?
            WHERE id = ?
            """,
            (article.title, article.content, article.author,
             article.category, now_text(), article_id)
        )
        conn.commit()
        return find_article(conn, article_id)


@app.delete("/api/articles/{article_id}", status_code=204)
def delete_article(article_id: int):
    with closing(get_connection()) as conn:
        if find_article(conn, article_id) is None:
            return not_found()
        conn.execute("DELETE FROM articles WHERE id = ?", (article_id,))
        conn.commit()
    return Response(status_code=204)