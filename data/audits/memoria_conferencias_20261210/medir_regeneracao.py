"""Parte 2 da medição de memória (10/12/2026): a etapa de uma companhia na regeneração (o current, onde a rodada4 registrou de 4,2 a 4,9 GB
por processo) com o código novo, que junta os registros em blocos à medida que saem do motor (derived_regeneration._Records).

    python -m marketdata conferir --teto 4 data/audits/memoria_conferencias_20261210/medir_regeneracao.py <pasta de saída> <código antigo> <código novo> <clone do projeto>

<código antigo>: worktree do master do público (antes da mudança); <código novo>: worktree deste PR; <clone do projeto>: o clone principal, só
leitura, onde os caminhos relativos das configurações da rodada4 resolvem (como na conferência M2). Só lê C:/motor_execucoes/vivo_rodada4.
1. as 3 companhias de maior pico do current em cada visão, com o código novo: pico por processo e saída comparada com a partição da rodada4;
2. uma companhia de pico perto de 2,5 GB no current do PIT, com o código antigo e com o novo: os dois picos e as duas saídas comparadas.
Cada companhia roda num processo próprio (regenerar_uma.py); as saídas temporárias são apagadas depois de comparadas."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from marketdata.live import conferencia as cf

R4 = Path("C:/motor_execucoes/vivo_rodada4")
AQUI = Path(__file__).resolve().parent
VISOES = {"pit": "run_pit", "restated": "run_restated"}
if __name__ == "__main__":
    OUT, ANTIGO, NOVO, REPO = (Path(a) for a in sys.argv[1:5])
else:  # importado por perfil_current.py: só as funções, com a pasta de saída e o clone dele
    OUT, REPO = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
res_path = OUT / "resumo_regeneracao.json"
res = json.loads(res_path.read_text("utf8")) if res_path.exists() else {}


def salvar():
    res_path.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), "utf8")


def resolver(valor):
    if isinstance(valor, str) and not Path(valor).is_absolute() and (REPO / valor).exists():
        return str(REPO / valor)
    return valor


def etapa(visao, nome="current"):
    """(stage, raiz da rodada, config ativa em scratch, documentos) da etapa na rodada4."""
    cfg = json.loads((R4 / "configs" / f"{VISOES[visao]}.json").read_text("utf8"))
    raiz = Path(resolver(cfg["output"]))
    stage = next(s for s in cfg["stages"] if s["name"] == nome)
    ativa = json.loads((raiz / f"{nome}_config.json").read_text("utf8"))
    ativa = {k: (v if k == "output" else resolver(v)) for k, v in ativa.items()}
    ativa["output"] = str(OUT / "scratch" / visao / nome)
    caminho = OUT / "scratch" / visao / f"{nome}_config.json"
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(ativa, ensure_ascii=False, indent=1), "utf8")
    return stage, raiz, caminho, resolver(cfg["documents"])


def rodar(codigo, visao, company, destino):
    stage, raiz, ativa, documentos = etapa(visao)
    preservar = str(raiz / stage["preserve_stage"] / "companies" / f"{company}.parquet") if stage.get("preserve_stage") and json.loads(ativa.read_text("utf8")).get("preserve_variables") else None
    pedido = {"engine": stage["engine"], "config": str(ativa), "accounts": resolver(stage["accounts"]), "documents": documentos, "company": company,
              "destination": str(destino), "stage_signature": "medicao_memoria_20261210", "preserve_source": preservar}
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "p.json").write_text(json.dumps(pedido), "utf8")
        r = subprocess.run([sys.executable, str(AQUI / "regenerar_uma.py"), str(codigo), str(Path(t) / "p.json"), str(Path(t) / "s.json")], cwd=str(REPO),
                           env={**cf._ambiente(), "PYTHONPATH": ""})
        if r.returncode:
            raise SystemExit(f"{visao} {company}: código {r.returncode}")
        recibo = json.loads((Path(t) / "s.json").read_text("utf8"))
    return {k: recibo.get(k) for k in ("rows", "seconds", "task_peak_gb", "process_peak_gb", "pico_processo_gb")}, raiz


def picos(visao):
    _, raiz, _, _ = etapa(visao)
    dados = json.loads((raiz / "current" / "regeneration_checkpoints.json").read_text("utf8"))
    return sorted(((c, r.get("task_peak_gb")) for c, r in dados.items() if r.get("task_peak_gb")), key=lambda x: -x[1])


def medir_novo():
    for visao in VISOES:
        for company, pico_r4 in picos(visao)[:3]:
            chave = f"{visao}|{company}"
            if chave in res["novo"]:
                continue
            # ajuste de 10/12 no PC: companhia que passou do teto numa execução anterior fica registrada e é pulada (lista em <saída>/pular.json)
            pular = json.loads((OUT / "pular.json").read_text("utf8")) if (OUT / "pular.json").exists() else {}
            if chave in pular:
                res["novo"][chave] = {"pulada": pular[chave], "pico_na_rodada4_gb": pico_r4}
                salvar()
                print(chave, "pulada:", pular[chave], flush=True)
                continue
            destino = OUT / f"novo_{visao}_{company}.parquet"
            recibo, raiz = rodar(NOVO, visao, company, destino)
            recibo["pico_na_rodada4_gb"] = pico_r4
            trilha = raiz / "current" / "companies" / f"{company}.parquet"
            recibo["contra_a_rodada4"] = cf.comparar_celulas(destino, trilha)
            import polars as pl
            x, y = pl.read_parquet(destino), pl.read_parquet(trilha)
            recibo["frame_igual_a_rodada4"] = x.schema == y.schema and x.equals(y)
            del x, y
            destino.unlink()
            res["novo"][chave] = recibo
            salvar()
            print(chave, recibo, flush=True)


def medir_antigo_x_novo():
    if "antigo_x_novo" in res:
        return
    company, pico_r4 = min(picos("pit"), key=lambda x: abs(x[1] - 2.5))
    a, _ = rodar(ANTIGO, "pit", company, OUT / "antigo.parquet")
    n, _ = rodar(NOVO, "pit", company, OUT / "novo.parquet")
    import polars as pl
    x, y = pl.read_parquet(OUT / "antigo.parquet"), pl.read_parquet(OUT / "novo.parquet")
    res["antigo_x_novo"] = {"company_id": company, "pico_na_rodada4_gb": pico_r4, "antigo": a, "novo": n,
                            "frames_iguais": x.schema == y.schema and x.equals(y), "linhas": x.height}
    del x, y
    (OUT / "antigo.parquet").unlink()
    (OUT / "novo.parquet").unlink()
    salvar()
    print(res["antigo_x_novo"], flush=True)


if __name__ == "__main__":
    res.setdefault("novo", {})
    medir_novo()
    medir_antigo_x_novo()
