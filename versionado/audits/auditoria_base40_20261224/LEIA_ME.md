# Auditoria independente da Base 4.0: as conferências prontas (24/12/2026)

A F6 ([roteiro da fase F](../../../docs/pesquisa/FASE_F_RODADA_INTEIRA.md)) pede uma leitura da base que não dependa de quem a fez. Estes scripts foram escritos a partir das regras decididas, antes de a base existir. Não importam o pacote `marketdata`: leem os zips da CVM, as séries da B3 e os fatores do NEFIN e refazem as contas. Nada aqui muda a base.

| Script | Itens da F6 | O que faz |
| --- | --- | --- |
| `extrair_cvm.py` | insumo | Lê os zips de DFP, ITR e FRE dos dados abertos: índice de entregas, contas do período, quadro de capital e história do capital do FRE |
| `extrair_janelas.py` | insumo | Lê dos mesmos zips todas as janelas das contas da auditoria, com o comparativo de cada documento |
| `extrair_rad.py` | insumo | Lê dos pacotes do RAD as versões substituídas, que os dados abertos não guardam, e se prova contra as versões que estão nos dois lados |
| `conferir_base.py` | 4, 6 | A base contra os documentos, as datas de entrega, as contas da própria linha e a série da B3 |
| `betas_e_quantidade.py` | 6 | Os betas refeitos com a B3 e os fatores do NEFIN, e o valor de mercado contra as ações do FRE, também antes de 2020 (parte de `conferir_base.py`) |
| `doze_meses.py`, com `arquivo_cvm.py` | 4, 6 | A receita, o lucro e o caixa de doze meses refeitos com os documentos entregues até a data (parte de `conferir_base.py`) |
| `documentos_substituidos.py` | 4, 6 | As linhas de documento substituído: conferidas pelo pacote do RAD, ou listadas em `pacotes_do_rad.csv` (parte de `conferir_base.py`) |
| `procurar_sinal_trocado.py` | 6 | Nas versões substituídas, o lucro que mudou com o resto do documento igual, e o que é despesa com sinal trocado ([achado](SINAL_TROCADO.md)) |
| `ler_resultado_do_pacote.py` | 6 | A DRE e o lucro que abre o fluxo de caixa de um pacote do RAD: a prova dentro do documento |
| `comparar_bases.py` | 3, 6 | O que mudou contra a base anterior, com causa vista de fora |
| `casos_conhecidos.py` | 7 | Os casos de borda, com o valor que o documento dá (`casos_conhecidos.json`) |
| `conferir_recibos.py` | 1, 2, 3, 5, 8, 9 | Os recibos da rodada contra a configuração e as regras do commit (`esperado.json`) |
| `testar_conferencias.py` | prova | Planta um erro por vez e exige que a conferência certa acuse |

## Como ler o resultado

- `passa`: nenhum caso.
- `reprova`: há caso que contradiz uma regra decidida. Cada um se lê antes de concluir que o defeito é do código.
- `ler`: há caso que pode ter causa documentada.
- `nao_rodou`: faltou insumo. Nunca conta como aprovação, e a saída do script é 1.

Com `--referencia leituras_rodada5.csv`, cada caso já lido na rodada5_base vem com a leitura feita, e a leitura da 4.0 começa pelos que saem com `novo` verdadeiro. São 2.876 leituras. A coluna `na_4_0` diz o que esperar:

- `fica`: o caso tem causa que a 4.0 não muda.
- `pode ficar`: há motivo compatível com a diferença, mas ele não foi provado caso a caso. Vale para os betas, a maior parte dessa lista.
- `some`: a 4.0 corrige. Se o caso continua lá, volta como novo.

`resumo_rodada5.csv` guarda a contagem por conferência na rodada5_base, com as séries da B3 do PR 193.

## O que se espera na Base 4.0

