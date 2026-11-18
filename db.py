import os

import psycopg2


def get_connection():
    
    return psycopg2.connect(
        dbname=os.getenv("DB_NAME", "autopark"),
        user=os.getenv("DB_USER", "eleinar"),
        password=os.getenv("DB_PASSWORD", "123"),
        host=os.getenv("DB_HOST", "pgubuntu"),
        port=os.getenv("DB_PORT", "5432"),
    )