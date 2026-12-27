"""
Run the schema SQL directly against Supabase PostgreSQL.
"""

import os
from dotenv import load_dotenv
import psycopg2

load_dotenv()

# Supabase PostgreSQL connection string (set DATABASE_URL in .env or environment)
# Format: postgresql://postgres:[PASSWORD]@db.[PROJECT_REF].supabase.co:5432/postgres
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL environment variable is required.")

def run_schema():
    """Execute the schema SQL file."""
    
    print("Connecting to Supabase PostgreSQL...")
    
    try:
        conn = psycopg2.connect(DATABASE_URL)
        conn.autocommit = True
        cursor = conn.cursor()
        print("✅ Connected!")
        
        # Read schema file
        with open("supabase_schema.sql", "r") as f:
            schema_sql = f.read()
        
        print("Running schema SQL...")
        cursor.execute(schema_sql)
        print("✅ Schema created successfully!")
        
        # Verify tables exist
        cursor.execute("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public' 
            AND table_type = 'BASE TABLE'
        """)
        tables = cursor.fetchall()
        print(f"\n✅ Tables created: {[t[0] for t in tables]}")
        
        cursor.close()
        conn.close()
        
        print("\n" + "="*50)
        print("🎉 DATABASE READY!")
        print("="*50)
        
    except Exception as e:
        print(f"❌ Error: {e}")
        raise

if __name__ == "__main__":
    run_schema()
