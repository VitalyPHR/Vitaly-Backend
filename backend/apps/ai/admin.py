from django.contrib import admin

from .models import AiAssistantChat, AiOcrResult


class SuperuserReadOnlyAdmin(admin.ModelAdmin):
    """Consulta administrativa; alteracoes passam pelos services."""

    actions = None

    def has_module_permission(self, request):
        return request.user.is_active and request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_active and request.user.is_superuser

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AiAssistantChat)
class AiAssistantChatAdmin(SuperuserReadOnlyAdmin):
    list_display = ('id', 'profile', 'session_title', 'created_at', 'updated_at')
    ordering = ('-updated_at',)
    list_select_related = ('profile',)


@admin.register(AiOcrResult)
class AiOcrResultAdmin(SuperuserReadOnlyAdmin):
    list_display = ('id', 'document', 'status', 'processed_at', 'reviewed_at')
    list_filter = ('status',)
    ordering = ('-processed_at',)
    list_select_related = ('document',)
