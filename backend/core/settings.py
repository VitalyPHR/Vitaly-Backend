from pathlib import Path
from dotenv import load_dotenv
from datetime import timedelta
from celery.schedules import crontab 
import os 

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv()  # Carrega as variáveis de ambiente do arquivo .env

SECRET_KEY = os.getenv('SECRET_KEY')
DEBUG = os.getenv('DEBUG', 'True') == 'True'
ALLOWED_HOSTS = [host.strip() for host in os.getenv('ALLOWED_HOSTS', 'localhost').split(',')]
CSRF_TRUSTED_ORIGINS = [host.strip() for host in os.getenv('CSRF_TRUSTED_ORIGINS', 'https://localhost').split(',')]
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', os.getenv('SECURE_PROXY_SSL_HEADER_VALUE', 'https'))


# ── Fallback externo de interações (CRF-MG) ─────────────────
CRF_MG_API_URL = os.getenv('CRF_MG_API_URL', '').rstrip('/')
CRF_MG_API_KEY = os.getenv('CRF_MG_API_KEY', '')
CRF_MG_TIMEOUT = int(os.getenv('CRF_MG_TIMEOUT', '5'))       # segundos
CRF_MG_CACHE_TTL = int(os.getenv('CRF_MG_CACHE_TTL', str(60 * 60 * 24)))  # 24h

# ── Twilio (WhatsApp + SMS) ──────────────────────────────
TWILIO_ACCOUNT_SID = os.getenv('TWILIO_ACCOUNT_SID', '')
TWILIO_AUTH_TOKEN = os.getenv('TWILIO_AUTH_TOKEN', '')

# WhatsApp Sandbox (dev) — o número padrão do sandbox é +14155238886
TWILIO_WHATSAPP_FROM = os.getenv('TWILIO_WHATSAPP_FROM', 'whatsapp:+14155238886')

# SMS — número Twilio comprado (trial dá créditos iniciais)
TWILIO_SMS_FROM = os.getenv('TWILIO_SMS_FROM', '')

# ── Expo Push ─────────────────────────────────────────────
EXPO_PUSH_ENABLED = os.getenv('EXPO_PUSH_ENABLED', 'False') == 'True'


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.sites',
    'corsheaders',  # para permitir CORS
    'django_filters',  # para filtros avançados
    'rest_framework',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',
    # Aplicações Allauth
    'allauth',
    'allauth.account',
    'allauth.socialaccount',
    'allauth.socialaccount.providers.google',
    'allauth.socialaccount.providers.facebook',
    'allauth.socialaccount.providers.apple',
    'allauth.socialaccount.providers.microsoft',

    # Aplicações dj-rest-auth
    'dj_rest_auth',
    'dj_rest_auth.registration',
    'storages',
    
    'drf_spectacular',  # para documentação OpenAPI
    'apps.users',  # app de usuários
    'apps.treatments',  # app de tratamentos
    'apps.sharing',
    'apps.records',
    'apps.emergency',
    'apps.ai',
]

# WARNINGS SILENCIADOS
SILENCED_SYSTEM_CHECKS = ["auth.W004"]

SITE_ID = 1

AWS_ACCESS_KEY_ID = os.getenv('MINIO_ACCESS_KEY', 'minioadmin')
AWS_SECRET_ACCESS_KEY = os.getenv('MINIO_SECRET_KEY', 'minioadmin')
AWS_STORAGE_BUCKET_NAME = os.getenv('MINIO_BUCKET_NAME', 'vitaly-docs')
AWS_S3_ENDPOINT_URL = os.getenv('MINIO_ENDPOINT', 'http://minio:9000')
AWS_S3_EXTERNAL_ENDPOINT_URL = os.getenv(
    'MINIO_EXTERNAL_ENDPOINT',
    'http://localhost:9000',
)
AWS_S3_REGION_NAME = os.getenv('AWS_REGION', 'us-east-1')
AWS_DEFAULT_ACL = None               # Privado (herda a regra do bucket)
AWS_QUERYSTRING_AUTH = True          # Gera URLs assinadas temporárias
AWS_QUERYSTRING_EXPIRE = 3600        # URL expira em 1 hora (3600s)
AWS_S3_FILE_OVERWRITE = False        # Impede sobrescrever arquivos com o mesmo nome


STORAGES = {
    "default": {
        "BACKEND": "core.storage.MinioPublicStorage",
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'allauth.account.middleware.AccountMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'core.middleware.FingerprintMiddleware',
]

ACCOUNT_ADAPTER = 'apps.users.adapters.NoSessionAccountAdapter'

CORS_ALLOWED_ORIGINS = [
    os.getenv('FRONTEND_URL', 'http://localhost:5173'),
]
CORS_ALLOW_CREDENTIALS = True

ROOT_URLCONF = 'core.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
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

WSGI_APPLICATION = 'core.wsgi.application'

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'apps.users.authentication.CookieJWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',      # Exige autenticação
        'apps.users.permissions.FingerprintPermission',    # Valida fingerprint
    ],
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
}

SPECTACULAR_SETTINGS = {
    'TITLE': 'Vitaly Backend API',
    'DESCRIPTION': 'Documentação da API com OpenAPI 3',
    'VERSION': '1.0.0',
}


# Database
# https://docs.djangoproject.com/en/4.2/ref/settings/#databases

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.getenv('POSTGRES_DB'),
        'USER': os.getenv('POSTGRES_USER'),
        'PASSWORD': os.getenv('POSTGRES_PASSWORD'),
        'HOST': os.getenv('POSTGRES_HOST'),
        'PORT': os.getenv('POSTGRES_PORT'),
    }
}


CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': os.getenv('REDIS_URL'),
        'KEY_PREFIX': 'vitaly',
        'TIMEOUT': 300, # 5 min padrão (pode ser sobrescrito em cada view)
    }
}

# celery settings

CELERY_BROKER_URL = os.getenv('REDIS_URL')
CELERY_RESULT_BACKEND = os.getenv('REDIS_URL')
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = 'UTC'
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True

CELERY_BEAT_SCHEDULE = {
    'check-low-stock-daily': {
        'task': 'core.celery.check_low_stock_task',
        'schedule': crontab(hour=8, minute=0),  # todos os dias às 8h
    },
}

# email settings

EMAIL_BACKEND = os.getenv(
    'EMAIL_BACKEND',
    'django.core.mail.backends.console.EmailBackend' if DEBUG else 'django.core.mail.backends.dummy.EmailBackend',
)
if EMAIL_BACKEND == 'django.core.mail.backends.smtp.EmailBackend':
    EMAIL_HOST = os.getenv('EMAIL_HOST', 'localhost')
    EMAIL_PORT = int(os.getenv('EMAIL_PORT', '587'))
    EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER', '')
    EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD', '')
    EMAIL_USE_SSL = os.getenv('EMAIL_USE_SSL', 'False') == 'True'
    EMAIL_USE_TLS = os.getenv('EMAIL_USE_TLS', 'False' if EMAIL_USE_SSL else 'True') == 'True'
    EMAIL_TIMEOUT = 15
DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', 'webmaster@localhost')


# ── Compartilhamento de links ────────────────────────────
# URL base do frontend que renderiza a página pública.
# O backend monta: f"{SHARING_BASE_URL}/shared/{token}"
SHARING_BASE_URL = os.getenv('SHARING_BASE_URL', 'http://localhost:5173').rstrip('/')



# Password validation
# https://docs.djangoproject.com/en/4.2/ref/settings/#auth-password-validators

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

# authentication settings

AUTHENTICATION_BACKENDS = [
    'django.contrib.auth.backends.ModelBackend',
    'allauth.account.auth_backends.AuthenticationBackend',
]

REST_AUTH = {
    'USE_JWT': True,
    'JWT_SERIALIZER': 'apps.users.serializers.CustomTokenObtainPairSerializer',
    'USER_DETAILS_SERIALIZER': 'apps.users.serializers.UserDetailSerializer',
    'REGISTER_SERIALIZER': 'apps.users.serializers.CustomRegisterSerializer',
    'PASSWORD_CHANGE_SERIALIZER': 'apps.users.serializers.CustomPasswordChangeSerializer',
    'JWT_AUTH_COOKIE': 'vitaly_access',          # Nome do cookie de Access Token
    'JWT_AUTH_REFRESH_COOKIE': 'vitaly_refresh', # Nome do cookie de Refresh Token
    'JWT_AUTH_HTTPONLY': True,                   # Impede leitura via JS (Segurança)
    'JWT_AUTH_SAMESITE': 'Lax',
    'JWT_AUTH_SECURE': not DEBUG,                # True em produção (HTTPS), False localmente
    'SESSION_LOGIN': False,                      # Desativa login por sessão comum do Django
    'TOKEN_MODEL': None,
}

JWT_AUTH_COOKIE_PATH = '/api'

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=15),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
}

# social account settings

SOCIALACCOUNT_ADAPTER = 'apps.users.social_adapter.VitalySocialAccountAdapter'
google_client_id = os.getenv('GOOGLE_CLIENT_ID', '')
google_client_secret = os.getenv('GOOGLE_CLIENT_SECRET', '')

SOCIALACCOUNT_PROVIDERS = {
    'google': {
        'SCOPE': [
            'profile',
            'email',
        ],
        'AUTH_PARAMS': {
            'access_type': 'online',
        },
        'OAUTH_PKCE_ENABLED': True,
    },
    'facebook': {
        'METHOD': 'oauth2',
        'SCOPE': ['email', 'public_profile'],
        'FIELDS': [
            'id',
            'email',
            'name',
            'first_name',
            'last_name',
            'verified',
        ],
        'EXCHANGE_TOKEN': True,
        'VERSION': 'v13.0',
    },
    'microsoft': {
        'SCOPE': ['User.Read'],
    },
    'apple': {
        'SCOPE': ['name', 'email'],
    }
}


AUTH_USER_MODEL = 'users.User'
ACCOUNT_AUTHENTICATION_METHOD = 'email'
ACCOUNT_EMAIL_REQUIRED = True
ACCOUNT_USERNAME_REQUIRED = False
ACCOUNT_USER_MODEL_USERNAME_FIELD = None

# Como você está usando API + JWT, não queremos verificar email via template padrão do Django
if google_client_id and google_client_secret:
    SOCIALACCOUNT_PROVIDERS['google']['APP'] = {
        'client_id': google_client_id,
        'secret': google_client_secret,
    }

SOCIALACCOUNT_EMAIL_VERIFICATION = 'none' 
ACCOUNT_EMAIL_VERIFICATION = 'none'


# Internationalization
# https://docs.djangoproject.com/en/4.2/topics/i18n/

LANGUAGE_CODE = 'pt-br'

TIME_ZONE = 'America/Sao_Paulo'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/4.2/howto/static-files/

STATIC_URL = 'static/'

# Default primary key field type
# https://docs.djangoproject.com/en/4.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Django é o único ponto de entrada público do módulo de IA.
AI_SERVICE_URL = os.getenv('AI_SERVICE_URL', 'http://ia:8001')
AI_INTERNAL_TOKEN = os.getenv('AI_INTERNAL_TOKEN', '')
AI_REDIS_URL = os.getenv('AI_REDIS_URL', 'redis://redis:6379/2')
AI_CONSENT_VERSION = 'ai-dev-v1'
