# Base didática v11.4: marcas de qualidade e cenários novos (16/10/2026)

A v11.4 é a [base v11.3.1](../mestrado_didatico_v11_3_1_20261016/LEIA_ME_BASE_DIDATICA_V11_3_1.md) com marcas de qualidade dos dados, cenários novos e o dicionário completo.

**A amostra principal não muda:**
- 9.211 observações de 307 empresas;
- amostra comum de 9.023 / 304;
- todos os valores das colunas da v11.3.1 iguais.

Mudam só:
- colunas novas no fim da base;
- linhas novas no fim de `sensibilidade`;
- entradas novas no dicionário;
- três arquivos novos.

A estimação e a comparação básico × ampliado saem idênticas às da v11.3. As versões anteriores continuam intactas.

## Marcas de qualidade

Cada marca é uma coluna booleana com nome curto no Gretl e o cenário `sem_<marca>` em `sensibilidade.csv` e em `restricoes_gretl.inp`. **Nenhuma exclui linhas da amostra principal.**

| Marca (Gretl) | Regra | Linhas | Empresas | Cenário sem a marca |
|---|---|---:|---:|---:|
| `escala_suspeita` (`scale_alert`) | Ativo mais de 200 vezes acima ou abaixo da mediana da companhia no painel de fundamentos v11.2 | 0 | 0 | 9.211 |
| `preco_abaixo_1` (`price_lt_1`) | Fechamento bruto de entrada abaixo de R$ 1 | 170 | 38 | 9.018 |
| `volume_baixo` (`low_volume`) | Volume financeiro médio diário abaixo de R$ 100 mil | 511 | 72 | 8.646 |
| `patrimonio_negativo` (`neg_equity`) | Patrimônio líquido total negativo | 710 | 56 | 8.472 |
| `salto_ativo` (`asset_jump`) | Ativo mais de 3 vezes maior ou menor que o do ano anterior, sem quebra de comparabilidade documentada | 42 | 13 | 9.146 |
| `entrega_atrasada` (`late_filing`) | Demonstração nova com mais de 180 dias entre a referência e a formação | 48 | 27 | 9.152 |
| `receita_negativa` (`neg_revenue`) | Receita dos últimos 12 meses negativa | 12 | 2 | 9.199 |
| `primeira_versao_ausente` (`first_missing`) | A primeira versão entregue do documento não está nos dados abertos | 1.085 | 248 | 7.910 |

Como ler:
- **Escala:** no painel de fundamentos há 70 linhas de 21 empresas com o erro de cerca de 1000x em ITR. Nenhuma está na amostra principal, porque outros filtros já as retiram. A marca fica como trava: se uma linha dessas entrar numa versão futura, o portão de qualidade recusa a entrega.
- **Os cenários refazem a maturação:** cada cenário roda a preparação inteira, com quatro observações anteriores utilizáveis. Por isso perde um pouco mais que as linhas marcadas (`sem_salto_ativo`: 65 linhas a menos para 42 marcadas). Os filtros `smpl` do Gretl só retiram as linhas marcadas.
- **Preço de entrada:** é o do primeiro pregão da janela, posterior à formação. O tique mínimo pesa no retorno de papéis de centavos.
- **Primeira versão ausente:** o dado aberto da CVM guarda só a versão sobrevivente do documento. O valor usado pode ser de uma reapresentação posterior à formação.

## Setor do FCA na data

Duas colunas novas:
- `setor_fca_na_data`: setor de atividade do último FCA recebido pela CVM até a data de formação;
- `macrossetor_fca_na_data` (Gretl: `macro_fca`): o macrossetor desse setor.

As colunas `sector` e `macro_sector` continuam as do cadastro atual.

**Divergências:**
- em 580 linhas, de 33 empresas, o setor do FCA vigente difere do cadastro; em 243, muda o macrossetor;
- 18 linhas não têm FCA até a data.

A diferença se concentra em holdings ("Emp. Adm. Part.") e em reclassificações.

