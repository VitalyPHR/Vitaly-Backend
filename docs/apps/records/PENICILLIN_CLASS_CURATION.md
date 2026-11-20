# Curadoria pendente: classe de penicilinas

Consulta somente de leitura ao catálogo CMED local em 2026-11-19 encontrou os
seguintes candidatos a ingredientes de penicilinas (nomes exatamente como
importados): AMOXICILINA, AMOXICILINA SÓDICA, AMOXICILINA TRI-HIDRATADA,
AMOXICILINA TRIHIDRATADA, AMPICILINA, AMPICILINA ANIDRA, AMPICILINA SÓDICA,
BENZILPENICILINA BENZATINA, BENZILPENICILINA POTÁSSICA,
BENZILPENICILINA PROCAÍNA, FENOXIMETILPENICILINA POTÁSSICA, OXACILINA SÓDICA,
PENICILINA G BENZATINA, PIPERACILINA SÓDICA e TICARCILINA DISSÓDICA.

**PENICILAMINA também apareceu na busca por texto e deve ser excluída.** A
lista acima é de candidatos, não uma carga aprovada nem uma garantia de
exaustividade. A classe terapêutica textual da CMED também inclui combinações
e não deve ser convertida diretamente em regra de alergia.

Para repetir a busca inicial no PostgreSQL local, sem modificar dados:

```powershell
docker compose exec -T backend python manage.py shell -c "from apps.records.models import Allergen; print(list(Allergen.objects.filter(name__iregex='PENICIL|AMPICIL|AMOXICIL|OXACIL|CLOXACIL|FLUCLOXACIL|PIPERACIL|TICARCIL|DICLOXACIL|NAFCIL|FENOXIMETIL|MEZLOCIL|AZLOCIL|CARBENICIL').values_list('name', flat=True)))"
```

Esta é uma triagem textual: inclui o falso positivo **PENICILAMINA** e pode
deixar de fora substâncias com outros nomes. Revise o catálogo inteiro e as
fontes antes de considerar a lista completa.

Fontes para conferência individual:

- [Índice ATC/DDD J01C da OMS](https://atcddd.fhi.no/atc_ddd_index/?code=j01c&showdescription=no): classificação farmacológica, não uma regra de hipersensibilidade.
- [Lista de antimicrobianos da Anvisa](https://bvsms.saude.gov.br/bvs/saudelegis/anvisa/2010/res0044_26_10_2010.html): grafias de substâncias usadas no Brasil.
- [Orientação clínica do CDC sobre alergia a penicilinas](https://www.cdc.gov/std/treatment-guidelines/penicillin-allergy.htm): relato precisa de avaliação individual.
- [Bula FDA de amoxicilina](https://www.accessdata.fda.gov/drugsatfda_docs/label/2024/050542s032lbl.pdf): exemplo de contraindicação específica em histórico de reação grave.

Antes de criar vínculos `CLINICAL:`, revisar **cada** ingrediente, seus sais e
equivalências, todos os candidatos do catálogo e o alcance da evidência clínica.
Uma lista parcial poderia omitir medicamentos relevantes e ser interpretada
como garantia de segurança. Até essa revisão, classes não produzem alertas.
