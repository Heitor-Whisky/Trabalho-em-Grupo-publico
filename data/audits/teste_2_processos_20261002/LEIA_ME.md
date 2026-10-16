# Teste de reintegração com 2 processos (02/10/2026)

**Objetivo:** confirmar se a reintegração completa cabe na memória da máquina com 2 processos em paralelo, agora que o contrato processa uma observação por vez.

**Como:**
- Usei a rodada reapresentada da v10d, a mais pesada, e reintegrei a partir das mesmas partições de origem para uma pasta de teste.
- Rodei `executar_limitado.py reintegrar … --workers 2 --piso 4` ([rodar_teste.py](rodar_teste.py)).
- A memória foi registrada a cada segundo.

## Resultado: não coube, nas duas tentativas

| Tentativa | Livre no início | Interrupção pelo vigia | Pico do grupo de processos | Menor memória livre |
|---|---:|---|---:|---:|
| 1, com outros programas abertos (ChatGPT 5,3 GB, VS Code, Comet, Node) | 14,0 GB | 48 s, depois da 7ª companhia | 10,1 GB | 4,0 GB |
| 2, com os programas fechados | 21,7 GB | 47 s, depois da 7ª companhia | 18,8 GB | **0,7 GB** |

Os registros são `memoria_tentativa1.csv`, `execucao_tentativa1.log` e `resumo_tentativa1.json`, para a primeira tentativa, e `memoria.csv`, `execucao.log` e `resumo.json`, para a segunda. Na segunda, o grupo saltou de 9 GB para 18,8 GB em 3 segundos, quando entraram juntas a BR_CVM_002437 (segunda maior saída) e a BR_CVM_002453 (CEMIG). As saídas parciais das duas tentativas foram apagadas.

## Diagnóstico: o pico é a gravação do Parquet

Cada companhia foi medida sozinha, num processo próprio ([medir_com_vigia.py](medir_com_vigia.py), [medir_one.py](medir_one.py), [variantes_gravacao.py](variantes_gravacao.py)). Só o contrato fica em 5,9 GB (BR_CVM_002437), 4,1 GB (BR_CVM_002453) e 6,6 GB (BR_CVM_015539). A gravação da partição, porém, sobe a cerca de 3 vezes o tamanho da saída em memória, e isso acontece também no código antigo:

| BR_CVM_002437 | Contrato | Gravação | Bytes iguais aos da v10d |
|---|---:|---:|---|
| Contrato antigo | 11,5 GB | 13,3 GB | sim |
| Contrato por observação | 5,8 GB | 13,8 GB | não (conteúdo idêntico) |
| Por observação, juntando os blocos antes | 5,8 GB | 14,0 GB | não |
| Por observação, gravação em fluxo (`sink_parquet`) | 5,8 GB | 14,1 GB | não |

**Bytes diferentes:** os valores relidos são idênticos, inclusive bit a bit nos números de ponto flutuante, e o esquema também. Só muda a compressão das páginas da coluna de listas `canonical_components`.

**Alternativas de gravação** ([variantes_escrita.py](variantes_escrita.py)). O arquivo relido pelo polars é idêntico ao quadro nas duas:

| BR_CVM_002437 | Pico da gravação | Tamanho do arquivo |
|---|---:|---:|
| polars, grupos de 256 linhas | 12,2 GB | 61 MB |
| pyarrow em sequência, 2.048 linhas por grupo | **8,1 GB** | 89 MB |

## Conclusão

- **A regra continua 1 processo** (`--workers 1 --piso 2`). Com 1 processo, o pico das maiores companhias fica em cerca de 14 GB, igual ao do código antigo. Convém ter pelo menos uns 18 GB livres.
- **Para 2 processos,** seria preciso trocar a gravação das partições por pyarrow em sequência (cerca de 8 GB por processo, com arquivos cerca de 45% maiores) e repetir este teste. Isso não foi feito.
