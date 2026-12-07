"""Configuración del backend de Justo.

Los secretos se leen de `backend/.env` (RN-013), que no se sube al repositorio. Ver
`backend/.env.example`.
"""
import json
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
RAIZ_REPO = BASE_DIR.parent

# El motor de la spec 003 se importa desde la raíz del repositorio, sin copiarlo.
if str(RAIZ_REPO) not in sys.path:
    sys.path.insert(0, str(RAIZ_REPO))


def leer_env(ruta):
    """Lee un archivo `CLAVE=valor` simple. Ignora líneas vacías y las que empiezan con `#`."""
    valores = {}
    if not ruta.exists():
        return valores
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        valores[clave.strip()] = valor.strip().strip('"').strip("'")
    return valores


_ENV = leer_env(BASE_DIR / ".env")

SECRET_KEY = _ENV.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    raise SystemExit(
        "Falta DJANGO_SECRET_KEY en backend/.env. Copia backend/.env.example a backend/.env "
        "y pon una clave propia."
    )

DEBUG = _ENV.get("DJANGO_DEBUG", "0") == "1"

ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "rest_framework",
    "cuentas",
    "empresas",
    "ventas",
    "jornadas",
    "ia",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "ventas.middleware.LimpiezaOriginales",
]

ROOT_URLCONF = "justo.urls"

TEMPLATES = []

WSGI_APPLICATION = "justo.wsgi.application"

# SQLite con WAL: el hilo del motor escribe mientras las vistas leen (D11).
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        # JUSTO_BD: otra base, para la prueba de punta a punta del frontend (spec 006, D6).
        "NAME": os.environ.get("JUSTO_BD") or BASE_DIR / "db.sqlite3",
        "OPTIONS": {
            "init_command": "PRAGMA journal_mode=WAL;",
            "transaction_mode": "IMMEDIATE",
        },
    }
}

# RF-002: al menos 8 caracteres, no solo números y no una contraseña común.
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]

PRUEBAS = len(sys.argv) > 1 and sys.argv[1] == "test"
if PRUEBAS:
    # Solo en `manage.py test`: un hash rápido para no esperar el PBKDF2 en cada cuenta de prueba.
    # Fuera de las pruebas se usa el de Django (PBKDF2, RF-002).
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

LANGUAGE_CODE = "es-cl"
TIME_ZONE = "America/Santiago"
USE_I18N = True
USE_TZ = True

MEDIA_ROOT = Path(os.environ["JUSTO_MEDIA"]) if os.environ.get("JUSTO_MEDIA") else BASE_DIR / "media"
MEDIA_URL = "/media/"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Usuario propio con el correo como identificador, antes de la primera migración (D4).
AUTH_USER_MODEL = "cuentas.Usuario"

# Cookie de sesión y CSRF; el frontend pasa por el proxy de Vite, así que no hay CORS (D3).
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"

# Archivos de hasta 50 MB (RF-008); Django los pasa a disco sobre 2,5 MB.
DATA_UPLOAD_MAX_MEMORY_SIZE = 60 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 2_621_440

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.MultiPartParser",
    ],
    "EXCEPTION_HANDLER": "justo.api.manejar_excepcion",
}

# El motor corre en un hilo aparte; las pruebas pueden correrlo en el mismo hilo (D10).
JUSTO_MOTOR_EN_HILO = True

# IA (spec 005, D3). Opcional: sin clave, todo sale de las reglas de la spec 004. Con
# `manage.py test` queda apagada aunque haya clave, para que ninguna prueba llame a la red; las
# que la usan la encienden con `override_settings` y un transporte falso.
IA_BASE_URL = _ENV.get("IA_BASE_URL", "").rstrip("/")
DASHSCOPE_API_KEY = _ENV.get("DASHSCOPE_API_KEY", "")
IA_MODELO = _ENV.get("IA_MODELO", "qwen4-35b-a3b")
IA_MODELO_RESPALDO = _ENV.get("IA_MODELO_RESPALDO", "")
IA_EXTRAS = json.loads(_ENV.get("IA_EXTRAS") or "{}")
IA_TIMEOUT = float(_ENV.get("IA_TIMEOUT") or 15)
IA_PARTES = [p.strip() for p in (_ENV.get("IA_PARTES") or "columnas,duracion,explicacion").split(",") if p.strip()]
IA_TANDA = int(_ENV.get("IA_TANDA") or 40)
# JUSTO_IA=0 apaga la IA sin tocar backend/.env (la prueba de punta a punta del frontend, D6).
IA_ACTIVA = bool(IA_BASE_URL and DASHSCOPE_API_KEY) and not PRUEBAS and os.environ.get("JUSTO_IA") != "0"
TYPESAFE_API_KEY = _ENV.get("TYPESAFE_API_KEY", "")
IA_JEV_UMBRAL = float(_ENV.get("IA_JEV_UMBRAL") or 0.8)

# El frontend ya armado (`npm run build`), que Django sirve en `/` (spec 006, D5).
FRONTEND_DIST = RAIZ_REPO / "frontend" / "dist"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"consola": {"class": "logging.StreamHandler"}},
    # En las pruebas solo se muestran advertencias y errores.
    "loggers": {
        "justo": {"handlers": ["consola"], "level": "WARNING" if PRUEBAS else "INFO"},
        # Las pruebas de la IA fallan a propósito; sus avisos se revisan con `assertLogs`.
        "justo.ia": {"level": "ERROR" if PRUEBAS else "INFO"},
    },
}
