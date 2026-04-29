import sqlite3
import uuid
import time
import os
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def get_db():
    return sqlite3.connect(os.path.join(BASE_DIR, 'profiles.db'))


def create_tables():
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

    # Users table (NEW)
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

    c.execute("CREATE INDEX IF NOT EXISTS idx_gender ON profiles(gender)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_country ON profiles(country_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_age ON profiles(age)")

    conn.commit()
    conn.close()


def generate_uuid_v7():
    timestamp = int(time.time() * 1000)
    rand = uuid.uuid4().hex[:12]
    return f"{timestamp:x}-{rand}"


# =========================
# USER FUNCTIONS
# =========================
def save_user(user):
    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT * FROM users WHERE github_id=?", (user['github_id'],))
    existing = c.fetchone()

    if existing:
        c.execute("""
            UPDATE users SET username=?, email=?, avatar_url=?, last_login_at=?
            WHERE github_id=?
        """, (
            user['username'],
            user['email'],
            user['avatar_url'],
            user['last_login_at'],
            user['github_id']
        ))
    else:
        c.execute('''
            INSERT INTO users VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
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

    conn.commit()
    conn.close()


def get_user_by_github_id(github_id):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE github_id=?", (github_id,))
    row = c.fetchone()
    conn.close()
    return row


# =========================
# PROFILE FUNCTIONS
# =========================
def save_profile(p):
    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT * FROM profiles WHERE name=?", (p['name'],))
    existing = c.fetchone()

    if existing:
        conn.close()
        return dict(zip([d[0] for d in c.description], existing)), True

    c.execute('''
        INSERT INTO profiles VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', tuple(p.values()))

    conn.commit()
    conn.close()
    return p, False


def delete_profile(id):
    conn = get_db()
    c = conn.cursor()
    c.execute("DELETE FROM profiles WHERE id=?", (id,))
    conn.commit()
    deleted = c.rowcount > 0
    conn.close()
    return deleted


def get_all_profiles(filters, sort_by, order, page, limit):
    conn = get_db()
    c = conn.cursor()

    where = []
    params = []

    if filters:
        if 'gender' in filters:
            where.append("gender=?")
            params.append(filters['gender'])

        if 'age_group' in filters:
            where.append("age_group=?")
            params.append(filters['age_group'])

        if 'country_id' in filters:
            where.append("country_id=?")
            params.append(filters['country_id'])

        if 'min_age' in filters:
            where.append("age>=?")
            params.append(filters['min_age'])

        if 'max_age' in filters:
            where.append("age<=?")
            params.append(filters['max_age'])

    where_sql = " AND ".join(where) if where else "1=1"

    c.execute(f"SELECT COUNT(*) FROM profiles WHERE {where_sql}", params)
    total = c.fetchone()[0]

    offset = (page - 1) * limit

    query = f"""
    SELECT id, name, gender, age, age_group, country_id, created_at
    FROM profiles
    WHERE {where_sql}
    ORDER BY {sort_by} {order}
    LIMIT ? OFFSET ?
    """

    c.execute(query, params + [limit, offset])
    rows = c.fetchall()

    conn.close()

    return [dict(zip(
        ['id','name','gender','age','age_group','country_id','created_at'], r
    )) for r in rows], total