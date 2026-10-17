# Pendência E03 da v12: as 10 omissões totais de provento

17/10/2026. Nada fora desta pasta foi alterado.

## Achado de partida: a pendência estava desatualizada

O texto de `docs/pesquisa/PENDENCIAS_PROXIMA_VERSAO.md` diz que as 10 omissões "ainda estão com o Yahoo". Isso não vale desde a v11:

- o verificador da revisão v11 (item **E03-16a** de `E03_omissoes_proventos/verificacao.json`) passou as 10 para `corrigir`, só com a evidência mecânica (fator do Yahoo constante num ex registrado pela B3 e marcado na COTAHIST);
- as 10 têm linha `b3_series` em `correcoes_v11_2.parquet` e em `correcoes_retorno_v12.parquet`;
- o painel da formação v11.2 já usa o retorno da série B3 (`return_correction_type_3m = b3_series`).

O que faltava era a **rota de fonte primária** do E03: só o C6b falha (barras do Yahoo fora da COTAHIST que voltam), e um documento oficial precisa confirmar o valor e a data ex, como na JHSF3, TAEE11, CPFE3 e MEAL3. Esta pasta faz essa confirmação.

## Método

1. `listar_ipe.py` procura, nos índices IPE da CVM já baixados na revisão v11 (`ipe_indices.json`, com sha256), os documentos de cada companhia pelo `Codigo_CVM`. A busca vai de 100 dias antes da aprovação até 60 dias depois da data com.
2. `baixar_documentos.py` baixou 21 documentos do RAD/CVM: avisos aos acionistas, fatos relevantes e atas. Eles estão em `fontes/`, com sha256 em `fontes.json`, e o texto extraído está em `textos/`. A pausa entre requisições é de 1 s.
3. `decidir.py` confere, para cada janela:
   - **o documento:** valor bruto por ação, tipo, posição e data ex de cada provento, com trechos literais (`documentos.csv`);
   - **a série B3 das 277:** segmento único, sem quebra nem evento em ações, e proventos em (entrada, saída] iguais aos do documento;
   - **o retorno:** recalculado com o valor do documento.
4. `verificar.py` refaz tudo sem usar a série montada:
   - preços e volumes vêm da COTAHIST à vista bruta (BDI 02, código da época: DXCO3 era DTEX3);
   - o número de distribuição muda só nas datas ex dos documentos, ou seja, não há outro evento na janela;
   - as chaves batem com as linhas vigentes e os valores são os mesmos;
   - `load_return_corrections` carrega o arquivo.

   Resultado em `verificacao.json`: **0 falhas**.

## Resultado

As 10 têm decisão **manter**: o documento confirma a B3 e a linha `b3_series` vigente continua. O retorno recalculado é igual ao vigente (|dif| ≤ 7e-13; nas SAPR4, o aviso tem 12 casas e a B3 tem 11).

| Janela | Documento (RAD/CVM) | Provento | Yahoo | Vigente = recalculado | Base v11.4 |
|---|---|---|---:|---:|:-:|
| VALE3 30/09/2011 | Ata do CA e fato relevante de 14/10/2011 | JCP 0,634329383 + dividendo 0,389334620; posição 14/10, ex 17/10/2011 | −1,1361 % | 1,2177 % | não |
| KEPL3 30/09/2012 | Fato relevante de 29/10/2012 | JCP 0,21; posição 29/10, ex 30/10/2012 | 35,2550 % | 38,0234 % | não |
| LEVE3 31/03/2013 | Aviso de 19/04/2013 | dividendo 0,35065826208 + JCP 0,1056519306; posição 19/04, ex 22/04/2013 | −11,9286 % | −10,4955 % | não |
| LEVE3 30/09/2013 | Aviso de 06/12/2013 | JCP 0,0378695681 + dividendo 0,6239412246; posição 06/12, ex 09/12/2013 | −1,2132 % | 1,2531 % | **sim** |
| SAPR4 31/03/2012 | Aviso de 19/06/2012 | JCP 0,163471869265 por PN; posição 29/06, ex 02/07/2012 (pregão de saída) | 5,5172 % | 7,7613 % | não |
| SAPR4 30/09/2012 | Aviso de 18/12/2012 | JCP 0,150519396232 por PN; posição 28/12/2012, ex 02/01/2013 (pregão de saída) | 7,4380 % | 9,2551 % | não |
| BRAP4 30/09/2012 | Fato relevante (ata do CA) de 31/10/2012 | JCP 0,650200450 por PN; posição 31/10, ex 01/11/2012 | 20,9541 % | 23,6336 % | não |
| MULT3 30/06/2013 | Fato relevante de 26/09/2013 | JCP 0,23940828; posição 26/09, ex 27/09/2013 | 2,1195 % | 2,5769 % | não |
| DXCO3 31/12/2013 | Fato relevante (ata do CA) de 17/02/2014 | JCP 0,104625244; posição 17/02, ex 18/02/2014 | −8,1876 % | −7,3599 % | **sim** |
| ABEV3 30/06/2025 | Aviso de 30/07/2025 (entregue em 31/07) | dividendo 0,1283; posição 07/08, ex 08/08/2025 | −9,6413 % | −8,7072 % | **sim** |

