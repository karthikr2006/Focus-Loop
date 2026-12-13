/**
 * FocusLoop Main Application Script
 * Global UI helpers, modal controller, audio chime synthesizer, and toast alerts.
 */

// Global Audio Synthesizer (Zero external dependencies, works offline)
const SoundFX = {
  ctx: null,
  init() {
    if (!this.ctx) {
      const AudioContext = window.AudioContext || window.webkitAudioContext;
      if (AudioContext) {
        this.ctx = new AudioContext();
      }
    }
  },
  playChime(type = 'complete') {
    try {
      this.init();
      if (!this.ctx) return;
      if (this.ctx.state === 'suspended') {
        this.ctx.resume();
      }

      const now = this.ctx.currentTime;
      const osc = this.ctx.createOscillator();
      const gain = this.ctx.createGain();

      osc.connect(gain);
      gain.connect(this.ctx.destination);

      if (type === 'complete') {
        // High harmonic gentle bell
        osc.type = 'sine';
        osc.frequency.setValueAtTime(587.33, now); // D5
        osc.frequency.exponentialRampToValueAtTime(880.00, now + 0.15); // A5
        gain.gain.setValueAtTime(0.2, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 1.2);
        osc.start(now);
        osc.stop(now + 1.2);
      } else if (type === 'tick') {
        // Subtle soft click
        osc.type = 'triangle';
        osc.frequency.setValueAtTime(440, now);
        gain.gain.setValueAtTime(0.03, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.05);
        osc.start(now);
        osc.stop(now + 0.05);
      } else if (type === 'alert') {
        // Gentle caution tone
        osc.type = 'sine';
        osc.frequency.setValueAtTime(329.63, now); // E4
        osc.frequency.setValueAtTime(261.63, now + 0.2); // C4
        gain.gain.setValueAtTime(0.18, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.8);
        osc.start(now);
        osc.stop(now + 0.8);
      }
    } catch (e) {
      console.warn("Audio playback not supported or blocked by browser gesture policy", e);
    }
  }
};

// Modal Controller
function openModal(modalId) {
  const modal = document.getElementById(modalId);
  if (modal) {
    modal.classList.add('active');
    document.body.style.overflow = 'hidden';
    // Focus first input if any
    const input = modal.querySelector('input:not([type=hidden]), textarea, select');
    if (input) setTimeout(() => input.focus(), 100);
  }
}

function closeModal(modalId) {
  const modal = document.getElementById(modalId);
  if (modal) {
    modal.classList.remove('active');
    document.body.style.overflow = '';
  }
}

// Close modals when clicking backdrop
document.addEventListener('click', (e) => {
  if (e.target.classList.contains('modal-backdrop')) {
    e.target.classList.remove('active');
    document.body.style.overflow = '';
  }
});

// Toast / Notification System
function showToast(message, type = 'success') {
  let toastContainer = document.getElementById('toast-container');
  if (!toastContainer) {
    toastContainer = document.createElement('div');
    toastContainer.id = 'toast-container';
    toastContainer.style.position = 'fixed';
    toastContainer.style.bottom = '24px';
    toastContainer.style.right = '24px';
    toastContainer.style.zIndex = '9999';
    toastContainer.style.display = 'flex';
    toastContainer.style.flexDirection = 'column';
    toastContainer.style.gap = '8px';
    document.body.appendChild(toastContainer);
  }

  const toast = document.createElement('div');
  toast.className = `alert alert-${type}`;
  toast.style.backgroundColor = 'var(--bg-surface)';
  toast.style.boxShadow = '0 8px 20px rgba(35, 27, 24, 0.14)';
  toast.style.margin = '0';
  toast.style.minWidth = '280px';
  toast.style.animation = 'fadeIn 0.2s ease';
  toast.innerHTML = `<span>${message}</span>`;

  toastContainer.appendChild(toast);

  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transition = 'opacity 0.3s ease';
    setTimeout(() => toast.remove(), 300);
  }, 3500);
}

