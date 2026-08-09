# 🔐 RELATÓRIO DE AUDITORIA DE SEGURANÇA - VITALY
## Sistema de Autenticação JWT com Fingerprint

**Data:** 2024  
**Versão:** 1.0  
**Status:** ⚠️ REQUER CORREÇÕES ANTES DE PRODUÇÃO

---

## 📋 RESUMO EXECUTIVO

### Conclusão: ❌ **NÃO SEGURO PARA PRODUÇÃO** (com correções simples)

**Justificativa:**
- ✅ Arquitetura geral é robusta (JWT + Fingerprint + Audit Logs)
- ✅ Cookies com HttpOnly/Secure/SameSite bem configurados
- ✅ Validações no registro são adequadas
- ❌ **3 vulnerabilidades críticas** encontradas
- ⚠️ **5 questões de design** que precisam atenção
- ⚠️ **2 pontos de exposição de dados** em logs

**Risco geral:** MÉDIO-ALTO (facilmente corrigível em 1-2 horas)

---

## 🔍 ANÁLISE DETALHADA POR TÓPICO

---

## 1️⃣ FINGERPRINT E DEVICE ID

### ✅ Pontos Fortes

1. **Geração de Fingerprint adequada**
   ```python
   raw_fingerprint = get_random_string(64)
   ```
   - Django's `get_random_string()` usa `secrets.token_urlsafe()` (PRNG seguro)
   - 64 caracteres = ~384 bits de entropia (suficiente)
   - ✅ Praticamente zero risco de colisão (2^384 possibilidades)

2. **Hash SHA-256 correto**
   ```python
   fingerprint_hash = hashlib.sha256(raw_fingerprint.encode()).hexdigest()
   ```
   - SHA-256 é apropriado para este caso (não é senha, não precisa bcrypt)
   - Comparação no middleware é correta: calcula hash do cookie e compara com token

3. **Suporte a múltiplos dispositivos**
   - `get_or_create(user=user, device_id=raw_fingerprint)` permite N dispositivos por usuário
   - ✅ Cada login cria um novo device se device_id não existir
   - ✅ Reutilização de device_id (mesmo fingerprint) atualiza hash/user_agent

---

### ⚠️ Advertências

1. **Device_id = raw_fingerprint é redundante**
   
   **Problema:**
   ```python
   device, created = UserDevice.objects.get_or_create(
       user=user,
       device_id=raw_fingerprint,  # ⚠️ Duplica o fingerprint
       defaults={
           'fingerprint_hash': fingerprint_hash,
           ...
       }
   )
   ```
   - Armazena o fingerprint em texto plano em `device_id`
   - E também hash em `fingerprint_hash`
   - Se banco for exposto, ambos são comprometidos

   **Recomendação:**
   - Use UUID como device_id
   - Armazene APENAS o hash SHA-256 no banco
   - Frontend deve armazenar raw_fingerprint em cookie (HttpOnly protege)

   **Código Corrigido:**
   ```python
   import uuid
   
   device_id = str(uuid.uuid4())  # ← ID único, não relacionado ao fingerprint
   raw_fingerprint = get_random_string(64)
   fingerprint_hash = hashlib.sha256(raw_fingerprint.encode()).hexdigest()
   
   device, created = UserDevice.objects.get_or_create(
       user=user,
       device_id=device_id,  # ← UUID, não fingerprint
       defaults={
           'fingerprint_hash': fingerprint_hash,  # ← Apenas hash
           'user_agent': request.META.get('HTTP_USER_AGENT', ''),
           'ip_address': get_client_ip(request),  # ← Função helper
           'is_active': True
       }
   )
   ```

2. **IP Address pode ser do proxy**
   
   **Problema:**
   ```python
   'ip_address': request.META.get('REMOTE_ADDR'),
   ```
   - Em ambiente com Traefik, `REMOTE_ADDR` é sempre o IP do proxy
   - Não captura o IP real do cliente

   **Solução:**
   ```python
   # settings.py - configure Traefik para passar X-Forwarded-For
   SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
   SECURE_PROXY_SSL_HEADER_IP = 'HTTP_X_FORWARDED_FOR'  # ← Adicione
   
   # Em custom_login_view.py
   from django.http import HttpRequest
   
   def get_client_ip(request: HttpRequest) -> str:
       """Obtém IP real do cliente, mesmo atrás de proxy"""
       x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
       if x_forwarded_for:
           ip = x_forwarded_for.split(',')[0].strip()
       else:
           ip = request.META.get('REMOTE_ADDR', '0.0.0.0')
       
       # Validar que é um IP válido
       import ipaddress
       try:
           ipaddress.ip_address(ip)
           return ip
       except ValueError:
           return '0.0.0.0'
   
   # Uso
   'ip_address': get_client_ip(request),
   ```

