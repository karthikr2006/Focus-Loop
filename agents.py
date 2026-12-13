"""
FocusLoop Single-Task Autonomous Agents
Each core task in FocusLoop has a dedicated, single-responsibility agent that
analyzes domain telemetry, persists structured findings, and dispatches alerts.
"""

import json
import analyzer
import database
import device_sync


class BaseTaskAgent:
    """Base interface for a single-task FocusLoop agent."""

    key = ""
    name = ""
    role = ""
    task_label = ""
    target_url = "/"

    def execute(self, user_id):
        raise NotImplementedError

    def run(self, user_id):
        result = self.execute(user_id)
        payload = {
            "metrics": result.get("metrics", {}),
            "recommendations": result.get("recommendations", []),
            "severity": result.get("severity", "info"),
        }
        database.save_agent_run(
            user_id=user_id,
            agent_key=self.key,
            agent_name=self.name,
            summary=result["summary"],
            details_json=json.dumps(payload),
            status="completed",
        )
        return {
            "agent_key": self.key,
            "agent_name": self.name,
            "role": self.role,
            "task_label": self.task_label,
            "target_url": self.target_url,
            "summary": result["summary"],
            **payload,
        }


class FocusCoachAgent(BaseTaskAgent):
    key = "focus_coach"
    name = "Focus Timer Coach"
    role = "Session Pacing & Sprint Optimization"
    task_label = "Focus Timer"
    target_url = "/timer"

    def execute(self, user_id):
        analysis = analyzer.analyze_distraction_patterns(user_id)
        comp = analysis["completion_rate"]
        avg_dur = analysis["average_session_duration"]
        total_sessions = analysis["total_sessions"]

        if total_sessions == 0:
            summary = "No focus sessions logged yet. Start with a 15-minute baseline sprint."
            recs = ["Run one 15-minute sprint on the Focus Timer to calibrate your pacing."]
            severity = "info"
        elif comp < 70:
            summary = f"Completion rate is {comp}% across {total_sessions} sessions; drop to 15-minute micro-sprints."
            recs = [
                "Use the 15-minute preset for your next 3 study blocks.",
                "Pause and log triggers immediately when interrupted.",
            ]
            severity = "warning"
        elif comp >= 85:
            summary = f"High focus consistency ({comp}% completion, {avg_dur}m avg). Ready for 45-minute deep work."
            recs = ["Switch to the 45-minute timer preset for complex problem sets."]
            severity = "success"
        else:
            summary = f"Steady pacing at {comp}% completion ({avg_dur}m avg across {total_sessions} sessions)."
            recs = ["Maintain 25-minute Pomodoro cycles with 5-minute away-from-screen breaks."]
            severity = "info"

        return {
            "summary": summary,
            "severity": severity,
            "metrics": {
                "completion_rate": f"{comp}%",
                "avg_duration": f"{avg_dur}m",
                "sessions": total_sessions,
            },
            "recommendations": recs,
        }


class ScreenTimeAuditorAgent(BaseTaskAgent):
    key = "screentime_auditor"
    name = "Screen Time Auditor"
    role = "Automated Device Digital Wellbeing Sync & Load Check"
    task_label = "Screen Time"
    target_url = "/screentime"

    def execute(self, user_id):
        device_sync.sync_device_for_user(user_id, elapsed_seconds=15)
        analysis = analyzer.analyze_distraction_patterns(user_id)
        usage_today = analyzer.calculate_digital_wellbeing_usage(user_id)
        by_cat = analysis["screentime_by_category"]
        total_hours = analysis["total_screen_hours"]
        productive_hours = round(by_cat.get("Productive", 0.0), 1)
        non_academic = round(max(0.0, total_hours - productive_hours), 1)
        productive_share = round((productive_hours / total_hours) * 100, 1) if total_hours > 0 else 0.0

        if usage_today["total_hours_today"] > 4.0:
            severity = "warning"
            summary = (
                f"Today's Digital Wellbeing load is {usage_today['total_hours_today']}h "
                f"({usage_today['total_minutes_today']}m); non-academic share is {non_academic}h over 7-14d."
            )
            recs = ["Enforce strict app limits on top leisure categories before evening study."]
        else:
            severity = "success" if productive_share >= 35 else "info"
            summary = (
                f"Logged {usage_today['total_hours_today']}h today ({total_hours}h total, "
                f"{productive_share}% productive)."
            )
            recs = ["Keep non-academic daily screen time under 3.0h to protect deep focus."]

        return {
            "summary": summary,
            "severity": severity,
            "metrics": {
                "today_hours": f"{usage_today['total_hours_today']}h",
                "productive_share": f"{productive_share}%",
                "non_academic_hours": f"{non_academic}h",
            },
            "recommendations": recs,
        }


