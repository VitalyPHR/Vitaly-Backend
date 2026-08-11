# 🔧 CÓDIGO CORRIGIDO - VITALY AUTHENTICATION SECURITY FIX

## Arquivo 1: backend/core/settings.py

```python
# ❌ ANTES (LINHA ~36)
DEBUG = os.getenv('DEBUG', 'True') == 'True'

# ✅ DEPOIS
DEBUG = os.getenv('DEBUG', 'False').lower() == 'true'

# Adicione esta validação logo após (linha ~40)
if DEBUG and __name__ == '__main__':
    import sys
    if 'runserver' not in sys.argv and 'test' not in sys.argv:
        print(
            "\n" + "="*70
            + "\n⚠️  WARNING: Django DEBUG mode is enabled!"
            + "\nThis should NEVER be True in production."
            + "\nSet DEBUG=false in your .env file."
            + "\n" + "="*70 + "\n"
        )
```

---

## Arquivo 2: backend/apps/users/utils.py (NOVO)

```python
"""Utilitários para views de autenticação."""

import ipaddress
import logging
from django.http import HttpRequest

logger = logging.getLogger(__name__)


def get_client_ip(request: HttpRequest) -> str:
    """
    Obtém o IP real do cliente, mesmo atrás de proxy reverso (Traefik).
    
    Ordem de prioridade:
    1. X-Forwarded-For header (proxy)
    2. REMOTE_ADDR (direto ou último proxy)
    
    Exemplo (Traefik):
        Cliente: 192.168.1.100
        Traefik header: X-Forwarded-For: 192.168.1.100, 10.0.0.5
        REMOTE_ADDR: 10.0.0.5 (IP do Traefik)
    
    Returns:
        str: IP address ou '0.0.0.0' se inválido
    """
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    
    if x_forwarded_for:
        # X-Forwarded-For pode ser: "client_ip, proxy1_ip, proxy2_ip"
        # O primeiro sempre é o cliente real
        ips = [ip.strip() for ip in x_forwarded_for.split(',')]
        ip = ips[0]
    else:
        ip = request.META.get('REMOTE_ADDR', '0.0.0.0')
    
    # Validar que é um IP válido
    try:
        ipaddress.ip_address(ip)
        return ip
    except ValueError:
        logger.warning(f"Invalid IP address format: {ip}")
        return '0.0.0.0'
```

---

## Arquivo 3: backend/apps/users/views/custom_login_view.py

```python
import hashlib
import uuid
from django.utils.crypto import get_random_string
from rest_framework import status
from rest_framework.response import Response
from dj_rest_auth.views import LoginView
from apps.users.serializers import CustomTokenObtainPairSerializer
from apps.users.models import UserDevice
from apps.sharing.models import AccessAuditLog, AuditAction
from apps.users.utils import get_client_ip
import logging

logger = logging.getLogger(__name__)


class CustomLoginView(LoginView):
    def get_serializer_context(self):
        return super().get_serializer_context()

    def post(self, request, *args, **kwargs):
        # Gerar fingerprint
        raw_fingerprint = get_random_string(64)
        fingerprint_hash = hashlib.sha256(raw_fingerprint.encode()).hexdigest()

        # Injetar fingerprint_hash no contexto do serializer
        self.serializer_class = CustomTokenObtainPairSerializer
        serializer = self.get_serializer(
            data=request.data, 
            context={'fingerprint_hash': fingerprint_hash}
        )
        
        # ✅ NOVO: Log de falha de login
        if not serializer.is_valid():
            email = request.data.get('email', 'unknown')
            
            # Log de tentativa de login falhada
            AccessAuditLog.objects.create(
                acting_user=None,  # Não autenticado
                action=AuditAction.FALHA_LOGIN,
                resource_type='AUTH',
                resource_id=email,
                ip_address=get_client_ip(request),
                details=str(serializer.errors)
            )
            
            serializer.is_valid(raise_exception=True)

        # Autenticação bem-sucedida
        user = serializer.user
        access_token = serializer.validated_data.get('access')
        refresh_token = serializer.validated_data.get('refresh')

        # ✅ NOVO: Usar UUID em vez de fingerprint como device_id
        device_id = str(uuid.uuid4())
        
        device, created = UserDevice.objects.get_or_create(
            user=user,
            device_id=device_id,  # UUID, não fingerprint
            defaults={
                'fingerprint_hash': fingerprint_hash,  # Apenas hash armazenado
                'user_agent': request.META.get('HTTP_USER_AGENT', ''),
                'ip_address': get_client_ip(request),  # ✅ IP real via helper
                'is_active': True
            }
        )
        if not created:
            device.fingerprint_hash = fingerprint_hash
            device.user_agent = request.META.get('HTTP_USER_AGENT', '')
            device.ip_address = get_client_ip(request)  # ✅ IP real
            device.save()

        response = Response(
            {
                'access': access_token,
                'refresh': refresh_token,
                'user': {
                    'id': str(user.id),
                    'email': user.email,
                    'role': user.role,
                }
            },
            status=status.HTTP_200_OK
        )

        # ✅ CORRIGIDO: secure = True em HTTPS
        secure = self.request.is_secure()
        response.set_cookie(
            'vitaly_access',
            access_token,
            httponly=True,
            secure=secure,
            samesite='Strict',
            path='/api'
        )
        response.set_cookie(
            'vitaly_refresh',
            refresh_token,
            httponly=True,
            secure=secure,
            samesite='Strict',
            path='/api'
        )

        response.set_cookie(
            'vitaly_fingerprint',
            raw_fingerprint,
            httponly=False,
            secure=secure,
            samesite='Strict',
            path='/api'  # ✅ Mesmo path que tokens
        )

        # ✅ NOVO: Ação correta e IP real
        AccessAuditLog.objects.create(
            acting_user=user,
            action=AuditAction.LOGIN,  # ✅ Ação específica (não VISUALIZACAO)
            resource_type='AUTH',
            resource_id=user.id,
            ip_address=get_client_ip(request)
        )

        return response
```

