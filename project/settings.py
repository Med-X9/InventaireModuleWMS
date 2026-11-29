from decouple import config, Csv
from pathlib import Path
from corsheaders.defaults import default_headers
from django.utils.translation import gettext_lazy as _
import os
from datetime import timedelta


# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent


# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = config('DJANGO_SECRET_KEY')

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = config('DJANGO_DEBUG', default=True, cast=bool)

ALLOWED_HOSTS = config('DJANGO_ALLOWED_HOSTS', cast=Csv())


# Application definition

INSTALLED_APPS = [
    'jazzmin',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'drf_yasg',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',
    'simple_history',
    'import_export',
    'rest_framework.authtoken',
    'apps.users',
    'apps.inventory',
    'apps.mobile',
    'corsheaders',
    'apps.masterdata',
    'apps.devices',
]

# AUTH_USER_MODEL = 'users.UserWeb'



MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware', 
    'django.middleware.common.CommonMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'django.middleware.locale.LocaleMiddleware',
    'project.middleware.security_headers.SecurityHeadersMiddleware',  # Headers de sécurité
    'project.middleware.ActionLoggingMiddleware',
    'apps.masterdata.middleware.CreateTeamsButtonMiddleware',  # Middleware pour le bouton "Créer des équipes"
    'apps.users.middleware.WebRoleAccessMiddleware',  # Droits web par rôle (admin, superviseur, direction, operateur)
    # 'apps.inventory.middleware.CreatePersonnesButtonMiddleware',  # Désactivé - utiliser l'action admin à la place
]


# CORS Configuration
CORS_ALLOW_ALL_ORIGINS = config('CORS_ALLOW_ALL_ORIGINS', default=False, cast=bool)
CORS_ALLOWED_ORIGINS = config('CORS_ALLOWED_ORIGINS', default='', cast=Csv())
CORS_ALLOW_CREDENTIALS = config('CORS_ALLOW_CREDENTIALS', default=True, cast=bool)

# CORS Methods - lire depuis .env ou utiliser les valeurs par défaut
CORS_ALLOW_METHODS_STR = config('CORS_ALLOW_METHODS', default='GET,POST,PUT,PATCH,DELETE,OPTIONS')
CORS_ALLOW_METHODS = [method.strip() for method in CORS_ALLOW_METHODS_STR.split(',') if method.strip()]

# CORS Headers - lire depuis .env ou utiliser les valeurs par défaut
CORS_ALLOW_HEADERS_STR = config('CORS_ALLOW_HEADERS', default='')
if CORS_ALLOW_HEADERS_STR:
    # Si défini dans .env, utiliser la liste fournie
    CORS_ALLOW_HEADERS = [header.strip() for header in CORS_ALLOW_HEADERS_STR.split(',') if header.strip()]
else:
    # Sinon, utiliser les headers par défaut + authorization
    CORS_ALLOW_HEADERS = list(default_headers) + ['authorization']



ROOT_URLCONF = 'project.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [str(BASE_DIR / 'templates')],  # Ajouter le dossier templates à la racine
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'django.template.context_processors.i18n',
            ],
        },
    },
]

WSGI_APPLICATION = 'project.wsgi.application'

# Monitoring connectivité PDA (heartbeat HTTP + PostgreSQL)
PDA_OFFLINE_THRESHOLD_SECONDS = config('PDA_OFFLINE_THRESHOLD_SECONDS', default=120, cast=int)
PDA_HEARTBEAT_MIN_INTERVAL_SECONDS = config('PDA_HEARTBEAT_MIN_INTERVAL_SECONDS', default=25, cast=int)

# Mobile : nombre max d'assignments ENTAME (lancés) par utilisateur et par inventaire
MOBILE_MAX_ENTAME_ASSIGNMENTS_PER_INVENTORY = config('MOBILE_MAX_ENTAME_ASSIGNMENTS_PER_INVENTORY', default=2, cast=int)


