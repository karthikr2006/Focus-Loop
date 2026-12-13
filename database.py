"""
FocusLoop Database Module
SQLite Database connection, schema setup, CRUD helpers, and realistic demo seed data.
"""

import os
import sqlite3
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash, check_password_hash

DB_NAME = os.environ.get(
    "DATABASE_PATH",
    "/tmp/focusloop.db" if os.environ.get("VERCEL")
    else os.path.join(os.path.dirname(os.path.abspath(__file__)), "focusloop.db")
)


def get_db_connection():
    """Returns a SQLite connection with row factory enabled."""
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    """Initializes the database schema matching the FocusLoop specification."""
    conn = get_db_connection()
    cursor = conn.cursor()

    # 1. Users Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # 2. ScreenTime Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS screentime (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            total_hours REAL NOT NULL,
            app_category TEXT NOT NULL,
            notes TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    # 3. StudySessions Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS study_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            duration_minutes INTEGER NOT NULL,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            status TEXT NOT NULL CHECK(status IN ('completed', 'interrupted')),
            notes TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    # 4. Distractions Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS distractions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER,
            user_id INTEGER NOT NULL,
            distraction_category TEXT NOT NULL,
            reason TEXT NOT NULL,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (session_id) REFERENCES study_sessions(id) ON DELETE SET NULL
        )
    """)

    # 5. Recommendations Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS recommendations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            suggestion_text TEXT NOT NULL,
            generated_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            category TEXT DEFAULT 'general',
            priority TEXT DEFAULT 'medium',
            status TEXT DEFAULT 'active',
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    # 6. App Time Limits Table (Digital Wellbeing Auto-Blocker)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS app_limits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            app_name TEXT NOT NULL,
            app_category TEXT NOT NULL,
            daily_limit_minutes INTEGER NOT NULL,
            domains TEXT DEFAULT '',
            is_enabled INTEGER DEFAULT 1,
            is_blocked INTEGER DEFAULT 0,
            last_blocked_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            UNIQUE(user_id, app_name)
        )
    """)

    # 7. Auto-Block Events Audit Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS block_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            limit_id INTEGER,
            app_name TEXT NOT NULL,
            used_minutes REAL NOT NULL,
            limit_minutes INTEGER NOT NULL,
            action TEXT NOT NULL CHECK(action IN ('auto_blocked', 'unblocked')),
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (limit_id) REFERENCES app_limits(id) ON DELETE SET NULL
        )
    """)

    # Safe migrations for existing screentime table
    st_cols = {row["name"] for row in cursor.execute("PRAGMA table_info(screentime)").fetchall()}
    if "app_name" not in st_cols:
        cursor.execute("ALTER TABLE screentime ADD COLUMN app_name TEXT DEFAULT ''")
    if "source" not in st_cols:
        cursor.execute("ALTER TABLE screentime ADD COLUMN source TEXT DEFAULT 'manual'")

    # 8. Notifications Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            category TEXT DEFAULT 'system',
            severity TEXT DEFAULT 'info' CHECK(severity IN ('info', 'success', 'warning', 'danger')),
            action_url TEXT DEFAULT '',
            is_read INTEGER DEFAULT 0,
            dedup_key TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    # 9. Single-Task Agent Runs Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS agent_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            agent_key TEXT NOT NULL,
            agent_name TEXT NOT NULL,
            status TEXT DEFAULT 'completed',
            summary TEXT NOT NULL,
            details_json TEXT NOT NULL,
            ran_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    # 10. Automated Device Sync State Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS device_sync_state (
            user_id INTEGER PRIMARY KEY,
            auto_sync_enabled INTEGER DEFAULT 1,
            sync_interval_seconds INTEGER DEFAULT 15,
            device_name TEXT DEFAULT 'Local Device',
            last_active_app TEXT DEFAULT '',
            last_active_category TEXT DEFAULT '',
            last_window_title TEXT DEFAULT '',
            last_synced_at TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    # Safe migrations for users table (Firebase Auth & Push Notifications)
    user_cols = {row["name"] for row in cursor.execute("PRAGMA table_info(users)").fetchall()}
    if "firebase_uid" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN firebase_uid TEXT DEFAULT ''")
    if "email" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN email TEXT DEFAULT ''")
    if "fcm_token" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN fcm_token TEXT DEFAULT ''")
    if "last_firebase_sync" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN last_firebase_sync TIMESTAMP")

    conn.commit()
    conn.close()


def seed_demo_user_if_needed():
    """Seeds a realistic demo user 'student' with password 'focus123' and 7 days of realistic history."""
    conn = get_db_connection()
    cursor = conn.cursor()

    user = cursor.execute("SELECT id FROM users WHERE username = 'student'").fetchone()
    if user:
        demo_id = user["id"]
        has_limits = cursor.execute("SELECT 1 FROM app_limits WHERE user_id = ? LIMIT 1", (demo_id,)).fetchone()
        has_events = cursor.execute("SELECT 1 FROM block_events WHERE user_id = ? LIMIT 1", (demo_id,)).fetchone()
        if not has_limits and not has_events:
            sample_limits = [
                ("Instagram", "Social Media", 60, "instagram.com", 1),
                ("TikTok", "Social Media", 45, "tiktok.com", 1),
                ("YouTube", "Entertainment", 75, "youtube.com", 1),
                ("Discord", "Messaging", 60, "discord.com", 1),
            ]
            for app_name, cat, limit_mins, domains, enabled in sample_limits:
                cursor.execute("""
                    INSERT OR IGNORE INTO app_limits (user_id, app_name, app_category, daily_limit_minutes, domains, is_enabled)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (demo_id, app_name, cat, limit_mins, domains, enabled))
            conn.commit()
        conn.close()
        return demo_id

    # Create demo student
    hashed = generate_password_hash("focus123")
    cursor.execute("INSERT INTO users (username, password_hash) VALUES (?, ?)", ("student", hashed))
    user_id = cursor.lastrowid

    now = datetime.now()

    # Seed 7 days of Screen-Time Data
    screen_time_seeds = [
        # (days_ago, total_hours, category, notes)
        (6, 2.5, "Social Media", "Instagram Reels and TikTok browsing"),
        (6, 1.2, "Messaging", "Discord study group & WhatsApp chats"),
        (6, 2.0, "Entertainment", "YouTube programming tutorials & gaming streams"),
        (6, 1.8, "Productive", "Notion notes and VS Code"),

        (5, 3.0, "Social Media", "Evening scrolling before bed"),
        (5, 1.0, "Messaging", "Quick group project coordination"),
        (5, 1.5, "Entertainment", "Anime series episode during lunch"),
        (5, 2.2, "Productive", "Research papers and PDFs"),

        (4, 2.2, "Social Media", "Twitter tech feeds & reels"),
        (4, 0.8, "Messaging", "Family chat messages"),
        (4, 1.8, "Entertainment", "Twitch stream background audio"),
        (4, 2.5, "Productive", "Math problem sets"),

        (3, 3.5, "Social Media", "Heavy Instagram usage during break"),
        (3, 1.5, "Messaging", "Telegram and WhatsApp calls"),
        (3, 2.5, "Entertainment", "Netflix documentary"),
        (3, 1.5, "Productive", "Anki flashcards"),

        (2, 2.0, "Social Media", "TikTok recommendations loop"),
        (2, 1.0, "Messaging", "Discord notifications"),
        (2, 1.2, "Entertainment", "YouTube video essays"),
        (2, 3.0, "Productive", "Project code implementation"),

        (1, 1.8, "Social Media", "Checked notifications repeatedly"),
        (1, 0.9, "Messaging", "Slack and WhatsApp"),
        (1, 1.4, "Entertainment", "Music videos and clips"),
        (1, 3.5, "Productive", "Preparing for midterm exam"),

        (0, 1.5, "Social Media", "Morning feed check"),
        (0, 0.6, "Messaging", "Group chat check-ins"),
        (0, 1.0, "Entertainment", "Podcast episode"),
        (0, 2.8, "Productive", "FocusLoop study session & lecture notes"),
    ]

    for days_ago, hours, category, notes in screen_time_seeds:
        d = (now - timedelta(days=days_ago)).strftime("%Y-%m-%d")
        cursor.execute("""
            INSERT INTO screentime (user_id, date, total_hours, app_category, notes)
            VALUES (?, ?, ?, ?, ?)
        """, (user_id, d, hours, category, notes))

    # Seed 7 days of Study Sessions (completed vs interrupted)
    session_seeds = [
        # (days_ago, duration_minutes, hour, status, notes)
        (6, 25, 9, "completed", "Physics mechanics chapter 4"),
        (6, 18, 11, "interrupted", "Started thermo reading, got interrupted by phone ping"),
        (6, 25, 14, "completed", "Solved 5 mechanics sample problems"),
        
        (5, 25, 10, "completed", "Calculus integrals practice"),
        (5, 25, 11, "completed", "Calculus integration by parts"),
        (5, 12, 16, "interrupted", "Phone notification derailed session"),
        (5, 25, 19, "completed", "Chemistry lab report writing"),

        (4, 25, 9, "completed", "Data structures binary trees"),
        (4, 25, 10, "completed", "Graph algorithms traversal"),
        (4, 15, 15, "interrupted", "Group chat notification spike"),
        (4, 25, 16, "completed", "LeetCode medium problem review"),

        (3, 14, 11, "interrupted", "Checked Instagram reel shared by friend"),
        (3, 25, 14, "completed", "English literature essay outline"),
        (3, 10, 20, "interrupted", "Dinner invite message"),

        (2, 25, 9, "completed", "Linear algebra matrices review"),
        (2, 25, 10, "completed", "Eigenvalues calculation drill"),
        (2, 25, 14, "completed", "Machine learning concepts"),
        (2, 25, 15, "completed", "Python notebook exercises"),

        (1, 25, 10, "completed", "Midterm exam practice exam 1"),
        (1, 25, 11, "completed", "Reviewed incorrect answers"),
        (1, 20, 17, "interrupted", "YouTube video recommendation popup"),
        (1, 25, 19, "completed", "Flashcards spaced repetition"),

        (0, 25, 10, "completed", "Algorithm complexity analysis"),
        (0, 25, 11, "completed", "FocusLoop study session 1"),
        (0, 16, 15, "interrupted", "Instagram DM alert"),
        (0, 25, 16, "completed", "Final summary review"),
    ]

    session_ids = []
    for days_ago, dur, hour, status, notes in session_seeds:
        dt = (now - timedelta(days=days_ago)).replace(hour=hour, minute=15, second=0).strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute("""
            INSERT INTO study_sessions (user_id, duration_minutes, timestamp, status, notes)
            VALUES (?, ?, ?, ?, ?)
        """, (user_id, dur, dt, status, notes))
        session_ids.append((cursor.lastrowid, status, dt))

    # Seed Distractions linked to interrupted sessions and day-to-day life
    distraction_seeds = [
        ("Social Media", "Instagram notification about new follower and reels", 6, 11, 20),
        ("Messaging", "Discord ping from gaming server #general", 5, 16, 15),
        ("Entertainment", "YouTube music autoplay switched to video podcast", 5, 21, 40),
        ("Messaging", "WhatsApp group message asking about assignment due date", 4, 15, 18),
        ("Social Media", "Opened TikTok after checking phone for verification code", 3, 11, 16),
        ("Social Media", "Infinite scroll on Twitter tech drama", 3, 18, 30),
        ("Entertainment", "Watched one episode of anime during study block", 3, 20, 15),
        ("Others", "Got up to get a snack, started wandering house", 2, 11, 45),
        ("Entertainment", "Clicked on suggested YouTube video on second monitor", 1, 17, 22),
        ("Social Media", "Instagram DM pop-up about weekend plans", 0, 15, 18),
        ("Messaging", "Telegram notification from class group chat", 0, 19, 10),
    ]

    for cat, reason, days_ago, hour, minute in distraction_seeds:
        dt = (now - timedelta(days=days_ago)).replace(hour=hour, minute=minute, second=0).strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute("""
            INSERT INTO distractions (user_id, distraction_category, reason, timestamp)
            VALUES (?, ?, ?, ?)
        """, (user_id, cat, reason, dt))

    # Seed Initial Recommendations
    initial_recs = [
        ("Social media accounts for over 42% of your distraction events. Place high-trigger apps in a hidden folder or turn on grayscale mode during 14:00 - 18:00 study blocks.", "Social Media", "high"),
        ("Your focus sessions have an interruption spike around the 15-minute mark. Try 15-minute micro-sprints with a 3-minute breather before scaling up to 25 minutes.", "Focus Structure", "high"),
        ("Messaging alerts (Discord, WhatsApp) caused 27% of your interrupted sessions. Activate Focus Mode / Do Not Disturb on both your phone and PC during Pomodoro intervals.", "Messaging", "medium"),
        ("Take structured 5-minute physical breaks after 25 minutes of deep focus to reset dopamine levels without checking video feeds.", "Recovery Habits", "medium"),
    ]

    for text, cat, prio in initial_recs:
        cursor.execute("""
            INSERT INTO recommendations (user_id, suggestion_text, category, priority, status)
            VALUES (?, ?, ?, ?, 'active')
        """, (user_id, text, cat, prio))

    # Seed Sample Digital Wellbeing App Time Limits
    sample_limits = [
        ("Instagram", "Social Media", 60, "instagram.com", 1),
        ("TikTok", "Social Media", 45, "tiktok.com", 1),
        ("YouTube", "Entertainment", 75, "youtube.com", 1),
        ("Discord", "Messaging", 60, "discord.com", 1),
    ]
    for app_name, cat, limit_mins, domains, enabled in sample_limits:
        cursor.execute("""
            INSERT OR IGNORE INTO app_limits (user_id, app_name, app_category, daily_limit_minutes, domains, is_enabled)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (user_id, app_name, cat, limit_mins, domains, enabled))

    conn.commit()
    conn.close()
    return user_id


# User Management Helpers
def create_user(username, password):
    """Creates a new user. Returns user dict or None if username exists."""
    conn = get_db_connection()
    try:
        hashed = generate_password_hash(password)
        cursor = conn.cursor()
        cursor.execute("INSERT INTO users (username, password_hash) VALUES (?, ?)", (username, hashed))
        conn.commit()
        user_id = cursor.lastrowid
        return {"id": user_id, "username": username}
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()


def authenticate_user(username, password):
    """Authenticates a user. Returns user row or None."""
    conn = get_db_connection()
    user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    conn.close()
    if user and check_password_hash(user["password_hash"], password):
        return user
    return None


def get_user_by_id(user_id):
    """Retrieves user by ID."""
    conn = get_db_connection()
    user = conn.execute(
        "SELECT id, username, email, firebase_uid, fcm_token, last_firebase_sync, created_at FROM users WHERE id = ?",
        (user_id,)
    ).fetchone()
    conn.close()
    return user


def get_or_create_firebase_user(firebase_uid, email="", display_name=""):
    """Finds or provisions a local user record linked to a Firebase UID."""
    conn = get_db_connection()
    cursor = conn.cursor()
    user = cursor.execute(
        "SELECT id, username, email, firebase_uid FROM users WHERE firebase_uid = ?",
        (firebase_uid,)
    ).fetchone()
    if user:
        conn.close()
        return dict(user)

    base_name = (display_name or (email.split("@")[0] if email else "student") or "student").strip()
    base_name = "".join(ch for ch in base_name if ch.isalnum() or ch in ("_", "-", "."))[:24] or "firebase_user"
    candidate = base_name
    suffix = 1
    while cursor.execute("SELECT 1 FROM users WHERE username = ?", (candidate,)).fetchone():
        candidate = f"{base_name[:20]}_{suffix}"
        suffix += 1

    hashed = generate_password_hash(os.urandom(16).hex())
    cursor.execute("""
        INSERT INTO users (username, password_hash, firebase_uid, email)
        VALUES (?, ?, ?, ?)
    """, (candidate, hashed, firebase_uid, email))
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()
    return {"id": new_id, "username": candidate, "email": email, "firebase_uid": firebase_uid}


def update_user_fcm_token(user_id, fcm_token):
    """Stores the browser/device Firebase Cloud Messaging token for push notifications."""
    conn = get_db_connection()
    conn.execute("UPDATE users SET fcm_token = ? WHERE id = ?", (fcm_token.strip(), user_id))
    conn.commit()
    conn.close()


def mark_user_firebase_synced(user_id):
    """Updates last_firebase_sync timestamp for a user."""
    conn = get_db_connection()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute("UPDATE users SET last_firebase_sync = ? WHERE id = ?", (now_str, user_id))
    conn.commit()
    conn.close()
    return now_str


# ScreenTime Helpers
def log_screentime(user_id, date, total_hours, app_category, notes="", app_name="", source="manual"):
    """Inserts a daily screen-time entry."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO screentime (user_id, date, total_hours, app_category, notes, app_name, source)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (user_id, date, float(total_hours), app_category, notes, app_name.strip(), source))
    conn.commit()
    entry_id = cursor.lastrowid
    conn.close()
    return entry_id


def upsert_digital_wellbeing_screentime(user_id, date, app_name, total_hours, app_category, notes=""):
    """Replaces or inserts a cumulative Digital Wellbeing entry for a given date and app."""
    conn = get_db_connection()
    cursor = conn.cursor()
    clean_app = app_name.strip()
    existing = cursor.execute("""
        SELECT id FROM screentime
        WHERE user_id = ? AND date = ? AND LOWER(app_name) = LOWER(?) AND source = 'digital_wellbeing'
    """, (user_id, date, clean_app)).fetchone()

    if existing:
        cursor.execute("""
            UPDATE screentime
            SET total_hours = ?, app_category = ?, notes = ?
            WHERE id = ?
        """, (float(total_hours), app_category, notes, existing["id"]))
        entry_id = existing["id"]
    else:
        cursor.execute("""
            INSERT INTO screentime (user_id, date, total_hours, app_category, notes, app_name, source)
            VALUES (?, ?, ?, ?, ?, ?, 'digital_wellbeing')
        """, (user_id, date, float(total_hours), app_category, notes, clean_app))
        entry_id = cursor.lastrowid

    conn.commit()
    conn.close()
    return entry_id


def get_user_screentime(user_id, days=7):
    """Gets screen-time entries for the last N days."""
    conn = get_db_connection()
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    entries = conn.execute("""
        SELECT * FROM screentime
        WHERE user_id = ? AND date >= ?
        ORDER BY date DESC, id DESC
    """, (user_id, cutoff)).fetchall()
    conn.close()
    return [dict(e) for e in entries]


# Study Session Helpers
def log_study_session(user_id, duration_minutes, status="completed", notes=""):
    """Logs a completed or interrupted study session."""
    conn = get_db_connection()
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        INSERT INTO study_sessions (user_id, duration_minutes, timestamp, status, notes)
        VALUES (?, ?, ?, ?, ?)
    """, (user_id, int(duration_minutes), now_str, status, notes))
    conn.commit()
    session_id = cursor.lastrowid
    conn.close()
    return session_id


def get_user_study_sessions(user_id, days=7):
    """Gets study sessions from the past N days."""
    conn = get_db_connection()
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    sessions = conn.execute("""
        SELECT * FROM study_sessions
        WHERE user_id = ? AND timestamp >= ?
        ORDER BY timestamp DESC
    """, (user_id, cutoff)).fetchall()
    conn.close()
    return [dict(s) for s in sessions]


# Distraction Helpers
def log_distraction(user_id, category, reason, session_id=None):
    """Logs an interruption/distraction event."""
    conn = get_db_connection()
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        INSERT INTO distractions (session_id, user_id, distraction_category, reason, timestamp)
        VALUES (?, ?, ?, ?, ?)
    """, (session_id, user_id, category, reason, now_str))
    conn.commit()
    distraction_id = cursor.lastrowid
    conn.close()
    return distraction_id


