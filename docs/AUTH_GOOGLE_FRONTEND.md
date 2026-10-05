# Autenticacao Google: Backend e Frontend

Este documento descreve o fluxo de autenticacao do Vitaly e serve como guia para continuar o desenvolvimento em outra maquina.

## 1. Repositorios e responsabilidades

O Vitaly possui dois repositorios:

- `Vitaly-Backend`: Django, API REST, validacao do Google, usuarios, JWT e cookies.
- `Vitaly-Frontend`: React/Vite, telas, estado da sessao e chamadas HTTP.

O frontend nunca acessa diretamente o PostgreSQL. A comunicacao acontece por HTTP usando JSON:

```text
Navegador
  |
  | React + Axios
  v
Frontend (localhost:5173)
  |
  | HTTP JSON + cookies
  v
Django API (localhost:8000)
  |
  | ORM
  v
PostgreSQL
```

## 2. Como rodar o backend

Na pasta `Vitaly-Backend`:

```powershell
docker compose up --build
```

Em outro terminal, quando necessario:

```powershell
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py check
```

O acesso direto ao Django durante o desenvolvimento e:

```text
http://localhost:8000
```

O Traefik usa as portas 80/443. Enquanto o HTTPS local nao estiver pronto, use a porta 8000 diretamente.

## 3. Como rodar o frontend

Na pasta `Vitaly-Frontend`:

```powershell
npm install
Copy-Item .env.example .env
npm run dev
```

No `.env` do frontend, durante o desenvolvimento sem Traefik:

```dotenv
VITE_API_BASE_URL=http://localhost:8000/api
VITE_API_TIMEOUT=10000
```

O frontend normalmente abre em `http://localhost:5173`.

## 4. Configuracao do Google

As credenciais completas em `GOOGLE_CLIENT_ID` e `GOOGLE_CLIENT_SECRET`
tem prioridade. O `settings.py` as le do ambiente, e o adapter
`apps.users.social_adapter.VitalySocialAccountAdapter` usa a mesma escolha
em todas as etapas do allauth.

Sem credenciais completas no ambiente, usa-se o cadastro do Django Admin
em `Social accounts > Social apps`, vinculado ao site atual. Mais de um
cadastro elegivel no banco resulta em erro de configuracao, em vez de
escolha arbitraria. Cadastros existentes nao sao apagados.

Para configurar pelo Admin:

- Provider: `Google`
- Client ID: o Client ID criado no Google Cloud
- Secret key: o secret do mesmo Client ID
- Sites: o site local cadastrado correspondente a `SITE_ID`

Depois de mudar o `.env`, recrie o container backend para carregar os
novos valores: `docker compose up -d --force-recreate backend`.
Nunca inclua o segredo em commits.

No frontend, apenas o Client ID publico pode ser usado:

```dotenv
VITE_GOOGLE_CLIENT_ID=seu-client-id.apps.googleusercontent.com
```

Nunca coloque `GOOGLE_CLIENT_SECRET` no frontend.

## 5. Fluxo de login Google

```text
1. Usuario clica no botao Google
2. Google autentica o usuario
3. Google devolve um ID token ao frontend
4. Frontend envia o ID token para /api/auth/social/login/
5. Django/allauth valida o token no Google
6. Django cria ou recupera o User
7. Django cria o perfil somente se os dados obrigatorios estiverem disponiveis
8. Django gera JWT proprio do Vitaly
9. Django envia vitaly_access, vitaly_refresh e vitaly_fingerprint
10. Frontend chama /api/auth/user/ para carregar o perfil
```

Existem dois sistemas de tokens:

- Token Google: prova a identidade do usuario no Google.
- JWT Vitaly: autoriza acesso as APIs do Vitaly.

Depois do login, o frontend usa os cookies JWT do Vitaly, nao o token Google.

Se a resposta trouxer `user.profile_setup_required: true`, o frontend deve
solicitar os dados para criar o perfil pelo fluxo existente de cadastro.
O backend nao presume sexo ou data de nascimento ausentes no Google.
Contas inativas ou excluidas logicamente retornam 403 sem cookies JWT.
O registro automatico de consentimentos ainda existente no login nao
comprova aceite informado e precisa de um fluxo explicito antes do uso
de dados clinicos reais.

## 6. Rotas principais do backend

Em `backend/core/urls.py`:

```python
path('api/auth/', include('apps.users.urls'))
```

Em `backend/apps/users/urls.py`:

```python
path('login/', CustomLoginView.as_view())
path('social/login/', CustomSocialLoginView.as_view())
path('user/', UserDetailsView.as_view())
```

Logo, as URLs completas sao:

```text
POST /api/auth/login/
POST /api/auth/social/login/
GET  /api/auth/user/
```

## 7. Contrato do login Google

O endpoint aceita o ID token:

```http
POST http://localhost:8000/api/auth/social/login/
Content-Type: application/json
```

```json
{
  "provider": "google",
  "id_token": "TOKEN_RECEBIDO_DO_GOOGLE"
}
```

O endpoint tambem aceita `access_token` quando ele vem de um fluxo OAuth que fornece access token. O componente `GoogleLogin` normalmente retorna o ID token em `response.credential`, por isso esse e o formato preferido no frontend.

