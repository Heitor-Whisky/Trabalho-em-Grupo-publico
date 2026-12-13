"""Pytest fixtures and minimal realistic test fixtures for CVM and B3 data."""

import os

os.environ.setdefault("MKL_THREADING_LAYER", "sequential")  # before numpy loads (see marketdata/__init__.py)
os.environ.setdefault("MKL_CBWR", "COMPATIBLE")
# the heavy-work lock of the PC (marketdata/live/conferencia.py): tests never take the real one in C:/motor_execucoes
import tempfile as _tempfile
os.environ["MARKETDATA_TRAVA_PESADA"] = os.path.join(_tempfile.mkdtemp(prefix="trava_testes_"), "pesado.lock")

import io
from pathlib import Path
import tempfile
import zipfile
import polars as pl
import pytest

from marketdata.config import AppConfig, StorageConfig


@pytest.fixture
def temp_env():
    """Create isolated temporary directory environment for tests."""
    with tempfile.TemporaryDirectory() as tmpdir:
        base = Path(tmpdir)
        cfg = AppConfig(
            storage=StorageConfig(
                base_dir=base / "data",
                raw_dir=base / "data" / "raw",
                bronze_dir=base / "data" / "bronze",
                silver_dir=base / "data" / "silver",
                gold_dir=base / "data" / "gold",
                database_path=base / "database" / "market.duckdb",
                logs_dir=base / "logs",
            )
        )
        cfg.ensure_directories()
        yield cfg


def make_cotahist_line(
    tipreg: str = "01",
    data: str = "20230102",
    codbdi: str = "02",
    codneg: str = "PETR4",
    tpmerc: str = "010",
    nomres: str = "PETROBRAS",
    especi: str = "PN",
    prazot: str = "",
    modref: str = "R$",
    preabe: float = 23.40,
    premax: float = 23.48,
    premin: float = 22.80,
    premed: float = 23.10,
    preult: float = 22.92,
    preofc: float = 22.91,
    preofv: float = 22.92,
    totneg: int = 64185,
    quatot: int = 78413600,
    voltot: float = 1811378585.00,
    preexe: float = 0.0,
    indopc: str = "0",
    datven: str = "99991231",
    fatcot: int = 1,
    ptoexe: float = 0.0,
    codisin: str = "BRPETRACNPR6",
    dismes: str = "101",
) -> str:
    """Format single 245-byte COTAHIST detail record exactly according to B3 specs."""
    line = (
        f"{tipreg[:2]:0>2}"
        f"{data[:8]:<8}"
        f"{codbdi[:2]:<2}"
        f"{codneg[:12]:<12}"
        f"{tpmerc[:3]:<3}"
        f"{nomres[:12]:<12}"
        f"{especi[:10]:<10}"
        f"{prazot[:3]:<3}"
        f"{modref[:4]:<4}"
        f"{int(round(preabe * 100)):013d}"
        f"{int(round(premax * 100)):013d}"
        f"{int(round(premin * 100)):013d}"
        f"{int(round(premed * 100)):013d}"
        f"{int(round(preult * 100)):013d}"
        f"{int(round(preofc * 100)):013d}"
        f"{int(round(preofv * 100)):013d}"
        f"{totneg:05d}"
        f"{quatot:018d}"
        f"{int(round(voltot * 100)):018d}"
        f"{int(round(preexe * 100)):013d}"
        f"{indopc[:1]:<1}"
        f"{datven[:8]:<8}"
        f"{fatcot:07d}"
        f"{int(round(ptoexe * 1_000_000)):013d}"
        f"{codisin[:12]:<12}"
        f"{dismes[:3]:<3}"
    )
    assert len(line) == 245, f"Line length is {len(line)}, expected 245"
    return line + "\n"


