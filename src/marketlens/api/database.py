from fastapi import HTTPException
from mysql.connector import Error

from marketlens.pipeline.load_financial_gold import connect


def fetch_rows(sql, params=()):
    try:
        with connect() as db, db.cursor(dictionary=True) as cursor:
            cursor.execute(sql, params)
            return cursor.fetchall()
    except (Error, KeyError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="Financial database unavailable") from exc
