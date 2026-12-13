"""
FocusLoop Automated Device Telemetry & Sync Collector
Continuously reads active device application usage (Windows foreground window +
running processes via psutil) and ingests mobile Digital Wellbeing snapshots,
eliminating manual screen-time and distraction entry.
"""

import ctypes
from datetime import datetime
import platform
import threading
import time

import psutil

import analyzer
import database

DISTRACTING_CATEGORIES = {"Social Media", "Messaging", "Entertainment", "Gaming"}

PROCESS_APP_MAP = {
    "code.exe": ("VS Code", "Productive"),
    "pycharm64.exe": ("PyCharm", "Productive"),
    "idea64.exe": ("IntelliJ IDEA", "Productive"),
    "notion.exe": ("Notion", "Productive"),
    "obsidian.exe": ("Obsidian", "Productive"),
    "anki.exe": ("Anki", "Productive"),
    "winword.exe": ("Microsoft Word", "Productive"),
    "excel.exe": ("Microsoft Excel", "Productive"),
    "powerpnt.exe": ("PowerPoint", "Productive"),
    "discord.exe": ("Discord", "Messaging"),
    "whatsapp.exe": ("WhatsApp", "Messaging"),
    "telegram.exe": ("Telegram", "Messaging"),
    "slack.exe": ("Slack", "Messaging"),
    "spotify.exe": ("Spotify", "Entertainment"),
    "vlc.exe": ("VLC Media Player", "Entertainment"),
    "steam.exe": ("Steam", "Gaming"),
    "epicgameslauncher.exe": ("Epic Games", "Gaming"),
    "robloxplayerbeta.exe": ("Roblox", "Gaming"),
}

TITLE_KEYWORD_MAP = [
    ("instagram", "Instagram", "Social Media"),
    ("tiktok", "TikTok", "Social Media"),
    ("reddit", "Reddit", "Social Media"),
    ("twitter", "Twitter", "Social Media"),
    ("x.com", "Twitter", "Social Media"),
    ("snapchat", "Snapchat", "Social Media"),
    ("facebook", "Facebook", "Social Media"),
    ("threads", "Threads", "Social Media"),
    ("youtube", "YouTube", "Entertainment"),
    ("netflix", "Netflix", "Entertainment"),
    ("twitch", "Twitch", "Entertainment"),
    ("prime video", "Prime Video", "Entertainment"),
    ("spotify", "Spotify", "Entertainment"),
    ("discord", "Discord", "Messaging"),
    ("whatsapp", "WhatsApp", "Messaging"),
    ("telegram", "Telegram", "Messaging"),
    ("slack", "Slack", "Messaging"),
    ("notion", "Notion", "Productive"),
    ("github", "GitHub", "Productive"),
    ("stack overflow", "Stack Overflow", "Productive"),
    ("visual studio code", "VS Code", "Productive"),
    ("focusloop", "FocusLoop", "Productive"),
]


def classify_window_activity(process_name, window_title):
    """Maps a process name and window title to (app_name, category)."""
    proc_lower = (process_name or "").strip().lower()
    title_lower = (window_title or "").strip().lower()

    # Check window title first so browser tabs (e.g. Instagram in Chrome) are classified accurately
    for keyword, app_label, cat in TITLE_KEYWORD_MAP:
        if keyword in title_lower:
            return app_label, cat

    if proc_lower in PROCESS_APP_MAP:
        return PROCESS_APP_MAP[proc_lower]

    if proc_lower in {"chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe"}:
        return "Web Browser", "Others"

    if proc_lower:
        clean_proc = proc_lower.replace(".exe", "").capitalize()
        return clean_proc, analyzer.infer_app_category(clean_proc)

    return "Desktop Activity", "Others"


def detect_active_device_app():
    """
    Reads the current foreground application on Windows using Win32 API + psutil.
    Returns dict with device_name, process_name, window_title, app_name, app_category.
    """
    device_name = f"{platform.system() or 'Local'} Device"
    process_name = ""
    window_title = ""

    if platform.system() == "Windows":
        try:
            user32 = ctypes.windll.user32
            hwnd = user32.GetForegroundWindow()
            if hwnd:
                pid = ctypes.c_ulong()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                buf = ctypes.create_unicode_buffer(512)
                user32.GetWindowTextW(hwnd, buf, 512)
                window_title = (buf.value or "").strip()
                if pid.value:
                    try:
                        process_name = psutil.Process(pid.value).name()
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        process_name = ""
        except Exception:
            pass

    app_name, app_category = classify_window_activity(process_name, window_title)

    # Secondary check: if foreground couldn't be read (e.g., locked/headless), scan notable running apps
    if app_name == "Desktop Activity":
        try:
            for proc in psutil.process_iter(["name"]):
                pname = (proc.info.get("name") or "").lower()
                if pname in PROCESS_APP_MAP:
                    app_name, app_category = PROCESS_APP_MAP[pname]
                    process_name = proc.info.get("name") or ""
                    break
        except Exception:
            pass

    return {
        "device_name": device_name,
        "process_name": process_name,
        "window_title": window_title[:200],
        "app_name": app_name,
        "app_category": app_category,
    }


