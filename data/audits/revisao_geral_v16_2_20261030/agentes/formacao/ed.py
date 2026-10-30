p="relatorio.md"
s=open(p,encoding="utf8").read()
R=[
("### 1. Valor de mercado errado por quantidade de ações em fator que não é 10^k","### 1. Valor de mercado errado: classe PN fora da soma e quantidade em fator que não é 10^k"),
("- **O que está errado:** é o irmão do erro da v15.3. A correção e o gate só enxergam 10^k com |k| ≥ 2. Um documento com quantidade fora por 11×, 5× ou 3× passa, e nenhuma flag marca a linha (`capitalizacao_restrita` e `capitalizacao_quantidade_documental` falsas).",
 "- **O que está errado:** é o irmão do erro da v15.3. A correção e o gate só enxergam 10^k com |k| ≥ 2. Uma classe inteira fora da soma, ou um documento com quantidade fora por 11×, 5× ou 3×, passa sem flag (`capitalizacao_restrita` e `capitalizacao_quantidade_documental` falsas nos casos conferidos)."),
("- **Evidência (ME da base × `mktcap_serie_v2`):**\n",
 "- **Evidência (ME da base × `mktcap_serie_v2`):**\n  - SHUL4, 48 formações de 2013-06-30 a 2026-06-30: `classe_pn_fora_do_conjunto` guarda as PN (2,04e8 em 2025-12) e `me_documental` é igual a `me_ON`. Em 2021-12, ME 6,42e8 contra 1,50e9; a soma das duas classes ao preço de 8,41 dá 1,50e9. O ME fica 2,3× abaixo e o bm 2,3× acima, sendo a PN a classe selecionada.\n"),
("O bm fica em 0,07–0,14 e salta para 0,89 em 2020-06-30, quando a quantidade volta.","O FRE de 2018 traz `q_ON` 1,0725e8, e o ITR de 2020-06-30 volta a 9,755e6. O bm fica em 0,07–0,14 e salta para 0,89 nessa data."),
("- **Muda valores:** sim, em `ln_me`, `bm` e na winsorização por data. São 11 linhas da base, 9 em `complete_mercado`.","- **Muda valores:** sim, em `ln_me`, `bm` e na winsorização por data. São 60 linhas da base (48 de SHUL4 mais 12), 56 em `complete_mercado`."),
("- **Correção:** gate e correção por excursão de quantidade (sobe ou desce mais de 1,6× e volta a ±15% sem evento de capital) com `|ln(me/mktcap_serie_v2)| > ln 2`, sem exigir 10^k.",
 "- **Correção:** incluir a classe PN de SHUL4 no conjunto e criar gate por excursão de quantidade (sobe ou desce mais de 1,6× e volta a ±15% sem evento de capital) com `|ln(me/mktcap_serie_v2)| > ln 2`, sem exigir 10^k.\n- **Hipótese a testar:** em GMAT3 (21% do total) e PRIO3 (61%), a quantidade do ITR/DFP pode ser ações em circulação livre lida como total. Se for, o conserto é no leitor do documento, não no gate."),
("- **Confiança:** alta nos casos com volta exata; média em JFEN3 e NEXP3.","- **Confiança:** alta em SHUL4 e nos casos com volta exata; média em JFEN3 e NEXP3."),
("- **Triagem pendente:** 415 das 11.756 linhas da base divergem mais de 2× de `mktcap_serie_v2`, mas a série não é gabarito. Parte é direito econômico (GOLL54, AZUL3, TFCO4). Os demais blocos pedem conferência documental: MEAL3 (0,06; 44 linhas), SHUL4 (0,43; 48), TCNO4 (0,06), SGPS3 (0,25), PDGR3 (5,1).",
 "- **Triagem pendente:** 415 das 11.756 linhas da base divergem mais de 2× de `mktcap_serie_v2`, mas a série não é gabarito. Em MEAL3 (0,06; 44 linhas) o erro é da série: 1,6e8 ações a R$ 4,97 dão os 8,1e8 do FF3. Parte é direito econômico (GOLL54, AZUL3, TFCO4). TCNO4 (0,06), SGPS3 (0,25) e PDGR3 (5,1) pedem conferência documental."),
("### 5. Momentum some em séries B3 por qualquer quebra, enquanto o Yahoo atravessa","### 5. Momentum some em séries B3 por qualquer quebra e penaliza as deslistadas"),
("- **O que está errado:** o mesmo tipo de evento anula o momentum em `.B3` e passa em `.SA`.","- **O que está errado:** o mesmo tipo de evento anula o momentum em `.B3` e passa em `.SA`, e as séries B3 são as das empresas que saíram da bolsa."),
("- **O que está errado:** `equity` é igual a `equity_total` em 99,97% das linhas com valor (conta 2.03). O ME só cobre acionistas da controladora, então o numerador e o denominador têm bases diferentes.",
 "- **O que está errado:** `equity` é igual a `equity_total` em 99,97% das linhas com valor, e o dicionário define o campo como patrimônio líquido total (leitura da definição, sem rastrear conta a conta). O ME só cobre acionistas da controladora, então o numerador e o denominador têm bases diferentes."),
("- **`instrument_candidates.py:57`:**","- **Coluna `close` do Yahoo:** vem ajustada por desdobramento, não bruta (GSHP3 em 26/03/2019: 257,76 no Yahoo, 7,16 na B3). Conferir marcas que tratem `entry_close_3m` como preço bruto (`preco_abaixo_1`, `preco_bruto_abaixo_1`).\n- **`instrument_candidates.py:57`:**"),
("Os defeitos reais estão no valor de mercado (e, por ele, no B/M), nas sucessões","Os defeitos reais estão no valor de mercado (e, por ele, no B/M; SHUL4 sozinha são 48 linhas), nas sucessões"),
]
for a,b in R:
    assert s.count(a)==1,a[:50]
    s=s.replace(a,b)
open(p,"w",encoding="utf8").write(s)
print(len(s))
