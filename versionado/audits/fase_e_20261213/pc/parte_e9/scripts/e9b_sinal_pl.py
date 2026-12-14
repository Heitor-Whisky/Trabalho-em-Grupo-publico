"""E9b, passo 1: sinal de equity_total e equity_controlling do painel largo da rodada5 contra o PL do balanço da CVM (dados abertos, última versão).

PL total: conta 2.03 (ou 2.07 no formato antigo, quando a descrição é de patrimônio líquido), consolidado quando o documento tem consolidado.
PL dos controladores: no consolidado, 2.03 menos a linha de não controladores (descrição com "controlador" e "não"); no individual, 2.03.
O documento é o de DT_REFER igual à data da célula (DFP no 12-31 quando existe, senão ITR), na coluna ÚLTIMO.
Uso: python e9b_sinal_pl.py <trilha_rodada5> <saida>
"""
import sys
from pathlib import Path
import polars as pl
sys.path.insert(0, str(Path(__file__).resolve().parent))
from zips_cvm import ler  # noqa: E402

trilha, saida = Path(sys.argv[1]), Path(sys.argv[2])
c = pl.col
partes = []
for tipo in ("dfp", "itr"):
    for ano in range(2010, 2027):
        for base in ("con", "ind"):
            for quadro in ("BPP",):
                d = ler(tipo, ano, quadro, set(range(1, 10 ** 6)), base)
                if not d.height:
                    continue
                d = d.filter(~c("ORDEM_EXERC").str.contains("PEN") & (c("CD_CONTA").str.starts_with("2.03") | c("CD_CONTA").str.starts_with("2.07")))
                d = d.with_columns(c("VERSAO").cast(pl.Int64), c("CD_CVM").cast(pl.Int64), pl.lit(tipo).alias("tipo"))
                d = d.filter(c("VERSAO") == c("VERSAO").max().over("CD_CVM", "DT_REFER"))
                pl_tot = d.filter(c("CD_CONTA").is_in(["2.03", "2.07"]) & c("DS_CONTA").str.to_lowercase().str.contains("patrim"))
                nc = d.filter(c("DS_CONTA").str.to_lowercase().str.contains("controlador") & c("DS_CONTA").str.to_lowercase().str.contains("n[ãa]o")
                              & (c("CD_CONTA").str.count_matches(r"\.") == 2))
                x = (pl_tot.group_by("CD_CVM", "DT_REFER").agg(c("valor").first().alias("pl_total"), c("CD_CONTA").first().alias("conta"),
                                                              c("VERSAO").first(), c("zip").first(), c("zip_sha256").first())
                     .join(nc.group_by("CD_CVM", "DT_REFER").agg(c("valor").sum().alias("pl_nao_controladores")), on=["CD_CVM", "DT_REFER"], how="left"))
                partes.append(x.with_columns(pl.lit(tipo).alias("tipo"), pl.lit(base).alias("base")))
cvm = pl.concat(partes, how="diagonal_relaxed")
# um documento por companhia e data: DFP antes de ITR, consolidado antes de individual, mas guarda o individual ao lado
cvm = cvm.with_columns(c("CD_CVM").map_elements(lambda v: f"BR_CVM_{v:06d}", return_dtype=pl.String).alias("company_id"), c("DT_REFER").alias("reference_date"))
ind = cvm.filter(c("base") == "ind").sort("tipo").group_by("company_id", "reference_date").first().select("company_id", "reference_date", c("pl_total").alias("pl_individual"))
con = cvm.sort(["tipo", "base"]).group_by("company_id", "reference_date").first()
con = con.with_columns(pl.when(c("base") == "con").then(c("pl_total") - c("pl_nao_controladores").fill_null(0)).otherwise(c("pl_total")).alias("pl_controladores"))
cvm = con.join(ind, on=["company_id", "reference_date"], how="left")

linhas = []
for v in ("pit", "restated"):
    w = pl.read_parquet(trilha / v / "reintegrado" / "analytical_wide.parquet", columns=["company_id", "reference_date", "equity_total", "equity_controlling"])
    w = w.with_columns(c("reference_date").cast(pl.Utf8).str.slice(0, 10)).join(cvm, on=["company_id", "reference_date"], how="left")
    for var, ref in (("equity_total", "pl_total"), ("equity_controlling", "pl_controladores")):
        x = w.filter(c(var).is_not_null() & c(ref).is_not_null() & (c(var).sign() != c(ref).sign()))
        linhas.append(x.select(pl.lit(v).alias("visao"), "company_id", "reference_date", pl.lit(var).alias("variable"), c(var).alias("valor_painel"),
                               c(ref).alias("valor_cvm"), "pl_total", "pl_nao_controladores", "pl_individual", "tipo", "base", "conta", "VERSAO", "zip", "zip_sha256"))
        print(v, var, "células com valor e PL na CVM:", w.filter(c(var).is_not_null() & c(ref).is_not_null()).height, "sinal diferente:", x.height,
              "sem documento na CVM:", w.filter(c(var).is_not_null() & c(ref).is_null()).height)
o = pl.concat(linhas)
o.write_csv(saida / "e9b_sinal_pl_passo1.csv")
print(o.group_by("visao", "variable").len().sort("visao", "variable"))
print(o.select("visao", "company_id", "reference_date", "variable", "valor_painel", "valor_cvm", "pl_individual", "base").sort("company_id", "reference_date").head(80).rows())
