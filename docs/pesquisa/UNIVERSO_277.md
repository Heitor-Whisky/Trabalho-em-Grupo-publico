# Universo de 277 companhias

Todas as rodadas e entregas usam a mesma seleção congelada: `data/exports/mestrado_20260916_200025/painel_validado_v4/empresas_277.parquet`. Ela é idêntica a `data/research/round5/included_companies.parquet`. Ausência de um indicador, de um escopo ou de um retorno numa data **não** tira a companhia do universo.

## Duas etapas: 486 → 337 → 277

**1. Referência externa (486 → 337).**
- **Fonte:** `Base_Referencia_B3_CVM_2011_2025_revisada.xlsx`, aba Empresas, na raiz do projeto. A cópia congelada está em `data/research/round5/companies_reference.parquet`, com 486 emissores.
- **Escopo da referência:** emissores com ações ON, PN ou Units no mercado à vista da B3 observados entre 2011 e 2025. Não equivale a todas as companhias da B3.
- **Regra da amostra:** emissores brasileiros não financeiros com pelo menos 5 anos de ITR e 5 anos de DFP, não necessariamente consecutivos.
- **Classificação setorial:** o setor de atividade declarado à CVM no formulário cadastral (`setor_atividade_cvm`). Não se usa a classificação setorial da B3.

| Motivo de exclusão | Emissores |
|---|---:|
| Menos de 5 anos com ITR e DFP | 88 |
| Setor financeiro ou atividade financeira regulada | 51 |
| Sem ITR ou DFP identificado entre 2011 e 2024 | 6 |
| Infraestrutura de mercado financeiro (B3 S.A.) | 1 |
| Adquirência e processamento de pagamentos (Redecard) | 1 |
| Emissor estrangeiro | 1 |
| Pendente: arquivos de ITR/DFP de 2025 indisponíveis na consulta | 1 |
| **Excluídos** | **149** |

As 51 exclusões do setor financeiro se distribuem assim: Bancos (31), Seguradoras e Corretoras (5), holdings de intermediação financeira (5), Intermediação Financeira (4), holdings de seguradoras e corretoras (4), holding de bancos (1) e holding de crédito imobiliário (1). B3 e Redecard foram excluídas por decisão específica. A coluna `health_regulated_flag` marca operadoras de saúde, como a Hapvida, que ficam no universo; ela serve só para testes de robustez.

**2. Preparação da pesquisa, round5 (337 → 277).**
- **Onde:** código em `marketdata/services/research_preparation.py` e política em `data/research/round5/research_policy_v1.json`.
- **Checagens refeitas sobre os ITR/DFP processados:** os 5 anos de histórico, a confirmação da identidade CVM/CNPJ e a verificação dos limites dos intervalos de cotação.
- **Resultado:** as 337 passaram no histórico e na identidade. As 60 excluídas têm limites de intervalo de cotação não verificados (`unverified_price_interval_boundaries`), isto é, cotações fora dos intervalos declarados para o instrumento. Uma delas (PRIO Forte) também exige revisão externa de quebra econômica.
- **Saídas:** `selection.parquet` (337) e `included_companies.parquet` (277).

## O que o universo garante e o que não garante

- **Garante:**
  - todas as 277 têm identidade confirmada;
  - cotações dentro dos intervalos declarados;
  - pelo menos 5 anos de DFP e de ITR entre 2011 e 2025. Há de 6 a 15 anos de DFP e de 5 a 15 de ITR; 183 companhias têm os 15 anos dos dois.
- **Não garante:**
  - presença em todos os trimestres;
  - que a companhia esteja listada durante todo o período.

  As 14.106 observações são as datas em que cada companhia tem documento.
- **Limite de divulgação, igual para todas:** a data de conhecimento é o recebimento registrado pela CVM, sem horário. Versões que não sobreviveram nos dados abertos não são reconstruídas; ver [variantes](VARIANTES_PIT_RESTATED.md).

## Reconstruir as listas de exclusão

As listas `excluded_companies` e `excluidas_60` foram retiradas na limpeza de 01/10/2026, mas se refazem dos arquivos congelados:

- **As 149 da etapa 1:** `companies_reference.parquet` com `selected = false`, junto com `motivo_exclusao`.
- **As 60 da etapa 2:** `selection.parquet` com `included = false`, junto com `reasons`.
