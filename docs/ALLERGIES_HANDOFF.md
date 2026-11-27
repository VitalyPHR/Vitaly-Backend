# Retomada — feat/allergies

Atualizado em 10/11/2026. Este documento resume a conversa para continuar em outra sessão. O escopo mais recente abaixo prevalece sobre as propostas anteriores dos documentos de pesquisa.

## Pedido mais recente e ponto de parada

O usuário pediu para salvar o contexto para continuar depois. Nenhuma implementação funcional de alergias foi iniciada nesta conversa. Foram feitas análise do código, pesquisa e documentação. A próxima sessão deve partir do escopo reduzido, sem reabrir a busca por uma API mundial como pré-requisito.

Última definição do usuário:

> “Calma, podemos diminuir o escopo qualquer coisa, so em relação aos medicamentos e alergias que estão mo nosso banco”

Resposta/proposta apresentada, ainda sem detalhamento técnico aprovado:

1. Usuário cadastra alergia, com sugestões dos princípios ativos do catálogo existente.
2. Sistema compara a substância relatada com os princípios ativos dos medicamentos do banco.
3. Mostra os medicamentos correspondentes com aviso “Contém a substância à qual você relatou alergia”, permitindo continuar o registro.

O usuário não respondeu aprovando cada detalhe dessa proposta; pediu este documento em seguida. A autorização atual é salvar o contexto. Ao retomar, atender ao novo pedido que ele fizer.

## Objetivo de produto preservado

O usuário quer digitar parcialmente ou procurar numa lista sua alergia e, após selecionar, visualizar medicamentos relacionados que deve evitar. O desejo original incluía alimentos, cosméticos, contato e vacinas, mas o último recorte limita o trabalho aos medicamentos e alergias do banco.

Diretrizes já confirmadas:

- Solução gratuita.
- Alertas informativos, com fonte e indicação de dados insuficientes, permitindo registrar medicamentos/vacinas já utilizados; preservar histórico.
- Seleção com busca parcial e possibilidade de relato digitado foi discutida; o tratamento exato de texto livre no recorte reduzido ainda deve ser definido.
- Conversar em português.
- Usuário invocou `ask-matt` como diretriz principal do projeto: `C:/Users/Aluno/.agents/skills/ask-matt/SKILL.md`.

Proposta técnica mais recente: começar com correspondência direta de substâncias identificadas. Excipientes, reatividade cruzada e contraindicações por classe exigem dados/regras adicionais e não foram aprovados como parte dessa primeira versão. Uma correspondência deve gerar aviso descritivo, não diagnóstico nem proibição universal. Ausência de correspondência não comprova segurança.

## Ambiente e estado de trabalho

- Backend: `C:/Users/Aluno/Documents/GitHub/Vitaly-Backend` (cwd).
- Frontend: `C:/Users/Aluno/Documents/GitHub/Vitaly-Frontend`.
- Ambos estavam em `feat/allergies` quando verificados.
- Shell: PowerShell; ambiente Windows.
- Tabs `.env` estavam abertas nos dois projetos. Nenhum valor foi lido ou copiado para esta documentação.
- Não houve execução de testes, migrações, commits ou alteração de código funcional pelo agente nesta conversa.
- Alterações pré-existentes no backend, preservadas:
  - `backend/apps/users/tests/views/test_social_login_view.py`
  - `backend/apps/users/views/custom_social_login_view.py`
  - `backend/core/settings.py`
- Na última checagem, os diretórios novos `docs/apps/records/` e `docs/research/` estavam sem rastreamento no Git. Este documento também é novo.
- Git do frontend apresentou “dubious ownership”. Para leitura, funcionou a configuração por comando, sem alterar config global:
  `git -c safe.directory=C:/Users/Aluno/Documents/GitHub/Vitaly-Frontend -C C:/Users/Aluno/Documents/GitHub/Vitaly-Frontend branch --show-current`
- Não foram encontrados `AGENTS.md`/glossário na busca feita; verificar instruções locais novamente antes de implementar.

