
import sqlite3
import uuid
import time
from datetime import datetime, timezone

def get_db():
    """Get database connection"""
    return sqlite3.connect('/home/Nonzillions/stage-3/profiles.db')

def create_tables():
    """Create all necessary tables"""
    conn = get_db()
    c = conn.cursor()

    # Profiles table
    c.execute('''
        CREATE TABLE IF NOT EXISTS profiles (
            id TEXT PRIMARY KEY,
            name TEXT UNIQUE,
            gender TEXT,
            gender_probability REAL,
            age INTEGER,
            age_group TEXT,
            country_id TEXT,
            country_name TEXT,
            country_probability REAL,
            created_at TEXT
        )
    ''')

    # Users table
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            github_id TEXT UNIQUE,
            username TEXT,
            email TEXT,
            avatar_url TEXT,
            role TEXT DEFAULT 'analyst',
            is_active INTEGER DEFAULT 1,
            last_login_at TEXT,
            created_at TEXT
        )
    ''')

    # Refresh tokens table
    c.execute('''
        CREATE TABLE IF NOT EXISTS refresh_tokens (
            id TEXT PRIMARY KEY,
            user_id TEXT,
            token TEXT UNIQUE,
            expires_at TEXT,
            created_at TEXT
        )
    ''')

    conn.commit()
    conn.close()
    print("✅ Tables created")

def generate_uuid_v7():
    """Generate UUID v7"""
    timestamp = int(time.time() * 1000)
    rand = uuid.uuid4().hex[:12]
    return f"{timestamp:x}-{rand}"# =========================
# REFRESH TOKEN FUNCTIONS
# =========================
def save_refresh_token(user_id, token, expires_at):
    """Save a refresh token in the database"""
    conn = get_db()
    c = conn.cursor()

    # Create refresh_tokens table if not exists
    c.execute('''
        CREATE TABLE IF NOT EXISTS refresh_tokens (
            id TEXT PRIMARY KEY,
            user_id TEXT,
            token TEXT UNIQUE,
            expires_at TEXT,
            created_at TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')

    token_id = generate_uuid_v7()
    created_at = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')

    c.execute('''
        INSERT INTO refresh_tokens (id, user_id, token, expires_at, created_at)
        VALUES (?, ?, ?, ?, ?)
    ''', (token_id, user_id, token, expires_at, created_at))

    conn.commit()
    conn.close()
    return token_id


def get_refresh_token(token):
    """Get refresh token from database"""
    conn = get_db()
    c = conn.cursor()

    # Ensure table exists
    c.execute('''
        SELECT * FROM refresh_tokens WHERE token = ?
    ''', (token,))

    row = c.fetchone()
    conn.close()

    if row:
        return {
            'id': row[0],
            'user_id': row[1],
            'token': row[2],
            'expires_at': row[3],
            'created_at': row[4]
        }
    return None


def delete_refresh_token(token):
    """Delete a refresh token (invalidate it)"""
    conn = get_db()
    c = conn.cursor()
    c.execute("DELETE FROM refresh_tokens WHERE token = ?", (token,))
    deleted = c.rowcount > 0
    conn.commit()
    conn.close()
    return deleted


def delete_user_refresh_tokens(user_id):
    """Delete all refresh tokens for a user"""
    conn = get_db()
    c = conn.cursor()
    c.execute("DELETE FROM refresh_tokens WHERE user_id = ?", (user_id,))
    deleted = c.rowcount
    conn.commit()
    conn.close()
    return deleted


def get_user_by_id(user_id):
    """Get user by ID"""
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    row = c.fetchone()
    conn.close()

    if row:
        return {
            'id': row[0],
            'github_id': row[1],
            'username': row[2],
            'email': row[3],
            'avatar_url': row[4],
            'role': row[5],
            'is_active': row[6],
            'last_login_at': row[7],
            'created_at': row[8]
        }
    return None


def get_profile_by_id(profile_id):
    """Get profile by ID"""
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM profiles WHERE id = ?", (profile_id,))
    row = c.fetchone()
    conn.close()

    if row:
        columns = ['id', 'name', 'gender', 'gender_probability', 'age', 'age_group',
                   'country_id', 'country_name', 'country_probability', 'created_at']
        return dict(zip(columns, row))
    return None


def save_user(user):
    """Save or update user in database"""
    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT * FROM users WHERE github_id = ?", (user['github_id'],))
    existing = c.fetchone()

    if existing:
        # Update existing user
        c.execute('''
            UPDATE users
            SET username=?, email=?, avatar_url=?, role=?, last_login_at=?
            WHERE github_id=?
        ''', (
            user['username'],
            user['email'],
            user['avatar_url'],
            user['role'],
            user['last_login_at'],
            user['github_id']
        ))
        user_id = existing[0]
    else:
        # Insert new user
        c.execute('''
            INSERT INTO users (id, github_id, username, email, avatar_url, role, is_active, last_login_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            user['id'],
            user['github_id'],
            user['username'],
            user['email'],
            user['avatar_url'],
            user['role'],
            user['is_active'],
            user['last_login_at'],
            user['created_at']
        ))
        user_id = user['id']

    conn.commit()
    conn.close()

    return get_user_by_id(user_id)