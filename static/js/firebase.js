/**
 * FocusLoop Firebase Web SDK Integration
 * Handles optional Firebase Auth (Google Sign-In), Cloud Firestore snapshot sync,
 * and Firebase Cloud Messaging (FCM) push token registration.
 */

(function () {
  const FocusFirebase = {
    app: null,
    auth: null,
    db: null,
    messaging: null,
    config: null,

    init() {
      const cfgEl = document.getElementById('firebase-web-config');
      if (!cfgEl) return;
      try {
        this.config = JSON.parse(cfgEl.textContent || '{}');
      } catch (e) {
        return;
      }
      if (!this.config || !this.config.apiKey || !this.config.projectId) {
        return;
      }
      if (!window.firebase || !window.firebase.initializeApp) {
        return;
      }

      if (!window.firebase.apps.length) {
        this.app = window.firebase.initializeApp(this.config);
      } else {
        this.app = window.firebase.app();
      }

      if (window.firebase.auth) {
        this.auth = window.firebase.auth();
      }
      if (window.firebase.firestore) {
        this.db = window.firebase.firestore();
      }
      if (window.firebase.messaging && window.firebase.messaging.isSupported && window.firebase.messaging.isSupported()) {
        try {
          this.messaging = window.firebase.messaging();
          this.messaging.onMessage((payload) => {
            const title = (payload.notification && payload.notification.title) || 'FocusLoop';
            const body = (payload.notification && payload.notification.body) || 'New focus notification';
            if (typeof showToast === 'function') showToast(`${title}: ${body}`, 'info');
            if (window.FocusNotifications) window.FocusNotifications.refresh();
          });
        } catch (err) {
          console.warn('FCM init skipped:', err);
        }
      }
    },

    isReady() {
      return Boolean(this.app && this.config && this.config.apiKey);
    },

    async signInWithGoogle() {
      if (!this.auth) {
        if (typeof showToast === 'function') {
          showToast('Configure FIREBASE_* environment variables to enable Google Sign-In', 'info');
        }
        return;
      }
      const provider = new window.firebase.auth.GoogleAuthProvider();
      const cred = await this.auth.signInWithPopup(provider);
      const idToken = await cred.user.getIdToken();
      const res = await fetch('/api/auth/firebase', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id_token: idToken }),
      });
      const data = await res.json();
      if (data.success && data.redirect) {
        window.location.href = data.redirect;
      } else {
        throw new Error(data.error || 'Firebase sign-in failed');
      }
    },

    async saveSnapshot(snapshot) {
      if (!this.db || !this.auth || !this.auth.currentUser) return false;
      const uid = this.auth.currentUser.uid;
      await this.db.collection('users').doc(uid).collection('focusloop').doc('latest').set(snapshot, { merge: true });
      return true;
    },

    async registerPushToken() {
      if (!this.messaging || !this.config.vapidKey || !('serviceWorker' in navigator)) return null;
      const reg = await navigator.serviceWorker.register('/static/firebase-messaging-sw.js');
      const token = await this.messaging.getToken({
        vapidKey: this.config.vapidKey,
        serviceWorkerRegistration: reg,
      });
      if (token) {
        await fetch('/api/notifications/fcm-token', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ fcm_token: token }),
        });
      }
      return token;
    },
  };

  window.FocusFirebase = FocusFirebase;
  document.addEventListener('DOMContentLoaded', () => FocusFirebase.init());
})();
