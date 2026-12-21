"""Defines URL patterns for gojobsy."""

from django.urls import path

from django.conf import settings
from django.conf.urls.static import static

from . import views

app_name = 'gojobsy'
urlpatterns = [
    # Home page
    path('', views.index, name='index'),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)