// Mobile Sidebar Toggle
document.addEventListener('DOMContentLoaded', () => {
  const menuToggle = document.getElementById('mobile-menu-toggle');
  const sidebar = document.querySelector('.app-sidebar');

  if (menuToggle && sidebar) {
    menuToggle.addEventListener('click', (e) => {
      e.stopPropagation();
      sidebar.classList.toggle('open');
    });

    // Close when clicking main area on mobile
    document.querySelector('.app-main')?.addEventListener('click', () => {
      if (window.innerWidth <= 768 && sidebar.classList.contains('open')) {
        sidebar.classList.remove('open');
      }
    });

    // Close on Escape key
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && sidebar.classList.contains('open')) {
        sidebar.classList.remove('open');
      }
    });
  }

  // Handle recommendation action clicks
  document.querySelectorAll('.btn-apply-rec').forEach(btn => {
    btn.addEventListener('click', async (e) => {
      const recId = btn.dataset.id;
      try {
        const res = await fetch(`/api/recommendations/${recId}/status`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ status: 'completed' })
        });
        const data = await res.json();
        if (data.success) {
          const card = document.getElementById(`rec-card-${recId}`);
          if (card) {
            card.style.opacity = '0.5';
            card.style.borderLeftColor = 'var(--color-success)';
            btn.textContent = 'Applied';
            btn.disabled = true;
          }
          showToast('Strategy marked as applied', 'success');
        }
      } catch (err) {
        console.error('Error applying recommendation:', err);
      }
    });
  });

  // Notification Center Controller
  FocusNotifications.init();

  // Automated Device Sync Header Button & Background Heartbeat
  const headerSyncBtn = document.getElementById('btn-header-device-sync');
  if (headerSyncBtn) {
    headerSyncBtn.addEventListener('click', async () => {
      const span = headerSyncBtn.querySelector('span');
      headerSyncBtn.disabled = true;
      if (span) span.textContent = 'Syncing...';
      try {
        const res = await fetch('/api/device/sync', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ elapsed_seconds: 15 })
        });
        const data = await res.json();
        if (data.success) {
          const appName = (data.state && data.state.last_active_app) || 'Device';
          showToast(`Synced ${appName}`, 'success');
          if (data.newly_blocked && data.newly_blocked.length) {
            showToast(`Auto-blocked: ${data.newly_blocked.join(', ')}`, 'warning');
            FocusNotifications.notifyBrowser('App Auto-Blocked', `${data.newly_blocked.join(', ')} reached your daily limit.`);
          }
          FocusNotifications.refresh();
        }
      } catch (err) {
        showToast('Device sync failed', 'error');
      } finally {
        headerSyncBtn.disabled = false;
        if (span) span.textContent = 'Sync device';
      }
    });

    // Periodic status check every 30s to keep notifications & auto-block badge fresh
    setInterval(() => {
      if (document.visibilityState === 'visible') {
        FocusNotifications.refresh();
      }
    }, 30000);
  }
});

const FocusNotifications = {
  init() {
    const bellBtn = document.getElementById('btn-notif-bell');
    const dropdown = document.getElementById('notif-dropdown');
    const wrap = document.getElementById('notif-menu-wrap');
    if (!bellBtn || !dropdown || !wrap) return;

    bellBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      const isOpen = dropdown.classList.toggle('open');
      bellBtn.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
      dropdown.setAttribute('aria-hidden', isOpen ? 'false' : 'true');
      if (isOpen) this.refresh();
    });

    document.addEventListener('click', (e) => {
      if (!wrap.contains(e.target) && dropdown.classList.contains('open')) {
        dropdown.classList.remove('open');
        bellBtn.setAttribute('aria-expanded', 'false');
      }
    });

    document.getElementById('btn-notif-read-all')?.addEventListener('click', async (e) => {
      e.stopPropagation();
      await this.markAllRead();
    });

    document.getElementById('btn-notif-enable-push')?.addEventListener('click', async (e) => {
      e.stopPropagation();
      await this.requestPermission();
    });
  },

  async refresh() {
    try {
      const res = await fetch('/api/notifications');
      const data = await res.json();
      if (!data.success) return;

      const badge = document.getElementById('notif-unread-badge');
      if (badge) {
        badge.textContent = data.unread_count;
        badge.classList.toggle('is-hidden', data.unread_count === 0);
      }

      const listEl = document.getElementById('notif-dropdown-list');
      if (listEl) {
        if (!data.notifications.length) {
          listEl.innerHTML = '<div class="notif-dropdown-empty">No notifications yet</div>';
        } else {
          listEl.innerHTML = data.notifications.slice(0, 8).map(n => `
            <a href="${this.escapeHtml(n.action_url || '/agents')}" class="notif-dropdown-item ${n.is_read ? '' : 'is-unread'}" data-notif-id="${n.id}">
              <div class="notif-dropdown-item-title">${this.escapeHtml(n.title)}</div>
              <div class="notif-dropdown-item-msg">${this.escapeHtml(n.message)}</div>
            </a>
          `).join('');
        }
      }
    } catch (err) {
      console.warn('Unable to refresh notifications:', err);
    }
  },

  async markAllRead() {
    try {
      await fetch('/api/notifications/read', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({})
      });
      await this.refresh();
      showToast('Notifications marked as read', 'info');
    } catch (err) {
      console.warn('Failed marking notifications read:', err);
    }
  },

  async requestPermission() {
    if (!('Notification' in window)) {
      showToast('Browser notifications are not supported on this device', 'info');
      return;
    }
    const perm = await Notification.requestPermission();
    if (perm === 'granted') {
      if (window.FocusFirebase && window.FocusFirebase.isReady()) {
        try {
          await window.FocusFirebase.registerPushToken();
        } catch (err) {
          console.warn('FCM registration skipped:', err);
        }
      }
      this.notifyBrowser('FocusLoop Alerts Enabled', 'You will be notified for focus sessions and Digital Wellbeing limits.');
      showToast('Browser notifications enabled', 'success');
    } else {
      showToast('Notification permission denied', 'warning');
    }
  },

  escapeHtml(str) {
    return String(str || '').replace(/[&<>"']/g, (ch) => ({
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      '"': '&quot;',
      "'": '&#39;'
    }[ch]));
  },

  notifyBrowser(title, body) {
    if ('Notification' in window && Notification.permission === 'granted') {
      try {
        new Notification(title, { body, icon: '/static/img/logo.svg' });
      } catch (e) {
        // Ignore on mobile browsers requiring ServiceWorkerRegistration
      }
    }
  }
};

window.FocusNotifications = FocusNotifications;
