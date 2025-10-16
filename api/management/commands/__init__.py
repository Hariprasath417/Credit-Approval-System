# api/apps.py
from django.apps import AppConfig

class ApiConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'api'

# api/admin.py
from django.contrib import admin
from .models import Customer, Loan

admin.site.register(Customer)
admin.site.register(Loan)