| Conferência | Na rodada5_base (11.704 linhas, 353 companhias) | Na 4.0 |
| --- | --- | --- |
| documento recebido até a formação, linha e componentes | nenhum caso em 11.704 linhas e 180.891 componentes | nenhum |
| ativo, PL, receita acumulada iguais aos do documento | nenhum caso em cerca de 11.150 linhas | nenhum |
| `doze_meses_nao_refeito` | 6 de 34.984 células, todas lidas: Cemig 12/2021 e Mills 12/2013 e 12/2018 estão certas; Cemig 12/2018 e 03/2019 e Vulcabras 09/2017 têm defeito pequeno ([pendência](../../../docs/pesquisa/pendencias/contas_e_versoes.md)) | as mesmas; qualquer outra se lê antes de publicar |
| `doze_meses_versao_substituida` | 2 de 6 células, as duas da Equatorial Pará (155695, o pacote que falta); outras 4 só batem com a versão que sobrou. Sem os pacotes eram 352 de 2.569, e 1.965 | nenhuma, com o pacote que falta |
| `doze_meses_completado_depois` | 2 células da Smart Fit 06/2023: a conta usa a DFP corrigida, entregue depois do balanço e antes da formação, na data que a base declara | as mesmas, mais as de outra versão retirada |
| `doze_meses_trimestre_revisto` | 15 de 34.990: 12 pelo release do quarto trimestre, 3 pelo comparativo de documento já entregue | as mesmas |
| `doze_meses_vazio` | 122 células vazias em que os documentos permitem alguma conta: 108 trazem a marca do motivo, 12 têm contas que não concordam, e 2 (caixa da 024929, 09 e 12/2022) ainda não têm motivo lido | pode mudar com as regras novas |
| `substituido_sem_pacote` | 1 de 552 (155695). As outras 551 batem com o documento da época em ativo, patrimônio, caixa, dívida e receita acumulada | nenhuma, com os pacotes do RAD |
| `substituido_difere_da_que_sobrou` | nenhuma. Sem os pacotes eram 158 de 552, e todas estavam certas | nenhuma, com os pacotes do RAD |
| dívida | igual à da CVM em 11.152 linhas | igual à da CVM menos o arrendamento, mais as linhas das listas de nota, das letras do Carrefour e de outras obrigações. As listas foram medidas nas linhas da v17: um balanço que só entra agora aparece como caso, e se lê |
| caixa | igual em 11.150 | casos só onde vale o saldo da DFC (`cash_from_cash_flow`) |
| `conta_nao_fecha` e `winsorizacao` | nenhum caso | nenhum |
| `balanco_mais_novo_ignorado` | 14 | 2: Smart Fit 03/2023 (versão fora) e Celesc 12/2021 (3T21 fora da visão da época) |
| `yahoo_com_serie_completa` (só com `--base40`) | 9.172 janelas do Yahoo com a série da B3 completa | nenhuma |
| `retorno_b3_nao_bate` | 97 de 2.222 a mais de 0,1 ponto (395 a mais de 0,01) | nenhum a mais de 0,01; o que sobrar se lê, porque pode ser janela da B3 feita antes da série nova |
| `momento_longe_da_b3` | 476 de 10.278 a mais de 1 ponto | nenhum a mais de 0,01, pela decisão "B3 em todo mês completo" |
| `beta_fora_da_regra_dos_meses` | nenhum em 11.704 | nenhum |
| `beta_longe_da_b3` (mesmos meses) | 78 de 7.446 | perto de nenhum; o que sobrar se lê |
| `beta_com_outros_meses` | 1.124 de 3.410 | casos com quebra da série, evento ou antecessora |
| `beta_so_de_um_lado` | 130 de 11.704 | os mesmos motivos |
| `quantidade_fre`, `quantidade_fre_de_outra_data` | 59 e 36 de 5.866 | 34 e 20 somem com a FF3 2.25; os outros têm ato, unit ou estatuto por trás |
| `quantidade_sem_fre` | 36 de 5.902 | sem formulário nos dados abertos |
| `pregao_de_entrada_e_saida` | 131 | os mesmos |
| `retorno_sem_conferencia` | 271 | 267 ficam, por falta de série completa |
| `valor_de_mercado` (quadro de capital da CVM, 2020 em diante) | 161 de 5.877 fora de 10% | casos só com ato, unit, estatuto (GOL, Azul, Track & Field) ou quadro digitado errado |
| `casos_conhecidos.py` | 19 dos 26 reprovam com o painel da v17, como devem | nenhum reprova |
| `linha_saiu_sem_motivo`, `balanco_ficou_mais_velho` | não se aplica | nenhum |

