# Curadoria v17, Fase 2: sucessões entre emissores (D3)

Evidência e decisão para a Fase 4. Nenhum dado foi corrigido.

| Par | Decisão | Relação de troca | Encerra → inicia | Eficácia |
|---|---|---|---|---|
| TIMS3 ← TIMP3 | cadastrar | 1 ON por 1 ON | 09/10/2020 → 13/10/2020 | 28/09/2020 |
| AESB3 ← TIET11/3/4 | cadastrar | 1 ON por 5 ações ON ou PN; 1 ON por Unit | 26/03/2021 → 29/03/2021 | 26/03/2021 (data-base) |
| SRNA3 ← OMGE3 | cadastrar | 2,263126202252 ON por ação | 23/12/2021 → 27/12/2021 | 23/12/2021 |
| AURE3 ← CESP3/6 | cadastrar | 1,544114302635 ON + R$ 0,40 em PN resgatável, por ação | 25/03/2022 → 28/03/2022 | 25/03/2022 |
| SMLS3 ← SMLE3 | cadastrar | 1 ON por 1 ON | 20/10/2017 → 23/10/2017 | 01/07/2017 |
| LAND3 ← TESA3 | não cadastrar | sem relação entre os dois | 30/07/2021 → 02/08/2021 | 01/08/2021 |

**Armadilhas nos documentos.**
- **TIM:** o 0,175 é a comparação do art. 264, não a relação adotada.
- **Omega:** houve três relações; vale a última. O papel estreou como MEGA3.
- **CESP:** o 6,5679 de janeiro de 2022 é anterior ao grupamento da VTRM.

**Smiles.** A v11.3 decide a amostra: a Smiles S.A. fica fora depois de 30/06/2017 (`company_periods`), e isso não muda. O par só leva meses de preço ao beta da SMLS3, como TIET ← GETI, que usa a mesma identidade estrita. Pede o visto do pesquisador, porque a v11.3 diz que a continuidade econômica aparece só como sensibilidade.

**LAND3.** Confirmado: não é sucessão. A forma legal é redução de capital com entrega de ações da TS Agro, e não cisão; a operação agrícola vai para a SLC.

## O que a Fase 4 ganha

Medido por [simular_sinais.py](simular_sinais.py), com o código real de formação nas companhias dos pares. O controle reproduz a formação v16.2: 335 linhas, 24 colunas, zero diferenças. Por par em [contagem_sinais.csv](contagem_sinais.csv); por linha em [simulacao_por_linha.csv](simulacao_por_linha.csv).

| Efeito na base | Só `signal_previous_selection_predecessors` (A) | Com `sucessoes_liquidez` também (B) |
|---|---|---|
| Ganham beta | 27 de 27 | 27 de 27 |
| Ganham momento | **0 de 14** | **2 de 14** (TIMS3) |
| Beta muda de valor em linha que já tinha | 36 | 36 |
| Formações novas com instrumento | 0 | 10 (até 6 com contabilidade utilizável) |
| Linhas de `fallback` para `main` na base | 0 | 6 (saem de `liquidez_flexivel`) |
| Entram em `complete_mercado` | até 13 | até 15 |

- **Os 14 momentos não voltam.** O momento lê só as barras do próprio papel. A linha de liquidez recua `occurrence_start`, e isso só ajuda a TIMS3.SA, cujo histórico no Yahoo é o da TIMP3. As demais sucessoras não têm barra antes da troca. Os 12 restantes exigiriam ponte de preço pela relação de troca, código que não existe.
- **O beta de A e B é o mesmo** (diferença até 2e-16). Com a linha de liquidez, o beta vem da emenda (`signal_successions`) em vez da seleção anterior.
- **Um antecessor por sucessor.** `sucessoes_liquidez` recusa dois. Ficam TIET3 e CESP3, últimos papéis selecionados. TIET11 e CESP6 mudariam o beta em até 0,096.
- **Só B muda a composição da base:** até 6 linhas novas (TIMS3 2, AURE3 2, AESB3 1, SMLS3 1), com efeito nos limites de winsorização dessas datas.
- **Preços:** as antecessoras não estão em `precos_yahoo_v12`; estão em `series_b3_formacao_v16.parquet` e `volumes_liquidez_v16.parquet`, até o último pregão. `signal_previous_selection_strict` passou nos cinco pares: 38, 18, 14, 43 e 16 linhas selecionadas.

As linhas de configuração estão em [linhas_previstas_fase4.json](linhas_previstas_fase4.json). `maturity_predecessors` entra lá à parte: não muda a principal, mas muda `prior_eligible_formations` e os cenários `com_maturacao_4`.

## Arquivos

- `sucessao_<par>.json`: um por par aceito, no molde de `sucessao_rumo3_rail3.json`.
- [decisoes.csv](decisoes.csv): os seis pares, com evidência, disponibilidade e confiança.
- [indice_fontes.json](indice_fontes.json): os 44 documentos baixados, com link e sha256.
- `fontes/<par>/`: PDFs do RAD e texto extraído. Quatro PDFs da Omega são imagem e foram lidos como imagem.
