"""Configuration manager for marketdata infrastructure."""

from pathlib import Path
from datetime import date
import json
import os
from typing import Any, Dict, List, Optional
import yaml
from pydantic import BaseModel, Field


class StorageConfig(BaseModel):
    base_dir: Path = Field(default=Path("data"))
    raw_dir: Path = Field(default=Path("data/raw"))
    bronze_dir: Path = Field(default=Path("data/bronze"))
    silver_dir: Path = Field(default=Path("data/silver"))
    gold_dir: Path = Field(default=Path("data/gold"))
    database_path: Path = Field(default=Path("database/market.duckdb"))
    logs_dir: Path = Field(default=Path("logs"))


class NetworkConfig(BaseModel):
    timeout: int = Field(default=30, gt=0)
    retries: int = Field(default=3, ge=1)
    backoff_factor: float = Field(default=1.5, ge=0)
    user_agent: str = Field(
        default="Mozilla/5.0 (Windows NT 10.0; Win64; x64) MarketData/1.0"
    )
    max_concurrent_downloads: int = Field(default=4, ge=1, le=16)


class LoggingConfig(BaseModel):
    level: str = Field(default="INFO")
    format: str = Field(default="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    file: Path = Field(default=Path("logs/marketdata.log"))


class PeriodConfig(BaseModel):
    start_year: int = Field(default=2020)
    end_year: int = Field(default_factory=lambda: date.today().year)


class SourcesConfig(BaseModel):
    cvm_cad_url: str = Field(
        default="https://dados.cvm.gov.br/dados/CIA_ABERTA/CAD/DADOS/cad_cia_aberta.csv"
    )
    cvm_fca_pattern: str = Field(
        default="https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FCA/DADOS/fca_cia_aberta_{year}.zip"
    )
    cvm_dfp_pattern: str = Field(
        default="https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/dfp_cia_aberta_{year}.zip"
    )
    cvm_itr_pattern: str = Field(
        default="https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/ITR/DADOS/itr_cia_aberta_{year}.zip"
    )
    b3_cotahist_pattern: str = Field(
        default="https://bvmf.bmfbovespa.com.br/InstDados/SerHist/COTAHIST_A{year}.ZIP"
    )


class AppConfig(BaseModel):
    storage: StorageConfig = Field(default_factory=StorageConfig)
    network: NetworkConfig = Field(default_factory=NetworkConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    period: PeriodConfig = Field(default_factory=PeriodConfig)
    sample_tickers: List[str] = Field(
        default_factory=lambda: ["PETR4", "VALE3", "ITUB4", "ABEV3", "RADL3", "ASAI3"]
    )
    sources: SourcesConfig = Field(default_factory=SourcesConfig)

    def ensure_directories(self) -> None:
        """Create necessary directories if they do not exist."""
        for path in [
            self.storage.base_dir,
            self.storage.raw_dir,
            self.storage.raw_dir / "cvm" / "cad",
            self.storage.raw_dir / "cvm" / "fca",
            self.storage.raw_dir / "cvm" / "dfp",
            self.storage.raw_dir / "cvm" / "itr",
            self.storage.raw_dir / "cvm" / "legacy",
            self.storage.raw_dir / "b3" / "cotahist",
            self.storage.bronze_dir,
            self.storage.silver_dir,
            self.storage.gold_dir,
            self.storage.database_path.parent,
            self.storage.logs_dir,
        ]:
            path.mkdir(parents=True, exist_ok=True)


def load_config(config_path: Optional[Path] = None) -> AppConfig:
    """Load application configuration from YAML file or return defaults."""
    if config_path is None and os.environ.get("MARKETDATA_CONFIG"):
        config_path = Path(os.environ["MARKETDATA_CONFIG"])
    if config_path is None:
        candidates = [
            Path("config.yaml"),
            Path(__file__).parent.parent / "config.yaml",
        ]
        for c in candidates:
            if c.exists():
                config_path = c
                break

    if config_path and config_path.exists():
        with open(config_path, "r", encoding="utf-8") as f:
            raw_data = yaml.safe_load(f) or {}
            config = AppConfig(**raw_data)
    else:
        config = AppConfig()

    if config_path:
        base = config_path.resolve().parent
        for key in StorageConfig.model_fields:
            value = getattr(config.storage, key)
            if not value.is_absolute():
                setattr(config.storage, key, (base / value).resolve())
    pointer = config.storage.base_dir / "current.json"
    if config.period.start_year > config.period.end_year:
        raise ValueError("Invalid configured year range")
    if pointer.exists():
        active = json.loads(pointer.read_text(encoding="utf-8"))
        for key in ["bronze_dir", "silver_dir", "gold_dir", "database_path"]:
            if key in active:
                setattr(config.storage, key, Path(active[key]))
    return config