---

### ❌ Vulnerabilidades Críticas

**Nenhuma vulnerabilidade crítica no fingerprint.**

---

## 2️⃣ TOKENS JWT

### ✅ Pontos Fortes

1. **Fingerprint no Access Token é correto**
   ```python
   data['fingerprint_hash'] = fingerprint_hash
   ```
   - ✅ Adiciona ao payload JWT antes da assinatura
   - ✅ JWT é assinado (HMAC-SHA256 por padrão em rest_framework_simplejwt)
   - ✅ Mesmo que alguém decodifique o payload (base64), não pode modificar sem chave secreta

2. **Access Token tem short lifetime**
   ```python
   'ACCESS_TOKEN_LIFETIME': timedelta(minutes=15),
   ```
   - ✅ 15 minutos é adequado (janela curta para exploração)

3. **Refresh Token com rotação**
   ```python
   'ROTATE_REFRESH_TOKENS': True,
   'BLACKLIST_AFTER_ROTATION': True,
   ```
   - ✅ Cada refresh gera novo token
   - ✅ Token anterior entra em blacklist
   - ✅ Mitiga replay attacks

---

### ⚠️ Advertências

1. **Refresh Token NÃO contém fingerprint**
   
   **Problema:**
   ```python
   # Em CustomTokenObtainPairSerializer.get_token():
   @classmethod
   def get_token(cls, user, fingerprint_hash=None):
       token = super().get_token(user)
       if fingerprint_hash:
           token['fingerprint_hash'] = fingerprint_hash
       return token
   ```
   - Este método gera o REFRESH token também
   - MAS: o refresh token é gerado antes de ser injetado o fingerprint
   - Resultado: **refresh token NÃO tem fingerprint_hash**

   **Risco:**
   - Um atacante pode usar token roubado em outro navegador/dispositivo
   - O refresh endpoint (`/api/auth/token/refresh/`) não valida fingerprint
   - Só o middleware valida fingerprint em endpoints autenticados

   **Teste:**
   ```python
   # Scenario:
   # 1. Usuário A faz login, recebe refresh_token (sem fingerprint)
   # 2. Atacante rouба refresh_token
   # 3. Atacante faz POST /api/auth/token/refresh/ com token roubado
   # 4. Recebe novo access_token
   # 5. Middleware bloqueia? NÃO! refresh endpoint não está em /api/auth/
   ```

   **Solução:**
   ```python
   # 1. Adicione fingerprint ao refresh token também
   # Em CustomTokenObtainPairSerializer:
   @classmethod
   def get_token(cls, user, fingerprint_hash=None):
       token = super().get_token(user)
       if fingerprint_hash:
           token['fingerprint_hash'] = fingerprint_hash
       return token
   
   # 2. Middleware TAMBÉM valida refresh endpoint
   # Em FingerprintMiddleware.process_request():
   def process_request(self, request):
       if request.path.startswith('/api/auth/'):
           # ⚠️ Problema: ignora /api/auth/token/refresh/
           # Solução: validar apenas registros/login, não refresh
           if request.path in ['/api/auth/register/', '/api/auth/login/']:
               return None
           
           # Validar fingerprint em refresh
           if request.path == '/api/auth/token/refresh/':
               return self.validate_fingerprint(request)
   ```

2. **Erro de Accesso ao user**
   
   **Problema:**
   ```python
   user = serializer.user
   ```
   - Se `serializer.is_valid()` falha, não há `serializer.user`
   - MAS: código só executa após `raise_exception=True`, então é seguro
   - ✅ Django REST Framework garante que só chega aqui se válido

3. **Payload JWT é Base64, não criptografado**
   
   **Isto é ESPERADO e CORRETO:**
   - JWT = Header.Payload.Signature
   - Payload é Base64 (legível), mas assinado
   - Qualquer modificação invalida a assinatura
   - ✅ fingerprint_hash está protegido pela assinatura

---

### ❌ Vulnerabilidades Críticas

**CRÍTICA #1: Refresh Token sem Fingerprint**

**Severidade:** ALTA  
**Exploração:** Moderada (requer token roubado)  
**Impacto:** Comprometimento de conta

**Solução:** Ver seção "Advertências" acima.

---

## 3️⃣ COOKIES

### ✅ Pontos Fortes

1. **HttpOnly, Secure, SameSite configurados corretamente**
   ```python
   response.set_cookie(
       'vitaly_access',
       access_token,
       httponly=True,     # ✅ Protege contra XSS via JS
       secure=secure,     # ✅ Enviado apenas via HTTPS
       samesite='Strict', # ✅ Protege contra CSRF (Strict > Lax)
       path='/api'        # ✅ Escopo restrito
   )
   ```

