# Base didática v11.3: identidade da Smiles e textos finais (06/10/2026)

A v11.3 é a [base v11.2](../mestrado_didatico_v11_2_20261005/LEIA_ME_BASE_DIDATICA_V11_2.md) com os ajustes da [auditoria independente da v11.2](../../audits/auditoria_independente_v11_2_20261006/RELATORIO_AUDITORIA_V11_2.txt). A auditoria considerou a base adequada para o estudo. **O painel contábil e a formação são os da v11.2**: mudam só a configuração ([prepare_didactic_panel_v11_3.json](../../../examples/prepare_didactic_panel_v11_3.json), gerada por [gerar_config_v11_3.py](../../audits/didatico_v11_3_20261006/gerar_config_v11_3.py)) e esta base. A v11.2 continua intacta.

**Critérios sem mudança:**
- lucro obrigatório, financeiras excluídas e recuperação judicial incluída;
- datas de formação comuns e papel ON > PN > Unit, com liquidez de 95% nos negócios da B3;
- modelos básico e ampliado;
- winsorização 1/99 por data, só com valores admissíveis;
- construção até 2019 e teste de 2020 em diante;
- mínimo de 20 observações só como cenário.

Abra [base_gretl.csv](base_gretl.csv) no Gretl ou execute [abrir_no_gretl.inp](abrir_no_gretl.inp) a partir desta pasta. A saída do gretlcli está em [saida_gretl.txt](saida_gretl.txt): 9.211 linhas utilizáveis e 9.023 na amostra comum, iguais à preparação. Para leitura, use a planilha [BASE_ESTUDO_MESTRADO_v11_3.xlsx](../../../BASE_ESTUDO_MESTRADO_v11_3.xlsx), na raiz do projeto. Ela traz a apresentação, os números-chave, os critérios e o funil de exclusões, o dicionário, a base com as colunas do estudo, as descritivas, as correlações, os cenários, a cobertura por empresa, os resultados e as limitações. A aba Base é conferida contra a `base_principal`: mesmas linhas, chaves e valores.

| | v11.2 | v11.3 |
|---|---:|---:|
| Datas de formação | 54 (03/2013 a 06/2026) | 54 |
| Observações / companhias | 9.212 / 307 | **9.211 / 307** |
| Amostra comum (modelo ampliado) | 9.024 / 304 | **9.023 / 304** |
| Construção / teste | 4.058 / 5.154 | 4.057 / 5.154 |
| Smiles S.A. original | 6 | **5** |

## O que muda

### 1. Smiles S.A., formação de 30/06/2017: fora da principal pela identidade do emissor
- **Cronologia:**
  - a Smiles S.A. (CVM 023140) foi incorporada pela Smiles Fidelidade (CVM 024252), com eficácia em 01/07/2017, e extinta nessa data (fato relevante de 04/08/2017, protocolo 573899);
  - a janela da formação de 30/06/2017 vai de 03/07 a 02/10/2017, portanto começa depois da incorporação;
  - o código SMLE3 só foi trocado em 23/10/2017.
- **Regra:** é a mesma identidade estrita aplicada à AES Tietê. Os fundamentos de um emissor extinto não explicam o retorno de uma janela inteira posterior à extinção.
- **Mecanismo:** o programa já tinha o `company_periods`, o mesmo usado para PRIO Forte e Atom/Fictor. A Smiles entra com `end = 2017-06-30`, e a linha sai com o motivo `fora_do_periodo_confiavel_da_companhia`. Não houve mudança de código.
- **O retorno não foi corrigido:** o retorno observado (+35,98%) está certo. A questão é de composição da amostra. Ele continua:
  - no registro de retornos da formação v11.2;
  - na base v11.2;
  - na sensibilidade **`com_continuidade_economica_smiles`** (9.212 linhas, 307 companhias), que assume continuidade econômica na incorporação (1 ON por 1 ON, atividade sem interrupção).
- **Efeito nos limites de winsorização:** a mesma regra tira da população a formação de 30/09/2017 da Smiles. Ela não tinha retorno (o último pregão foi 20/10/2017) e por isso não estava na principal. Como os limites são por data, mudam valores winsorizados em poucas linhas de 30/06/2017 e 30/09/2017. A [trava v11.2 → v11.3](trava_v11_3.json) confere que não há outra mudança.
- **Cenário retirado:** o `sem_janela_apos_cancelamento` sai, porque agora seria igual ao principal. A marca `janela_apos_cancelamento_registro` continua no registro e vale 0 em toda esta base.

### 2. DFP 2012 da Smiles: fica na contagem, com a descrição correta
A Smiles tem cinco DFP (2012 a 2016) e passa na regra documental de histórico. **A DFP 2012 é de um exercício parcial e pré-operacional** (10/06 a 31/12/2012), com receita e lucro iguais a zero. Zero é valor observado, não ausência, e a regra não exige lucro positivo nem exercícios operacionais completos. **Não se trata de cinco anos completos de operação.**

### 3. GPA, formação de 31/12/2020: descrição da alternativa corrigida
- **Valor usado no registro (+42,52%):** a ação da ASAI3 recebida na cisão é mantida até a saída da janela (R$ 73,84 em 31/03/2021).
- **Alternativa (+39,27%):** usa a cotação da ASAI3 em **01/03/2021** (R$ 71,40), o primeiro pregão. Não usa o corte de 26/02/2021, quando a ASAI3 ainda não tinha cotação. O texto da v11.2 dizia isso de forma errada; a errata está nos LEIA_ME da v11.2.
- **Situação na base:** a formação continua fora da principal pelo impedimento contábil (`core_internal_gap_in_feature`). A escolha entre os dois valores não afeta a base.

