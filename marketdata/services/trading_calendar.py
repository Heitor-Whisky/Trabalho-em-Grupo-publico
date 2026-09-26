"""Exchange-wide observed sessions from validated, complete COTAHIST archives.

This is an observed calendar, not a forward holiday forecast. No single issuer
defines sessions. Missing annual archives must not be silently bridged.
"""
from collections import Counter
from datetime import datetime
from pathlib import Path
from zipfile import ZipFile
import polars as pl
from marketdata.utils.files import compute_file_sha256


def observed_calendar(path, expected_hash=None, market="010", strict_trailer=True):
    path = Path(path)
    digest = compute_file_sha256(path)
    if expected_hash and digest != expected_hash:
        raise ValueError(f"Hash divergente: {path.name}")
    counts = Counter()
    with ZipFile(path) as archive:
        members = [n for n in archive.namelist() if n.upper().endswith('.TXT')]
        if len(members) != 1:
            raise ValueError("COTAHIST deve conter um TXT")
        header, trailer, lines, declared = 0, 0, 0, None
        with archive.open(members[0]) as source:
            for raw in source:
                line = raw.rstrip(b'\r\n')
                lines += 1
                if len(line) != 245:
                    raise ValueError(f"Registro COTAHIST truncado: {lines}")
                if trailer:raise ValueError('Registros após trailer')
                if line[:2] == b'00':
                    if lines!=1:raise ValueError('Header fora do início')
                    header += 1
                elif line[:2] == b'99':
                    trailer += 1
                    declared=int(line[31:42])
                elif line[:2] == b'01':
                    if line[24:27].decode('ascii') == market:
                        day = datetime.strptime(line[2:10].decode('ascii'), '%Y%m%d').date().isoformat()
                        counts[day] += 1
                else:
                    raise ValueError("Tipo de registro COTAHIST desconhecido")
        # Reading to EOF also verifies ZIP CRC.
        if header != 1 or trailer != 1 or not counts:
            raise ValueError("Arquivo anual incompleto ou sem mercado solicitado")
        if declared!=lines and strict_trailer:
            raise ValueError(f'Trailer divergente: declarado={declared}, observado={lines}')
    return pl.DataFrame([dict(date=d, market=market, market_records=n,
        source_complete=declared==lines, source_file=path.name, source_sha256=digest,
        declared_records=declared,physical_records=lines,source_status='validated' if declared==lines else 'trailer_count_mismatch_no_zero_imputation',
        calendar_basis='exchange_wide_observed_sessions') for d,n in sorted(counts.items())])
