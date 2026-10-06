## Agent skills

### Issue tracker

Use GitHub Issues for Enzo1rocha/Vitaly-Backend.
See docs/agents/issue-tracker.md.

### Domain docs

Use the root glossary and docs/adr/ for domain documentation.
See docs/agents/domain.md.

### Orientação sobre IA gratuita

Ajude o usuário a encontrar provedores de IA com APIs gratuitas ou planos
gratuitos e explique, passo a passo, como criar a conta, obter a chave de API
e configurar a integração no Vitaly. Priorize opções compatíveis com os
clients OpenAI-compatible e Gemini do projeto.

Antes de recomendar um provedor, consulte sua documentação oficial atual e
informe limites de uso, modelos disponíveis, exigência de cartão, duração
de créditos promocionais e condições de tratamento dos dados. Diferencie
API gratuita, créditos temporários e chat gratuito sem acesso à API.
Não prometa gratuidade permanente nem recomende contornar quotas ou regras.

Use dados inteiramente fictícios nas demonstrações. Oriente o usuário a
guardar as chaves no `.env` local, sem enviá-las na conversa ou incluí-las
em commits. Explique qual variável e rota configurar e como validar a
integração sem exibir credenciais.
