# Dados Brutos de Medicamentos

Arquivos não versionados usados pelos ETLs do Vitaly.

## ANVISA/CMED
- **Fonte:** https://www.gov.br/anvisa/pt-br/assuntos/medicamentos/cmed/precos
- **Arquivo baixado:** PMC (Preço Máximo ao Consumidor)
- **Data do download:** 2026-10-16
- **Versão:** 2026-09

## DDInter 2.0
- **Fonte:** https://ddinter2.scbdd.com/download/
- **Arquivos baixados:** drugs + interactions (Major, Moderate, Minor)
- **Data do download:** 2026-09-22
- **Licença:** Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International license

## Como armazenar na nossa aplicação?
- **data/raw/anvisa/:** Adicionar o PMC com nome ANVISA_PMC_2026_09.xlsx
- **data/raw/ddinter/:** Adicione todos os arquivos e atribua nome: DDInter_${SIGLA(ex: A, B, D)}
- **data/processed/** Crie (opcional)

## Como atualizar
1. Baixar novos arquivos dos links acima
2. Substituir em `data/raw/`
3. Rodar os ETLs:
   - `python manage.py import_anvisa_catalog`
   - `python manage.py import_ddinter_interactions`