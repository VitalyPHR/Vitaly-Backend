from django.core.exceptions import MultipleObjectsReturned

from allauth.socialaccount.adapter import DefaultSocialAccountAdapter, get_adapter
from allauth.socialaccount.models import SocialApp
from allauth.socialaccount.providers.google.views import GoogleOAuth2Adapter
from allauth.socialaccount.providers.oauth2.client import OAuth2Error


class GoogleUnavailable(Exception):
    pass


def google_identity_data(response):
    if response.status_code == 429 or response.status_code >= 500:
        raise GoogleUnavailable
    if not response.ok:
        raise OAuth2Error('Google rejected the credential')

    try:
        data = response.json()
    except ValueError as error:
        raise GoogleUnavailable from error
    if not isinstance(data, dict):
        raise GoogleUnavailable
    return data


class VitalyGoogleOAuth2Adapter(GoogleOAuth2Adapter):
    def _fetch_user_info(self, access_token):
        response = get_adapter().get_requests_session().get(
            self.identity_url,
            headers={'Authorization': f'Bearer {access_token}'},
            timeout=5,
        )
        return google_identity_data(response)


def validate_google_access_token(adapter, token, client_id, subject):
    response = adapter.get_requests_session().get(
        'https://www.googleapis.com/oauth2/v2/tokeninfo',
        params={'access_token': token},
        timeout=5,
    )
    info = google_identity_data(response)
    expiry = info.get('expires_in')
    if (
        info.get('audience') != client_id
        or info.get('issued_to') != client_id
        or info.get('user_id') != subject
        or type(expiry) is not int
        or expiry <= 0
    ):
        raise OAuth2Error('Invalid Google access token claims')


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
