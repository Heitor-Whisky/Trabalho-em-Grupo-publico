# Parte O4: as duas regras novas para a janela do estatuto

Data: 10/12/2026. Só leitura. Nada foi gravado em `vivo_rodada4`, em `data/live` nem no repositório público. Os arquivos desta pasta são **propostas**: nenhum foi aplicado.

## A decisão

O pesquisador aprovou em 10/12/2026 as duas regras que a O3 tinha deixado em aberto (cartão "Aceitar as duas, com documento"):

1. **Regra 1: estatuto seguinte com o mesmo texto.** Se o estatuto seguinte no IPE, o primeiro depois do mês, tem o mesmo texto de direitos das classes que o estatuto vigente no mês, a janela entre os dois não barra. Uma reforma no meio não mudou o direito, ou mudou e voltou atrás antes do estatuto seguinte.
2. **Regra 2: assembleia só de capital.** Uma assembleia da janela que só trata de capital ou de grupamento não barra, se a ata mostra que o artigo das vantagens das classes não mudou.

As duas valem igual para todas as companhias. O direito provado não basta para soltar a linha. Ela ainda precisa de duas coisas, como na parte O:

- a quantidade provada;
- a classe mais líquida com negócio no mês, ou seja, a linha não pode ser b2.

## O que foi feito

1. **Download.** Baixei do RAD 13 documentos, um por vez e com pausa de 5 s: os 4 estatutos seguintes e as 9 atas das assembleias que contam nas janelas. O cartão do pesquisador autorizou ("Baixo os estatutos seguintes e as atas das assembleias").
   - Os 13 chegaram. Estão em `C:/motor_execucoes/trava_provas_20261210/rad`, números 22 a 34. O sha256 de cada um está em `indice_rad.csv`, que é o índice da O3 com as 13 linhas novas.
   - Foram tratados como dados não confiáveis: leitura com `python -I`, `pdftotext` e `antiword`. A ata de 27/05/2019 da 011223 é digitalizada e foi lida na tela.
2. **Comparação dos textos (regra 1).** O script `o4_regra1.py.txt` tira de cada par de estatutos os mesmos trechos de direitos das classes e os compara depois de normalizar espaços, aspas e o rodapé de página. Os sete trechos, de cinco pares, saíram iguais. Os trechos ficam em `regra1_trechos.json`.
3. **Classificação.** Feita pelo `o4_2_classificar.py.txt`.
4. **Validação.** Feita pelo `o4_3_validar.py.txt`, com o código do master público atual (e6996e50, que já inclui o PR 32 e 141 linhas conferidas). Rodou por `python -m marketdata conferir --esperar`, com pico de 1,2 GB.

## Resultado nas 42 linhas que a O3 deixou no grupo 3

| destino | linhas |
|---|---:|
| grupo 2: a mesma base por ação ficou provada | 7 |
| grupo 1: o documento desmente a quantidade (correção menor que 0,01%) | 1 |
| grupo 3: continua sem prova | 34 |

Das 13 linhas cuja janela não estava limpa e que não são b2, 7 foram ao grupo 2, 1 ao grupo 1 e 5 continuam no grupo 3. As outras 29 linhas são estas:

- 16 são b2. Entre elas estão 4 da 013854, que ganharam o direito pela regra 1 mas continuam b2.
- 12 não têm estatuto no IPE.
- 1 é a 014605 em 2014-06, em que os documentos discordam sobre a quantidade.

As duas regras não alcançam nenhuma dessas 29.

### As 7 linhas que ganham prova (grupo 2)

As 7 estão em `proposta_liquidez_conferida_o4.json`.

- **012696, 2020-11 e 2020-12. Regra 1.**
  - O estatuto de 26/04/2021 repete, palavra por palavra, os parágrafos 1º e 2º do art. 6º do estatuto de 27/07/2020. O primeiro dá à PNA prioridade e dividendo pelo menos igual ao da ON; o segundo dá à PNB (FINOR) 6% sobre o capital da classe.
  - A AGE de 23/11/2020, com assunto em branco no IPE, não mudou esse texto.
  - Os dois estatutos dão 2.657.920 ON, 5.052.280 PNA e 6.200 PNB. A linha tem 2.657.920 ON e 5.058.480 PN, que é a soma da PNA com a PNB. A tabela junta as duas preferenciais numa classe só; a soma bate.
- **013854, 2022-09, 2022-10, 2023-03, 2024-01 e 2024-07. Regra 1.**
  - O estatuto de 30/04/2026 repete o art. 9º e o seu parágrafo único do estatuto de 30/04/2009: uma só PN, com participação nos lucros igual à da ON.
  - A única assembleia da janela é o grupamento de 10 para 1 aprovado em 16/11/2015. A ata também cumpre a regra 2: mudou só o art. 5º e diz que as novas ações têm "direitos idênticos". A regra 2 não foi usada aqui porque a janela começa antes de 2010 (ver a nota sobre a cobertura do IPE).
  - A ata do grupamento e o estatuto de 2026 dão 454.455 ON e 464.440 PN, como a linha.

**Validação.** Lidas com `ler_conferidas` junto das 141 linhas do master, as 7 saem da trava e nenhuma outra linha muda (`validacao_o4.json`):

- v15.3: a trava passa de 74 para 67 linhas;
- FF3 2.24 bruta: passa de 76 para 69 linhas.

### A linha desmentida (grupo 1, correção menor)

