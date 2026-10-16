# Painel de fundamentos v10g: a v10f mais as 58 companhias recuperadas (03/10/2026)

O painel v10g é o [painel v10f](../v10f_20261002/LEIA_ME_V10F.md) acrescido das 58 companhias recuperadas na [reavaliação da round14](../../research/round14/LEIA_ME.md). Antes, elas estavam excluídas por limites de intervalo de cotação. A etapa 7b do [plano da base v9](../../../docs/pesquisa/PLANO_BASE_V9_ADIADO.md) produziu este painel.

**Tamanho:** 17.801 observações de 335 companhias, com 398 colunas.
- **Novas:** 3.236 observações, de 2011 a 2026. Todas as 58 recuperadas têm linhas.
- **Reapresentado:** 19.121 linhas no painel reapresentado.

**Conferência das 277.** Todas as colunas das 14.565 observações das 277 são idênticas à v10f, inclusive as colunas reapresentadas e as do ICPC 09. A afirmação está no [entregar.py](entregar.py) e resultou em zero diferenças.

**Lacunas internas:**

| | Lacunas |
|---|---:|
| Na v10f | 23.468 |
| Das 277 na v10g | 23.468 |
| Das recuperadas | 7.249 |
| Sem causa mapeada | 0 |

**Trava contra a v10f** (`trava_vs_v10f.csv`). Há duas classes de falha, e ambas são esperadas:
- 58.320 chaves novas das recuperadas;
- 88 aumentos de contagem por variável e causa, cada um exatamente igual às lacunas internas das recuperadas com aquela variável e causa.

Não houve nenhuma falha inesperada.

## Como foi feito

- **Insumos contábeis das 58** ([data/audits/v10g_20261003](../../audits/v10g_20261003/LEIA_ME.md)): o mesmo método da v10b (DFP 2010) e da v10f (ITR 2026), aplicado a todos os anos. As linhas das 277 ficam intactas no início de cada arquivo.
- **Rodadas:** uma rodada das 335 companhias para cada variante (PIT, reapresentada com corte em 24/08/2026, e ICPC 09), com a trilha de cálculo por referência, fora do OneDrive. As rodadas gravaram em `C:\motor_execucoes\v10g_20261003`, uma pasta temporária. As saídas finais foram copiadas para [data/audits/v10g_20261003](../../audits/v10g_20261003/LEIA_ME.md), conferidas pelo sha256, e a pasta temporária foi apagada. A entrega é refeita a partir da cópia no projeto com painéis idênticos.
- **Entrega** ([entregar.py](entregar.py)): o mesmo procedimento da entrega v10f, cujas funções são reaproveitadas.
  - **Colunas externas das chaves novas:** vêm da linhagem da própria rodada.
  - **Nome:** vem da seleção das 335.
  - **Colunas nulas nas recuperadas:** instrumento, liquidez da v4 e retorno, que são medidos na formação.

## Diferenças de método entre as recuperadas e as 277

- **Mapeamentos e regras curadas:** as recuperadas não têm mapeamentos contábeis curados, regras documentais revisadas, evidência de precisão nem quebras contábeis catalogadas.
- **Controles contábeis:** os delas são os automáticos (o mesmo tratamento dos anexos de 2010 e 2026 das 277). Foram 275.224 controles, dos quais 1.294 viraram divergência de conciliação.
- **Cobertura:** [cobertura_recuperadas_vs_277.csv](cobertura_recuperadas_vs_277.csv) compara, por variável, a fração de valores disponíveis nos dois grupos.
- **Reapresentado de 30/06/2026:** os ITR que quatro recuperadas entregaram depois do corte de 24/08/2026 ficam quase sem valor no reapresentado, porque o documento ainda não era conhecido no corte. São Contax, Renova, Paranapanema e Lupatech. Os valores PIT dessas datas não são afetados.

## Arquivos

São os mesmos da v10f, com estas diferenças:
- `comparacao_v10f` substitui `comparacao_v10d`;
- `trava_vs_v10f` substitui `trava_vs_v10d`;
- `cobertura_recuperadas_vs_277` é tabela nova;
- não há `cobertura_2026`.

Os painéis em Parquet e CSV ficam só na máquina local. O manifesto ([manifest.json](manifest.json)) registra o sha256 de cada arquivo.

**Limpeza de 05/10/2026.** O painel longo e as partições das rodadas PIT e reapresentada da v10g saíram ([registro](../../maintenance/limpeza_20261005/LEIA_ME.md)). Esta entrega, o Excel v10g e a base v9 ficam completos, mas [entregar.py](entregar.py) não roda mais sem refazer essas rodadas.
