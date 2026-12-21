from django.urls import path, include

from django.conf import settings
from django.conf.urls.static import static

from . import views

app_name = 'chat'
urlpatterns = [
    # Page that shows all chats.
    path('messages/', views.conversations, name='conversations'),
    # Detail page for a single chat.
    path('messages/<int:conversation_id>/', views.conversation, name='conversation'),
    # Detail page for a single chat.
    path('messages/<str:username>/', views.message_user, name='message_user'),
]


