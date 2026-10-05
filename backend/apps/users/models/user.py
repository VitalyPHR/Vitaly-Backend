import uuid
from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from .user_roles import UserRoles
from .user_manager import UserManager, AllUserManager
from common.models import SoftDeleteModel, SoftDeleteManager, AllObjectsManager
from django.utils import timezone


class User(AbstractBaseUser, PermissionsMixin):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(max_length=255)
    role = models.CharField(
        max_length=30, 
        choices=UserRoles.choices, 
        default=UserRoles.USUARIO_PRINCIPAL
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deleted_at = models.DateTimeField(null=True, blank=True, db_index=True)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    # Mantendo o password mapeado para a coluna 'password_hash' do seu SQL original
    password = models.CharField(max_length=255, db_column='password_hash', null=True, blank=True)

    objects = UserManager()
    all_objects = AllUserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []

    def delete(self, using=None, keep_parents=False):
        # Soft delete todos os perfis vinculados (e, consequentemente, tudo que depende deles)
        for profile in self.owned_profiles.all():
            profile.delete()  # chama o delete() do Profile
        self.deleted_at = timezone.now()
        self.save(update_fields=['deleted_at'])

    def restore(self):
        from .profile import Profile

        self.deleted_at = None
        self.save(update_fields=['deleted_at'])
        # Restaura os perfis também? Talvez sim, mas cuidado.
        for profile in Profile.all_objects.filter(owner_user=self, deleted_at__isnull=False):
            profile.restore()

    def hard_delete(self, using=None, keep_parents=False):
        # Remove permanentemente (cuidado!)
        super().delete(using=using, keep_parents=keep_parents)

    class Meta:
        db_table = 'users'
        constraints = [
            models.UniqueConstraint(fields=['email'], condition=models.Q(deleted_at__isnull=True), name='unique_email_active')
        ]
