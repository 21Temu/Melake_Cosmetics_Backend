import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')
load_dotenv(BASE_DIR.parent / '.env.local')

# ========== SECURITY - READ FROM ENVIRONMENT VARIABLES ==========
# Get secret key from environment variable (for production security)
SECRET_KEY = os.environ.get('SECRET_KEY', 'UEr0xXhiz7hhzNvIFX3elRWfKPp-l-w0OlvaYecvb-vG8EV8AKs4gmDrsnFD3bNNJuM')

# Debug mode is enabled for local development unless explicitly disabled.
DEBUG = os.environ.get('DEBUG', 'True').lower() == 'true'

# Allow every local host in development; override with ALLOWED_HOSTS in deployment.
ALLOWED_HOSTS = os.environ.get('ALLOWED_HOSTS', '*').split(',')

# ========== END SECURITY ==========

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'rest_framework.authtoken',
    'corsheaders',
    'api',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'api.middleware.StoreMaintenanceMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

# WhiteNoise serves collected static files in production; Django's runserver
# serves static files directly during development.
if not DEBUG:
    INSTALLED_APPS.append('whitenoise.runserver_nostatic')
    MIDDLEWARE.insert(1, 'whitenoise.middleware.WhiteNoiseMiddleware')

ROOT_URLCONF = 'ecommerce_backend.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [os.path.join(BASE_DIR, 'templates')],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'ecommerce_backend.wsgi.application'

# ========== DATABASE - SQLITE LOCALLY, DATABASE_URL WHEN OPTED IN ==========
USE_SQLITE = os.environ.get(
    'USE_SQLITE',
    'True' if DEBUG and not os.environ.get('DATABASE_URL') else 'False',
).lower() == 'true'

if USE_SQLITE:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }
else:
    import dj_database_url

    database_url = os.environ.get('DATABASE_URL')
    if not database_url:
        raise ValueError('DATABASE_URL must be set when USE_SQLITE is False.')

    DATABASES = {
        'default': dj_database_url.config(
            default=database_url,
            conn_max_age=600,
            ssl_require=True,
        )
    }
# ========== END DATABASE ==========

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

# ========== STATIC & MEDIA FILES ==========
STATIC_URL = '/static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')  # ADDED: Where collectstatic puts files
if DEBUG:
    STATICFILES_STORAGE = 'django.contrib.staticfiles.storage.StaticFilesStorage'
else:
    STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'

MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')
# ========== END STATIC & MEDIA ==========

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# ========== CORS - READ FROM ENVIRONMENT VARIABLES ==========
CORS_ALLOWED_ORIGINS = os.environ.get(
    'CORS_ALLOWED_ORIGINS',
    'http://localhost:3000,'
    'http://127.0.0.1:3000,'
    'http://localhost:5173,'
    'http://127.0.0.1:5173,'
    'https://melakeshop.vercel.app,'
    'https://melake-shop.onrender.com',
).split(',')

CORS_ALLOW_CREDENTIALS = True

# In development, allow all origins
if DEBUG:
    CORS_ALLOW_ALL_ORIGINS = True
else:
    CORS_ALLOW_ALL_ORIGINS = False
# ========== END CORS ==========


# ========== CSRF TRUSTED ORIGINS - READ FROM ENVIRONMENT ==========
CSRF_TRUSTED_ORIGINS = os.environ.get(
    'CSRF_TRUSTED_ORIGINS',
    'http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,'
    'http://127.0.0.1:5173,https://melakeshop.vercel.app,'
    'https://melake-shop.onrender.com',
).split(',')
# ========== END CSRF ==========

FRONTEND_URL = os.environ.get(
    'FRONTEND_URL',
    'http://localhost:3000' if DEBUG else 'https://melakeshop.vercel.app',
)
FRONTEND_ALLOWED_ORIGINS = os.environ.get(
    'FRONTEND_ALLOWED_ORIGINS',
    'https://melakeshop.vercel.app,http://localhost:3000,'
    'http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173',
).split(',')
CHAPA_SECRET_KEY = os.environ.get('CHAPA_SECRET_KEY', '')
CHAPA_CALLBACK_URL = os.environ.get('CHAPA_CALLBACK_URL', '')
GROQ_API_KEY = os.environ.get('GROQ_API_KEY', '')
GROQ_MODEL = os.environ.get('GROQ_MODEL', 'openai/gpt-oss-120b')
NEON_REALTIME_URL = os.environ.get('NEON_REALTIME_URL', '')
PRODUCT_LIVE_SECRET = os.environ.get('PRODUCT_LIVE_SECRET', '')
NEON_BRANCH_ID = os.environ.get('NEON_BRANCH_ID', '')
NEON_FUNCTION_HOST_SUFFIX = os.environ.get('NEON_FUNCTION_HOST_SUFFIX', '')
NEON_PRODUCT_LIVE_FUNCTION_URL = os.environ.get(
    'NEON_PRODUCT_LIVE_FUNCTION_URL',
    (
        f'https://{NEON_BRANCH_ID}-prodquery{NEON_FUNCTION_HOST_SUFFIX}'
        if NEON_BRANCH_ID and NEON_FUNCTION_HOST_SUFFIX
        else ''
    ),
)

# ========== REST FRAMEWORK SETTINGS ==========
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.TokenAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticatedOrReadOnly',
    ],
    'DEFAULT_PAGINATION_CLASS': 'api.pagination.FlexiblePageNumberPagination',
    'PAGE_SIZE': 10,
    'DEFAULT_THROTTLE_RATES': {
        'anon': '10/minute',
        'user': '30/minute',
    },
}
# ========== END REST FRAMEWORK ==========

# ========== ADDED: SECURITY SETTINGS FOR PRODUCTION ==========
# Only apply these in production (when DEBUG is False)
if not DEBUG:
    SECURE_SSL_REDIRECT = True  # Redirect all HTTP to HTTPS
    SESSION_COOKIE_SECURE = True  # Only send cookies over HTTPS
    CSRF_COOKIE_SECURE = True  # Only send CSRF cookies over HTTPS
    SECURE_BROWSER_XSS_FILTER = True  # Enable browser XSS filter
    SECURE_CONTENT_TYPE_NOSNIFF = True  # Prevent MIME type sniffing
    SECURE_HSTS_SECONDS = 31536000  # 1 year - HTTP Strict Transport Security
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
# ========== END SECURITY SETTINGS ==========
