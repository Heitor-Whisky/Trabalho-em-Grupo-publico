# Prova de equivalência da cadeia da base no pacote (12/12/2026)

Decisão do Heitor (12/12/2026, 12:46 UTC): a cadeia da base sai dos scripts em `data/audits` e `data/research` e vira o comando
`python -m marketdata cadeia-base`, com os insumos de cada etapa declarados. Antes de valer, a cadeia do pacote tem de refazer a base da
rodada5 já montada pelos scripts (`C:/motor_execucoes/vivo_rodada5_base`, recibos em `data/audits/rodada5_base_20261212`) com todo arquivo
de dados igual por sha256. A referência é o retrato que o PC gravou às 12:50 UTC, antes de qualquer mudança
(`data/audits/conferencia_20261209/pc/parte_r5f/retrato_referencia.json` no branch `claude/rodada5-base-scripts-20261212`).

## Roteiro no PC

Fora de rodada pesada, uma etapa por vez, ambiente do `CLAUDE.md`. As etapas rodam direto, não pelo `conferir` (desde 23/12/2026 cada uma pega o `pesado.lock` sozinha): a cadeia é etapa de rodada, e o preflight reprova com `pesado.lock` presente (inclusive o do próprio `conferir`), como na referência. O checkout do código fica fora de `C:/motor_execucoes` (a vigia trata o motor como dado; hoje ela já ignora o código do projeto mesmo lá dentro, mas a referência rodou de fora). Rodando de um worktree com os dados no projeto principal, defina `MARKETDATA_ROOT` com a pasta do projeto principal e rode dela: sem isso os manifests do motor gravam caminhos absolutos. A identidade dos recibos grava os módulos relativos ao checkout do código. A rodada5_base já foi registrada (12/12, noite), e
`data/audits/rodada5_base_20261212` guarda as evidências do registro: a prova não renomeia nem escreve nada da referência. Ela usa
`config/cadeia_base/rodada5_base_prova.json`, igual à configuração da rodada5 salvo:
- staging e recibos em `C:/motor_execucoes/vivo_rodada5_base_prova` e `data/audits/rodada5_base_20261212_prova`;
- base nova num caminho que não existe (a cadeia para se a base já foi copiada);
- o catálogo lido de `C:/motor_execucoes/prova_cadeia_20261212/catalogo_live_antes_do_registro.json`: o `catalogo_live.json` atual sem a
  entrada `rodada5_base` e com `latest` como estava (o preflight da referência grava `latest` e a lista de releases, e o comparador confere).

1. Montar o catálogo da prova como acima. O rótulo continua `rodada5_base`, para os recibos saírem com os mesmos bytes.
2. `python -m marketdata cadeia-base config/cadeia_base/rodada5_base_prova.json plano` e rodar na ordem, até a trava (a cópia não roda).
   O preflight sem `--retomar`. Se a vigia parar uma etapa por abertura fora da declaração, não contornar: anotar e parar.
3. A trava deve reprovar como na referência (main 11.771 → 11.704); a regra nova entra depois, no módulo.
4. `python data/audits/cadeia_base_20261212/comparar_retrato.py <retrato_referencia.json>` (sufixo `_prova` por padrão). Num arquivo de
   texto, o comparador troca no conteúdo o nome das pastas da prova pelo da referência antes do sha256.
5. Publicar no privado (`pc/parte_cadeia`): `prova_equivalencia.json`, `aberturas/*.csv` e o log de cada comando.
6. As pastas `_prova` ficam até a revisão do PR; apagá-las depois pede OK (staging).

## O que pode diferir

Só os recibos JSON da cadeia, nos campos que registram o código: `identidade` (os scripts viraram módulos do pacote, e a configuração da
rodada entra na identidade) e, no `preflight.json`, `checagens.congelados` (saem `montar.py` e a trava do Bloco 8, entram a configuração da
linhagem e as tabelas curadas que eles liam), `checagens.git.commit` e `checagens.disco_e_trava.livre_gb`. Arquivos novos (`aberturas/<etapa>.csv`) ficam listados. Os scripts e logs da pasta antiga não
têm par. Qualquer outra diferença reprova e vai ao tópico com o arquivo e o campo.

## Resultado da prova do PR 74 (12/12/2026, 23:35 UTC; privado 468aa207, pc/parte_cadeia)

Commit 227d7878, contra o retrato de 12:50 UTC: 115 arquivos iguais, 8 iguais trocando o nome das pastas, 4 recibos só com identidade, 9 diferentes e
0 ausentes. Nenhum arquivo de dados (parquet, csv) difere. As 9 diferenças: 5 sha256 de configuração que citam as pastas `_prova` (os arquivos citados
são iguais trocando o nome); no preflight, `livres.retomar` e `livres.staging_existe` (a referência rodou com `--retomar`) e o disco; na trava, o id da
execução, a identidade e os sha256 que dependem deles (os 3 CSVs da trava-mestra iguais tirando o id; a trava de 12:50 está no privado 8b1963a1,
porque a pasta da referência foi reescrita pela _r3). A vigia, com `--so-registrar`, não registrou nenhuma abertura fora da declaração nas 8 etapas.
## Regra nova da trava (PR seguinte)

