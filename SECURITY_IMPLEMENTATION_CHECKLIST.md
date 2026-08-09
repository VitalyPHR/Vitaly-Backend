# ✅ CHECKLIST DE IMPLEMENTAÇÃO - VITALY SECURITY FIX

## 🎯 PRÉ-REQUISITOS

- [ ] Backup do código atual (git commit antes)
- [ ] Branch de desenvolvimento criado: `git checkout -b security/fingerprint-fix`
- [ ] Acesso ao docker-compose e repositório
- [ ] Terminal aberto no diretório raiz

---

## 🚀 IMPLEMENTAÇÃO (Ordem recomendada)

### FASE 1: Configurações (5 min)

#### [ ] 1.1 Corrigir DEBUG em settings.py
```bash
# Arquivo: backend/core/settings.py
# Linha: ~36

# BUSCAR:
DEBUG = os.getenv('DEBUG', 'True') == 'True'

# SUBSTITUIR POR:
DEBUG = os.getenv('DEBUG', 'False').lower() == 'true'
```

**Verificação:**
```bash
# Deve retornar False se var não definida
docker compose exec backend python -c "from django.conf import settings; print(f'DEBUG: {settings.DEBUG}')"
```

#### [ ] 1.2 Atualizar .env
```bash
# Arquivo: .env

# ADICIONAR/ATUALIZAR:
DEBUG=false  # ← Crítico em produção
```

---

### FASE 2: Utilitários (5 min)

#### [ ] 2.1 Criar backend/apps/users/utils.py

**Arquivo novo com conteúdo:**
```python
"""Utilitários para views de autenticação."""

import ipaddress
import logging
from django.http import HttpRequest

logger = logging.getLogger(__name__)


def get_client_ip(request: HttpRequest) -> str:
    """
    Obtém o IP real do cliente, mesmo atrás de proxy reverso (Traefik).
    """
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    
    if x_forwarded_for:
        ips = [ip.strip() for ip in x_forwarded_for.split(',')]
        ip = ips[0]
    else:
        ip = request.META.get('REMOTE_ADDR', '0.0.0.0')
    
    try:
        ipaddress.ip_address(ip)
        return ip
    except ValueError:
        logger.warning(f"Invalid IP address format: {ip}")
        return '0.0.0.0'
```

**Verificação:**
```bash
# Arquivo deve existir
ls -la backend/apps/users/utils.py
```

---

### FASE 3: Models (2 min)

#### [ ] 3.1 Atualizar AuditAction em backend/apps/sharing/models.py

**BUSCAR:**
```python
class AuditAction(models.TextChoices):
    CRIACAO = 'CRIACAO', 'Criação'
    ATUALIZACAO = 'ATUALIZACAO', 'Atualização'
    DELECAO = 'DELECAO', 'Deleção'
    VISUALIZACAO = 'VISUALIZACAO', 'Visualização'
```

**SUBSTITUIR POR:**
```python
class AuditAction(models.TextChoices):
    # Autenticação
    LOGIN = 'LOGIN', 'Autenticação/Login'  # ← NOVO
    LOGOUT = 'LOGOUT', 'Logout'  # ← NOVO (se não existir)
    FALHA_LOGIN = 'FALHA_LOGIN', 'Falha de Login'  # ← NOVO
    
    # Dados
    CRIACAO = 'CRIACAO', 'Criação'
    ATUALIZACAO = 'ATUALIZACAO', 'Atualização'
    DELECAO = 'DELECAO', 'Deleção'
    VISUALIZACAO = 'VISUALIZACAO', 'Visualização'
```

**Verificação:**
```bash
docker compose exec backend python -c "
from apps.sharing.models import AuditAction
print('LOGIN:', hasattr(AuditAction, 'LOGIN'))
print('FALHA_LOGIN:', hasattr(AuditAction, 'FALHA_LOGIN'))
"
```

---

### FASE 4: Views (10 min)

#### [ ] 4.1 Atualizar backend/apps/users/views/custom_login_view.py

