import os
import re
import psycopg2
from pathlib import Path
from dotenv import load_dotenv

backend_dir = Path(__file__).resolve().parent
load_dotenv(backend_dir / ".env")

db_url = os.environ.get("DATABASE_URL")
if not db_url:
    print("No DATABASE_URL found in .env")
    exit(1)

print("Wiping database table...")
try:
    with psycopg2.connect(db_url) as conn:
        with conn.cursor() as cur:
            cur.execute('DELETE FROM "Microsoft_Reports_Knowledge";')
            print(f"Deleted rows: {cur.rowcount}")
except Exception as e:
    print(f"Failed to wipe table: {e}")
    exit(1)

print("\nRenaming files...")
data_dir = backend_dir / "app" / "data" / "Microsoft report"

for filepath in data_dir.rglob("*.*"):
    if not filepath.is_file(): 
        continue
    
    old_name = filepath.name
    new_name = old_name
    
    # 1. Annual reports
    # 2021_Annual_Report.docx -> Microsoft-2021-annual-report.docx
    m = re.search(r'(\d{4})_Annual_?Report', old_name, re.IGNORECASE)
    if m:
        year = m.group(1)
        new_name = f"Microsoft-{year}-annual-report{filepath.suffix}"
    
    # 2. Quarterly reports
    # FY25Q1 -> Microsoft-Q1-2025
    m2 = re.search(r'FY(\d{2})[Qq](\d)', old_name, re.IGNORECASE)
    if m2:
        year = "20" + m2.group(1)
        q = m2.group(2)
        
        doc_type = "investor-update"
        old_lower = old_name.lower()
        if "transcript" in old_lower:
            doc_type = "earnings-prepared-remarks"
        elif "pressrelease" in old_lower or "press_release" in old_lower:
            doc_type = "press-release"
        elif "slides" in old_lower or "outlook" in old_lower:
            doc_type = "earnings-presentation"
            
        new_name = f"Microsoft-Q{q}-{year}-{doc_type}{filepath.suffix}"

    if old_name != new_name:
        new_path = filepath.with_name(new_name)
        # Avoid overriding if collision
        counter = 1
        while new_path.exists():
            new_path = filepath.with_name(f"{new_name.rsplit('.', 1)[0]}_{counter}{filepath.suffix}")
            counter += 1
            
        filepath.rename(new_path)
        print(f"Renamed: {old_name} \n      -> {new_path.name}")
        
print("Done!")
