"""Cotações da geração local: candlestick com médias móveis e volume, resumo do período e histórico (COTAHIST da B3)."""

import streamlit as st
from marketdata.analytics.price_adjustments import BASES

from marketdata.services.market_service import MarketService
from ui.components import kpi
from ui.components.charts import render_candlestick_chart
from ui.components.export_widget import render_export_buttons
from ui.utils.formatting import (
    format_brazilian_number,
    format_currency,
    format_percent,
)
from ui.utils.session import (
    get_selected_ticker,
    init_session_state,
    set_selected_ticker,
)


def render_prices_page() -> None:
    """Render historical price quotations and technical charts."""
    init_session_state()

    st.title("Cotações")
    st.caption("Séries oficiais diárias de ações negociadas na B3 (COTAHIST, lote padrão) da geração local.")

    market_svc = MarketService()
    available_tickers = market_svc.get_available_tickers_with_prices()

    if not available_tickers:
        st.warning(
            "Nenhum dado de cotação encontrado em 'prices_daily'. Execute 'python -m marketdata update'."
        )
        return

    current_tk = get_selected_ticker()
    default_idx = (
        available_tickers.index(current_tk) if current_tk in available_tickers else 0
    )

    interval_options = {"daily": "Diária", "weekly": "Semanal", "monthly": "Mensal"}
    with st.container(border=True):
        col1, col2, col3 = st.columns([2, 2, 2], vertical_alignment="bottom")
        with col1:
            selected_ticker = st.selectbox(
                "Ativo (B3)",
                options=available_tickers,
                index=default_idx,
                key="prices_ticker_choice",
            )
            if selected_ticker != current_tk:
                set_selected_ticker(selected_ticker)
        with col2:
            interval = st.segmented_control(
                "Frequência",
                options=list(interval_options.keys()),
                format_func=lambda k: interval_options[k],
                default="daily",
                required=True,
                key="prices_interval_choice",
            )
        with col3:
            with st.container(horizontal=True):
                show_sma = st.checkbox("Médias móveis", value=True)
                show_vol = st.checkbox("Volume", value=True)
        price_basis = st.selectbox("Tratamento dos preços", list(BASES), format_func=BASES.get)
        if price_basis != "raw_unadjusted":
            st.warning("Ajuste pelos eventos cadastrados até a última cotação disponível. Cobertura parcial, sem certificação de backtesting. Dividendos e JCP considerados brutos, sem reinvestimento.")
        else:
            st.caption("Preços originais B3, sem ajuste por eventos. Médias móveis usam barras completas da frequência escolhida.")

    price_data = market_svc.get_price_series(
        ticker=selected_ticker,
        interval=interval,
        price_basis=price_basis,
    )

    if price_data.get("is_empty"):
        st.warning(price_data.get("reason", f"Sem cotações disponíveis para {selected_ticker}."))
        return

    summary = price_data.get("summary", {})
    df = price_data.get("df")

    d_chg = summary.get("daily_change")
    kpi.metric_row([
        dict(label="Último fechamento", value=format_currency(summary.get("last_close"), decimals=2), help=f"Data: {summary.get('last_date')}"),
        dict(label=f"Oscilação ({interval_options[interval].lower()})", value=format_percent(summary.get("daily_change_pct"), decimals=2),
             delta=format_currency(d_chg, decimals=2) if d_chg is not None else None, help="Contra a barra anterior"),
        dict(label="Retorno no período", value=format_percent(summary.get("period_return_pct"), decimals=2),
             help=f"{summary.get('count_bars')} barras"),
        dict(label="Faixa (R$)", value=f"{format_brazilian_number(summary.get('min_price'), decimals=2)}–{format_brazilian_number(summary.get('max_price'), decimals=2)}",
             help="Mínima e máxima do período"),
        dict(label="Volume médio", value=f"R$ {format_brazilian_number(summary.get('avg_volume', 0) / 1_000_000.0, decimals=1)} mi",
             help="Giro financeiro médio por barra"),
    ])

    render_candlestick_chart(
        df=df,
        ticker=selected_ticker,
        show_volume=show_vol,
        show_sma=show_sma,
    )

    st.subheader(f"Histórico de {selected_ticker}")
    columns = {"date": "Data", "open": "Abertura (R$)", "high": "Máxima (R$)", "low": "Mínima (R$)", "close_raw": "Fechamento (R$)",
               "volume": "Volume (R$)", "trades_count": "Negócios"}
    shown = df.sort_values(by="date", ascending=False)[[c for c in columns if c in df.columns]]
    config = {c: st.column_config.NumberColumn(label, format="localized") for c, label in columns.items() if c in shown.columns}
    config["date"] = st.column_config.DateColumn("Data", format="DD/MM/YYYY")
    st.dataframe(shown, hide_index=True, height=350, column_config=config, alt=f"Histórico de cotações de {selected_ticker}")

    render_export_buttons(
        df=price_data.get("export_df", df),
        filename_prefix=f"cotacoes_{selected_ticker}",
        label="Histórico de cotações completo:",
    )


render_prices_page()