@pytest.fixture
def sample_cotahist_zip(tmp_path: Path) -> Path:
    """Create a minimal real COTAHIST ZIP file."""
    zip_path = tmp_path / "COTAHIST_A2023.ZIP"
    header = "00COTAHIST.2023BOVESPA 20231229" + " " * 214 + "\n"
    petr4 = make_cotahist_line(
        codneg="PETR4",
        nomres="PETROBRAS",
        especi="PN",
        preabe=23.40,
        premax=23.48,
        premin=22.80,
        preult=22.92,
        voltot=1811378585.00,
        codisin="BRPETRACNPR6",
    )
    vale3 = make_cotahist_line(
        codneg="VALE3",
        nomres="VALE",
        especi="ON",
        preabe=89.00,
        premax=89.50,
        premin=88.00,
        preult=89.40,
        voltot=950000000.00,
        codisin="BRVALEACNOR0",
    )
    itub4 = make_cotahist_line(
        codneg="ITUB4",
        nomres="ITAUUNIBANCO",
        especi="PN",
        preabe=25.00,
        premax=25.50,
        premin=24.80,
        preult=25.20,
        voltot=500000000.00,
        codisin="BRITUBACNPR1",
    )
    trailer = "99COTAHIST.2023BOVESPA 2023122900000000000003" + " " * 199 + "\n"

    txt_content = header + petr4 + vale3 + itub4 + trailer
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("COTAHIST_A2023.TXT", txt_content.encode("latin1"))
    return zip_path


