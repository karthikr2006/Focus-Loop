"""
FocusLoop Distraction Pattern Analyzer & Focus Recovery Engine
Rule-based algorithms analyzing distraction patterns, percentages, peak hours,
and generating personalized focus recovery strategies.
"""

from datetime import datetime, timedelta
import collections
from database import get_db_connection, save_recommendation


def analyze_distraction_patterns(user_id):
    """
    Analyzes distraction logs, study sessions, and screen-time entries for a user.
    Returns:
        dict containing:
            - total_distractions: count
            - category_counts: dict
            - category_percentages: dict (Social Media, Messaging, Entertainment, Others)
            - peak_period: string description and time-of-day distribution
            - hourly_distribution: list of counts by hour (0-23)
            - completion_rate: percentage of study sessions completed
            - total_study_minutes: total minutes logged
            - average_session_duration: average minutes per session
            - screen_time_summary: total hours and breakdown
            - common_triggers: list of frequent keywords or reasons
    """
    conn = get_db_connection()

    # 1. Fetch Distraction logs
    distractions = conn.execute("""
        SELECT distraction_category, reason, timestamp
        FROM distractions
        WHERE user_id = ?
        ORDER BY timestamp DESC
    """, (user_id,)).fetchall()

    # 2. Fetch Study Sessions
    sessions = conn.execute("""
        SELECT duration_minutes, timestamp, status
        FROM study_sessions
        WHERE user_id = ?
        ORDER BY timestamp DESC
    """, (user_id,)).fetchall()

    # 3. Fetch Screen-Time
    screentime = conn.execute("""
        SELECT date, total_hours, app_category
        FROM screentime
        WHERE user_id = ?
        ORDER BY date DESC
    """, (user_id,)).fetchall()

    conn.close()

    total_distractions = len(distractions)

    # Categories required: Social Media, Messaging, Entertainment, Others
    standard_categories = ["Social Media", "Messaging", "Entertainment", "Others"]
    category_counts = {cat: 0 for cat in standard_categories}
    
    # Hourly & Period Tracking
    hourly_counts = [0] * 24
    period_counts = {
        "Morning (06:00 - 12:00)": 0,
        "Afternoon (12:00 - 17:00)": 0,
        "Evening (17:00 - 21:00)": 0,
        "Night (21:00 - 06:00)": 0,
    }

    reasons_list = []

    for d in distractions:
        cat = d["distraction_category"]
        if cat in category_counts:
            category_counts[cat] += 1
        else:
            category_counts["Others"] += 1

        reasons_list.append(d["reason"].strip())

        # Parse timestamp for time-of-day analysis
        try:
            # Handle formats like "YYYY-MM-DD HH:MM:SS"
            dt = datetime.strptime(d["timestamp"], "%Y-%m-%d %H:%M:%S")
            hour = dt.hour
            hourly_counts[hour] += 1

            if 6 <= hour < 12:
                period_counts["Morning (06:00 - 12:00)"] += 1
            elif 12 <= hour < 17:
                period_counts["Afternoon (12:00 - 17:00)"] += 1
            elif 17 <= hour < 21:
                period_counts["Evening (17:00 - 21:00)"] += 1
            else:
                period_counts["Night (21:00 - 06:00)"] += 1
        except Exception:
            pass

    # Calculate Percentages
    category_percentages = {}
    for cat in standard_categories:
        count = category_counts[cat]
        pct = round((count / total_distractions * 100), 1) if total_distractions > 0 else 0.0
        category_percentages[cat] = pct

    # Peak period determination
    peak_period = "No distractions recorded yet"
    peak_period_count = 0
    if total_distractions > 0:
        for period, count in period_counts.items():
            if count > peak_period_count:
                peak_period_count = count
                peak_period = period

    # Study Sessions Analysis
    total_sessions = len(sessions)
    completed_sessions = sum(1 for s in sessions if s["status"] == "completed")
    interrupted_sessions = sum(1 for s in sessions if s["status"] == "interrupted")
    total_study_minutes = sum(s["duration_minutes"] for s in sessions)
    avg_duration = round(total_study_minutes / total_sessions, 1) if total_sessions > 0 else 0.0
    completion_rate = round((completed_sessions / total_sessions * 100), 1) if total_sessions > 0 else 100.0

    # Screen Time Summary
    total_screen_hours = sum(st["total_hours"] for st in screentime)
    screentime_by_cat = collections.defaultdict(float)
    for st in screentime:
        screentime_by_cat[st["app_category"]] += st["total_hours"]

    # Common Triggers extraction
    words_counter = collections.Counter()
    stopwords = {"and", "the", "a", "an", "to", "in", "on", "of", "for", "with", "at", "by", "from", "my", "i", "was", "check", "checked", "after"}
    for r in reasons_list:
        for word in r.lower().replace(",", " ").replace(".", " ").replace("!", " ").split():
            clean_word = word.strip()
            if len(clean_word) > 3 and clean_word not in stopwords:
                words_counter[clean_word] += 1
    
    common_triggers = [item[0] for item in words_counter.most_common(5)]

    return {
        "total_distractions": total_distractions,
        "category_counts": category_counts,
        "category_percentages": category_percentages,
        "peak_period": peak_period,
        "period_counts": period_counts,
        "hourly_distribution": hourly_counts,
        "total_sessions": total_sessions,
        "completed_sessions": completed_sessions,
        "interrupted_sessions": interrupted_sessions,
        "completion_rate": completion_rate,
        "total_study_minutes": total_study_minutes,
        "average_session_duration": avg_duration,
        "total_screen_hours": round(total_screen_hours, 1),
        "screentime_by_category": dict(screentime_by_cat),
        "common_triggers": common_triggers,
    }