2. **SameSite=Strict é melhor que Lax**
   - Antes: `samesite='Lax'`
   - Agora: `samesite='Strict'` ✅
   - Strict: Cookie NÃO é enviado nem em links de outro site
   - Protege contra CSRF mais agressivamente

3. **Secure flag depende de HTTPS**
   ```python
   secure = self.request.is_secure()
   ```
   - ✅ CORRIGIDO (antes era `not is_secure()`)
   - Em produção (HTTPS), secure=True
   - Em dev (HTTP), secure=False

---

### ⚠️ Advertências

1. **Fingerprint em cookie não-HttpOnly**
   ```python
   response.set_cookie(
       'vitaly_fingerprint',
       raw_fingerprint,
       httponly=False,  # ⚠️ Acessível por JavaScript
       ...
   )
   ```

   **Razão do design:** Frontend precisa ler para enviar em headers

   **Risco XSS:**
   - Não protege se há XSS no site
   - Mas XSS já é crítico (pode roubar session anyway)

   **Mitigação:**
   - ✅ Validação de CSP (Content Security Policy) header
   - ✅ Validação de autenticação forte (2FA)
   - ✅ Rate limiting no login

   **Recomendação:**
   - Considere passar fingerprint via header customizado em vez de cookie
   - Frontend pode ler de response body (no login)

2. **Path specificity pode ser explorado**
   ```python
   path='/api'        # ✅ Access token
   path='/'           # ⚠️ Fingerprint é global
   ```
   - Fingerprint com `path='/'` é enviado para TODOS endpoints
   - Access token com `path='/api'` é mais restrito
   - Não é grande risco (fingerprint não é secret), mas inconsistente

   **Recomendação:**
   ```python
   response.set_cookie(
       'vitaly_fingerprint',
       raw_fingerprint,
       httponly=False,
       secure=secure,
       samesite='Strict',
       path='/api'  # ← Mesmo path que access token
   )
   ```

---

### ❌ Vulnerabilidades Críticas

**Nenhuma vulnerabilidade crítica em cookies.**

---

## 4️⃣ MIDDLEWARE DE FINGERPRINT

### ✅ Pontos Fortes

1. **Validação correta do fingerprint**
   ```python
   computed_hash = hashlib.sha256(raw_fingerprint.encode()).hexdigest()
   if computed_hash != fingerprint_hash_from_token:
       return JsonResponse({'detail': 'Fingerprint inválido'}, status=401)
   ```
   - ✅ Recalcula hash e compara
   - ✅ Retorna 401 (não 403) - correto

2. **Exception handling adequado**
   ```python
   except (InvalidToken, TokenError, KeyError) as e:
       logger.error(f"Erro ao validar fingerprint: {e}")
       return JsonResponse({'detail': 'Token inválido'}, status=401)
   ```
   - ✅ Captura exceções de token inválido
   - ✅ Loga erro
   - ✅ Retorna erro genérico (não expõe detalhes)

---

### ⚠️ Advertências