@pytest.fixture
def populated_env(temp_env):
    cfg = temp_env

    # 1. Companies
    companies_data = [
        {
            "company_id": "BR_CVM_009512",
            "cnpj": "33000167000101",
            "cnpj_formatted": "33.000.167/0001-01",
            "cd_cvm": "009512",
            "corporate_name": "PETROLEO BRASILEIRO S.A. PETROBRAS",
            "trade_name": "PETROBRAS",
            "status": "ATIVO",
            "sector": "Petróleo e Gás",
            "subsector": None,
            "segment": "Categoria A",
            "country": "BRA",
            "source": "CVM_CAD",
            "source_file": "cad_cia_aberta.csv",
            "ingestion_timestamp": "2023-01-01T00:00:00",
        }
    ]
    pl.DataFrame(companies_data).write_parquet(
        cfg.storage.silver_dir / "companies.parquet"
    )

    # 2. Securities
    securities_data = [
        {
            "security_id": "B3_PETR4",
            "company_id": "BR_CVM_009512",
            "ticker": "PETR4",
            "isin": "BRPETRACNPR6",
            "share_class": "PN",
            "security_type": "SHARES",
            "listing_segment": "Nível 2",
            "start_date": "1977-07-20",
            "end_date": None,
            "active": True,
            "source": "CVM_FCA",
        }
    ]
    pl.DataFrame(securities_data).write_parquet(
        cfg.storage.silver_dir / "securities.parquet"
    )

    # 3. Prices
    prices_data = [
        {
            "date": "2023-01-02",
            "ticker": "PETR4",
            "security_id": "B3_PETR4",
            "company_id": "BR_CVM_009512",
            "market_type_code": "010",
            "market_type": "VISTA",
            "short_name": "PETROBRAS",
            "share_spec": "PN",
            "term_days": None,
            "currency": "R$",
            "open": 23.40,
            "high": 23.48,
            "low": 22.80,
            "average": 23.10,
            "close_raw": 22.92,
            "best_bid": 22.91,
            "best_ask": 22.92,
            "trades_count": 64185,
            "quantity": 78413600,
            "volume": 1811378585.0,
            "strike_price": 0.0,
            "strike_price_points": 0.0,
            "expiration_date": None,
            "quote_factor": 1,
            "isin": "BRPETRACNPR6",
            "dist_number": 101,
            "source": "B3_COTAHIST",
            "source_file": "COTAHIST_A2023.ZIP",
            "ingestion_timestamp": "2023-01-02T18:00:00",
        }
    ]
    pl.DataFrame(prices_data).write_parquet(
        cfg.storage.silver_dir / "prices_daily.parquet"
    )

    # 4. Financial statements
    stmt_data = [
        {
            "company_id": "BR_CVM_009512",
            "cnpj": "33000167000101",
            "cd_cvm": "009512",
            "reference_date": "2023-12-31",
            "fiscal_year": 2023,
            "quarter": 4,
            "period_type": "ANNUAL",
            "statement_type": "DRE",
            "consolidated": True,
            "account_code": "3.01",
            "account_name": "Receita de Venda",
            "value": 500000.0,
            "value_normalized": 500000.0,
            "scale": "UNIDADE",
            "currency": "REAL",
            "exercise_order": "ÚLTIMO",
            "filing_version": 1,
            "filing_date": "2024-03-08",
            "start_date": "2023-01-01",
            "end_date": "2023-12-31",
            "source": "CVM_ENET",
            "source_file": "dfp_cia_aberta_2023.zip",
            "ingestion_timestamp": "2024-03-08T12:00:00",
        },
        {
            "company_id": "BR_CVM_009512",
            "cnpj": "33000167000101",
            "cd_cvm": "009512",
            "reference_date": "2023-12-31",
            "fiscal_year": 2023,
            "quarter": 4,
            "period_type": "ANNUAL",
            "statement_type": "BPA",
            "consolidated": True,
            "account_code": "1",
            "account_name": "Ativo Total",
            "value": 1000000.0,
            "value_normalized": 1000000.0,
            "scale": "UNIDADE",
            "currency": "REAL",
            "exercise_order": "ÚLTIMO",
            "filing_version": 1,
            "filing_date": "2024-03-08",
            "start_date": None,
            "end_date": "2023-12-31",
            "source": "CVM_ENET",
            "source_file": "dfp_cia_aberta_2023.zip",
            "ingestion_timestamp": "2024-03-08T12:00:00",
        },
        {
            "company_id": "BR_CVM_009512",
            "cnpj": "33000167000101",
            "cd_cvm": "009512",
            "reference_date": "2023-12-31",
            "fiscal_year": 2023,
            "quarter": 4,
            "period_type": "ANNUAL",
            "statement_type": "DFC_MI",
            "consolidated": True,
            "account_code": "6.01",
            "account_name": "Caixa Líquido Operacional",
            "value": 200000.0,
            "value_normalized": 200000.0,
            "scale": "UNIDADE",
            "currency": "REAL",
            "exercise_order": "ÚLTIMO",
            "filing_version": 1,
            "filing_date": "2024-03-08",
            "start_date": "2023-01-01",
            "end_date": "2023-12-31",
            "source": "CVM_ENET",
            "source_file": "dfp_cia_aberta_2023.zip",
            "ingestion_timestamp": "2024-03-08T12:00:00",
        },
    ]
    pl.DataFrame(stmt_data).write_parquet(
        cfg.storage.silver_dir / "financial_statements.parquet"
    )

    # 5. Fundamentals
    fund_data = [
        {
            "company_id": "BR_CVM_009512",
            "cnpj": "33000167000101",
            "cd_cvm": "009512",
            "ticker": "PETR4",
            "reference_date": "2023-12-31",
            "fiscal_year": 2023,
            "quarter": 4,
            "period_type": "ANNUAL",
            "filing_date": "2024-03-08",
            "revenue": 500000.0,
            "gross_profit": 250000.0,
            "ebit": 150000.0,
            "net_income": 120000.0,
            "total_assets": 1000000.0,
            "current_assets": 300000.0,
            "cash_and_equivalents": 100000.0,
            "total_liabilities_and_equity": 1000000.0,
            "current_liabilities": 200000.0,
            "non_current_liabilities": 300000.0,
            "equity": 500000.0,
            "short_term_debt": 50000.0,
            "long_term_debt": 150000.0,
            "gross_debt": 200000.0,
            "net_debt": 100000.0,
            "working_capital": 100000.0,
            "invested_capital": 600000.0,
            "cfo": 200000.0,
            "capex": 50000.0,
            "fcf": 150000.0,
            "methodology_version": "1.0.0",
            "ingestion_timestamp": "2024-03-08T12:00:00",
        }
    ]
    pl.DataFrame(fund_data).write_parquet(cfg.storage.gold_dir / "fundamentals.parquet")

    return cfg