# Database
# https://docs.djangoproject.com/en/5.2/ref/settings/#databases

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': config('POSTGRES_DB', default='inventairedb'),
        'USER': config('POSTGRES_USER', default='postgres'),
        'PASSWORD': config('POSTGRES_PASSWORD', default='root'),
        'HOST': config('POSTGRES_HOST', default='127.0.0.1'),
        'PORT': config('POSTGRES_PORT', default='5432'),
        # Réutilisation des connexions pour améliorer les performances
        # CONN_MAX_AGE: durée en secondes pendant laquelle une connexion peut être réutilisée
        # 600 = 10 minutes (recommandé pour production)
        'CONN_MAX_AGE': 600,
        # Vérification de santé des connexions (recommandé avec CONN_MAX_AGE)
        'CONN_HEALTH_CHECKS': True,
    }
}
DEFAULT_CHARSET = 'utf-8'
AUTH_USER_MODEL = 'users.UserApp'

# Cache (LocMem par défaut — remplacer par Redis en production si besoin)
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'inventaire-wms-cache',
        'TIMEOUT': 60,
        'OPTIONS': {
            'MAX_ENTRIES': 5000,
        },
    }
}


# Password validation
# https://docs.djangoproject.com/en/5.2/ref/settings/#auth-password-validators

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



# Internationalization
# https://docs.djangoproject.com/en/5.2/topics/i18n/

LANGUAGE_CODE = 'fr'

TIME_ZONE = 'UTC'

USE_I18N = True

USE_TZ = True

LANGUAGES = [
    ('en', _('English')),
    ('fr', _('French')),
    # Ajoutez d'autres langues au besoin
]

LANGUAGE_CODE = 'en'


# Static files (CSS, JavaScript, Images)
STATIC_URL = config('DJANGO_STATIC_URL', default='/static/')

# Répertoire où Django collecte les fichiers statiques
STATIC_ROOT = config('DJANGO_STATIC_ROOT', default=os.path.join(BASE_DIR, 'staticfiles'))

# Si vous avez des fichiers statiques personnalisés dans votre projet (ex : CSS ou JS spécifiques)
# Ne pas inclure STATIC_ROOT dans STATICFILES_DIRS
staticfiles_dirs_default = os.path.join(BASE_DIR, 'static')
staticfiles_dirs_from_env = config('DJANGO_STATICFILES_DIRS', default=staticfiles_dirs_default)

# Convertir en Path pour normaliser les chemins et comparer
STATIC_ROOT_PATH = Path(STATIC_ROOT).resolve()
STATICFILES_DIRS_PATH = Path(staticfiles_dirs_from_env).resolve()

# Vérifier que STATICFILES_DIRS ne contient pas STATIC_ROOT
# et que le répertoire existe
STATICFILES_DIRS = []
if STATICFILES_DIRS_PATH != STATIC_ROOT_PATH and STATICFILES_DIRS_PATH.exists():
    STATICFILES_DIRS = [str(STATICFILES_DIRS_PATH)]


# Media files
MEDIA_URL = config('DJANGO_MEDIA_URL', default='/media/')
MEDIA_ROOT = config('DJANGO_MEDIA_ROOT', default=os.path.join(BASE_DIR, 'media'))

# Default primary key field type
# https://docs.djangoproject.com/en/5.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'



