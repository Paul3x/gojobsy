"""Defines URL patterns for accounts."""

from django.contrib.auth.views import LoginView
from django.urls import path, include

from django.conf import settings
from django.conf.urls.static import static


from . import views
from .forms import ThrottledAuthenticationForm

app_name = 'accounts'
urlpatterns = [
    # Log in with a limit on failed attempts (listed first, so it replaces the default login URL).
    path('login/', LoginView.as_view(authentication_form=ThrottledAuthenticationForm), name='login'),
    #Include default  auth urls.
    path('', include('django.contrib.auth.urls')),
    # Registration page.
    path('register/', views.register, name='register'),
    # Page that shows profile information.
    path('profile/<str:profile_name>/', views.profile, name='profile'),
    path('profile/<str:profile_name>/reviews', views.user_reviews, name='reviews'),
    # Page that creates profile information.
    path('new_profile/', views.new_profile, name='new_profile'),
    # Page that edits profile information.
    path('edit_profile/', views.edit_profile, name='edit_profile'),
    # Page that edits address book.
    path('address_book/', views.address_book, name='address_book'),
    path('address_book/set_primary/<int:address_id>/', views.set_primary_address, name='set_primary_address'),
    path('address_book/delete_address/<int:address_id>/', views.delete_address, name='delete_address'),
    # email verification 
    path('verify/<str:uidb64>/<str:token>/', views.verify_email, name='verify_email'),
    path('verify/send/', views.send_verification_email, name='send_verification_email'),
    path('profile/<str:profile_name>/review', views.edit_review, name='edit_review'),
    path('vote_helpful/<int:review_id>/', views.vote_helpful, name='vote_helpful'),
    path('unsubscribe/<str:token>/', views.unsubscribe, name='unsubscribe'),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
