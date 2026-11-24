# Alergias: alcance da primeira entrega

`sync_allergens` cria substâncias e vínculos de ingredientes a partir da coluna
`SUBSTÂNCIA` dos medicamentos CMED já importados. `enrich_allergens` pode
associar um CUI UMLS quando `UMLS_API_KEY` está configurada e consulta RxNorm e
RxClass para acrescentar classes ATC. Sem a chave, usa apenas as APIs públicas
RxNorm/RxClass. Nenhuma consulta externa envia dados do perfil.

O endpoint `/api/allergies/<id>/medications/` lista apenas correspondências
diretas com ingredientes cadastrados. Para classes, um vínculo só gera alerta se
`AllergenMembership.source` começar com `CLINICAL:` e registrar uma fonte
clínica específica revisada. A carga automática ATC **não** atende esse critério:
ATC classifica medicamentos e não demonstra alergia cruzada. Ainda não existe
importador nem curadoria de relações clínicas dessa categoria. Assim, classes
geradas por ATC podem ser selecionadas, mas sua consulta de medicamentos retorna
`coverage: "unidentified"` e lista vazia até existirem vínculos revisados.

`coverage: "partial"` significa apenas que o conceito foi identificado para a
comparação implementada. A composição pode estar incompleta, excipientes não
são comparados e lista vazia não garante segurança. Relatos em “Outro” não são
vinculados automaticamente e também retornam `unidentified`.

## Preparação local do catálogo

### Atualização de uma instalação com texto legado na emergência

A migração `emergency/0005_remove_emergencyprofile_allergies_list` preserva
cada relato livre como um registro de alergia sem vínculo com o catálogo,
sem separar palavras ou inferir substâncias. Relatos acima de 255 caracteres
ficam completos nas observações do registro, enquanto o nome usado no resumo
do QR mostra os primeiros 255 caracteres. Fichas arquivadas geram registros
arquivados.

Em instalações que já aplicaram a versão anterior dessa migração, a coluna
já foi removida. Para recuperar o campo original dessas instalações, é
necessário consultar um backup anterior à remoção.

Depois das migrações, importe a planilha CMED disponível em `backend/data/raw/anvisa`:

```powershell
docker compose exec -T backend python manage.py migrate
docker compose exec -T backend python manage.py import_anvisa_catalog --file /app/data/raw/anvisa/ANVISA_PMC_2026_10.xlsx
```

O importador chama `sync_allergens` ao final. Sem essa carga, a busca e os
cruzamentos terão catálogo vazio. A UMLS é opcional para essa etapa e requer
uma chave UTS individual em `UMLS_API_KEY` no backend; sem ela, o comando
`enrich_allergens` usa RxNorm/RxClass públicos. Execute o enriquecimento apenas
para termos conferidos: a identificação de nomes brasileiros na RxNorm pode
falhar, e as classes ATC obtidas não viram alertas de alergia.

Dados da NLM exigem atribuição conforme os [termos da RxNav](https://www.lhncbc.nlm.nih.gov/RxNav/APIs/index.html)
antes de disponibilizar o produto publicamente.

## Validação local com UTS

Em 22/11/2026, duas execuções de `enrich_allergens --substance AMOXICILINA
--term amoxicillin` devolveram o CUI `C0002645` e mantiveram o mesmo registro,
os 44 medicamentos associados e um único vínculo ATC. Em uma amostra de dez
nomes locais, nenhum completou a identificação pela UTS com o nome original,
cinco foram identificados pelo fallback RxNorm e cinco ficaram sem vínculo.
Use equivalências verificadas para cargas direcionadas.

O teste com Chrome isolado e a API local verificou login, busca, cadastro de
amoxicilina, 44 medicamentos relacionados e cadastro em “Outro”. Após editar
o relato na interface, a consulta pública do QR com o ETag antigo devolveu
HTTP 200, o texto atualizado e um novo ETag. Em 390 px, a tela não apresentou
rolagem horizontal.