JAZZMIN_SETTINGS = {
    # title of the window (Will default to current_admin_site.site_title if absent or None)
    "site_title": "Inventory",

    # Title on the login screen (19 chars max) (defaults to current_admin_site.site_header if absent or None)
    "site_header": "Inventory",

    # Title on the brand (19 chars max) (defaults to current_admin_site.site_header if absent or None)
    "site_brand": "Inventory",

    # Logo to use for your site, must be present in static files, used for brand on top left
    "site_logo": "/logo_app.png",


    # Logo to use for your site, must be present in static files, used for login form logo (defaults to site_logo)
    "login_logo": "/logo_app.png",

    # Logo to use for login form in dark themes (defaults to login_logo)
    "login_logo_dark": "/logo_app.png",

    # CSS classes that are applied to the logo above
    "site_logo_classes": "img-circle",

    # Relative path to a favicon for your site, will default to site_logo if absent (ideally 32x32 px)
    "site_icon": "/logo_app.png",

    # Welcome text on the login screen
    "welcome_sign": "Welcome to Inventory",

    # Copyright on the footer
    "copyright": "SM@TCH",

    # List of model admins to search from the search bar, search bar omitted if excluded
    # If you want to use a single search field you dont need to use a list, you can use a simple string 
    "search_model": ["auth.User"],

    # Field name on user model that contains avatar ImageField/URLField/Charfield or a callable that receives the user
    "user_avatar": None,

    ############
    # Top Menu #
    ############

    # Links to put along the top menu
    "topmenu_links": [

        # Url that gets reversed (Permissions can be added)
        {"name": "Home",  "url": "admin:index", "permissions": ["auth.view_user"]},

        # external url that opens in a new window (Permissions can be added)
        # {"name": "Support", "url": "https://github.com/farridav/django-jazzmin/issues", "new_window": True},

        # model admin to link to (Permissions checked against model)
        {"model": "auth.User"},

        # App with dropdown menu to all its models pages (Permissions checked against models)
        {"app": "books"},
    ],

    #############
    # User Menu #
    #############

    # Additional links to include in the user menu on the top right ("app" url type is not allowed)
    "usermenu_links": [
        # {"name": "Support", "url": "https://github.com/farridav/django-jazzmin/issues", "new_window": True},
        {"model": "users.UserApp"}
    ],

    #############
    # Side Menu #
    #############

    # Whether to display the side menu
    "show_sidebar": True,

    # Whether to aut expand the menu
    "navigation_expanded": True,

    # Hide these apps when generating side menu e.g (auth)
    "hide_apps": [],

    # Hide these models when generating side menu (e.g auth.user)
    "hide_models": [],

    # List of apps (and/or models) to base side menu ordering off of (does not need to contain all apps/models)
    "order_with_respect_to": [
       
        "users.UserApp",
        "masterdata.Account",
        "masterdata.Family",
        "masterdata.Warehouse",
        "masterdata.ZoneType",
        "masterdata.Zone",
        "masterdata.SousZone",
        "masterdata.LocationType",
        "masterdata.Location",
        "masterdata.Product",
        "masterdata.UnitOfMeasure",
        "inventory.Personne",
        "auth", 
        
    ],

    "hide_models": ["token_blacklist.BlacklistedToken","token_blacklist.Outstandingtoken","authtoken.Tokens","knox.authtoken","authtoken.tokenproxy"],

    # Custom links to append to app groups, keyed on app name
    "custom_links": {
        "books": [{
            "name": "Make Messages",
            "url": "make_messages",
            "icon": "fas fa-comments",
            "permissions": ["books.view_book"]
        }]
    },

    # Custom icons for side menu apps/models See https://fontawesome.com/icons?d=gallery&m=free&v=5.0.0,5.0.1,5.0.10,5.0.11,5.0.12,5.0.13,5.0.2,5.0.3,5.0.4,5.0.5,5.0.6,5.0.7,5.0.8,5.0.9,5.1.0,5.1.1,5.2.0,5.3.0,5.3.1,5.4.0,5.4.1,5.4.2,5.13.0,5.12.0,5.11.2,5.11.1,5.10.0,5.9.0,5.8.2,5.8.1,5.7.2,5.7.1,5.7.0,5.6.3,5.5.0,5.4.2
    # for the full list of 5.13.0 free icon classes
     "icons": {
    # Auth & Utilisateurs
    "auth": "fas fa-users-cog",
    "auth.user": "fas fa-user",
    "auth.Group": "fas fa-users",
    "users.UserApp": "fas fa-user-shield",

    # Master Data
    "masterdata.Account": "fas fa-user-circle",
    "masterdata.Family": "fas fa-sitemap",
    "masterdata.Warehouse": "fas fa-warehouse",
    "masterdata.ZoneType": "fas fa-layer-group",
    "masterdata.Zone": "fas fa-map-marked-alt",
    "masterdata.LocationType": "fas fa-th",
    "masterdata.Location": "fas fa-map-pin",
    "masterdata.Product": "fas fa-boxes",
    "masterdata.UnitOfMeasure": "fas fa-balance-scale",
},

    # Icons that are used when one is not manually specified
    "default_icon_parents": "fas fa-chevron-circle-right",
    "default_icon_children": "fas fa-circle",

    #################
    # Related Modal #
    #################
    # Use modals instead of popups
    "related_modal_active": False,

    #############
    # UI Tweaks #
    #############
    # Relative paths to custom CSS/JS scripts (must be present in static files)
    "custom_css": None,
    "custom_js": None,  # Désactivé pour l'instant
    # Whether to link font from fonts.googleapis.com (use custom_css to supply font otherwise)
    "use_google_fonts_cdn": True,
    # Whether to show the UI customizer on the sidebar
    "show_ui_builder": False,

    ###############
    # Change view #
    ###############
    # Render out the change view as a single form, or in tabs, current options are
    # - single
    # - horizontal_tabs (default)
    # - vertical_tabs
    # - collapsible
    # - carousel
    "changeform_format": "horizontal_tabs",
    # override change forms on a per modeladmin basis
    "changeform_format_overrides": {"users.UserApp": "collapsible", "auth.group": "vertical_tabs"},
    # Add a language dropdown into the admin
    "language_chooser": True,
}


