# Formação v12.4 (18/10/2026)

A formação v12.4 é a [formação v12.3](../formacao_v12_3_20261018/LEIA_ME.md) com três correções nas variáveis de mercado e a safra nova dos fatores NEFIN.
- Configuração: [formacao_v12_4.json](formacao_v12_4.json), gerada por [preparar_formacao_v12_4.py](preparar_formacao_v12_4.py) e herdando da v12.3.
- Painel contábil: o mesmo v12.
- A v12.3 fica preservada.

**Como rodar** (da raiz, no ambiente P314):
```
python data/research/ff3_capitalizacao_v12_4_20261018/corrigir.py
python data/audits/formacao_v12_4_20261018/preparar_formacao_v12_4.py
cd data/audits/formacao_v12_4_20261018 && python -m marketdata formation formacao_v12_4.json && cd -
python data/audits/formacao_v12_4_20261018/comparar_formacao_v12_4.py
```
O argumento opcional 3 ou 10 de `preparar_formacao_v12_4.py` gera as variantes de limiar em `variantes/limiar_<n>pp`. Use `MKL_THREADING_LAYER=sequential` no ambiente.

## Correções necessárias

### 1. Ponta do retorno comprovada pela B3 (`endpoint_b3_trades`)

**O erro:** o retorno trimestral exige negócio nas duas pontas. Até a v12.3, "negócio" era volume positivo no Yahoo.
- O Yahoo ajusta preço e volume pelos grupamentos posteriores. Na PDG (grupamentos de 2017 e 2019), o volume de 2013 a 2016 aparece arredondado para zero, embora a COTAHIST registre negócios nesses pregões.
- O mesmo vale para Viver, FICA e Inepar, inclusive os negócios do segmento de recuperação judicial (BDI 08), que são negociação regular.

**A regra:** a ponta conta como negociada quando há volume positivo no Yahoo ou negócio do mesmo papel, no mesmo pregão, nos volumes da B3 (`inputs.liquidity_volumes`).
- O preço e o retorno continuam os do Yahoo, pela série ajustada comparável.
- Nada é preenchido.
- As colunas novas `entry_traded_b3_3m` e `exit_traded_b3_3m` marcam a ponta comprovada só pela B3.

**Efeito:** 55 linhas da formação passam de `observed_without_volume_at_endpoint` para `observed`: PDG 45, Viver 6, FICA 2, Inepar 1 e Recrusul 1 (RCSL4, 12/2012; [pontas_b3_v12_4.csv](pontas_b3_v12_4.csv)).

### 2. Momento e beta só com janelas encerradas na formação (`event_corrections.known_at_formation`)

**O erro:** a correção de eventos (v12.2) podia usar, numa formação, uma janela de evento que só terminava depois dela. Era informação ainda não disponível.

**A regra:** cada formação usa só as janelas com saída até a própria data.

**Efeito:** 126 linhas com sinal alterado só por isso, e mais 8 em que esta causa e a do item 3 coincidem.

### 3. Capitalização das classes pelas units (regra 0c, [capitalização v12.4](../../research/ff3_capitalizacao_v12_4_20261018/corrigir.py))

**O erro:** nos meses em que só a unit negocia, o FF3 deixava o valor de mercado nulo, embora as quantidades de ON e PN estejam documentadas. É o caso de Taesa, Alupar, Santos Brasil e Somos.

**A regra:** cada ação passa a valer o preço da unit dividido pelo número de ações por unit, com evidência por companhia na docstring do script.

**Efeito:**
- 179 meses preenchidos ([tabela](../../research/ff3_capitalizacao_v12_4_20261018/correcoes_capitalizacao_v12_4.csv));
- `market_value` muda em 58 formações.

**Ressalva:** na Alupar, o valor fica cerca de 10% abaixo do implícito nas classes, porque a ON negocia acima de unit/3.

## Escolhas metodológicas

### 4. Sucessões documentadas no beta e no momento (`signal_successions`)

As sucessões de papel documentadas na v12.1 (`sucessoes_liquidez_v12_1.csv`, como Ambev antiga → Ambev, AES Tietê → AES Brasil e IMC → nova IMC) passam a emendar os retornos mensais do papel antecessor antes da data da sucessão.
- Antes, o histórico da sucessora começava do zero.
- A coluna `beta_months_predecessor` conta os meses emprestados.

**Efeito:** 142 linhas com sinal alterado. No total das causas 2 e 4, 57 momentos e 50 betas deixam de ser nulos, e nenhum valor passa a ser nulo.

### 5. Safra NEFIN de 18/10/2026 (decisão do pesquisador)

Os fatores de mercado passam a ser a safra [nefin_20261018](../../research/nefin_20261018/manifesto.json), que vai até 08/09/2026. A safra revisa a série SMB/HML inteira e o Rm−Rf desde 11/2021, por isso mudam os betas e os retornos ajustados por fatores de quase todas as linhas.
- **Ressalva:** as 208 linhas com saída em 30/09/2026 continuam sem cobertura de fatores, porque a safra termina antes.

## Trava contra a v12.3 ([trava_formacao_v12_4.json](trava_formacao_v12_4.json))

- **Retornos:** valores, preços e fontes idênticos; só mudam as marcas de negócio e o status, pela regra do item 1.
- **Painel:**
  - mesmas 18.299 linhas;
  - as colunas mudam só pelas causas acima;
  - cada linha de momento alterada tem causa classificada ([sinais_alterados_v12_4.csv](sinais_alterados_v12_4.csv)), sem nenhuma fora delas;
  - `market_value` muda só nos meses das units.
