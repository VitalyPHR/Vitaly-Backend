from django.db import models
from django.utils import timezone


class SoftDeleteManager(models.Manager):
    """Manager padrão que exclui registros deletados (deleted_at IS NOT NULL)."""
    def get_queryset(self):
        return super().get_queryset().filter(deleted_at__isnull=True)


class AllObjectsManager(models.Manager):
    """Manager que retorna TODOS os registros (inclusive deletados)."""
    def get_queryset(self):
        return super().get_queryset()


class SoftDeleteModel(models.Model):
    """
    Modelo abstrato que adiciona campo deleted_at e suporte a soft delete.
    """
    deleted_at = models.DateTimeField(null=True, blank=True, db_index=True)

    # Manager padrão: filtra deleted_at IS NULL
    objects = SoftDeleteManager()
    # Manager para acessar todos (inclusive deletados)
    all_objects = AllObjectsManager()

    class Meta:
        abstract = True

    def delete(self, using=None, keep_parents=False):
        """
        Sobrescreve o método delete para fazer soft delete.
        """
        self.deleted_at = timezone.now()
        self.save(update_fields=['deleted_at'])

    def hard_delete(self, using=None, keep_parents=False):
        """
        Método para deletar permanentemente (se necessário).
        """
        super().delete(using=using, keep_parents=keep_parents)

    def restore(self):
        """Restaura um registro deletado."""
        self.deleted_at = None
        self.save(update_fields=['deleted_at'])