## O que o código já possui

### Alergias

- `backend/apps/records/models/allergy.py`: `Allergy(SoftDeleteModel)` com UUID, FK `profile`, `allergen_name` textual, `severity` opcional (`LEVE`, `MODERADA`, `GRAVE`), `reaction_notes`, `created_at`.
- `backend/apps/records/selectors/allergy_selectors.py`: `get_profile_allergies(profile)`, ordenado pelo nome.
- `backend/apps/records/serializers/allergy_serializer.py`: estava vazio.
- `backend/core/urls.py`: não havia rota de alergias.
- Há testes básicos do modelo e selector em `backend/apps/records/tests/`.

### Medicamentos e tratamentos

- `backend/apps/treatments/models/medications_catalog.py`: `MedicationsCatalog` com nome comercial, princípio ativo textual, princípio normalizado, registro ANVISA, fabricante, apresentação, classe terapêutica, tipo/tarja e texto opcional de bula. Sem composição estruturada de ingredientes/excipientes.
- `normalize_principle` remove acentos, reduz espaços e converte para minúsculas. Isso auxilia busca, mas não resolve sinônimos, associações com vários ingredientes ou equivalência clínica.
- `backend/apps/treatments/management/commands/import_anvisa_catalog.py`: importa planilha ANVISA/CMED, deduplica por registro e mantém uma apresentação por registro. Considerar essa granularidade antes de qualquer futura associação de excipientes.
- `backend/apps/treatments/models/medication_interaction.py`: relação entre DOIS medicamentos, não alergia do perfil versus substância.
- `backend/apps/treatments/services/treatment_services.py`: criação de tratamento compara interações locais e agenda fallback externo via `transaction.on_commit`. Possível integração futura de alertas de alergia, mantendo os dois tipos de avaliação distintos.
- `backend/apps/treatments/services/interaction_orchestrator.py`: combina interações locais e fallback CRF-MG. Não representa motor de alergias.
- Documentação existente de medicamentos: `docs/apps/treatments/MEDICATIONS_ARCHITECTURE.md`, `docs/MEDICATION_TRANSLATION.md`.

### Emergência e frontend

- `backend/apps/emergency/models/emergency_profile.py` possui outra lista textual, `allergies_list`.
- Campo editado no frontend em `src/components/emergency/EmergencyProfileForm.tsx`, exibido também no prontuário e usado em compartilhamento/emergência.
- Existe risco de divergência entre relatos estruturados e texto de emergência. A política de transição/unificação ainda não foi decidida; preservar dados legados e permissões de divulgação do QR.

### Vacinas — contexto anterior, fora do recorte atual

- `backend/apps/records/models/vaccination.py`: `VaccinationRecord` com nome livre e histórico de aplicação, sem catálogo/composição.
- Views em `backend/apps/records/views/vaccination/vaccination_views.py` usam `HasProfileAccess`, que pode orientar acesso por perfil na futura API de alergias.

## Próximos passos sugeridos para implementação, quando solicitada

1. Revalidar branch, diff e instruções locais; preservar as mudanças de autenticação/configuração.
2. Verificar dados reais disponíveis de alergias e princípios ativos sem expor dados pessoais ou segredos. A análise anterior foi do código, não de conteúdo real do banco.
3. Definir uma identificação comum de substância e um vínculo explícito com a alergia relatada e os ingredientes dos medicamentos. Evitar comparar apenas nomes de diagnóstico com strings de princípios ativos.
4. Entregar uma primeira sequência completa: buscar/selecionar, registrar alergia por perfil e listar medicamentos do catálogo com correspondência direta documentada.
5. Cobrir combinações de princípios ativos e sinônimos somente com mapeamento confiável. Relatos/produtos sem identificação devem permanecer como não avaliáveis ou parcialmente avaliados.
6. Definir se a listagem inclui todo o catálogo ou também destaca tratamentos ativos. O desejo é listar medicamentos relacionados à alergia, não somente alertar durante cadastro de tratamento.
7. Ao adicionar/editar/excluir alergia, atualizar a avaliação dos tratamentos relevantes. Respeitar titular/dependente/cuidador e isolamento de perfis.
8. Testar comportamentos relevantes: correspondência direta, múltiplos ingredientes, sinônimos confirmados, texto livre sem vínculo, composição insuficiente, isolamento de perfis e continuidade do cadastro após alerta.

