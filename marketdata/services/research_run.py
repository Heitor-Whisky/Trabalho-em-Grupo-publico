"""Isolated, resumable research extraction. Never publishes the active generation."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta, date
import copy
import hashlib
import io
import json
from pathlib import Path
import zipfile

import duckdb
import polars as pl

from marketdata.services.reference_service import ReferenceService, frame, iso_date
from marketdata.sources.base import BaseDownloader
from marketdata.sources.cvm.parser_statements import FinancialStatementsParser
from marketdata.sources.cvm.validation import package_validator
from marketdata.sources.b3.cotahist import CotahistParser
from marketdata.utils.files import atomic_write_bytes, atomic_write_parquet, compute_file_sha256, verify_zip_file
from marketdata.utils.duckdb_results import to_polars


def now():
    return datetime.now(timezone.utc).isoformat()


def save_json(path, value):
    atomic_write_bytes(Path(path), json.dumps(value, ensure_ascii=False, indent=2, default=str).encode("utf8"))


def intersection(start, end, first, last):
    lo, hi = max(start, first), min(end, last)
    return (lo, hi) if lo <= hi else (None, None)


class ResearchRun:
    def __init__(self, reference_path, output, start, end, service=None, historical_path=None):
        self.service = service or ReferenceService()
        self.reference = self.service.load(reference_path, historical_path=historical_path) if historical_path else self.service.load(reference_path)
        self.start, self.end = iso_date(start), iso_date(end)
        if not self.start or not self.end or self.start > self.end:
            raise ValueError("Invalid requested period")
        self.output = Path(output).resolve()
        active = self.service.md.config.storage
        if any(self.output == x.resolve() or self.output in x.resolve().parents or x.resolve() in self.output.parents for x in
               (active.raw_dir, active.silver_dir, active.gold_dir, active.bronze_dir)):
            raise ValueError("Output must be separate from active storage")
        self.output.mkdir(parents=True, exist_ok=True)
        manifest = self.output / "manifest.json"
        parameters = {"reference_sha256":self.reference["manifest"]["reference_id"], "start":self.start, "end":self.end,
                      "version_mode":"all", "adjusted_prices":False, "quarterly_derivation":False}
        if historical_path:
            parameters['historical_identifiers_sha256'] = self.reference['manifest']['historical_identifiers_sha256']
        self.manifest = json.loads(manifest.read_text(encoding="utf8")) if manifest.exists() else {
            "run_id": self.output.name, "created_at":now(), "parameters":parameters, "files":{}, "partitions":{}}
        if self.manifest["parameters"] != parameters:
            raise ValueError("Run parameters changed; use a new output directory")
        code_paths = [Path(__file__), Path(__file__).with_name("reference_service.py"),
                      Path(__file__).parents[1] / "sources/cvm/parser_statements.py", Path(__file__).parents[1] / "sources/b3/cotahist.py",
                      Path(__file__).parents[1] / "sources/cvm/validation.py"]
        from marketdata.utils.code_identity import code_signature
        self.code_hash = code_signature("marketdata.services.research_run")  # import closure (reference, parsers, validation...)
        import inspect
        self.processing_hash = hashlib.sha256((inspect.getsource(type(self).process)+inspect.getsource(type(self)._prices)+
            "".join(compute_file_sha256(p) for p in code_paths[1:])).encode()).hexdigest()
        if self.manifest.get("code_sha256") and self.manifest["code_sha256"]!=self.code_hash:
            self.manifest.setdefault("code_history",[]).append({"sha256":self.manifest["code_sha256"],"last_seen_at":now()})
        self.manifest["code_sha256"] = self.code_hash
        self.save()

    def save(self):
        self.manifest["updated_at"] = now()
        save_json(self.output / "manifest.json", self.manifest)

    def tasks(self, years=None):
        cfg = self.service.md.config
        tasks = []
        for year in years or range(int(self.start[:4]),int(self.end[:4])+1):
            for kind in ("itr", "dfp", "b3"):
                name = f"COTAHIST_A{year}.ZIP" if kind == "b3" else f"{kind}_cia_aberta_{year}.zip"
                url = (cfg.sources.b3_cotahist_pattern if kind=="b3" else getattr(cfg.sources,"cvm_"+kind+"_pattern")).format(year=year)
                local = cfg.storage.raw_dir / ("b3/cotahist" if kind=="b3" else "cvm/"+kind) / name
                tasks.append({"key":f"{kind}_{year}", "kind":kind, "year":year, "name":name, "url":url, "original_path":str(local)})
        return tasks

    def download(self, years=None, enabled=True, workers=2):
        """Inventory first. Existing valid archives are reused, never overwritten."""
        todo = []
        for task in self.tasks(years):
            previous = self.manifest["files"].get(task["key"], {})
            paths = [Path(task["original_path"]), self.output / "raw" / task["name"]]
            validator=package_validator(task['name'])
            validations={str(p):validator(p) for p in paths if p.exists()} if validator else {}
            usable=[p for p in paths if (validations.get(str(p),{}).get('usable') if validator else verify_zip_file(p))]
            usable.sort(key=lambda p:validations.get(str(p),{}).get('status')=='partial')
            valid=next(iter(usable),None)
            entry = {**task, "checked_at":now(), "local_status":"valid" if valid else "invalid" if any(p.exists() for p in paths) else "absent",
                     "download_status":"not_performed", "processing_status":"not_processed",
                     "history":previous.get("history",[]) + ([{k:previous.get(k) for k in ("checked_at","download_status","error","http_status")}] if previous else [])}
            if validations:entry['content_validations']=validations
            if valid:
                entry.update(path=str(valid),sha256=compute_file_sha256(valid),bytes=valid.stat().st_size,
                             validation="zip_crc_passed",download_status="reused_valid",obtained_at=previous.get("obtained_at"),
                             acquisition="downloaded_this_run" if valid.parent==self.output/"raw" else "preexisting")
                if validator:entry['validation']='content_'+validations[str(valid)]['status']
                sidecar=valid.with_suffix(valid.suffix+".download.json")
                if sidecar.exists():
                    try:entry["obtained_at"]=json.loads(sidecar.read_text(encoding="utf8")).get("timestamp")
                    except (ValueError,OSError): pass
                self.manifest["files"][task["key"]] = entry
            elif enabled:
                todo.append(task)
                self.manifest["files"][task["key"]] = entry
            else:
                self.manifest["files"][task["key"]] = entry
        self.save()
        def fetch(task):
            cfg=self.service.md.config.network
            result=BaseDownloader(timeout=max(cfg.timeout,60),retries=cfg.retries,backoff_factor=cfg.backoff_factor,
                                  user_agent=cfg.user_agent).download_file(task["url"],self.output/"raw"/task["name"],is_zip=True,content_validator=package_validator(task['name']))
            return task,result
        with ThreadPoolExecutor(max_workers=max(1,min(workers,4))) as pool:
            for future in as_completed([pool.submit(fetch,t) for t in todo]):
                task,result=future.result(); entry=self.manifest["files"][task["key"]]
                entry.update(http_status=result.status_code,error=result.error_message,obtained_at=result.timestamp if result.success else None,
                             acquisition="downloaded_this_run" if result.success else "not_obtained",
                             download_status="downloaded" if result.success else "not_found_at_source" if result.status_code==404 else "download_failed")
                if result.success:
                    entry.update(path=str(result.destination),sha256=result.sha256,bytes=result.file_size,validation="zip_crc_passed",local_status="valid")
                    if hasattr(result,'content_validation'):entry.update(validation='content_'+result.content_validation['status'],content_validations={str(result.destination):result.content_validation})
                elif hasattr(result,'rejected_path'):entry['rejected_path']=result.rejected_path
                self.save()
                print(task["key"],entry["download_status"],flush=True)
        return self.manifest["files"]

    def selected_reference(self, company_ids=None):
        ref=copy.deepcopy(self.reference)
        if company_ids is not None:
            unknown=set(company_ids)-{x["external_company_id"] for x in ref["Empresas"] if x["selected"]}
            if unknown: raise ValueError("Unknown/nonselected external companies: "+str(sorted(unknown)))
            for name in ("Empresas","Tickers"):
                for row in ref[name]: row["selected"] = row["selected"] and row["external_company_id"] in company_ids
        return ref

    def process(self, stage="full", years=None, company_ids=None):
        """One independently checkpointed annual source partition at a time."""
        ref=self.selected_reference(company_ids)
        from marketdata.services.historical_identity import bindings, apply as apply_identity
        identity_bindings = bindings(ref)
        ids=sorted({x['codigo_cvm'] for x in identity_bindings})
        scope=hashlib.sha256(json.dumps(identity_bindings, sort_keys=True).encode()).hexdigest()
        for task in self.tasks(years):
            entry=self.manifest["files"].get(task["key"],{})
            key=stage+":"+task["key"]
            if entry.get("local_status")!="valid": continue
            fingerprint=hashlib.sha256((entry["sha256"]+scope+self.processing_hash).encode()).hexdigest()
            previous=self.manifest["partitions"].get(key,{})
            if previous.get("fingerprint")==fingerprint and previous.get("status")=="complete" and all(
                Path(p).exists() and compute_file_sha256(Path(p))==sha for p,sha in previous.get("outputs",{}).items()):
                entry["processing_status"]="content_partial_checkpoint_reused" if entry.get('validation')=='content_partial' else "processed_checkpoint_reused"
                print(key,"checkpoint reused",flush=True);continue
            result={"fingerprint":fingerprint,"code_sha256":self.code_hash,"processing_sha256":self.processing_hash,"source_sha256":entry["sha256"],"started_at":now(),"status":"processing","outputs":{}}
            self.manifest["partitions"][key]=result;self.save()
            try:
                if compute_file_sha256(Path(entry["path"])) != entry["sha256"]:
                    raise ValueError("Source changed since validated inventory; inventory again before resuming")
                if task["kind"]=="b3":
                    result.update(self._prices(Path(entry["path"]),ref,stage,task["year"]))
                else:
                    df=FinancialStatementsParser().parse(Path(entry["path"]),company_cvm_codes=ids,
                        start_reference_date=self.start,end_reference_date=self.end)
                    if len(df):
                        # CVM identity in the file must agree with the official-ID reconciliation.
                        expected={x["resolved_cvm_code"]:x["cnpj_digits"] for x in ref["Empresas"] if x["selected"] and x.get("resolved_cvm_code")}
                        if any(expected.get(c) and n != expected[c] for c,n in df.select("cd_cvm","cnpj").unique().iter_rows()):
                            raise ValueError("Systemic identity mismatch: CVM/CNPJ")
                        df=apply_identity(df, ref).with_columns(pl.lit(task["kind"].upper()).alias("document_type"),pl.lit(task["year"]).alias("source_archive_year"),
                                           pl.lit("all").alias("export_version_mode"))
                        dest=self.output/stage/"demonstracoes"/(task["key"]+".parquet")
                        atomic_write_parquet(dest,df);result["outputs"][str(dest)]=compute_file_sha256(dest)
                    result["financial_rows"]=len(df)
                if compute_file_sha256(Path(entry["path"])) != entry["sha256"]:
                    raise ValueError("Source changed during processing")
                result.update(status="complete",finished_at=now())
                entry["processing_status"]="processed_with_records" if result.get("financial_rows",0)+result.get("price_rows",0) else "processed_no_matching_records"
                if entry.get('validation')=='content_partial':entry['processing_status']='content_partial'
            except Exception as exc:
                result.update(status="failed",error=type(exc).__name__+": "+str(exc));entry["processing_status"]="processing_failed"
            self.save();print(key,result["status"],result.get("financial_rows",result.get("price_rows")),result.get("error",""),flush=True)
        return self.manifest["partitions"]

    def _prices(self,path,ref,stage,year):
        """Stream annual quotes once; retain outside-interval observations as evidence."""
        tickers={r["ticker"] for r in ref["Tickers"] if r["selected"]}
        digest=compute_file_sha256(path); batches=[];unmatched=[];lines=[];numbers=[]
        observed=[]
        def flush():
            if not lines:return
            parsed=CotahistParser().parse_lines(lines,source_file=path.name).with_columns(pl.Series("source_line",numbers),pl.lit(digest).alias("source_sha256"))
            # Reference describes the spot market; other market types are not merged into it.
            parsed=parsed.filter(pl.col("market_type_code")=="010")
            if len(parsed):
                matched=self.service.extract_prices(ref,self.start,self.end,quotes=parsed)
                if len(matched):batches.append(matched)
                keys=["date","ticker","market_type_code","isin","dist_number"]
                rest=parsed.join(matched.select(keys),on=keys,how="anti") if len(matched) else parsed
                if len(rest):unmatched.append(rest)
                observed.append(parsed.group_by("ticker","isin").agg(pl.col("date").min().alias("first"),pl.col("date").max().alias("last"),pl.len().alias("rows")))
            lines.clear();numbers.clear()
        with zipfile.ZipFile(path) as archive:
            names=[n for n in archive.namelist() if n.lower().endswith('.txt')]
            if len(names)!=1:raise ValueError("Expected one COTAHIST TXT")
            with io.TextIOWrapper(archive.open(names[0]),encoding="latin1") as stream:
                for n,line in enumerate(stream,1):
                    if line.startswith("01") and line[12:24].strip() in tickers and self.start.replace('-','')<=line[2:10]<=self.end.replace('-',''):
                        lines.append(line);numbers.append(n)
                        if len(lines)>=25000:flush()
                flush()
        result={"outputs":{},"price_rows":0,"outside_interval_rows":0}
        for name,frames in (("cotacoes",batches),("cotacoes_fora_intervalo",unmatched)):
            if frames:
                df=pl.concat(frames,how="diagonal_relaxed")
                if df.select(pl.struct(["date","ticker","market_type_code","isin","dist_number"]).is_duplicated().any()).item():
                    raise ValueError("Systemic duplicate COTAHIST keys")
                dest=self.output/stage/name/f"b3_{year}.parquet";atomic_write_parquet(dest,df)
                result["outputs"][str(dest)]=compute_file_sha256(dest)
                result["price_rows" if name=="cotacoes" else "outside_interval_rows"]=len(df)
        return result

    def tables(self, stage, name):
        # Only checkpoint-complete outputs, never stale files from failed attempts.
        return [p for k,v in self.manifest["partitions"].items() if k.startswith(stage+":") and v.get("status")=="complete"
                for p in v["outputs"] if Path(p).parent.name==name]

    def validate_pilot(self, specification):
        failures=[{"partition":k,"error":v.get("error")} for k,v in self.manifest["partitions"].items()
                  if k.startswith("pilot:") and v.get("status")=="failed"]
        cases=[]; windows=[]
        quotes=self.tables("pilot","cotacoes"); outside=self.tables("pilot","cotacoes_fora_intervalo")
        financial=self.tables("pilot","demonstracoes")
        with duckdb.connect() as con:
            if quotes:con.from_parquet(quotes,union_by_name=True).create_view("matched")
            if quotes or outside:
                con.from_parquet(quotes+outside,union_by_name=True).create_view("observed")
            if financial:con.from_parquet(financial,union_by_name=True).create_view("financial")
            for case in specification["cases"]:
                ids=[x["internal_company_id"] for x in self.reference["Empresas"] if x["external_company_id"] in case["company_ids"]]
                result={**case,"financial":[],"quotes":[]}
                if financial:
                    result["financial"]=to_polars(con.sql("""SELECT company_id,reference_date,document_type,list(DISTINCT filing_version) AS versions,
                        list(DISTINCT filing_date) AS filing_dates,list(DISTINCT statement_type) AS statements,
                        list(DISTINCT consolidated) AS regimes,count(*) AS rows FROM financial
                        WHERE company_id IN (SELECT unnest(?)) AND source_archive_year IN (SELECT unnest(?)) GROUP BY ALL ORDER BY company_id,reference_date""", params=[ids,case["years"]])).to_dicts()
                if quotes:
                    result["quotes"]=to_polars(con.sql("""SELECT external_company_id,ticker,isin,reference_row_id,min(date) AS first,max(date) AS last,count(*) AS rows
                        FROM matched WHERE external_company_id IN (SELECT unnest(?)) AND cast(substr(date,1,4) AS INTEGER) IN (SELECT unnest(?))
                        GROUP BY ALL ORDER BY ticker,first""", params=[case["company_ids"],case["years"]])).to_dicts()
                cases.append(result)
                for eid in case.get("events",[]):
                    event=next(x for x in self.reference["Eventos"] if x["event_id"]==eid)
                    effect=date.fromisoformat(event["data_referencia_b3"]);width=specification.get("transition_window_calendar_days",14)
                    lo=(effect-timedelta(days=width)).isoformat();hi=(effect+timedelta(days=width)).isoformat()
                    for link in self.reference["Vinculos_Eventos"]:
                        if link["event_id"]!=eid:continue
                        obs=[]
                        if quotes or outside:
                            obs=to_polars(con.sql("""SELECT ticker,isin,min(date) AS observed_first,max(date) AS observed_last,
                                max(date) FILTER (WHERE date < ?) AS last_before_effect,
                                min(date) FILTER (WHERE date >= ?) AS first_on_or_after_effect,
                                count(*) AS rows,count(*) FILTER (WHERE date < ? OR date > ?) AS outside_declared_interval
                                FROM observed WHERE ticker=? AND date BETWEEN ? AND ? GROUP BY ticker,isin""", params=[effect.isoformat(),effect.isoformat(),link["primeiro_pregao"],link["ultimo_pregao"],link["ticker"],lo,hi])).to_dicts()
                        windows.append({"event_id":eid,"ticker":link["ticker"],"declared_isin":link["isin"],"company_id":link["external_company_id"],
                                        "declared_start":link["primeiro_pregao"],"declared_end":link["ultimo_pregao"],"window_start":lo,"window_end":hi,
                                        "rule":link["regra_no_evento"],"observations":obs})
        result={"application_gate_passed":not failures,"systemic_failures":failures,"cases":cases,"transition_windows":windows,
                "source_limitations":[{k:v.get(k) for k in ("key","url","download_status","error","validation","content_validations")} for v in self.manifest["files"].values() if v.get("local_status")!="valid" or v.get('validation')=='content_partial'],
                "note":"Gate concerns systemic application failures; unavailable source periods remain unverified. All unmatched ticker observations are preserved separately; outside-window observations can belong to another legal occurrence."}
        save_json(self.output/"pilot_validation.json",result)
        self.manifest["pilot_gate"]={"passed":not failures,"checked_at":now(),"specification_sha256":hashlib.sha256(json.dumps(specification,sort_keys=True).encode()).hexdigest()};self.save()
        return result

    def execute(self, pilot, download=True):
        years=sorted({y for c in pilot["cases"] for y in c["years"]})
        companies=sorted({i for c in pilot["cases"] for i in c["company_ids"]})
        self.download(years,enabled=download)
        self.process("pilot",years,companies)
        self.report("pilot",companies,years)
        result=self.validate_pilot(pilot)
        if not result["application_gate_passed"]:
            raise ValueError("Pilot systemic failure; see pilot_validation.json. Full extraction not started.")
        remaining=[y for y in range(int(self.start[:4]),int(self.end[:4])+1) if y not in years]
        if remaining:self.download(remaining,enabled=download)
        self.process("full")
        return self.report("full")

    def report(self, stage="full", company_ids=None, years=None):
        """Effective coverage derives from complete partitions, not aliases/file presence."""
        ref=self.selected_reference(company_ids)
        root=self.output/stage;root.mkdir(parents=True,exist_ok=True)
        def publish(name, df):
            atomic_write_parquet(root/(name+".parquet"),df)
            # CSV carries nested diagnostics as JSON, not misleading flattened rows.
            flat=df.with_columns([pl.col(c).map_elements(lambda v:json.dumps(v.to_list() if hasattr(v,"to_list") else v,ensure_ascii=False,default=str),return_dtype=pl.String).alias(c)
                                  for c,t in df.schema.items() if t.is_nested()])
            atomic_write_bytes(root/(name+".csv"),flat.write_csv().encode("utf-8-sig"))
        for name,key in (("companhias","Empresas"),("instrumentos","Tickers"),("eventos","Eventos"),("vinculos_eventos","Vinculos_Eventos"),
                         ("fontes","Fontes"),("reconciliacao","reconciliation"),("revisao","Revisao"),("dicionario","Dicionario")):
            publish(name,frame(ref[key]))
        selected=[x for x in ref["Empresas"] if x["selected"]]
        selected_years=list(years or range(int(self.start[:4]),int(self.end[:4])+1))
        financial_files=self.tables(stage,"demonstracoes");price_files=self.tables(stage,"cotacoes")
        with duckdb.connect(config={"memory_limit":"1GB", "threads":2,
                                   "temp_directory":str(root/"report_tmp")}) as con:
            periods=pl.DataFrame();financial_years=[];documents={};accounting={};archive_years={}
            if financial_files:
                con.from_parquet(financial_files,union_by_name=True).create_view("fin")
                periods=con.sql("""SELECT company_id,cd_cvm,cnpj,reference_date,document_type,
                    list(DISTINCT filing_version ORDER BY filing_version) AS versions,
                    list(DISTINCT filing_date ORDER BY filing_date) FILTER (WHERE filing_date IS NOT NULL) AS filing_dates,
                    list(DISTINCT statement_type ORDER BY statement_type) AS statements,
                    list(DISTINCT consolidated ORDER BY consolidated) AS consolidated_regimes,
                    list(DISTINCT statement_type||':'||CASE WHEN consolidated THEN 'consolidated' ELSE 'individual' END) AS statement_regimes,
                    list(DISTINCT source_archive_year ORDER BY source_archive_year) AS source_archive_years,
                    count(*) AS records, count(*) FILTER (WHERE exercise_order='ÚLTIMO') AS current_exercise_records,
                    count(*) FILTER (WHERE filing_date IS NULL) AS missing_filing_date_records
                    FROM fin GROUP BY ALL ORDER BY company_id,reference_date,document_type""").pl()
                publish("cobertura_financeira_periodos",periods)
                # Identify repeated keys before collecting lineage lists. Building
                # lists for every account in the entire history exhausts RAM.
                duplicate_frames=[]
                key_fields="company_id,reference_date,document_type,filing_version,statement_type,consolidated,account_code,start_date,end_date,exercise_order,equity_column"
                for path in financial_files:
                    con.from_parquet(path).create_view("dup_source",replace=True)
                    keys=con.sql("SELECT "+key_fields+" FROM dup_source GROUP BY ALL HAVING count(*)>1").pl()
                    if keys.is_empty():continue
                    con.register("duplicate_keys",keys.to_arrow())
                    join=" AND ".join(f"s.{k} IS NOT DISTINCT FROM k.{k}" for k in key_fields.split(","))
                    con.sql("SELECT s.* FROM dup_source s SEMI JOIN duplicate_keys k ON "+join).create_view("duplicate_rows",replace=True)
                    duplicate_frames.append(con.sql("""SELECT company_id,reference_date,document_type,filing_version,statement_type,
                    consolidated,account_code,start_date,end_date,exercise_order,equity_column,
                    count(*) AS records,count(DISTINCT value) AS distinct_values,
                    list(DISTINCT value_original_text) AS source_values,
                    list(source_csv||':'||cast(source_row AS VARCHAR)) AS source_lines,
                    list(DISTINCT source_sha256) AS source_hashes,
                    count(DISTINCT value)>1 AS value_conflict
                    FROM duplicate_rows GROUP BY company_id,reference_date,document_type,filing_version,statement_type,
                    consolidated,account_code,start_date,end_date,exercise_order,equity_column
                    HAVING count(*)>1 ORDER BY company_id,reference_date,statement_type,account_code""").pl())
                duplicates=pl.concat(duplicate_frames,how="diagonal_relaxed") if duplicate_frames else frame([])
                publish("duplicidades_contabeis_origem",duplicates)
                for row in periods.to_dicts():
                    if row["current_exercise_records"]:
                        key=(row["company_id"],row["document_type"])
                        accounting.setdefault(key,set()).add(int(row["reference_date"][:4]))
                        archive_years.setdefault(key,set()).update(row["source_archive_years"])
                        documents.setdefault((*key,int(row["reference_date"][:4])),set()).add(row["reference_date"])
            else:publish("cobertura_financeira_periodos",frame([]))
            for c in selected:
                for y in selected_years:
                    for doc in ("ITR","DFP"):
                        key=stage+":"+doc.lower()+"_"+str(y)
                        part=self.manifest["partitions"].get(key,{})
                        file=self.manifest["files"].get(doc.lower()+"_"+str(y),{})
                        dates=sorted(documents.get((c["internal_company_id"],doc,y),set()))
                        financial_years.append({"external_company_id":c["external_company_id"],"company_id":c["internal_company_id"],"codigo_cvm":c["codigo_cvm"],"cnpj_digits":c["cnpj_digits"],"reference_year":y,"document_type":doc,
                                                "reference_periods":dates,"distinct_periods":len(dates),
                                                "status":"records_found" if dates else "processed_no_matching_records" if part.get("status")=="complete" else file.get("download_status","not_performed"),
                                                "processing_status":part.get("status","not_processed")})
            publish("cobertura_financeira_anos",frame(financial_years))
            eligibility=[]
            for c in selected:
                cy={doc:sorted(accounting.get((c["internal_company_id"],doc),set())) for doc in ("ITR","DFP")}
                ay={doc:sorted(archive_years.get((c["internal_company_id"],doc),set())) for doc in ("ITR","DFP")}
                gaps=any(x["external_company_id"]==c["external_company_id"] and x["processing_status"]!="complete" for x in financial_years)
                eligible=len(cy["ITR"])>=5 and len(cy["DFP"])>=5
                eligibility.append({"external_company_id":c["external_company_id"],"company_id":c["internal_company_id"],"name":c.get("nome_empresarial"),
                                    "reference_itr_files":c.get("itr_anos_com_dados"),"reference_dfp_files":c.get("dfp_anos_com_dados"),
                                    "reference_criterion":c.get("criterio_minimo_5_anos_itr_dfp"),
                                    "observed_itr_archive_years":ay["ITR"],"observed_dfp_archive_years":ay["DFP"],
                                    "observed_itr_accounting_years":cy["ITR"],"observed_dfp_accounting_years":cy["DFP"],
                                    "proposal":"sufficient_minimum_distinct_years" if eligible else "inconclusive_missing_sources" if gaps else "below_minimum_observed",
                                    "selection_changed":False,"note":"Five distinct years do not prove consecutive years or twenty complete quarters; comparative-only rows do not establish original documents."})
            publish("elegibilidade_observada",frame(eligibility))
            if price_files:
                con.from_parquet(price_files,union_by_name=True).create_view("prices")
                by_bdi=con.sql("""SELECT reference_row_id AS instrument_reference_id,bdi_code,
                    count(DISTINCT date) FILTER (WHERE trades_count>0) AS days_with_trades,
                    sum(trades_count) AS trades,sum(volume) AS volume_brl,count(*) AS rows
                    FROM prices GROUP BY ALL ORDER BY instrument_reference_id,bdi_code""").pl()
                publish("estatisticas_por_bdi",by_bdi)
            prices_coverage=[]
            for r in ref["Tickers"]:
                if not r["selected"]:continue
                lo,hi=intersection(self.start,self.end,r["primeiro_pregao"],r["ultimo_pregao"])
                applicable=lo is not None
                query_years=[y for y in selected_years if applicable and int(lo[:4])<=y<=int(hi[:4])]
                missing=[y for y in query_years if self.manifest["partitions"].get(stage+":b3_"+str(y),{}).get("status")!="complete"]
                obs={"observed_start":None,"observed_end":None,"days_with_trades":None,"trades":None,"volume_brl":None,"rows":0}
                if price_files and applicable:
                    row=con.execute("""SELECT min(date),max(date),count(DISTINCT date) FILTER (WHERE trades_count>0),sum(trades_count),sum(volume),count(*)
                        FROM prices WHERE external_company_id=? AND ticker=? AND (? IS NULL OR isin=?) AND date BETWEEN ? AND ?""",
                        [r["external_company_id"],r["ticker"],r["isin"],r["isin"],lo,hi]).fetchone()
                    obs=dict(zip(obs,row))
                    if not obs["rows"]:obs["days_with_trades"]=None
                history_years=list(range(int(r["primeiro_pregao"][:4]),int(r["ultimo_pregao"][:4])+1))
                history_missing=[y for y in history_years if y not in query_years or y in missing]
                status="not_applicable" if not applicable or not query_years else "records_found_partial_coverage" if missing and obs["rows"] else "not_verified" if missing else "processed_with_matching_records" if obs["rows"] else "processed_no_matching_records"
                prices_coverage.append({"external_company_id":r["external_company_id"],"company_id":r["internal_company_id"],"ticker":r["ticker"],"isin":r["isin"],"instrument_reference_id":r["reference_row_id"],
                                        "declared_start":r["primeiro_pregao"],"declared_end":r["ultimo_pregao"],"requested_start":self.start,"requested_end":self.end,
                                        "intersection_start":lo,"intersection_end":hi,"requested_years":query_years,"unprocessed_requested_years":missing,
                                        "unverified_historical_years":history_missing,"requested_status":status,
                                        "historical_status":"all_years_processed" if not history_missing else "not_fully_verified",**obs})
            publish("cobertura_precos",frame(prices_coverage))
            if price_files:
                originals=frame(ref["Tickers"])
                stat_fields=("dias_negociados_janela","negocios_janela","volume_total_janela_brl")
                for field in stat_fields:
                    if field not in originals.columns:originals=originals.with_columns(pl.lit(None,dtype=pl.Float64).alias(field))
                comparison=frame(prices_coverage).join(originals.select("reference_row_id",*stat_fields),left_on="instrument_reference_id",right_on="reference_row_id")
                bdi02=by_bdi.filter(pl.col("bdi_code")=="02").select("instrument_reference_id",pl.col("days_with_trades").alias("days_bdi02"),pl.col("trades").alias("trades_bdi02"),pl.col("volume_brl").alias("volume_bdi02"))
                comparison=comparison.join(bdi02,on="instrument_reference_id",how="left")
                for observed,original in (("days_with_trades","dias_negociados_janela"),("days_bdi02","dias_negociados_janela"),("trades_bdi02","negocios_janela"),("volume_bdi02","volume_total_janela_brl")):
                    comparison=comparison.with_columns(pl.when(pl.col("historical_status")=="all_years_processed")
                        .then((pl.col(observed)-pl.col(original)).abs()>0.01).otherwise(None).alias(observed+"_differs_from_reference"))
                publish("comparacao_referencia",comparison)
            files=[{**v,"stage_processing_status":self.manifest["partitions"].get(stage+":"+k,{}).get("status","not_processed"),
                    "processing_error":self.manifest["partitions"].get(stage+":"+k,{}).get("error")} for k,v in self.manifest["files"].items()]
            publish("cobertura_arquivos",frame(files))
            summary={"selected_companies":len(selected),"financial_companies":periods["company_id"].n_unique() if len(periods) else 0,
                     "financial_distinct_documents":len(periods.filter(pl.col("current_exercise_records")>0)) if len(periods) else 0,
                     "financial_rows":int(periods["records"].sum()) if len(periods) else 0,
                     "price_intervals_with_records":sum(x["rows"]>0 for x in prices_coverage),
                     "price_rows":con.execute("SELECT count(*) FROM prices").fetchone()[0] if price_files else 0,
                     "eligibility_proposals":dict(frame(eligibility).group_by("proposal").len().iter_rows()),
                     "source_gaps":sum(x["local_status"]!="valid" or x.get('validation')=='content_partial' for x in files),
                     "failed_partitions":sorted(k for k,v in self.manifest["partitions"].items() if k.startswith(stage+":") and v.get("status")!="complete"),
                     "stage":stage,"updated_at":now()}
            save_json(root/"summary.json",summary)
            self.manifest[stage+"_summary"]=summary
            if stage=="full":
                self.manifest["delivery_status"]="partial_sources_or_processing" if summary["source_gaps"] or summary["failed_partitions"] else "extraction_complete_with_source_diagnostics"
            self.save()
            return summary

    def close(self):
        self.service.md.close()
