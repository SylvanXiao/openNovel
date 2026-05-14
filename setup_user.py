import sqlite3
import hashlib

conn = sqlite3.connect('data/opennovel.db')
cursor = conn.cursor()

# Check existing tables
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()
print('Tables:', tables)

# Create users table if not exists
cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        email TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
''')
conn.commit()

# Create test user with password 'test123'
try:
    password_hash = hashlib.sha256('test123'.encode()).hexdigest()
    cursor.execute('INSERT INTO users (username, password_hash) VALUES (?, ?)', ('test', password_hash))
    conn.commit()
    print('Created test user: test/test123')
except Exception as e:
    print(f'Error: {e}')

cursor.execute('SELECT id, username FROM users')
print('Users:', cursor.fetchall())
conn.close()
