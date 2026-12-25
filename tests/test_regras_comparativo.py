"""As regras do comparativo geradas da v17 e da safra (marketdata/live/regras_comparativo.py; fase F, B5)."""
import json
import sys
from pathlib import Path

import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_live_comparativo_copiado import ACCOUNTS, _003174, _frame, _row  # noqa: E402

from marketdata.live import regras_comparativo as rc, vintage  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def catalog(monkeypatch):
    """O catálogo da v17 só existe no PC; aqui nenhuma linha tem regra."""
    monkeypatch.setattr(vintage, "release_catalog", lambda root: {"rules": []})


def _zeros(document="9000", filed="2012-03-30"):
    """DFP 2011 com o comparativo de 31/12/2010 todo zero."""
    return ([_row(document, 1, filed, c, v * 1.1, "2011-12-31", "ÚLTIMO") for c, v in ACCOUNTS.items()]
            + [_row(document, 1, filed, c, 0.0, "2010-12-31", "PENÚLTIMO", reference="2011-12-31") for c in ACCOUNTS])


OWN = [_row("5000", 1, "2011-03-30", c, v, "2010-12-31", "ÚLTIMO") for c, v in ACCOUNTS.items()]


def _generate(tmp_path, old, new):
    paths = {}
    for name, frame in (("v17", old), ("safra", new)):
        paths[name] = []
        if frame is not None:
            paths[name] = [tmp_path / f"{name}.parquet"]
            frame.write_parquet(paths[name][0])
    out = tmp_path / "saida"
    return rc.generate(ROOT, paths["v17"], paths["safra"], out, buckets=3), out


def test_o_documento_da_safra_ganha_a_regra_que_so_a_v17_nao_dava(tmp_path):
    summary, _ = _generate(tmp_path, _frame(OWN), None)
    assert summary["regras"]["zero_comparativo"]["regras_novas"] == 0
    summary, out = _generate(tmp_path, _frame(OWN), _frame(_zeros()))
    zero = summary["regras"]["zero_comparativo"]
    assert zero["regras_novas"] == zero["regras_novas_em_documento_da_safra"] == len(ACCOUNTS) and zero["regras_novas_em_documento_da_v17"] == 0
    rules = json.loads((out / "zero_comparativo_regras_propostas.json").read_text("utf8"))["rules"]
    assert {r["match"]["document_id"] for r in rules} == {"9000"}
    assert {r["review_date"] for r in rules} == {"2026-12-14"}  # a versão da regra termina em letra (20261214c)


def test_em_processos_separados_o_resultado_e_o_mesmo(tmp_path):
    """run() troca de processo para devolver a memória; os arquivos saem iguais aos de um processo só."""
    old, new = tmp_path / "v17.parquet", tmp_path / "safra.parquet"
    _frame(OWN).write_parquet(old)
    _frame(_zeros()).write_parquet(new)
    for separate in (False, True):
        rc.generate(ROOT, [old], [new], tmp_path / str(separate), buckets=3, separate=separate)
    names = sorted(p.name for p in (tmp_path / "False").iterdir())
    assert len(names) >= 4 and names == sorted(p.name for p in (tmp_path / "True").iterdir())
    assert all((tmp_path / "False" / n).read_bytes() == (tmp_path / "True" / n).read_bytes() for n in names)


def test_o_documento_da_v17_desmentido_pela_safra_tambem_ganha_a_regra(tmp_path):
    """O balanço posterior que mostra a cópia pode ser de uma das duas fontes: a leitura é uma só."""
    whole = _003174()
    summary, _ = _generate(tmp_path, whole.filter(pl.col("exercise_order") == "PENÚLTIMO"), whole.filter(pl.col("exercise_order") == "ÚLTIMO"))
    copied = summary["regras"]["comparativo_copiado"]
    assert copied["regras_novas"] == copied["regras_novas_em_documento_da_v17"] > 0


def test_a_linha_repetida_fica_a_da_v17_e_a_divergencia_e_contada(tmp_path):
    rows = _zeros()
    summary, _ = _generate(tmp_path, _frame(OWN + rows), _frame(rows))
    assert summary["linhas_divergentes"] == 0 and summary["linhas_lidas"] == len(OWN) + len(rows)
    changed = [r | {"analytic_value": 7.0} if r["exercise_order"] == "PENÚLTIMO" else r for r in rows]
    summary, out = _generate(tmp_path, _frame(OWN + rows), _frame(changed))
    assert summary["linhas_divergentes"] == len(ACCOUNTS) == pl.read_csv(out / "linhas_divergentes.csv").height
    assert summary["regras"]["zero_comparativo"]["regras_novas"] == len(ACCOUNTS)  # o zero da v17 é o que vale


