# Série de retorno total da B3 do SMLE3 (Smiles S.A. original, BR_CVM_023140) — revisão v11.2, tema E21 (05/10/2026)

É a série diária do SMLE3, com o símbolo `SMLE3.B3`. Ela é montada com a COTAHIST à vista e os proventos documentados no IPE da CVM. A companhia e o candidato estão na [E21](../../audits/revisao_v11_2_20261005/evidencias/E21_smiles_sa/LEIA_ME.md). Como o Yahoo não tem o SMLE3.SA (HTTP 404), esta série é a fonte de preço do candidato.

## Método

O script [construir.py](construir.py) é uma cópia adaptada do da [Fictor](../serie_b3_fictor_v11_20261004/LEIA_ME.md). As regras e os limiares são os mesmos de `marketdata/services/b3_total_return.py`:
- salto: |ln| > 0,4;
- junção: |ln| > 0,3;
- política v1: BDI 02, 05, 06, 07 e 08.

**Cotações** (`cotacoes.parquet`): SMLE3, ISIN BRSMLEACNOR1, 1.113 pregões de 29/04/2013 a 20/10/2017, todos com BDI 02. Não há pregão duplicado nem linhagem. O SMLS3, de outro emissor (024252), não é encadeado.

**Proventos:** a B3 não devolve os da Smiles S.A. A consulta "SMILES" (código SMLS) só traz os da Smiles Fidelidade, com data com a partir de 04/12/2017.
- Os 15 proventos vêm de `proventos_documentados.parquet` da E21.
- Desse arquivo só se leem as 13 colunas do esquema da B3.
- O mapa código → companhia é só SMLE → BR_CVM_023140.
- Não há eventos em ações.

**Identidade:** a conferência pelo fechamento anterior da B3 seria circular, porque o fechamento foi tirado da COTAHIST. No lugar dela, [identidade_documental.csv](identidade_documental.csv) confere cada provento:
- ele está ligado ao pregão da data ex do documento;
- esse pregão tem mudança de distribuição e a marca do tipo (D, J ou R).

Resultado: 15 de 15.

## Resultado ([manifest.json](manifest.json), com sha256 de insumos e saídas)

- **Proventos ligados:** 15 em 14 pregões ex. O pregão de 09/08/2013 tem dividendo e JCP.
- **Quebras de segmento** ([quebras.csv](quebras.csv)): 0.
- **Mudanças de distribuição:** 14, todas com provento ligado.
- **Marcas de dinheiro sem provento:** 0.
- **Saltos com |ln| > 0,4:** 0. Entre os pregões ex, o maior |ln| é o de 09/08/2013, com 0,072.
- **Restituição de capital** de R$ 8,170105919 por ação (ex em 04/07/2014): o fechamento passa de 46,25 para 38,02, um ln bruto de −0,0016.
- **Conferência Yahoo × B3** ([validacao_yahoo_trimestral.csv](validacao_yahoo_trimestral.csv)): nenhuma janela comparável, só o cabeçalho.
- **Esquema de series_b3.parquet:** igual, coluna a coluna e tipo a tipo, ao da série da Fictor.
- **Janelas das formações de 2015-06-30 a 2017-06-30:** nenhuma quebra ([janelas_candidatas.csv](../../audits/revisao_v11_2_20261005/evidencias/E21_smiles_sa/janelas_candidatas.csv)).

## Limitações

- O último pregão é 20/10/2017. Em 23/10/2017, cada SMLE3 foi trocado por 1 SMLS3 de outro emissor.
- A janela de 2017-06-30 fica inteira depois da extinção da 023140, em 01/07/2017. As ações continuaram negociadas como ações da Smiles S.A. até 20/10/2017.
