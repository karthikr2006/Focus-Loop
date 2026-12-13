"""
FocusLoop - Student-Centric Digital Distraction Analysis & Focus Recovery System
Flask Application & REST Endpoints
"""

import os
from functools import wraps
from datetime import datetime
from flask import (
    Flask, render_template, request, redirect, url_for, session, flash, jsonify, Response
)
import database
import analyzer
import agents
import firebase_service
import device_sync

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "focusloop-ultra-secret-key-2026")

# Ensure database is initialized and demo user seeded
database.init_db()
database.seed_demo_user_if_needed()


def login_required(f):
    """Decorator to enforce login."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            flash("Please sign in to access FocusLoop.", "info")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function


@app.context_processor
def inject_user():
    """Inject current user, notification summary, device sync state, Firebase status, and live auto-blocker count."""
    user = None
    blocked_count = 0
    unread_notifications = 0
    recent_notifications = []
    device_state = None
    if "user_id" in session:
        uid = session["user_id"]
        device_sync.set_active_sync_user(uid)
        user = database.get_user_by_id(uid)
        device_state = database.get_device_sync_state(uid)
        blocker_eval = analyzer.evaluate_app_blocks(uid)
        blocked_count = blocker_eval["blocked_count"]
        for app_name in blocker_eval["newly_blocked"]:
            database.create_notification(
                user_id=uid,
                title=f"{app_name} auto-blocked",
                message="Digital Wellbeing usage reached your configured daily limit.",
                category="blocker",
                severity="danger",
                action_url="/blocker",
                dedup_key=f"auto_block_{app_name.lower()}",
            )
        unread_notifications = database.get_unread_notification_count(uid)
        recent_notifications = database.get_user_notifications(uid, limit=8)
    return {
        "current_user": user,
        "blocked_count": blocked_count,
        "unread_notifications": unread_notifications,
        "recent_notifications": recent_notifications,
        "device_state": device_state,
        "firebase_status": firebase_service.get_firebase_status(),
        "now": datetime.now()
    }


# ==========================================
# Authentication Routes
# ==========================================

@app.route("/login", methods=["GET", "POST"])
def login():
    """Student Login View."""
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = database.authenticate_user(username, password)
        if user:
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            flash(f"Signed in as {user['username']}", "success")
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid username or password.", "error")

    return render_template("login.html")


@app.route("/demo-login")
def demo_login():
    """1-Click Instant Demo Login for reviewers and students."""
    user_id = database.seed_demo_user_if_needed()
    session["user_id"] = user_id
    session["username"] = "student"
    flash("Logged in with Demo Student account", "success")
    return redirect(url_for("dashboard"))


@app.route("/register", methods=["GET", "POST"])
def register():
    """Student Registration View."""
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not username or len(username) < 3:
            flash("Username must be at least 3 characters long.", "error")
        elif not password or len(password) < 6:
            flash("Password must be at least 6 characters long.", "error")
        elif password != confirm_password:
            flash("Passwords do not match.", "error")
        else:
            new_user = database.create_user(username, password)
            if new_user:
                session["user_id"] = new_user["id"]
                session["username"] = new_user["username"]
                flash("Account registered successfully.", "success")
                return redirect(url_for("dashboard"))
            else:
                flash("Username is already taken.", "error")

    return render_template("register.html")


@app.route("/logout")
def logout():
    """Clear session and logout."""
    session.clear()
    flash("Logged out successfully.", "info")
    return redirect(url_for("login"))


# ==========================================
# Core Application Views
# ==========================================

@app.route("/")
@login_required
def dashboard():
    """Main Dashboard: Overview, Key stats, Chart.js Visualizations & Recent Feed."""
    user_id = session["user_id"]
    analysis = analyzer.analyze_distraction_patterns(user_id)
    weekly_data = analyzer.get_weekly_progress_data(user_id)
    recent_distractions = database.get_user_distractions(user_id, limit=5)
    recent_screentime = database.get_user_screentime(user_id, days=7)
    recommendations = database.get_user_recommendations(user_id, active_only=True)
    blocker_status = analyzer.evaluate_app_blocks(user_id)

    return render_template(
        "dashboard.html",
        active_page="dashboard",
        analysis=analysis,
        weekly_data=weekly_data,
        recent_distractions=recent_distractions,
        recent_screentime=recent_screentime[:5],
        recommendations=recommendations[:4],
        blocker_status=blocker_status
    )


@app.route("/timer")
@login_required
def timer():
    """Study Session Monitor & Interactive Focus Countdown Timer."""
    user_id = session["user_id"]
    recent_sessions = database.get_user_study_sessions(user_id, days=7)
    return render_template(
        "timer.html",
        active_page="timer",
        recent_sessions=recent_sessions[:10]
    )


@app.route("/screentime")
@login_required
def screentime():
    """Automated Device Screen-Time Tracker & Digital Wellbeing View (No Manual Entry)."""
    user_id = session["user_id"]
    records = database.get_user_screentime(user_id, days=14)
    analysis = analyzer.analyze_distraction_patterns(user_id)
    blocker_status = analyzer.evaluate_app_blocks(user_id)
    device_state = database.get_device_sync_state(user_id)

    return render_template(
        "screentime.html",
        active_page="screentime",
        records=records,
        screentime_by_category=analysis["screentime_by_category"],
        total_screen_hours=analysis["total_screen_hours"],
        blocker_status=blocker_status,
        device_state=device_state,
        today_date=datetime.now().strftime("%Y-%m-%d")
    )


@app.route("/blocker")
@login_required
def blocker_view():
    """Digital Wellbeing Screen-Time Auto-Blocker & Time Limit Manager."""
    user_id = session["user_id"]
    blocker_status = analyzer.evaluate_app_blocks(user_id)
    return render_template(
        "blocker.html",
        active_page="blocker",
        blocker=blocker_status,
        today_date=datetime.now().strftime("%Y-%m-%d")
    )


@app.route("/blocker/limits", methods=["POST"])
@login_required
def blocker_save_limit():
    """Create or update a user-set daily time limit for an app or category."""
    user_id = session["user_id"]
    app_name = request.form.get("app_name", "").strip()
    app_category = request.form.get("app_category", "").strip()
    limit_minutes = request.form.get("daily_limit_minutes", 0)
    domains = request.form.get("domains", "").strip()

    if not app_name:
        flash("Please enter an application or category name.", "error")
        return redirect(url_for("blocker_view"))

    try:
        limit_val = int(limit_minutes)
        if limit_val < 1 or limit_val > 1440:
            flash("Daily limit must be between 1 and 1440 minutes.", "error")
            return redirect(url_for("blocker_view"))
    except ValueError:
        flash("Invalid daily time limit specified.", "error")
        return redirect(url_for("blocker_view"))

    if not app_category:
        app_category = analyzer.infer_app_category(app_name)
    if not domains:
        domains = analyzer.infer_app_domains(app_name)

    database.upsert_app_limit(user_id, app_name, app_category, limit_val, domains)
    block_eval = analyzer.evaluate_app_blocks(user_id)

    flash(f"Saved {limit_val} min/day limit for {app_name}.", "success")
    if app_name in block_eval["newly_blocked"] or any(b["app_name"].lower() == app_name.lower() for b in block_eval["blocked_apps"]):
        flash(f"{app_name} has reached its Digital Wellbeing limit and is now auto-blocked.", "warning")

    return redirect(url_for("blocker_view"))


@app.route("/blocker/limits/<int:limit_id>/toggle", methods=["POST"])
@login_required
def blocker_toggle_limit(limit_id):
    """Enable or pause an app time limit rule."""
    user_id = session["user_id"]
    new_state = database.toggle_app_limit(limit_id, user_id)
    if new_state is None:
        flash("Limit rule not found.", "error")
    else:
        analyzer.evaluate_app_blocks(user_id)
        flash("Time limit enabled." if new_state else "Time limit paused and app unblocked.", "info")
    return redirect(url_for("blocker_view"))


@app.route("/blocker/limits/<int:limit_id>/delete", methods=["POST"])
@login_required
def blocker_delete_limit(limit_id):
    """Delete an app time limit rule."""
    user_id = session["user_id"]
    database.delete_app_limit(limit_id, user_id)
    flash("Time limit removed.", "info")
    return redirect(url_for("blocker_view"))


@app.route("/blocker/sync", methods=["POST"])
@login_required
def blocker_sync_wellbeing():
    """Runs an immediate automated device Digital Wellbeing sync and evaluates auto-blocking."""
    user_id = session["user_id"]
    sync_res = device_sync.sync_device_for_user(user_id)
    state = sync_res["state"]
    blocker = sync_res["blocker"]

    flash(
        f"Device synced ({state['device_name']}): active app {state['last_active_app'] or 'Desktop'}.",
        "success"
    )
    if blocker["blocked_apps"]:
        names = ", ".join(b["app_name"] for b in blocker["blocked_apps"])
        flash(f"Auto-blocked based on your time limits: {names}.", "warning")

    return redirect(url_for("blocker_view"))


@app.route("/device/sync", methods=["POST"])
@login_required
def device_sync_now_form():
    """Triggers an immediate automated device sync from any page."""
    user_id = session["user_id"]
    sync_res = device_sync.sync_device_for_user(user_id)
    state = sync_res["state"]
    flash(f"Synced device telemetry ({state['last_active_app'] or state['device_name']}).", "success")
    if sync_res["blocker"]["newly_blocked"]:
        flash(f"Auto-blocked: {', '.join(sync_res['blocker']['newly_blocked'])}.", "warning")
    return redirect(request.referrer or url_for("screentime"))


@app.route("/device/toggle", methods=["POST"])
@login_required
def device_toggle_sync_form():
    """Toggles background automatic device telemetry syncing on/off."""
    user_id = session["user_id"]
    state = database.get_device_sync_state(user_id)
    new_val = 0 if state["auto_sync_enabled"] else 1
    database.update_device_sync_state(user_id, auto_sync_enabled=new_val)
    flash("Automatic device sync enabled." if new_val else "Automatic device sync paused.", "info")
    return redirect(request.referrer or url_for("screentime"))


@app.route("/distractions")
@login_required
def distractions():
    """Automated Distraction Detector & History Explorer View (No Manual Entry)."""
    user_id = session["user_id"]
    logs = database.get_user_distractions(user_id, limit=100)
    analysis = analyzer.analyze_distraction_patterns(user_id)
    device_state = database.get_device_sync_state(user_id)

    return render_template(
        "distractions.html",
        active_page="distractions",
        logs=logs,
        analysis=analysis,
        device_state=device_state
    )


@app.route("/analytics")
@login_required
def analytics_view():
    """Distraction Pattern Analyzer View."""
    user_id = session["user_id"]
    analysis = analyzer.analyze_distraction_patterns(user_id)
    weekly_data = analyzer.get_weekly_progress_data(user_id)

    return render_template(
        "analytics.html",
        active_page="analytics",
        analysis=analysis,
        weekly_data=weekly_data
    )


@app.route("/recommendations")
@login_required
def recommendations_view():
    """Focus Recovery Engine & Tailored Recommendations View."""
    user_id = session["user_id"]
    # Run recovery engine to ensure fresh personalized recommendations
    result = analyzer.generate_focus_recovery_strategies(user_id, save_to_db=True)
    stored_recs = database.get_user_recommendations(user_id, active_only=False)

    return render_template(
        "recommendations.html",
        active_page="recommendations",
        strategies=result["strategies"],
        stored_recommendations=stored_recs,
        analysis=result["analysis"]
    )


@app.route("/report")
@login_required
def report_view():
    """Weekly Progress & Consistency Report View."""
    user_id = session["user_id"]
    analysis = analyzer.analyze_distraction_patterns(user_id)
    weekly = analyzer.get_weekly_progress_data(user_id)
    recs = database.get_user_recommendations(user_id, active_only=True)

    return render_template(
        "report.html",
        active_page="report",
        analysis=analysis,
        weekly=weekly,
        recommendations=recs[:4]
    )


@app.route("/agents")
@login_required
def agents_view():
    """Single-Task Agents Hub & Firebase Cloud Sync Center."""
    user_id = session["user_id"]
    task_agents = agents.list_agents_with_state(user_id)
    notifications = database.get_user_notifications(user_id, limit=15)
    return render_template(
        "agents.html",
        active_page="agents",
        task_agents=task_agents,
        notifications=notifications,
    )


@app.route("/agents/<agent_key>/run", methods=["POST"])
@login_required
def run_agent_form(agent_key):
    """Runs a single task-specific agent from the UI."""
    user_id = session["user_id"]
    result = agents.run_single_agent(agent_key, user_id)
    if not result:
        flash("Unknown agent requested.", "error")
    else:
        flash(f"{result['agent_name']}: {result['summary']}", "success")
    return redirect(url_for("agents_view"))


@app.route("/privacy")
def privacy_view():
    """Public Privacy Policy & Data Governance Page."""
    return render_template("privacy.html", active_page="privacy")


# ==========================================
# REST API Endpoints (JSON for Chart.js & AJAX)
# ==========================================

@app.route("/api/timer/session", methods=["POST"])
@login_required
def api_save_session():
    """Logs study session status and duration from the timer."""
    user_id = session["user_id"]
    data = request.get_json() or {}
    duration = data.get("duration_minutes", 25)
    status = data.get("status", "completed")
    notes = data.get("notes", "")

    session_id = database.log_study_session(user_id, duration, status, notes)
    # Refresh engine & emit notification
    analyzer.generate_focus_recovery_strategies(user_id, save_to_db=True)
    if status == "completed":
        database.create_notification(
            user_id=user_id,
            title="Focus session completed",
            message=f"Logged a {duration}-minute deep study session.",
            category="focus",
            severity="success",
            action_url="/report",
        )
    else:
        database.create_notification(
            user_id=user_id,
            title="Focus session interrupted",
            message=f"Session paused after {duration} minutes. Review triggers in Analytics.",
            category="focus",
            severity="warning",
            action_url="/analytics",
        )

    return jsonify({
        "success": True,
        "session_id": session_id,
        "message": f"Session marked as {status}."
    })


@app.route("/api/distractions", methods=["GET"])
@login_required
def api_distractions():
    """Read-only JSON API for auto-detected distraction history."""
    user_id = session["user_id"]
    logs = database.get_user_distractions(user_id, limit=50)
    return jsonify({"success": True, "distractions": logs})


@app.route("/api/screentime", methods=["GET"])
@login_required
def api_screentime():
    """Read-only JSON API for automated device screen-time."""
    user_id = session["user_id"]
    records = database.get_user_screentime(user_id, days=7)
    return jsonify({"success": True, "records": records})


@app.route("/api/device/status", methods=["GET"])
@login_required
def api_device_status():
    """Returns live automated device telemetry status and evaluated auto-blocks."""
    user_id = session["user_id"]
    state = database.get_device_sync_state(user_id)
    blocker = analyzer.evaluate_app_blocks(user_id)
    return jsonify({
        "success": True,
        "state": state,
        "blocked_count": blocker["blocked_count"],
        "blocked_apps": [b["app_name"] for b in blocker["blocked_apps"]],
        "today_minutes": blocker["usage"]["total_minutes_today"],
    })


@app.route("/api/device/sync", methods=["POST"])
@login_required
def api_device_sync():
    """
    Automated device sync endpoint.
    Accepts optional {"apps": [...], "elapsed_seconds": 15} from a mobile Digital Wellbeing
    companion or automatically reads the active local device application when omitted.
    """
    user_id = session["user_id"]
    data = request.get_json(silent=True) or {}
    payload_apps = data.get("apps")
    elapsed = int(data.get("elapsed_seconds", 15))
    sync_res = device_sync.sync_device_for_user(
        user_id,
        elapsed_seconds=elapsed,
        payload_apps=payload_apps,
    )
    return jsonify({
        "success": True,
        "state": sync_res["state"],
        "synced_at": sync_res["synced_at"],
        **sync_res["blocker"],
    })


@app.route("/api/device/toggle", methods=["POST"])
@login_required
def api_device_toggle():
    """Toggles background automatic device telemetry syncing on/off."""
    user_id = session["user_id"]
    state = database.get_device_sync_state(user_id)
    new_val = 0 if state["auto_sync_enabled"] else 1
    updated = database.update_device_sync_state(user_id, auto_sync_enabled=new_val)
    return jsonify({"success": True, "auto_sync_enabled": bool(new_val), "state": updated})


@app.route("/api/blocker/status", methods=["GET"])
@login_required
def api_blocker_status():
    """Returns evaluated Digital Wellbeing usage, user limits, and auto-blocked apps."""
    user_id = session["user_id"]
    target_date = request.args.get("date")
    result = analyzer.evaluate_app_blocks(user_id, target_date=target_date)
    return jsonify({"success": True, **result})


@app.route("/api/blocker/limits", methods=["POST"])
@login_required
def api_blocker_save_limit():
    """Creates or updates an app time limit and evaluates auto-blocking."""
    user_id = session["user_id"]
    data = request.get_json() or {}
    app_name = (data.get("app_name") or "").strip()
    if not app_name:
        return jsonify({"success": False, "error": "app_name is required."}), 400

    try:
        limit_mins = int(data.get("daily_limit_minutes", 0))
        if limit_mins < 1 or limit_mins > 1440:
            return jsonify({"success": False, "error": "daily_limit_minutes must be 1..1440."}), 400
    except (TypeError, ValueError):
        return jsonify({"success": False, "error": "Invalid daily_limit_minutes."}), 400

    app_category = (data.get("app_category") or "").strip() or analyzer.infer_app_category(app_name)
    domains = (data.get("domains") or "").strip() or analyzer.infer_app_domains(app_name)

    limit_id = database.upsert_app_limit(user_id, app_name, app_category, limit_mins, domains)
    result = analyzer.evaluate_app_blocks(user_id)
    return jsonify({"success": True, "limit_id": limit_id, **result})


@app.route("/api/blocker/limits/<int:limit_id>/toggle", methods=["POST"])
@login_required
def api_blocker_toggle_limit(limit_id):
    """Toggles a limit rule on/off via JSON API."""
    user_id = session["user_id"]
    new_state = database.toggle_app_limit(limit_id, user_id)
    if new_state is None:
        return jsonify({"success": False, "error": "Limit rule not found."}), 404
    result = analyzer.evaluate_app_blocks(user_id)
    return jsonify({"success": True, "is_enabled": new_state, **result})


@app.route("/api/blocker/limits/<int:limit_id>", methods=["DELETE"])
@login_required
def api_blocker_delete_limit(limit_id):
    """Deletes a limit rule via JSON API."""
    user_id = session["user_id"]
    database.delete_app_limit(limit_id, user_id)
    result = analyzer.evaluate_app_blocks(user_id)
    return jsonify({"success": True, **result})


@app.route("/api/digital-wellbeing/sync", methods=["POST"])
@login_required
def api_digital_wellbeing_sync():
    """
    Syncs Digital Wellbeing usage data (JSON or CSV) and automatically blocks
    any application whose cumulative usage meets or exceeds its user-set time limit.
    """
    user_id = session["user_id"]
    today_str = datetime.now().strftime("%Y-%m-%d")

    if request.is_json:
        raw_payload = request.get_data(as_text=True)
    else:
        raw_payload = request.form.get("payload", "")

    try:
        records = analyzer.parse_digital_wellbeing_payload(raw_payload, default_date=today_str)
    except Exception:
        return jsonify({"success": False, "error": "Invalid Digital Wellbeing payload."}), 400

    if not records:
        return jsonify({"success": False, "error": "No valid app usage records provided."}), 400

    for rec in records:
        database.upsert_digital_wellbeing_screentime(
            user_id=user_id,
            date=rec["date"],
            app_name=rec["app_name"],
            total_hours=rec["hours"],
            app_category=rec["app_category"],
            notes=rec["notes"]
        )

    result = analyzer.evaluate_app_blocks(user_id)
    analyzer.generate_focus_recovery_strategies(user_id, save_to_db=True)
    return jsonify({
        "success": True,
        "synced_count": len(records),
        **result
    })


@app.route("/api/blocker/export", methods=["GET"])
@login_required
def api_blocker_export():
    """Exports active auto-blocked rules as JSON or hosts/domain blocklist."""
    user_id = session["user_id"]
    fmt = request.args.get("format", "json").lower()
    result = analyzer.evaluate_app_blocks(user_id)

    domains = []
    for app_rule in result["blocked_apps"]:
        raw_doms = app_rule.get("domains") or ""
        for d in raw_doms.split(","):
            clean = d.strip()
            if clean and clean not in domains:
                domains.append(clean)

    if fmt == "hosts":
        lines = [
            "# FocusLoop Digital Wellbeing Auto-Blocker Export",
            f"# Date: {result['date']}",
        ]
        for d in domains:
            lines.append(f"0.0.0.0 {d}")
            if not d.startswith("www."):
                lines.append(f"0.0.0.0 www.{d}")
        return Response(
            "\n".join(lines) + "\n",
            mimetype="text/plain",
            headers={"Content-Disposition": "attachment; filename=focusloop-blocklist.txt"}
        )

    return jsonify({
        "date": result["date"],
        "blocked_apps": [
            {
                "app_name": b["app_name"],
                "category": b["app_category"],
                "used_minutes": b["used_minutes"],
                "daily_limit_minutes": b["daily_limit_minutes"],
                "domains": [d.strip() for d in (b.get("domains") or "").split(",") if d.strip()],
            }
            for b in result["blocked_apps"]
        ],
        "blocked_domains": domains,
    })


@app.route("/api/analytics", methods=["GET"])
@login_required
def api_analytics():
    """Returns analytics data for charts (doughnut, hourly, metrics)."""
    user_id = session["user_id"]
    data = analyzer.analyze_distraction_patterns(user_id)
    return jsonify({"success": True, "data": data})


@app.route("/api/weekly", methods=["GET"])
@login_required
def api_weekly():
    """Returns Monday-Sunday weekly data for Chart.js bar chart."""
    user_id = session["user_id"]
    data = analyzer.get_weekly_progress_data(user_id)
    return jsonify({"success": True, "data": data})


@app.route("/api/recommendations/generate", methods=["POST"])
@login_required
def api_generate_recommendations():
    """Trigger Focus Recovery Engine manually."""
    user_id = session["user_id"]
    result = analyzer.generate_focus_recovery_strategies(user_id, save_to_db=True)
    return jsonify({"success": True, "strategies": result["strategies"]})


@app.route("/api/recommendations/<int:rec_id>/status", methods=["POST"])
@login_required
def api_update_recommendation_status(rec_id):
    """Update recommendation status."""
    user_id = session["user_id"]
    data = request.get_json() or {}
    new_status = data.get("status", "completed")
    database.update_recommendation_status(rec_id, user_id, new_status)
    return jsonify({"success": True, "status": new_status})


# ==========================================
# Single-Task Agents, Notifications & Firebase APIs
# ==========================================

@app.route("/api/agents/<agent_key>/run", methods=["POST"])
@login_required
def api_run_single_agent(agent_key):
    """Runs an individual single-task agent and returns its findings."""
    user_id = session["user_id"]
    result = agents.run_single_agent(agent_key, user_id)
    if not result:
        return jsonify({"success": False, "error": f"Unknown agent '{agent_key}'."}), 404
    return jsonify({"success": True, "result": result})


@app.route("/api/agents/run-all", methods=["POST"])
@login_required
def api_run_all_agents():
    """Runs all single-task agents and returns every agent's result."""
    user_id = session["user_id"]
    results = agents.run_all_agents(user_id)
    return jsonify({"success": True, "results": results})


