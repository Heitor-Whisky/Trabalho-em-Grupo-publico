# Referência histórica revisada — segunda rodada

## Resultado

Implementada a importação e reconciliação temporal por ocorrência, com compatibilidade
para a referência antiga. Os 19 vínculos explícitos dos oito eventos revisados são
consistentes com as chaves, participantes e regras temporais do Excel. Nenhum
conflito bloqueador foi encontrado na referência revisada pelos validadores desta
rodada. Isso não é confirmação independente da curadoria societária ou dos preços.

O Excel não foi alterado. Não houve downloads, extração integral, atualização de
dependências, commits ou alteração da geração persistente. Os 32 hashes de dados
conferidos continuam iguais aos registrados no manifesto da geração atual.

## Alterações

- `marketdata/services/reference_service.py`: importa e preserva Vinculos_Eventos,
  Dicionario, Revisao e Fontes, além das três abas anteriores; valida a chave
  composta, participantes, regra temporal, ambiguidade e conflitos; amplia os
  diagnósticos e exporta estatísticas observadas em tabela separada.
- `marketdata/cli.py`: `--details` inclui o diagnóstico dos vínculos individuais.
- `ui/app_pages/7_referencia.py`: apresenta os vínculos por ocorrência e a revisão
  externa em um novo expansor.
- `tests/test_reference_occurrences.py`: 22 novos casos sintéticos.
- `tests/test_reference_service.py`: ajusta expectativas das antigas regras
  universais de datas/quebra contábil e testa as novas tabelas exportadas. A fixture
  de reutilização disjunta passa a delimitar a validade do ISIN cadastral.
- `docs/EXTERNAL_REFERENCE.md`: contrato, regras, saídas e limitações atualizados.

ExportService e os modos `all`, `latest` e `as_of` foram reutilizados sem modificar
a seleção de versões nesta rodada. Demonstrações continuam no nível da companhia.

## Regras e rastreabilidade

Um vínculo deve identificar uma única linha de Tickers por companhia externa,
ticker, ISIN e limites do intervalo. Deve também identificar um único evento e
ser compatível com o papel e seus participantes. `encerra` exige término anterior
ao efeito; `inicia` e `retoma` exigem início no efeito; `continua` exige que o
intervalo contenha o efeito. Não há regras especiais por nome, ticker ou evento.

As linhas originais, hash da referência, fonte, regra, resultado e IDs das linhas
relacionadas são preservados. Vínculos inexistentes ou ambíguos não são associados
por aproximação. Contradições em ocorrências identificadas bloqueiam os respectivos
instrumentos; não bloqueiam a extração financeira da companhia.

Sem vínculos explícitos, candidatos são somente diagnóstico. Não se usam extremos
globais do ticker nem se presume encerramento de predecessoras ou início de
sucessoras. Uma quebra contábil isolada não altera a identidade jurídica. Nenhum
evento ou fator autoriza emenda automática de preços ou demonstrações.

## Cobertura da referência revisada

| Medida | Resultado |
|---|---:|
| Companhias totais | 486 |
| Companhias selecionadas | 337 |
| Selecionadas reconciliadas por CVM/CNPJ | 337 |
| Selecionadas com qualquer instrumento no cadastro interno | 311 |
| Selecionadas com algum instrumento solicitado correspondente | 295 |
| Intervalos totais | 982 |
| Intervalos selecionados | 715 |
| Pares companhia–ticker selecionados | 587 |
| Pares reconhecidos no cadastro existente | 416 |
| Pares complementados pela referência | 171 |
| Intervalos com correspondência cadastral | 513 |
| Eventos totais / relevantes à seleção | 45 / 42 |
| Vínculos explícitos / eventos vinculados | 19 / 8 |
| Vínculos explícitos consistentes | 19 |
| Intervalos selecionados bloqueados por conflito | 0 |
| Intervalos com cotações na geração local atual | 5 |
| Cotações correspondentes na geração atual | 1.240 |

Os controles específicos informados para esta planilha foram todos satisfeitos.
As 337 selecionadas também satisfazem, nos campos do Excel, pelo menos cinco
arquivos anuais ITR e cinco DFP, flag de critério verdadeira e status elegível.
Esses números não são constantes do programa. Não comprovam vinte trimestres
completos nem cinco anos consecutivos.

As 42 companhias sem instrumento solicitado correspondente estão listadas por ID
no JSON de cobertura, com seus diagnósticos. Esse número não deve ser confundido
com as 26 sem qualquer instrumento interno: as perguntas são diferentes.

## Casos revisados