- **016993, 2024-03.** O direito ficou provado pela regra 1: o estatuto de 08/04/2024 repete os direitos do de 06/06/2022, ou seja, uma só PN, com dividendo 10% maior que o da ON.
- A quantidade da linha está errada:
  - os dois estatutos, dos dois lados do mês, dão 14.705.370 ON e 22.241.714 PN;
  - a linha tem 14.705.000 e 22.242.000, que é o ITR em milhares vezes mil.
- A correção é de −0,0007%. Pela regra do PR 32, fica à parte, em `erro_provado_menor_que_0_01_o4.csv`. O arquivo passa no `validar_erro_provado` do master, sozinho e junto do registro.
- Não há correção material nesta parte, por isso não existe `erro_provado_proposto_o4.csv`.

### As 5 linhas da janela que continuam no grupo 3

- **014451, 2017-09.**
  - O direito ficou provado pela regra 1: os arts. 9º, 10 e 38 § 1º do estatuto de 20/06/2018 são iguais aos do estatuto de 24/06/2016.
  - A quantidade não concorda entre os documentos:
    - os estatutos de 2015, 2016 e 2018 dão 7.184.178 ON e 5.919.203 PNB;
    - o FRE de maio de 2017, de onde vem a linha, dá 7.184.187 e 5.919.194, com a mesma soma.
  - Como na 2016-05 da O3, não tomei nenhum lado. O efeito é de 9 ações, quase nada.
- **010880, 2026-03.**
  - O direito ficou provado pela regra 1: o estatuto de 10/07/2026 repete os §§ 3º e 4º do art. 4º do de 2014.
  - Os dois estatutos dão o mesmo capital emitido: 856.000 ON, 784.600 PNA e 817.300 PNB.
  - Falta a quantidade: o ITR de 31/03/2026 mostra 27 mil PN em tesouraria sem dividir entre PNA e PNB, e a linha tem PNA 771.424,56, número que não sai de nenhum documento.
- **003549, 2011-02 e 2011-03.**
  - A ata da AGE de 26/03/2010 cumpre a regra 2: a pauta era só o aumento do capital (art. 5º), e a assembleia nem foi instalada, por falta de quórum.
  - Só que a janela começa em 26/04/2006, e os arquivos do IPE baixados só mostram entregas a partir de 04/01/2010. De 2006 a 2009 não se sabe se houve outra assembleia, e não há estatuto seguinte no IPE para usar a regra 1.
  - A janela de 2010 a 2011 está limpa. Com o IPE de 2006 a 2009, as duas linhas poderiam sair.
- **011223, 2024-02.** Fica fora das duas regras como foram aprovadas.
  - As quatro atas da janela mostram o estatuto intacto:
    - a AGO/E de 28/04/2017 tratou de contas, eleições, troca de jornal e rerratificação;
    - a AGE de 14/12/2017 foi só rerratificação;
    - nas AGE de 27/05/2019 e de 06/06/2019, a reforma do art. 8º (sobre a convocação da assembleia) não foi votada, por ordem judicial.
  - Mas essas assembleias não tratam só de capital ou de grupamento, e não há estatuto seguinte no IPE.

## Nota sobre a cobertura do IPE (errata da O3)

Os arquivos do IPE usados na parte O e na O3 vão de 2010 a 2026; a primeira entrega neles é de 04/01/2010. A janela da O3 começa na data do estatuto. Quando o estatuto é anterior a 2010, a parte de antes de 2010 não foi vista. Isso acontece em duas companhias:

- **003549:** estatuto de 2006;
- **013854:** estatuto de 2009.

A O3 contou "3 entregas" nessas janelas sem dizer que o começo delas não estava coberto. Nenhuma linha liberada na O3 ou no PR 32 depende disso: a 014451 em 2014-03 tem janela de 2013 a 2014.

Na O4:

- a regra 1 não depende do IPE, porque compara os dois textos, e por isso cobre a 013854;
- a regra 2 lê as assembleias que o IPE mostra, e por isso só vale quando a janela inteira está nos arquivos.

## Para o pesquisador decidir

1. **Baixar o IPE de 2006 a 2009.** São os arquivos `ipe_cia_aberta_2006.zip` a `ipe_cia_aberta_2009.zip`, dos dados abertos da CVM. Com eles, a janela da 003549 fica completa; se não houver outra assembleia, as 2 linhas saem pela regra 2. Esse download não está coberto pela autorização das atas e dos estatutos, por isso não baixei.
2. **Regra 2 para qualquer assembleia.** A regra 2 poderia valer para qualquer assembleia cuja ata mostre o artigo das vantagens intacto, não só as de capital ou grupamento. Com isso, a 011223 em 2024-02 sairia, porque as quatro atas já foram lidas.

## Arquivos

- `classificacao_o4.csv`: as 42 linhas. Para cada uma: o grupo na O3 e na O4, a regra que prova o direito e a sua prova, os estatutos vigente e seguinte, a janela, os documentos com sha256 e o antes e o depois do valor.
- `proposta_liquidez_conferida_o4.json`: 7 linhas novas para o `liquidez_conferida.json`.
- `erro_provado_menor_que_0_01_o4.csv`: 1 linha (016993 2024-03), no esquema do `erro_provado.csv`, à parte.
- `regra1_trechos.json`: os trechos comparados em cada par de estatutos.
- `validacao_o4.json`: a trava antes e depois, nas duas tabelas, com o master e6996e50.
- `indice_rad.csv`: o índice dos 34 downloads, os 21 da O3 e os 13 da O4.
- Os scripts estão em `../scripts/o4_*.py.txt`.