@app.route("/api/notifications", methods=["GET"])
@login_required
def api_get_notifications():
    """Returns latest notifications and unread count."""
    user_id = session["user_id"]
    items = database.get_user_notifications(user_id, limit=25)
    unread = database.get_unread_notification_count(user_id)
    return jsonify({"success": True, "unread_count": unread, "notifications": items})


@app.route("/api/notifications/read", methods=["POST"])
@login_required
def api_mark_notifications_read():
    """Marks a specific notification or all notifications as read."""
    user_id = session["user_id"]
    data = request.get_json() or {}
    notif_id = data.get("notification_id")
    if notif_id:
        database.mark_notification_read(int(notif_id), user_id)
    else:
        database.mark_all_notifications_read(user_id)
    unread = database.get_unread_notification_count(user_id)
    return jsonify({"success": True, "unread_count": unread})


@app.route("/api/notifications/test", methods=["POST"])
@login_required
def api_test_notification():
    """Dispatches an in-app notification for testing alerts."""
    user_id = session["user_id"]
    nid = database.create_notification(
        user_id=user_id,
        title="FocusLoop notifications active",
        message="You will receive real-time alerts for focus timers and Digital Wellbeing limits.",
        category="system",
        severity="info",
        action_url="/agents",
    )
    return jsonify({
        "success": True,
        "notification_id": nid,
        "unread_count": database.get_unread_notification_count(user_id),
    })


