from django.urls import path
from .views.ai_assistant_chat_view import ChatView, ChatHistoryView, ConsentView

urlpatterns = [
    path('profiles/<uuid:profile_id>/consent/', ConsentView.as_view(), name='ai-consent'),
    path('profiles/<uuid:profile_id>/chat/', ChatView.as_view(), name='ai-chat'),
    path('profiles/<uuid:profile_id>/chats/<uuid:chat_id>/', ChatHistoryView.as_view(), name='ai-chat-history'),
]