| Evento | Resultado da validação do Excel |
|---|---|
| EVT016 | VIVT4 encerra; VIVT3 continua e pode ter início anterior ao evento. |
| EVT018 | VALE5 encerra antes de 27/11/2017; VALE3 continua. Fator 0,9342 preservado, não aplicado. |
| EVT020 | Somente NATU3 encerrado em 17/12/2019 é ligado a essa etapa. |
| EVT041 | Somente NATU3 retomado em 02/07/2025 é ligado como sucessor. |
| EVT024 | Primeiro intervalo JSLG3 encerra em 17/09/2020; SIMH3 inicia em 18/09/2020. IDs jurídicos e séries permanecem separados. |
| EVT045 | JSLG11 encerra; somente o segundo intervalo JSLG3 retoma em 11/11/2020. |
| EVT038 | BTOW3 encerra, AMER3 inicia; LAME3/LAME4 continuam após a etapa de 2021. |
| EVT044 | LAME3/LAME4 encerram na etapa final; AMER3 já existente continua. |

Esses resultados confirmam consistência interna do arquivo, não uma nova consulta
a documentos societários ou observação dos pregões nas datas de efeito.

## Testes e verificações reais

**135 testes passaram**, incluindo 22 casos novos. Cobrem receptores preexistentes,
cisão parcial, ocorrências repetidas, vínculo inexistente/ambíguo/contraditório,
campos ausentes, ISIN, participantes, regras, nulos, referência antiga, exportação
Parquet/CSV/Excel, rastreabilidade, interface, versões e não multiplicação contábil.

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
& C:/Users/hcarr/anaconda3/python.exe -m pytest -q -p no:cacheprovider --basetemp "$env:TEMP/ref_round2_verificacao"
```

O dry run da CLI com `--details` foi executado com sucesso para todas as 337
companhias, sem extração integral. A referência antiga também foi importada:
337 selecionadas, zero vínculos explícitos e eventos não presumidos corretos.

O teste real JSL usou somente os arquivos brutos locais de 2023, sem gravação de
dados de mercado: 5.014 registros financeiros e 248 cotações de JSLG3, vinculadas
apenas ao segundo intervalo. A estatística separada desse recorte contém:

- primeiro/último pregão encontrado: 02/01/2023 e 28/12/2023;
- 248 pregões com negócios, 384.018 negócios;
- volume financeiro bruto de R$ 909.552.138,00;
- cobertura `partial`, com arquivo e hash da origem.

Os seis valores estatísticos vazios das duas linhas JSLG3 permaneceram nulos no
Excel e na tabela Instrumentos. Nada foi transformado em zero, duplicado ou rateado.
Não foi possível confirmar os extremos documentais de 2020 sem COTAHIST local
desse ano. Nenhum total acima representa o intervalo histórico inteiro.

A exportação real DRE Petrobras de 2023 retornou 43 linhas tanto com PETR4 quanto
com PETR3/PETR4, confirmando ausência de multiplicação por classe.

## Pendências e comparação com a primeira rodada

A quantidade selecionada passa de 714 para 715 intervalos, mantendo 587 pares e
416 pares cadastrados. As correspondências cadastrais de intervalos passam de
512 para 513. O antigo bloqueio JSLG3 e os alertas dos eventos revisados deixam
de ocorrer com a referência revisada e as regras por ocorrência.

Há 37 eventos totais sem vínculos explícitos, dos quais 34 são relevantes à seleção.
Eles permanecem não verificados; não são conflitos bloqueadores nem prova de
ausência de evento. CVM080152/PPLA11, fora da seleção principal, continua como
referência contextual não resolvida por identificadores.

Arquivos brutos locais inventariados: COTAHIST somente 2023; ITR/DFP somente 2020
e 2023. Faltam os demais anos da janela. Não houve comprovação dos preços nas
datas históricas dos oito eventos. Também não houve validação exaustiva dos dados
das 337 companhias. O inventário de arquivos é separado da evidência de cotações.

## Utilização

Na interface: **Ferramentas → Referência e pesquisa**; informe o XLSX revisado,
execute o dry run e confira o expansor de vínculos e revisão externa.

```powershell
# Diagnóstico completo; não baixa nem extrai todo o universo.
& C:/Users/hcarr/anaconda3/python.exe -B -m marketdata reference "Base_Referencia_B3_CVM_2011_2025_revisada.xlsx" --start 2011-01-01 --end 2025-12-31 --details

# Exemplo de exportação da geração local, sem executar downloads.
& C:/Users/hcarr/anaconda3/python.exe -B -m marketdata reference "C:/caminho/referencia.xlsx" --start 2023-01-01 --end 2023-12-31 --versions all --output pesquisa.zip
```

`--from-raw` lê ZIPs já disponíveis; `--versions latest` e
`--versions as_of --as-of-date AAAA-MM-DD` continuam disponíveis. O pacote acrescenta
Vinculos_Eventos, Dicionario, Revisao, Fontes e Estatisticas_Intervalos, sem alterar
a identidade das demonstrações.

Evidências estruturadas: `reference_round2_validation.json`. Próximo passo
recomendado: revisão humana dos diagnósticos e planejamento de verificações locais
dos extremos históricos quando houver arquivos, sem presumir cobertura integral.
