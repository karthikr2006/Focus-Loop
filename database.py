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

    conn.commit()
    conn.close()


def seed_demo_user_if_needed():
    """Seeds a realistic demo user 'student' with password 'focus123' and 7 days of realistic history."""
    conn = get_db_connection()
    cursor = conn.cursor()

    user = cursor.execute("SELECT id FROM users WHERE username = 'student'").fetchone()
    if user:
        conn.close()
        return user["id"]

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
    user = conn.execute("SELECT id, username, created_at FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return user


# ScreenTime Helpers
def log_screentime(user_id, date, total_hours, app_category, notes=""):
    """Inserts a daily screen-time entry."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO screentime (user_id, date, total_hours, app_category, notes)
        VALUES (?, ?, ?, ?, ?)
    """, (user_id, date, float(total_hours), app_category, notes))
    conn.commit()
    entry_id = cursor.lastrowid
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
