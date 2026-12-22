"""Caminhos e utilidades comuns da versão 2 (FF3 histórico). O projeto principal (B) e a versão 1 (cotacoes_v11_1)
são só lidos; tudo o que esta versão grava fica em ff3_v2/."""
import hashlib
import json
import re
from pathlib import Path

import polars as pl

# marketdata (13/12/2026, fase D4): a camada roda pelo pacote (marketdata/ff3/lancar.py); os caminhos vêm da configuração resolvida em
# MARKETDATA_FF3_CAMINHOS (JSON). Mudaram só os caminhos desta seção: a camada grava em <saída>/camada_dados e lê os insumos da pasta da versão.
import os as _os  # noqa: E402

_CAM = json.loads(_os.environ["MARKETDATA_FF3_CAMINHOS"])
BASE = Path(_CAM["camada"])                                 # <saída>/camada_dados (no FF3, ff3_v2_24/camada_dados)
A = Path(_CAM["ff3"])                                       # Trabalho Fama 3 Fatores
INSUMOS_V224 = Path(_CAM["insumos"])
RESTAURADOS_V224 = Path(_CAM["restaurados"])
V1 = A / "cotacoes_v11_1"
PROJ = Path(_CAM["projeto"])                                # projeto principal (somente leitura)
DADOS, FONTES, SAIDA = BASE / "dados", BASE / "fontes", BASE / "saida"
for _p in (DADOS, FONTES, SAIDA):
    _p.mkdir(parents=True, exist_ok=True)                   # marketdata: parents (a pasta de saída pode ainda não existir)

COTAHIST = INSUMOS_V224 / "cotahist_vista_anos"                     # v2.24: 2010-2025 iguais a cotahist_vista_v11_20261004/anos; 2026 até 30/11/2026
# marketdata (C4, 13/12/2026: o pacote não escreve caminho de pasta datada): CENSO, CADASTRO, EVENTOS_B, E08, E19, DECISOES_RETORNO e CANDIDATOS (do
# v2_03_pregoes) vêm da configuração ("datados"). Na 2.24: o censo 486 e as evidências da revisão v11.1 restaurados do git, o cadastro da CVM da safra de
# 24/11/2026 (o de 04/10/2026 foi apagado e não está no git) e as coletas de eventos da B3 de 02/10 a 07/12/2026.
def _datado(nome):
    if nome not in _CAM.get("datados", {}):
        raise SystemExit(f"a configuração da FF3 não traz o caminho datado {nome} (chave 'datados')")
    v = _CAM["datados"][nome]
    return [Path(x) for x in v] if isinstance(v, list) else Path(v)


def _espelho(p):
    """marketdata: um insumo que saiu do lugar entra por uma cópia byte a byte ("espelhos" da configuração: pasta original -> cópia). Os caminhos que a
    configuração dá já vêm trocados; este vale para as pastas que o comum monta a partir do projeto (zips da CVM e da COTAHIST de round3/raw)."""
    p = Path(p)
    for origem, destino in _CAM.get("espelhos", {}).items():
        try:
            return Path(destino) / p.relative_to(Path(origem))
        except ValueError:
            continue
    return p


CENSO = _datado("CENSO")
CADASTRO = _datado("CADASTRO")
CANDIDATOS = _datado("CANDIDATOS")
EVENTOS_B = _datado("EVENTOS_B")
CVM_ZIPS = [_espelho(x) for x in (INSUMOS_V224 / "cvm/dfp", INSUMOS_V224 / "cvm/itr", PROJ / "data/raw/cvm/dfp", PROJ / "data/raw/cvm/itr", PROJ / "data/research/round3/raw")]   # v2.24: 2020-2026 da safra 20261207 cortada em 30/11/2026
FRE_DIRS = [INSUMOS_V224 / "fre"]       # v2.24: FRE 2010-2026 baixados em 07/12/2026 (fre_capital_20261207), versões com DT_RECEB até 30/11/2026
E08 = _datado("E08")
E19 = _datado("E19")
DECISOES_RETORNO = _datado("DECISOES_RETORNO")
NEFIN = A / "nefin_factors.csv"

# Eventos já coletados (B) e coleta nova (esta versão)
EVENTOS_NOVOS = A / "ff3_v2" / "fontes" / "eventos_b3_v2"      # v2.24: coleta da v2 (out/2026), só lida; v2_02 não roda na camada da 2.24
# marketdata: data ex escrita em documento da época, para eventos que só o FRE 17.3 registra (v2_05); sem a chave "eventos_data_ex", nenhuma
EVENTOS_DATA_EX = Path(_CAM["eventos_data_ex"]) if _CAM.get("eventos_data_ex") else None