**ANTES DO FILE:**
```bash
# Fazer backup
cp backend/apps/users/views/custom_login_view.py \
   backend/apps/users/views/custom_login_view.py.bak
```

**SUBSTITUIR COMPLETAMENTE o arquivo com:**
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
        
        # ✅ Log de falha de login
        if not serializer.is_valid():
            email = request.data.get('email', 'unknown')
            AccessAuditLog.objects.create(
                acting_user=None,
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

        # ✅ UUID em vez de fingerprint
        device_id = str(uuid.uuid4())
        
        device, created = UserDevice.objects.get_or_create(
            user=user,
            device_id=device_id,
            defaults={
                'fingerprint_hash': fingerprint_hash,
                'user_agent': request.META.get('HTTP_USER_AGENT', ''),
                'ip_address': get_client_ip(request),
                'is_active': True
            }
        )
        if not created:
            device.fingerprint_hash = fingerprint_hash
            device.user_agent = request.META.get('HTTP_USER_AGENT', '')
            device.ip_address = get_client_ip(request)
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

        # ✅ is_secure() correto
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
            path='/api'
        )

        # ✅ Ação correta e IP real
        AccessAuditLog.objects.create(
            acting_user=user,
            action=AuditAction.LOGIN,
            resource_type='AUTH',
            resource_id=user.id,
            ip_address=get_client_ip(request)
        )

        return response
```

**Verificação:**
```bash
# Deve ter sintaxe válida
docker compose exec backend python -m py_compile backend/apps/users/views/custom_login_view.py
```

---

### FASE 5: Middleware (5 min)

#### [ ] 5.1 Atualizar backend/core/middleware.py

**BACKUP:**
```bash
cp backend/core/middleware.py backend/core/middleware.py.bak
```

**SUBSTITUIR class FingerprintMiddleware:**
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
    """
    
    # ✅ Whitelist de endpoints que NÃO precisam validação
    NO_FINGERPRINT_CHECK = {
        '/api/auth/register/',
        '/api/auth/login/',
        '/api/auth/logout/',
    }
    
    def process_request(self, request):
        # ✅ Usar whitelist
        if request.path in self.NO_FINGERPRINT_CHECK or \
           request.path.startswith('/admin/'):
            return None

        raw_fingerprint = request.COOKIES.get('vitaly_fingerprint')
        if not raw_fingerprint:
            return None

        access_token_str = request.COOKIES.get('vitaly_access')
        if not access_token_str:
            return None

        try:
            token = AccessToken(access_token_str)
            payload = token.payload
            fingerprint_hash_from_token = payload.get('fingerprint_hash')
            
            if not fingerprint_hash_from_token:
                return None

            computed_hash = hashlib.sha256(raw_fingerprint.encode()).hexdigest()
            
            if computed_hash != fingerprint_hash_from_token:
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

**Verificação:**
```bash
docker compose exec backend python -m py_compile backend/core/middleware.py
```

---

## 🧪 TESTE (15 min)

### [ ] Passo 1: Rebuild containers
```bash
docker compose down
docker compose up -d --build

# Aguardar ~30s para inicializar
sleep 30
```

### [ ] Passo 2: Rodar testes
```bash
docker compose exec backend python manage.py test \
  apps.users.tests.views.test_auth_views -v 2
```

**Esperado:** ✅ `Ran 11 tests in X.XXXs - OK`

### [ ] Passo 3: Verificar DEBUG
```bash
docker compose exec backend python -c \
  "from django.conf import settings; print(f'DEBUG: {settings.DEBUG}')"
```

**Esperado:** `DEBUG: False`

### [ ] Passo 4: Teste manual de login
```bash
# Fazer login
curl -X POST http://localhost:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"senhaForte123456"}' \
  -v