A dívida sem arrendamento foi testada com a coluna do painel da v17: igual à conta feita daqui nas 11.121 linhas que se comparam.

## Limites

- Os dados abertos trazem as contas só da última versão de cada documento. Na rodada5, 552 linhas usam documento substituído, e outras contas de doze meses usam uma parcela dele: são 635 documentos. O PC leu 634 em 24/12/2026, e falta o 155695 (`pacotes_do_rad.csv`). Na 4.0, com as versões 1 do RAD, a lista muda: gerar de novo.
- Bater com o documento da época não acha erro que está no próprio documento. Para isso, `procurar_sinal_trocado.py` compara com a versão seguinte: cinco lucros da rodada5 têm uma despesa com sinal trocado ([SINAL_TROCADO.md](SINAL_TROCADO.md)). O documento que a companhia nunca corrigiu fica fora dessa busca.
- O RAD recusa pedidos da nuvem. O leitor dos pacotes foi provado em pacotes reais, sem diferença: 216 contas do período iguais às dos dados abertos. Dois são do formato novo (DFP 113904 e ITR 115427). Falta um ITR de segundo ou terceiro trimestre no formato novo, em que o trimestre e o acumulado diferem. `extrair_rad.py` repete essa prova em todo pacote cuja versão está nos dois lados. Nos 634 do PC nenhuma está, e a prova deles é outra: o ativo é igual ao passivo nos 634, e 551 linhas da base, lidas pelo motor com outro leitor, dão os mesmos números.
- O quadro de capital só existe de 2020 em diante. Antes disso a quantidade se confere pelo FRE, que traz a data da aprovação do capital e não a da entrega das ações: é indício a 10%, e não prova. O FRE de anos depois reescreve a quantidade pela base nova, por isso só valem o do ano, o anterior e o seguinte.
- Nos doze meses, quando houve reapresentação no meio da janela, mais de uma conta é defensável. A conferência aceita qualquer uma das que se fazem com documentos entregues até a data, e `doze_meses_todas.parquet` guarda todas. Ela acusa valor que nenhum documento da data dá; não julga qual das contas a regra devia escolher.
- O catálogo documental (`--catalogo`) traz números lidos do release por pessoa. A conferência usa o número e a data dele, e não relê o PDF.
- Os betas saem só da série da B3. Onde a base usa a antecessora ou tira o mês de um evento, os meses diferem, e a comparação é só indício.

## Como rodar quando a base sair

Da raiz do repositório, no commit da rodada. No PC, cada script vai por `python -m marketdata conferir`, um por vez e fora de rodada. Na nuvem, os arquivos com mais de 10 MB não passam pelo conector do Drive.

```
A=versionado/audits/auditoria_base40_20261224
python -I $A/extrair_cvm.py <pasta dos zips> <cvm>
python -I $A/extrair_janelas.py <pasta dos zips> <cvm> 4
python -I $A/conferir_base.py --base <base> --cvm <cvm> --series-b3 <series_b3.parquet da rodada> --saida <saida> --repositorio . --referencia $A/leituras_rodada5.csv --catalogo <documentary_accounts_reviewed.json> --base40
python -I $A/extrair_rad.py <pasta dos pacotes do RAD> <cvm> <saida>/pacotes_do_rad.csv   # e conferir_base.py de novo
python -I $A/comparar_bases.py --nova <base>/base_principal.parquet --anterior <rodada5_base>/base_principal.parquet --auditadas <base>/observacoes_auditadas.parquet --universo <base>/universo_amostra.parquet --repositorio . --saida <saida>
python -I $A/casos_conhecidos.py --base <base>/base_principal.parquet --painel <release>/painel_fundamentos.parquet --reapresentado <release>/painel_reapresentado.parquet --saida <saida>
python -I $A/conferir_recibos.py --repositorio . --saida <saida> --preparos <rodada6_0>/preparo.json <rodada6_1>/preparo.json <rodada6>/preparo.json --ff3 <ff3>/codigo_da_rodada.json --atribuicao <atribuicao_...> --recibos-base <recibos da cadeia> --base <base> --qualidade <qualidade.json> --release <release.json> --segunda <manifest.json da segunda execução>
```

