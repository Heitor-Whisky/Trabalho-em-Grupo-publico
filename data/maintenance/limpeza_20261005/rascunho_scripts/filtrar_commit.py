from pathlib import Path

S = Path(__file__).resolve().parent
lines = [l for l in (S / "commit_list.txt").read_text("utf8").split("\n") if l]
keep = [x.replace("\\", "/") for x in lines
        if Path(x).stat().st_size <= 2_000_000 or x.replace("\\", "/").endswith("candidatos/series_b3_formacao_v11.parquet")]
(S / "commit_list2.txt").write_text("\n".join(keep) + "\n", encoding="utf8")
print(len(keep), round(sum(Path(x).stat().st_size for x in keep) / 1e6, 1), "MB")
