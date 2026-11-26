"""Bloco 8, etapa 8.5: as camadas curadas da formação viva, por decisão do pesquisador de 26/11/2026 (Brisanet pela regra D1 das outras sucessões).

Executar da raiz, depois de data/research/mercado_vivo_bloco8_20261126/montar.py: python data/research/formacao_viva_bloco8_20261126/montar.py
Nas cinco sucessões D1 da v17 (TIM, AES Tietê, Omega, CESP, Smiles), a série da antecessora para no último pregão dela, e a sucessora herda o
histórico de liquidez desse papel. A série BRST3.B3 da v17 emenda o BRIT3 da Brisanet Participações (026085) ao BRST3 da Brisanet Serviços
(027693), sem a linha de sucessão. Aqui:
- candidatos.csv: os de simbolos_bloco8_20261126 (os do release bloco8_1), com a 026085 lendo BRIT3.B3. O instrument_id não muda;
- BRIT3.B3: as barras de BRST3.B3 até 04/12/2024, último pregão do BRIT3, nos preços suplementares e nos volumes de liquidez, em duas versões:
  congelado/ (os arquivos da v17, para a rodada A) e emendado/ (os de mercado_vivo_bloco8_20261126, para a rodada B);
- sucessoes_liquidez.csv: as da v17 e a linha 027693 BRST3.B3, antecessor BRIT3.B3 da 026085, em 05/12/2024;
- correcoes_retorno.parquet: as da v17 e uma correção documental: a 027693 em 30/09/2025 (janela de 01/10/2025 a 02/01/2026), JCP de
  R$ 0,041095183 por ação com ex em 22/12/2025, que a consulta da B3 não registra e quebra a série. Evidência: aviso aos acionistas e relatório
  de proventos de 16/12/2025, em data/research/documentos_rad_bloco8_20261126.
O valor de mercado da 027693 em 2024-12 fica NA em data/research/ff3_capitalizacao_bloco8_20261126 (decisoes_brisanet.csv).
Saídas: as acima e manifest.json (sha256 das fontes e das saídas). Uma saída existente diferente do recalculado para a execução.
"""
import json
from datetime import date
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
R = ROOT / "data/research"
V16 = ROOT / "data/audits/formacao_v16_20261028"
V17 = ROOT / "data/audits/formacao_v17_20261030"
CANDIDATES = R / "simbolos_bloco8_20261126/candidatos_bloco8.csv"
SPLICED = R / "mercado_vivo_bloco8_20261126"
FROZEN = {"series_b3_formacao.parquet": V16 / "series_b3_formacao_v16.parquet", "volumes_liquidez.parquet": V16 / "volumes_liquidez_v16.parquet"}
EMENDED = {"series_b3_formacao.parquet": SPLICED / "series_b3_formacao.parquet", "volumes_liquidez.parquet": SPLICED / "volumes_liquidez.parquet"}
SUCCESSIONS = V17 / "sucessoes_liquidez_v17.csv"
CORRECTIONS = V17 / "correcoes_retorno_v17.parquet"
VISTA = {2025: R / "cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_2025.parquet", 2026: R / "cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_2026.parquet"}
DOCUMENTS = R / "documentos_rad_bloco8_20261126/fontes.json"
LAST_BRIT3 = date(2024, 12, 4)
JCP = 0.041095183


