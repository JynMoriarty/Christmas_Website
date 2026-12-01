"""
WSGI config for config project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/6.1/howto/deployment/wsgi/
"""

import os

from django.conf import settings
from django.core.wsgi import get_wsgi_application

from .storage import require_persistent_storage

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

if settings.PRODUCTION:
    require_persistent_storage(settings.DATA_DIR)

application = get_wsgi_application()