def get_user_distractions(user_id, limit=50):
    """Retrieves distraction logs for a user."""
    conn = get_db_connection()
    logs = conn.execute("""
        SELECT d.*, s.status as session_status
        FROM distractions d
        LEFT JOIN study_sessions s ON d.session_id = s.id
        WHERE d.user_id = ?
        ORDER BY d.timestamp DESC
        LIMIT ?
    """, (user_id, limit)).fetchall()
    conn.close()
    return [dict(l) for l in logs]


# Recommendations Helpers
def save_recommendation(user_id, text, category="general", priority="medium"):
    """Saves a generated recovery recommendation."""
    conn = get_db_connection()
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        INSERT INTO recommendations (user_id, suggestion_text, generated_date, category, priority, status)
        VALUES (?, ?, ?, ?, ?, 'active')
    """, (user_id, text, now_str, category, priority))
    conn.commit()
    rec_id = cursor.lastrowid
    conn.close()
    return rec_id


def get_user_recommendations(user_id, active_only=True):
    """Retrieves recovery recommendations for a user."""
    conn = get_db_connection()
    query = "SELECT * FROM recommendations WHERE user_id = ?"
    if active_only:
        query += " AND status = 'active'"
    query += " ORDER BY generated_date DESC, id DESC"
    recs = conn.execute(query, (user_id,)).fetchall()
    conn.close()
    return [dict(r) for r in recs]


def update_recommendation_status(rec_id, user_id, status):
    """Updates status ('active', 'completed', 'dismissed')."""
    conn = get_db_connection()
    conn.execute("""
        UPDATE recommendations
        SET status = ?
        WHERE id = ? AND user_id = ?
    """, (status, rec_id, user_id))
    conn.commit()
    conn.close()


# App Time Limits & Auto-Blocker Helpers
def upsert_app_limit(user_id, app_name, app_category, daily_limit_minutes, domains=""):
    """Creates or updates a daily screen-time limit for an app or category."""
    conn = get_db_connection()
    cursor = conn.cursor()
    clean_app = app_name.strip()
    clean_domains = domains.strip()
    limit_mins = max(1, int(daily_limit_minutes))

    existing = cursor.execute("""
        SELECT id FROM app_limits
        WHERE user_id = ? AND LOWER(app_name) = LOWER(?)
    """, (user_id, clean_app)).fetchone()

    if existing:
        cursor.execute("""
            UPDATE app_limits
            SET app_category = ?, daily_limit_minutes = ?, domains = ?, is_enabled = 1
            WHERE id = ?
        """, (app_category, limit_mins, clean_domains, existing["id"]))
        limit_id = existing["id"]
    else:
        cursor.execute("""
            INSERT INTO app_limits (user_id, app_name, app_category, daily_limit_minutes, domains, is_enabled)
            VALUES (?, ?, ?, ?, ?, 1)
        """, (user_id, clean_app, app_category, limit_mins, clean_domains))
        limit_id = cursor.lastrowid

    conn.commit()
    conn.close()
    return limit_id


def get_user_app_limits(user_id):
    """Returns all app time limit rules for a user."""
    conn = get_db_connection()
    rows = conn.execute("""
        SELECT * FROM app_limits
        WHERE user_id = ?
        ORDER BY is_blocked DESC, is_enabled DESC, app_name ASC
    """, (user_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def toggle_app_limit(limit_id, user_id):
    """Toggles an app limit rule between enabled and disabled. Returns new state or None."""
    conn = get_db_connection()
    row = conn.execute(
        "SELECT id, is_enabled FROM app_limits WHERE id = ? AND user_id = ?",
        (limit_id, user_id)
    ).fetchone()
    if not row:
        conn.close()
        return None
    new_state = 0 if row["is_enabled"] else 1
    conn.execute(
        "UPDATE app_limits SET is_enabled = ?, is_blocked = CASE WHEN ? = 0 THEN 0 ELSE is_blocked END WHERE id = ?",
        (new_state, new_state, limit_id)
    )
    conn.commit()
    conn.close()
    return bool(new_state)


def delete_app_limit(limit_id, user_id):
    """Deletes an app limit rule."""
    conn = get_db_connection()
    conn.execute("DELETE FROM app_limits WHERE id = ? AND user_id = ?", (limit_id, user_id))
    conn.commit()
    conn.close()


def set_app_limit_block_state(limit_id, is_blocked):
    """Updates the persisted block status on an app limit row."""
    conn = get_db_connection()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if is_blocked:
        conn.execute("""
            UPDATE app_limits
            SET is_blocked = 1, last_blocked_at = ?
            WHERE id = ?
        """, (now_str, limit_id))
    else:
        conn.execute("""
            UPDATE app_limits
            SET is_blocked = 0
            WHERE id = ?
        """, (limit_id,))
    conn.commit()
    conn.close()


def log_block_event(user_id, limit_id, app_name, used_minutes, limit_minutes, action):
    """Records an automatic block or unblock event."""
    conn = get_db_connection()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute("""
        INSERT INTO block_events (user_id, limit_id, app_name, used_minutes, limit_minutes, action, timestamp)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (user_id, limit_id, app_name, round(float(used_minutes), 1), int(limit_minutes), action, now_str))
    conn.commit()
    conn.close()


