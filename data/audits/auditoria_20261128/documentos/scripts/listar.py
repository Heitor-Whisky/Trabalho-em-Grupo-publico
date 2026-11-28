"""Lists in the RAD every ITR, DFP and FRE delivery of the seven cases and writes the targets to download.
Run from the repository root: python data/audits/auditoria_20261128/documentos/scripts/listar.py
Output (outside git): fontes/listagem.json (all deliveries from 2011 on) and fontes/alvos.json (the ones to download).

The FRE sits in three RAD categories: EST_2 (reference years up to 2015), EST_8 (2016 to 2022) and EST_9 (2023 on). From EST_8 on the
download link has an empty fourth argument, which the pattern of marketdata/sources/cvm/rad_versions.py does not accept, so this script has its
own pattern and takes the type from the category. Rows before 2011 (old layout, VisualizaArquivo_ITR_DFP_IAN) carry no sequence and stay out;
a row from 2011 on without a link stops the script."""
import collections
import json
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[5]))
from marketdata.sources.cvm import rad_versions as rv  # noqa: E402

D = Path(__file__).resolve().parents[1] / "fontes"
LINK = re.compile(r"OpenDownloadDocumentos\('(\d+)','(\d+)','([^']*)','(\w*)'\)")
CATEGORIES = {"ITR": ["EST_3"], "DFP": ["EST_4"], "FRE": ["EST_2", "EST_8", "EST_9"]}
# case: (CVM code, ITR/DFP reference window, FRE delivery window, FRE sequences asked for by number)
CASES = {
    "LEVE3": ("8575", ("2012-03-31", "2012-12-31"), None, {"16301", "18613", "26409"}),
    "GOAU3": ("8656", ("2015-06-30", "2016-03-31"), ("2015-05-01", "2016-05-31"), {"46662"}),
    "TELB4": ("11258", ("2017-09-30", "2018-03-31"), None, {"73539"}),
    "CGRA3": ("4537", ("2019-12-31", "2020-03-31"), ("2020-01-01", "2020-07-31"), {"94077"}),
    "RNEW3": ("21636", ("2022-09-30", "2022-12-31"), ("2022-05-01", "2023-04-30"), {"115485"}),
    "AXIA3": ("2437", ("2025-09-30", "2025-12-31"), ("2025-11-01", "2026-02-28"), set()),
    "MBRF3": ("20788", ("2025-06-30", "2025-09-30"), ("2025-08-01", "2025-10-31"), set()),
}


def ask(client, cd, category):
    if not client._session:
        client._request("GET", rv.HOME_URL)
        client._session = True
    body = {"dataDe": "", "dataAte": "", "empresa": cd.zfill(6), "setorAtividade": "-1", "categoriaEmissor": "-1", "situacaoEmissor": "-1",
            "tipoParticipante": "-1", "dataReferencia": "", "categoria": category, "periodo": "3", "horaIni": "", "horaFim": "",
            "palavraChave": "", "ultimaDtRef": "false", "tipoEmpresa": "0", "token": "", "versaoCaptcha": ""}
    for attempt in range(5):
        d = client._request("POST", rv.LIST_URL, json=body, headers={"Content-Type": "application/json; charset=utf-8",
                                                                  "X-Requested-With": "XMLHttpRequest"}).json()["d"]
        if d.get("SolicitarCaptcha") == "S":
            raise SystemExit(f"RAD pediu captcha: {cd} {category}")  # never answered by the script
        if not d.get("temErro"):
            return [r for r in (d.get("dados") or "").split("&*") if r.strip()]
        client.sleep(10 * (attempt + 1))
    raise SystemExit(f"RAD recusou a listagem {cd} {category}: {d.get('msgErro')}")


def main():
    client = rv.RadClient(min_interval=1.5)
    out, targets = [], []
    for case, (cd, window, fre_window, asked) in CASES.items():
        for kind, categories in CATEGORIES.items():
            years = collections.Counter()
            for category in categories:
                for row in ask(client, cd, category):
                    dates, fields = rv.ORDER.findall(row), row.split("$&")
                    (ref, _), (day, shown) = dates[-2], dates[-1]
                    link = LINK.search(row)
                    if not link:
                        if ref[:4] >= "2011":
                            raise SystemExit(f"linha sem link: {case} {category} {row[:300]}")
                        continue
                    stamp = datetime.strptime(shown.strip(), "%d/%m/%Y %H:%M").isoformat(timespec="minutes") if ":" in shown else f"{day[:4]}-{day[4:6]}-{day[6:]}"
                    item = {"caso": case, "company_id": f"BR_CVM_{cd.zfill(6)}", "tipo_documento": kind, "sequencia": link.group(1),
                            "versao": int(link.group(2)), "referencia": f"{ref[:4]}-{ref[4:6]}-{ref[6:]}", "entrega": stamp,
                            "ativo": fields[7].strip(), "apresentacao": fields[9].strip(), "protocolo": link.group(3), "categoria_rad": category}
                    out.append(item)
                    years[ref[:4]] += 1
                    if kind == "FRE":
                        wanted = item["sequencia"] in asked or (fre_window and fre_window[0] <= stamp[:10] <= fre_window[1])
                    else:
                        wanted = window[0] <= item["referencia"] <= window[1]
                    if wanted:
                        targets.append(item)
            print(case, kind, dict(sorted(years.items())))
        missing = asked - {t["sequencia"] for t in targets if t["caso"] == case}
        if missing:
            raise SystemExit(f"{case}: sequências pedidas fora da listagem: {missing}")
    D.mkdir(parents=True, exist_ok=True)
    targets.sort(key=lambda t: (t["caso"], t["tipo_documento"], t["entrega"]))
    (D / "listagem.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf8")
    (D / "alvos.json").write_text(json.dumps(targets, ensure_ascii=False, indent=1), "utf8")
    for t in targets:
        print(t["caso"], t["tipo_documento"], t["referencia"], "v", t["versao"], t["sequencia"], t["entrega"], t["ativo"], t["apresentacao"])
    print(len(targets), "alvos", collections.Counter((t["caso"], t["tipo_documento"]) for t in targets))


if __name__ == "__main__":
    main()
