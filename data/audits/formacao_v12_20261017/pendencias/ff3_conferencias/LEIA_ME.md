# Pendência: 16 conferências vindas do FF3

Formação v12, 17/10/2026. Nada fora desta pasta foi alterado. O projeto FF3 (pasta irmã "Trabalho Fama 3 Fatores") só foi lido.

## Origem

A medida D de [medir_impacto.py](../../../melhorias_20261016/impacto/medir_impacto.py) só contou as conferências em `resultados.json` (chave `D_correcoes_de_insumo_ff3`). Só as 2 janelas com provento tinham CSV.

[conferir.py](conferir.py) refaz as três listas pelas mesmas regras, agora contra a base v11.4:
- 110 ligações de continuidade no FF3. São 90 de empresas da base e 78 já conhecidas na formação, o que deixa **12 continuidades**.
- **2 janelas com provento** do FF3 dentro.
- 26 meses de junção sem razão provada, que tocam **2 janelas**.

Os números batem com os da v11.3.1. Um número mudou: os "códigos fora das coletas" eram 88 e agora são 32. As coletas da v11 e da v12 entraram depois.

## Resultado

| Veredito | n | Linhas da base v11.4 afetadas |
|---|---|---|
| sem_efeito | 13 | 0 |
| corrigir | 1 | +1 (condicionada) |
| marcar | 2 | até +5 (Somos) e até +2 (Sinqia), só com mudança de linhagem |

Cada conferência está em [conferencias_ff3.csv](conferencias_ff3.csv), com o que o FF3 diz, o que os dados daqui dizem, os números e a justificativa. O resumo está em [resultado.json](resultado.json).

### Proventos (2, sem_efeito, as duas na base)

São as janelas da Contax CTAX11 de 30/09/2014 e de 31/03/2015.
- O FF3 consultou a B3 pelo código atual do emissor (ATMP). A coleta daqui, `eventos_b3_recuperadas_20261003`, consulta pelo código histórico (CTAX).
- Os eventos são idênticos: UNT, R$ 1,141430892 com ex em 08/12/2014 e R$ 0,362237497 com ex em 04/05/2015.
- Os dois já estão na série `CTAX11.B3`.
- O retorno recalculado pela COTAHIST (fator 1 − D/fechamento anterior ao ex) é igual ao da base: −13,9073 % e −28,4035 %.

### Junções (2, sem_efeito, as duas na base)

- **Veste, VSTE3, 31/12/2022.** LLIS3 passa a VSTE3 em 09/02/2023.
  - O FRE 2022 traz um grupamento de 8:1, aprovado em 14/12/2022 (848.591.865 → 106.073.983 ações).
  - O Yahoo aplica o mesmo fator.
  - Pela COTAHIST: 16,00 / (1,85 × 8) − 1 = 8,1081 %, igual à base.
  - Observação: a entrada (LLIS3 em 02/01/2023) é um pregão do BDI 07.
- **Azul, AZUL3, 31/03/2026.** AZUL53 passa a AZUL3 em 20/04/2026.
  - A B3 registra um grupamento de 150.000:1 (fator 0,0000066667, data com 17/04/2026).
  - A correção documental da v11.2 (E10) já usa esse fator: R$ 0,000231 × 150.000 = 34,65 na entrada.
  - O retorno, −32,5531 %, não muda.
  - A razão do FF3 (7,04e-6) é só uma estimativa pelo preço.

### Continuidades (12)

| Ligação do FF3 | Veredito | Motivo |
|---|---|---|
| ELPL6 → ELPL4 (2010) | sem_efeito | Fica antes do calendário da formação. |
| ATOM3 → FICT3, FICT3 → FASA3, INET3 → ATOM3 | sem_efeito | Ficam fora do período confiável da Fictor (E12: de 30/06/2020 a 10/12/2024). A sucessão ATOM3 → FICT3 foi recusada por decisão. |
| CELP6 → EQPA6 | sem_efeito | A formação usa a ON (EQPA3). |
| NEOE3B → NEOE3 | sem_efeito | O código antigo teve 1 pregão, antes do IPO. |
| GLOB3 → VVAR3, NUTR3M → NUTR3, MLFT3 → JPSA3 | sem_efeito | Mesmo com a ligação, a presença fica abaixo de 0,95 em todas as formações afetadas (de 0,16 a 0,84). |
| **LIQO3 → ATMP3** (24/03/2020) | **corrigir** | Ver abaixo. |
| **ABRE11 → ABRE3** (26/09/2014) | **marcar** | Ver abaixo. |
| **SNSL3M → SNSL3** (03/02/2014) | **marcar** | Ver abaixo. |

