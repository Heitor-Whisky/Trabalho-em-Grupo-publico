# Curadoria dos 56 saltos de ativo que alcançam a base (v12)

Pendência de `docs/pesquisa/PENDENCIAS_PROXIMA_VERSAO.md`: "245 saltos de ativo sem curadoria, 56 alcançando linhas da base (181 linhas)". Nada fora desta pasta foi alterado.

## Origem dos números

- **Fonte:** `data/audits/revisao_v11_20261004/evidencias/E13b_eventos_comparabilidade_ampliacao/triagem_saltos_e13b.csv` (LEIA_ME do E13b, "Pendências da triagem v10g").
- **245:** saltos com `situacao_e13b = pendente` no painel v10g, com |Δln ativo| ≥ 0,40.
- **56:** desses, os que não se revertem no trimestre seguinte e têm linha incluída da base v9 no alcance.
- **181:** linhas incluídas distintas.
- `reproduzir_saltos.py` recalcula os três números com asserts.

## Dados usados

- **Ativos:** painel v12 (`data/exports/v12_20261017/painel_fundamentos.parquet`). Os 56 pares de ativo são iguais aos do v10g.
- **Alcance:** regras do E13 (`m13.bandeiras`), aplicadas à formação v12 (`formacao_v12_20261017/resultado/painel_formacao.parquet`).
- **Base:** a vigente é a v11.4 (`base_principal.parquet`), porque a base v12 ainda não existe.
  - 322 linhas da formação v12 ficam no alcance; 190 delas são linhas distintas da v11.4.
  - As 181 incluídas da v9 existem todas na formação v12 (o assert dá 0 ausentes) e continuam no alcance.
  - 7 dessas linhas já têm alerta em `alertas_comparabilidade_v12.csv`.
- **Meses de crescimento:** vêm de `revenue_growth_months` das `observacoes_auditadas` da v11.4. Para linhas fora da v11.4, vale o mês da referência (`m13.meses_crescimento`). As linhas de alerta usam a mesma regra.
- **Escopo dos valores:** consolidados, salvo a OGPar a partir do 1T15, que só tem o individual (`Individual herdado`; S02, S06, S10 e S30). Valores em R$ milhões.

## Evidência

- **Demonstrações (dados abertos):** ZIPs ITR/DFP locais de 2011 a 2026 (`data/research/round3/raw` e `data/raw/cvm`), lidos por `extrair_contas_locais.py`.
  - Saída: `contas_locais.parquet`; o caminho e o sha256 de cada ZIP estão em `zips_locais.json`.
  - Linhas lidas: BPA e BPP, DRE (impairment, operações descontinuadas), DFC (aquisição ou alienação de controladas, aumento de capital), DMPL e o comparativo publicado no documento seguinte.
- **Índice IPE:** cópias anuais do E08/E13, lidas só para leitura, sem filtro de assunto (`indice_ipe.py` → `ipe_saltos.csv`).
- **Documentos baixados do RAD:** 40 documentos em `fontes/`, cada um registrado em `fontes.json` (url, sha256, bytes, consulta e protocolo).
  - São 30 IPE e 10 pacotes ENET com notas explicativas, com ao menos 1,5 s entre pedidos.
  - O texto está em `textos/` (`baixar.py` e `extrair_textos.py` são cópias dos do E13b).
- **Mapeamentos:**
  - PRIO Forte (BR_CVM_027740): até 2023 os documentos estão no código da Dommo/OGX P&G (CVM 23493, mesmo CNPJ).
  - IMC: a predecessora é a IMC Holdings (BR_CVM_022438), incorporada em 01/12/2014.

## Regra de decisão (a do E13/E13b, sem mudança)

- **`quebra_comparabilidade`:** evento societário documentado que muda o perímetro consolidado, material pelo critério do E13 (contraparte ≥ 10% do ativo, ou |Δln| ≥ 0,10). Gera linhas de alerta.
- **`crescimento_real_sem_quebra`:** quer dizer "sem quebra societária". Inclui:
  - impairment, perdas e baixas em recuperação judicial;
  - aumento de capital, capital de giro e venda de ativo;
  - mudança de norma ou de política contábil.

  Não gera alerta (precedente do E13: Jereissati, CPC 19 R2). A coluna `classe_causa` separa `variacao_economica`, `aumento_capital`, `mudanca_base_contabil` e `outro`.
- **`sem_evidencia`:** a causa não foi documentada.
- **`nivel_evidencia`:** diz se a decisão se apoia em documento IPE, em notas explicativas ou só em linhas das demonstrações.

