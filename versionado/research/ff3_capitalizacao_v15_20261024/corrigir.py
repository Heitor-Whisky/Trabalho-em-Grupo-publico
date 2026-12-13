"""Capitalização documental do FF3 da v15 (24/10/2026): a da v12.4 com as quantidades da Azul que o FF3 não tem (2018-03 e 2026-03).

Executar da raiz: python data/research/ff3_capitalizacao_v15_20261024/corrigir.py
Origem: data/research/ff3_capitalizacao_v12_4_20261018/capitalizacao_documental_contemporanea.parquet (não é alterada; o sha256 é
conferido contra o saida_sha256 do manifesto da v12.4, commit a721174). Receita: a do corrigir.py da v12.4 (git show
a721174:data/research/ff3_capitalizacao_v12_4_20261018/corrigir.py). Curadoria aprovada pelo pesquisador em 24/10/2026 (proposta
azul_lnme, com as correções do verificador).
Regra 0d, quantidade_documental_fora_do_ff3 (DOCUMENTED_QUANTITIES): o FF3 só lê ITR, DFP e FRE do seu acervo. Em dois meses de
formação da Azul (BR_CVM_024112) a linha mensal fica sem valor de mercado (me_documental nulo), embora um documento da CVM anterior à
data tenha a quantidade de ações:
- 2018-03 (d 29/03/2018): o FF3 não tem documento antes do FRE 74040 (09/05/2018); a DFP 2017 (RAD 72141 v2, entregue em 09/03/2018)
  traz, na Composição do Capital (página 2, unidades), 928.965.058 ON e 321.650.720 PN, com 103.000 PN em tesouraria;
- 2026-03 (d 31/03/2026): a quantidade do FF3 (DFP 2025, 155967) é anterior à conversão das PN em ON (12/01/2026), ao grupamento de
  12/02/2026 e ao aumento de capital de 18/02/2026; a ata da RCA de 18/02/2026 (IPE 1003825, entregue no mesmo dia), página 4, dá
  54.730.851.778.811 ON, confirmada pela ata da AGE de 25/03/2026 (IPE 1019989), página 2 (grupamento de 150.000:1 só a partir de
  20/04/2026). Não há PN (estado zero_documentado no FF3, mantido).
Condição (correção 3 do verificador): só a linha de finalidade mensal com me_documental nulo e com pelo menos uma classe de quantidade
positiva na entrada cujo estado no SRC esteja em {ausente, indeterminado}; as classes zeradas na entrada têm de estar zero_documentado
com quantidade 0 no SRC. Falha (SystemExit) se: a linha não existir ou d diferir; o preço da classe na linha não for o do documento
(p_PN 38,20 em 2018-03; p_ON 0,00022883 em 2026-03; tolerância relativa 1e-9, como a v12.3); a data de entrega de algum documento que
fixa o valor for posterior a d; o sha256 de alguma evidência não conferir; emitidas − tesouraria não der a quantidade.
Valor: pela convenção do FF3 (ON sem preço próprio ao preço da classe mais líquida). Em 2018-03 o valor da convenção tem de bater com o
mktcap_serie_v2 da própria linha (47.769.588.119,60); depois, a regra 0 da v12.3 (direitos_economicos_classe, ON / 75) é aplicada só a
essa linha nova. O SRC já tem a regra 0 em todas as linhas mensais da Azul (conferido abaixo); ela não é rodada de novo sobre o arquivo.
Colunas alteradas nas duas linhas (só nas classes da entrada): estado_, q_, circ_, emitidas_, tes_, doc_, tipo_doc_, versao_, ref_,
ref_efetiva_, pub_, utilizavel_desde_, idade_ (d − ref, como no FF3), me_ e, na linha, q_PN_total, idade_doc_max_dias e me_documental;
em 2018-03 também q_PNA..q_PND e me_PNA..me_PND = 0 (a DFP só tem ON e PN, como nos meses documentados vizinhos). Os sinalizadores
internos do FF3 (tem_documento, recon_*, base_documento_*, n_eventos_*, estimada_* etc.) ficam como estão: descrevem o acervo do FF3.
ECONOMIC_RATIO (evidência): a única linha direitos_economicos_classe criada leva a citação primária da razão de 75 (DFP 72141, páginas
94 e 97; ITR 147565, página 71; IPE 991388, página 2; último mês com PN: 2025-12). Essa citação substitui a do "Insper" nas linhas da
Azul do correcoes_capitalizacao.csv da v12.3, que não são reemitidas (nenhum valor muda).
Saídas: capitalizacao_documental_contemporanea.parquet (mesmo esquema, mesma ordem de linhas), correcoes_capitalizacao_v15.csv (colunas
da v12.3) e manifest.json. Idempotente: se as saídas existem e têm o mesmo conteúdo, nada é gravado; se existem com conteúdo diferente
(ou só parte delas existe), o script recusa (SystemExit) e não grava.
"""
import json
import math
from datetime import date
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SRC = ROOT / "data/research/ff3_capitalizacao_v12_4_20261018/capitalizacao_documental_contemporanea.parquet"
SRC_SHA256 = "6e12f8a5a6d0c5aa10c99e0fddbad3f4d801aa83f98a3f7b457079b95f39d63e"  # saida_sha256 do manifesto da v12.4 (a721174)
OUT = O / "capitalizacao_documental_contemporanea.parquet"
CSV = O / "correcoes_capitalizacao_v15.csv"
MANIFEST = O / "manifest.json"
EV = ROOT / "data/audits/v15_20261024/c2/evidencias"
AZUL = "BR_CVM_024112"
TOL = 1e-9
PN_CLASSES = ["PN", "PNA", "PNB", "PNC", "PND"]

