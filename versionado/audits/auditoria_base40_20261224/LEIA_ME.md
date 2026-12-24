# Auditoria independente da Base 4.0: as conferências prontas (24/12/2026)

A F6 ([roteiro da fase F](../../../docs/pesquisa/FASE_F_RODADA_INTEIRA.md)) pede uma leitura da base que não dependa de quem a fez. Estes scripts foram escritos a partir das regras decididas, antes de a base existir. Não importam o pacote `marketdata`: leem os zips da CVM e as séries da B3 e refazem as contas. Nada aqui muda a base.

| Script | Itens da F6 | O que faz |
| --- | --- | --- |
| `extrair_cvm.py` | insumo | Lê os zips de DFP e ITR dos dados abertos: índice de entregas, contas do período e quadro de capital |
| `conferir_base.py` | 4, 6 | A base contra os documentos, as datas de entrega, as contas da própria linha e a série da B3 |
| `comparar_bases.py` | 3, 6 | O que mudou contra a base anterior, com causa vista de fora |
| `casos_conhecidos.py` | 7 | Os casos de borda, com o valor que o documento dá (`casos_conhecidos.json`) |
| `conferir_recibos.py` | 1, 2, 3, 5, 8, 9 | Os recibos da rodada contra a configuração e as regras do commit (`esperado.json`) |
| `testar_conferencias.py` | prova | Planta um erro por vez e exige que a conferência certa acuse |

## Como ler o resultado

- `passa`: nenhum caso.
- `reprova`: há caso que contradiz uma regra decidida. Cada um se lê antes de concluir que o defeito é do código.
- `ler`: há caso que pode ter causa documentada.
- `nao_rodou`: faltou insumo. Nunca conta como aprovação, e a saída do script é 1.

Com `--referencia referencia_rodada5`, os casos que já existiam na rodada5 ficam marcados, e a leitura começa pelos novos. A marca só diz que o caso é antigo, e não que foi explicado.

## O que se espera na Base 4.0

| Conferência | Na rodada5_base (11.704 linhas, 353 companhias) | Na 4.0 |
| --- | --- | --- |
| documento recebido até a formação, linha e componentes | nenhum caso em 11.704 linhas e 180.891 componentes | nenhum |
| ativo, PL, receita acumulada iguais aos do documento | nenhum caso em cerca de 11.130 linhas | nenhum |
| dívida | igual à da CVM em 11.130 linhas | igual à da CVM menos o arrendamento, mais as linhas das listas de nota, das letras do Carrefour e de outras obrigações. As listas foram medidas nas linhas da v17: um balanço que só entra agora aparece como caso, e se lê |
| caixa | igual em 11.128 | casos só onde vale o saldo da DFC (`cash_from_cash_flow`) |
| `conta_nao_fecha` e `winsorizacao` | nenhum caso | nenhum |
| `balanco_mais_novo_ignorado` | 14 | 2: Smart Fit 03/2023 (versão fora) e Celesc 12/2021 (3T21 fora da visão da época) |
| `yahoo_com_serie_completa` (só com `--base40`) | 9.172 janelas do Yahoo com a série da B3 completa | nenhuma |
| `retorno_b3_nao_bate` | 97 de 2.222 a mais de 0,1 ponto (395 a mais de 0,01) | nenhum a mais de 0,01; o que sobrar se lê, porque pode ser janela da B3 feita antes da série nova |
| `momento_longe_da_b3` | 474 de 10.192 a mais de 1 ponto | poucos, cada um lido |
| `valor_de_mercado` (quadro de capital da CVM, 2020 em diante) | 162 de 5.877 fora de 10% | casos só com ato, unit, estatuto (GOL, Azul, Track & Field) ou quadro digitado errado |
| `casos_conhecidos.py` | 19 dos 26 reprovam com o painel da v17, como devem | nenhum reprova |
| `linha_saiu_sem_motivo`, `balanco_ficou_mais_velho` | não se aplica | nenhum |

A dívida sem arrendamento foi testada com a coluna do painel da v17: igual à conta feita daqui nas 11.121 linhas que se comparam.

## Limites

- Os dados abertos trazem as contas só da última versão de cada documento. Em 574 linhas da rodada5 o documento usado foi substituído, e o valor não se confere aqui (a data de entrega, sim). Com as versões 1 do RAD esse número sobe: conferir essas linhas contra os pacotes do RAD.
- O quadro de capital só existe de 2020 em diante. Antes disso, a quantidade depende da prova da FF3.
- A receita, o lucro e o caixa das operações de doze meses não são refeitos daqui: conferem-se pela razão (`conta_nao_fecha`), pelos componentes e por `atribuir`.
- Os betas não são refeitos.

## Como rodar quando a base sair

Da raiz do repositório, no commit da rodada. No PC, cada script vai por `python -m marketdata conferir`, um por vez e fora de rodada. Na nuvem, os arquivos com mais de 10 MB não passam pelo conector do Drive.

```
A=versionado/audits/auditoria_base40_20261224
python -I $A/extrair_cvm.py <pasta dos zips> <cvm>
python -I $A/conferir_base.py --base <base> --cvm <cvm> --series-b3 <series_b3.parquet da rodada> --saida <saida> --repositorio . --referencia $A/referencia_rodada5 --base40
python -I $A/comparar_bases.py --nova <base>/base_principal.parquet --anterior <rodada5_base>/base_principal.parquet --auditadas <base>/observacoes_auditadas.parquet --universo <base>/universo_amostra.parquet --repositorio . --saida <saida>
python -I $A/casos_conhecidos.py --base <base>/base_principal.parquet --painel <release>/painel_fundamentos.parquet --reapresentado <release>/painel_reapresentado.parquet --saida <saida>
python -I $A/conferir_recibos.py --repositorio . --saida <saida> --preparos <rodada6_0>/preparo.json <rodada6_1>/preparo.json <rodada6>/preparo.json --ff3 <ff3>/codigo_da_rodada.json --atribuicao <atribuicao_...> --recibos-base <recibos da cadeia> --base <base> --qualidade <qualidade.json> --release <release.json> --segunda <manifest.json da segunda execução>
```

**Arquivos que saem do PC:** `base_principal`, `observacoes_auditadas`, `universo_amostra`, `metadados_regressoras` e `limites_winsorizacao` (parquet) com o `manifest.json` da base; os dois painéis e o `release.json`; os três `preparo.json`; `codigo_da_rodada.json` da FF3; a pasta de `atribuir`; os recibos da cadeia; `qualidade.json`; a série da B3 usada na rodada; e o manifesto da segunda execução.

## Achados ao preparar

- **A contagem do roteiro era da rodada4_base.** 11.771 linhas é a base anterior; a rodada5_base tem 11.704 (manifesto e tabela), com as mesmas 353 companhias. Corrigido no item 6 do checklist e em `config/fase_f/rodada6.json`.
- **GOL 06/2025 é R$ 59,7 milhões, e não R$ 455 milhões.** A nota de `quantidade_de_acoes.md` punha a ON ao preço cheio, antes do cartão "Fração do estatuto". Com a ON a 1/35 da PN e a quantidade de antes da entrega, a conta dá o que a base já tinha.
- **Três balanços com a linha do PL errada no próprio documento** (Viver 09/2021, Vittia 09/2022 e CBA 09/2022): a base segue a mutação do patrimônio, que está certa. A conferência aceita as duas testemunhas.

## Prova

`testar_conferencias.py` na rodada5_base: os 45 erros plantados foram acusados, 31 na base e na comparação e 14 nos recibos. O conjunto certo de recibos passou inteiro. A parte dos recibos roda também em `tests/test_auditoria_base40.py`.