**Regras de mapeamento:**
- Três etiquetas de holding que o mapa de macrossetores da v11.3.1 não tinha seguem a regra das demais: a holding de um setor fica no macrossetor do setor.
- "Cooperativas" não é setor de atividade; aparece numa única linha de 2011, da BR_CVM_020770. O macrossetor dessa linha vem do setor do cadastro.

Para efeitos de setor só com a informação disponível na data, use `macro_fca` no lugar de `macro_sector`.

## Estado do teste de provento repetido

A coluna `provento_repetido_na_janela` da v11.3.1 continua igual. A coluna nova `provento_repetido_estado` separa o que o nulo daquela coluna misturava:

| Estado | Linhas | Significado |
|---|---:|---|
| `nao_se_aplica` | 7.728 | Retorno fora da série B3; o teste da v9 só vale para ela |
| `sem_repeticao` | 1.307 | Janela da série B3 testada na v9, sem repetição |
| `nao_testado` | 149 | Janela da série B3 posterior à v9; os alertas da v11 não refizeram o teste |
| `codigo_duplo` | 17 | Classe encontrada pelo teste da v9 |
| `inconclusivo` | 10 | Classe encontrada pelo teste da v9 |

## Cenários com linhas adicionais

Dois cenários acrescentam linhas à amostra principal, em vez de retirar. As linhas estão em `cenarios_linhas_adicionais.parquet/.csv`, com os nomes de `base_principal`:
- **regressoras:** as da formação, winsorizadas com os limites desta base e NA onde não são admissíveis;
- **retorno:** a hipótese do cenário, sem winsorização, porque recortá-lo desfaria a hipótese.

| Cenário | Linhas adicionadas | Observações | Retorno médio com as linhas (%) |
|---|---:|---:|---:|
| `deslistagem_menos_30` | 46 | 9.257 | 2,73 |
| `deslistagem_menos_100` | 46 | 9.257 | 2,38 |
| `e10_limite_inferior` | 37 | 9.248 | 3,11 |
| `e10_limite_superior` | 37 | 9.248 | 3,17 |

O retorno médio da amostra principal é de 2,90%.

**Deslistagem:** é a primeira janela depois da última linha da companhia na principal em que a demonstração e o papel passam em todos os filtros da formação, mas o retorno falta por falta de preço num extremo. Nenhuma janela posterior da companhia tem retorno. A regra é a da medida H do [relatório de impacto](../../audits/melhorias_20261016/RELATORIO_IMPACTO.md).

**E10:** são as subscrições suspensas pelo tema E10 que só perdem o retorno (56) e cuja janela é a mesma da reconstrução (53). Destas, 37 têm os dois limites:
- inferior: direitos sem valor;
- superior: direitos pelo preço observado, ou a um tique quando o direito fechou no piso.

## Dicionário, CSV e portão de qualidade

- **Dicionário completo:**
  - de 151 para 270 entradas;
  - toda coluna da base e do Gretl tem descrição: as 16 colunas do Gretl e as 108 da base que a v11.3.1 exportava sem descrição;
  - as colunas de metadados de uma regressora documentada (`_known_at_signal`, `_admissible`, `_routes` etc.) são descritas pela regra do sufixo (chave `dictionary_complete`).
- **CSV:** `observacoes_auditadas` e `estado_empresa_data`, as duas tabelas grandes de auditoria, ficam só em Parquet (chave `csv_outputs`). As demais continuam também em CSV.
- **Portão de qualidade:** em [qualidade/qualidade.json](qualidade/qualidade.json), com situação "alerta" e nenhuma falha (detalhe em [data/audits/qualidade_20261016](../../audits/qualidade_20261016/LEIA_ME.md)).
  - As checagens da base passam: chaves, ordem das datas, janelas sem sobreposição estrita, regressoras recalculadas pelos componentes, limiares, valores finitos, contagens, dicionários completos e escala.
  - Os alertas são para leitura: escala e dicionário do painel inteiro, e 1.516 retornos (16,5%) com uma fonte só.
  - No registro do portão, o retorno diário do projeto Fama 3 Fatores confirma, em até 1 p.p., 1.341 das 1.344 janelas de fonte única que ele cobre.