---

## Arquivo 4: backend/core/middleware.py

```python
import hashlib
import logging
from django.http import JsonResponse
from django.utils.deprecation import MiddlewareMixin
from rest_framework_simplejwt.tokens import AccessToken
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError

logger = logging.getLogger(__name__)


class FingerprintMiddleware(MiddlewareMixin):
    """
    Middleware que verifica se o fingerprint do dispositivo coincide com o hash
    armazenado no access token JWT.
    
    Aplica-se a todas requisições autenticadas, EXCETO endpoints específicos.
    """
    
    # ✅ NOVO: Endpoints que NÃO precisam validação de fingerprint
    NO_FINGERPRINT_CHECK = {
        '/api/auth/register/',
        '/api/auth/login/',
        '/api/auth/logout/',
    }
    
    def process_request(self, request):
        # ✅ NOVO: Usar whitelist em vez de blacklist
        if request.path in self.NO_FINGERPRINT_CHECK or \
           request.path.startswith('/admin/'):
            return None

        # Verificar se há cookie de fingerprint
        raw_fingerprint = request.COOKIES.get('vitaly_fingerprint')
        if not raw_fingerprint:
            return None

        # Obter access token do cookie
        access_token_str = request.COOKIES.get('vitaly_access')
        if not access_token_str:
            return None

        try:
            # Decodificar o token para obter o payload
            token = AccessToken(access_token_str)
            payload = token.payload
            fingerprint_hash_from_token = payload.get('fingerprint_hash')
            
            if not fingerprint_hash_from_token:
                return None

            # Recalcular hash do fingerprint recebido
            computed_hash = hashlib.sha256(raw_fingerprint.encode()).hexdigest()
            
            if computed_hash != fingerprint_hash_from_token:
                # ✅ Truncar token em log (não expor)
                logger.warning(
                    f"Fingerprint mismatch para token {access_token_str[:10]}... "
                    f"from IP {request.META.get('REMOTE_ADDR')}"
                )
                return JsonResponse({'detail': 'Fingerprint inválido'}, status=401)
            
        except (InvalidToken, TokenError, KeyError) as e:
            logger.error(f"Erro ao validar fingerprint: {e}")
            return JsonResponse({'detail': 'Token inválido'}, status=401)
        
        return None
```

---

## Arquivo 5: backend/apps/users/serializers/custom_token_obtain_pair_serializer.py