def get_user_block_events(user_id, limit=25):
    """Retrieves recent auto-block events."""
    conn = get_db_connection()
    rows = conn.execute("""
        SELECT * FROM block_events
        WHERE user_id = ?
        ORDER BY timestamp DESC, id DESC
        LIMIT ?
    """, (user_id, limit)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# Notifications Helpers
def create_notification(user_id, title, message, category="system", severity="info", action_url="", dedup_key=""):
    """Creates a notification, skipping duplicates within the same day if dedup_key is provided."""
    conn = get_db_connection()
    cursor = conn.cursor()
    today_prefix = datetime.now().strftime("%Y-%m-%d")

    if dedup_key:
        existing = cursor.execute("""
            SELECT id FROM notifications
            WHERE user_id = ? AND dedup_key = ? AND created_at LIKE ?
            LIMIT 1
        """, (user_id, dedup_key, f"{today_prefix}%")).fetchone()
        if existing:
            conn.close()
            return existing["id"]

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        INSERT INTO notifications (user_id, title, message, category, severity, action_url, is_read, dedup_key, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?)
    """, (user_id, title, message, category, severity, action_url, dedup_key, now_str))
    conn.commit()
    nid = cursor.lastrowid
    conn.close()
    return nid


def get_user_notifications(user_id, limit=30):
    """Returns latest notifications for a user."""
    conn = get_db_connection()
    rows = conn.execute("""
        SELECT * FROM notifications
        WHERE user_id = ?
        ORDER BY created_at DESC, id DESC
        LIMIT ?
    """, (user_id, limit)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_unread_notification_count(user_id):
    """Returns unread notification count for a user."""
    conn = get_db_connection()
    row = conn.execute(
        "SELECT COUNT(*) AS cnt FROM notifications WHERE user_id = ? AND is_read = 0",
        (user_id,)
    ).fetchone()
    conn.close()
    return int(row["cnt"]) if row else 0


def mark_notification_read(notif_id, user_id):
    """Marks one notification as read."""
    conn = get_db_connection()
    conn.execute("UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?", (notif_id, user_id))
    conn.commit()
    conn.close()


def mark_all_notifications_read(user_id):
    """Marks all notifications for a user as read."""
    conn = get_db_connection()
    conn.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ? AND is_read = 0", (user_id,))
    conn.commit()
    conn.close()


# Single-Task Agent Run Helpers
def save_agent_run(user_id, agent_key, agent_name, summary, details_json, status="completed"):
    """Persists an individual task agent execution result."""
    conn = get_db_connection()
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        INSERT INTO agent_runs (user_id, agent_key, agent_name, status, summary, details_json, ran_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (user_id, agent_key, agent_name, status, summary, details_json, now_str))
    conn.commit()
    rid = cursor.lastrowid
    conn.close()
    return rid


def get_latest_agent_runs(user_id):
    """Returns a dict mapping agent_key -> latest run record for a user."""
    conn = get_db_connection()
    rows = conn.execute("""
        SELECT ar.*
        FROM agent_runs ar
        INNER JOIN (
            SELECT agent_key, MAX(id) AS max_id
            FROM agent_runs
            WHERE user_id = ?
            GROUP BY agent_key
        ) latest ON ar.id = latest.max_id
        ORDER BY ar.ran_at DESC
    """, (user_id,)).fetchall()
    conn.close()
    return {row["agent_key"]: dict(row) for row in rows}


def export_user_snapshot(user_id):
    """Exports a user's productivity snapshot for Firebase Firestore cloud sync."""
    return {
        "screentime": get_user_screentime(user_id, days=14),
        "study_sessions": get_user_study_sessions(user_id, days=14),
        "distractions": get_user_distractions(user_id, limit=50),
        "app_limits": get_user_app_limits(user_id),
        "recommendations": get_user_recommendations(user_id, active_only=False),
        "synced_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


# Automated Device Telemetry Helpers
def get_device_sync_state(user_id):
    """Returns or initializes the automated device sync state for a user."""
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM device_sync_state WHERE user_id = ?", (user_id,)).fetchone()
    if not row:
        import platform
        dev_name = f"{platform.system() or 'Local'} Device"
        conn.execute("""
            INSERT INTO device_sync_state (user_id, auto_sync_enabled, sync_interval_seconds, device_name)
            VALUES (?, 1, 15, ?)
        """, (user_id, dev_name))
        conn.commit()
        row = conn.execute("SELECT * FROM device_sync_state WHERE user_id = ?", (user_id,)).fetchone()
    conn.close()
    return dict(row)


def update_device_sync_state(user_id, **fields):
    """Updates automated device sync settings or latest telemetry metadata."""
    get_device_sync_state(user_id)
    allowed = {
        "auto_sync_enabled",
        "sync_interval_seconds",
        "device_name",
        "last_active_app",
        "last_active_category",
        "last_window_title",
        "last_synced_at",
    }
    updates = {k: v for k, v in fields.items() if k in allowed}
    if not updates:
        return get_device_sync_state(user_id)

    set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
    values = list(updates.values()) + [user_id]
    conn = get_db_connection()
    conn.execute(f"UPDATE device_sync_state SET {set_clause} WHERE user_id = ?", values)
    conn.commit()
    conn.close()
    return get_device_sync_state(user_id)


def accumulate_device_screentime(user_id, date, app_name, app_category, seconds_elapsed, notes="Auto-synced from device"):
    """
    Adds foreground seconds to today's automated device screen-time record for (date, app_name).
    Creates one aggregated row per app per day with source='device_auto'.
    """
    delta_hours = max(0.0, float(seconds_elapsed)) / 3600.0
    if delta_hours <= 0:
        return None

    clean_app = app_name.strip()
    conn = get_db_connection()
    cursor = conn.cursor()
    existing = cursor.execute("""
        SELECT id, total_hours FROM screentime
        WHERE user_id = ? AND date = ? AND LOWER(app_name) = LOWER(?) AND source = 'device_auto'
        LIMIT 1
    """, (user_id, date, clean_app)).fetchone()

    if existing:
        new_hours = round(float(existing["total_hours"]) + delta_hours, 4)
        cursor.execute("""
            UPDATE screentime
            SET total_hours = ?, app_category = ?, notes = ?
            WHERE id = ?
        """, (new_hours, app_category, notes, existing["id"]))
        entry_id = existing["id"]
    else:
        cursor.execute("""
            INSERT INTO screentime (user_id, date, total_hours, app_category, notes, app_name, source)
            VALUES (?, ?, ?, ?, ?, ?, 'device_auto')
        """, (user_id, date, round(delta_hours, 4), app_category, notes, clean_app))
        entry_id = cursor.lastrowid

    conn.commit()
    conn.close()
    return entry_id


def log_auto_distraction_with_cooldown(user_id, category, reason, cooldown_minutes=10):
    """
    Logs an automatically detected distraction event if the same reason wasn't
    already recorded within the cooldown window.
    """
    conn = get_db_connection()
    cutoff = (datetime.now() - timedelta(minutes=cooldown_minutes)).strftime("%Y-%m-%d %H:%M:%S")
    recent = conn.execute("""
        SELECT id FROM distractions
        WHERE user_id = ? AND distraction_category = ? AND reason = ? AND timestamp >= ?
        LIMIT 1
    """, (user_id, category, reason, cutoff)).fetchone()
    conn.close()

    if recent:
        return None
    return log_distraction(user_id, category, reason, session_id=None)