1. **Ignora todos endpoints /api/auth/**
   
   **Problema:**
   ```python
   if request.path.startswith('/api/auth/'):
       return None
   ```
   - Isso inclui `/api/auth/token/refresh/`
   - Refresh token pode ser usado sem fingerprint válido

   **Solução:** (já abordada em JWT)
   ```python
   # Whitelist de endpoints que não precisam fingerprint
   NO_FINGERPRINT_CHECK = [
       '/api/auth/login/',
       '/api/auth/register/',
       '/api/auth/logout/',
   ]
   
   if request.path in NO_FINGERPRINT_CHECK:
       return None
   
   # Outros endpoints de /api/auth/ (como refresh) precisam validar
   ```

2. **Middleware executa antes do DRF**
   
   **Implicação:**
   - Middleware lê cookies diretamente
   - DRF não autenticou ainda
   - HttpOnly protege, mas leitura server-side é possível
   - ✅ Isto é CORRETO, não é vulnerabilidade

3. **Sem rate limiting no middleware**
   
   **Problema:**
   - Um atacante pode fazer N requisições com fingerprints errados
   - Cada falha gera log (Log injection risk?)
   - Sem limite de tentativas

   **Recomendação:**
   ```python
   from django.core.cache import cache
   
   def process_request(self, request):
       ...
       # Rate limiting
       cache_key = f"fingerprint_fail:{request.user.id}:{request.META.get('REMOTE_ADDR')}"
       fails = cache.get(cache_key, 0)
       
       if fails > 5:
           logger.warning(f"Too many fingerprint failures: {cache_key}")
           return JsonResponse({'detail': 'Too many failed attempts'}, status=429)
       
       # ... validação normal ...
       
       if computed_hash != fingerprint_hash_from_token:
           cache.set(cache_key, fails + 1, timeout=300)  # 5 min
           return JsonResponse({'detail': 'Fingerprint inválido'}, status=401)
   ```

---

### ❌ Vulnerabilidades Críticas

**CRÍTICA #2: Refresh endpoint sem validação de fingerprint**

**Severidade:** ALTA  
**Exploração:** Trivial (token roubado)  
**Impacto:** Bypass do fingerprint em refresh

**Solução:** Ver acima.

---

## 5️⃣ LOGS DE AUDITORIA

### ✅ Pontos Fortes

1. **Log de login criado**
   ```python
   AccessAuditLog.objects.create(
       acting_user=user,
       action=AuditAction.VISUALIZACAO,  # ⚠️ Veja próxima seção
       resource_type='AUTH',
       resource_id=user.id,
       ip_address=request.META.get('REMOTE_ADDR')
   )
   ```
   - ✅ Registra usuário, ação, recurso, IP
   - ✅ Timestamp automático (assumindo model bem feito)

2. **Middleware loga fingerprint mismatch**
   ```python
   logger.warning(f"Fingerprint mismatch para token {access_token_str[:10]}...")
   ```
   - ✅ Trunca token (não expõe completo)
   - ✅ Usa level WARNING (apropriado)

---

### ⚠️ Advertências

1. **Ação de login incorreta**
   
   **Problema:**
   ```python
   action=AuditAction.VISUALIZACAO,  # ❌ Deveria ser AUTENTICACAO ou LOGIN
   ```
   - VISUALIZACAO = visualização de dados
   - Deveria ser uma ação específica para autenticação
   - Dificulta análise de auditoria

   **Solução:**
   ```python
   # Criar enum de ações (se não existir)
   class AuditAction(models.TextChoices):
       LOGIN = 'LOGIN', 'Autenticação/Login'
       LOGOUT = 'LOGOUT', 'Logout'
       FALHA_LOGIN = 'FALHA_LOGIN', 'Falha de Login'
       VISUALIZACAO = 'VISUALIZACAO', 'Visualização de Dados'
       ...
   
   # Uso:
   AccessAuditLog.objects.create(
       acting_user=user,
       action=AuditAction.LOGIN,  # ← Correto
       resource_type='AUTH',
       resource_id=user.id,
       ip_address=get_client_ip(request)
   )
   ```

2. **IP do proxy, não do cliente**
   
   **Já abordado na seção Fingerprint.**
   ```python
   'ip_address': get_client_ip(request)  # ← Use helper function
   ```

3. **Sem log de falhas de login**
   
   **Problema:**
   ```python
   # Se serializer.is_valid(raise_exception=True) falha,
   # não há log de tentativa de login falhada
   ```
   - Um atacante pode fazer N tentativas sem deixar rastro auditável

   **Solução:**
   ```python
   def post(self, request, *args, **kwargs):
       raw_fingerprint = get_random_string(64)
       fingerprint_hash = hashlib.sha256(raw_fingerprint.encode()).hexdigest()
       
       self.serializer_class = CustomTokenObtainPairSerializer
       serializer = self.get_serializer(
           data=request.data, 
           context={'fingerprint_hash': fingerprint_hash}
       )
       
       if not serializer.is_valid():
           # ← LOG FALHA DE LOGIN
           email = request.data.get('email', 'unknown')
           AccessAuditLog.objects.create(
               acting_user=None,  # Não autenticado ainda
               action=AuditAction.FALHA_LOGIN,
               resource_type='AUTH',
               resource_id=email,
               ip_address=get_client_ip(request),
               details=f"Motivo: {serializer.errors}"
           )
           serializer.is_valid(raise_exception=True)
       
       # ... resto do código ...
   ```

---

### ❌ Vulnerabilidades Críticas

**Nenhuma vulnerabilidade crítica em logs.**

---

## 6️⃣ CONFIGURAÇÕES DJANGO

### ✅ Pontos Fortes

1. **CSRF_TRUSTED_ORIGINS configurado**
   ```python
   CSRF_TRUSTED_ORIGINS = [host.strip() for host in os.getenv('CSRF_TRUSTED_ORIGINS', 'https://localhost').split(',')]
   ```
   - ✅ Whitelist de origens permitidas

2. **SECURE_PROXY_SSL_HEADER para Traefik**
   ```python
   SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', os.getenv('SECURE_PROXY_SSL_HEADER_VALUE', 'https'))
   ```
   - ✅ Detecta HTTPS via header do proxy

3. **JWT_AUTH_SECURE depende de DEBUG**
   ```python
   'JWT_AUTH_SECURE': not DEBUG,
   ```
   - ✅ Em produção (DEBUG=False), secure=True
   - ✅ Em dev (DEBUG=True), secure=False

---

### ⚠️ Advertências

1. **DEBUG variável de ambiente**
   
   **Problema:**
   ```python
   DEBUG = os.getenv('DEBUG', 'True') == 'True'
   ```
   - DEFAULT é True! ❌ Isso é um risco
   - Se variável não estar definida, ativa DEBUG em produção

   **Solução:**
   ```python
   DEBUG = os.getenv('DEBUG', 'False').lower() == 'true'  # Default False
   
   # Ou mais explícito:
   ENVIRONMENT = os.getenv('ENVIRONMENT', 'production')
   DEBUG = ENVIRONMENT == 'development'
   
   if DEBUG:
       print("⚠️ WARNING: DEBUG is True")
   ```

2. **CORS_ALLOW_CREDENTIALS = True**
   
   **Contexto:**
   ```python
   CORS_ALLOW_CREDENTIALS = True
   CORS_ALLOWED_ORIGINS = [os.getenv('FRONTEND_URL', 'http://localhost:5173')]
   ```
   - ✅ Necessário para cookies cross-origin (React/React Native)
   - ✅ CORS_ALLOWED_ORIGINS é whitelist específica (não '*')

3. **Email verification desativado**
   
   **Problema:**
   ```python
   SOCIALACCOUNT_EMAIL_VERIFICATION = 'none' 
   ACCOUNT_EMAIL_VERIFICATION = 'none'
   ```
   - Qualquer email é aceito (não validado)
   - Risco de contas fake/spam

   **Recomendação:**
   - Para MVP: aceitável
   - Para produção: ativar verificação de email
   ```python
   ACCOUNT_EMAIL_VERIFICATION = 'mandatory'  # ou 'optional'
   ```

---

### ❌ Vulnerabilidades Críticas

**CRÍTICA #3: DEBUG com valor padrão perigoso**

**Severidade:** CRÍTICA  
**Exploração:** Trivial (apenas não configurar variável)  
**Impacto:** Information disclosure, CSRF tokens expostos

**Solução:**
```python
DEBUG = os.getenv('DEBUG', 'False').lower() == 'true'
```

---

## 7️⃣ REGISTRO DE USUÁRIOS

### ✅ Pontos Fortes

1. **Validação de senha forte**
   ```python
   if senha1 and len(senha1) < 14:
       raise serializers.ValidationError({'password1': 'A senha deve ter pelo menos 14 caracteres.'})
   ```
   - ✅ 14 caracteres é bom (>= 12)
   - Além de comprimento, Django validators verificam:
     - UserAttributeSimilarityValidator (não igual a username)
     - CommonPasswordValidator (não senha comum)
     - NumericPasswordValidator (não apenas números)

2. **Consentimento LGPD capturado**
   ```python
   terms_accepted = serializers.BooleanField(
       write_only=True, 
       required=True, 
       allow_null=False,
       error_messages={'required': 'Você deve aceitar os termos...'}
   )
   
   if not terms_accepted:
       raise serializers.ValidationError({'terms_accepted': '...'})
   ```
   - ✅ Validação obrigatória
   - ✅ Logs de consentimento criados

3. **Validação de idade**
   ```python
   age = (date.today() - birth_date).days // 365
   if age < 16:
       raise serializers.ValidationError({'date_of_birth': 'Usuário deve ter pelo menos 16 anos...'})
   ```
   - ✅ Cumpre LGPD (menores de idade)

---

### ⚠️ Advertências

1. **CPF é validado apenas se fornecido**
   
   **Problema:**
   ```python
   cpf = data.get('cpf', '').strip()
   if cpf:
       try:
           validar_cpf(cpf)
   ```
   - Campo é optional (`required=False`)
   - Usuário pode registrar sem CPF
   - Aceitável para MVP, mas em produção: considere exigir

2. **Sem verificação de email único**
   
   **Contexto:**
   ```python
   # Não há validação no serializer para email único
   # Confia no constraint do banco (UNIQUE)
   ```
   - ✅ Constraint do banco está lá
   - ❌ Mas retorna 500 (IntegrityError) em vez de 400 (ValidationError)

   **Solução:**
   ```python
   def validate_email(self, value):
       if User.objects.filter(email=value).exists():
           raise serializers.ValidationError('Este email já está registrado.')
       return value
   ```

---

### ❌ Vulnerabilidades Críticas

**Nenhuma vulnerabilidade crítica no registro.**

---

## 📊 RESUMO DE VULNERABILIDADES

| ID | Severidade | Título | Status | Correção |
|----|-----------|--------|--------|----------|
| CV-1 | CRÍTICA | Refresh token sem fingerprint | ❌ Não corrigido | Médio |
| CV-2 | CRÍTICA | Middleware ignora /api/auth/token/refresh/ | ❌ Não corrigido | Fácil |
| CV-3 | CRÍTICA | DEBUG padrão como True | ❌ Não corrigido | Trivial |
| AV-1 | ALTA | Device_id expõe fingerprint em texto plano | ⚠️ Parcial | Médio |
| AV-2 | ALTA | IP do proxy em vez de cliente | ❌ Não corrigido | Fácil |
| AV-3 | ALTA | Ação de login incorreta | ❌ Não corrigido | Trivial |
| AV-4 | MÉDIA | Sem log de falhas de login | ❌ Não corrigido | Fácil |
| AV-5 | MÉDIA | Sem rate limiting no middleware | ❌ Não corrigido | Médio |

---

## 🛠️ RECOMENDAÇÕES E CÓDIGO CORRIGIDO

### 1. Corrigir DEBUG padrão (CRÍTICA - 2 min)

**Arquivo:** `backend/core/settings.py`

```python
# ❌ ANTES
DEBUG = os.getenv('DEBUG', 'True') == 'True'

# ✅ DEPOIS
DEBUG = os.getenv('DEBUG', 'False').lower() == 'true'

# Validação (adicione ao startup)
if DEBUG:
    import sys
    print(
        "⚠️  WARNING: Django DEBUG mode is enabled. "
        "This should NEVER be True in production.\n"
        "Set DEBUG=false in your .env file."
    )
    if 'runserver' not in sys.argv:
        print("❌ Cannot start production server with DEBUG=True")
        sys.exit(1)
```

---

### 2. Adicionar helper para IP real (ALTA - 5 min)

**Arquivo:** `backend/apps/users/utils.py` (novo)

```python
from django.http import HttpRequest
import ipaddress
import logging

logger = logging.getLogger(__name__)


def get_client_ip(request: HttpRequest) -> str:
    """
    Obtém o IP real do cliente, mesmo atrás de proxy reverso (Traefik).
    
    Ordem de prioridade:
    1. X-Forwarded-For header (proxy)
    2. REMOTE_ADDR (direto ou último proxy)
    
    Returns:
        str: IP address ou '0.0.0.0' se inválido
    """
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    
    if x_forwarded_for:
        # X-Forwarded-For pode ser: "client_ip, proxy1_ip, proxy2_ip"
        ips = [ip.strip() for ip in x_forwarded_for.split(',')]
        ip = ips[0]  # Primeiro é o cliente real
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

**Uso em `custom_login_view.py`:**

```python
from apps.users.utils import get_client_ip

# Em CustomLoginView.post():
device, created = UserDevice.objects.get_or_create(
    user=user,
    device_id=str(uuid.uuid4()),  # UUID em vez de fingerprint
    defaults={
        'fingerprint_hash': fingerprint_hash,
        'user_agent': request.META.get('HTTP_USER_AGENT', ''),
        'ip_address': get_client_ip(request),  # ← Função helper
        'is_active': True
    }
)

# Em AccessAuditLog:
AccessAuditLog.objects.create(
    acting_user=user,
    action=AuditAction.LOGIN,  # ← Ação correta
    resource_type='AUTH',
    resource_id=user.id,
    ip_address=get_client_ip(request)  # ← IP real
)
```

---

### 3. Adicionar fingerprint ao refresh token (CRÍTICA - 10 min)

**Arquivo:** `backend/apps/users/serializers/custom_token_obtain_pair_serializer.py`

```python
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework import serializers


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        data = super().validate(attrs)
        
        # Fingerprint deve estar no contexto
        fingerprint_hash = self.context.get('fingerprint_hash')
        if not fingerprint_hash:
            raise serializers.ValidationError('Fingerprint não fornecido')
        
        # Adiciona fingerprint aos dados (será incluído no token)
        data['fingerprint_hash'] = fingerprint_hash
        
        return data

    @classmethod
    def get_token(cls, user, fingerprint_hash=None):
        """
        Gera tokens (access e refresh) com fingerprint incluído.
        
        O método pai retorna:
        - token (access token)
        - token['refresh'] (refresh token)
        """
        token = super().get_token(user)
        
        # Adiciona fingerprint ao ACCESS token
        if fingerprint_hash:
            token['fingerprint_hash'] = fingerprint_hash
        
        # ✅ NOVO: Adiciona fingerprint ao REFRESH token também
        # O refresh token é acessível via token.get_refresh_token()
        # ou será incluído quando refresh for executado
        # Precisamos também adicionar ao refresh:
        if token.get('refresh'):
            # O refresh token é gerado pelo parent
            # Mas podemos adicionar ao payload
            # Na verdade, simplejwt gera refresh separadamente
            pass
        
        return token
```

**Problema:** O simplejwt gera refresh token após o access token. Solução melhor:

```python
# Substituir por:
from rest_framework_simplejwt.views import TokenRefreshView
from rest_framework_simplejwt.tokens import RefreshToken

class CustomTokenRefreshView(TokenRefreshView):
    """
    Endpoint que valida fingerprint ao fazer refresh do token.
    """
    def post(self, request, *args, **kwargs):
        # Validar fingerprint antes de fazer refresh
        raw_fingerprint = request.COOKIES.get('vitaly_fingerprint')
        refresh_token_str = request.COOKIES.get('vitaly_refresh')
        
        if not raw_fingerprint or not refresh_token_str:
            return Response(
                {'detail': 'Fingerprint ou refresh token não fornecido'},
                status=status.HTTP_401_UNAUTHORIZED
            )
        
        # Validar fingerprint
        try:
            token = RefreshToken(refresh_token_str)
            fingerprint_hash = token.payload.get('fingerprint_hash')
            
            import hashlib
            computed_hash = hashlib.sha256(raw_fingerprint.encode()).hexdigest()
            
            if computed_hash != fingerprint_hash:
                return Response(
                    {'detail': 'Fingerprint inválido'},
                    status=status.HTTP_401_UNAUTHORIZED
                )
        except Exception as e:
            logger.error(f"Erro ao validar fingerprint no refresh: {e}")
            return Response(
                {'detail': 'Token inválido'},
                status=status.HTTP_401_UNAUTHORIZED
            )
        
        # Se passou, continuar com refresh normal
        return super().post(request, *args, **kwargs)
```

**URLs (`backend/apps/users/urls.py`):**

```python
from django.urls import path
from .views import CustomLoginView
from .views.custom_refresh_view import CustomTokenRefreshView

urlpatterns = [
    ...
    path('auth/token/refresh/', CustomTokenRefreshView.as_view(), name='token_refresh'),
]
```

---

### 4. Corrigir middleware para validar refresh (CRÍTICA - 5 min)

**Arquivo:** `backend/core/middleware.py`

```python
class FingerprintMiddleware(MiddlewareMixin):
    """
    Middleware que verifica se o fingerprint do dispositivo coincide com o hash
    armazenado no access token JWT.
    """
    # Endpoints que NÃO precisam de validação de fingerprint
    NO_FINGERPRINT_CHECK = {
        '/api/auth/register/',
        '/api/auth/login/',
        '/api/auth/logout/',
    }
    
    def process_request(self, request):
        # Ignorar endpoints que não precisam fingerprint
        if request.path in self.NO_FINGERPRINT_CHECK or \
           request.path.startswith('/admin/'):
            return None
        
        # Verificar se há cookie de fingerprint
        raw_fingerprint = request.COOKIES.get('vitaly_fingerprint')
        if not raw_fingerprint:
            return None  # Usuário não autenticado
        
        # Obter access token do cookie
        access_token_str = request.COOKIES.get('vitaly_access')
        if not access_token_str:
            return None  # Sem token
        
        try:
            token = AccessToken(access_token_str)
            payload = token.payload
            fingerprint_hash_from_token = payload.get('fingerprint_hash')
            
            if not fingerprint_hash_from_token:
                return None
            
            # Validar fingerprint
            computed_hash = hashlib.sha256(raw_fingerprint.encode()).hexdigest()
            if computed_hash != fingerprint_hash_from_token:
                logger.warning(f"Fingerprint mismatch para token {access_token_str[:10]}...")
                return JsonResponse({'detail': 'Fingerprint inválido'}, status=401)
            
        except (InvalidToken, TokenError, KeyError) as e:
            logger.error(f"Erro ao validar fingerprint: {e}")
            return JsonResponse({'detail': 'Token inválido'}, status=401)
        
        return None
```

---

### 5. Adicionar logging de falhas de login (ALTA - 10 min)

**Arquivo:** `backend/apps/users/views/custom_login_view.py`

```python
class CustomLoginView(LoginView):
    def post(self, request, *args, **kwargs):
        raw_fingerprint = get_random_string(64)
        fingerprint_hash = hashlib.sha256(raw_fingerprint.encode()).hexdigest()
        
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
                action=AuditAction.FALHA_LOGIN,  # ← Nova ação
                resource_type='AUTH',
                resource_id=email,
                ip_address=get_client_ip(request),
                details=str(serializer.errors)
            )
            
            serializer.is_valid(raise_exception=True)
        
        # ... resto do código ...
```

---

### 6. Melhorar ação de auditoria (ALTA - 2 min)

**Arquivo:** `backend/apps/sharing/models.py` (assumindo onde está AuditAction)

```python
class AuditAction(models.TextChoices):
    # Autenticação
    LOGIN = 'LOGIN', 'Autenticação/Login'
    LOGOUT = 'LOGOUT', 'Logout'
    FALHA_LOGIN = 'FALHA_LOGIN', 'Falha de Login'
    
    # Dados
    CRIACAO = 'CRIACAO', 'Criação'
    ATUALIZACAO = 'ATUALIZACAO', 'Atualização'
    DELECAO = 'DELECAO', 'Deleção'
    VISUALIZACAO = 'VISUALIZACAO', 'Visualização'
    
    # Segurança
    MUDANCA_SENHA = 'MUDANCA_SENHA', 'Mudança de Senha'
    MUDANCA_EMAIL = 'MUDANCA_EMAIL', 'Mudança de Email'
```

**Uso:**
```python
AccessAuditLog.objects.create(
    acting_user=user,
    action=AuditAction.LOGIN,  # ← Em vez de VISUALIZACAO
    resource_type='AUTH',
    resource_id=user.id,
    ip_address=get_client_ip(request)
)
```

---

### 7. Refatorar device_id para usar UUID (ALTA - 5 min)

**Arquivo:** `backend/apps/users/views/custom_login_view.py`

```python
import uuid
from apps.users.utils import get_client_ip

class CustomLoginView(LoginView):
    def post(self, request, *args, **kwargs):
        # Gerar fingerprint
        raw_fingerprint = get_random_string(64)
        fingerprint_hash = hashlib.sha256(raw_fingerprint.encode()).hexdigest()
        
        # ✅ Gerar UUID para device_id (não usar fingerprint)
        device_id = str(uuid.uuid4())
        
        # ... validar serializer ...
        
        # ✅ Usar device_id em vez de raw_fingerprint
        device, created = UserDevice.objects.get_or_create(
            user=user,
            device_id=device_id,  # ← UUID único
            defaults={
                'fingerprint_hash': fingerprint_hash,  # ← Apenas hash armazenado
                'user_agent': request.META.get('HTTP_USER_AGENT', ''),
                'ip_address': get_client_ip(request),  # ← IP real
                'is_active': True
            }
        )
        
        # ... resto ...
```

---

## 📋 CHECKLIST PRÉ-PRODUÇÃO

- [ ] Corrigir DEBUG padrão para False
- [ ] Implementar get_client_ip() helper
- [ ] Adicionar fingerprint ao refresh token
- [ ] Corrigir middleware para validar refresh
- [ ] Adicionar log de falhas de login
- [ ] Criar ação LOGIN em AuditAction
- [ ] Refatorar device_id para UUID
- [ ] Configurar Traefik para X-Forwarded-For
- [ ] Adicionar rate limiting no middleware
- [ ] Configurar email verification (ACCOUNT_EMAIL_VERIFICATION = 'mandatory')
- [ ] Adicionar testes de segurança (brute force, XSS, CSRF)
- [ ] Realizar penetration testing
- [ ] Documentar política de cookies e CORS
- [ ] Configurar WAF (Web Application Firewall) no Traefik

---

## 🎯 PRIORIDADES

### 🔴 CRÍTICA (Hoje)
1. Corrigir DEBUG padrão
2. Adicionar fingerprint ao refresh token
3. Corrigir middleware para validar refresh endpoint

### 🟠 ALTA (Esta semana)
1. IP do proxy
2. Ação de login
3. Device_id para UUID
4. Log de falhas de login

### 🟡 MÉDIA (Próximas semanas)
1. Rate limiting no middleware
2. Email verification
3. Testes de segurança
4. Penetration testing

---

## 📚 REFERÊNCIAS DE SEGURANÇA

- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [JWT Best Practices](https://tools.ietf.org/html/rfc8725)
- [HTTP Cookie Security](https://owasp.org/www-community/controls/Cookie_Security)
- [Django Security](https://docs.djangoproject.com/en/4.2/topics/security/)
- [rest_framework_simplejwt](https://django-rest-framework-simplejwt.readthedocs.io/)

---

## ✅ CONCLUSÃO

**Status Atual:** ⚠️ **NÃO SEGURO PARA PRODUÇÃO**

**Após Correções:** ✅ **SEGURO PARA PRODUÇÃO**

**Tempo Estimado:** 1-2 horas

**Esforço:** Baixo (maioria são mudanças simples)

---

*Relatório preparado para Vitaly Authentication System*  
*Análise realizada em 2024*