# documento: (arquivo da evidência, sha256, data de entrega)
EVIDENCE = {
    "72141": ("72141_azul_dfp_2017_composicao_capital_direitos_pn.pdf", "d42c027751bb44290a4fd8b5250d0301d3791177866c6c22f747c3fe4028864d", date(2018, 3, 9)),
    "147565": ("147565_azul_itr_1t25_direitos_pn.pdf", "60c8349f9426f4acd79da0a573c5b5828c567aee33dc7841ffad717d1bc007e5", date(2025, 5, 14)),
    "991388": ("991388_azul_fato_relevante_13012026_conversao_pn_on.pdf", "941c93b974e4d2262a3f3f65516373abf6c86d6eb1b764009c13aa47f5e9688f", date(2026, 1, 13)),
    "1003825": ("1003825_azul_ata_rca_18022026_aumento_capital.pdf", "062e8ca9e873d1c2ba66ae2c20fc4bac1a1b527317fea7186d4bfc2ae04f4f96", date(2026, 2, 18)),
    "1019989": ("1019989_azul_ata_age_25032026_grupamento.pdf", "33a032080c3c5fa68ccc7a84a75a1816769bf0603dc31179e8c64de6d78195a3", date(2026, 3, 25)),
}
# company_id: (razão PN/ON em direitos econômicos, primeiro mês, evidência) — regra 0 da v12.3, aqui só para a linha nova de 2018-03
ECONOMIC_RATIO = {
    AZUL: (75, None, "Azul: a PN recebe dividendos iguais a 75 vezes os da ON e 75 vezes o valor por ON na liquidação (artigo 5º, parágrafo 3º, "
                     "do estatuto; DFP 2017, RAD 72141, entregue em 09/03/2018, nota do patrimônio líquido, página 94, e lucro por ação com a relação "
                     "de conversão de 75 ON por PN, página 97; ITR 1T25, RAD 147565, entregue em 14/05/2025, página 71), até a conversão de todas as PN "
                     "em ON à razão de 75 por 1, aprovada em 12/01/2026 e entregue em 15/01/2026 (fato relevante de 13/01/2026, IPE 991388, página 2); "
                     "último mês com PN: 2025-12; regra 0 aplicada só a esta linha nova (as linhas mensais da v12.4 já a têm)"),
}
# (company_id, ano_mes): entrada documental. "documentos" são os que fixam o valor na data (entrega <= d); "corroboracao", os posteriores.
DOCUMENTED_QUANTITIES = {
    (AZUL, "2018-03"): {
        "d": date(2018, 3, 29), "classe_preco": "PN", "preco": 38.2, "mktcap_serie_v2": 47769588119.6, "regra_ON": "direitos_economicos_classe",
        "documentos": ["72141"], "corroboracao": ["147565", "991388"],
        "classes": {
            "ON": {"doc": "72141", "tipo_doc": "DFP", "versao": 2, "ref": date(2017, 12, 31), "pub": date(2018, 3, 9), "utilizavel_desde": date(2018, 3, 9),
                   "emitidas": 928965058.0, "tes": 0.0, "q": 928965058.0,
                   "evidencia": "Azul DFP 2017 (RAD 72141 v2, entregue em 09/03/2018), página 2: 928.965.058 ON, tesouraria 0; ON ao preço da classe mais "
                                "líquida (PN, 38,20 em 29/03/2018), pela convenção do FF3, antes da regra 0"},
            "PN": {"doc": "72141", "tipo_doc": "DFP", "versao": 2, "ref": date(2017, 12, 31), "pub": date(2018, 3, 9), "utilizavel_desde": date(2018, 3, 9),
                   "emitidas": 321650720.0, "tes": 103000.0, "q": 321547720.0,
                   "evidencia": "Azul DFP 2017 (RAD 72141 v2, entregue em 09/03/2018), página 2: 321.650.720 PN menos 103.000 em tesouraria; AZUL4 a 38,20 "
                                "em 29/03/2018 (COTAHIST_A2018, BDI 02, fator de cotação 1)"},
        },
        "zeradas": ["PNA", "PNB", "PNC", "PND"],
    },
    (AZUL, "2026-03"): {
        "d": date(2026, 3, 31), "classe_preco": "ON", "preco": 0.00022883, "mktcap_serie_v2": None, "regra_ON": None,
        "documentos": ["1003825", "1019989", "991388"], "corroboracao": [],
        "classes": {
            "ON": {"doc": "IPE 1003825", "tipo_doc": "IPE", "versao": None, "ref": date(2026, 2, 18), "pub": date(2026, 2, 18), "utilizavel_desde": date(2026, 2, 18),
                   "emitidas": 54730851778811.0, "tes": None, "q": 54730851778811.0,
                   "evidencia": "Azul: ata da RCA de 18/02/2026 (IPE 1003825, entregue em 18/02/2026), página 4, e ata da AGE de 25/03/2026 (IPE 1019989), "
                                "página 2: 54.730.851.778.811 ON antes do grupamento de 150.000:1 (eficaz em 20/04/2026); sem PN desde a conversão de "
                                "12/01/2026 (IPE 991388, página 2); AZUL53 a 228,83 por lote de 1.000.000 em 31/03/2026 (COTAHIST_A2026, BDI 02); a única "
                                "tesouraria pública em d é a de 88.679 PN em 31/12/2025 (DFP 2025); o equivalente em ON depois da conversão de 75 para 1 e "
                                "do grupamento de 12/02 não está documentado em d; usam-se as emitidas (efeito de -1,6e-9 em ln)"},
        },
        "zeradas_no_src": ["PN"],
    },
}
NOTES = [
    "A citação primária da razão de 75 (ECONOMIC_RATIO acima) substitui a do 'Insper' nas 92 linhas direitos_economicos_classe da Azul do "
    "data/research/ff3_capitalizacao_v12_3_20261018/correcoes_capitalizacao.csv; essas linhas não são reemitidas e nenhum valor muda.",
    "2026-03: a única tesouraria pública em d é a de 88.679 PN em 31/12/2025 (DFP 2025); o equivalente em ON depois da conversão de 75 para 1 "
    "e do grupamento de 12/02 não está documentado em d; usam-se as emitidas (efeito de -1,6e-9 em ln).",
    "2026-03: o mktcap_serie_v2 da linha (12.530.557.080) implica cerca de 54,757 trilhões de ações (0,05% acima) e não é usado para "
    "reconciliar a quantidade: vale a do documento (RCA, AGE e o ITR 1T26 posterior concordam em 54.730.851.778.811 emitidas).",
    "2026-03: o programa de recompra de 26/03/2026 e o aviso de aumento por subscrição privada (RCA de 26/03, entregue em 02/04/2026) foram "
    "examinados e não alteram a quantidade em 31/03; o ITR 1T26 (156794, entregue em 07/05/2026) confirma 54.730.851.778.811 emitidas.",
    "2018-03: as páginas posteriores citadas na razão (ITR 147565, IPE 991388) são corroboração; o valor da linha se apoia só na DFP 72141, "
    "entregue antes de d.",
    "As linhas dezembro_formacao da Azul não aplicam a razão de 75 (herdado da v12.3); a formação lê só as linhas mensais.",
    "Registro: entrada de capitalização do FF3 (DOCUMENTED_QUANTITIES e linhas do CSV), não linha de c2/regras_valor.json.",
]