## Verificações

- **[Trava v11.3.1 → v11.4](trava_v11_4.json):**
  - mesmas linhas, na mesma ordem, em `base_principal`, `observacoes_auditadas` e `base_gretl`, com todas as colunas antigas idênticas e só as colunas novas esperadas;
  - as linhas antigas de `sensibilidade` idênticas e só os 12 cenários novos no fim;
  - as entradas antigas do dicionário idênticas;
  - `restricoes_gretl.inp` da v11.3.1 é o começo do da v11.4;
  - todas as outras tabelas idênticas.
- **Gretl:** `abrir_no_gretl.inp` roda sem erro; as contagens da v11.3.1 são iguais e há 8 contagens novas, uma por marca ([saida_gretl.txt](saida_gretl.txt)).
- **Estimação e mesma amostra:** `data/audits/estimacao_v11_20261004/v11_4` e `v11_4_mesma_amostra` são byte a byte iguais aos da v11.3, salvo o caminho da base no `resumo.json`.
- **Mínimo de 20:** [impacto_minimo_20](../../audits/didatico_v11_4_20261016/impacto_minimo_20.json) igual ao da v11.3.
- **Testes:**
  - as regras novas têm testes com dados sintéticos (`tests/test_v9_execute.py::test_v11_4_quality_keys_add_columns_scenarios_and_rows_without_changing_the_sample`, `tests/test_sector_history.py`, `tests/test_research_gate.py`);
  - sem as chaves novas, as bases v4 a v11.3.1 se reproduzem idênticas (travas de regressão).

## Planilha de leitura

[BASE_ESTUDO_MESTRADO_v11_4.xlsx](../../../BASE_ESTUDO_MESTRADO_v11_4.xlsx) tem o desenho da planilha da v11.3, mais:
- as marcas na aba Base e no Dicionário;
- os cenários novos;
- a aba Qualidade: o portão, as marcas, as fontes do retorno e os cenários com linhas adicionais.

## Reproduzir

```powershell
$env:MKL_THREADING_LAYER = "sequential"; $env:PYTHONHASHSEED = "0"
& $py data/audits/didatico_v11_4_20261016/gerar_config_v11_4.py
& $py -m marketdata prepare-estimation examples/prepare_didactic_panel_v11_4.json
& $py data/audits/didatico_v11_4_20261016/gerar_abrir_no_gretl_v11_4.py
cd data/exports/mestrado_didatico_v11_4_20261016; & "C:\Program Files\gretl\gretlcli.exe" -b abrir_no_gretl.inp > saida_gretl.txt; cd ../../..
& $py data/audits/didatico_v11_4_20261016/trava_v11_4.py
& $py data/audits/estimacao_v11_20261004/estimar.py data/exports/mestrado_didatico_v11_4_20261016 data/audits/estimacao_v11_20261004/v11_4
& $py data/audits/estimacao_v11_20261004/comparar_mesma_amostra.py data/exports/mestrado_didatico_v11_4_20261016 data/audits/estimacao_v11_20261004/v11_4_mesma_amostra
& $py data/audits/didatico_v11_4_20261016/impacto_minimo_20_v11_4.py
& $py data/audits/qualidade_20261016/rodar_portao.py
& $py data/audits/didatico_v11_4_20261016/gerar_excel_estudo_v11_4.py
```

A configuração [prepare_didactic_panel_v11_4.json](../../../examples/prepare_didactic_panel_v11_4.json) herda da v11.3.1 (`extends`) e só acrescenta as chaves novas e os insumos:
- o painel de fundamentos v11.2;
- os FCA de 2010 a 2026;
- os alertas e retornos da v9;
- as reconstruções do E10.
