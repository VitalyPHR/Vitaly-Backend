from django.db import models


class UserRoles(models.TextChoices):
    USUARIO_PRINCIPAL = "USUARIO_PRINCIPAL", "Usuário Principal"
    ADMIN = "ADMIN", "Administrador"