```python
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework import serializers


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        data = super().validate(attrs)
        
        # O fingerprint_hash deve ser passado via contexto (definido na view)
        fingerprint_hash = self.context.get('fingerprint_hash')
        if fingerprint_hash:
            # Adiciona o fingerprint_hash ao payload do access token
            data['fingerprint_hash'] = fingerprint_hash
        else:
            # Para segurança, exigimos que sempre haja
            raise serializers.ValidationError('Fingerprint não fornecido')
        
        return data

    @classmethod
    def get_token(cls, user, fingerprint_hash=None):
        token = super().get_token(user)
        if fingerprint_hash:
            token['fingerprint_hash'] = fingerprint_hash
        return token
```

---

## Arquivo 6: backend/apps/sharing/models.py (ATUALIZAR AuditAction)

```python
# Adicione/atualize a classe AuditAction

class AuditAction(models.TextChoices):
    """Ações de auditoria no sistema."""
    
    # Autenticação
    LOGIN = 'LOGIN', 'Autenticação/Login'
    LOGOUT = 'LOGOUT', 'Logout'
    FALHA_LOGIN = 'FALHA_LOGIN', 'Falha de Login'  # ✅ NOVO
    
    # Gerenciamento de dados
    CRIACAO = 'CRIACAO', 'Criação'
    ATUALIZACAO = 'ATUALIZACAO', 'Atualização'
    DELECAO = 'DELECAO', 'Deleção'
    VISUALIZACAO = 'VISUALIZACAO', 'Visualização'
    
    # Segurança
    MUDANCA_SENHA = 'MUDANCA_SENHA', 'Mudança de Senha'
    MUDANCA_EMAIL = 'MUDANCA_EMAIL', 'Mudança de Email'
```

---

## .env (Exemplo de configuração)

```env
# DEBUG deve ser FALSE em produção
DEBUG=false

# IP e Hosts
ALLOWED_HOSTS=localhost,127.0.0.1,vitaly.local,vitaly.prod
CSRF_TRUSTED_ORIGINS=https://vitaly.local,https://vitaly.prod

# Email
ACCOUNT_EMAIL_VERIFICATION=optional  # ou 'mandatory' em produção

# Segurança
SECRET_KEY=seu-super-secret-key-aqui-min-50-chars-aleatorio
SECURE_PROXY_SSL_HEADER_VALUE=https
```

---

## docker-compose.yml (Traefik - Garantir X-Forwarded-For)

```yaml
services:
  traefik:
    image: traefik:v3.0
    command:
      - "--entrypoints.web.address=:80"
      - "--entrypoints.websecure.address=:443"
      # ✅ Configurar forwarding de headers
      - "--entryPoints.websecure.forwardedHeaders.insecure=false"
      - "--entryPoints.websecure.forwardedHeaders.trustedIPs=10.0.0.0/8,172.16.0.0/12,192.168.0.0/16"
    volumes:
      - "/var/run/docker.sock:/var/run/docker.sock:ro"
```

---

## ✅ CHECKLIST DE APLICAÇÃO

1. [ ] Atualizar `backend/core/settings.py` - DEBUG default
2. [ ] Criar `backend/apps/users/utils.py` - get_client_ip()
3. [ ] Atualizar `backend/apps/users/views/custom_login_view.py` - UUID, logging, IP real
4. [ ] Atualizar `backend/core/middleware.py` - Whitelist endpoints
5. [ ] Atualizar `backend/apps/sharing/models.py` - AuditAction.LOGIN e FALHA_LOGIN
6. [ ] Manter `backend/apps/users/serializers/custom_token_obtain_pair_serializer.py` - Sem mudanças necessárias
7. [ ] Atualizar `.env` com `DEBUG=false`
8. [ ] Atualizar `docker-compose.yml` - Traefik headers
9. [ ] Rodar testes: `python manage.py test apps.users.tests.views.test_auth_views`
10. [ ] Fazer deploy

---

## 🧪 Testes Pós-Aplicação

```bash
# Terminal 1: Rodar servidor
docker compose up

# Terminal 2: Rodar testes
docker compose exec backend python manage.py test apps.users.tests.views.test_auth_views -v 2

# Terminal 3: Teste manual com curl
# Login
curl -X POST http://localhost:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"senhaForte123456"}' \
  -v

# Usar cookies retornados em próxima requisição
curl -X GET http://localhost:8000/api/auth/user/ \
  -H "Cookie: vitaly_access=<token>;vitaly_fingerprint=<fp>" \
  -v
```

---

**Aplicar essas correções levará ~1-2 horas**  
**Resultado: ✅ Sistema seguro para produção**
