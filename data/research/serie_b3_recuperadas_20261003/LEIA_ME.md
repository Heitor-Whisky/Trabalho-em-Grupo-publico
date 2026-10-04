# Séries de retorno total da B3 das 58 companhias recuperadas (03/10/2026)

Uma série diária por candidato das recuperadas (símbolo `<ticker>.B3`), pela COTAHIST mais os proventos da B3. Etapa 7c do [plano da base v9](../../../docs/pesquisa/PLANO_BASE_V9_ADIADO.md).

- **Método:** o mesmo das séries das 277 ([../serie_b3_20261002](../serie_b3_20261002/LEIA_ME.md)). O script [construir.py](construir.py) é uma cópia daquele, com as mesmas regras de `marketdata/services/b3_total_return.py` e os mesmos limiares:
  - salto: |ln| > 0,4;
  - junção de linhagem: |ln| > 0,3;
  - identidade do emissor: pelo menos 5 pregões e 90%.
- **Entradas novas:**
  - [cotações das recuperadas](../cotahist_b3_recuperadas_20261003/LEIA_ME.md), com o BDI 58 aceito e marcado;
  - [eventos das recuperadas](../eventos_b3_recuperadas_20261003/LEIA_ME.md);
  - candidatos de base das recuperadas.
- **Separação das 277:** nenhum símbolo coincide com as séries das 277, que não foram lidas nem regravadas.
- **Resultado:**
  - 95 símbolos e 207.294 pregões;
  - identidade do emissor conferida em 18 códigos, com igualdade mínima de 100%.
- **Quebras de segmento:** 292, em 61 símbolos.

  | Motivo | Quebras |
  |---|---:|
  | Subscrição ou cisão (comuns em recuperação judicial) | 219 |
  | Evento em ações sem registro na B3 | 67 |
  | Provento em dinheiro sem registro | 3 |
  | Evento registrado sem fator | 2 |
  | Junção de linhagem (LLIS3 → VSTE3, Veste) | 1 |

  Uma quebra interrompe as janelas de retorno que a atravessam.
- **Saltos sem evento:** 613 saltos acima de |ln| 0,4 sem evento nem quebra, 294 deles em ações abaixo de R$ 1. Ficam registrados em `saltos_nao_explicados.csv`, como nas 277.
  - Um exemplo é a MMX em 2021: um provável grupamento que a B3 não registra.
  - O cruzamento com o Yahoo e a classificação desses casos pertencem ao ponto 1 do plano.
- **Colunas a mais:** `series_b3.parquet` leva `bdi_code` e `bdi_alert`. [alertas_bdi58.parquet](alertas_bdi58.parquet) resume os trechos de pregões BDI 58 de cada símbolo, para o alerta por janela do ponto 4: 25 trechos em 19 símbolos, 2.894 pregões.
- **Demais saídas:** as mesmas das 277 (`quebras.csv`, `identidade_emissores.csv`, `proventos_sem_registro.csv`, `proventos_repetidos.csv`, `juncoes_linhagem.csv`, `eventos_vinculados.parquet`) e o [manifest.json](manifest.json).
