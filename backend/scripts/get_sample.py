import os
import psycopg2
from dotenv import load_dotenv
from pathlib import Path

def fetch_sample():
    env_path = Path("c:/Users/Lenovo/Desktop/cfo/Project-Starva/starva-be/.env")
    load_dotenv(env_path)
    
    db_url = os.getenv("DATABASE_URL")
    try:
        conn = psycopg2.connect(db_url)
        cur = conn.cursor()
        cur.execute("SELECT content FROM \"Microsoft_Reports_Knowledge\" WHERE source = 'sample_data.json'")
        rows = cur.fetchall()
        if rows:
            print(rows[0][0])
        cur.close()
        conn.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    fetch_sample()
