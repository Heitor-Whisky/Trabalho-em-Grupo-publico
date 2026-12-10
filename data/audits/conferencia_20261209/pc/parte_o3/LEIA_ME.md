# Parte O3: documentos do RAD para as 57 linhas do grupo 3 da parte O

Data: 10/12/2026. Só leitura. Nada foi gravado em `vivo_rodada4`, em `data/live` nem no repositório público. Os arquivos desta pasta são **propostas**: nenhum foi aplicado.

## O que foi feito

1. **Download.** Baixei, um por vez e com pausa de 5 s, os 21 documentos da lista `parte_o/documentos_rad_que_resolveriam.csv` (com a autorização do pesquisador na conversa, "Pode baixar", em 10/12/2026). São 13 estatutos sociais (IPE), 5 pacotes de ITR (ENET) e 3 atas do conselho da 008672 (IPE). Os 21 chegaram. Ficaram na máquina, em `C:/motor_execucoes/trava_provas_20261210/rad`, com o índice `rad/indice.csv` (documento, link, data de entrega, arquivo, sha256, tamanho). Uma cópia do índice está aqui, em `indice_rad.csv`. Os arquivos foram tratados como dados não confiáveis: pasta própria, leitura com `python -I`, `pdftotext` e `antiword`, e nada foi executado. O estatuto da 011223 é uma imagem digitalizada e foi lido na tela, página por página.
2. **Leitura.** Em cada estatuto, li os direitos de cada classe de ação e a data em que o texto foi aprovado. Nos ITR, li a composição do capital (todos os pacotes do RAD estão em milhares de ações). Nas atas da 008672, li o cancelamento das ações em tesouraria e a data de cada um.
3. **Reclassificação.** Apliquei às 57 linhas o mesmo critério da parte O. Script: `o3_4_classificar.py.txt`.
4. **Validação.** Validei a proposta com o código do master público (c0603951) e com as 140 linhas já conferidas. Script: `o3_5_validar.py.txt`, rodado por `python -m marketdata conferir --esperar`, com pico de 1,27 GB.

## O critério, em palavras simples

A trava existe porque, numa companhia com ações ON e PN, o motor dá à classe pouco negociada o preço da classe mais negociada. Isso só é correto se uma ação de cada classe vale o mesmo direito econômico. A trava só solta uma linha quando três coisas estão provadas por documento:

- **o direito:** o estatuto não dá a uma classe um múltiplo do dividendo da outra. "PN com 10% a mais" ou "prioridade num mínimo sobre o capital" passam;
- **a quantidade:** o documento dá as mesmas quantidades da linha;
- **a liquidez:** a classe mais líquida negociou no mês. Sem isso (o caso b2), a linha nunca é solta.

Um estatuto vale para o mês se, entre a assembleia que o aprovou e o fim do mês, o IPE não mostra nenhuma entrega que possa ter mudado o estatuto. Contam como possível reforma: uma entrega de estatuto, ou uma AGE, AGO/E ou AGESP com assunto em branco ou que trate de estatuto, ações, classe, conversão, capital, grupamento, desdobramento, bonificação, resgate, incorporação, cisão, fusão ou unit. É a regra da parte O; não mudei nada nela.

Um documento que dá uma quantidade diferente da linha a **desmente**, e a linha vai ao grupo 1 (erro provado).

## Resultado

| destino | linhas | companhias |
|---|---:|---|
| grupo 2: a mesma base por ação ficou provada | 1 | 014451 (2014-03) |
| grupo 1: o documento desmente a quantidade da linha | 14 | 008672 (3), 014451 (6), 016993 (4), 011215 (1) |
| grupo 3: continua sem prova | 42 | ver abaixo |

### A linha que ganhou prova (grupo 2)

- **014451, 2014-03.**
  - Direito: o estatuto de 30/04/2013 (IPE 379888) dá à PNA prioridade num dividendo mínimo de 10% ao ano sobre a sua parte do capital (art. 9º), e à PNB dividendo 10% maior que o da ON (art. 38, § 1º). Não há múltiplo.
  - Janela: nenhuma entrega no IPE que conte, entre 30/04/2013 e 31/03/2014.
  - Quantidades: o estatuto dá as mesmas da linha (4.576.432 ON, 1.313.002 PNA, 3.294.024 PNB).
  - A linha está em `proposta_liquidez_conferida_o3.json`, no esquema de `liquidez_conferida.json`.
  - Validação: lida com `ler_conferidas` junto das 140 do master, a trava cai de 75 para 74 linhas na v15.3 e de 77 para 76 na FF3 2.24 bruta. Nenhuma outra linha sai, nenhuma entra, e o fix e os casos fora dela não mudam (`validacao_o3.json`).

