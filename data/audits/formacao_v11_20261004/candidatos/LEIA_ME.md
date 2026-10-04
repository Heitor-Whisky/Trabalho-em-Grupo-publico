# Candidatos de instrumento da formação v11: os da v9 mais os das 32 companhias novas (04/10/2026)

Fase 4 do [plano v11](../../../../docs/pesquisa/PLANO_V11.md): dados de mercado das 32 companhias que a aba de referência tinha excluído por histórico ([round15](../../../research/round15/motivos_v11.csv)). Script: [preparar_candidatos_v11.py](preparar_candidatos_v11.py), cópia adaptada do [script da v9](../../formacao_v9_20261003/candidatos/preparar_candidatos_v9.py) (etapa 7c, as 58). A GOL (GOLL54) e a Azul não são tratadas aqui.

## O que foi feito

1. **Candidatos de base** (`base`): `normalize_candidates` sobre a aba Tickers com as janelas da **própria aba**, como nas 277. Cobertura de 2011-01-03 a 2025-12-30 e tolerância padrão (5 dias).
   - 37 linhas da aba para as 32 companhias; nenhuma descartada pela regra.
   - **Conferência:** nenhum pregão da COTAHIST (BDI 02, 05, 06, 07 e 08, política v1) entre 2011 e 2025 cai fora das janelas da aba ([fora_das_janelas_v11.csv](fora_das_janelas_v11.csv), vazio).
2. **Exclusão do SMLE3** ([descartados_v11.csv](descartados_v11.csv)). A aba atribui o SMLE3 à Smiles Fidelidade (CVM 024252), mas o papel pertencia, de 29/04/2013 a 20/10/2017, à Smiles S.A. (CVM 023140, outro CNPJ). A Smiles S.A. teve o registro cancelado em 01/07/2017, por incorporação. A Smiles Fidelidade só tem registro desde 10/10/2017 e negocia como SMLS3 a partir de 23/10/2017. Fonte: cadastro da CVM, `cad_cia_aberta_20261004.csv` da evidência E11.
3. **Sucessões da aba** ([sucessores_propostos_v11.csv](sucessores_propostos_v11.csv)). `propose_successors` encontra 3 pares, todos com 1 pregão entre os negócios. A evidência mecânica vem da COTAHIST à vista local, e a documental da E11.

   | Par | ln do salto | Decisão |
   |---|---:|---|
   | LVTC3 → WDCN3 (Livetech/WDC Networks, fato relevante de 18/09/2025) | 0,019 | aceita (`planilha_sucessao`) |
   | MEGA3 → SRNA3 (Omega/Serena, AGE de 01/12/2023) | −0,076 | aceita (`planilha_sucessao`) |
   | SMLE3 → SMLS3 | −0,020 | **recusada**: liga emissores diferentes |

4. **Renomeações pelo Yahoo** (`renomeacoes`, [renomeacoes_propostas_v11.csv](renomeacoes_propostas_v11.csv)). Cinco papéis negociados em 2025 não têm série no Yahoo: KRSA3, TRAD3, CLSA3, PORT3 e SRNA3.
   - **TRAD3:** a busca pelo ISIN antigo achou ECOM3.SA (Economatica S.A., mesmo emissor e classe, troca de código em 07/07/2026). O último pregão do TRAD3 é 06/07/2026 ([fins_em_2026_v11.csv](fins_em_2026_v11.csv)).
     - Pela regra das 277, a linhagem TRAD3 → ECOM3 é aplicada na segunda execução do passo `base`, com o método `yahoo_isin`. Na v6 a mesma regra aceitou ODPV3 → SAUD3, troca de 05/2026, também posterior à aba.
     - É uma decisão reversível de uma linha. Para desfazê-la, marque `validated = nao` no arquivo de propostas e refaça `base`, o pedido, as séries e `final`.
   - **SRNA3:** o nome só achou um fundo (Enduro Serena FIM), que não foi aceito.
   - **Os demais:** sem candidato.
5. **Fonte de preço** (`final`, regra da v8). Yahoo quando o símbolo `.SA` tem barras na [coleta consolidada](../../../research/precos_yahoo_v11_20261004/LEIA_ME.md); senão, a série `<ticker>.B3` das [séries B3 da v11](../../../research/serie_b3_v11_20261004/LEIA_ME.md).
   - As séries B3 foram construídas para os 34 candidatos, para conferir as janelas do Yahoo. Só as 15 usadas como fonte entram em `series_b3_sem_yahoo_v11.parquet`.

## Resultado

- **34 candidatos das 32 companhias:** 31 ON e 3 PN; 3 com antecessor; 19 com fim aberto; 3 censurados à esquerda.
- **Por fonte:**
  - 19 candidatos (19 companhias) usam o Yahoo;
  - 15 candidatos (13 companhias) usam a B3;
  - nenhuma companhia fica sem série.
- **Saídas:**
  - [candidatos_v11.csv](candidatos_v11.csv): os 610 candidatos da v9, byte a byte, seguidos dos 34 novos (644 candidatos, 367 companhias);
  - `series_b3_sem_yahoo_v11.parquet`: o arquivo da v9 intacto, seguido de 15 símbolos (12.928 pregões).
- **Conferências:**
  - prefixo de bytes igual ao `candidatos.csv` da v9;
  - `load_candidates` lê as 644 linhas;
  - as linhas da v9 no parquet são idênticas;
  - os pregões novos são iguais aos de `series_b3.parquet`;
  - nenhum SMLE3 nos candidatos.

  Os detalhes estão em [resumo.json](resumo.json) e [resumo_base.json](resumo_base.json), com os sha256 de insumos e saídas.

## Limitações

- **Oncoclínicas (ONCO3):** o Yahoo começa em 21/09/2021, 42 dias depois do início da validade (10/08/2021). Pela regra da v8, a companhia perde as datas anteriores, como PDGR3 na v9.
- **Quebras nas séries B3 usadas:**
  - 8 por subscrição ou cisão;
  - 3 por provento sem registro (BISA3);
  - 3 por evento em ações sem registro: grupamentos de BMTO3 e BMTO4 em 2015 e bonificação do PORT3 em 2022.

  Uma quebra interrompe as janelas que a atravessam.
- **Logs:** `base_1.log` é a primeira execução, antes da renomeação pelo Yahoo; `base_2.log` é a definitiva.
- **Coluna `observed_in_yahoo`** de `renomeacoes_propostas_v11.csv`: retrata o momento da busca, antes do pedido complementar. Por isso o ECOM3.SA aparece como `false`, embora tenha barras desde 28/07/2021.
- **Ordem de execução:** `base` → Yahoo → `renomeacoes` → `base` → pedido complementar → eventos → séries → `final`. Ela está no cabeçalho do script. O passo `renomeacoes` recusa rodar depois que as renomeações foram aplicadas.
