# Análise da feat/allergies

Data: 2026-11-10. Estado: proposta para discussão; não é decisão aprovada nem especificação de implementação.

## Objetivo

Permitir pesquisar e selecionar um alérgeno ou escrever um relato não encontrado, e usar os registros do perfil para avaliar potenciais riscos relacionados a medicamentos e vacinas. O usuário definiu como requisito uma API de alcance mundial, com todas ou quase todas as alergias, independentemente do idioma de origem. O escopo inicial limitado a alérgenos comuns locais foi rejeitado. A cobertura efetiva de cada candidata deve ser demonstrada; nenhuma garantia de exaustividade foi validada.

## Diretrizes confirmadas pelo usuário

- Priorizar API com a maior cobertura mundial possível, sem restringir a seleção ao português ou ao Brasil.
- Exibir alertas informativos com fonte e indicação de dados insuficientes, permitindo registrar medicamentos e vacinas já utilizados.
- Gratuidade é requisito obrigatório, confirmada pelo usuário. APIs/licenças pagas não atendem ao escopo.

## Estado observado nos repositórios

- Backend e frontend estão na branch `feat/allergies`.
- `backend/apps/records/models/allergy.py`: registro por perfil com `allergen_name`, gravidade opcional e observações; sem vínculo com catálogo ou código externo.
- `backend/apps/records/selectors/allergy_selectors.py`: já lista alergias por perfil. O serializer `allergy_serializer.py` está vazio; não há rota de alergias em `backend/core/urls.py`.
- `backend/apps/treatments/models/medications_catalog.py`: catálogo com princípio ativo textual, nome normalizado, fabricante, apresentação e registro ANVISA; sem composição estruturada de ingredientes/excipientes.
- `backend/apps/treatments/models/medication_interaction.py`: relações entre dois medicamentos. Não representa alergia de um perfil a uma substância.
- `backend/apps/treatments/services/treatment_services.py`: criação de tratamento verifica interações locais e agenda fallback externo. É um possível ponto de integração para uma avaliação de alergias separada.
- `backend/apps/records/models/vaccination.py`: registro de aplicação com nome livre, sem catálogo de produtos ou composição.
- `backend/apps/emergency/models/emergency_profile.py` e frontend `src/components/emergency/EmergencyProfileForm.tsx`: existe outra lista de alergias em texto livre. Definir uma fonte principal e uma transição que preserve relatos legados e as regras de divulgação do QR.
- O importador ANVISA deduplica por registro e mantém uma apresentação por registro. Avaliar essa granularidade antes de associar excipientes: não presumir composição idêntica entre apresentações.

## Caminhos

| Caminho | Vantagem | Limitação |
|---|---|---|
| API externa como catálogo principal | Menor trabalho inicial se houver cobertura adequada | Idioma, licença, disponibilidade e correspondência com produtos brasileiros precisam ser verificados; catálogo não implica regras clínicas |
| Catálogo local curado com códigos externos opcionais | Busca em português e controle de cobertura, sem dependência externa durante uso | Exige revisão e manutenção; composição e regras clínicas continuam sendo trabalho separado |
| Terminologia/base clínica licenciada | Pode ampliar padronização e suporte | Avaliar contrato, custo, tradução, cobertura brasileira e se inclui regras de alergia, não apenas interações entre medicamentos |

Recomendação inicial de catálogo local curado foi rejeitada pelo usuário. A análise agora prioriza terminologia internacional acessível por API e fornecedores de dados clínicos. Cache ou índice local podem apoiar uma API externa, mas não substituem o requisito de cobertura ampla. Usar fontes brasileiras para composição dos produtos utilizados no Brasil continua sendo uma necessidade distinta da abrangência mundial do catálogo. Avaliar a API americana concreta antes de descartar ou adotar. Fontes e limites constam em `docs/research/allergy-sources.md`.

### Candidatas após a correção de escopo

