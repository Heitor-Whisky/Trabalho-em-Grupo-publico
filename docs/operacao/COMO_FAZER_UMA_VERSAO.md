# Como fazer uma versão

Roteiro curto, das rodadas ao selo. As regras completas de memória estão em [ORGANIZACAO.md](ORGANIZACAO.md), e os comandos, em [CLI.md](CLI.md). Painel, formação e base levam o mesmo número.

## Antes da rodada

1. **Plano e decisões.** Registre o que muda e o que o pesquisador decidiu. Valor novo entra atrás de chave nova, desligada por padrão.
2. **Pastas e configurações.** Derive da versão anterior, com a troca conferida:
   ```powershell
   python scripts/nova_versao.py --anterior v16_1 --atual v16_2 --nova v17 --data 20261101
   python scripts/nova_versao.py --anterior v16_1 --atual v16_2 --nova v17 --data 20261101 --executar
   ```
   Depois, faça o que o script lista no fim.
3. **Código congelado.** Todo código de `marketdata/services` e `marketdata/analytics` entra antes da rodada contábil. Ele compõe a identidade da execução, e o `code` do manifesto precisa bater com o commit da entrega.
4. **Conferência da cadeia.** `python scripts/rodar_entrega.py <cadeia.json> --listar` mostra os passos sem rodar nada.

## Durante uma rodada

- **Uma rodada por vez.** Confira que não há `python` remanescente. A interface recusa uma tarefa nova se outra estiver ativa ou se a memória livre estiver abaixo do piso. Uma rodada iniciada fora da interface não conta como tarefa ativa: só o piso de memória a protege.
- **Fora do OneDrive.** Rodadas pesadas gravam em `C:/motor_execucoes/<rodada>`, destacadas e com vigia de memória.
- **Processos.** `REGEN_WORKERS=2` na regeneração; 4 na reintegração.
- **Ambiente.** `MKL_THREADING_LAYER=sequential`, `PYTHONUTF8=1` e `PYTHONHASHSEED=0`.
- **Máquina.** Na tomada e com a tampa aberta.
- **Só escreva código fora de `marketdata/`.** Nada de testes, comparadores ou leitura de `calculation_json`: testes rodados durante uma rodada já fizeram o vigia interromper a execução.
- **Retomada.** Apague só os `*.partial.parquet` da execução interrompida e rode de novo.

## Da rodada à base

A cadeia roda por `python scripts/rodar_entrega.py <cadeia.json>`, com `--desde` e `--ate` para refazer um trecho. Ela para no primeiro erro e mostra o fim do log.

1. **Cópia conferida.** Copie as saídas com `staging-copy`, conferindo o sha256, e aponte as configurações para o projeto. Nada que a entrega lê pode ficar só em `C:/motor_execucoes`.
2. **Comparador contra a versão anterior.** Nenhuma célula sem causa da lista fechada.
3. **Painel.** `release-panel` e a planilha do painel.
4. **Formação.** `formation`, variantes de limiar e trava.
5. **Base.** `prepare-estimation`, com `quality-gate` e alertas de comparabilidade.
6. **Trava-mestra.** `python -m marketdata.validation.delivery_lock <config.json>` compara duas entregas célula a célula. Toda diferença precisa de causa lida fora delas, e o programa só sai com código 0 quando tudo passa. Uma cadeia nova usa a trava-mestra, não uma cópia das travas antigas.

## Estimação

1. **Especificação antes de estimar.** Faça o commit da especificação: hipóteses, modelos, amostra, tolerâncias.
2. **Estimação.** `python -m marketdata estimate examples/estimate_<versão>.json`, pela linha de comando ou em Tarefas em segundo plano.
3. **Sem escolha posterior.** Nenhuma especificação é escolhida por significância depois de ver o resultado. Uma troca posterior é declarada como tal.

## Selo e entrega

1. **Textos.** `LEIA_ME` de cada pasta, guias, cadeia e catálogo (`ENTREGA_FINAL/catalogo.json`, com o `status` da versão e os caminhos novos).
2. **Selo duas vezes.** A segunda passada confirma que nada mudou.
3. **Conferências finais.** Suíte completa, `python scripts/verificar_clone.py` e `python scripts/gerar_referencia_cli.py --conferir`.
4. **Commit e push.** Com `git add -f` no que for de `data/` ([regras](../GIT_VERSIONAMENTO.md)). Um commit com mais de 300 arquivos pode não disparar o CI: rode `gh workflow run testes.yml` e confira o resultado.
5. **Staging.** Pergunte ao pesquisador antes de apagar. A remoção usa `staging-remove`, que recusa junções.

## Identidade do código

A identidade de uma rodada é o fecho de imports do comando (`marketdata/utils/code_identity.py`). Mudar um arquivo dentro do fecho muda a identidade das rodadas seguintes, mesmo sem mudar nenhum número. As entregas antigas não dependem do código atual: para reproduzir a v17 exatamente, use a tag `v17-final`. Depois da v17, `estimation_preparation.py` foi dividido em `marketdata/services/preparation/` e o ambiente das rodadas ganhou `MKL_CBWR=COMPATIBLE`, com os resultados conferidos: a preparação refaz a base v17 igual, e a formação fica dentro de 2,7e-14.

Toda mudança dentro do fecho precisa provar que não mexe nos números, com um controle antes: rode com o código antigo, confirme que dá a entrega, mude e rode de novo.