### As linhas desmentidas (grupo 1)

As 14 estão em `erro_provado_proposto_o3.csv`, no esquema do `erro_provado.csv`, com a camada `conferencia_o3_20261210`. O arquivo passa no `validar_erro_provado` do master, sozinho e junto das 381 linhas que já estão no registro; nenhuma delas se repete lá.

O valor corrigido segue a regra da parte O2. O "antes" é o `me_documental` mensal da FF3 2.24 bruta. O "depois" é o antes mais, em cada classe que muda, a diferença de quantidade vezes o preço dessa classe na linha.

**Correções materiais (9 linhas):**

- **014451, de 2015-10 a 2016-04 (6 linhas), de +50,7% a +54,3%.**
  - A AGE de 23/09/2015 homologou o aumento de capital (o fato relevante de 25/09/2015 está no IPE) e o estatuto passou a dar 7.184.178 ON, 1.313.002 PNA e 5.919.203 PNB.
  - A linha continua com 4.576.432 ON e 3.294.024 PNB, o capital de antes do aumento, que vem do FRE de abril de 2015.
  - É a maior correção desta parte.
- **008672, de 2017-03 a 2017-05 (3 linhas), −3,2%, −3,2% e +0,9%.**
  - As atas do conselho cancelaram ações em tesouraria: em 10/11/2016 (4.948 ON e 624.090 PN) e em 06/12/2016 (1.700.000 PN). Em 10/03/2017, o conselho propôs cancelar as 693.500 PN restantes.
  - Em circulação, isto é, emitidas menos tesouraria, ficam 38.577.343 ON e 54.793.994 PN. Os ITR de 31/03/2017 e de 30/06/2017 confirmam, em milhares e com tesouraria zero.
  - A linha de março e abril ainda tem as 57.187.494 PN de antes de 06/12/2016.
  - A de maio tira de novo a tesouraria que já tinha sido cancelada.

**Correções mínimas (5 linhas, menos de 0,003%), separadas como a O2 fez com a 014362:**

- **016993, de 2025-07 a 2025-10 (4 linhas).** Os estatutos de 30/04/2025 e de 15/09/2025 dão 14.705.350 ON e 22.241.700 PN. A linha de julho tem 14.705.370 e 22.241.714. As de agosto a outubro têm 14.705.000 e 22.241.000, que é o ITR em milhares vezes mil.
- **011215, 2011-04 (1 linha).** O estatuto de 29/04/2011 dá 739.685 PNC; a linha tem 739.683.

O pesquisador decide se as mínimas entram no registro ou só ficam anotadas.

### O que continua sem prova (grupo 3, 42 linhas)

| por que | linhas | companhias |
|---|---:|---|
| b2 (a mais líquida não negociou no mês), sozinho | 9 | 000094, 003182 (2), 008605 (2), 014362, 014605 (2017-06 e 2017-07), 020648 |
| b2 e outra falta | 7 | 013854 (4, também janela), 007544 (2, também sem estatuto), 014451 2016-05 (também quantidade) |
| sem estatuto social no IPE até o mês | 11 | 008427 (10), 014397 (1) |
| sem estatuto vigente no mês | 1 | 011215 2011-03 (o primeiro estatuto no IPE é de 29/04/2011) |
| o estatuto não tem múltiplo, mas a janela tem entrega que pode ter reformado | 12 | 003549 (2), 011223, 012696 (2), 013854 (5), 014451 2017-09, 016993 2024-03 |
| a janela e a quantidade | 1 | 010880 2026-03 |
| quantidade: os documentos não concordam | 1 | 014605 2014-06 |

Os casos de quantidade, um a um:

- **014605, 2014-06.**
  - O ITR de 30/06/2014 já traz o capital depois do aumento aprovado em 11/06/2014: 58.782 mil ON e 111.546 mil PN.
  - O IPE só dá o aumento por concluído em 16/07/2014. A linha tem o estado de antes.
  - Os documentos não concordam sobre a data, e nenhum dá o estado de antes em unidades.
- **014451, 2016-05 e 2017-09.**
  - Os estatutos de 23/09/2015 e de 24/06/2016 dão 7.184.178 ON e 5.919.203 PNB.
  - O FRE de 10/05/2016, entregue entre os dois, dá 7.184.187 e 5.919.194, como a linha. É uma diferença de 9 ações em cada classe, com os documentos em conflito.
  - Não tomei nenhum lado. Em 2016-05 a linha também é b2. Em 2017-09 a janela também não está limpa.
