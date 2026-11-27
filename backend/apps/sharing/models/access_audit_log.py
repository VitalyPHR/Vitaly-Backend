import uuid
from django.db import models
from django.conf import settings


class AuditAction(models.TextChoices):
    VISUALIZACAO = 'VISUALIZACAO', 'Visualização'
    CRIACAO = 'CRIACAO', 'Criação'
    ACEITO = 'ACEITO', 'Aceito'
    EDICAO = 'EDICAO', 'Edição'
    EXCLUSAO = 'EXCLUSAO', 'Exclusão'
    REMOCAO = 'REMOCAO', 'Remoção'
    COMPARTILHAMENTO = 'COMPARTILHAMENTO', 'Compartilhamento'
    VINCULAR_USUARIO = 'VINCULAR_USUARIO', 'Vincular Usuário'
    LOGIN = 'LOGIN', 'Login'          # Adicione se quiser
    LOGOUT = 'LOGOUT', 'Logout'       # Adicione se quiser
    PASSWORD_RESET = 'PASSWORD_RESET', 'Password Reset'
    PASSWORD_RESET_CONFIRM = 'PASSWORD_RESET_CONFIRM', 'Password Reset Confirm'
    PASSWORD_CHANGE = 'PASSWORD_CHANGE', 'Password Change'
    REGISTRO = 'REGISTRO', 'Registro'
    CONFIRM_DOSE = 'CONFIRM_DOSE', 'Confirmação de Dose'
    CONSULTA_INTERACAO_EXTERNA = 'CONSULTA_INTERACAO_EXTERNA', 'Consulta de Interação Externa'

class AccessAuditLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    acting_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, db_column='acting_user_id', related_name='audit_actions')
    profile = models.ForeignKey('users.Profile', on_delete=models.SET_NULL, null=True, blank=True, db_column='profile_id', related_name='audit_logs')
    action = models.CharField(max_length=50, choices=AuditAction.choices)
    resource_type = models.CharField(max_length=100)
    resource_id = models.UUIDField(null=True, blank=True)
    ip_address = models.CharField(max_length=45, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'access_audit_log'
        indexes = [
            models.Index(fields=['profile'], name='idx_audit_profile'),
            models.Index(fields=['created_at'], name='idx_audit_created_at'),
        ]