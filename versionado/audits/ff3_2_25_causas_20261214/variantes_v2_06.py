"""Prova de causa da v2_06 (camada) da FF3 2.25: roda o ``main()`` da v2_06 do pacote com as regras da configuração ("2_25"), com cada regra
da v2_06 desligada sozinha ("sem_<CHAVE>"), com ZERO_REGRA "atual" e com todas desligadas ("2_24"). Cada variante roda num processo
próprio e lê os insumos da camada da rodada (``<saida>/camada_dados/dados``), que a v2_06 não altera; as escritas da v2_06 são desviadas para
``<pasta>/<variante>/`` e o manifesto da rodada não é tocado. Nada na saída da rodada muda.

Duas checagens embutidas: a variante "2_25" tem de reproduzir a acoes_diarias da rodada, e a "2_24" a da camada da 2.24 (referência da
configuração), pelo sha256 de conteúdo do ``conferir``.

Uso (checkout do pacote, Python da configuração):
    python versionado/audits/ff3_2_25_causas_20261214/variantes_v2_06.py <config.json> <pasta_variantes>
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ))

CHAVES = ["ZERO_E_PASSO", "REINICIO_COM_TESTES", "FRE_TODA_HISTORIA", "PORTAO_FRE_CONFIRMADO", "ANCORA_NA_DATA_EX",
          "CAPITAL_EM_REAIS_IGNORADO", "ITR_CONTRA_FRE_ZERO", "EMPATE_ITR_ANTES_DO_FRE"]
SAIDAS = ["acoes_diarias.parquet", "conferencia_ancoras.parquet", "eventos_inferidos.parquet", "classes_pn.parquet",
          "conferencia_b3_atual.parquet", "fre_posicoes_descartadas.parquet"]


def variantes(regras: dict) -> list:
    out = [("2_25", {})]
    out += [(f"sem_{k}", {k: False}) for k in CHAVES if regras[k]]
    if regras["ZERO_REGRA"] != "atual":
        out.append(("zero_regra_atual", {"ZERO_REGRA": "atual"}))
    out.append(("2_24", {**{k: False for k in CHAVES}, "ZERO_REGRA": "atual"}))
    return out


def filho(config: str, pasta: str, nome: str, mudancas: dict) -> None:
    """Uma variante, em processo próprio: regras trocadas no módulo, escritas da pasta DADOS desviadas."""
    from marketdata.ff3 import config as cfg
    from marketdata.ff3.executar import PASTA

    c = cfg.load(config)
    os.environ["MARKETDATA_FF3_CAMINHOS"] = json.dumps(c.caminhos(), ensure_ascii=False)
    sys.path.insert(0, str(PASTA / "camada"))
    import polars as pl

    import comum
    import v2_06_acoes as m

    dados = Path(comum.DADOS).resolve()
    destino = Path(pasta) / nome
    destino.mkdir(parents=True, exist_ok=True)
    original = pl.DataFrame.write_parquet

    def gravar(self, file, *a, **k):
        p = Path(file)
        if p.parent.resolve() == dados:
            p = destino / p.name
        else:
            raise SystemExit(f"escrita fora da pasta DADOS: {p}")
        return original(self, p, *a, **k)

    pl.DataFrame.write_parquet = gravar
    m.registrar = lambda *a, **k: None
    regras = {k: getattr(m, k) for k in CHAVES + ["ZERO_REGRA"]}
    for k, v in mudancas.items():
        if k not in regras:
            raise SystemExit(f"chave desconhecida: {k}")
        setattr(m, k, v)
    regras.update(mudancas)
    t = time.time()
    m.main()
    (destino / "variante.json").write_text(json.dumps({"variante": nome, "regras": regras, "segundos": round(time.time() - t, 1)},
                                                       ensure_ascii=False, indent=2), encoding="utf8")


def main() -> int:
    if len(sys.argv) == 5 and sys.argv[1] == "--filho":
        _f, config, pasta, spec = sys.argv[1:]
        nome, mud = json.loads(spec)
        filho(config, pasta, nome, mud)
        return 0
    config, pasta = sys.argv[1], Path(sys.argv[2])
    from marketdata.ff3 import config as cfg
    from marketdata.ff3.executar import hash_conteudo

    import polars as pl

    c = cfg.load(config)
    regras = c.dados["regras"]
    pasta.mkdir(parents=True, exist_ok=True)
    resumo = {"config": str(config), "variantes": {}}
    for nome, mud in variantes(regras):
        if (pasta / nome / "variante.json").exists():
            print("já feita:", nome, flush=True)
        else:
            print("variante:", nome, mud, flush=True)
            r = subprocess.run([sys.executable, __file__, "--filho", config, str(pasta), json.dumps([nome, mud])])
            if r.returncode != 0:
                print("falhou:", nome, r.returncode, flush=True)
                return r.returncode
        resumo["variantes"][nome] = json.loads((pasta / nome / "variante.json").read_text("utf8"))
    rodada = c.saida / "camada_dados" / "dados" / "acoes_diarias.parquet"
    ref = c.caminho(c.dados["referencia"]["camada"]) / "acoes_diarias.parquet"
    h = {n: hash_conteudo(pl.read_parquet(pasta / n / "acoes_diarias.parquet")) for n in ("2_25", "2_24")}
    resumo["checagens"] = {"2_25_igual_a_rodada": h["2_25"] == hash_conteudo(pl.read_parquet(rodada)),
                           "2_24_igual_a_referencia": h["2_24"] == hash_conteudo(pl.read_parquet(ref))}
    (pasta / "resumo_variantes.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(resumo["checagens"]), flush=True)
    return 0 if all(resumo["checagens"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
