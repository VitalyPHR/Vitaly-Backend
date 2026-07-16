import uuid
from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin

class UserRoles(models.TextChoices):
    USUARIO_PRINCIPAL = 'USUARIO_PRINCIPAL', 'Usuário Principal'
    ADMIN = 'ADMIN', 'Administrador'

class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('O email é obrigatório.')
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        if password:
            user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('role', UserRoles.ADMIN)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_staff', True)
        return self.create_user(email, password, **extra_fields)

class User(AbstractBaseUser, PermissionsMixin):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True, max_length=255)
    role = models.CharField(
        max_length=30, 
        choices=UserRoles.choices, 
        default=UserRoles.USUARIO_PRINCIPAL
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    # Mantendo o password mapeado para a coluna 'password_hash' do seu SQL original
    password = models.CharField(max_length=255, db_column='password_hash', null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []

    class Meta:
        db_table = 'users'

# --- Consent Records (LGPD) ---
# Esse você mantém aqui, pois é uma regra de negócio muito específica do seu app (consent_records)

class ConsentType(models.TextChoices):
    TERMOS_DE_USO = 'TERMOS_DE_USO', 'Termos de Uso'
    DADOS_SENSIVEIS_SAUDE = 'DADOS_SENSIVEIS_SAUDE', 'Dados Sensíveis Saúde'
    COMUNICACAO_MARKETING = 'COMUNICACAO_MARKETING', 'Comunicação Marketing'

class ConsentRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, db_column='user_id', related_name='consent_records')
    consent_type = models.CharField(max_length=50, choices=ConsentType.choices)
    terms_version = models.CharField(max_length=50)
    granted_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    ip_address = models.CharField(max_length=45, null=True, blank=True)

    class Meta:
        db_table = 'consent_records'