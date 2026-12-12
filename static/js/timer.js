/**
 * FocusLoop Interactive Focus Timer & Session Monitor
 * Manages Pomodoro countdown, SVG progress ring, presets, audio chime,
 * and seamlessly connects to distraction logging and study session persistence.
 */

class FocusTimer {
  constructor() {
    this.totalSeconds = 25 * 60; // 25:00 default
    this.remainingSeconds = 25 * 60;
    this.timerInterval = null;
    this.isRunning = false;
    this.currentSessionId = null;
    this.circumference = 2 * Math.PI * 120; // Radius 120px

    this.displayEl = document.getElementById('timer-time-display');
    this.progressRing = document.getElementById('timer-progress-ring');
    this.statusBadge = document.getElementById('timer-status-badge');
    this.startBtn = document.getElementById('btn-timer-start');
    this.pauseBtn = document.getElementById('btn-timer-pause');
    this.resetBtn = document.getElementById('btn-timer-reset');
    this.distractBtn = document.getElementById('btn-log-session-distraction');

    if (this.displayEl) {
      this.init();
    }
  }

  init() {
    this.updateDisplay();
    this.bindEvents();
  }

  bindEvents() {
    if (this.startBtn) {
      this.startBtn.addEventListener('click', () => this.start());
    }
    if (this.pauseBtn) {
      this.pauseBtn.addEventListener('click', () => this.pause());
    }
    if (this.resetBtn) {
      this.resetBtn.addEventListener('click', () => this.reset());
    }

    // Preset chips
    document.querySelectorAll('.preset-chip').forEach(chip => {
      chip.addEventListener('click', (e) => {
        if (this.isRunning) {
          if (!confirm("A focus session is currently running. Switch duration and reset?")) {
            return;
          }
          this.pause();
        }
        document.querySelectorAll('.preset-chip').forEach(c => c.classList.remove('active'));
        chip.classList.add('active');

        const minutes = parseInt(chip.dataset.minutes, 10);
        this.setDuration(minutes);
      });
    });

    // In-session distraction button
    if (this.distractBtn) {
      this.distractBtn.addEventListener('click', () => {
        if (this.isRunning) {
          this.pause();
        }
        openModal('modal-log-distraction');
      });
    }
  }

  setDuration(minutes) {
    this.totalSeconds = minutes * 60;
    this.remainingSeconds = this.totalSeconds;
    this.updateDisplay();
    this.setProgress(0);
    this.setStatus("Ready");
  }

  start() {
    if (this.isRunning) return;

    this.isRunning = true;
    this.setStatus("Focusing...");
    SoundFX.playChime('tick');

    if (this.startBtn) this.startBtn.style.display = 'none';
    if (this.pauseBtn) this.pauseBtn.style.display = 'inline-flex';

    this.timerInterval = setInterval(() => {
      if (this.remainingSeconds > 0) {
        this.remainingSeconds--;
        this.updateDisplay();
        const percentElapsed = ((this.totalSeconds - this.remainingSeconds) / this.totalSeconds);
        this.setProgress(percentElapsed);
      } else {
        this.completeSession();
      }
    }, 1000);
  }

  pause() {
    if (!this.isRunning) return;

    clearInterval(this.timerInterval);
    this.timerInterval = null;
    this.isRunning = false;
    this.setStatus("Paused");

    if (this.startBtn) this.startBtn.style.display = 'inline-flex';
    if (this.pauseBtn) this.pauseBtn.style.display = 'none';
  }

  reset() {
    this.pause();
    this.remainingSeconds = this.totalSeconds;
    this.updateDisplay();
    this.setProgress(0);
    this.setStatus("Ready");
  }

  updateDisplay() {
    const mins = Math.floor(this.remainingSeconds / 60);
    const secs = this.remainingSeconds % 60;
    const formatted = `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
    
    if (this.displayEl) {
      this.displayEl.textContent = formatted;
    }
    // Update browser title
    if (this.isRunning) {
      document.title = `(${formatted}) FocusLoop Timer`;
    } else {
      document.title = "FocusLoop - Distraction Recovery";
    }
  }

  setProgress(ratio) {
    if (!this.progressRing) return;
    // ratio goes from 0 (start) to 1 (done)
    const offset = this.circumference - (ratio * this.circumference);
    this.progressRing.style.strokeDashoffset = offset;
  }

  setStatus(statusText) {
    if (this.statusBadge) {
      this.statusBadge.textContent = statusText;
    }
  }

  async completeSession() {
    this.pause();
    this.setStatus("Completed");
    this.setProgress(1);
    SoundFX.playChime('complete');

    const durationMins = Math.round(this.totalSeconds / 60);

    try {
      const response = await fetch('/api/timer/session', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          duration_minutes: durationMins,
          status: 'completed',
          notes: `Completed ${durationMins}-minute focus session`
        })
      });
      const data = await response.json();
      if (data.success) {
        showToast(`Focus session logged (${durationMins} min)`, 'success');
        setTimeout(() => {
          if (confirm("Session logged. View your weekly progress report?")) {
            window.location.href = '/report';
          }
        }, 800);
      }
    } catch (err) {
      console.error('Failed to log session:', err);
      showToast("Session finished (offline mode)", 'info');
    }
  }

  async markInterrupted(reason, category) {
    const elapsedMinutes = Math.max(1, Math.round((this.totalSeconds - this.remainingSeconds) / 60));
    this.pause();
    this.setStatus("Interrupted");
    SoundFX.playChime('alert');

    try {
      // 1. Log interrupted session
      const sessionRes = await fetch('/api/timer/session', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          duration_minutes: elapsedMinutes,
          status: 'interrupted',
          notes: `Interrupted after ${elapsedMinutes}m: ${reason}`
        })
      });
      const sessionData = await sessionRes.json();
      const sid = sessionData.session_id;

      // 2. Log distraction linked to session
      await fetch('/api/distractions', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          session_id: sid,
          distraction_category: category,
          reason: reason
        })
      });

      showToast(`Logged interruption after ${elapsedMinutes} min`, 'warning');
      this.reset();
    } catch (err) {
      console.error('Failed to record interruption:', err);
    }
  }
}

// Instantiate FocusTimer on DOM load
let focusTimerInstance = null;
document.addEventListener('DOMContentLoaded', () => {
  focusTimerInstance = new FocusTimer();

  // Wire distraction modal submit to timer if running
  const distractionForm = document.getElementById('form-log-distraction');
  if (distractionForm) {
    distractionForm.addEventListener('submit', async (e) => {
      // If submitted via AJAX or standard form, check if interrupted from timer
      if (focusTimerInstance && focusTimerInstance.isRunning) {
        e.preventDefault();
        const category = document.getElementById('distraction-category-select').value;
        const reason = document.getElementById('distraction-reason-input').value;
        await focusTimerInstance.markInterrupted(reason, category);
        closeModal('modal-log-distraction');
        distractionForm.reset();
      }
    });
  }
});