def generate_focus_recovery_strategies(user_id, save_to_db=True):
    """
    Focus Recovery Engine:
    Evaluates distraction patterns against rule-based heuristic algorithms
    and produces personalized, actionable recovery recommendations.
    """
    analysis = analyze_distraction_patterns(user_id)
    strategies = []

    cat_pct = analysis["category_percentages"]
    comp_rate = analysis["completion_rate"]
    total_distractions = analysis["total_distractions"]
    peak_period = analysis["peak_period"]
    screen_hours = analysis["total_screen_hours"]

    # Rule 1: High Social Media Distraction
    if cat_pct.get("Social Media", 0) >= 30:
        strategies.append({
            "category": "Social Media",
            "priority": "high",
            "title": "Establish Digital Friction for Social Feeds",
            "text": f"Social media accounts for {cat_pct['Social Media']}% of your distractions. Reduce social media time during study hours by placing social apps in a buried subfolder, turning on phone grayscale, or setting a 20-minute daily app timer.",
            "action": "Enable Grayscale Mode on your phone during study blocks."
        })

    # Rule 2: High Messaging / Chat Distraction
    if cat_pct.get("Messaging", 0) >= 20:
        strategies.append({
            "category": "Messaging",
            "priority": "high",
            "title": "Batch Communication Windows",
            "text": f"Instant messaging triggers {cat_pct['Messaging']}% of your focus breaks. Switch from immediate notification response to scheduled communication batches (e.g., 10 minutes at 13:00 and 18:00).",
            "action": "Enable 'Do Not Disturb' or Full Focus Mode across phone & desktop during study sessions."
        })

    # Rule 3: High Entertainment / Video Distraction
    if cat_pct.get("Entertainment", 0) >= 20:
        strategies.append({
            "category": "Entertainment",
            "priority": "medium",
            "title": "Isolate Video Streaming from Workspace",
            "text": f"Entertainment streams and video clips make up {cat_pct['Entertainment']}% of your logged interruptions. Avoid leaving streaming sites open on side tabs or secondary monitors while studying.",
            "action": "Convert entertainment into an intentional evening reward after completing daily study targets."
        })

    # Rule 4: Frequent Session Interruptions (Low Completion Rate)
    if comp_rate < 70 and analysis["total_sessions"] > 0:
        strategies.append({
            "category": "Focus Structure",
            "priority": "high",
            "title": "Adopt 15-Minute Micro-Sprints",
            "text": f"Your session completion rate is currently {comp_rate}%. Instead of attempting 45+ minute stretches, dial back to 15 or 20-minute micro-focus sprints followed by 3-minute physical breathers.",
            "action": "Use the Focus Timer preset for 15 minutes for your next 3 sessions."
        })
    elif comp_rate >= 80 and analysis["total_sessions"] >= 3:
        strategies.append({
            "category": "Focus Structure",
            "priority": "low",
            "title": "Scale into Deep Work Blocks",
            "text": f"Strong consistency: Your study session completion rate is {comp_rate}%. You are ready to scale focus intervals to 35 or 50 minutes with 10-minute active recovery breaks.",
            "action": "Select the 45-minute timer preset for your most demanding academic topic."
        })

    # Rule 5: Evening/Night Distraction Vulnerability
    if "Evening" in peak_period or "Night" in peak_period:
        strategies.append({
            "category": "Circadian Focus",
            "priority": "medium",
            "title": "Front-Load Deep Work to High-Willpower Hours",
            "text": f"Your distraction patterns cluster heavily in the {peak_period.split(' ')[0]}. Cognitive willpower naturally depletes later in the day. Schedule complex analytical tasks before 14:00.",
            "action": "Reserve evenings exclusively for light reading, review flashcards, or non-screen recharge."
        })

    # Rule 6: General Recovery Baseline (Pomodoro discipline)
    strategies.append({
        "category": "Recovery Habits",
        "priority": "medium",
        "title": "Structured Active Recovery Breaks",
        "text": "Take short breaks after 25 minutes of focus: Stand up, stretch, hydrate, or look out a window for 5 minutes instead of opening social feeds, keeping your neural dopamine baseline steady.",
        "action": "Step away from your desk physically during your 5-minute break intervals."
    })

    # Rule 7: High Overall Screen Time vs Study Time
    if screen_hours > 20:
        strategies.append({
            "category": "Digital Health",
            "priority": "medium",
            "title": "Practice the 20-20-20 Visual Reset",
            "text": f"With {screen_hours} hours of digital screen time recorded this week, eye strain and mental fatigue compound distraction risk. Every 20 minutes, gaze at an object 20 feet away for 20 seconds.",
            "action": "Set a screen-off cutoff 45 minutes before sleep."
        })

    # Persist unique recommendations to DB if requested
    if save_to_db:
        conn = get_db_connection()
        existing_recs = conn.execute(
            "SELECT suggestion_text FROM recommendations WHERE user_id = ? AND status = 'active'",
            (user_id,)
        ).fetchall()
        existing_texts = {r["suggestion_text"] for r in existing_recs}
        conn.close()

        for s in strategies:
            if s["text"] not in existing_texts:
                save_recommendation(
                    user_id=user_id,
                    text=s["text"],
                    category=s["category"],
                    priority=s["priority"]
                )

    return {
        "analysis": analysis,
        "strategies": strategies
    }


