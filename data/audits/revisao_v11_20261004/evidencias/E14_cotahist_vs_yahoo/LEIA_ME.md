# E14: COTAHIST × Yahoo (presença da liquidez e pontas do retorno)

Mede o efeito da regra "a COTAHIST prevalece sobre o volume do Yahoo" contra a formação v9 congelada, sem mudar o código do projeto (contraponto 2 do `docs/pesquisa/PLANO_V11.md`).

## Recomendação

- **Na principal entra só a presença (a)**, medida pela COTAHIST, com BDI unificado em v2 (02/05/06/07/08/58) para as 335 companhias. O negócio nas pontas continua sendo exigido na fonte do preço: o Yahoo, ou a série B3 para quem não tem Yahoo.
  - Base: 8.679 → 8.827 linhas (+151, −3). Outras 16 linhas incluídas trocam de papel; há 22 trocas de papel em 8 companhias, 11 delas da Braskem (BRKM5 → BRKM3).
- **A regra completa (a + b) vira cenário.** Ela leva a base a 8.886 linhas com v2 (+209, −2).
  - Nas pontas que só a COTAHIST valida, o preço do Yahoo está parado ou diverge da B3: 8 das 15 pontas da parte (b) e 19 das 97 pontas das linhas acrescentadas.
  - Para virar principal, ela precisaria do preço da B3 na ponta.

## Por quê

- **Ganhos:** todos vêm de pregões em que o Yahoo tem barra com volume 0 e a B3 registrou negócio. São 11.865 pregões em 266 símbolos, 84% deles em 2011–2016.
  - Nesses pregões, o fechamento do Yahoo fica parado enquanto o da B3 muda em 49% dos casos; no controle, em 0,19%.
  - No PDG falta só o volume: o preço confere.
- **Perdas com v2:** 3 linhas candidato-data. Duas são do VLID3 (lacuna de linhagem: ABNB3 em 2010). Uma é do WHRL3: volume repetido pelo Yahoo deixa a presença em 0,948.
  - Com a política por grupo, 5 das 7 perdas da regra completa são do BDI 58 (TASA4 e PRIO3).
- **Sentido inverso (Yahoo com volume, COTAHIST sem negócio):** 453 pregões, por fracionário, data deslocada, BDI 58, o antecessor ABNB3 e 125 pregões sem nenhum registro na B3. Nenhuma ponta é afetada.

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `resultado.json` | Síntese no formato da revisão, com pendências |
| `resumo.json` | Todos os números, verificações e sha256 dos insumos |
| `medir_e14.py` | Medição principal: reproduz a v9 (6 portões) e mede (a), (b) e a+b com a política de BDI por grupo |
| `verificar_inverso.py` | Confere na COTAHIST bruta (ZIPs oficiais) os pregões do sentido inverso |
| `medir_e14_adendo.py` | Variantes de BDI, teste de preço parado do Yahoo e decomposição dos ganhos |
| `medir_e14_recomendada.py` | Regra recomendada: só a presença, com BDI por grupo e com v2 |
| `consolidar_e14.py` | Gera `resumo.json`, `resultado.json` e as tabelas por companhia e por data da regra recomendada |
| `ref/formation_panel_v9.py` | Módulo da formação v9 congelado (sha256 do manifesto) |
| `tabelas/` | Tabelas da medição (ver abaixo) |

Tabelas principais em `tabelas/`:

- `regra_recomendada_linhas.csv`, `regra_recomendada_por_companhia.csv`, `regra_recomendada_por_data.csv`
- `linhas_companhia_data.csv`: todas as 16.985 linhas companhia-data, com todos os cenários
- `liquidez_candidatos.parquet` e `liquidez_muda_candidatos.csv`
- `variantes_bdi_*.csv`
- `base_ganhos_decomposicao.csv`
- `preco_yahoo_parado_*.csv`, `pontas_*.csv`
- `sentido_inverso_*.csv`, `pregoes_divergentes*`

## Como rodar

Rode da raiz do projeto, com `PYTHONUTF8=1`, nesta ordem:

1. `medir_e14.py`
2. `verificar_inverso.py` (com `PYTHONPATH=.`)
3. `medir_e14_adendo.py`
4. `medir_e14_recomendada.py`
5. `consolidar_e14.py`

O adendo passou de 5 GB; rode-o sozinho. A regra recomendada fica em cerca de 2,5 GB. Nenhum script usa a rede.
