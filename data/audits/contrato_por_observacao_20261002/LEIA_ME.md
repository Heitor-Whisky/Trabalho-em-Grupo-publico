# Contrato de dependências por observação (02/10/2026)

**O que mudou:** `apply_contract` ([analytical_contract.py](../../../marketdata/services/analytical_contract.py)) passou a processar uma observação (companhia, data de referência) por vez. Ele é usado na reintegração e na integração analítica.

**Antes:** a companhia inteira virava linhas Python de uma só vez, e esse era o pico de memória das rodadas completas.

**Por que ainda usa dicionários:** a opção escolhida era "operações de colunas". Ela exigiria reproduzir byte a byte o `json.dumps` das linhagens que embutem o `calculation_json` de outras linhas como texto escapado, em cadeias de receitas. Esse é o tipo de reescrita em que a equivalência quebra sem aviso. O processamento por observação atinge o objetivo (memória) e mantém o mesmo código de cálculo:
- Só as linhas de uma observação existem como dicionários a cada momento.
- A entrada é guardada por observação como bytes IPC zstd e liberada antes de a saída ser montada.

## Como a ordem e o conteúdo ficam iguais

- **Trimestres aceitos:** as partes vêm de uma cópia dos trimestres tirada antes de qualquer receita, como na passagem inteira, em que todos os trimestres aceitos vêm antes de todas as receitas. Três receitas reescrevem trimestres (EBITDA, EBITDA estimado e FCL). O `calculation_json` das partes fica guardado só como sha256.
- **Crescimento entre linhas:** as observações são processadas em ordem de data. Assim, o crescimento lê os numeradores finais da observação t−4 de uma cópia pequena. "Observação anterior ausente" continua conferido contra todas as chaves.
- **Ordem das linhas:** a entrada não é contígua por observação (128 trechos para 64 observações na maior companhia). A saída é montada por trecho contíguo e concatenada na ordem original. As linhas de crescimento vêm por último, regra a regra.
- **Registros de mudança:** primeiro os trimestres aceitos, em ordem de chave; depois as receitas, na ordem de primeira aparição.
- **Referência:** a implementação antiga continua no módulo como `_apply_contract_whole`, para teste.
- **Funções por observação:** `accept_key` (trimestres aceitos) e `cross_row_for_key` (crescimento entre linhas). As funções antigas `apply_accepted_quarters` e `apply_cross_row_ratios` viraram invólucros dessas.
- **Identidade da reintegração:** passa a incluir o hash de `panel_growth.py`, que antes ficava de fora. Qualquer reintegração nova tem assinatura nova e precisa de pasta nova.

## Verificação

1. **Testes sintéticos** em [tests/test_analytical_contract_per_observation.py](../../../tests/test_analytical_contract_per_observation.py): blocos intercalados, trimestre reescrito por receita depois de lido como parte, crescimento com observação anterior ausente e denominador zero, nos dois modos de trimestres aceitos. A comparação inclui ordem de colunas, tipos e registros de mudança. A suíte completa passa.
2. **Todas as companhias, contra as partições gravadas na v10d.** O script [comparar.py](comparar.py) aplica o contrato novo à partição de origem de cada companhia e compara o resultado com a partição reintegrada da v10d. A comparação é exata: valores, tipos e ordem de linhas e colunas.

| Rodada de referência (v10d) | Companhias | Idênticas | Linhas | Registros de mudança | Tempo do contrato |
|---|---:|---:|---:|---:|---:|
| Reapresentada (`restated_completo`), gerada com o contrato anterior a esta mudança | 277 | **277** | 2.279.100 | 429.295 | 45,6 min |
| PIT (`pit_completo`), versão anterior do contrato, já verificada como equivalente | 277 | **277** | 2.115.900 | 389.470 | 36,8 min |

Os resultados por companhia estão em `comparacao_restated_completo.jsonl` e `comparacao_pit_completo.jsonl`. O pico registrado ali inclui a leitura da partição de referência e por isso não mede o contrato.

## Memória e tempo

O script [medir_pico.py](medir_pico.py) roda cada implementação num processo separado, um após o outro e sem nada pesado em paralelo.

| Partição (a maior de cada rodada) | Implementação antiga | Por observação | Tempo antigo → novo |
|---|---:|---:|---:|
| BR_CVM_014826, reapresentada | 14,9 GB | **7,2 GB** | 19 s → 22–30 s |
| BR_CVM_020788, PIT | 8,3 GB | **4,5 GB** | 11 s → 16 s |

O custo é um pouco mais de tempo, para compactar e descompactar as observações.

**Correção de 02/10/2026, depois do [teste com 2 processos](../teste_2_processos_20261002/LEIA_ME.md):** a tabela acima mede só o contrato. Na reintegração, cada processo também grava a partição em Parquet, e essa gravação passou a ser o pico, tanto no código antigo quanto no novo.

| BR_CVM_002437, reapresentada | Contrato | Gravação do Parquet |
|---|---:|---:|
| Implementação antiga | 11,5 GB | 13,3 GB |
| Por observação | 5,8 GB | 13,8 GB |

Por isso o pico de um processo de reintegração quase não mudou (cerca de 14 GB nas maiores companhias). O ganho do contrato vale para a etapa de cálculo e para a integração analítica, não para o pico da reintegração.

**Bytes dos arquivos:** o conteúdo é idêntico (valores, inclusive bit a bit nos números de ponto flutuante, tipos e ordem), mas a partição gravada não tem o mesmo sha256 da v10d. A única diferença física é a compressão das páginas de uma coluna de listas (`canonical_components`), que depende da divisão em blocos do quadro em memória. Uma nova reintegração terá hashes diferentes dos da v10d, com o mesmo conteúdo.

A saída da maior companhia ocupa 5,6 GB em memória, porque as receitas embutem a linhagem dos componentes. Esse é o piso de qualquer implementação que devolva o quadro inteiro.

**Recomendação de execução:** ver [ORGANIZACAO.md](../../../docs/operacao/ORGANIZACAO.md#execuções-pesadas).
