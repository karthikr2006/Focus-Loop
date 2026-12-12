# FocusLoop — Student Distraction Analysis & Focus Recovery System

FocusLoop is a student-centric digital distraction analysis and focus recovery web application. Beyond basic screen-time monitoring, FocusLoop assists students in uncovering cognitive interruption patterns, logging distraction triggers, executing structured focus blocks, receiving rule-based recovery recommendations, and analyzing weekly study consistency.

Crafted in accordance with **unslop** design principles: quiet dark graphite/ink surfaces, electric neon cyan accents, crisp monospace metrics, and line icons.

---

## 🚀 Key Modules & Features

1. **Student Authentication & Session Management (`login.html`, `register.html`)**
   - Secure login & registration backed by SQLite with salted password hashing (`werkzeug.security`).
   - Includes **1-Click Demo Student Access** pre-loaded with 7 days of realistic study sessions, screen time, and distraction logs for immediate exploration.

2. **Digital Usage Tracker & Daily Screen-Time Entry (`screentime.html`)**
   - Step 2 in the workflow journey: Log daily hours across app categories (Social Media, Messaging, Entertainment, Gaming, Productive, Others) with contextual notes.
   - Real-time cumulative category distribution breakdown chart.

3. **Study Session Monitor & Interactive Focus Timer (`timer.html`, `timer.js`)**
   - Step 3 in the workflow journey: Pomodoro countdown timer (default 25:00) with Start, Pause, and Reset controls.
   - Duration presets: 15m Sprint, 25m Pomodoro, 45m Deep, 60m Block.
   - Glowing neon cyan SVG circular progress ring.
   - Web Audio API harmonic sound synthesizer (runs 100% offline with zero external audio assets).
   - In-session interruption detector: Immediate **"Got Distracted?"** action that pauses the timer, captures the category and root cause, and logs the interruption to SQLite.

4. **Distraction Pattern Logger & Explorer (`distractions.html`)**
   - Step 4 in the workflow journey: Capture distraction category (Social Media, Messaging, Entertainment, Others) and specific reason.
   - Full chronological audit log with category indicators and session link tags.

5. **Distraction Pattern Analyzer (`analyzer.py`, `analytics.html`)**
   - Step 5 in the workflow journey: Rule-based analysis engine calculating:
     - Exact distraction percentages (`Social Media %`, `Messaging %`, `Entertainment %`, `Others %`).
     - Peak distraction window identification (Morning, Afternoon, Evening, Night).
     - 24-hour interruption heatmap.
     - NLP/Keyword trigger analysis extracting recurring root causes (e.g. notifications, reels, group chat).
     - Session completion rate vs interruption ratio.

6. **Focus Recovery Engine (`analyzer.py`, `recommendations.html`)**
   - Step 6 in the workflow journey: Rule-based recommendation algorithms generating personalized focus recovery strategies:
     - *Social Media > 30%*: Implements digital friction barriers (grayscale mode, buried app folders).
     - *Messaging > 20%*: Batches communication into designated windows with Do Not Disturb rules.
     - *Entertainment > 20%*: Isolates streaming sites as intentional post-study rewards.
     - *Low completion rate (< 70%)*: Adjusts intervals to 15-minute micro-sprints with 3-minute breath resets.
     - *Circadian Night Spikes*: Recommends front-loading deep work to high-willpower morning blocks.
   - Actionable implementation tracker: Students can mark strategies as **Applied**.

7. **Weekly Progress & Consistency Report (`report.html`, `charts.js`)**
   - Step 7 in the workflow journey: Printable/exportable student focus audit report.
   - Interactive **Chart.js Weekly Progress Bar Chart** (Monday to Sunday study consistency metrics vs distraction counts).
   - Interactive **Chart.js Distraction Analytics Doughnut Chart**.
   - Habit Health Scorecard (A-, B+, C) and weekly recovery protocol.

---

## 🗄️ Database Schema (`focusloop.db`)

FocusLoop utilizes an SQLite database with foreign keys and cascade rules:

- **`users` Table**: `id`, `username`, `password_hash`, `created_at`
- **`screentime` Table**: `id`, `user_id`, `date`, `total_hours`, `app_category`, `notes`
- **`study_sessions` Table**: `id`, `user_id`, `duration_minutes`, `timestamp`, `status` (`'completed'` | `'interrupted'`), `notes`
- **`distractions` Table**: `id`, `session_id`, `user_id`, `distraction_category`, `reason`, `timestamp`
- **`recommendations` Table**: `id`, `user_id`, `suggestion_text`, `generated_date`, `category`, `priority`, `status`

---

## 📁 Project Directory Structure

```
E:\DD\
├── app.py                     # Flask web server, routes, session management & REST API
├── database.py                # SQLite connection, schema definition, and seed data
├── analyzer.py                # Rule-based Distraction Pattern Analyzer & Focus Recovery Engine
├── requirements.txt           # Python dependencies
├── test_app.py                # Automated integration and unit test suite
├── templates/
│   ├── base.html              # Core application layout, sidebar, headers & modals
│   ├── dashboard.html         # Main dashboard, stats grid, and dual interactive charts
│   ├── timer.html             # Pomodoro focus countdown timer & session monitor
│   ├── screentime.html        # Daily screen-time entry and app usage breakdown
│   ├── distractions.html      # Distraction logger and history explorer
│   ├── analytics.html         # Pattern Analyzer deep dive & circadian breakdown
│   ├── recommendations.html   # Tailored recovery strategies & action tracker
│   ├── report.html            # Weekly progress report & printable consistency audit
│   ├── login.html             # Student sign-in screen (with 1-Click Demo login)
│   └── register.html          # Student registration screen
└── static/
    ├── css/
    │   └── style.css          # Dark graphite theme, neon cyan accents, unslop tokens
    └── js/
        ├── main.js            # UI modal management, toast alerts, Web Audio chime
        ├── timer.js           # SVG circular countdown timer & session handler
        └── charts.js          # Chart.js dark theme doughnut and weekly bar charts
```

---

## 🛠️ Quickstart & Execution

### 1. Requirements
- Python 3.10+
- Flask & Werkzeug (`pip install -r requirements.txt`)

### 2. Running the Application
```bash
python app.py
```
Open your browser and navigate to:
```
http://127.0.0.1:5000
```

### 3. Immediate Testing & Demo Student
Click **"Instant Demo Student Access"** on the login screen to jump directly into a populated dashboard with 7 days of focus sessions, screen time, distraction logs, and active recovery recommendations.

### 4. Running the Test Suite
```bash
python test_app.py
```
Outputs:
```
.........
Ran 9 tests in 0.28s
OK
```
