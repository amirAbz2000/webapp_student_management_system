"""
ASGI config for the project.

It exposes the ASGI callable as a module-level variable named ``application``.
"""

import os

from django.core.asgi import get_asgi_application

# تنظیم ماژول تنظیمات متناسب با محیط Dev
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev')

# لود کردن اپلیکیشن ASGI استاندارد جنگو (پشتیبانی از HTTP)
django_asgi_app = get_asgi_application()

# اگر در آینده خواستی برای WebSockets از django-channels استفاده کنی،
# روتینگ‌ها را اینجا داخل ProtocolTypeRouter قرار می‌دهی:
application = django_asgi_app