@app.route("/api/notifications/fcm-token", methods=["POST"])
@login_required
def api_save_fcm_token():
    """Stores the client's Firebase Cloud Messaging registration token."""
    user_id = session["user_id"]
    data = request.get_json() or {}
    token = (data.get("fcm_token") or "").strip()
    if not token:
        return jsonify({"success": False, "error": "fcm_token is required."}), 400
    database.update_user_fcm_token(user_id, token)
    return jsonify({"success": True})


@app.route("/api/auth/firebase", methods=["POST"])
def api_auth_firebase():
    """Verifies a Firebase ID token and creates/signs in the linked FocusLoop user."""
    data = request.get_json() or {}
    token = (data.get("id_token") or "").strip()
    if not token:
        return jsonify({"success": False, "error": "id_token is required."}), 400

    try:
        claims = firebase_service.verify_firebase_id_token(token)
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 401

    fb_uid = claims.get("sub") or claims.get("user_id")
    email = claims.get("email", "")
    name = claims.get("name", "")
    user = database.get_or_create_firebase_user(fb_uid, email=email, display_name=name)

    session["user_id"] = user["id"]
    session["username"] = user["username"]
    return jsonify({"success": True, "user": user, "redirect": url_for("dashboard")})


@app.route("/api/firebase/status", methods=["GET"])
@login_required
def api_firebase_status():
    """Returns Firebase Web SDK configuration status and user sync timestamp."""
    user = database.get_user_by_id(session["user_id"])
    return jsonify({
        "success": True,
        **firebase_service.get_firebase_status(),
        "last_firebase_sync": user["last_firebase_sync"] if user else None,
        "firebase_linked": bool(user and user["firebase_uid"]),
    })


@app.route("/api/firebase/sync", methods=["POST"])
@login_required
def api_firebase_sync():
    """Exports user telemetry snapshot and marks Firebase cloud sync timestamp."""
    user_id = session["user_id"]
    snapshot = database.export_user_snapshot(user_id)
    synced_at = database.mark_user_firebase_synced(user_id)
    database.create_notification(
        user_id=user_id,
        title="Cloud snapshot prepared",
        message=f"FocusLoop data snapshot synced at {synced_at}.",
        category="firebase",
        severity="success",
        action_url="/agents",
        dedup_key="firebase_sync_today",
    )
    return jsonify({
        "success": True,
        "synced_at": synced_at,
        "firebase_configured": firebase_service.is_firebase_configured(),
        "snapshot": snapshot,
    })


if __name__ == "__main__":
    if os.environ.get("WERKZEUG_RUN_MAIN") == "true" or not app.debug:
        device_sync.start_background_device_sync(interval_seconds=15)
    app.run(host="127.0.0.1", port=5000, debug=True)