A trava da 3ª revisão independente, que registrou a rodada5_base, entra no módulo com as etapas `recontar-cenarios --lado a|b` e
`recalcular-marcas` antes da `trava`, e o portão da cópia (`copiar --so-conferir-trava`). As três chaves decididas por Heitor ficam em `trava` na
configuração. Cópias dos scripts de referência: `referencia_r3/` (do privado: trava, recálculo das marcas e recontagem do commit bed99965; `copiar_base` do ef71b3da, o que registrou a base). Um teste confere que toda função e constante deles
está nos módulos com a mesma árvore sintática, salvo as adaptadas (caminhos e chaves da configuração, identidade dos módulos).

Prova no PC, depois da prova do PR 74 (o staging `_prova` já montado):
1. Retrato sha256 das evidências registradas, no formato de `retrato_referencia.json`, com duas raízes: `data/audits/rodada5_base_20261212`
   (só `trava_aceitar_com_motivos_proprios.json`, `trava_aceitar_com_motivos_proprios_r3/**`, `cenarios/**`, `recalculo_marcas/**`) e
   `C:/motor_execucoes/rodada5_base_cenarios_4` (as capturas).
2. `cadeia-base config/cadeia_base/rodada5_base_prova.json recontar-cenarios --lado a`, depois `--lado b` (pesado, ~2 GB cada), `recalcular-marcas`,
   `trava` e `copiar --so-conferir-trava`.
3. `comparar_retrato.py <retrato das evidências>`: podem diferir a identidade (os módulos no lugar dos scripts), o sha256 dos scripts gravado nas
   capturas e no recálculo (`script`, `evidencia.scripts`), o sha256 do `entrada_prepare_frame.pkl` (o pickle guarda os caminhos `_prova`; o quadro é
   igual) e o que dele depende (`entrada_prepare_frame.sha256`, `entradas.a/b`, `evidencia.sha256`), e os sha256 de configurações que citam `_prova`.

Resultado (13/12/2026, 00:46 UTC; privado b6205210, `pc/parte_cadeia/regra_nova_trava/prova_completa`; commit 71cc7514): cadeia inteira refeita com a
vigia exigindo, nenhuma abertura fora. Trava `tudo_ok` (as 8 checagens aprovadas e os 83 cenários provados, 153 linhas, a 026441 por elegibilidade, main 11.704 linhas e 353 companhias) e o
portão da cópia aprova. Contra as evidências registradas: 181 iguais, 4 iguais trocando pastas, 15 diferentes (só os itens acima), 0 ausentes; nenhum
dado difere. Contra o retrato de 12:50: nenhum dado difere; ausentes só `trava/` e `trava.json` da regra antiga (a nova grava em
`trava_aceitar_com_motivos_proprios_r3/`).

## Depois do PR 75 (13/12/2026)

- O comparador chega a `tudo_ok` sozinho nas diferenças que a prova do PR 74 leu à mão: o id da execução da trava-mestra (campo `execucao` nos JSON,
  coluna `execucao` nos CSVs, com as mesmas linhas na mesma ordem) e o sha256 citado num recibo de um arquivo que ele mesmo aceitou (igual trocando
  pastas, só código ou só a execução). O pickle da recontagem (`entrada_prepare_frame.pkl`, que guarda os caminhos `_prova`) continua fora: o quadro
  dele é conferido pela recontagem (`refaz_o_lado`).
- A vigia passa a vigiar todo arquivo que não é código (regra invertida): antes, um arquivo fora de data/, examples/, config/ e do motor passava sem
  registro. Antes da próxima base, rodar uma vez com `--so-registrar` e conferir `aberturas/*.csv`: uma leitura de biblioteca fora do Python
  (configuração do usuário, cache) apareceria ali.
- `recontar-cenarios` e `recalcular-marcas` ganham as guardas das outras etapas: param se a base já foi copiada ou registrada, exigem o preflight
  aprovado e só escrevem nos recibos e na pasta das capturas.

## A cadeia no CI (13/12/2026)

`tests/test_cadeia_base_sintetica.py` roda a cadeia inteira, da preflight à cópia, num mundo sintético (`tests/cadeia_sintetica.py`). O mundo tem seis
companhias e duas rodadas do painel, e a base anterior é feita pelo próprio motor. Leva uns 15 segundos e nada lê de data/ do repositório. O teste
confere a ordem do `plano`, a vigia (cada etapa e cada lado limpos), os recibos, os portões e a parada por célula do painel sem causa e por arquivo
não declarado. A rodada nova repete os dados da anterior: as particularidades dos dados reais continuam com a prova por sha256 no PC.

Defeitos reais que o mundo sintético achou e que este PR corrige:
- a vigia barrava a própria configuração da cadeia, que toda etapa lê para a identidade (com a regra invertida, config/ é dado);
- a vigia tomava por leitura um `os.open` de escrita e a abertura de pasta (limpeza de pasta temporária), e não via o que o polars grava (a etapa
  relia a própria saída e parava);
- `camadas.covered` sem diferença nenhuma devolvia a tabela sem a coluna `regra`;
- `trava.origin_proof` tinha "rodada5" escrito no nome da checagem: a rodada seguinte não passaria.