## 8. Integracao no frontend, passo a passo

### 8.1 Instalar a biblioteca

```powershell
cd Vitaly-Frontend
npm install @react-oauth/google
```

### 8.2 Configurar o provider Google

Em `src/App.tsx`:

```tsx
import { GoogleOAuthProvider } from '@react-oauth/google';

const googleClientId = import.meta.env.VITE_GOOGLE_CLIENT_ID;

function App() {
  return (
    <GoogleOAuthProvider clientId={googleClientId}>
      {/* QueryClientProvider, AuthProvider e AppRoutes */}
    </GoogleOAuthProvider>
  );
}
```

### 8.3 Criar a chamada HTTP

Em `src/services/authService.ts`:

```tsx
async loginWithGoogle(idToken: string): Promise<LoginResponse> {
  const response = await api.post<LoginResponse>('/auth/social/login/', {
    provider: 'google',
    id_token: idToken,
  });

  return response.data;
}
```

O `api` usa `baseURL` do `.env` e `withCredentials: true`, portanto o navegador aceita e envia os cookies da API.

### 8.4 Expor o login no contexto

Em `src/contexts/AuthContext.tsx`:

```tsx
loginWithGoogle: (idToken: string) => Promise<User>;
```

Em `src/contexts/AuthProvider.tsx`:

```tsx
const loginWithGoogle = useCallback(
  async (idToken: string): Promise<User> => {
    await authService.loginWithGoogle(idToken);
    const { data } = await refetchProfile();
    return data as User;
  },
  [refetchProfile]
);
```

Inclua `loginWithGoogle` no objeto `value` do `AuthContext.Provider`.

### 8.5 Conectar o botao da tela

Em `src/features/auth/pages/LoginPage.tsx`:

```tsx
import { GoogleLogin } from '@react-oauth/google';

const { loginWithGoogle } = useAuth();
```

Substitua o botao visual pelo componente:

```tsx
<GoogleLogin
  onSuccess={async ({ credential }) => {
    if (!credential) {
      setToast({
        message: 'O Google nao retornou um token valido.',
        type: 'error',
      });
      return;
    }

    try {
      await loginWithGoogle(credential);
      navigate(ROUTE_PATHS.DASHBOARD);
    } catch (error: any) {
      setToast({
        message: error?.response?.data?.detail || 'Erro ao entrar com o Google.',
        type: 'error',
      });
    }
  }}
  onError={() => {
    setToast({
      message: 'Nao foi possivel autenticar com o Google.',
      type: 'error',
    });
  }}
/>
```

## 9. Como o cookie autentica as requisicoes

O Axios esta configurado assim:

```tsx
const api = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
});
```

Depois do login, o Django envia:

```text
vitaly_access
vitaly_refresh
vitaly_fingerprint
```

Quando o frontend chama:

```tsx
api.get('/auth/user/');
```

o navegador envia `vitaly_access` automaticamente. O backend le esse cookie em `CookieJWTAuthentication`:

```python
raw_token = request.COOKIES.get('vitaly_access')
validated_token = self.get_validated_token(raw_token)
return self.get_user(validated_token), validated_token
```

## 10. Teste manual do backend

O comando abaixo testa diretamente o Django e ignora o redirecionamento do Traefik:

```powershell
$body = @{ provider = 'google'; id_token = 'TOKEN_GOOGLE' } | ConvertTo-Json
$body | curl.exe -i http://localhost:8000/api/auth/social/login/ `
  -H 'Content-Type: application/json' `
  --data-binary '@-'
```

Um resultado correto deve ser `HTTP/1.1 200 OK` e conter os cookies JWT.

## 11. Ordem recomendada de testes

1. Abrir o frontend e verificar se a tela de login carrega.
2. Fazer login Google com um usuario ainda nao cadastrado.
3. Confirmar `200 OK` no Network do navegador.
4. Confirmar que a resposta possui cookies.
5. Confirmar que `/api/auth/user/` retorna o usuario.
6. Atualizar a pagina e verificar que a sessao continua ativa.
7. Fazer logout.
8. Confirmar que uma rota privada volta para `/login`.
9. Repetir o login com o mesmo usuario.

## 12. Diagnostico rapido

- `308 Permanent Redirect`: a requisicao passou pelo Traefik HTTP; use `http://localhost:8000/api`.
- `Token invalido`: valide o token diretamente no Google e confirme se o container possui acesso externo.
- `MultipleObjectsReturned`: existem credenciais duplicadas entre `settings.py` e `SocialApp`, ou mais de um SocialApp para o mesmo provider/site.
- `Erro interno na autenticacao social`: consulte `docker compose logs --tail=100 backend`.
- Cookies ausentes no frontend: confira `withCredentials: true`, CORS e a URL da API.
- Erro de CORS: confirme `FRONTEND_URL=http://localhost:5173` no `.env` do backend.

## 13. Comandos uteis para continuar o TCC

Backend:

```powershell
docker compose ps
docker compose logs --tail=100 backend
docker compose exec backend python manage.py check
docker compose exec backend python manage.py shell
```

Frontend:

```powershell
npm run dev
npm run build
npm run lint
```