def write(frame: pl.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        old = pl.read_parquet(path) if path.suffix == ".parquet" else pl.read_csv(path, infer_schema_length=0)
        if not old.equals(frame if path.suffix == ".parquet" else frame.cast(pl.String)):
            raise SystemExit(f"{path.relative_to(O)} existente difere do recalculado")
        return
    frame.write_parquet(path, compression="zstd") if path.suffix == ".parquet" else frame.write_csv(path)


def candidates() -> pl.DataFrame:
    c = pl.read_csv(CANDIDATES, infer_schema_length=0)
    hit = (pl.col("company_id") == "BR_CVM_026085") & (pl.col("provider_symbol") == "BRST3.B3")
    if c.filter(hit).height != 1 or c.filter(hit)["valid_to"].item() != LAST_BRIT3.isoformat():
        raise SystemExit("o candidato da 026085 não é o esperado")
    return c.with_columns(pl.when(hit).then(pl.lit("BRIT3.B3")).otherwise(pl.col("provider_symbol")).alias("provider_symbol"))


def with_brit3(path: Path) -> pl.DataFrame:
    frame = pl.read_parquet(path)
    if frame.filter(pl.col("provider_symbol") == "BRIT3.B3").height:
        raise SystemExit(f"{path.name} já tem BRIT3.B3")
    old = frame.filter((pl.col("provider_symbol") == "BRST3.B3") & (pl.col("date") <= LAST_BRIT3)).with_columns(pl.lit("BRIT3.B3").alias("provider_symbol"))
    if old.filter(pl.col("source_ticker") != "BRIT3").height or not old.height:
        raise SystemExit(f"{path.name}: barras de BRST3.B3 até 04/12/2024 que não são do BRIT3")
    return pl.concat([frame, old])


def successions() -> pl.DataFrame:
    s = pl.read_csv(SUCCESSIONS, infer_schema_length=0)
    row = {"company_id": "BR_CVM_027693", "provider_symbol": "BRST3.B3", "predecessor_symbol": "BRIT3.B3", "succession_date": "2024-12-05",
           "successor_listed_before": "false", "predecessor_company_id": "BR_CVM_026085"}
    return pl.concat([s, pl.DataFrame([row]).select(s.columns)])


def bar(year: int, day: str) -> dict:
    rows = pl.read_parquet(VISTA[year]).filter((pl.col("ticker") == "BRST3") & (pl.col("date") == day) & (pl.col("market_type_code") == "010")
                                               & (pl.col("bdi_code") == "02")).sort("source_line")
    if rows.height < 1:
        raise SystemExit(f"BRST3 sem pregão em {day}")
    return rows.row(0, named=True)


def corrections() -> pl.DataFrame:
    c = pl.read_parquet(CORRECTIONS)
    sources = {Path(e["arquivo"]).name: e for e in json.loads(DOCUMENTS.read_text("utf8"))}
    notice, report = sources["brisanet_aviso_acionistas_20251216.bin"], sources["brisanet_relatorio_proventos_20251216.bin"]
    entry, exit_ = bar(2025, "2025-10-01"), bar(2026, "2026-01-02")
    exit_value = exit_["close_per_unit"] + JCP
    evidence = (f"Bloco 8 (26/11/2026), BRST3 2025-09-30, janela 2025-10-01 a 2026-01-02: aviso aos acionistas de 16/12/2025 (protocolo 1458037, sequência 982749, "
                f"sha256 {notice['sha256'][:16]}…) e relatório de proventos (protocolo 1458103, sequência 982815, sha256 {report['sha256'][:16]}…): JCP de "
                f"R$ 0,041095183 por ação ON (BRBRSTACNOR9), aprovado em 16/12/2025, último dia com em 19/12/2025, ex em 22/12/2025. A consulta da B3 não "
                f"registra o evento, e a série BRST3.B3 quebra em 22/12/2025 (unrecorded_cash_event; dist_number 101 > 102). Documental: entrada R$ "
                f"{entry['close_per_unit']:.2f} (BRST3, COTAHIST 2025 linha {entry['source_line']}, {entry['quantity']} ações); saída R$ {exit_['close_per_unit']:.2f} "
                f"(BRST3, COTAHIST 2026 linha {exit_['source_line']}, {exit_['quantity']} ações) + proventos R$ 0,041095183, sem reinvestimento. Retorno conhecido "
                f"na saída (2026-01-02); evidência disponível em 2025-12-16.")
    row = {"company_id": "BR_CVM_027693", "formation_date": date(2025, 9, 30), "entry": date(2025, 10, 1), "exit": date(2026, 1, 2),
           "entry_adjusted": entry["close_per_unit"], "exit_adjusted": exit_value, "entry_volume": float(entry["quantity"]), "exit_volume": float(exit_["quantity"]),
           "entry_segment": None, "exit_segment": None, "evidence": evidence, "return": exit_value / entry["close_per_unit"] - 1, "provider_symbol": "BRST3.B3",
           "correction_type": "documental"}
    if c.filter((pl.col("company_id") == "BR_CVM_027693")).height:
        raise SystemExit("a v17 já tem correção da 027693")
    return pl.concat([c, pl.DataFrame([row], schema=c.schema)])


def main():
    outputs = {"candidatos.csv": candidates(), "sucessoes_liquidez.csv": successions(), "correcoes_retorno.parquet": corrections()}
    for folder, files in (("congelado", FROZEN), ("emendado", EMENDED)):
        for name, path in files.items():
            outputs[f"{folder}/{name}"] = with_brit3(path)
    for name, frame in outputs.items():
        write(frame, O / name)
    sources = [CANDIDATES, SUCCESSIONS, CORRECTIONS, DOCUMENTS, *FROZEN.values(), *EMENDED.values(), *VISTA.values()]
    manifest = {"fontes": {p.relative_to(ROOT).as_posix(): compute_file_sha256(p) for p in sources},
                "saidas": {name: {"linhas": frame.height, "sha256": compute_file_sha256(O / name)} for name, frame in outputs.items()},
                "correcao_027693_20250930": outputs["correcoes_retorno.parquet"].filter(pl.col("company_id") == "BR_CVM_027693")["return"].item()}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(json.dumps({k: v["linhas"] for k, v in manifest["saidas"].items()} | {"retorno_027693_20250930": manifest["correcao_027693_20250930"]}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
