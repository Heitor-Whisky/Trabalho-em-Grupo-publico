# Parte P4b: erro provado da 014605 de 2017-03 a 2018-02

Data: 10/12/2026. Só proposta e validação. Nada foi gravado em `data/live`, em `vivo_rodada4` nem no repositório público, e nenhum arquivo foi baixado. Pedido: brief do coordenador depois da P5, dentro da frente aprovada com o "pode" do pesquisador de 10/12/2026 20:23 UTC.

## O mecanismo

O conselho homologou o aumento de capital da 014605 em 24/11/2016 (IPE 014605IPE241120160104269810-63). Desde então o capital integralizado é de 73.478.111 ON e 139.432.535 PN (FRE 74949 v13).

A tabela de capitalização só passa a usar essas quantidades em 2018-03. De 2016-11 a 2018-02 ela segue com as de antes, 58.782.489 ON e 111.546.028 PN. Os meses de 2016-11 a 2017-02 já são erro provado no master (camada `conferencia_o_20261210`). Esta parte propõe os outros 12, com a mesma base.

## A regra, igual à da conferência O

- A quantidade de cada classe passa à do FRE 74949 v13.
- O FRE 83130 v7 (FRE de 2018) traz as mesmas quantidades num estado de 28/04/2017.
- Nenhum FRE do intervalo traz grupamento, desdobramento ou bonificação (17.3 vazio), e a B3 não tem evento da companhia (`documentos_b2.json` da P4). Por isso a quantidade vale o intervalo inteiro.
- O depois é o antes mais a soma, nas duas classes, de (quantidade do documento − quantidade da linha) × o preço da classe na linha. O preço é o `p_classe` ou, sem ele, `me_classe / q_classe`.
- O antes é o `me_documental` mensal da v15.3, como o brief pediu. Nas 12 linhas ele é igual ao da FF3 2.24 bruta.
- Documentos e sha256 conferidos pelo script:
  - FRE 74949 v13, `fre_cia_aberta_2017.zip`, `cb90963d…`;
  - IPE de 2016, `b216fc82…`;
  - FRE 83130 v7, `fre_cia_aberta_2018.zip`, `7a349acb…`.

## Resultado (`erro_provado_proposto_p4b.csv`, camada `conferencia_p4b_20261210`)

As 12 linhas sobem **+25,00%** sobre o antes, porque as duas classes crescem na mesma proporção (×1,25).

O efeito contra o valor que o motor do master dá hoje é outro (`quadro_p4b.csv`):

| mês | antes (v15.3) | depois | hoje no motor | depois / hoje | trava hoje |
|---|---:|---:|---:|---:|---|
| 2017-03 | 1.817.219.233 | 2.271.524.037 | 2.469.763.496 (troca da liquidez) | −8,0% | fora |
| 2017-04 | 1.846.610.477 | 2.308.263.093 | 2.554.927.755 (troca) | −9,7% | fora |
| 2017-05 | 1.876.904.564 | 2.346.130.701 | 2.691.190.569 (troca) | −12,8% | fora |
| 2017-06 | 1.876.904.564 | 2.346.130.701 | 1.876.904.564 | +25,0% | **na trava** (alta acima do limite) |
| 2017-07 | 1.876.904.564 | 2.346.130.701 | 1.876.904.564 | +25,0% | **na trava** |
| 2017-08 | 1.887.425.223 | 2.359.281.524 | 2.718.443.131 (troca) | −13,2% | fora |
| 2017-09 | 1.948.559.011 | 2.435.698.760 | 2.895.584.789 (troca) | −15,9% | fora |
| 2017-10 | 2.007.341.500 | 2.509.176.871 | 3.065.913.306 (troca) | −18,2% | fora |
| 2017-11 | 3.065.913.306 | 3.832.391.628 | 3.065.913.306 | +25,0% | fora |
| 2017-12 | 3.065.913.306 | 3.832.391.628 | 3.065.913.306 | +25,0% | fora |
| 2018-01 | 3.065.913.306 | 3.832.391.628 | 3.065.913.306 | +25,0% | fora |
| 2018-02 | 1.703.285.170 | 2.129.106.460 | 1.703.285.170 | +25,0% | fora |

Os números são iguais nas duas tabelas, v15.3 e FF3 2.24 bruta.

**Duas linhas estão na trava: 2017-06 e 2017-07.** São as mesmas da P4. Com o registro, elas saem da trava como `liquidez_classe_linha_ja_decidida`, e a trava de alta cai de 44 para 42 nas duas tabelas.

## O que o pesquisador precisa saber antes de aprovar

1. **Linha registrada não recebe a troca da liquidez.** Em 6 meses (2017-03 a 05 e 2017-08 a 10) a regra da liquidez hoje dá à PN o preço da ON e sobe o valor entre 36% e 53%. Com o registro, a PN fica com o próprio preço (8,50 a 8,65) e o valor final fica 8% a 18% **abaixo** do de hoje. É a mesma escolha das linhas de 2016-11 a 2017-02 (conferência O2: "a classe pouco negociada fica com o próprio preço").
2. **Salto em 2017-11.** De 2017-11 a 2018-01 a PN não negociou, e a própria tabela já traz a PN com o preço da ON, R$ 18,00 (`estimada_na_linha`). O depois mantém esse preço, como a regra manda: o preço que a linha usou. A série vai então de 2,51 bi em 2017-10 para 3,83 bi em 2017-11. Esse salto vem do preço estimado na tabela, não da quantidade; o registro só o multiplica por 1,25. Se o pesquisador preferir, a alternativa igual para todos é usar nessas linhas o último preço próprio da PN (8,51, de 2017-10). Isso daria cerca de 2,51 bi.
3. Em 2018-02 é a ON que não tem preço no mês, e a linha usa o da PN (10,00). Com isso o depois dá 2,13 bi, igual a 2018-03, que já tem a quantidade nova.

## Validação com o master b0479c48 (`validacao_p4b.json`)

- Leitor (`validar_erro_provado`): a proposta sozinha passa, com 12 linhas. Somada ao registro do master (400 linhas) passa, com 412. Não há sobreposição com as 4 linhas da camada O.
- Passo 1 da base inteira (`erro_provado_base_inteira`), nas duas tabelas:
  - aplicam: 12;
  - já na base, divergentes e ainda não aplicáveis: 0;
  - não há cadeia com camada antiga.
- `aplicar_base_inteira`: o `me_documental` depois de aplicado é o depois da proposta nas 12 linhas.
- Trava da liquidez (`decisoes`, com as 150 conferidas do master, sobre as classes medidas na P4):
  - v15.3: alta 44 → 42, queda 27 → 27;
  - FF3 2.24 bruta: alta 44 → 42, queda 29 → 29.
- Rodou por `python -m marketdata conferir --esperar --teto 4`, com pico de 0,38 GB.

## Arquivos

- `erro_provado_proposto_p4b.csv`: as 12 linhas, no esquema de `data/live/capitalizacao/erro_provado.csv`.
- `quadro_p4b.csv`: antes nas duas tabelas, depois, classes e preços, valor de hoje no motor e caso da trava, sem e com o registro.
- `validacao_p4b.json`: o leitor, a base inteira e a trava.
- Script: `../scripts/p4b_erro_provado.py.txt`.
