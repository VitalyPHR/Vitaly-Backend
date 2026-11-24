# Fontes para catálogo internacional de alergias por API

Pesquisa em fontes primárias, consultadas em 10/11/2026. O usuário identificou a fonte americana como UTS/UMLS: https://uts.nlm.nih.gov/uts/. Clinical Tables é outro serviço e não deve ser confundido com a fonte indicada. Este documento não implementa catálogo nem regras clínicas e não pretende enumerar todos os alérgenos.

## Fonte indicada pelo usuário: UTS/UMLS

### Viabilidade do cruzamento solicitado

Pergunta do usuário: é possível realizar o cruzamento com medicamentos e vacinas usando essa API? **Parcialmente, como componente de uma solução; não foi validada como fonte única de composição e regras clínicas.** A [API documenta conceitos e relações terminológicas](https://documentation.uts.nlm.nih.gov/rest/home.html), e o [endpoint de relações](https://documentation.uts.nlm.nih.gov/rest/relations/index.html) identifica fonte, tipo e direção. Não foi identificado nesse contrato um serviço de avaliação individual de alergias a medicamentos/vacinas.

Relações de ingredientes, quando presentes e corretamente interpretadas na fonte, podem apoiar identificação de substâncias. A [NLM define o RxNorm](https://www.nlm.nih.gov/research/umls/rxnorm/overview.html) como nomes normalizados para medicamentos e ferramenta de interoperabilidade, com escopo de produtos dos EUA; não é demonstração de composição completa das apresentações brasileiras. Não inferir excipientes ou reatividade cruzada a partir de equivalência de nomes ou pertencimento a classe.

Implementação tecnicamente possível com UMLS na identificação e camada própria de avaliação: relacionar um relato identificado à mesma substância identificada na composição documentada de um produto e emitir alerta de correspondência, preservando origem e cobertura. Reatividade cruzada e contraindicações específicas dependem de regras adicionais documentadas. Sem essas fontes, produtos sem composição ou relatos sem identificação retornam avaliação insuficiente, nunca segurança presumida. Essa arquitetura não atende ao pedido de solução completa exclusivamente pela API UMLS e não deve ser apresentada como se atendesse.

O link é o portal UTS e navegador do Metathesaurus. A [NLM descreve o Metathesaurus](https://www.nlm.nih.gov/research/umls/knowledge_sources/metathesaurus/index.html) como uma agregação de vocabulários, organizada por significado, com sinônimos e relações. Sua origem americana não significa que seja apenas um cadastro de alergias dos EUA. É candidata para buscar e identificar conceitos clínicos de forma ampla, mas não oferece comprovação de todas ou quase todas as alergias existentes.

A [API REST documentada](https://documentation.uts.nlm.nih.gov/rest/home.html) usa a base `https://uts-ws.nlm.nih.gov/rest`. A [busca](https://documentation.uts.nlm.nih.gov/rest/search/index.html) exige `apiKey` e permite restringir vocabulários (`sabs`), tipos semânticos e modalidade de busca. Exemplo ilustrativo, não executado com credencial:

```text
GET /rest/search/current?string=peanut&searchType=words&apiKey=CHAVE_DO_BACKEND
```

Conceito e relações têm rotas `/content/{version}/CUI/{CUI}` e `/content/{version}/CUI/{CUI}/relations`. Guardar CUI, fonte e código de origem, além da versão consultada, permite rastrear o termo selecionado. Não converter relações terminológicas genéricas em contraindicações clínicas.

**Limitação importante da documentação consultada:** `/search` retorna até 200 resultados em uma única página e não suporta paginação. Uma consulta por `allergy` não enumera o catálogo e pode deixar de fora agentes como amendoim ou látex, além de retornar doenças e manifestações. Extração abrangente exige avaliar arquivos de distribuição e critérios de seleção com licenças adequadas; não uma busca textual única. Não foi feita consulta autenticada nem medida a cobertura nesta análise.

A [licença UMLS é gratuita pela NLM](https://www.nlm.nih.gov/databases/umls.html), mediante conta individual e aceite, com relatório anual. Os vocabulários agregados mantêm restrições próprias; SNOMED CT pode gerar taxas em territórios não membros. Logo, conta/API gratuita não demonstra uso gratuito de todas as fontes no aplicativo brasileiro. Conferir as fontes e seu enquadramento antes de adotar filtros como `sabs=SNOMEDCT_US`.

Os [termos da API](https://documentation.uts.nlm.nih.gov/terms-of-service.html) limitam a 20 requisições/segundo por IP e recomendam cache de 12–24 horas. Proposta para o Vitaly: backend guarda a chave, restringe fontes aprovadas e devolve candidatos para seleção; mantém texto livre e registra o vínculo escolhido. A avaliação de medicamentos/vacinas permanece serviço separado, dependente de composição e regras documentadas. O UMLS ainda não foi validado como motor dessas regras.

## Resultado prático

**Restrição confirmada posteriormente: a solução precisa ser gratuita.** A recomendação abaixo sobre SNOMED CT completo é condicionada ao licenciamento e não demonstra atendimento à gratuidade. Nenhuma API gratuita de produção foi validada como cobrindo todas ou quase todas as alergias mundiais. DrugBank/FDB não devem ser adotados com presunção de acesso gratuito.

### Alternativa gratuita a avaliar: IPS Terminology

A [IPS Terminology da SNOMED International](https://docs.snomed.org/implementation-guides/snomed-ips-terminology-implementation-guide/1-introduction) é oferecida gratuitamente para não afiliados implementarem soluções IPS, inclusive entrada de dados do paciente. A [visão geral oficial](https://docs.snomed.org/implementation-guides/snomed-ips-terminology-implementation-guide/2-ips-terminology-overview) explicita que é um subconjunto da edição internacional completa. Portanto, não é evidência de cobertura mundial quase exaustiva de alergias. Os totais gerais de conceitos incluem muitos domínios clínicos e não devem ser apresentados como quantidade de alergias.

A [licença do pacote IPS](https://conf.spaces.snomed.org/wiki/spaces/RMT/pages/131958318) identifica CC BY 4.0; conferir os termos do pacote concreto e o enquadramento da aplicação IPS. Pode ser carregado no Snowstorm para expor API FHIR. Isso oferece dados/software gratuitos, não uma promessa de hospedagem externa gratuita: a operação exige recursos de infraestrutura. O endpoint público de demonstração não deve ser convertido em dependência de produção.

O [VSAC fornece API FHIR com conta UMLS gratuita](https://www.nlm.nih.gov/vsac/support/usingvsac/vsacfhirapi.html), mas isso não transforma os conjuntos comuns em catálogo completo nem elimina restrições dos vocabulários. A [NLM esclarece](https://www.nlm.nih.gov/databases/umls.html) que podem existir taxas específicas para uso de SNOMED CT fora de territórios membros.

Conclusão com todos os requisitos: existe um caminho gratuito de dados e software a investigar (IPS + API própria), com cobertura menor e ainda não medida. Não foi identificada uma solução que cumpra simultaneamente API hospedada gratuita, cobertura quase mundial de alergias e regras completas para medicamentos e vacinas.

Requisito atualizado: o usuário deseja API com cobertura clínica mundial ampla, em qualquer idioma, e aceita alertas que permitam continuar o cadastro. Um catálogo somente de itens comuns não atende ao escopo. Entre as alternativas verificadas, a melhor candidata para seleção ampla é **SNOMED CT servido por API de terminologia, preferencialmente FHIR/Snowstorm**, com acesso e licença adequados à operação no Brasil. Isso é uma recomendação técnica por abrangência de domínios e recursos de consulta; não foi verificada cobertura de todas ou quase todas as alergias mundiais. DCB, Bulário e conjuntos comuns do VSAC são complementos, não substitutos desse requisito.

| Fonte | Uso adequado | Limite prático |
| --- | --- | --- |
| DCB/Anvisa | Nomes oficiais brasileiros de substâncias farmacêuticas | Não classifica toda substância como alérgeno; não cobre todos os alimentos ou agentes ambientais |
| Bulário/Anvisa | Consulta de composição, advertências e contraindicações de produtos | Documento por produto; não é API documentada de interações alergia–ingrediente |
| Clinical Tables/NLM | Busca em terminologias e listas específicas, inclusive ingredientes de medicamentos | Não foi encontrado catálogo oficial dedicado de alergias; dados farmacêuticos orientados aos EUA |
| SNOMED CT | Codificação clínica abrangente de substâncias, achados e alergias | Brasil não consta na lista de membros consultada; licença e eventual custo precisam ser resolvidos |
| FHIR AllergyIntolerance | Estrutura de registro e intercâmbio de alergia/intolerância | Não fornece sozinho o catálogo, tradução ou regras de conduta |
| Ministério da Saúde/PNI | Orientações brasileiras de vacinação e avaliação de contraindicações | Regras dependem do imunobiológico, contexto e atualização; não se resumem a cruzar strings |

## Clinical Tables: confirmar o serviço antes de integrar

O [índice oficial do Clinical Tables](https://clinicaltables.nlm.nih.gov/) lista condições médicas, ingredientes prescritíveis derivados de RxTerms/RxNorm e outros conjuntos. Não lista uma tabela dedicada de alergias. Não foi possível confirmar um endpoint `allergies/v3`; ele não deve ser oferecido como API existente. A presença de condições alérgicas em uma tabela de diagnósticos não equivale a uma lista de substâncias causadoras.

A [API RxTerms](https://clinicaltables.nlm.nih.gov/apidoc/rxterms/v3/doc.html) é uma terminologia de interface derivada de RxNorm, padrão dos EUA para medicamentos clínicos; retorna nomes/vias, apresentações e identificadores associados. Por isso, sua integração exige avaliar cobertura brasileira e localização; traduzir rótulos não demonstra equivalência entre produtos brasileiros e americanos. A documentação limita páginas a 500 resultados e a recuperação paginada a 7.500 resultados por busca.

A [FAQ oficial](https://clinicaltables.nlm.nih.gov/faq.html) informa acesso gratuito sem cadastro, recomenda até 25 requisições por segundo e contato acima de 50 mil chamadas/dia. Não há disponibilidade mínima garantida. Os termos dos conjuntos individuais continuam aplicáveis. A NLM registra URLs completas de requisições e proíbe incluir dados pessoais ou de saúde identificáveis nas buscas. Esses limites não demonstram que o serviço seja apropriado como dependência obrigatória para cadastro clínico.

## Anvisa: nomenclatura brasileira e composição de produtos

A página oficial de [DCB](https://www.gov.br/anvisa/pt-br/assuntos/farmacopeia/dcb) aponta para a lista consolidada. A [explicação da Anvisa](https://www.gov.br/anvisa/pt-br/assuntos/noticias-anvisa/2026/anvisa-publica-lista-atualizada-das-denominacoes-comuns-brasileiras-1) descreve o conceito ampliado: além de princípios ativos, inclui insumos inativos, soros, vacinas e outras substâncias. É candidata para nomes em PT-BR, não um catálogo de alérgenos nem evidência de que determinada substância cause reação em determinado paciente. Usar o número DCB acompanhado da versão da lista é uma proposta para preservar rastreabilidade, sem confundi-lo com código universal de alergia.

O [Bulário Eletrônico](https://www.gov.br/anvisa/pt-br/sistemas/bulario-eletronico) oferece consulta gratuita das bulas. As [orientações da Anvisa](https://www.gov.br/anvisa/pt-br/assuntos/medicamentos/bulas-e-rotulos/perguntas-e-respostas-sobre-bulas) distinguem bula do paciente e do profissional e explicam que as bulas eletrônicas podem estar mais atualizadas que as embalagens. Para relacionar produtos e componentes, consultar a bula específica vigente e registrar a versão; não assumir composição idêntica por marca, princípio ativo ou tradução.

Nas páginas consultadas não foi localizada especificação pública de API de alergias/composição com contrato, cota e SLA para integração. Isso não prova inexistência de outro serviço oficial. O rodapé da [página DCB](https://www.gov.br/anvisa/pt-br/assuntos/farmacopeia/dcb) declara CC BY-ND 3.0; acesso público não deve ser interpretado automaticamente como autorização irrestrita de tradução, adaptação ou redistribuição de qualquer arquivo ou bula. Conferir os termos do artefato e do conteúdo pretendido antes de redistribuição comercial.

## SNOMED CT: cobertura clínica com licenciamento próprio

O Brasil não aparece entre os países da [lista oficial de membros consultada](https://www.snomed.org/members). Para implantação em território não membro, a [política oficial de acesso](https://www.snomed.org/get-snomed) exige solicitação anual de licença via MLDS e declaração anual de uso; podem existir cobranças ou isenções. Aplicações web podem depender de permissão e cálculo específicos. Não assumir gratuidade no Brasil porque o conteúdo aparece em um navegador público.

O [HL7 Brasil](https://hl7.org.br/blog-artigos/snomed-ct-browser-do-hl7-brasil-ja-esta-disponivel/) explica que a licença de sua iniciativa contempla capacitação e pesquisa em projetos vinculados ao HL7. Isso não concede ao Vitaly autorização comercial automática. A seleção de um fornecedor de terminologia deve incluir verificação de licença para o Brasil, direito de disponibilizar termos ao usuário, versão, suporte a PT-BR e cobertura efetiva; nenhum fornecedor comercial específico foi validado nesta pesquisa.

## FHIR: separar substância, estado e reação

O recurso [FHIR R4 AllergyIntolerance](https://hl7.org/fhir/R4/allergyintolerance.html) distingue alergia de intolerância, permite categorias alimento, medicamento, ambiente e biológico, e separa estado clínico de estado de verificação. Também separa o potencial de dano futuro (`criticality`) da intensidade de uma reação específica (`reaction.severity`). Portanto, o item do catálogo não deve armazenar uma gravidade universal para todos os pacientes.

As vinculações de terminologia para substância/produto e manifestações são exemplos na especificação R4; usar esse recurso não fornece licença SNOMED nem impõe sozinho um catálogo completo. Para o modelo local, a proposta é guardar código/sistema/versão quando conhecidos, descrição original informada pelo usuário, reação, fonte da informação e confirmação, além de distinguir ausência conhecida de alergias de ausência de informação. Isso preserva a diferença entre catálogo de termos e registro individual.

## Vacinação: regras clínicas são outra camada

O [Manual de Normas e Procedimentos para Vacinação do Ministério da Saúde, 2024](https://www.gov.br/saude/pt-br/centrais-de-conteudo/publicacoes/guias-e-manuais/2024/manual-de-normas-e-procedimentos-para-vacinacao.pdf/@@download/file), seções 10.1.4.1 e 10.1.4.4, aborda hipersensibilidade confirmada após dose anterior ou a componentes, mas também classifica histórias inespecíficas de alergia e várias reações locais como falsas contraindicações. O próprio manual direciona às orientações específicas de cada imunobiológico e ao CRIE.

Consequência para o produto: um registro genérico de alergia não autoriza concluir automaticamente que uma vacina está contraindicada. Um eventual sistema de alertas exigiria relação versionada entre produto e componentes, regras clínicas revisadas por responsável qualificado e tratamento de exceções, além do catálogo. Composição ou ausência de correspondência na busca não comprova segurança. A pesquisa não valida algoritmo de prescrição ou decisão vacinal.

## APIs globais: classificação para o requisito atualizado

1. **SNOMED CT por Snowstorm/FHIR: melhor candidata principal para seleção clínica ampla.** Abrange substâncias, produtos e condições; aceita pesquisa textual e consultas por hierarquia/ECL, sem se restringir a lista manual de itens comuns. O [guia oficial de alergias](https://docs.snomed.org/implementation-guides/allergy-implementation-guide/4-information-model-and-terminology-binding/4.2-terminology-bindings) adverte que conjuntos amplos podem ser imprecisos; substância cadastrada não significa alérgeno comprovado. Nenhuma evidência consultada comprova cobertura mundial exaustiva.
2. **VSAC/NLM: complemento com conjuntos explicitamente definidos.** Tem API, versões e expansão paginada, mas os conjuntos “Common … substances” são conjuntos iniciais. Não atendem sozinhos ao requisito de cobrir também substâncias raras.
3. **DrugBank/FDB: candidatos complementares para alertas farmacológicos.** Há recursos documentados de alergia medicamentosa; não foi demonstrado catálogo universal incluindo alimentos, agentes ambientais, contato e venenos. Não substituem automaticamente a primeira alternativa.
4. **WHO/IUIS e AllergenOnline: referências moleculares especializadas.** São úteis para proteínas alergênicas e pesquisa; não foram verificadas como API geral de seleção clínica de todas as alergias.

### Snowstorm: API pronta, conteúdo licenciado separadamente

O [repositório oficial](https://github.com/IHTSDO/snowstorm) fornece servidor Apache 2.0, pesquisa multilíngue, ECL e API FHIR recomendada para integradores. A licença do software não concede licença para todo o conteúdo SNOMED CT. Hospedar por conta própria exige importar uma edição autorizada, manter versões e operar a infraestrutura; um fornecedor hospedado exige contrato de acesso e direitos para uso no Brasil. Não foi verificado SLA de produção para endpoint público.

Rotas verificadas na [documentação REST](https://github.com/IHTSDO/snowstorm/blob/master/docs/using-the-api.md), relativas a instalação local:

```text
GET http://localhost:8080/MAIN/concepts?term=asthma
GET http://localhost:8080/browser/MAIN/concepts/138875005
```

A primeira é um exemplo de busca, não de alergia. A [documentação FHIR de expansão](https://github.com/IHTSDO/snowstorm/blob/master/docs/fhir-resources/valueset-expansion.md) confirma `/fhir/ValueSet/$expand`, `filter`, `count`, `offset`, seleção por ECL/refset e edição/versão. Os [exemplos oficiais](https://github.com/IHTSDO/snowstorm/blob/master/docs/fhir-requests.http) usam a base `https://snowstorm.snomedtools.org/fhir` para teste; isso não comprova autorização de uso comercial em produção. A consulta de metadados de uma instalação é `/fhir/metadata`.

**Busca versus enumeração:** `filter`/termo retorna candidatos para o usuário escolher; expansão paginada enumera um conjunto definido por versão, refset ou ECL. Expandir todo o sistema SNOMED retorna conceitos de muitos tipos, não uma lista automaticamente validada de todos os alérgenos. O guia de alergias exemplifica as hierarquias de substâncias e produtos para registro, mas adverte sobre precisão. A definição do conjunto precisa distinguir substância causadora, condição de alergia, manifestação e códigos de negação.

### VSAC: API real, conjuntos comuns não exaustivos

A [documentação NLM](https://www.nlm.nih.gov/vsac/support/usingvsac/vsacsvsapiv2.html) confirma conta UMLS gratuita e autenticação básica com API key para SVS. Endpoint documentado:

```text
GET https://vsac.nlm.nih.gov/vsac/svs/RetrieveValueSet?id={oid}
```

A [documentação HL7 para VSAC](https://www.hl7.org/fhir/us/core/STU5/terminology.html) confirma também `GET https://cts.nlm.nih.gov/fhir/ValueSet/{oid}/$expand`, com acesso por chave UMLS. O [ISA oficial](https://isp.healthit.gov/sites/default/files/ISA.html?page=1) identifica o conjunto alimentar `2.16.840.1.113762.1.4.1186.3` como limitado e não exaustivo; o ambiental é `2.16.840.1.113762.1.4.1186.4`. Acesso via NLM não elimina restrições territoriais da terminologia original.

### DrugBank e FDB: regras farmacológicas são outra capacidade

A [referência oficial DrugBank](https://docs.drugbank.com/api-docs) documenta chave de API/subscrição e, entre outras rotas:

```text
GET https://api.drugbank.com/v1/allergy_presentations?q=anaph
GET https://api.drugbank.com/v1/drugs/{ID}/allergy_details
GET https://api.drugbank.com/v1/allergy_checker/
```

`allergy_presentations` pesquisa manifestações/condições, como anafilaxia; não é catálogo de substâncias causadoras. `allergy_checker` procura medicamentos/produtos potencialmente causadores de uma apresentação, enquanto os detalhes e as sensibilidades cruzadas apoiam avaliação farmacológica. Preços, limites contratados e cobertura dos produtos brasileiros precisam ser confirmados; não foram testados com credenciais.

A FDB confirma [módulo Drug Allergy](https://www.fdbhealth.com/en/solutions/medknowledge-drug-database/medknowledge-clinical-modules) e [serviços Cloud Connector](https://www.fdbhealth.com/-/media/documents/form-not-required/us/datasheets/datasheet---fdb-cloud-connector.ashx). Não foi verificada documentação pública de rotas pertencente à própria FDB; por isso não se propõe endpoint de terceiros como oficial. Cobertura mundial e condições comerciais permanecem não verificadas.

### Bases de proteínas: não confundir molécula com registro clínico

O [WHO/IUIS allergen.org](https://www.allergen.org/) padroniza nomes de proteínas alergênicas com ligação a IgE e declara que inclusão não julga significância clínica. Oferece [downloads CSV](https://www.allergen.org/downloads.php), inclusive identificadores e isoalérgenos; não foi confirmada API REST pública. [AllergenOnline/Universidade de Nebraska](https://allergenonline2.unl.edu/about.shtml) mantém sequências de proteínas revisadas por evidência. Isso não abrange automaticamente todos os mecanismos de hipersensibilidade nem todo o catálogo de medicamentos e substâncias de contato.

## Direção técnica compatível com o pedido

Avaliar acesso de produção a SNOMED CT por FHIR/Snowstorm, em inglês se necessário, preservando `system`, `code`, edição/versão e termo de origem. Usar VSAC apenas como complemento inicial e avaliar DrugBank/FDB separadamente para alertas medicamentosos. Alertas devem permitir continuar o cadastro, conforme decisão do usuário; resultados ausentes ou sem correspondência não devem ser apresentados como prova de segurança. A abrangência real deve ser avaliada por casos de diferentes domínios e substâncias raras antes de prometer “quase todas”. Não foi identificada API cuja documentação primária sustente essa promessa mundial.
