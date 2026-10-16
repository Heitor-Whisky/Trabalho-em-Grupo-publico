# Base didática v7: até junho de 2026 e retorno do papel mais negociado (02/10/2026)

**Esta é a base didática oficial**, adotada em 02/10/2026. Ela é a [v6](../mestrado_didatico_v6_classe_on_20261002/LEIA_ME_BASE_DIDATICA_V6.md) mais duas coisas:
1. **uma data de formação a mais, 30/06/2026**, com o retorno de julho a setembro de 2026;
2. **o retorno do papel mais negociado** de cada companhia, como sensibilidade à regra ON > PN > Unit.

Todas as regras, definições e documentos da v6 continuam valendo. Nas 53 datas que as duas têm em comum, a v7 é idêntica à v6 célula a célula, inclusive na winsorização ([comparação](../../audits/didatico_v7_20261002/comparacao_v6_v7/resumo.json)).

Abra [base_gretl.csv](base_gretl.csv) no Gretl ou execute [abrir_no_gretl.inp](abrir_no_gretl.inp) a partir desta pasta. O script foi testado no gretlcli: 6.378 linhas e 6.285 na amostra comum.

| | v6 | v7 |
|---|---:|---:|
| Datas de formação | 53 (03/2013 a 03/2026) | **54** (03/2013 a **06/2026**) |
| Observações / companhias | 6.209 / 187 | **6.378 / 187** |
| Amostra comum | 6.117 | **6.285** |
| Construção / teste | 2.580 / 3.629 | 2.580 / **3.798** |

## 1. A data de 30/06/2026: informação contábil desatualizada

O painel contábil (v10d) termina nas referências de dezembro de 2025, porque os ITR de 2026 ainda não foram processados. Por isso, em 30/06/2026 todas as 169 companhias usam o DFP 2025, de 181 dias antes (mediana), embora os ITR do 1º trimestre de 2026 já tivessem sido entregues em maio. Isso não usa informação futura, mas usa informação mais velha do que o mercado já tinha.

- **Marca:** `beyond_horizon` (`beyond_panel_reference_horizon`) é 1 nessas linhas. Ela vale quando o trimestre encerrado antes da data de formação não está no painel.
- **Cenário:** `sem_datas_alem_do_painel` retira essas linhas e volta exatamente às 6.209 observações da v6.
- **Quando os ITR de 2026 entrarem no painel**, a mesma configuração passa a usar o 1º trimestre de 2026 nessa data, e a marca deixa de valer.

## 2. Retorno do papel mais negociado

Na mesma data e entre os mesmos papéis que passam na liquidez, o papel alternativo é o de **maior volume financeiro** no ano anterior, sem olhar a classe. Ele tem o retorno calculado nas mesmas datas de entrada e saída.

- **Colunas:** `ret3m_vol_pct` e `ret3m_vol_w` (`return_volume_first_pct` e versão winsorizada por data), `ret3m_vol_w25`, `vol_share_class` (classe do papel mais negociado) e `vol_differs` (1 quando ele é diferente do papel da regra ON).
- **As linhas da amostra são as mesmas:** a alternativa nunca seleciona linhas, e o retorno dela existe em todas as 6.378.
- **Onde muda:** em 810 linhas de 26 companhias o papel mais negociado não é a ON. Nessas linhas, ele é PN em 507, Unit em 172, PNA em 88 e PNB em 43.
  - Os maiores casos são Bradespar (BRAP4), Petrobras (PETR4), Marcopolo (POMO4), Gerdau (GGBR4), Usiminas (USIM5), Metalúrgica Gerdau (GOAU4), Cemig (CMIG4), Unipar (UNIP6), Klabin (KLBN11) e Randoncorp (RAPT4). A lista completa está em [papel_por_volume.csv](../../audits/didatico_v7_20261002/comparacao_v6_v7/papel_por_volume.csv).
- **Quanto muda:** a correlação entre os dois retornos é de 0,93 em todas as linhas e de 0,56 nas 810 em que o papel difere. Nessas linhas, a diferença mediana é de 3,3 pontos percentuais por trimestre.

**Uso sugerido:** estime os modelos com `ret3m_w` (regra ON) e repita com `ret3m_vol_w`. Se as conclusões se mantiverem, a escolha da classe não as determina.

## 3. Cenários

[sensibilidade.csv](sensibilidade.csv): main 6.378; crescimento TTM no corte 6.378; sem maturação 7.132; ampliado obrigatório 6.271; sem exigir volume nos extremos 6.406; idade máxima de 120 dias 5.945; referências 2012–2024 5.461; **sem datas além do painel 6.209**; papel por volume disponível 6.378.

## Reproduzir

```powershell
$env:MKL_THREADING_LAYER = "sequential"
$py = "$env:USERPROFILE\anaconda3\envs\P314\python.exe"
# candidatos e preços: os mesmos da v6 (ver o LEIA_ME da v6)
& $py -m marketdata.services.formation_panel data/audits/formacao_v7_20261002/formacao.json
& $py -m marketdata prepare-estimation examples/prepare_didactic_panel_v7.json
```

Com o código desta versão, as formações v5 e v6 e as bases v4, v5 e v6 reproduzem as suas saídas oficiais célula a célula ([travas](../../audits/didatico_v7_20261002/travas/resultado.json)).