def close(a, b):
    return a is not None and b is not None and abs(a / b - 1) < TOL


def check_evidence(key, entry):
    for doc in entry["documentos"] + entry["corroboracao"]:
        name, sha, _ = EVIDENCE[doc]
        p = EV / name
        if not p.exists() or compute_file_sha256(p) != sha:
            raise SystemExit(f"{key}: evidência {doc} ausente ou com sha256 diferente ({p})")
    for doc in entry["documentos"]:
        if EVIDENCE[doc][2] > entry["d"]:
            raise SystemExit(f"{key}: documento {doc} entregue em {EVIDENCE[doc][2]}, depois de d = {entry['d']}")
    for cls, c in entry["classes"].items():
        if c["pub"] > entry["d"] or c["utilizavel_desde"] > entry["d"]:
            raise SystemExit(f"{key}: quantidade de {cls} publicada depois de d")
        if c["tes"] is not None and c["emitidas"] - c["tes"] != c["q"]:
            raise SystemExit(f"{key}: {cls} emitidas - tesouraria != quantidade")


def check_rule0_in_src(cap):
    """The v12.4 source already carries rule 0 on every Azul monthly row whose ON is priced at the PN price: it must not run again."""
    pn = pl.sum_horizontal([pl.col(f"q_{c}").fill_null(0) for c in PN_CLASSES])
    m = cap.filter((pl.col("finalidade") == "mensal") & (pl.col("company_id") == AZUL) & pl.col("p_ON").is_null() & (pl.col("q_ON") > 0) & (pn > 0)
                   & pl.col("me_ON").is_not_null())
    ratio = ECONOMIC_RATIO[AZUL][0]
    bad = m.filter(((pl.col("me_ON") * ratio / (pl.col("q_ON") * pl.col("preco_mais_liquida"))) - 1).abs() > TOL)
    if m.height == 0 or bad.height:
        raise SystemExit(f"origem sem a regra 0 da Azul em {bad.height} de {m.height} linhas mensais")
    return m.height


