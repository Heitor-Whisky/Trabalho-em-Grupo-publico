# Eventos corporativos da B3 da Atom/Fictor (BR_CVM_015423) para a formação v11 (04/10/2026)

São os proventos em dinheiro e os eventos em ações do ATOM3, a companhia recuperada pela [E12](../../audits/revisao_v11_20261004/evidencias/E12_fictor_atom/LEIA_ME.md).

## Método

O mesmo das coletas das [277](../eventos_b3_20261002/LEIA_ME.md), das [58](../eventos_b3_recuperadas_20261003/LEIA_ME.md) e das [32](../eventos_b3_v11_20261004/LEIA_ME.md): mesma regra de consulta, de nome e de paginação e o mesmo endpoint público da B3 (`listedCompaniesProxy/CompanyCall`). O script é [coletar_eventos.py](coletar_eventos.py), uma cópia adaptada do das 32.

- **Código do candidato:** ATOM, de [candidatos_fictor_base.csv](../../audits/formacao_v11_20261004/candidatos/fictor/candidatos_fictor_base.csv).
- **Códigos auxiliares do mesmo emissor** (CVM 015423, posteriores ao período): FICT (FICT3, desde 19/12/2024) e FASA (FASA3, desde 31/08/2026).
  - A B3 guarda o cadastro e o histórico sob o código atual. Os auxiliares só servem para achar esse cadastro e os proventos do período.
  - É o mesmo tratamento de TRAD/ECOM e LVTC/WDCN nas 32.
- **O que não é consultado:** o ATED (Atom Educação, CVM 027677), que é outro emissor.
- **Sem sobreposição:** nenhum código coincide com as coletas das 277, das 58 e das 32 (o script confere).

## Resultado ([manifest.json](manifest.json))

As 6 respostas estão guardadas como vieram em `respostas/`, com sha256 no manifesto. Não houve nova tentativa nem limite de taxa.

| Código | Cadastro na B3 | Nome consultado | Proventos em dinheiro | Eventos em ações |
|---|---|---|---:|---:|
| ATOM | nenhum (`nome_cotahist`) | ATOMPAR (COTAHIST) | 3 | 0 |
| FICT | nenhum (`nome_cotahist`) | FASA (último nome da COTAHIST) | 3 | 0 |
| FASA | FASA, código CVM 15423 (`ok`) | FASA | 3 | 0 |

- **Os três dividendos:** as três consultas devolvem os mesmos registros, byte a byte. São estes:

  | Data com | Valor | Fechamento anterior |
  |---|---:|---:|
  | 28/04/2021 | R$ 0,30 | 9,45 |
  | 29/04/2022 | R$ 0,06897999492 | 2,97 |
  | 24/04/2023 | R$ 0,32038456061 | 3,12 |

  Na série, eles contam uma vez.
- **Nenhum evento em ações:** o cadastro FASA tem `stockDividends` vazio. A **bonificação de 0,1390451617 de 29/04/2022** (FRE 2022 v5, item 3.3) **não está registrada na B3**.

## Limitações

- A bonificação de 2022 vira quebra de segmento na [série](../serie_b3_fictor_v11_20261004/LEIA_ME.md), como os eventos que a B3 não registrou nas 32.
- `eventos_acoes.parquet` não tem colunas, porque não há nenhum evento em ações; o `construir.py` da série trata esse caso.
- **Só na máquina local:** `respostas/`.