@pytest.fixture
def md(populated_env):
    from marketdata.api import MarketData

    api = MarketData(config=populated_env)
    yield api
    api.close()

@pytest.fixture
def inline_jobs(tmp_path, monkeypatch):
    """Background jobs launched by the UI run in this process, through the same CLI entry point (marketdata.cli.main).

    Returns the list of launched argv (without the interpreter). The job folder is recorded as finished, so the pages show
    the status as they would after a real background run."""
    import json
    import sys
    from marketdata import cli
    from marketdata.services import job_runner
    launched = []

    def start(name, argv, cwd=None, env=None, root=None):
        args = [str(a) for a in argv]
        command = args[3:] if args[1:3] == ["-m", "marketdata"] else args[1:]
        launched.append(command)
        monkeypatch.setattr(sys, "argv", ["marketdata", *command])
        cli.main()
        job = tmp_path / "jobs" / f"job{len(launched)}"
        job.mkdir(parents=True)
        (job / "job.json").write_text(json.dumps(dict(name=name, argv=args, cwd=str(cwd), env={}, created_at="t", started_at="t", finished_at="t",
                                                      pid=None, supervisor_pid=None, status="finished", returncode=0)), encoding="utf-8")
        return job

    monkeypatch.setattr(job_runner, "start", start)
    return launched

@pytest.fixture(autouse=True)
def research_environment(monkeypatch):
    """CLI research commands re-run themselves without the documented environment; tests call them in-process."""
    monkeypatch.setenv("PYTHONHASHSEED", "0")
    monkeypatch.setenv("MKL_THREADING_LAYER", "sequential")
    monkeypatch.setenv("MKL_CBWR", "COMPATIBLE")


# --- scripts antigos de data/ (versionados como rodaram) -----------------------------------------------------------------------------------

_ROOT = Path(__file__).resolve().parents[1]


def _link(dst: Path, src: Path):
    """Pasta dst apontando para src: junção no Windows (não pede administrador), link simbólico no resto."""
    if os.name == "nt":
        import _winapi

        _winapi.CreateJunction(str(src), str(dst))
    else:
        os.symlink(src, dst, target_is_directory=True)


@pytest.fixture
def legado(monkeypatch, tmp_path):
    """Os scripts antigos (versionados como rodaram) leem ROOT/"data/..." com ROOT = Path.cwd(), de antes de o rastreado ir para versionado/.
    Rodam numa raiz temporária em que data/ aponta para versionado/ e as outras pastas para as do projeto. Devolve a função que leva um
    caminho dessa raiz para o do projeto (data/x volta pelo localizar). Os links são desfeitos no fim, sem apagar o que apontam."""
    raiz = tmp_path / "raiz_legada"
    raiz.mkdir()
    links = [raiz / "data"]
    _link(links[0], _ROOT / "versionado")
    for entry in _ROOT.iterdir():
        if entry.is_dir() and entry.name not in ("data", "versionado", ".git"):
            links.append(raiz / entry.name)
            _link(links[-1], entry)
    monkeypatch.chdir(raiz)

    def ao_projeto(value):
        if isinstance(value, tuple):
            return tuple(ao_projeto(v) for v in value)
        if not isinstance(value, Path):
            return value
        try:
            rel = value.relative_to(raiz)
        except ValueError:
            return value
        from marketdata.utils.paths import localizar

        return localizar(_ROOT / rel, _ROOT) if rel.parts[:1] == ("data",) else _ROOT / rel

    yield ao_projeto
    monkeypatch.chdir(_ROOT)
    for link in links:
        if os.name == "nt":
            os.rmdir(link)
        else:
            os.unlink(link)