def correct_row(row, key, entry):
    """New values of one monthly row (dict) and the log lines of the correction."""
    d = entry["d"]
    if row["finalidade"] != "mensal" or row["d"] != d:
        raise SystemExit(f"{key}: linha mensal com d = {row['d']}, esperado {d}")
    if row["me_documental"] is not None:
        raise SystemExit(f"{key}: me_documental já preenchido na origem ({row['me_documental']})")
    filled = [c for c, v in entry["classes"].items() if v["q"] > 0 and row[f"estado_{c}"] in ("ausente", "indeterminado")]
    if sorted(filled) != sorted(entry["classes"]):
        raise SystemExit(f"{key}: classes da entrada fora de {{ausente, indeterminado}} na origem: "
                         f"{ {c: row[f'estado_{c}'] for c in entry['classes']} }")
    for c in entry.get("zeradas_no_src", []):
        if row[f"estado_{c}"] != "zero_documentado" or row[f"q_{c}"] != 0 or row[f"me_{c}"] != 0:
            raise SystemExit(f"{key}: {c} não está zero_documentado com quantidade 0 na origem")
    pc, price = entry["classe_preco"], entry["preco"]
    if not close(row[f"p_{pc}"], price) or not close(row["preco_mais_liquida"], price):
        raise SystemExit(f"{key}: preço da linha (p_{pc} {row[f'p_{pc}']}, mais líquida {row['preco_mais_liquida']}) diferente do documento ({price})")
    new = dict(row)
    for c, v in entry["classes"].items():
        new.update({f"estado_{c}": "positivo", f"q_{c}": v["q"], f"circ_{c}": v["q"], f"emitidas_{c}": v["emitidas"], f"tes_{c}": v["tes"],
                    f"doc_{c}": v["doc"], f"tipo_doc_{c}": v["tipo_doc"], f"versao_{c}": v["versao"], f"ref_{c}": v["ref"], f"ref_efetiva_{c}": v["ref"],
                    f"pub_{c}": v["pub"], f"utilizavel_desde_{c}": v["utilizavel_desde"], f"idade_{c}": (d - v["ref"]).days})
    for c in entry.get("zeradas", []):
        new.update({f"q_{c}": 0.0, f"me_{c}": 0.0})
    new["q_PN_total"] = sum((new[f"q_{c}"] or 0.0) for c in PN_CLASSES)
    new["idade_doc_max_dias"] = max(v for v in [new.get(f"idade_{c}") for c in ["ON", "PN"]] if v is not None)
    # FF3 convention: a class without its own price is valued at the price of the most liquid class
    for c in entry["classes"]:
        p = new[f"p_{c}"] if new[f"p_{c}"] is not None else new["preco_mais_liquida"]
        new[f"me_{c}"] = new[f"q_{c}"] * p
    me_cols = ["me_ON"] + [f"me_{c}" for c in PN_CLASSES]
    if any(new[c] is None for c in me_cols):
        raise SystemExit(f"{key}: valor de classe nulo depois do preenchimento")
    me_conv = sum(new[c] for c in me_cols)
    if entry["mktcap_serie_v2"] is not None and not (close(me_conv, entry["mktcap_serie_v2"]) and close(row["mktcap_serie_v2"], entry["mktcap_serie_v2"])):
        raise SystemExit(f"{key}: valor pela convenção do FF3 ({me_conv}) diferente do mktcap_serie_v2 ({row['mktcap_serie_v2']})")
    new["me_documental"] = me_conv
    cid, ano_mes = key
    log = [dict(company_id=cid, ano_mes=ano_mes, classe=c, tipo="quantidade_documental_fora_do_ff3", fator=None, q_antes=row[f"q_{c}"], q_depois=v["q"],
                me_antes_mes=row["me_documental"], me_depois_mes=me_conv, evidencia=v["evidencia"]) for c, v in entry["classes"].items()]
    if entry["regra_ON"] == "direitos_economicos_classe":
        ratio, _, ev = ECONOMIC_RATIO[cid]
        pn = sum((new[f"q_{c}"] or 0.0) for c in PN_CLASSES)
        # rule 0 preconditions (v12.3 economic_ratio): ON without its own price, positive ON and PN, ON at the most liquid price
        if not (row["p_ON"] is None and new["q_ON"] > 0 and pn > 0 and close(new["me_ON"], new["q_ON"] * new["preco_mais_liquida"])):
            raise SystemExit(f"{key}: condições da regra 0 não satisfeitas")
        me_on = new["me_ON"] / ratio
        # same arithmetic as v12.3 class_value: me_documental moves by the difference of the class value
        new["me_documental"] = new["me_documental"] - new["me_ON"] + me_on
        new["me_ON"] = me_on
        log.append(dict(company_id=cid, ano_mes=ano_mes, classe="ON", tipo="direitos_economicos_classe", fator=f"1/{ratio}", q_antes=new["q_ON"],
                        q_depois=new["q_ON"], me_antes_mes=me_conv, me_depois_mes=new["me_documental"], evidencia=ev))
    return new, log