**Documentos substituídos, em dois passos.** A primeira passada de `conferir_base.py` grava `pacotes_do_rad.csv`. No PC, `extrair_rad.py` lê esses pacotes de `C:/motor_execucoes/rad_versoes_20261024/pacotes`, sem baixar nada, e grava `contas_rad.parquet`, `janelas_rad.parquet` e `pacotes_rad.csv`. Com os três na pasta `<cvm>`, a segunda passada confere essas linhas com o mesmo rigor das outras. O que não estiver na pasta do PC se pede ao RAD, com cartão do pesquisador. Em 24/12/2026 a pasta tinha 634 dos 635 da rodada5.

**Arquivos que saem do PC:** `contas_rad.parquet`, `janelas_rad.parquet` e `pacotes_rad.csv`; `documentary_accounts_reviewed.json`; `base_principal`, `observacoes_auditadas`, `universo_amostra`, `metadados_regressoras` e `limites_winsorizacao` (parquet) com o `manifest.json` da base; os dois painéis e o `release.json`; os três `preparo.json`; `codigo_da_rodada.json` da FF3; a pasta de `atribuir`; os recibos da cadeia; `qualidade.json`; a série da B3 usada na rodada; e o manifesto da segunda execução.

## Achados ao preparar

- **A contagem do roteiro era da rodada4_base.** 11.771 linhas é a base anterior; a rodada5_base tem 11.704 (manifesto e tabela), com as mesmas 353 companhias. Corrigido no item 6 do checklist e em `config/fase_f/rodada6.json`.
- **GOL 06/2025 é R$ 59,7 milhões, e não R$ 455 milhões.** A nota de `quantidade_de_acoes.md` punha a ON ao preço cheio, antes do cartão "Fração do estatuto". Com a ON a 1/35 da PN e a quantidade de antes da entrega, a conta dá o que a base já tinha.
- **Três balanços com a linha do PL errada no próprio documento** (Viver 09/2021, Vittia 09/2022 e CBA 09/2022): a base segue a mutação do patrimônio, que está certa. A conferência aceita as duas testemunhas.

- **O momento trocava só parte dos meses.** O corte de 5 pontos corrigia o mês em que o preço errado do Yahoo entra e deixava o seguinte, em que ele se desfaz: 58 casos (MBRF3 09/2012 dá 78,56% na base e 87,60% na B3). Outros 87 vinham da fórmula antiga do dia ex. Heitor decidiu em 24/12/2026: a B3 em todo mês completo, no momento e nos betas.
- **BRAP3 09/2021 e CSAN3 09/2014** recebem ações de outra companhia dentro da janela, e o retorno da base não as conta (9,65% contra 11,42%; -17,52% contra -15,98%). A correção espera os documentos.
- **Boletim 58 do COTAHIST.** Taurus (FJTA3 e FJTA4, 09 e 10/2013) e PRIO3 (HRTP3, 15 pregões de 2014) negociaram num boletim que a série da B3 não lê. Os valores da Taurus conferem. O PR 193 acrescenta esses pregões à série.

## Prova

`testar_conferencias.py` na rodada5_base: os 59 erros plantados foram acusados, 45 na base e na comparação e 14 nos recibos. Onze são dos doze meses e dos documentos substituídos, com quatro documentos transformados em versão substituída, dois com o pacote do RAD e dois sem. O conjunto certo de recibos passou inteiro. A parte dos recibos, a conta dos doze meses e o leitor do RAD rodam também em `tests/test_auditoria_base40.py`.