# marketdata: troca de caminho pelo nome da constante, como em etapas/comum.py (a derivada não é recalculada)
# v2.25 (decisão c de 07/12/2026, revisão independente): regras da v2_06 atrás de chaves com nome. marketdata: todas explícitas na configuração ("regras");
# com todas desligadas, a camada é a da 2.24. No FF3 2.25, quatro vinham de variáveis de ambiente (ligadas por padrão) e as demais não tinham chave.
_R = _CAM["regras"]
ZERO_E_PASSO = _R["ZERO_E_PASSO"]                       # (a) âncora zero é passo para zero (espécie extinta); antes, âncora zero era descartada
ZERO_REGRA = _R["ZERO_REGRA"]                           # decisão (cartão 07/12 20:23 UTC): i = zero só com a outra espécie positiva no mesmo documento; atual | ii | iii só para medir
REINICIO_COM_TESTES = _R["REINICIO_COM_TESTES"]         # item 7: o reinício após zero passa pelos testes dos outros ramos
FRE_TODA_HISTORIA = _R["FRE_TODA_HISTORIA"]             # (b) o FRE vale como âncora em toda a história (antes, só antes do primeiro ITR/DFP)
PORTAO_FRE_CONFIRMADO = _R["PORTAO_FRE_CONFIRMADO"]     # (b) FRE que muda a série depois do 1º ITR só vale se a âncora seguinte o confirmar (cartão 07/12 20:16 UTC)
ANCORA_NA_DATA_EX = _R["ANCORA_NA_DATA_EX"]             # (c) ITR/DFP já na base posterior a um evento entre a referência e a entrega passa para a data ex
CAPITAL_EM_REAIS_IGNORADO = _R["CAPITAL_EM_REAIS_IGNORADO"]   # (d) ITR/DFP com o capital social em reais no campo de quantidade é ignorado
ITR_CONTRA_FRE_ZERO = _R["ITR_CONTRA_FRE_ZERO"]         # decisão (cartão 07/12 20:35 UTC): espécie com todos os FREs zero e ITR/DFP positivo em >= metade: vale o ITR
EMPATE_ITR_ANTES_DO_FRE = _R["EMPATE_ITR_ANTES_DO_FRE"]   # item 5: âncoras na mesma data em ordem de fonte (ITR/DFP, FRE, B3), como no e04
EVENTO_DE_CLASSE_UMA_VEZ = _R["EVENTO_DE_CLASSE_UMA_VEZ"]   # marketdata (E5ai, 011592): o mesmo ato em duas classes de PN vale uma vez, como no motor do e04
SERIE_DE_REFERENCIA_PELO_RAZAO = _R["SERIE_DE_REFERENCIA_PELO_RAZAO"]   # marketdata (E5aj): v2_08, a série de referência com os eventos do razão
assert ZERO_REGRA in ("atual", "i", "ii", "iii"), ZERO_REGRA

for _nome, _valor in _CAM.get("constantes_camada", {}).items():
    if _nome not in globals():
        raise SystemExit(f"constante desconhecida na configuração da camada da FF3: {_nome}")
    globals()[_nome] = [Path(x) for x in _valor] if isinstance(_valor, list) else Path(_valor)

CLASSES_ACAO = ["ON", "PN", "PNA", "PNB", "PNC", "PND", "PNE", "PNF", "PNG", "PNH", "UNT"]
BDI_ACEITOS = ["02", "05", "06", "07", "08", "58"]
ANO_INI, ANO_FIM = 2010, 2026
ANOS_FORMACAO = list(range(2011, 2026))   # formação em jun/t, com Dec t-1 em 2010; 2026 só na base (sem NEFIN completo)

# Setores CVM de empresas financeiras (mesma regra do projeto principal, documentada em docs/pesquisa/UNIVERSO_277.md)
SETORES_FINANCEIROS = {
    "Bancos", "Seguradoras e Corretoras", "Intermediação Financeira", "Crédito Imobiliário",
    "Emp. Adm. Part. - Bancos", "Emp. Adm. Part. - Seguradoras e Corretoras", "Emp. Adm. Part. - Intermediação Financeira",
    "Emp. Adm. Part. - Crédito Imobiliário", "Bolsas de Valores/Mercadorias e Futuros",
}


def digitos(s):
    return re.sub(r"\D", "", s or "")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def registrar(etapa, insumos, saidas, extra=None):
    """Acrescenta ao manifesto os sha256 dos insumos, das saídas e do código de uma etapa."""
    arq = BASE / "manifest.json"
    m = json.loads(arq.read_text("utf8")) if arq.exists() else {}
    m[etapa] = {"insumos": {str(p): sha256(p) for p in insumos if Path(p).exists()},
                "saidas": {str(Path(p).relative_to(BASE)): sha256(p) for p in saidas},
                "codigo": sha256(Path(__file__).parent / f"{etapa}.py"), **(extra or {})}
    arq.write_text(json.dumps(m, ensure_ascii=False, indent=2), "utf8")


def br_num(col):
    """'1.234,56' -> 1234.56"""
    return pl.col(col).str.replace_all(r"\.", "").str.replace(",", ".").cast(pl.Float64)


def ex_marks(spec):
    """Letras da marca ex da COTAHIST na especificação ('ON EDJ NM' -> 'DJ')."""
    return (spec.str.split(" ").list.eval(pl.element().filter(pl.element().str.contains(r"^\*?E[DJRBGSCX]+$"))
                                          .str.replace(r"^\*", "").str.slice(1)).list.join(""))


def ler_csv_cvm(dados, **kw):
    """CSV da CVM em latin1 com ';'; tolera aspas soltas em descrições."""
    import io
    try:
        return pl.read_csv(io.BytesIO(dados), separator=";", encoding="latin1", infer_schema=False, **kw)
    except pl.exceptions.ComputeError:
        return pl.read_csv(io.BytesIO(dados), separator=";", encoding="latin1", infer_schema=False, quote_char=None, **kw)
