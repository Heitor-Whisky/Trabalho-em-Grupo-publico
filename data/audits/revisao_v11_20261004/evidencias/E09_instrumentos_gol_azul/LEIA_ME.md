# E09: instrumentos da GOL e da Azul (sucessões de código)

Revisão v11, 04/10/2026. Corte de dados: 01/10/2026. O resultado completo está em [resultado.json](resultado.json).

## O que foi feito

1. **Documentos.** Foram baixados 33 documentos primários da B3 e do RAD/CVM e os índices IPE de 2025 e 2026 da CVM. Cada um está em `fontes/`, registrado em [fontes.json](fontes.json) com URL, sha256, data de consulta (UTC) e data de publicação. `textos/` guarda a extração `pdftotext -layout -enc UTF-8` de cada PDF.
2. **Cotações.** A COTAHIST à vista da v11 foi lida só com filtro por código ([analisar.py](analisar.py)). Saíram as cadeias diárias, as junções, a presença e os retornos.
3. **Método.** O método foi conferido contra a v9 ([validacao_metodo.csv](validacao_metodo.csv)): presença idêntica e retorno idêntico, com diferença menor que 1e-14.
4. **Propostas.** [propor_sucessoes.py](propor_sucessoes.py) gera:
   - as entradas propostas da lista de sucessões ([sucessoes.csv](sucessoes.csv));
   - as linhas de cadastro equivalentes ([candidatos_propostos.csv](candidatos_propostos.csv));
   - a decisão por formação ([decisoes_formacoes.csv](decisoes_formacoes.csv));
   - o `resultado.json`.

Ordem de execução, da raiz do projeto:

```
python <pasta>/extrair_ipe.py
python <pasta>/completar_fontes.py
python <pasta>/analisar.py
python <pasta>/propor_sucessoes.py
```

O script `baixar.py` só baixa e registra uma fonte nova.

## Achados (conferidos na COTAHIST)

| Troca | Data | ISIN antigo → novo | Fator de cotação | Tipo | Ações novas por antiga | Documento |
|---|---|---|---|---|---|---|
| GOLL4 → GOLL54 | 12/06/2025 | BRGOLLACNPR4 → BRGOLLA01PR5 | 1 → 1.000 | mesma_classe | 1 | B3 OC 005/2025-VPE (06/06/2025) |
| AZUL4 → AZUL54 | 23/12/2025 | BRAZULACNPR4 → BRAZULA02PR3 | 1 → 10.000 | mesma_classe | 1 | B3 OC 024/2025-VPE (22/12/2025) |
| AZUL54 → AZUL53 | 13/01/2026 | BRAZULA02PR3 → BRAZULA01OR8 | 10.000 → 1.000.000 | conversao_classe (PN → ON) | 75 (aplicado pela lista) | B3 OC 004/2026-VNC (09/01/2026); atas de 12/01/2026 |
| AZUL53 → AZUL3 | 20/04/2026 | BRAZULA01OR8 → BRAZULACNOR7 | 1.000.000 → 1 | mesma_classe | 1/150.000 (já é evento B3; não reaplicar) | ata e fato relevante de 25/03/2026 |

Comum a todas as trocas:
- nenhum pregão entre o código antigo e o novo;
- nenhum negócio do código antigo depois da troca;
- documento publicado antes da troca.

Outros pontos:
- O último pregão do GOLL54 foi em 27/03/2026, como diz o fato relevante de 25/03/2026. Depois disso a GOL foi incorporada pela GLA, que não é listada.
- O grupamento 75:1 do AZUL53 em 19/02/2026 fica no mesmo código. Está no suplemento da B3, por isso não entra na lista de sucessões.

## Decisões por formação

| Companhia | Formação | Presença da cadeia (BDI v2) | Retorno | Decisão |
|---|---|---|---|---|
| GOL | 31/03/2025 | 250/250 | −89,71% (só preço) | Suspender: atravessa o ex-direito de 12/06/2025 (GOLL2; E10) |
| GOL | 30/06/2025 | 248/248 | −96,6921% | Incluir com alerta: diluição de 99,9651% homologada na janela; sensibilidade sem a linha |
| GOL | 30/09/2025 | 249/249 | +6,6550% | Incluir |
| GOL | 31/12/2025 | 250/250 | sem preço em 31/03/2026 | Suspender: saída por OPA e incorporação (E08) |
| Azul | 30/09/2025 | 249/249 | −92,62% (só preço) | Suspender: oferta com prioridade não negociável; junção com ln −0,868 > 0,3 |
| Azul | 31/12/2025 | 250/250 | −99,75% (só preço) | Suspender: conversão, grupamento e direitos AZUL12/14/16 (E10) |
| Azul | 31/03/2026 | 250/250 | −33,04% (só preço) | Suspender: grupamento e direito AZUL18 (E10) |
| Azul | **30/06/2026** | **250/250 = 1,0** | **−14,1150%** (AZUL3 de 22,60 a 19,41) | **Incluir** |

Na janela da Azul de 30/06/2026 (01/07 a 30/09/2026, retorno conhecido em 30/09/2026) não há evento:
- o dist_number fica em 102 nos 65 pregões;
- o suplemento da B3 não tem evento depois de 26/05/2026 nem dividendo;
- o IPE de julho a setembro não tem aviso de provento;
- os bônus série 4 (AZUL19) vão só a quem exerceu o AZUL18.

Resultado líquido: GOL +2 e Azul +1, como no plano.

## Limitações

- A presença passa de 95% só com a política de BDI v2 das recuperadas, que aceita o BDI 58. Sem o 58, ficaria assim:
  - GOL 30/06/2025: 5,6%;
  - GOL 30/09/2025: 32,1%;
  - Azul 30/06/2026: 34,8%.
- O suplemento da B3 guardado para a GOLL não registra a subscrição de 2025. Só a regra de junção |ln| > 0,3 a detecta.
- O ISIN do AZUL3 vem da COTAHIST e do registro da B3. O texto do fato relevante não traz o ISIN.
- A Azul em 30/09/2025 depende da decisão do usuário. A alternativa, incluir com −92,62%, já que a B3 não ajusta o preço, fica só como sensibilidade.
- Nada fora desta pasta foi alterado. A implementação na formação v11 está em `pendencias`.
