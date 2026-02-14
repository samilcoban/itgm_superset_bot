# superset_config.py

# The key you just generated
SECRET_KEY = 'YOUR_GENERATED_KEY_HERE'

# Since you're using DuckDB for data, Superset still needs its own 
# small metadata database (users, dashboards, etc.)
# This keeps it in your local folder:
import os
basedir = os.path.abspath(os.path.dirname(__file__))
SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(basedir, 'superset.db')

# ---------------------------------------------------------
# IFRAME & SECURITY (Enable professional embedding)
# ---------------------------------------------------------
PUBLIC_ROLE_LIKE = "Gamma"
GUEST_ROLE_NAME = "Public"

# Feature flags for embedding
FEATURE_FLAGS = {
    "ENABLE_AI_ASSISTANT": True,
    "EMBEDDED_SUPERSET": True
}

# Allow embedding from all (or specific) origins
ENABLE_CORS = True
CORS_OPTIONS = {
    'supports_credentials': True,
    'allow_headers': ['*'],
    'resources': [r'/api/v1/.*', r'/superset/.*'],
    'origins': ['*'], # In production, set this to your Streamlit URL
}

# X-Frame-Options must be ALLOWALL for embedding to work reliably
HTTP_HEADERS = {'X-Frame-Options': 'ALLOWALL'}

# Content Security Policy for modern browsers
TALISMAN_CONFIG = {
    "content_security_policy": {
        "frame-ancestors": ["*", "localhost:8501", "http://localhost:8501"],
        "frame-src": ["*", "http://localhost:8501"],
    },
    "force_https": False,
}

# Cross-site Cookie settings for IFrame
# DİKKAT: Samesite=None için Secure=True gerekebilir ancak lokal HTTP'de sorun çıkarabilir.
# Genelde lokalde Lax + CSRF kapalı olması yeterlidir.
SESSION_COOKIE_SAMESITE = 'Lax'
SESSION_COOKIE_HTTPONLY = True
WTF_CSRF_ENABLED = False
WTF_CSRF_EXEMPT_LIST = ["/superset/explore_json/", "/superset/fetch_datasource_metadata/"]
