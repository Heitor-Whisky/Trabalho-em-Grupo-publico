"""Period-aware statement selection shared by storage, API and exports.

Comparatives remain in Silver. Only current-period observations enter analytics.
Per-share figures are never differenced or summed. Missing predecessors stay null.
"""

import duckdb
import polars as pl
from marketdata.utils.duckdb_results import to_polars


LATEST_SQL = """
SELECT * FROM financial_statements
QUALIFY filing_version = max(filing_version) OVER (
 PARTITION BY company_id, reference_date, period_type)
"""


def select_periods(df, frequency: str = "annual", destination=None, basis_history=None):
    """Select reported periods or compatible standalone derivations.

    Quarterly differences require positive cross-document evidence, not merely
    the absence of an observed revision. Insufficient context leaves
    selected_value/value_quarter null and preserves reported values, operands
    and accounting_basis_evidence. Direct quarters and stock accounts do not
    require that bridge. basis_history may add local evidence; callers must
    filter input versions to their as-of cutoff. Evidence is additionally
    bounded by the latest selected component's availability.

    AUD-01 changed nullable results without changing this signature. Consumers
    must not substitute value_ytd/value_normalized for a restricted quarter.
    External documentary catalogs are consumed by the research services, not
    by this SQL selector.
    """
    if frequency not in {"annual", "quarterly"}:
        raise ValueError("frequency must be annual or quarterly")
    if isinstance(df, pl.DataFrame) and df.is_empty():
        return df
    with duckdb.connect() as con:
        if isinstance(df, pl.DataFrame):
            con.register("input_statements", df.to_arrow())
        else:
            con.from_parquet(str(df)).create_view("input_statements")
        columns = set(con.sql("SELECT * FROM input_statements LIMIT 0").columns)
        extras = []
        if "unit" not in columns:
            extras.append(
                "CASE WHEN account_code LIKE '3.99%' THEN 'BRL/share' ELSE 'BRL' END AS unit"
            )
        if "value_conflict" not in columns:
            extras.append("FALSE AS value_conflict")
        if "equity_column" not in columns:
            extras.append("CAST('' AS VARCHAR) AS equity_column")
        for name in ["source_row", "source_csv", "source_sha256"]:
            if name not in columns:
                extras.append("NULL AS " + name)
        con.execute(
            "CREATE VIEW financial_statements AS SELECT *"
            + (" ," + ",".join(extras) if extras else "")
            + " FROM input_statements"
        )

        def result(sql):
            if destination is not None:
                destination.parent.mkdir(parents=True, exist_ok=True)
                con.sql(sql).write_parquet(
                    str(destination), compression="zstd", row_group_size=100000
                )
                return destination
            return to_polars(con.sql(sql))

        con.execute("CREATE VIEW latest AS " + LATEST_SQL)
        con.execute(
            "CREATE VIEW usable AS SELECT * FROM latest QUALIFY NOT bool_or(value_conflict AND exercise_order='ÚLTIMO') OVER (PARTITION BY company_id, reference_date, period_type)"
        )
        # Longest duration in the filing is YTD; shortest may be directly reported Q2/Q3.
        con.execute(
            """CREATE VIEW current_rows AS
          SELECT *, min(try_cast(start_date AS DATE)) OVER
            (PARTITION BY company_id, reference_date, consolidated) fiscal_start
          FROM usable WHERE exercise_order = 'ÚLTIMO'
            AND try_cast(end_date AS DATE) = try_cast(reference_date AS DATE)"""
        )
        if frequency == "annual":
            return result(
                """SELECT *, value_normalized AS selected_value,
                'reported_annual' AS transformation, filing_date AS availability_date
                FROM current_rows WHERE period_type='ANNUAL'
                AND (statement_type IN ('BPA','BPP') OR
                     date_diff('day', try_cast(start_date AS DATE), try_cast(end_date AS DATE)) BETWEEN 330 AND 380)
                QUALIFY row_number() OVER (PARTITION BY company_id, reference_date,
                  statement_type, consolidated, account_code, coalesce(equity_column,''),currency,scale ORDER BY start_date, filing_version DESC)=1
                ORDER BY company_id,reference_date,statement_type,account_code"""
            )
        from marketdata.analytics.statement_basis import register_basis_check
        if basis_history is not None:
            con.register('basis_history_input', basis_history.to_arrow())
            history_columns=set(basis_history.columns)
            history_extras=[x for x in extras if x.rsplit(' AS ',1)[-1] not in history_columns]
            if 'equity_column' not in history_columns and not any('AS equity_column' in x for x in history_extras):
                history_extras.append("CAST('' AS VARCHAR) AS equity_column")
            con.execute('CREATE VIEW basis_history AS SELECT *' + (',' + ','.join(history_extras) if history_extras else '') + ' FROM basis_history_input')
        register_basis_check(con, 'basis_history' if basis_history is not None else 'financial_statements')
        return result(
            """
        WITH ranked AS (
          SELECT *, row_number() OVER (PARTITION BY company_id,reference_date,
            statement_type,consolidated,account_code,coalesce(equity_column,''),currency,scale ORDER BY start_date NULLS LAST) r,
            first_value(CASE WHEN date_diff('day',try_cast(start_date AS DATE),try_cast(end_date AS DATE))
              BETWEEN 75 AND 105 THEN value_normalized END IGNORE NULLS) OVER (
              PARTITION BY company_id,reference_date,statement_type,consolidated,account_code,coalesce(equity_column,''),currency,scale
              ORDER BY start_date ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) direct_quarter,
            first_value(CASE WHEN date_diff('day',try_cast(start_date AS DATE),try_cast(end_date AS DATE)) BETWEEN 75 AND 105
              THEN struct_pack(start_date:=start_date,source_row:=source_row,source_csv:=source_csv,value:=value,value_normalized:=value_normalized) END IGNORE NULLS)
              OVER (PARTITION BY company_id,reference_date,statement_type,consolidated,account_code,coalesce(equity_column,''),currency,scale ORDER BY start_date ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) reported_quarter_origin
          FROM current_rows
        ), ytd AS (
          SELECT * EXCLUDE(r), lag(value_normalized) OVER w prev_value,
            lag(end_date) OVER w prev_end, lag(filing_date) OVER w prev_filing_date,
            lag(source_file) OVER w prev_source_file,
            lag(filing_version) OVER w prev_version, lag(source_row) OVER w prev_source_row, lag(source_sha256) OVER w prev_source_sha256, lag(account_name) OVER w prev_account_name
          FROM ranked WHERE r=1
          WINDOW w AS (PARTITION BY company_id,statement_type,account_code,consolidated,
            coalesce(equity_column,''),currency,scale,fiscal_start ORDER BY reference_date)
        ), calculated AS (
          SELECT * EXCLUDE(quarter,fiscal_year),
            CASE WHEN fiscal_start IS NULL THEN quarter ELSE
              cast(ceil((date_diff('month',fiscal_start,try_cast(end_date AS DATE))+1)/3.0) AS INTEGER) END AS quarter,
            CASE WHEN fiscal_start IS NULL THEN fiscal_year ELSE
              year(fiscal_start)+CASE WHEN month(fiscal_start)=1 THEN 0 ELSE 1 END END AS fiscal_year,
            value_normalized AS value_ytd,
            CASE WHEN statement_type IN ('BPA','BPP') OR (statement_type LIKE 'DFC%' AND account_code='6.05.02') THEN value_normalized
              WHEN statement_type LIKE 'DFC%' AND account_code='6.05.01' THEN NULL
              WHEN direct_quarter IS NOT NULL THEN direct_quarter
              WHEN unit='BRL/share' THEN NULL
              WHEN date_diff('day',try_cast(prev_end AS DATE),try_cast(end_date AS DATE)) BETWEEN 75 AND 105 AND account_name=prev_account_name
                THEN value_normalized-prev_value ELSE NULL END value_quarter,
            CASE WHEN statement_type IN ('BPA','BPP') OR (statement_type LIKE 'DFC%' AND account_code='6.05.02') THEN 'reported_stock'
              WHEN statement_type LIKE 'DFC%' AND account_code='6.05.01' THEN 'cash_beginning_requires_previous_close'
              WHEN direct_quarter IS NOT NULL THEN 'reported_quarter'
              WHEN unit='BRL/share' THEN 'per_share_not_additive'
              WHEN date_diff('day',try_cast(prev_end AS DATE),try_cast(end_date AS DATE)) BETWEEN 75 AND 105 AND account_name=prev_account_name
                THEN 'ytd_difference' ELSE 'missing_comparable_predecessor' END transformation
          FROM ytd
        ) , with_cash AS (
          SELECT *, lag(CASE WHEN account_code='6.05.02' THEN value_normalized END) OVER (
             PARTITION BY company_id,statement_type,account_code,consolidated,currency,scale,fiscal_start ORDER BY reference_date) previous_cash_end
          FROM calculated
        ), cash_open AS (
          SELECT company_id,reference_date,statement_type,consolidated,currency,scale,previous_cash_end
          FROM with_cash WHERE account_code='6.05.02'
        ), final_values AS (SELECT c.*, cash_open.previous_cash_end, CASE WHEN c.statement_type LIKE 'DFC%' AND c.account_code='6.05.01'
               THEN CASE WHEN c.direct_quarter IS NOT NULL THEN c.direct_quarter
                    WHEN date_diff('day',try_cast(c.prev_end AS DATE),try_cast(c.end_date AS DATE)) BETWEEN 75 AND 105 THEN cash_open.previous_cash_end END
               ELSE c.value_quarter END AS selected_value,
            CASE WHEN (transformation='ytd_difference' OR (account_code='6.05.01' AND direct_quarter IS NULL)) AND (filing_date IS NULL OR prev_filing_date IS NULL) THEN NULL
                 WHEN transformation='ytd_difference' OR (account_code='6.05.01' AND direct_quarter IS NULL) THEN greatest(filing_date,prev_filing_date)
                 ELSE filing_date END availability_date
          FROM calculated c LEFT JOIN cash_open USING(company_id,reference_date,statement_type,consolidated,currency,scale)
          ), checked AS (
            SELECT *, CASE WHEN transformation='ytd_difference' THEN check_accounting_basis(
              company_id,statement_type,account_code,consolidated,currency,scale,
              cast(reference_date AS VARCHAR),cast(prev_end AS VARCHAR),cast(filing_version AS BIGINT),
              cast(prev_version AS BIGINT),cast(availability_date AS VARCHAR),cast(fiscal_start AS VARCHAR),coalesce(equity_column,'')) END accounting_basis_evidence
            FROM final_values
          ), guarded AS (
            SELECT * REPLACE(
              CASE WHEN json_array_length(json_extract(accounting_basis_evidence,'$.reasons'))>0 THEN NULL ELSE selected_value END AS selected_value,
              CASE WHEN json_array_length(json_extract(accounting_basis_evidence,'$.reasons'))>0 THEN json_extract_string(accounting_basis_evidence,'$.reasons[0]') ELSE transformation END AS transformation)
            FROM checked
          ) SELECT * REPLACE(selected_value AS value_quarter)
            FROM guarded ORDER BY company_id,reference_date,statement_type,account_code
        """
        )
