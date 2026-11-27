# Tradução DDInter → Português (ANVISA)

## Objetivo

O Vitaly usa duas bases diferentes de medicamentos:

- **DDInter 2.0**: base internacional de interações medicamentosas, com princípios ativos em **inglês**.
- **ANVISA/CMED (PMC)**: base brasileira de medicamentos, com princípios ativos em **português**.

Para que o ETL de interações consiga cruzar as duas bases, precisamos traduzir os princípios ativos do DDInter para o português, usando a nomenclatura oficial da ANVISA.

## Arquivo

`backend/apps/treatments/fixtures/ddi_to_pt.json`

## Estrutura

```json
{
  "_meta": {
    "version": "1.0",
    "updated_at": "2026-09-22",
    "source_ddi": "DDInter 2.0",
    "source_pt": "ANVISA/CMED - PMC 2026-09",
    "description": "..."
  },
  "mappings": {
    "Ibuprofen": "Ibuprofeno",
    "Paracetamol": "Paracetamol",
    "Acetylsalicylic acid": "Ácido Acetilsalicílico"
  }
}