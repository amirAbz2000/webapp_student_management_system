"""
WSGI config for project.
"""

import os

from django.core.wsgi import get_wsgi_application

# اگر پوشه پروژه‌ات metadars است:
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.product')

# نکته: اگر تنظیماتت چند تکه است (مثلاً config.settings.development)
# نام ماژول بالا را دقیقاً متناسب با آن قرار بده.

application = get_wsgi_application()
