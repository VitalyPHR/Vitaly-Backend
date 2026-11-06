from io import StringIO

from allauth.socialaccount.models import SocialApp
from django.contrib.sites.models import Site
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings


@override_settings(
    SOCIALACCOUNT_PROVIDERS={
        "google": {"APP": {"client_id": "synthetic-client", "secret": "synthetic-secret"}}
    }
)
class SyncGoogleSocialAppTests(TestCase):
    def run_command(self):
        output = StringIO()
        call_command("sync_google_social_app", stdout=output)
        return output.getvalue()

    def test_creates_app_and_repeat_keeps_same_record(self):
        self.assertIn("criado", self.run_command())
        app = SocialApp.objects.get(provider="google")
        self.assertEqual(app.name, "Google")
        self.assertEqual(app.client_id, "synthetic-client")
        self.assertEqual(app.secret, "synthetic-secret")
        self.assertTrue(app.sites.filter(pk=Site.objects.get_current().pk).exists())

        self.assertIn("atualizado", self.run_command())
        self.assertEqual(SocialApp.objects.get(provider="google").pk, app.pk)
        self.assertEqual(app.sites.count(), 1)

    def test_updates_credentials_and_preserves_other_sites_and_providers(self):
        other_site = Site.objects.create(domain="other.example.com", name="Other")
        app = SocialApp.objects.create(
            provider="google", name="Old", client_id="old-client", secret="old-secret"
        )
        app.sites.add(other_site)
        facebook = SocialApp.objects.create(provider="facebook", name="Facebook")

        self.run_command()

        app.refresh_from_db()
        self.assertEqual(app.client_id, "synthetic-client")
        self.assertEqual(app.secret, "synthetic-secret")
        self.assertTrue(app.sites.filter(pk=other_site.pk).exists())
        self.assertTrue(app.sites.filter(pk=Site.objects.get_current().pk).exists())
        self.assertTrue(SocialApp.objects.filter(pk=facebook.pk).exists())

    def test_missing_credentials_do_not_create_or_update_app(self):
        for config in ({}, {"client_id": "synthetic-client"}, {"secret": "synthetic-secret"}):
            with self.subTest(config=config), override_settings(
                SOCIALACCOUNT_PROVIDERS={"google": {"APP": config}}
            ):
                with self.assertRaisesMessage(CommandError, "Configure GOOGLE_CLIENT_ID"):
                    self.run_command()
                self.assertFalse(SocialApp.objects.exists())

    def test_duplicate_apps_are_rejected_without_changes(self):
        for name in ("First", "Second"):
            SocialApp.objects.create(provider="google", name=name, secret="old-secret")

        with self.assertRaisesMessage(CommandError, "Existe mais de um aplicativo Google"):
            self.run_command()

        self.assertEqual(SocialApp.objects.filter(secret="old-secret").count(), 2)