JAZZMIN_UI_TWEAKS = {
    "navbar_small_text": False,
    "footer_small_text": False,
    "body_small_text": False,
    "brand_small_text": False,
    "brand_colour": "navbar-warning",
    "accent": "accent-navy",
    "navbar": "navbar-warning navbar-light",
    "no_navbar_border": False,
    "navbar_fixed": True,
    "layout_boxed": False,
    "footer_fixed": True,
    "sidebar_fixed": True,
    "sidebar": "sidebar-light-warning",
    "sidebar_nav_small_text": False,
    "sidebar_disable_expand": False,
    "sidebar_nav_child_indent": False,
    "sidebar_nav_compact_style": False,
    "sidebar_nav_legacy_style": False,
    "sidebar_nav_flat_style": False,
    "theme": "journal",
    "dark_mode_theme": None,
    "button_classes": {
        "primary": "btn-outline-primary",
        "secondary": "btn-outline-secondary",
        "info": "btn-outline-info",
        "warning": "btn-warning",
        "danger": "btn-danger",
        "success": "btn-outline-success"
    }
}

# Security settings
# Configuration basée sur l'environnement (production vs développement)
IS_PRODUCTION = config('IS_PRODUCTION', default=False, cast=bool)

# SSL/TLS Security
SECURE_SSL_REDIRECT = config('SECURE_SSL_REDIRECT', default=IS_PRODUCTION, cast=bool)
SESSION_COOKIE_SECURE = config('SESSION_COOKIE_SECURE', default=IS_PRODUCTION, cast=bool)
CSRF_COOKIE_SECURE = config('CSRF_COOKIE_SECURE', default=IS_PRODUCTION, cast=bool)

# HSTS (HTTP Strict Transport Security)
SECURE_HSTS_SECONDS = config('SECURE_HSTS_SECONDS', default=31536000 if IS_PRODUCTION else 0, cast=int)  # 1 an en production
SECURE_HSTS_INCLUDE_SUBDOMAINS = config('SECURE_HSTS_INCLUDE_SUBDOMAINS', default=IS_PRODUCTION, cast=bool)
SECURE_HSTS_PRELOAD = config('SECURE_HSTS_PRELOAD', default=IS_PRODUCTION, cast=bool)

# CSRF Protection
CSRF_TRUSTED_ORIGINS = config('CSRF_TRUSTED_ORIGINS', default='', cast=Csv())

# Additional Security Headers
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_BROWSER_XSS_FILTER = True
X_FRAME_OPTIONS = 'DENY'  # Protection contre clickjacking

# Configuration du proxy SSL (pour Nginx reverse proxy)
# Si SECURE_PROXY_SSL_HEADER est défini dans .env, l'utiliser
# Format attendu dans .env: SECURE_PROXY_SSL_HEADER=('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_PROXY_SSL_HEADER_STR = config('SECURE_PROXY_SSL_HEADER', default=None)
if SECURE_PROXY_SSL_HEADER_STR:
    try:
        # Évaluer la chaîne comme un tuple Python
        SECURE_PROXY_SSL_HEADER = eval(SECURE_PROXY_SSL_HEADER_STR)
    except (SyntaxError, ValueError):
        # Si l'évaluation échoue, utiliser la valeur par défaut
        SECURE_PROXY_SSL_HEADER = None
