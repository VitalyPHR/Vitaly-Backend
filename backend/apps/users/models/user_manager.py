from django.contrib.auth.base_user import BaseUserManager


class UserManager(BaseUserManager):
    def get_queryset(self):
        # Filtra apenas usuários não deletados (deleted_at IS NULL)
        return super().get_queryset().filter(deleted_at__isnull=True)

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
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)
        extra_fields.setdefault('role', "ADMIN")

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superusuário deve ter is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superusuário deve ter is_superuser=True.')
        if extra_fields.get('is_active') is not True:
            raise ValueError('Superusuário deve ter is_active=True.')
        if extra_fields.get('role') != "ADMIN":
            raise ValueError("Superusuário deve ter role Administrador")

        return self.create_user(email, password, **extra_fields)

    def get_by_natural_key(self, email):
        # Usa self.get() que já aplica o filtro do get_queryset
        return self.get(email=email)


class AllUserManager(BaseUserManager):
    def get_queryset(self):
        # Retorna todos os usuários, inclusive deletados
        return super().get_queryset()