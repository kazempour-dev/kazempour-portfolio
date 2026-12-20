from django.urls import path
from . import views

urlpatterns = [path('', views.admin_set_language, name='admin_set_language')]