def sync_device_for_user(user_id, elapsed_seconds=15, payload_apps=None):
    """
    Synchronizes automated device telemetry (either pushed Digital Wellbeing app list
    or live local device foreground reading) for a user, detects distracting app
    switches automatically, and evaluates app auto-blocking rules.
    """
    today_str = datetime.now().strftime("%Y-%m-%d")
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    synced_apps = []

    if payload_apps:
        # Automated device push (e.g. Android Digital Wellbeing / companion agent)
        for item in payload_apps:
            app_name = (item.get("app_name") or item.get("app") or "").strip()
            if not app_name:
                continue
            mins = float(item.get("minutes", 0))
            if mins <= 0:
                continue
            cat = (item.get("category") or item.get("app_category") or "").strip() or analyzer.infer_app_category(app_name)
            database.upsert_digital_wellbeing_screentime(
                user_id=user_id,
                date=item.get("date") or today_str,
                app_name=app_name,
                total_hours=round(mins / 60.0, 4),
                app_category=cat,
                notes="Auto-synced from device Digital Wellbeing",
            )
            synced_apps.append((app_name, cat))

            if cat in DISTRACTING_CATEGORIES and mins >= 15:
                database.log_auto_distraction_with_cooldown(
                    user_id=user_id,
                    category=cat,
                    reason=f"Auto-detected {app_name} usage ({int(mins)}m via device sync)",
                    cooldown_minutes=30,
                )

        last_app = synced_apps[0][0] if synced_apps else "Digital Wellbeing"
        last_cat = synced_apps[0][1] if synced_apps else "Others"
        state = database.update_device_sync_state(
            user_id,
            last_active_app=last_app,
            last_active_category=last_cat,
            last_synced_at=now_str,
        )
    else:
        # Live local device telemetry detection
        detected = detect_active_device_app()
        app_name = detected["app_name"]
        app_category = detected["app_category"]

        if app_name not in {"FocusLoop", "Desktop Activity"}:
            database.accumulate_device_screentime(
                user_id=user_id,
                date=today_str,
                app_name=app_name,
                app_category=app_category,
                seconds_elapsed=elapsed_seconds,
                notes=f"Auto-synced from {detected['device_name']}",
            )
            if app_category in DISTRACTING_CATEGORIES:
                database.log_auto_distraction_with_cooldown(
                    user_id=user_id,
                    category=app_category,
                    reason=f"Auto-detected active app: {app_name}",
                    cooldown_minutes=10,
                )

        state = database.update_device_sync_state(
            user_id,
            device_name=detected["device_name"],
            last_active_app=app_name,
            last_active_category=app_category,
            last_window_title=detected["window_title"],
            last_synced_at=now_str,
        )

    blocker_eval = analyzer.evaluate_app_blocks(user_id)
    for blocked_name in blocker_eval["newly_blocked"]:
        database.create_notification(
            user_id=user_id,
            title=f"{blocked_name} auto-blocked",
            message="Device auto-sync detected usage exceeding your daily limit.",
            category="blocker",
            severity="danger",
            action_url="/blocker",
            dedup_key=f"auto_block_{blocked_name.lower()}",
        )

    analyzer.generate_focus_recovery_strategies(user_id, save_to_db=True)

    return {
        "state": state,
        "blocker": blocker_eval,
        "synced_at": now_str,
    }


_sync_thread_started = False
_sync_lock = threading.Lock()
_active_sync_user_id = None


def set_active_sync_user(user_id):
    """Sets the active user receiving automated local device telemetry."""
    global _active_sync_user_id
    _active_sync_user_id = user_id


def start_background_device_sync(interval_seconds=15):
    """Starts a single lightweight daemon thread that auto-syncs device usage periodically."""
    global _sync_thread_started
    with _sync_lock:
        if _sync_thread_started:
            return
        _sync_thread_started = True

    def _worker():
        while True:
            try:
                uid = _active_sync_user_id
                if uid:
                    state = database.get_device_sync_state(uid)
                    if state.get("auto_sync_enabled", 1):
                        sync_device_for_user(uid, elapsed_seconds=interval_seconds)
            except Exception:
                pass
            time.sleep(interval_seconds)

    t = threading.Thread(target=_worker, name="FocusLoopDeviceSync", daemon=True)
    t.start()