class AppBlockerAgent(BaseTaskAgent):
    key = "app_blocker"
    name = "App Blocker Enforcer"
    role = "Digital Wellbeing Limit Enforcement"
    task_label = "App Blocker"
    target_url = "/blocker"

    def execute(self, user_id):
        eval_res = analyzer.evaluate_app_blocks(user_id)
        blocked = eval_res["blocked_apps"]
        warnings = [r for r in eval_res["rules"] if r["status"] == "warning"]

        for b in blocked:
            database.create_notification(
                user_id=user_id,
                title=f"{b['app_name']} auto-blocked",
                message=f"Digital Wellbeing usage reached {int(b['used_minutes'])}m / {b['daily_limit_minutes']}m limit.",
                category="blocker",
                severity="danger",
                action_url="/blocker",
                dedup_key=f"auto_block_{b['app_name'].lower()}",
            )

        for w in warnings:
            database.create_notification(
                user_id=user_id,
                title=f"{w['app_name']} nearing limit",
                message=f"{int(w['used_minutes'])}m used of {w['daily_limit_minutes']}m daily budget ({w['usage_pct']}%).",
                category="blocker",
                severity="warning",
                action_url="/blocker",
                dedup_key=f"warn_limit_{w['app_name'].lower()}",
            )

        if blocked:
            names = ", ".join(b["app_name"] for b in blocked)
            summary = f"Auto-blocked {len(blocked)} app(s) exceeding Digital Wellbeing limits: {names}."
            severity = "danger"
            recs = ["Export hosts/JSON rules or start a Focus Timer session while apps remain locked."]
        elif warnings:
            names = ", ".join(w["app_name"] for w in warnings)
            summary = f"Monitoring {len(eval_res['rules'])} limit(s); nearing threshold on {names}."
            severity = "warning"
            recs = ["Close near-limit apps now to prevent automatic lockout before tonight."]
        else:
            summary = f"All {len(eval_res['rules'])} Digital Wellbeing limit rules are within budget."
            severity = "success"
            recs = ["Sync Digital Wellbeing logs periodically to keep enforcement up to date."]

        return {
            "summary": summary,
            "severity": severity,
            "metrics": {
                "active_rules": len([r for r in eval_res["rules"] if r["is_enabled"]]),
                "blocked_apps": len(blocked),
                "near_limit": len(warnings),
            },
            "recommendations": recs,
        }


class DistractionGuardAgent(BaseTaskAgent):
    key = "distraction_guard"
    name = "Distraction Guard"
    role = "Trigger & Circadian Peak Detection"
    task_label = "Distraction Analytics"
    target_url = "/analytics"

    def execute(self, user_id):
        analysis = analyzer.analyze_distraction_patterns(user_id)
        total = analysis["total_distractions"]
        pcts = analysis["category_percentages"]
        top_cat = max(pcts, key=pcts.get) if total > 0 else "None"
        top_pct = pcts.get(top_cat, 0) if total > 0 else 0
        triggers = analysis["common_triggers"]

        if total == 0:
            summary = "No distraction events recorded yet. Log interruptions during study blocks to surface triggers."
            severity = "info"
            recs = ["Use 'Log distraction' whenever a ping or feed breaks your concentration."]
        else:
            trigger_str = ", ".join(triggers[:3]) if triggers else "varied triggers"
            summary = (
                f"Top source is {top_cat} ({top_pct}%), peaking in {analysis['peak_period']}. "
                f"Recurring cues: {trigger_str}."
            )
            severity = "warning" if top_pct >= 35 else "info"
            recs = [f"Enable Do Not Disturb during {analysis['peak_period'].split(' ')[0]} study blocks."]

        return {
            "summary": summary,
            "severity": severity,
            "metrics": {
                "total_events": total,
                "top_category": f"{top_cat} ({top_pct}%)",
                "peak_window": analysis["peak_period"].split(" ")[0],
            },
            "recommendations": recs,
        }


class RecoveryStrategistAgent(BaseTaskAgent):
    key = "recovery_strategist"
    name = "Recovery Strategist"
    role = "Personalized Intervention Planning"
    task_label = "Recovery Engine"
    target_url = "/recommendations"

    def execute(self, user_id):
        result = analyzer.generate_focus_recovery_strategies(user_id, save_to_db=True)
        strategies = result["strategies"]
        high_count = sum(1 for s in strategies if s["priority"] == "high")

        summary = f"Synthesized {len(strategies)} recovery strategies ({high_count} high priority) tailored to current logs."
        recs = [s["action"] for s in strategies[:3]]
        severity = "warning" if high_count >= 2 else "success"

        return {
            "summary": summary,
            "severity": severity,
            "metrics": {
                "strategies_generated": len(strategies),
                "high_priority": high_count,
            },
            "recommendations": recs,
        }