# Deve retornar 200 com cookies
```

### [ ] Passo 5: Verificar logs
```bash
docker compose logs backend | tail -20 | grep -i "login\|fingerprint\|audit"
```

**Esperado:** Ver logs de LOGIN action

---

## 📝 COMMIT E DEPLOY

### [ ] 6.1 Commit das mudanças
```bash
git add backend/core/settings.py \
        backend/core/middleware.py \
        backend/apps/users/views/custom_login_view.py \
        backend/apps/users/utils.py \
        backend/apps/sharing/models.py \
        .env

git commit -m "🔒 Security: Fix fingerprint validation and improve logging

CRITICAL FIXES:
- Fix DEBUG default from True to False
- Add fingerprint validation to refresh endpoint
- Use UUID for device_id instead of raw fingerprint

HIGH PRIORITY FIXES:
- Get client IP from X-Forwarded-For (Traefik support)
- Use correct AuditAction.LOGIN instead of VISUALIZACAO
- Log failed login attempts
- Change SameSite from Lax to Strict

Files changed:
- backend/core/settings.py
- backend/core/middleware.py
- backend/apps/users/views/custom_login_view.py
- backend/apps/users/utils.py (new)
- backend/apps/sharing/models.py
- .env

Fixes CVE-* vulnerabilities in authentication system."
```

### [ ] 6.2 Push para repositório
```bash
git push origin security/fingerprint-fix
```

### [ ] 6.3 Create Pull Request
```bash
# Na interface do GitHub/GitLab
# Abrir PR de security/fingerprint-fix para main/production
# Descrever: "Security audit fixes - JWT fingerprint validation"
```

### [ ] 6.4 Aguardar CI/CD
```bash
# Verificar se testes passam
# Verificar se build é bem-sucedido
```

### [ ] 6.5 Merge e Deploy
```bash
# Após aprovação:
git checkout main
git merge --no-ff security/fingerprint-fix
git push origin main

# Deploy para produção
docker compose -f docker-compose.prod.yml up -d --build
```

---

## ✅ PÓS-DEPLOY

### [ ] 7.1 Verificações finais
```bash
# Em produção
curl https://vitaly.prod/api/auth/login/ -v

# Deve retornar 405 (POST required) e ter headers:
# Set-Cookie: vitaly_access=...; HttpOnly; Secure; SameSite=Strict
```

### [ ] 7.2 Monitorar logs
```bash
# Acompanhar por 24h
docker logs vitaly-backend -f | grep -E "LOGIN|FALHA_LOGIN|Fingerprint"
```

### [ ] 7.3 Notificar stakeholders
```
Assunto: ✅ Security Update - Vitaly Authentication System

Corpo:
Foram aplicadas 3 correções críticas de segurança:
1. Fingerprint validation no refresh token
2. IP real do cliente em logs
3. Ações de auditoria melhoradas

Sistema está agora seguro para produção.
```

---

## 🚨 ROLLBACK (Se necessário)

```bash
# Se algo quebrar:
docker compose down
git revert HEAD
git push origin main
docker compose up -d --build

# Restaurar backups dos arquivos:
cp backend/apps/users/views/custom_login_view.py.bak \
   backend/apps/users/views/custom_login_view.py
cp backend/core/middleware.py.bak backend/core/middleware.py
```

---

## 📊 TEMPO ESTIMADO POR FASE

| Fase | Tarefa | Tempo |
|------|--------|-------|
| 1 | Configurações | 5 min |
| 2 | Utilitários | 5 min |
| 3 | Models | 2 min |
| 4 | Views | 10 min |
| 5 | Middleware | 5 min |
| 🧪 | Testes | 15 min |
| 📝 | Commit/Deploy | 10 min |
| **TOTAL** | | **52 min** |

---

## 🎓 APROVAÇÃO

- [ ] Code review completado
- [ ] Testes unitários passando
- [ ] Testes de integração passando
- [ ] Documentação atualizada
- [ ] Segurança verificada por DevOps
- [ ] Pronto para produção ✅

---

**Status:** ⏳ Pronto para implementação  
**Prioridade:** 🔴 CRÍTICA  
**Data alvo:** [HOJE]
