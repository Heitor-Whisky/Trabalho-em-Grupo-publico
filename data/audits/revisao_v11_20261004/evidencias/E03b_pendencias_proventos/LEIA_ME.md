# E03b — Pendências de proventos do E03

Revisão v11, 04/10/2026. Nada fora desta pasta foi alterado.

## Escopo

As 40 janelas que o verificador do E03 deixou pendentes:

- **E03-16b** (5): EUCA4 2011, PETR3 2013, EVEN3 2016, CLSC4 2021 e 2023;
- **E03-V01 a V03** (3): CSNA3 2018, EUCA3 2020, DASA3 2022;
- **E03-17b** (32): as 37 parciais de 1 pp ou mais, ou sem B3 comparável, menos as 5 do E04.

## Método

1. **Documentos.** Os documentos de cada provento vêm do índice IPE da CVM (cópias locais, `ipe_indices.json`). Foram baixados 110 documentos do RAD/CVM (`fontes/`, registrados em `fontes.json` com sha256). O texto extraído está em `textos/`.
2. **Valores.** Para cada evento, o aviso dá o valor bruto por ação e a data ex (`avisos.py`). A conferência compara esse valor com a série B3 oficial e com o fator do Yahoo. Tolerância: |D_aviso − D_fonte| / pré-ex ≤ 1e-4.
3. **Decisão** (`decidir.py`):
   - **b3_series:** a série confere com todos os eventos da janela;
   - **documental:** nenhuma das duas fontes confere;
   - **manter:** o Yahoo está certo;
   - **remetida ao E10:** a janela tem subscrição.

## Resultado

| Decisão | Janelas | Na base v9 |
|---|---:|---:|
| b3_series | 26 | 15 |
| documental | 9 | 8 |
| manter | 1 | 1 |
| remetida ao E10 | 4 | 2 |
| suspender | 0 | 0 |

Nenhuma das 36 janelas decididas aqui precisou de suspensão. As 4 remetidas ao E10 vão para suspensão se o E10 não as corrigir; elas não têm linha em `correcoes.csv` para não repetir a chave do E10.

**Destaques:**

- **CMIG3 2013-09-30:** bonificação de 30,77 % em ações PN para os detentores de ON. Nem a B3 nem o Yahoo a tratam. O retorno vai de −24,21 % para −0,58 %.
- **CSNA3 2018-06-30:** o dividendo de R$ 0,6449 foi cancelado em 29/08/2018. O Yahoo está certo e a janela fica como está.
- **CLSC4 2023, CMIG3 2014 e EQTL3 2012:** a série B3 somou só parte das parcelas registradas.
- **EUCA4 2011:** o registro repetido é duplicata, e a série está certa.
- **PETR3 2013, EVEN3 2016 e outras:** o "resíduo além do provento" vem do fechamento do Yahoo nas pontas, diferente da COTAHIST.
- **MOVI3 2019:** a diferença vem de um fator do Yahoo sem evento.
- **RADL3 2013:** a diferença vem de barras do Yahoo que não acompanham a COTAHIST.
- **PMAM3 2016:** documental com o valor declarado (R$ 0,07578245451). O valor da B3 não é explicado e o pagamento foi postergado com IGP-M. Sensibilidade: suspender.

**Convenções:**

- b3_series reinveste o provento no ex. Documental não reinveste e soma os proventos à saída.
- Bonificações entram pela razão do aviso. Quando vêm em outra classe, entram pelo fechamento dessa classe na saída.

## Arquivos

- `correcoes.csv` / `.parquet`: 35 linhas, nas colunas da tarefa.
- `decisoes.csv`: as 40 janelas.
- `resultado.json`.
- `autoconferencia.csv`: recálculo independente pela COTAHIST e pelos avisos, com a marca ex conferida. As funções da formação aplicam 23 (v9) + 15 (E03) + 35 linhas, sem chave repetida e sem interseção com E04, E03-16a ou E10 (`tmp/autoconferencia_formacao.json`).

## Pendências

Ver `resultado.json`. As quatro remetidas ao E10 vão para suspensão se o E10 não as corrigir.

## Como reexecutar (da raiz, P314)

```
python .../E03b_pendencias_proventos/montar_alvos.py
python .../E03b_pendencias_proventos/serie_b3_janelas.py
python .../E03b_pendencias_proventos/listar_ipe.py
python .../E03b_pendencias_proventos/baixar_documentos.py
python .../E03b_pendencias_proventos/decidir.py
python .../E03b_pendencias_proventos/autoconferir.py
python .../E03b_pendencias_proventos/gravar_resultado.py
```

`baixar_documentos.py` não baixa de novo o que já está em `fontes.json`.