class WeeklyReporterAgent(BaseTaskAgent):
    key = "weekly_reporter"
    name = "Weekly Report Synthesizer"
    role = "Consistency Audit & Habit Grading"
    task_label = "Weekly Report"
    target_url = "/report"

    def execute(self, user_id):
        analysis = analyzer.analyze_distraction_patterns(user_id)
        weekly = analyzer.get_weekly_progress_data(user_id)
        comp = analysis["completion_rate"]
        grade = "A-" if comp >= 80 else ("B+" if comp >= 60 else "C")
        study_hours = round(weekly["total_study_minutes"] / 60.0, 1)

        summary = (
            f"Weekly Habit Grade {grade} ({comp}% completion): {study_hours}h studied, "
            f"{weekly['total_distractions']} interruptions, {weekly['total_screentime_hours']}h screen time."
        )
        severity = "success" if grade == "A-" else ("info" if grade == "B+" else "warning")
        recs = [f"Export or print the {weekly['week_label']} report to track week-over-week progress."]

        return {
            "summary": summary,
            "severity": severity,
            "metrics": {
                "habit_grade": grade,
                "study_hours": f"{study_hours}h",
                "weekly_distractions": weekly["total_distractions"],
            },
            "recommendations": recs,
        }


class NotificationDispatcherAgent(BaseTaskAgent):
    key = "notification_dispatcher"
    name = "Notification Dispatcher"
    role = "Real-Time Alert & Reminder Routing"
    task_label = "Notifications"
    target_url = "/agents"

    def execute(self, user_id):
        eval_res = analyzer.evaluate_app_blocks(user_id)
        analysis = analyzer.analyze_distraction_patterns(user_id)
        dispatched = 0

        for b in eval_res["blocked_apps"]:
            database.create_notification(
                user_id=user_id,
                title=f"Limit reached: {b['app_name']} blocked",
                message=f"Used {int(b['used_minutes'])}m of {b['daily_limit_minutes']}m limit.",
                category="blocker",
                severity="danger",
                action_url="/blocker",
                dedup_key=f"auto_block_{b['app_name'].lower()}",
            )
            dispatched += 1

        if analysis["total_sessions"] >= 3 and analysis["completion_rate"] >= 80:
            database.create_notification(
                user_id=user_id,
                title="Strong study consistency",
                message=f"Your session completion rate is {analysis['completion_rate']}%. Keep up the momentum.",
                category="focus",
                severity="success",
                action_url="/report",
                dedup_key="consistency_milestone",
            )
            dispatched += 1

        unread = database.get_unread_notification_count(user_id)
        summary = f"Evaluated alert rules; {unread} unread notification(s) currently active in your inbox."
        return {
            "summary": summary,
            "severity": "info",
            "metrics": {
                "unread_alerts": unread,
                "rules_checked": len(eval_res["rules"]) + 1,
            },
            "recommendations": ["Enable browser notifications in the header bell menu for live alerts."],
        }


AGENT_REGISTRY = {
    agent.key: agent
    for agent in [
        FocusCoachAgent(),
        ScreenTimeAuditorAgent(),
        AppBlockerAgent(),
        DistractionGuardAgent(),
        RecoveryStrategistAgent(),
        WeeklyReporterAgent(),
        NotificationDispatcherAgent(),
    ]
}


def run_single_agent(agent_key, user_id):
    """Executes one single-task agent by key and returns its structured result."""
    agent = AGENT_REGISTRY.get(agent_key)
    if not agent:
        return None
    return agent.run(user_id)


def run_all_agents(user_id):
    """Runs every task agent sequentially and returns their results."""
    return [agent.run(user_id) for agent in AGENT_REGISTRY.values()]


def list_agents_with_state(user_id):
    """Returns metadata and latest persisted run state for every task agent."""
    latest_runs = database.get_latest_agent_runs(user_id)
    items = []
    for agent in AGENT_REGISTRY.values():
        run_row = latest_runs.get(agent.key)
        parsed = {}
        if run_row:
            try:
                parsed = json.loads(run_row["details_json"])
            except Exception:
                parsed = {}
        items.append({
            "key": agent.key,
            "name": agent.name,
            "role": agent.role,
            "task_label": agent.task_label,
            "target_url": agent.target_url,
            "has_run": bool(run_row),
            "summary": run_row["summary"] if run_row else "Ready to analyze task telemetry.",
            "ran_at": run_row["ran_at"] if run_row else None,
            "metrics": parsed.get("metrics", {}),
            "recommendations": parsed.get("recommendations", []),
            "severity": parsed.get("severity", "info"),
        })
    return items
