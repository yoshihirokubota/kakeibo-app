"""
家計簿アプリ - FastAPI バックエンド
REST APIサーバー
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from datetime import datetime
from typing import List, Optional
import sqlite3
import json
from pathlib import Path

# FastAPIアプリケーションを初期化
app = FastAPI(
    title="家計簿API",
    description="家計簿アプリのバックエンド API",
    version="1.0.0"
)

# CORS設定（モバイルアプリからのアクセスを許可）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# データモデル
class Transaction(BaseModel):
    """取引データモデル"""
    type: str  # "収入" or "支出"
    amount: float
    category: str
    description: Optional[str] = None
    date: Optional[str] = None


class TransactionResponse(BaseModel):
    """取引レスポンスモデル"""
    id: int
    type: str
    amount: float
    category: str
    description: Optional[str] = None
    date: str


class Statistics(BaseModel):
    """統計情報モデル"""
    total_income: float
    total_expense: float
    balance: float
    by_category: dict


# データベース初期化
DB_PATH = Path(__file__).parent / "kakeibo.db"


def init_db():
    """データベースを初期化"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL,
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            description TEXT,
            date TEXT NOT NULL
        )
    ''')

    conn.commit()
    conn.close()


def get_db_connection():
    """データベース接続を取得"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# アプリケーション起動時にDB初期化
@app.on_event("startup")
async def startup_event():
    """アプリケーション起動時の処理"""
    init_db()


# ルート

@app.get("/")
async def root():
    """ルートエンドポイント"""
    return {
        "message": "家計簿API",
        "version": "1.0.0",
        "docs": "/docs"
    }


@app.get("/api/transactions", response_model=List[TransactionResponse])
async def get_transactions():
    """全ての取引を取得"""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM transactions ORDER BY date DESC')
    rows = cursor.fetchall()
    conn.close()

    transactions = []
    for row in rows:
        transactions.append(TransactionResponse(
            id=row['id'],
            type=row['type'],
            amount=row['amount'],
            category=row['category'],
            description=row['description'],
            date=row['date']
        ))

    return transactions


@app.post("/api/transactions", response_model=TransactionResponse)
async def create_transaction(transaction: Transaction):
    """新しい取引を作成"""
    if transaction.amount <= 0:
        raise HTTPException(status_code=400, detail="金額は0より大きい必要があります")

    if transaction.type not in ["収入", "支出"]:
        raise HTTPException(status_code=400, detail="タイプは '収入' または '支出' である必要があります")

    date = transaction.date or datetime.now().isoformat()

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('''
        INSERT INTO transactions (type, amount, category, description, date)
        VALUES (?, ?, ?, ?, ?)
    ''', (transaction.type, transaction.amount, transaction.category, transaction.description, date))

    conn.commit()
    transaction_id = cursor.lastrowid
    conn.close()

    return TransactionResponse(
        id=transaction_id,
        type=transaction.type,
        amount=transaction.amount,
        category=transaction.category,
        description=transaction.description,
        date=date
    )


@app.put("/api/transactions/{transaction_id}", response_model=TransactionResponse)
async def update_transaction(transaction_id: int, transaction: Transaction):
    """取引を更新"""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM transactions WHERE id = ?', (transaction_id,))
    row = cursor.fetchone()

    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="取引が見つかりません")

    date = transaction.date or row['date']

    cursor.execute('''
        UPDATE transactions
        SET type = ?, amount = ?, category = ?, description = ?, date = ?
        WHERE id = ?
    ''', (transaction.type, transaction.amount, transaction.category, transaction.description, date, transaction_id))

    conn.commit()
    conn.close()

    return TransactionResponse(
        id=transaction_id,
        type=transaction.type,
        amount=transaction.amount,
        category=transaction.category,
        description=transaction.description,
        date=date
    )


@app.delete("/api/transactions/{transaction_id}")
async def delete_transaction(transaction_id: int):
    """取引を削除"""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM transactions WHERE id = ?', (transaction_id,))
    row = cursor.fetchone()

    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="取引が見つかりません")

    cursor.execute('DELETE FROM transactions WHERE id = ?', (transaction_id,))
    conn.commit()
    conn.close()

    return {"message": "取引を削除しました"}


@app.get("/api/statistics", response_model=Statistics)
async def get_statistics():
    """統計情報を取得"""
    conn = get_db_connection()
    cursor = conn.cursor()

    # 全取引を取得
    cursor.execute('SELECT * FROM transactions')
    rows = cursor.fetchall()
    conn.close()

    total_income = 0
    total_expense = 0
    by_category = {}

    for row in rows:
        amount = row['amount']
        category = row['category']

        if row['type'] == '収入':
            total_income += amount
        else:
            total_expense += amount

        if category not in by_category:
            by_category[category] = 0
        by_category[category] += amount

    balance = total_income - total_expense

    return Statistics(
        total_income=total_income,
        total_expense=total_expense,
        balance=balance,
        by_category=by_category
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
