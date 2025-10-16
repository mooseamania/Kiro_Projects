#!/usr/bin/env python3
"""
Database migration script to add new columns to the User table
"""
import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()

def migrate_database():
    # Get database URL from environment
    database_url = os.getenv('DATABASE_URL', 'postgresql://seamusow@localhost:5432/photo_app')
    
    # Parse the database URL
    if database_url.startswith('postgresql://'):
        # Remove postgresql:// prefix
        db_info = database_url[13:]
        if '@' in db_info:
            user_host, db_name = db_info.split('/')
            if '@' in user_host:
                user, host_port = user_host.split('@')
                if ':' in host_port:
                    host, port = host_port.split(':')
                else:
                    host, port = host_port, '5432'
            else:
                user, host, port = 'seamusow', 'localhost', '5432'
        else:
            user, host, port, db_name = 'seamusow', 'localhost', '5432', 'photo_app'
    
    try:
        # Connect to PostgreSQL
        conn = psycopg2.connect(
            host=host,
            port=port,
            database=db_name,
            user=user
        )
        
        cursor = conn.cursor()
        
        # Check if columns already exist
        cursor.execute("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name = 'user' AND column_name IN ('first_name', 'last_name', 'telephone')
        """)
        
        existing_columns = [row[0] for row in cursor.fetchall()]
        
        # Add missing columns
        if 'first_name' not in existing_columns:
            print("Adding first_name column...")
            cursor.execute('ALTER TABLE "user" ADD COLUMN first_name VARCHAR(50)')
            
        if 'last_name' not in existing_columns:
            print("Adding last_name column...")
            cursor.execute('ALTER TABLE "user" ADD COLUMN last_name VARCHAR(50)')
            
        if 'telephone' not in existing_columns:
            print("Adding telephone column...")
            cursor.execute('ALTER TABLE "user" ADD COLUMN telephone VARCHAR(20)')
        
        # Commit changes
        conn.commit()
        print("Database migration completed successfully!")
        
    except Exception as e:
        print(f"Error during migration: {e}")
        if conn:
            conn.rollback()
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

if __name__ == '__main__':
    migrate_database()