**Contax, 31/12/2019 (corrigir, condicionada):** [correcoes_propostas.parquet](correcoes_propostas.parquet), uma linha `documental`.
- **Documento da troca:** a renomeação 1:1 está no comunicado 746095, de 17/03/2020. É o mesmo arquivo, com o mesmo sha256, no E08 daqui e no FF3.
- **Por que estava suspensa:** o E10 refutou a correção desta janela só porque a saída não tinha negócio no LIQO3 (o último pregão foi 23/03/2020). Com a ligação, a saída é o ATMP3 em 31/03/2020.
- **Cálculo:**
  - entrada: LIQO3 a R$ 8,92 em 02/01/2020;
  - saída: ATMP3 a R$ 5,40, mais 7,3397468716 direitos LIQO1 a R$ 0,01 (05/02/2020).
- **Retorno:** de suspensa para **−38,6390 %** (sem o direito, −39,4619 %; Ibovespa −38,42 %).
- **Na v11.4:** a linha só sai por `return_suspended`; os demais filtros passam. Efeito: **+1 linha**.
- **Precedente:** o E20-02 da v11.2 (ELPL4 → ELPL3). Aquela janela também estava `adjusted_close_missing_at_endpoint` e foi corrigida porque a saída existia no código sucessor documentado.
- **Tipo `documental`, e não `succession_documental`:** a saída inclui o direito LIQO1. É o mesmo caso da Azul de 31/03/2026, que tem sucessão e direito e é `documental`.
- **Ao aplicar:** a linha **substitui** a `suspend` desta chave em `correcoes_retorno_v12.parquet` (não é anexada). O `verificar.py` vale antes da integração: depois dela, `chave_na_v12_como_suspend` fica falso.
- **Duas condições para o pesquisador:**
  - O ATMP3 só negociou no BDI 07 (`fora_do_lote_padrao.csv` da revisão v11.1 dá 07 e 08 de 2020 a 2025). Ele não está em `candidatos_brutos_v12.csv` nem em `descartados_v12.csv`. A entrada LIQO3 também é BDI 07: as duas pontas estão no mesmo regime.
  - O direito fechou no piso de R$ 0,01, com banda de 0,82 pp. Está abaixo de 1 pp, o que a regra do E10 aceita, mas é um caso de "direito no piso".
- **Verificação:** [verificar.py](verificar.py) e [verificacao.json](verificacao.json).
  - O retorno recalculado pela COTAHIST e pelo texto do aviso é igual.
  - O esquema é igual ao de `correcoes_v11_2.parquet` e ao da v12.
  - `apply_return_corrections`, com strict, deixa a janela `observed` com o retorno proposto. As outras janelas da Contax não mudam.

**Somos, ABRE11 → ABRE3 (marcar, até +5 linhas):**
- **O que mudou na troca:** as units foram extintas e as PN convertidas em ON 1:1. Está no FR de 08/09/2014 (E08). O FR não diz a composição da unit.
- **30/06/2014 (sem saída hoje):** o preço indica 3 ON por unit (razão 2,914 na troca). Com 3, o retorno seria +11,10 %. Fica como sensibilidade até haver documento da composição.
- **30/09/2014 a 30/06/2015 (4 formações):** hoje são `history_incomplete`. Com a linhagem ABRE11 → ABRE3 → SEDU3, a presença é 1,00, a contabilidade é usável e o retorno não cruza a troca. Elas dependem só de a v12 aceitar a linhagem entre classes (UNT → ON) nos candidatos. Não é uma correção de retorno.

**Sinqia, SNSL3M → SNSL3 (marcar, até +2 linhas):**
- É o mesmo ISIN: troca do Bovespa Mais para o segmento principal.
- Com a ligação, 30/09 e 31/12/2014 passam na liquidez (0,976 e 1,000).
- Pela maturidade (4 datas elegíveis anteriores), essas duas não entram, mas fariam 31/03 e 30/06/2016 entrarem. É uma estimativa.
- Também depende de linhagem nos candidatos da v12.

## Incertezas

- Dos 88 códigos de eventos do FF3, só foram conferidos os emissores com janela na base (3). Que os demais sejam também códigos atuais é uma inferência.
- **Sinqia:** o ganho por maturidade foi estimado fora do programa. A regra `formation_eligible` com mínimo de 4 está em `config_used.json` da v11.4.
- **Somos:** para as 4 formações, a cobertura da série B3 ligada não foi medida. A série SEDU3.B3 começa em 26/09/2014.
- **Fora das 16 (achado ao conferir):** JPSA4 → JPSA3 (Iguatemi, 31/12/2017 sem saída, e 2018 `history_incomplete`) foi tratada e não ligada no E19/E20.

## Como rodar (da raiz)

```
PYTHONUTF8=1 python data/audits/formacao_v12_20261017/pendencias/ff3_conferencias/conferir.py
PYTHONUTF8=1 python data/audits/formacao_v12_20261017/pendencias/ff3_conferencias/verificar.py
```