## Resultado

| Decisão | Saltos | Linhas da v11.4 no alcance* |
|---|---|---|
| quebra_comparabilidade | 8 | 22 |
| crescimento_real_sem_quebra | 47 (30 variação econômica, 8 aumento de capital, 6 mudança de base contábil, 3 outros) | 163 |
| sem_evidencia | 1 (OSX 3T21) | 5 |

\* Linhas distintas. Quando uma linha é alcançada por mais de um salto, fica com a decisão mais forte.

### Eventos com quebra (`alertas_curadoria_v12.csv`)

São 41 linhas: 37 com crescimento, 30 com nível e 21 na base v11.4. Todas têm `evento_conhecido_na_formacao = true`.

As contagens da base diferem por um motivo:

- O alcance do salto, medido na data de referência, dá 22 linhas da base; está em `n_linhas_base_v11_4_no_alcance_do_salto`.
- O alcance do alerta, medido na data econômica real, dá 21 linhas; está em `formacoes_base_v11_4`.
- A diferença é a OGPar 2015-12-31: a referência e o ativo de 12 meses antes já são posteriores à desconsolidação.

| Evento | Salto | Data econômica | Tratamento |
|---|---|---|---|
| CUR01 OGPar: perda de controle da OGX P&G (capitalização de créditos) | 3T14 | 30/09/2014 | desinvestimento; crescimento comparável (receita comparativa reapresentada, CPC 31) |
| CUR02 Azevedo & Travassos: aquisição da UPI Heftos | 4T21 | 14/12/2021 | aquisição |
| CUR03 Embpar: entrega das ações da Cotrasa Participações (redução de capital) | 3T23 | 18/09/2023 | desinvestimento |
| CUR04 Azevedo & Travassos: alienação da MKS | 3T25 | 23/09/2025 | desinvestimento |
| CUR05 Ambipar: aquisições do 2T21 (Centro Oeste, Disal, EMS e outras) | 2T21 | 01/06/2021 | aquisição |
| CUR06 Nexpe: cisão parcial da Credimorar e venda da UPI | 4T24 | 02/10/2024 | desinvestimento |
| CUR07 Brasil Pharma: Sant'ana e Big Benn | 1T12 | 10/02/2012 | aquisição |
| CUR08 IMC: incorporação da controladora IMC Holdings | 4T14 | 01/12/2014 | incorporação da controladora |

O esquema é o de `alertas_comparabilidade_v12.csv`: as mesmas 12 colunas, na mesma ordem, com booleanos em minúsculas e `origem = curadoria_v12`.

- As chaves existem na formação v12 e não se repetem no arquivo.
- As três linhas da Azevedo & Travassos de 2025-12-31 a 2026-06-30 já têm alerta do E13b (MKS e Congem, 20/02/2025). O montador junta as duas por "ou".
- O arquivo não está ligado a `montar_alertas_comparabilidade_v12.py`. Para entrar na base v12, falta acrescentá-lo como tema no montador.

## Pendências e incertezas

- **Mudança de base contábil sem alerta:** 20 linhas da base estão em `resultado.json`.
  - Casos: IFRS 16 na PRIO Forte e na OSX, remensuração do Porto do Açu, Bradespar (consolidação proporcional → holding), General Shopping (valor justo, CPC 23) e IGB (baixa retrospectiva do IR diferido).
  - O ativo médio e o ativo de 12 meses antes misturam bases nessas linhas. Pedem decisão do pesquisador.
- **Datas por julgamento:**
  - Embpar: o ITR 3T23 já registra a redução de capital, mas a AGE é de 18/10/2023 e a eficácia vem 60 dias depois.
  - Nexpe: data da cisão (02/10/2024), porque os ativos saem no 4T24; a venda foi homologada em 19/02/2025.
  - OGPar: data das condições cumpridas (30/09/2014). O ativo de 30/06/2014 da contraparte no painel (12.555 mi) é anômalo.
- **Atribuições sem documento narrativo:** ISA CTEEP 3T16 (compatível com a RBSE), PDG 4T23 e Inepar 2T25 (venda de 37,8% do Inhaúma FII contra a baixa de intangível).
- **OSX 3T21:** investimentos +897 mi sem causa documentada (`sem_evidencia`).
- **Fora desta pendência:** a perda de controle da OGX Maranhão/PGN, em 19/02/2014 (1T14, Δln −0,126), fica na faixa de 0,10 a 0,40, que não foi triada no v10g.
