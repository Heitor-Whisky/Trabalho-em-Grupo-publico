# Eventos corporativos da B3 das 58 companhias recuperadas (03/10/2026)

São os proventos em dinheiro e os eventos em ações dos 70 códigos de emissor das recuperadas na [round14](../round14/LEIA_ME.md): os tickers dos candidatos e seus antecessores. Etapa 7c do [plano da base v9](../../../docs/pesquisa/PLANO_BASE_V9_ADIADO.md).

- **Método:** o mesmo da coleta das 277 ([../eventos_b3_20261002](../eventos_b3_20261002/LEIA_ME.md)). O script [coletar_eventos.py](coletar_eventos.py) é uma cópia daquele, com a mesma regra de consulta, de nome e de paginação e o mesmo endpoint público da B3. Só mudam as entradas:
  - os códigos vêm de [candidatos_recuperadas_base.csv](../../audits/formacao_v9_20261003/candidatos/candidatos_recuperadas_base.csv);
  - os nomes de pregão vêm da [extração da COTAHIST das recuperadas](../cotahist_b3_recuperadas_20261003/LEIA_ME.md).

  Nenhum código coincide com os 328 da coleta das 277. A pasta e as respostas daquela coleta não foram lidas nem regravadas.
- **Resultado:**
  - 1.666 registros de proventos em dinheiro e 111 eventos em ações;
  - 143 respostas guardadas como vieram em `respostas/`, com sha256 no [manifest.json](manifest.json);
  - 57 códigos com cadastro na B3 (`ok`) e 13 sem cadastro, consultados pelo nome da COTAHIST (`nome_cotahist`). Os 13 são antecessores que não existem mais: BBRK, BRTO, BTOW, CELP, CMGR, DMMO, GPCP, INPR, LIQO, LLIS, MPXE, OGSA e RNAR. As respostas vazias de cadastro são desses códigos.
  - Sem proventos em dinheiro registrados: 19 códigos (lista no manifesto).
- **Limitações:**
  - A B3 não registra todos os eventos em ações. Não há grupamento registrado para a troca LLIS3 → VSTE3 (Veste, salto de 7,5 vezes) nem para a MMX em 2021.
  - Esses saltos são tratados como nas 277: quebra de segmento na junção da linhagem, ou salto sem evento registrado em `saltos_nao_explicados.csv` das séries.
