from django.core.exceptions import MultipleObjectsReturned

from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from allauth.socialaccount.models import SocialApp


class VitalySocialAccountAdapter(DefaultSocialAccountAdapter):
    """Prefer complete Google environment credentials over database apps."""

    def get_app(self, request, provider, client_id=None):
        if provider != 'google':
            return super().get_app(request, provider, client_id=client_id)

        apps = self.list_apps(request, provider=provider, client_id=client_id)
        configured_apps = [
            app for app in apps
            if app.client_id and app.secret and not app.settings.get('hidden')
        ]
        environment_apps = [app for app in configured_apps if app.pk is None]
        candidates = environment_apps or configured_apps
        if len(candidates) > 1:
            raise MultipleObjectsReturned
        if not candidates:
            raise SocialApp.DoesNotExist()
        return candidates[0]
