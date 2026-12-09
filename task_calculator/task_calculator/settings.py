import os
from pathlib import Path
from dotenv import load_dotenv, find_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

ROOT_ENV_FILE = BASE_DIR.parent / '.env'
load_dotenv(ROOT_ENV_FILE if ROOT_ENV_FILE.exists() else find_dotenv())

SECRET_KEY = os.environ['SECRET_KEY']

DEBUG = os.environ.get('DJANGO_DEBUG', 'False').lower() in {
    '1',
    'true',
    'yes',
    'on',
}

ALLOWED_HOSTS = os.getenv('ALLOWED_HOSTS', '127.0.0.1').split(',')

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django_bootstrap5',
    'common.apps.CommonConfig',
    'users.apps.UsersConfig',
    'calculator.apps.CalculatorConfig',
    'task_tracking.apps.TaskTrackingConfig',
    'methodologies.apps.MethodologiesConfig',
    'specifications.apps.SpecificationsConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'task_calculator.urls'

TEMPLATES_DIR = BASE_DIR / 'templates'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [TEMPLATES_DIR],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'task_calculator.wsgi.application'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ.get('DB_NAME', 'taskcalculator'),
        'USER': os.environ.get('DB_USER', 'taskcalculator'),
        'PASSWORD': os.environ.get('DB_PASSWORD', ''),
        'HOST': os.environ.get('DB_HOST', '127.0.0.1'),
        'PORT': os.environ.get('DB_PORT', '5432'),
        'CONN_MAX_AGE': 60,
    }
}


AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': (
            'django.contrib.auth.password_validation.'
            'UserAttributeSimilarityValidator'
        ),
    },
    {
        'NAME': (
            'django.contrib.auth.password_validation.'
            'MinimumLengthValidator'
        ),
    },
    {
        'NAME': (
            'django.contrib.auth.password_validation.'
            'CommonPasswordValidator'
        ),
    },
    {
        'NAME': (
            'django.contrib.auth.password_validation.'
            'NumericPasswordValidator'
        ),
    },
]

LANGUAGE_CODE = 'ru'

TIME_ZONE = 'UTC'

USE_I18N = True

USE_TZ = True

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': (
            'whitenoise.storage.CompressedManifestStaticFilesStorage'
        ),
    },
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

STATICFILES_DIRS = [BASE_DIR / 'static']

AUTH_USER_MODEL = 'calculator.MyUser'
LOGIN_REDIRECT_URL = 'index'
LOGOUT_REDIRECT_URL = 'login'
SESSION_EXPIRE_AT_BROWSER_CLOSE = True

# --- Production security settings ---
# Trusted origins for CSRF and session cookies
CSRF_TRUSTED_ORIGINS = [
    host.strip()
    for host in os.environ.get(
        'CSRF_TRUSTED_ORIGINS',
        'http://127.0.0.1,http://localhost',
    ).split(',')
    if host.strip()
]

# When behind a reverse proxy (nginx), trust its X-Forwarded-Proto header
SECURE_PROXY_SSL_HEADER = tuple(
    os.environ.get(
        'SECURE_PROXY_SSL_HEADER',
        'HTTP_X_FORWARDED_PROTO,https',
    ).split(',')
) if os.environ.get('SECURE_PROXY_SSL_HEADER') else None

# Security headers (adjust for HTTPS when ready)
SECURE_HSTS_SECONDS = int(os.environ.get('SECURE_HSTS_SECONDS', '0'))
SECURE_HSTS_INCLUDE_SUBDOMAINS = bool(
    os.environ.get('SECURE_HSTS_INCLUDE_SUBDOMAINS', 'False').lower() in {
        '1', 'true', 'yes', 'on'
    }
)
SECURE_HSTS_PRELOAD = bool(
    os.environ.get('SECURE_HSTS_PRELOAD', 'False').lower() in {
        '1', 'true', 'yes', 'on'
    }
)