Valores em R$ por ação, brutos (antes do IR de 15 % sobre JCP).

**Notas por janela:**

- **SAPR4:** o ex cai no pregão de saída. Na convenção (entrada, saída], o provento entra, porque o fechamento de saída já é ex.
- **BRAP4:** o dividendo de 0,310670961 do mesmo fato relevante tem base de 27/04/2012 e fica fora da janela.
- **DXCO3:** o documento não traz a data ex. Ela é o pregão seguinte à posição, marcado J na COTAHIST da DTEX3. O JCP de 16/12/2013 fica fora da janela.
- **KEPL3:** o ex do grupamento foi em 28/08/2012, antes da entrada.

**Linhas da base v11.4 afetadas:** nenhuma muda de valor. As três janelas que estão na base (LEVE3 2013-09, DXCO3 2013, ABEV3 2025) já trazem o retorno B3 em `return_raw`, e agora ele está confirmado por documento.

## `correcoes_propostas.parquet`

São 10 linhas no esquema e na ordem de colunas de `correcoes_v11_2.parquet`, todas `b3_series`, com os **mesmos valores** das linhas vigentes.

- A única diferença é a evidência: o texto vigente recebe a citação do documento (arquivo, protocolo IPE, data de entrega, sha256) e o retorno recalculado.
- É o mesmo procedimento do E15, que só acrescentou evidência às linhas do E03.
- **As linhas substituem as de mesma chave; não se somam a elas.** `apply_return_corrections` recusa chave repetida, então quem integrar deve tirar as 10 linhas E03-16a antes de anexar estas.
- A troca não muda nenhum retorno.

## As 5 "diferenças além do provento"

Nenhuma ação nova é necessária. As 5 já usam `b3_series` na v11.2 e na v12, e estão na base v11.4:

- **LREN3 31/03/2014, SAUD3 31/03/2014 e HYPE3 31/03/2017:** o E03-16a mostrou que o C5 falhava só pelo arredondamento de proventos refletidos. Descontado esse efeito, o resíduo fica entre 3e-7 e 6e-7.
- **PETR3 31/03/2013:** E03b-02. O comunicado de 29/04/2013 confere com a B3, e o resíduo vem do fechamento do Yahoo nas pontas.
- **EVEN3 31/03/2016:** E03b-03. Os avisos de 22/04 e 05/05/2016 conferem com a B3, e o resíduo tem a mesma origem.

## Arquivos

- **Scripts:**
  - `listar_ipe.py`;
  - `baixar_documentos.py`;
  - `decidir.py`;
  - `verificar.py`.
- **Saídas:**
  - `eventos_alvo.csv`;
  - `ipe_candidatos.csv`;
  - `documentos.csv`;
  - `decisoes.csv`, com as 15 janelas e os retornos Yahoo, do painel v11.2 e recalculado;
  - `correcoes_propostas.parquet`;
  - `verificacao.json`.
- **Fontes:**
  - `fontes.json`;
  - `ipe_indices.json`;
  - `fontes/`;
  - `textos/`.

**Reexecução** (da raiz, P314, com `PYTHONUTF8=1`): `listar_ipe.py`, `baixar_documentos.py` (não baixa de novo o que já está em `fontes.json`), `decidir.py` e `verificar.py`.

**Texto sugerido para o registro de pendências:** "10 omissões totais do E03: corrigidas para a série B3 desde a v11 (E03-16a) e confirmadas por fonte primária na v12 (pendencias/e03_omissoes); 5 diferenças além do provento: b3_series desde a v11 (E03-16a e E03b)."