def test_a_linha_que_ja_tem_regra_nao_volta(tmp_path, monkeypatch):
    rows = _zeros()
    known = [r["canonical_id"] for r in rows if r["exercise_order"] == "PENÚLTIMO"][:3]
    monkeypatch.setattr(vintage, "release_catalog", lambda root: {"rules": [{"match": {"canonical_id": c}} for c in known]})
    summary, _ = _generate(tmp_path, _frame(OWN + rows), None)
    assert summary["regras"]["zero_comparativo"]["linhas_ja_com_regra"] == 3 and summary["regras"]["zero_comparativo"]["regras_novas"] == len(ACCOUNTS) - 3


def test_a_safra_e_tratada_como_no_preparo_sem_o_documento_retirado(tmp_path, monkeypatch):
    out_of_curation = next(iter(rc.ingest.CURATED_OUT))
    frame = _frame(OWN + _zeros(out_of_curation))
    monkeypatch.setattr(vintage, "archives", lambda folder: [("dfp", 2011, tmp_path / "x.zip"), ("itr", 2011, tmp_path / "y.zip")])
    lots = []
    monkeypatch.setattr(rc.ingest, "load_reference", lambda root, targets: lots.append(targets) or targets)
    company = frame["company_id"][0]
    monkeypatch.setattr(rc.ingest, "treat", lambda path, kind, year, reference, start, end: frame if kind == "dfp" and company in reference else None)
    paths = rc.vintage_rows(ROOT, tmp_path / "safra_x", tmp_path / "linhas", ["BPA", "BPP"])
    chosen = pl.read_parquet(ROOT / rc.ingest.SELECTION)["company_id"].to_list()
    assert len(lots) == rc.LOTS and sorted(c for lot in lots for c in lot) == sorted(set(chosen))  # cada companhia em um lote, e em um só
    lot = next(i for i, part in enumerate(lots) if company in part)
    assert [p.name for p in paths] == [f"safra_x_dfp_2011_{lot}.parquet"] and set(pl.read_parquet(paths[0])["document_id"]) == {"5000"}
    (tmp_path / "cheia").mkdir()
    (tmp_path / "cheia/a").write_text("x")
    with pytest.raises(SystemExit, match="pasta nova"):
        rc.run(ROOT, [], tmp_path / "cheia")


def test_a_pasta_ja_tratada_so_vale_com_o_recibo_da_leitura_inteira(tmp_path):
    _frame(OWN).write_parquet(tmp_path / "safra_x_dfp_2011_0.parquet")
    with pytest.raises(SystemExit, match="sem leitura_inteira.json"):
        rc.ready_rows(tmp_path)
    receipt = tmp_path / rc.READ
    receipt.write_text(json.dumps({"arquivos": {"safra_x_dfp_2011_0.parquet": len(OWN)}}))
    assert [p.name for p in rc.ready_rows(tmp_path)] == ["safra_x_dfp_2011_0.parquet"]
    receipt.write_text(json.dumps({"arquivos": {"safra_x_dfp_2011_0.parquet": len(OWN), "safra_x_dfp_2011_1.parquet": 3}}))
    with pytest.raises(SystemExit, match="não são os do recibo"):
        rc.ready_rows(tmp_path)


def test_a_saida_grava_o_recibo_e_a_seguinte_o_aproveita(tmp_path, monkeypatch):
    from marketdata.live import update

    old = tmp_path / "v17.parquet"
    _frame(OWN).write_parquet(old)
    monkeypatch.setattr(update, "released_paths", lambda root: [old])
    monkeypatch.setattr(update, "RELEASED_FILES", 1)
    monkeypatch.setattr(rc, "generate", lambda root, released, fresh, out, buckets, separate: [p.name for p in fresh])

    def rows(root, folder, target, statements, **_):
        target.mkdir(parents=True)
        _frame(_zeros()).write_parquet(target / "s_dfp_2011_0.parquet")
        return [target / "s_dfp_2011_0.parquet"]

    monkeypatch.setattr(rc, "vintage_rows", rows)
    (tmp_path / "s").mkdir()
    (tmp_path / "s/manifest.json").write_text("{}")
    assert rc.run(ROOT, [tmp_path / "s"], tmp_path / "um") == rc.run(ROOT, [tmp_path / "um/safra"], tmp_path / "dois") == ["s_dfp_2011_0.parquet"]
