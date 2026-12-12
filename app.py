"""
FocusLoop - Student-Centric Digital Distraction Analysis & Focus Recovery System
Flask Application & REST Endpoints
"""

import os
from functools import wraps
from datetime import datetime
from flask import (
    Flask, render_template, request, redirect, url_for, session, flash, jsonify
)
import database
import analyzer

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
    """Inject current user and current time into all templates."""
    user = None
    if "user_id" in session:
        user = database.get_user_by_id(session["user_id"])
    return {
        "current_user": user,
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

    return render_template(
        "dashboard.html",
        active_page="dashboard",
        analysis=analysis,
        weekly_data=weekly_data,
        recent_distractions=recent_distractions,
        recent_screentime=recent_screentime[:5],
        recommendations=recommendations[:4]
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


@app.route("/screentime", methods=["GET", "POST"])
@login_required
def screentime():
    """Digital Usage Tracker & Daily Screen-Time Entry View."""
    user_id = session["user_id"]

    if request.method == "POST":
        date = request.form.get("date", datetime.now().strftime("%Y-%m-%d"))
        hours = request.form.get("total_hours", 0)
        category = request.form.get("app_category", "Social Media")
        notes = request.form.get("notes", "").strip()

        try:
            hours_val = float(hours)
            if hours_val <= 0 or hours_val > 24:
                flash("Please enter valid hours between 0.1 and 24.", "error")
            else:
                database.log_screentime(user_id, date, hours_val, category, notes)
                flash(f"Recorded {hours_val} hrs for {category}.", "success")
                # Trigger recovery engine refresh in background
                analyzer.generate_focus_recovery_strategies(user_id, save_to_db=True)
                return redirect(url_for("screentime"))
        except ValueError:
            flash("Invalid screen-time hours specified.", "error")

    records = database.get_user_screentime(user_id, days=14)
    analysis = analyzer.analyze_distraction_patterns(user_id)

    return render_template(
        "screentime.html",
        active_page="screentime",
        records=records,
        screentime_by_category=analysis["screentime_by_category"],
        total_screen_hours=analysis["total_screen_hours"],
        today_date=datetime.now().strftime("%Y-%m-%d")
    )


@app.route("/distractions", methods=["GET", "POST"])
@login_required
def distractions():
    """Distraction Logger & History Explorer View."""
    user_id = session["user_id"]

    if request.method == "POST":
        category = request.form.get("distraction_category", "Social Media")
        reason = request.form.get("reason", "").strip()
        session_id = request.form.get("session_id", None)

        if not reason:
            flash("Please specify a brief reason for the distraction.", "error")
        else:
            sid = int(session_id) if session_id and session_id.isdigit() else None
            database.log_distraction(user_id, category, reason, sid)
            flash("Distraction event logged.", "success")
            analyzer.generate_focus_recovery_strategies(user_id, save_to_db=True)
            return redirect(url_for("distractions"))

    logs = database.get_user_distractions(user_id, limit=100)
    analysis = analyzer.analyze_distraction_patterns(user_id)

    return render_template(
        "distractions.html",
        active_page="distractions",
        logs=logs,
        analysis=analysis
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
    # Refresh engine
    analyzer.generate_focus_recovery_strategies(user_id, save_to_db=True)

    return jsonify({
        "success": True,
        "session_id": session_id,
        "message": f"Session marked as {status}."
    })


@app.route("/api/distractions", methods=["GET", "POST"])
@login_required
def api_distractions():
    """JSON API to fetch or log distraction."""
    user_id = session["user_id"]

    if request.method == "POST":
        data = request.get_json() or {}
        category = data.get("distraction_category", "Others")
        reason = data.get("reason", "").strip()
        session_id = data.get("session_id", None)

        if not reason:
            return jsonify({"success": False, "error": "Reason is required."}), 400

        did = database.log_distraction(user_id, category, reason, session_id)
        analyzer.generate_focus_recovery_strategies(user_id, save_to_db=True)
        return jsonify({"success": True, "distraction_id": did})

    logs = database.get_user_distractions(user_id, limit=50)
    return jsonify({"success": True, "distractions": logs})


@app.route("/api/screentime", methods=["GET", "POST"])
@login_required
def api_screentime():
    """JSON API for screen-time."""
    user_id = session["user_id"]

    if request.method == "POST":
        data = request.get_json() or {}
        date = data.get("date", datetime.now().strftime("%Y-%m-%d"))
        hours = float(data.get("total_hours", 0))
        cat = data.get("app_category", "Social Media")
        notes = data.get("notes", "")

        eid = database.log_screentime(user_id, date, hours, cat, notes)
        analyzer.generate_focus_recovery_strategies(user_id, save_to_db=True)
        return jsonify({"success": True, "entry_id": eid})

    records = database.get_user_screentime(user_id, days=7)
    return jsonify({"success": True, "records": records})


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


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