Com a gratuidade confirmada, SNOMED CT completo e fornecedores comerciais ficam condicionados à comprovação de acesso gratuito aplicável. A alternativa gratuita concreta a investigar é [IPS Terminology](https://docs.snomed.org/implementation-guides/snomed-ips-terminology-implementation-guide/1-introduction) carregada em servidor próprio com API FHIR. Ela é um subconjunto, não satisfaz comprovadamente a cobertura quase exaustiva solicitada; hospedagem continua exigindo infraestrutura. Nenhuma candidata foi validada como atendendo simultaneamente gratuidade, API de produção e cobertura mundial quase completa.

- **SNOMED CT via servidor de terminologia:** primeira candidata a validar para seleção clínica ampla. O [guia oficial de alergias](https://docs.snomed.org/implementation-guides/allergy-implementation-guide/4-information-model-and-terminology-binding/4.2-terminology-bindings) distingue conjuntos amplos de substâncias/produtos/condições e listas iniciais de termos comuns. Abrangência de conceitos não comprova catálogo de todos os alérgenos. [Snowstorm oferece API REST/FHIR](https://www.implementation.snomed.org/terminology-services), mas a instância pública é somente demonstração; produção requer hospedagem própria ou fornecedor e licença adequada dos dados.
- **DrugBank Clinical API:** candidata complementar para a integração medicamentosa. A [referência oficial](https://docs.drugbank.com/api-docs) documenta busca de manifestações, detalhes de alergia e sensibilidades cruzadas. Uma manifestação como anafilaxia não é o agente causador; esses endpoints não demonstram catálogo mundial completo de alimentos, ambiente e contato, nem cobertura de todas as vacinas brasileiras.
- **Cobertura verificável:** comparar uma amostra que inclua alimentos, ambiente, contato, venenos, medicamentos, classes e excipientes, com sinônimos e conceitos específicos. A amostra mede lacunas concretas; não autoriza anunciar percentual de cobertura mundial. Registrar edição, conceitos ativos, paginação e limitações de cada serviço.

## Separações necessárias

1. Catálogo de alérgenos: o que a pessoa pode pesquisar, com identificador estável, categoria, nomes e sinônimos. Substâncias podem ter múltiplos papéis; categorias não devem impedir o cruzamento entre módulos.
2. Relato do perfil: o que a pessoa informou, alérgeno opcional, texto original, reação, estado de confirmação e atividade. Ausência de cadastro não equivale a ausência conhecida de alergias. Gravidade passada e risco futuro são conceitos distintos.
3. Composição do produto: ingredientes ativos, excipientes e outros componentes relevantes, associados à apresentação/fabricante e versão da fonte. Composição desconhecida deve ser explícita.
4. Regra clínica: relação documentada, condições de aplicação e referência revisada. Reatividade cruzada não deve ser deduzida por semelhança textual, tradução automática ou classe terapêutica ampla.
5. Resultado da avaliação: alertas encontrados mais cobertura completa/parcial/não avaliável para o escopo declarado. Uma lista vazia isolada não permite distinguir falta de dados de avaliação sem correspondência.

Sugestão de interface interna: um serviço recebe perfil e produto identificado e devolve alertas, razões e cobertura. Medicamentos e vacinas compartilham a identificação de substâncias, mantendo as regras específicas de cada produto. O histórico de aplicações permanece distinto da avaliação de uma dose futura.

Texto livre deve ser aceito e preservado. Uma correspondência sugerida só deve se tornar vínculo confirmado após confirmação; relatos sem identificação não podem ser silenciosamente considerados avaliados. A nova alergia também deve disparar reavaliação dos tratamentos ativos pertinentes, não apenas o cadastro de um medicamento.

## Sequência proposta

1. Comparar APIs de cobertura internacional, licença/custo, acesso de produção, categorias cobertas e responsável pela revisão das fontes. O comportamento de alertar e permitir registrar já foi confirmado.
2. Entregar cadastro/listagem/edição/exclusão por perfil, catálogo pesquisável, opção de texto livre e distinção entre desconhecido e nenhuma alergia conhecida; respeitar acesso de titular/dependente/cuidador.
3. Vincular princípios ativos a identificadores de substâncias. Cobrir inicialmente correspondências diretas documentadas; sinalizar produtos sem composição completa.
4. Adicionar produtos vacinais identificados e composição por fabricante/apresentação, com regras revisadas e referências. Só o nome genérico da vacina não garante composição conhecida.
5. Unificar a leitura de alergias no prontuário/emergência, com transição dos textos existentes, atualização de cache e respeito às permissões de compartilhamento.
6. Expandir a cobertura e regras de reatividade cruzada somente com fonte e revisão definidas.

## Verificações futuras relevantes

- Busca por sinônimo/acento encontra o mesmo conceito sem criar duplicatas.
- Texto livre e combinações de ingredientes não produzem correspondência clínica inventada.
- Relato sem gravidade ou sem confirmação não é descartado da avaliação.
- Produto/composição desconhecidos retornam cobertura insuficiente, mesmo sem alertas.
- Cadastro de alergia reavalia tratamentos já ativos; edição/exclusão atualiza resultados.
- Perfis diferentes permanecem isolados, incluindo dependentes e cuidadores.
- Uma aplicação passada pode ser registrada mesmo que uma avaliação atual gere alerta.
- Apresentações distintas não herdam excipientes sem evidência.

## Decisões pendentes

- Validar a API internacional e sua cobertura frente ao requisito de todas ou quase todas as alergias; não substituir por lista local de termos comuns.
- Verificar se existe API gratuita de produção que demonstre a cobertura mundial pedida; nenhuma foi validada até agora.
- Fonte americana identificada pelo usuário: UTS/UMLS (`https://uts.nlm.nih.gov/uts/`). API REST confirmada na documentação; falta validar cobertura com acesso autenticado e fontes cujo uso seja gratuito no Brasil. A busca atual documentada limita a 200 resultados sem paginação, portanto não enumera todas as alergias por uma consulta. Detalhes na pesquisa.
- Quem revisará conteúdo clínico e com qual orçamento/licença/manutenção.
- Política de transição entre relatos estruturados e o texto de emergência.

Nenhum código funcional ou migração foi alterado nesta análise. Alterações pré-existentes de autenticação/configuração foram preservadas.