else:
    SECURE_PROXY_SSL_HEADER = None

# Email configuration

# Logging configuration
# LOGGING = {
#     'version': 1,
#     'disable_existing_loggers': False,
#     'formatters': {
#         'verbose': {
#             'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
#             'style': '{',
#         },
#         'simple': {
#             'format': '{levelname} {asctime} {message}',
#             'style': '{',
#         },
#         'django.server': {
#             'format': '[{server_time}] {message}',
#             'style': '{',
#         },
#     },
#     'handlers': {
#         'console': {
#             'class': 'logging.StreamHandler',
#             'formatter': 'simple',
#         },
#         'file': {
#             'class': 'logging.handlers.RotatingFileHandler',
#             'filename': 'logs/django.log',
#             'maxBytes': 1024 * 1024 * 5,  # 5 MB
#             'backupCount': 5,
#             'formatter': 'verbose',
#         },
#     },
#     'loggers': {
#         'django': {
#             'handlers': ['console', 'file'],
#             'level': 'INFO',
#             'propagate': True,
#         },
#         'django.server': {
#             'handlers': ['console'],
#             'level': 'INFO',
#             'propagate': False,
#             'formatter': 'django.server',
#         },
#     },
# }

# REST Framework settings
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    'DEFAULT_EXCEPTION_HANDLER': 'project.utils.exception_handler.custom_exception_handler',
    # Versioning prêt pour /api/v1/... sans breaking change immédiat
    # (Accept-header ou query param ?version=1). Les URLs existantes restent valides.
    'DEFAULT_VERSIONING_CLASS': 'rest_framework.versioning.AcceptHeaderVersioning',
    'DEFAULT_VERSION': '1.0',
    'ALLOWED_VERSIONS': ['1.0'],
}  

# SimpleJWT settings
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(days=7),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=365),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    'UPDATE_LAST_LOGIN': True,

    'ALGORITHM': 'HS256',
    'SIGNING_KEY': config('DJANGO_SECRET_KEY'),
    'VERIFYING_KEY': None,
    'AUDIENCE': None,
    'ISSUER': None,

    'AUTH_HEADER_TYPES': ('Bearer',),
    'AUTH_HEADER_NAME': 'HTTP_AUTHORIZATION',
    'USER_ID_FIELD': 'id',
    'USER_ID_CLAIM': 'user_id',

    'AUTH_TOKEN_CLASSES': ('rest_framework_simplejwt.tokens.AccessToken',),
    'TOKEN_TYPE_CLAIM': 'token_type',

    'JTI_CLAIM': 'jti',
}

# Swagger settings
SWAGGER_SETTINGS = {
    'SECURITY_DEFINITIONS': {
        'Bearer': {
            'type': 'apiKey',
            'name': 'Authorization',
            'in': 'header',
            'description': 'Utilisez le format: Bearer <token>'
        }
    },
    'USE_SESSION_AUTH': False,
    'JSON_EDITOR': True,
    'SUPPORTED_SUBMIT_METHODS': [
        'get',
        'post',
        'put',
        'delete',
        'patch'
    ],
    'OPERATIONS_SORTER': 'alpha',
    'TAGS_SORTER': 'alpha',
    'DOC_EXPANSION': 'none',
    'DEFAULT_MODEL_RENDERING': 'example',
    'DEEP_LINKING': True,
    'DISPLAY_OPERATION_ID': False,
    'DEFAULT_INFO': 'project.urls.api_info',
    'SCHEME': 'http',
}

# Redoc settings (alternative à Swagger)
REDOC_SETTINGS = {
    'LAZY_RENDERING': False,
    'HIDE_HOSTNAME': False,
    'EXPAND_RESPONSES': '200,201',
    'HIDE_DOWNLOAD_BUTTON': False,
    'JSON_EDITOR': True,
    'REQUIRED_PROPS_FIRST': True,
    'SORT_PROPS_ALPHABETICALLY': True,
    'TAG_SORTING': 'alpha',
    'OPERATION_SORTING': 'alpha',
}