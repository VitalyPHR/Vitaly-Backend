# Glossário Vitaly

- **Perfil**: registro clínico ao qual pertencem tratamentos, alergias e conversas.
- **Consentimento de IA**: aceite explícito, versionado, de um usuário para processamento de IA em um perfil; pode ser revogado. Independente do login social.
- **Rota de IA**: combinação de provider, modelo e variável de chave, com URL configurada pelo operador.
- **Context builder**: composição extensível de seções clínicas autorizadas no Django.
- **Modo simulado (`mock`)**: resposta determinística local sem chamadas a provedores.
- **Circuit breaker**: pausa temporária de uma rota após falha transitória ou de autenticação.

- **Fingerprint de sessão**: valor aleatório em cookie, cujo hash SHA-256 vincula os tokens JWT à sessão; não é uma identificação física do dispositivo.
