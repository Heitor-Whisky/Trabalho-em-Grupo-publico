# Universo de 277 companhias

As rodadas e entregas até a v10f e as bases didáticas até a v8 usam a mesma seleção congelada: `data/exports/mestrado_20260916_200025/painel_validado_v4/empresas_277.parquet`. Ela é idêntica a `data/research/round5/included_companies.parquet`. O painel v10g e a base didática v9 usam as 335 de `data/research/round14/selecao_335.parquet`: as mesmas 277 mais 58 recuperadas em 03/10/2026 (ver a última seção). Ausência de um indicador, de um escopo ou de um retorno numa data **não** tira a companhia do universo.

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
- **Reavaliação:** em 03/10/2026, a round14 recuperou 58 das 60 (ver a última seção).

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
- **A reavaliação das 60:** `data/research/round14/reavaliacao_60.csv` (classe, decisão, motivo e evidência) e `data/research/round14/universo_v9.parquet` (as 337, com `included` atualizado).

## Universo de 335: as 58 recuperadas (03/10/2026)

O painel [v10g](../historico/entregas_removidas/v10g_20261003/LEIA_ME_V10G.md) e a base didática [v9](../historico/entregas_removidas/mestrado_didatico_v9_20261003/LEIA_ME_BASE_DIDATICA_V9.md) usam 335 companhias: as 277, sem mudança, mais 58 das 60 excluídas na round5. A reavaliação está na [round14](../../data/research/round14/LEIA_ME.md), etapa 7a do [plano da base v9](PLANO_BASE_V9_ADIADO.md).

**Por que as 60 tinham sido excluídas.** Os "intervalos" da aba Tickers da `Base_Referencia_B3_CVM_2011_2025_revisada.xlsx` não são a vigência da listagem. São janelas contínuas de negociação BDI 02 (lote padrão), em que um hiato de mais de 365 dias abre uma nova linha; a regra recalculada sobre a COTAHIST reproduz 713 das 715 linhas da aba para as 337. Os pregões do mesmo ticker e ISIN em situação especial ficam fora dessas janelas, embora sejam o mesmo papel:
- BDI 05 (sancionadas), 06 (concordatárias), 07 (recuperação extrajudicial) e 08 (recuperação judicial);
- BDI 58 ("Outros").

Bastava uma cotação fora da janela para excluir a companhia. As 64.019 cotações fora das janelas têm todas ticker e ISIN de um papel da própria companhia, e nenhum identificador pertence a outra companhia. As 277 não têm nenhuma.

**Reavaliação** (`data/research/round14/reavaliacao_60.csv`):

| Classe | Companhias | Decisão |
|---|---:|---|
| Limite da janela: o mesmo papel em situação especial | 51 | recuperar |
| Cotação isolada (Tecblu: um negócio a 10 vezes o último preço, descartado) | 1 | recuperar |
| Só BDI 58 (Energisa MT, Gol, CCX, CPFL Renováveis, Azul) | 5 | recuperar, com alerta (decisão do pesquisador) |
| Continuidade econômica e acionária | 3 | PRIO Forte só de 31/03/2015 a 06/01/2023; Advanced Digital Health e Fictor continuam excluídas |

São **58 recuperadas** e 2 ainda excluídas. As janelas revisadas (`intervalos_revisados.parquet`) seguem a mesma regra com os BDI 02, 05, 06, 07, 08 e 58 do mesmo ticker e ISIN e não mudam nenhuma janela das 277.

**Arquivos:**
- `data/research/round14/selecao_335.parquet`: a seleção lida pelas rodadas da v10g, com as 277 idênticas a `empresas_277.parquet` e as 58 no mesmo esquema;
- `data/research/round14/universo_v9.parquet`: as 337, com `included` atualizado e a decisão da reavaliação.

**Resultado:**
- **Painel v10g:** 17.801 observações de 335 companhias, das quais 3.236 novas; todas as 58 recuperadas têm linhas. As colunas das 14.565 observações das 277 são idênticas às da v10f.
- **Base didática v9:** 47 das 58 recuperadas têm linhas, num total de 1.281. A PRIO Forte só entra com a data de formação e a janela de retorno dentro do período confiável. A cobertura de cada companhia do universo de 337, inclusive das que ficam sem linhas, está em `cobertura_empresas.csv`, na pasta da base.

**O que muda para as 58:**
- **Como nas 277:** identidade CVM/CNPJ confirmada, pelo menos 5 anos de ITR e DFP, nenhuma financeira.
- **Cotações:** dentro das janelas revisadas da round14, e não das janelas da aba. Os preços seguem a política v2, com o BDI 58 aceito como o mesmo papel e com alerta; as 277 mantêm a política v1 e as séries da v8.
- **Contabilidade:** sem mapeamentos contábeis curados, regras documentais revisadas, evidência de precisão nem quebras contábeis catalogadas; os controles contábeis são os automáticos.
- **Perfil:** muitas estão em recuperação judicial, várias com patrimônio negativo. Na base didática, a média winsorizada de PL/ativo é de 42,5% na v8, 31,2% na v9 e −29,6% só nas recuperadas. MMX, Brasil Pharma e Tecnosolo constam como massa falida e entram pela mesma regra, com o alerta de situação especial.
