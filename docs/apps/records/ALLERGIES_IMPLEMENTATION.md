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
