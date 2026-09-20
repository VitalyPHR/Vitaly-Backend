from django.core.cache import cache

# TTLs (em segundos)
EMERGENCY_PUBLIC_TTL = 60 * 15      # 15 minutos
EMERGENCY_PROFILE_TTL = 60 * 15     # 15 minutos
EMERGENCY_TOKEN_TTL = 60 * 60       # 1 hora

# Prefixo para versionamento
CACHE_VERSION = 'v1'

def _key(*parts):
    return f"emergency:{CACHE_VERSION}:" + ":".join(str(p) for p in parts)


# Chaves

def key_public_profile(public_token: str) -> str:
    return _key('public', public_token)

def key_profile(profile_id) -> str:
    return _key('profile', profile_id)

def key_token(profile_id) -> str:
    return _key('token', profile_id)


# Invalidação

def invalidate_profile_cache(profile_id, public_token=None):
    """
    Invalida todo o cache relacionado a um perfil.
    Use sempre que o EmergencyProfile ou contatos forem alterados.
    """
    keys = [key_profile(profile_id), key_token(profile_id)]
    if public_token:
        keys.append(key_public_profile(public_token))
    cache.delete_many(keys)

def invalidate_public_cache(public_token: str):
    """Invalida apenas o cache público (QR Code)."""
    if public_token:
        cache.delete(key_public_profile(public_token))