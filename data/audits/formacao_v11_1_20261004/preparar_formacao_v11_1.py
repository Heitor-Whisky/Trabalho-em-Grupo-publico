"""Insumos e configurações da formação v11.1.

Executar da raiz, depois da verificação do E19 e da tabela de correções v11.1:
    python data/audits/formacao_v11_1_20261004/preparar_formacao_v11_1.py
A formação v11.1 é a formação v11 (mesmos preços, candidatos, séries B3, volumes da COTAHIST e painel contábil v11) com três chaves:
- inputs.liquidity_successions: as sucessões de código decididas "ligar" pelo E19 e mantidas pelo verificador
  (data/audits/revisao_v11_1_20261004/evidencias/E19_sucessoes_codigos), no formato de formation_panel.liquidity_successions
  (company_id, provider_symbol do código novo, predecessor_symbol do antigo, succession_date = primeiro pregão do novo). Cada
  símbolo é conferido nos candidatos da v11;
- inputs.return_corrections: data/audits/revisao_v11_1_20261004/retornos/correcoes_v11_1.parquet (só na formação com correções);
- liquidity_volume_basis_label: volume_basis = b3_cotahist_financial_volume (o volume que a liquidez usa desde o E14).
E, se o verificador do E19 confirmar o achado E19-GETI (decisão final retirar_candidatos_geti), os candidatos da v11 com a regra do
SMLE3 (não ligar emissores diferentes) aplicada à AES Tietê Energia (BR_CVM_018970): sai o candidato GETI3 (ação da AES Tietê S.A.,
CVM 18350, incorporada em 2015, cujo preço era combinado com as demonstrações da Brasiliana) e o TIET4 perde o antecessor GETI4 e
passa a valer do seu primeiro pregão (04/01/2016, COTAHIST), sem censura à esquerda. Nenhum outro candidato muda.
Saídas: sucessoes_liquidez_v11_1.csv, candidatos_formacao_v11_1.csv (só com o achado confirmado), formacao_v11_1.json e
formacao_v11_1_sem_correcoes.json.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.services.formation_panel import SUCCESSION_COLUMNS, load_candidates

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V11 = ROOT / "data/audits/formacao_v11_20261004/formacao_v11.json"
E19 = ROOT / "data/audits/revisao_v11_1_20261004/evidencias/E19_sucessoes_codigos"
CANDIDATES = ROOT / "data/audits/formacao_v11_20261004/candidatos/candidatos_formacao_v11.csv"


def successions():
    final = {i["id"]: str(i["decisao_final"]) for i in json.loads((E19 / "verificacao.json").read_text("utf8"))["itens"]}
    s = pl.read_csv(E19 / "sucessoes_v11_1.csv", infer_schema_length=0)
    keep = s.filter(pl.col("company_id").map_elements(lambda c: final.get(c, final.get(f"E19-{c}", "")).startswith("ligar"), return_dtype=pl.Boolean))
    out = keep.select(pl.col("company_id"), pl.col("simbolo_novo").alias("provider_symbol"), pl.col("simbolo_antigo").alias("predecessor_symbol"),
                      pl.col("data_sucessao").alias("succession_date")).sort("company_id")
    c = load_candidates(CANDIDATES)
    for r in out.iter_rows(named=True):
        new = c.filter((pl.col("company_id") == r["company_id"]) & (pl.col("provider_symbol") == r["provider_symbol"]))
        old = c.filter((pl.col("company_id") == r["company_id"]) & (pl.col("provider_symbol") == r["predecessor_symbol"]))
        if not new.height or not old.height or str(new["valid_from"].min()) != r["succession_date"]:
            raise ValueError(f"sucessão sem os candidatos da v11: {r}")
    return out.select(SUCCESSION_COLUMNS), s.height - keep.height


GETI = {"company_id": "BR_CVM_018970", "drop": "GETI3", "relink": "TIET4", "relink_from": "2016-01-04"}


def candidates_v11_1():
    """v11 candidates, or the copy without the other issuer's GETI3/GETI4 when the E19 verifier confirms E19-GETI."""
    items = {i["id"]: i for i in json.loads((E19 / "verificacao.json").read_text("utf8"))["itens"]}
    item = items.get("E19-GETI")
    if not item or item["decisao_final"] != "retirar_candidatos_geti" or item["veredito"] not in ("confirmado", "corrigido"):
        return None
    lines = CANDIDATES.read_text("utf8").splitlines(keepends=True)
    col = {c: i for i, c in enumerate(lines[0].rstrip("\r\n").split(","))}
    out, dropped, relinked = [lines[0]], 0, 0
    for line in lines[1:]:
        cells = line.rstrip("\r\n").split(",")
        if cells[col["company_id"]] == GETI["company_id"] and cells[col["ticker"]] == GETI["drop"]:
            dropped += 1
            continue
        if cells[col["company_id"]] == GETI["company_id"] and cells[col["ticker"]] == GETI["relink"]:
            if cells[col["predecessor_ticker"]] != "GETI4":
                raise ValueError("TIET4 sem o antecessor GETI4 esperado")
            cells[col["predecessor_ticker"]], cells[col["valid_from"]], cells[col["left_censored"]] = "", GETI["relink_from"], "false"
            line = ",".join(cells) + line[len(line.rstrip("\r\n")):]
            relinked += 1
        out.append(line)
    if (dropped, relinked) != (1, 1):
        raise ValueError(f"candidatos da AES Tietê fora do esperado: {dropped} retirados, {relinked} religados")
    target = O / "candidatos_formacao_v11_1.csv"
    target.write_text("".join(out), encoding="utf8", newline="")
    load_candidates(target)
    return target


def main():
    table, dropped = successions()
    table.write_csv(O / "sucessoes_liquidez_v11_1.csv")
    cfg = json.loads(V11.read_text("utf8"))
    rebase = lambda p: "../formacao_v11_20261004/" + p if not p.startswith("../") else p
    inputs = {k: rebase(v) for k, v in cfg["inputs"].items() if k != "return_corrections"}
    inputs["liquidity_successions"] = "sucessoes_liquidez_v11_1.csv"
    geti = candidates_v11_1()
    if geti is not None:
        inputs["candidates"] = geti.name
    plain = {**cfg, "inputs": inputs, "output": "resultado_sem_correcoes", "liquidity_volume_basis_label": True}
    full = {**plain, "inputs": {**inputs, "return_corrections": "../revisao_v11_1_20261004/retornos/correcoes_v11_1.parquet"}, "output": "resultado"}
    for name, c in [("formacao_v11_1_sem_correcoes.json", plain), ("formacao_v11_1.json", full)]:
        (O / name).write_text(json.dumps(c, ensure_ascii=False, indent=2), encoding="utf8")
    print(table, f"\nsucessões não ligadas pelo verificador: {dropped}", "\ncandidatos:", inputs["candidates"])


if __name__ == "__main__":
    main()
