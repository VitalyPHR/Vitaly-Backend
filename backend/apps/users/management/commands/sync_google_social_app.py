from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from allauth.socialaccount.models import SocialApp


class Command(BaseCommand):
    help = "Cadastra ou atualiza o aplicativo Google com as credenciais do ambiente."

    def handle(self, *args, **options):
        # settings.py já lê GOOGLE_CLIENT_ID e GOOGLE_CLIENT_SECRET.
        config = settings.SOCIALACCOUNT_PROVIDERS.get("google", {}).get("APP", {})
        client_id = config.get("client_id")
        secret = config.get("secret")

        if not client_id or not secret:
            raise CommandError(
                "Configure GOOGLE_CLIENT_ID e GOOGLE_CLIENT_SECRET no ambiente."
            )

        # Uma falha desfaz tanto o cadastro quanto a associação ao Site.
        with transaction.atomic():
            site = Site.objects.get_current()
            apps = SocialApp.objects.filter(provider="google")

            # Evita escolher arbitrariamente entre cadastros existentes.
            if apps.count() > 1:
                raise CommandError(
                    "Existe mais de um aplicativo Google. Revise os cadastros no Admin."
                )

            app, created = apps.get_or_create(provider="google")
            app.name = "Google"
            app.client_id = client_id
            app.secret = secret
            app.save()

            # Mantém outros Sites associados e não duplica a associação.
            app.sites.add(site)

        action = "criado" if created else "atualizado"
        self.stdout.write(
            self.style.SUCCESS(f"Aplicativo Google {action} e associado ao Site atual.")
        )
