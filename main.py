from fastapi import FastAPI, Request, HTTPException
import mysql.connector
import os
import logging
from logging.handlers import RotatingFileHandler

# =========================
# 1) Logging Setup
# =========================
os.makedirs("logs", exist_ok=True)

LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
formatter = logging.Formatter(LOG_FORMAT)

file_handler = RotatingFileHandler(
    filename="logs/app.log",
    maxBytes=1024 * 1024,   # 1MB
    backupCount=5,
    encoding="utf-8"
)
file_handler.setFormatter(formatter)

console_handler = logging.StreamHandler()
console_handler.setFormatter(formatter)

root_logger = logging.getLogger()
root_logger.setLevel(logging.INFO)

# 핸들러 중복 추가 방지 (reload 때 로그 중복 찍히는 문제 방지)
if not root_logger.handlers:
    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)

# uvicorn 로그도 동일 핸들러로 통일
for logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
    _logger = logging.getLogger(logger_name)
    _logger.handlers = []
    _logger.propagate = True

# =========================
# 2) FastAPI App
# =========================
app = FastAPI()

# =========================
# 3) DB Connection
# =========================
def get_db():
    return mysql.connector.connect(
        host="localhost",
        port=3306,
        user="tester",
        password="tester",
        database="llmagent"
    )

# =========================
# 4) Endpoints
# =========================
@app.post("/todos")
async def create_todo(request: Request):
    body = await request.json()
    content = body.get("content")

    if not content:
        logging.error("제목이 없는 할 일 생성 시도: content missing")
        raise HTTPException(status_code=400, detail="content is required")

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("INSERT INTO todo (content) VALUES (%s)", (content,))
    conn.commit()

    todo_id = cursor.lastrowid
    logging.info(f"새로운 할 일 생성 완료: ID {todo_id}")

    cursor.execute("SELECT id, content, created_at FROM todo WHERE id = %s", (todo_id,))
    row = cursor.fetchone()

    cursor.close()
    conn.close()

    return {"id": row[0], "content": row[1], "created_at": str(row[2])}

@app.get("/todos")
def get_todos():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT id, content, created_at FROM todo ORDER BY id DESC")
    rows = cursor.fetchall()

    cursor.close()
    conn.close()

    return [{"id": r[0], "content": r[1], "created_at": str(r[2])} for r in rows]

@app.delete("/todos/{todo_id}")
def delete_todo(todo_id: int):
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM todo WHERE id = %s", (todo_id,))
    conn.commit()
    affected = cursor.rowcount

    cursor.close()
    conn.close()

    if affected == 0:
        logging.error(f"없는 todo 삭제 시도: ID {todo_id}")
        raise HTTPException(status_code=404, detail="Todo not found")

    logging.info(f"할 일 삭제 완료: ID {todo_id}")
    return {"message": "Todo deleted", "id": todo_id}