def get_weekly_progress_data(user_id):
    """
    Computes daily metrics for Monday to Sunday of the current week:
    - Study minutes per day
    - Distraction count per day
    - Screen-time hours per day
    """
    conn = get_db_connection()
    now = datetime.now()
    # Find Monday of this week
    monday = now - timedelta(days=now.weekday())
    monday_start = monday.replace(hour=0, minute=0, second=0, microsecond=0)

    days_labels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    daily_study_minutes = [0] * 7
    daily_distractions = [0] * 7
    daily_screentime_hours = [0.0] * 7

    # 1. Study sessions of current week
    sessions = conn.execute("""
        SELECT duration_minutes, timestamp, status
        FROM study_sessions
        WHERE user_id = ? AND timestamp >= ?
    """, (user_id, monday_start.strftime("%Y-%m-%d %H:%M:%S"))).fetchall()

    for s in sessions:
        try:
            dt = datetime.strptime(s["timestamp"], "%Y-%m-%d %H:%M:%S")
            day_idx = dt.weekday()
            daily_study_minutes[day_idx] += s["duration_minutes"]
        except Exception:
            pass

    # 2. Distractions of current week
    distractions = conn.execute("""
        SELECT timestamp
        FROM distractions
        WHERE user_id = ? AND timestamp >= ?
    """, (user_id, monday_start.strftime("%Y-%m-%d %H:%M:%S"))).fetchall()

    for d in distractions:
        try:
            dt = datetime.strptime(d["timestamp"], "%Y-%m-%d %H:%M:%S")
            day_idx = dt.weekday()
            daily_distractions[day_idx] += 1
        except Exception:
            pass

    # 3. Screen-Time of current week
    screentimes = conn.execute("""
        SELECT date, total_hours
        FROM screentime
        WHERE user_id = ? AND date >= ?
    """, (user_id, monday_start.strftime("%Y-%m-%d"))).fetchall()

    for st in screentimes:
        try:
            dt = datetime.strptime(st["date"], "%Y-%m-%d")
            day_idx = dt.weekday()
            daily_screentime_hours[day_idx] += float(st["total_hours"])
        except Exception:
            pass

    conn.close()

    total_week_study = sum(daily_study_minutes)
    total_week_distractions = sum(daily_distractions)
    total_week_screentime = round(sum(daily_screentime_hours), 1)

    return {
        "days": days_labels,
        "study_minutes": daily_study_minutes,
        "distractions": daily_distractions,
        "screentime_hours": [round(h, 1) for h in daily_screentime_hours],
        "total_study_minutes": total_week_study,
        "total_distractions": total_week_distractions,
        "total_screentime_hours": total_week_screentime,
        "week_label": f"{monday_start.strftime('%b %d')} - {(monday_start + timedelta(days=6)).strftime('%b %d, %Y')}"
    }
