# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Titulares da conta (Pacientes e Responsáveis Familiares):** Pessoas que gerenciam seu próprio histórico clínico, medicamentos de uso contínuo, exames, vacinas e documentos médicos, além de administrar perfis de dependentes (crianças e idosos).
- **Idosos e Pessoas com Baixa Visão:** Usuários que dependem do Modo de Leitura Ampliada (Modo Idoso) e áreas de toque generosas (48px–64px) para confirmar tomadas de medicamentos e acionar socorro sem esforço cognitivo ou motor.
- **Cuidadores e Familiares Convidados:** Pessoas autorizadas a acompanhar prontuários, estoques de medicamentos, horários de doses e alertas de emergência de um ou mais dependentes.
- **Socorristas e Profissionais de Atendimento Rápido:** Consultam o Perfil Crítico e o QR Code médico em situações de urgência (tipo sanguíneo, alergias graves, condições crônicas e contatos de emergência).

## Product Purpose

O Vitaly é um prontuário pessoal e familiar digital voltado à organização da rotina de saúde, adesão medicamentosa e prontidão para emergências. O sucesso do produto significa que qualquer usuário — inclusive sob estresse ou com limitações visuais — consegue confirmar uma dose, checar uma interação medicamentosa ou exibir seu perfil crítico em segundos, com total clareza e segurança.

## Positioning

Diferente de portais hospitalares burocráticos ou aplicativos genéricos de lembretes, o Vitaly unifica o acompanhamento multiprofil familiar (titular, crianças, idosos e cuidadores) com verificação de interações medicamentosas, gestão de estoque de remédios, assistente informativo contextualizado por perfil e cartão de emergência via QR Code.

## Operating Context

- Uso diário recorrente em dispositivos móveis e desktops para checagem de doses do dia (`HomeDashboardPage`, `TimelinePage`, `TreatmentsPage`).
- Uso em consultas médicas para apresentação rápida de exames, carteira de vacinação, receitas e histórico cirúrgico (`ProntuariosPage`, `DocumentsPage`).
- Uso crítico em situações de emergência (`EmergencyProfilePage`, `SOS`).
- Alternância frequente entre perfis da família no cabeçalho global (`AppHeader`) e suporte nativo a Modo Escuro (`.modo-escuro`) e Modo Idoso (`.modo-idoso`).

## Capabilities and Constraints

- Stack: React 19, TypeScript, Vite, Tailwind CSS v4, TanStack Query v5, React Router v7, Lucide Icons.
- Multiprofile Context: Todas as telas operacionais respondem ao `activeProfile` selecionado no `ProfileContext`.
- Acessibilidade de Primeira Classe: Suporte obrigatório a `.modo-escuro` e `.modo-idoso` (alvos de toque mínimos de 48px no modo padrão e 64px no modo idoso, contraste WCAG AA/AAA).
- Integração com API RESTful existente (autenticação JWT + Google OAuth, perfis, dependentes, cuidadores, tratamentos, agendamentos de doses, documentos, exames, vacinas, perfil crítico e assistente de IA).

## Brand Commitments

- **Identidade Vitaly:** Verde clínico profundo (`#147d72` / `#0e5951`) associado a tranquilidade, rigor clínico e acolhimento humano.
- **Voz e Tom:** Acolhedor, direto, calmo e responsável — sempre em português claro (`pt-BR`), sem jargões técnicos desnecessários e com avisos éticos claros sobre não substituir orientação médica.

## Product Principles

1. **Clareza Clínica Acima de Ornamento:** Em saúde, ruído visual compete com informações vitais. Cada elemento na tela deve justificar sua presença pela utilidade imediata ao paciente ou cuidador.
2. **Segurança de Contexto Multiprofile:** O usuário deve sempre saber de quem é o prontuário ou tratamento exibido, evitando erros de medicação entre membros da família.
3. **Acessibilidade Radical e Inclusiva:** O Modo Idoso e o Modo Escuro não são temas secundários; são cidadãos de primeira classe em cada componente.
4. **Calma sob Pressão:** Fluxos de emergência, alertas de interação medicamentosa e erros de rede devem orientar a recuperação com serenidade e precisão, sem pânico visual.

## Accessibility & Inclusion

- Conformidade WCAG 2.1 AA (tendendo a AAA no Modo Idoso).
- Alvos de toque mínimos de 44x44px a 48x48px no modo padrão e 64px no `.modo-idoso`.
- Navegação completa por teclado (`focus-visible` nítido, suporte a `ArrowLeft`/`ArrowRight` em abas e `Escape` em menus/modais).
- Respeito a `prefers-reduced-motion` preservando feedback visual de estado sem movimentos bruscos.

## Repository Scope

O Vitaly é um único produto web mantido em dois repositórios: `Vitaly-Frontend` e `Vitaly-Backend`. Os dois registros de produto compartilham público, propósito, posicionamento, voz e princípios. Alterações nesses fatos devem ser refletidas nos dois arquivos; responsabilidades técnicas permanecem específicas de cada repositório.

Os requisitos de interface e acessibilidade acima descrevem o aplicativo web. Sua presença no backend preserva o contexto do produto atendido pela API; não representa uma interface React implementada neste repositório. As metas de acessibilidade são requisitos do produto, não uma certificação ou resultado de auditoria.

### Vitaly-Backend

- Responsável pela API principal em Django e pelos serviços de inteligência artificial em FastAPI, que atendem o mesmo aplicativo web.
- `backend/apps/users`, `records`, `treatments`, `emergency` e `sharing` organizam autenticação, perfis, prontuários, tratamentos, emergências e compartilhamento; `backend/apps/ai` e `ia/` contêm integrações e serviços de IA.
- `backend/core/urls.py` registra as rotas da API, incluindo autenticação, cuidadores, dependentes, perfis, medicamentos, interações, vacinas, documentos, exames, compartilhamento e acesso público por token.
- O ambiente local usa Docker Compose e Traefik; o README descreve os serviços, HTTPS local e armazenamento MinIO.
- `../Vitaly-Frontend/PRODUCT.md` contém o contexto correspondente da interface no checkout local com repositórios irmãos. O sistema visual é mantido no `DESIGN.md` daquele repositório.

## Evidence on Hand

- Contexto compartilhado preservado de `Vitaly-Frontend/PRODUCT.md`, conforme o escopo solicitado de alinhamento entre os repositórios.
- `README.md`, `docker-compose.yml`, `backend/core/urls.py`, `backend/apps/` e `ia/app/main.py` documentam a arquitetura e as capacidades implementadas.
- `docs/AUTH_GOOGLE_FRONTEND.md`, `docs/ALLERGIES_HANDOFF.md` e `docs/MEDICATION_TRANSLATION.md` registram contratos e integrações específicos.
- A existência de código ou documentação não comprova validação clínica, desempenho medido ou conformidade auditada.