## Verificações
- **[Trava v11.2 → v11.3](trava_v11_3.json):**
  - sai uma linha (Smiles 30/06/2017, pelo motivo esperado) e nenhuma entra;
  - as colunas não winsorizadas das linhas comuns são idênticas, salvo as contagens por companhia da Smiles;
  - as winsorizadas só mudam nas datas 30/06/2017 e 30/09/2017.
- **Gretl:** 9.211 / 9.023, 5 linhas da Smiles e 0 com a marca de cancelamento. As demais contagens são iguais às da preparação.
- **Código:** sem mudança em `marketdata/`, então as travas de regressão das versões anteriores (rodadas na v11.2) continuam válidas.
- **Estimação** ([LEIA_ME da estimação](../../audits/estimacao_v11_20261004/LEIA_ME.md)):
  - `estimar.py` e a comparação na mesma amostra foram reexecutados sobre a v11.3;
  - a linha retirada é de 2017, período de construção, e o teste segue com 5.075 previsões do ampliado;
  - o quadro não muda: ROA de 0,094 (t = 2,76) no MQO com efeito de data, 0,095 (t = 2,57) no Fama-MacBeth e 0,013 (t = 0,33) com efeitos fixos;
  - o R² fora da amostra é negativo em todos os modelos;
  - na mesma amostra, ΔR² do ampliado entre −0,46 e +0,18 pp e Diebold-Mariano sem rejeição (menor p ≈ 0,08);
  - dois Clark-West abaixo de 0,05 (efeitos fixos, excesso sobre o Ibovespa). Os dois testes têm construções diferentes, mas sinais isolados entre 60 comparações e 26 datas de previsão não sustentam superioridade;
  - conclusão: **não se encontrou ganho preditivo consistente do modelo ampliado**.

## Cenários (sensibilidade.csv)

| Cenário | Observações | Companhias |
|---|---:|---:|
| `com_continuidade_economica_smiles` (novo) | 9.212 | 307 |
| `sem_novas_v11` | 8.948 | 279 |
| `sem_novas_v11_2` (sem a Smiles) | 9.206 | 306 |
| `sem_recuperadas` | 7.869 | 260 |
| `sem_retornos_b3` | 7.640 | 240 |
| `sem_quebra_comparabilidade` | 8.874 | 303 |
| `sem_janelas_com_alerta` | 8.477 | 303 |
| `sem_subscricoes_incertas` | 9.206 | 307 |
| `sem_individual_presumido` | 8.600 | 293 |
| `sem_ttm_trimestres_aceitos` | 8.726 | 307 |
| `sem_continuidade_sem_ponte` (só sensibilidade) | 1.412 | 224 |
| `minimo_20_obs` / comum | 7.816 / 7.658 | 186 / 183 |
| `minimo_16_obs` / comum | 8.160 / 7.970 | 206 / 201 |

Os filtros do Gretl (`smpl ... --restrict`) só retiram as linhas marcadas e não refazem a maturação. Os cenários de `sensibilidade.csv` refazem a maturação. O mínimo de 20 pode ser contado na amostra principal (`n_firm_main`) ou dentro da comum (`n_firm_common`). Pela [contagem ex post](../../audits/didatico_v11_3_20261006/impacto_minimo_20.json), 121 companhias têm menos de 20 linhas (1.395 linhas). Elas não devem ser apresentadas como séries econométricas longas.

## Limitações que permanecem
- **Eletropaulo 30/06/2018:** fora por quebra de ajuste sem retorno validado. A exclusão protege a base e não é uma correção de suspensão.
- **Comparabilidade:** a curadoria de eventos societários é parcial.
- **Hipóteses e convenções declaradas:** as hipóteses contábeis e as convenções de proventos têm marcas e sensibilidades.
- **Universo:** amplo, mas condicionado ao universo documentado e aos critérios. Não é um censo demonstrado da B3.
- **Incorporações:** a identidade estrita é a convenção vigente. A continuidade econômica aparece só como sensibilidade (Smiles).

## Reproduzir

```powershell
$env:MKL_THREADING_LAYER = "sequential"
$py = "$env:USERPROFILE\anaconda3\envs\P314\python.exe"
# painel, formação e insumos: os da v11.2 (ver o LEIA_ME da v11.2)
& $py data/audits/didatico_v11_3_20261006/gerar_config_v11_3.py
& $py -m marketdata.services.estimation_preparation examples/prepare_didactic_panel_v11_3.json
& $py data/audits/didatico_v11_3_20261006/trava_v11_3.py
& $py data/audits/didatico_v11_3_20261006/gerar_abrir_no_gretl_v11_3.py
& $py data/audits/didatico_v11_3_20261006/impacto_minimo_20.py
& $py data/audits/estimacao_v11_20261004/estimar.py data/exports/mestrado_didatico_v11_3_20261006 data/audits/estimacao_v11_20261004/v11_3
& $py data/audits/estimacao_v11_20261004/comparar_mesma_amostra.py data/exports/mestrado_didatico_v11_3_20261006 data/audits/estimacao_v11_20261004/v11_3_mesma_amostra
& $py data/audits/didatico_v11_3_20261006/gerar_excel_estudo_v11_3.py
```
