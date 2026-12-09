from django.contrib import admin
from core.models import ContactMessage, SiteConfiguration

admin.site.register(SiteConfiguration)
admin.site.register(ContactMessage)