def build():
    if compute_file_sha256(SRC) != SRC_SHA256:
        raise SystemExit("origem diferente da capitalização v12.4 registrada (sha256)")
    cap = pl.read_parquet(SRC)
    if cap.select("company_id", "ano_mes", "finalidade").is_duplicated().any():
        raise SystemExit("chave repetida na origem")
    rule0_rows = check_rule0_in_src(cap)
    idx = cap.with_row_index("_row")
    pieces, logs, changed, last = [], [], [], 0
    targets = []
    for key, entry in DOCUMENTED_QUANTITIES.items():
        check_evidence(key, entry)
        hit = idx.filter((pl.col("company_id") == key[0]) & (pl.col("ano_mes") == key[1]) & (pl.col("finalidade") == "mensal"))
        if hit.height != 1:
            raise SystemExit(f"{key}: linha mensal ausente na origem")
        targets.append((hit["_row"][0], key, entry))
    for i, key, entry in sorted(targets):
        row = cap.row(i, named=True)
        new, log = correct_row(row, key, entry)
        pieces += [cap.slice(last, i - last), pl.DataFrame([new], schema=cap.schema)]
        last = i + 1
        logs += log
        changed.append(dict(company_id=key[0], ano_mes=key[1], d=str(entry["d"]), me_antes=row["me_documental"], me_depois=new["me_documental"],
                            ln_me=math.log(new["me_documental"]),
                            colunas=sorted(c for c in cap.columns if row[c] != new[c] and not (row[c] is None and new[c] is None)), evidencia=entry["documentos"]))
    pieces.append(cap.slice(last))
    out = pl.concat(pieces)
    if out.columns != cap.columns or out.schema != cap.schema or out.height != cap.height:
        raise SystemExit("esquema ou número de linhas alterado")
    if not out.select("company_id", "ano_mes", "finalidade").equals(cap.select("company_id", "ano_mes", "finalidade")):
        raise SystemExit("ordem das linhas alterada")
    keys = pl.DataFrame([dict(company_id=c, ano_mes=m, finalidade="mensal") for c, m in DOCUMENTED_QUANTITIES]).with_columns(pl.lit(True).alias("_k"))
    mask = cap.select("company_id", "ano_mes", "finalidade").join(keys, on=["company_id", "ano_mes", "finalidade"], how="left", maintain_order="left")["_k"].is_null()
    if not out.filter(mask).equals(cap.filter(mask)):
        raise SystemExit("linha fora das entradas alterada")
    log = pl.DataFrame(logs, schema={"company_id": pl.String, "ano_mes": pl.String, "classe": pl.String, "tipo": pl.String, "fator": pl.String,
                                     "q_antes": pl.Float64, "q_depois": pl.Float64, "me_antes_mes": pl.Float64, "me_depois_mes": pl.Float64,
                                     "evidencia": pl.String}).sort("company_id", "ano_mes", "tipo", "classe")
    return cap, out, log, changed, rule0_rows


