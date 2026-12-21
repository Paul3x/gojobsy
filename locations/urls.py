from django.urls import path
from .views import add_address

app_name = "locations"
urlpatterns = [
    path('address/add/', add_address, name='add_address'),
]