- **010880, 2026-03.**
  - O ITR de 31/03/2026 está em milhares e não divide a PN nem a tesouraria entre PNA e PNB.
  - A janela também tem 5 entregas que contam.

## Leituras dos estatutos (todas sem múltiplo)

| companhia | estatuto | direito |
|---|---|---|
| 003549 | 26/04/2006 | uma só PN, com prioridade num dividendo mínimo de 6% sobre o capital e participação igual à da ON |
| 010880 | 05/09/2014 | PNA com dividendo fixo de 10%; PNB com mínimo de 10%; cada PN com dividendo pelo menos 10% maior que o da ON |
| 011215 | 29/04/2011 | PNA, PNB e PNC com as mesmas vantagens; PNB e PNC só diferem na transferência (FINOR) |
| 011223 | 10/12/2015 (imagem) | PN com dividendo 10% maior que o da ON |
| 012696 | 27/07/2020 (o de 2021 é igual) | PNA com prioridade e dividendo pelo menos igual ao da ON; PNB (FINOR) com 6% sobre o capital da classe |
| 013854 | 30/04/2009 | uma só PN, com participação igual à da ON |
| 014451 | 30/04/2013, 23/09/2015 e 24/06/2016 (mesmo texto) | PNA com mínimo de 10% sobre a sua parte do capital; PNB com dividendo 10% maior que o da ON |
| 016993 | 06/06/2022, 30/04/2025 e 15/09/2025 | uma só PN, com dividendo 10% maior que o da ON |

O direito está provado no texto em todas as companhias. O que barra a maioria das linhas é a janela do IPE, não o estatuto.

## Duas regras que o pesquisador pode querer decidir (não aplicadas)

1. **Estatuto igual dos dois lados da janela.** Quando há um estatuto antes e outro depois do mês, e os dois têm o mesmo texto de direitos, nenhuma reforma no meio mudou o direito. A 012696 é o caso: os estatutos de 2020 e de 2021 são iguais, e a AGE de 23/11/2020 tem assunto em branco.
   - A regra seria: "se o estatuto seguinte no IPE tem o mesmo direito das classes, a janela entre os dois não barra".
   - Para as outras companhias, valeria igual, mas exigiria baixar o estatuto seguinte de cada uma.
2. **AGE só de capital.** Várias janelas falham por uma AGE de aumento de capital ou de grupamento (003549 em 2010, 013854 em 2015). Essas AGE mudam a quantidade de ações, mas costumam não mudar o direito de cada ação.
   - A regra seria: "a assembleia que só trata de capital ou grupamento não barra o direito, se a ata mostra que o artigo das vantagens das classes não mudou".
   - Exige ler a ata de cada uma.

As duas ampliam o que conta como prova, e por isso a decisão é do pesquisador.

## Coleta dos FRE (fora desta parte)

A coleta dos FRE pelo RAD, em `C:/motor_execucoes/fre_versoes_rad_20261207`, segue parada em 18.487 de 25.013 arquivos, porque a guarda de disco do coletor exige 8 GB livres. Hoje o disco C: tem cerca de 1,4 GB livres. Não apaguei nada. Para retomar, é preciso liberar espaço; a decisão do que apagar é do pesquisador.

## Arquivos

- `classificacao_o3.csv`: as 57 linhas. Para cada uma: o grupo da parte O, o grupo e o motivo na O3, o estatuto vigente e a sua leitura, a janela e o número de entregas que contam, os documentos com sha256, a explicação da quantidade, e o antes e o depois do valor.
- `proposta_liquidez_conferida_o3.json`: 1 linha nova para o `liquidez_conferida.json`.
- `erro_provado_proposto_o3.csv`: 14 linhas para o `erro_provado.csv`, das quais 9 materiais e 5 mínimas.
- `erro_provado_proposto_o3_com_controle.csv`: as mesmas 14 linhas, com o valor da v15.3 e a conta de cada classe.
- `validacao_o3.json`: a trava antes e depois, nas duas tabelas, com o código do master.
- `janelas_estatuto.csv`: as entregas do IPE em cada janela.
- `composicao_itr_rad.json`: a composição do capital lida nos 5 ITR.
- `indice_rad.csv`: o índice dos 21 downloads.
- Os scripts estão em `../scripts/o3_*.py.txt`.