def main():
    cap, out, log, changed, rule0_rows = build()
    csv_text = log.write_csv()
    present = [p.exists() for p in (OUT, CSV, MANIFEST)]
    if any(present):
        if not all(present):
            raise SystemExit("saídas incompletas na pasta: apagar e rodar de novo, conferindo o motivo")
        same = pl.read_parquet(OUT).equals(out) and CSV.read_text("utf8") == csv_text
        if not same:
            raise SystemExit("saídas existentes com conteúdo diferente do recalculado: recusado, nada gravado")
        print(json.dumps({"saidas": "existentes e idênticas ao recalculado; nada gravado", "linhas_alteradas": changed}, ensure_ascii=False, indent=1, default=str))
        return
    out.write_parquet(OUT, compression="zstd")
    CSV.write_text(csv_text, encoding="utf8")
    manifest = {"origem": {str(SRC.relative_to(ROOT)): compute_file_sha256(SRC)},
                "receita": "git show a721174:data/research/ff3_capitalizacao_v12_4_20261018/corrigir.py",
                "evidencias": {str((EV / n).relative_to(ROOT)): {"sha256": s, "entrega": str(p)} for n, s, p in EVIDENCE.values()},
                "linhas_alteradas": changed, "correcoes_por_tipo": dict(log.group_by("tipo").len().sort("tipo").iter_rows()),
                "regra0_ja_na_origem_linhas_mensais_azul": rule0_rows, "economic_ratio": {k: {"razao": v[0], "primeiro_mes": v[1], "evidencia": v[2]}
                                                                                         for k, v in ECONOMIC_RATIO.items()},
                "notas": NOTES, "code_sha256": compute_file_sha256(Path(__file__)),
                "saida_sha256": {OUT.name: compute_file_sha256(OUT), CSV.name: compute_file_sha256(CSV)},
                "nota": "conteúdo reproduzível; os bytes do parquet mudam a cada gravação (a conferência de uma nova execução é pelo conteúdo)"}
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("origem", "evidencias", "economic_ratio", "notas")}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