Pendências de produto/modelagem: lista de sugestões por substância versus nomes de alergias, vínculo dos relatos existentes, reações/estado de confirmação, integração com emergência e como indicar cobertura parcial. A seleção de um princípio ativo não deve transformar toda substância do catálogo em alergia confirmada de um usuário.

## Pesquisa anterior: referência, não requisito atual

Documentos criados:

- [Análise inicial e arquitetura proposta](apps/records/ALLERGIES_ANALYSIS.md).
- [Pesquisa de fontes e viabilidade UMLS](research/allergy-sources.md).

Eles registram etapas anteriores (cobertura mundial/API obrigatória); consultar com este recorte mais recente em mente.

Histórico das decisões:

1. Usuário pediu todas/quase todas as alergias mundiais, seleção e escrita, integração com medicamentos/vacinas.
2. Rejeitou catálogo apenas de alérgenos comuns brasileiros; idioma da API não importava.
3. Confirmou gratuidade e alertas sem impedir cadastro.
4. Identificou a fonte americana como UTS/UMLS: `https://uts.nlm.nih.gov/uts/`.
5. Esclareceu o fluxo inverso: selecionar alergia e ver itens a evitar, incluindo medicamentos, alimentos e produtos de contato.
6. Reduziu finalmente aos medicamentos e alergias existentes no banco. Esse é o escopo vigente.

Achados pesquisados em fontes oficiais:

- UMLS agrega conceitos/sinônimos/relações, com API em `https://uts-ws.nlm.nih.gov/rest`; não foi validado como motor completo de contraindicações/alergias.
- `/search/{version}` exige API key. A documentação consultada dizia até 200 resultados, sem paginação da busca. Relações têm contrato separado e podem paginar. Revalidar a documentação se essa integração voltar ao escopo.
- Licença da NLM é gratuita, mas vocabulários têm condições próprias; SNOMED completo pode ter taxas fora de territórios membros. Não presumir que chave gratuita libera redistribuição de todo o conteúdo.
- IPS Terminology é um subconjunto gratuito da SNOMED, carregável em Snowstorm para API própria; não equivale a catálogo quase universal e exige infraestrutura. Demo pública do Snowstorm não é para produção.
- DCB ajuda com nomenclatura brasileira, não regras de alergia. Bulas ajudam com composição específica. RxNorm é orientado a medicamentos dos EUA; não comprova excipientes de produtos brasileiros.
- DrugBank tem endpoints clínicos de alergia, mas não se comprovou acesso gratuito adequado. VSAC tem conjuntos comuns; WHO/IUIS e AllergenOnline focam nomenclatura/proteínas, não resolvem todo o fluxo clínico.
- Não foram feitas chamadas autenticadas nem validada cobertura real de nenhuma dessas fontes.

Fontes principais, apenas se precisar retomar essa investigação:

- https://documentation.uts.nlm.nih.gov/rest/home.html
- https://documentation.uts.nlm.nih.gov/rest/search/index.html
- https://documentation.uts.nlm.nih.gov/rest/relations/index.html
- https://www.nlm.nih.gov/databases/umls.html
- https://hl7.org/fhir/R4/allergyintolerance.html

## Frase para retomar

“Leia `docs/ALLERGIES_HANDOFF.md` no Vitaly-Backend e continue a feat/allergies pelo escopo reduzido: busca/cadastro de alergias e correspondência direta com princípios ativos dos medicamentos do nosso banco. Considere o estado atual do repositório antes de implementar.”
