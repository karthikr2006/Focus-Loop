"""
FocusLoop Firebase Integration Service
Provides optional Firebase Web SDK configuration, ID token verification (via
firebase-admin when installed or google-auth fallback), and Firestore sync helpers.
Works gracefully in local/offline mode when Firebase credentials are not set.
"""

import json
import os


def get_firebase_web_config():
    """Returns public Firebase Web SDK configuration from environment variables."""
    config = {
        "apiKey": os.environ.get("FIREBASE_API_KEY", "").strip(),
        "authDomain": os.environ.get("FIREBASE_AUTH_DOMAIN", "").strip(),
        "projectId": os.environ.get("FIREBASE_PROJECT_ID", "").strip(),
        "storageBucket": os.environ.get("FIREBASE_STORAGE_BUCKET", "").strip(),
        "messagingSenderId": os.environ.get("FIREBASE_MESSAGING_SENDER_ID", "").strip(),
        "appId": os.environ.get("FIREBASE_APP_ID", "").strip(),
        "measurementId": os.environ.get("FIREBASE_MEASUREMENT_ID", "").strip(),
        "vapidKey": os.environ.get("FIREBASE_VAPID_KEY", "").strip(),
    }
    return config


def is_firebase_configured():
    """True when the minimum Firebase Web configuration is present."""
    cfg = get_firebase_web_config()
    return bool(cfg["apiKey"] and cfg["authDomain"] and cfg["projectId"])


def get_firebase_status():
    """Returns connection status and enabled Firebase capabilities."""
    cfg = get_firebase_web_config()
    configured = is_firebase_configured()
    return {
        "configured": configured,
        "project_id": cfg["projectId"] or None,
        "auth_enabled": configured,
        "firestore_enabled": configured,
        "fcm_enabled": bool(configured and cfg["messagingSenderId"]),
        "web_config": cfg if configured else {},
    }


def verify_firebase_id_token(id_token):
    """
    Verifies a Firebase Authentication ID token.
    Uses firebase_admin if installed, else falls back to google.oauth2.id_token.verify_firebase_token.
    Returns decoded claims dict or raises ValueError.
    """
    if not id_token or not isinstance(id_token, str):
        raise ValueError("Missing Firebase ID token.")

    project_id = os.environ.get("FIREBASE_PROJECT_ID", "").strip() or None

    # 1. Try firebase-admin if installed and configured
    try:
        import firebase_admin
        from firebase_admin import auth as fb_auth, credentials

        if not firebase_admin._apps:
            cred_json = os.environ.get("FIREBASE_SERVICE_ACCOUNT_JSON", "").strip()
            cred_path = os.environ.get("FIREBASE_CREDENTIALS_PATH", "").strip()
            if cred_json:
                cred = credentials.Certificate(json.loads(cred_json))
                firebase_admin.initialize_app(cred)
            elif cred_path and os.path.exists(cred_path):
                cred = credentials.Certificate(cred_path)
                firebase_admin.initialize_app(cred)
            elif project_id:
                firebase_admin.initialize_app(options={"projectId": project_id})

        if firebase_admin._apps:
            return fb_auth.verify_id_token(id_token)
    except ImportError:
        pass
    except Exception as exc:
        raise ValueError(f"Firebase Admin verification failed: {exc}")

    # 2. Fallback: google-auth Firebase token verifier
    try:
        from google.auth.transport import requests as google_requests
        from google.oauth2 import id_token as google_id_token

        request_adapter = google_requests.Request()
        claims = google_id_token.verify_firebase_token(
            id_token, request_adapter, audience=project_id
        )
        if not claims or not claims.get("sub"):
            raise ValueError("Invalid Firebase token claims.")
        return claims
    except Exception as exc:
        raise ValueError(f"Unable to verify Firebase ID token: {exc}")
