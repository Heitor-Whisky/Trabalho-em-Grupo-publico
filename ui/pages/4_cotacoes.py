"""Price Quotations Page: Candlestick charts, moving averages, volume, and OHLCV history."""

import datetime
import streamlit as st
from marketdata.analytics.price_adjustments import BASES

from marketdata.services.market_service import MarketService
from ui.components.charts import render_candlestick_chart
from ui.components.export_widget import render_export_buttons
from ui.components.metric_card import render_metric_card
from ui.styles import apply_custom_styles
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
    apply_custom_styles()

    st.title("📈 Cotações Históricas — B3")
    st.caption(
        "Séries oficiais diárias de ações negociadas na B3 (COTAHIST lote padrão)."
    )

    price_basis = st.selectbox("Tratamento dos preços", list(BASES), format_func=BASES.get)
    if price_basis != "raw_unadjusted":
        st.warning("Ajuste pelos eventos cadastrados até a última cotação disponível. Cobertura parcial, sem certificação de backtesting. Dividendos e JCP considerados brutos, sem reinvestimento.")
    else:
        st.caption("Preços originais B3, sem ajuste por eventos. Médias móveis usam barras completas da frequência escolhida.")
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

    # Controls Row
    col1, col2, col3 = st.columns([2, 2, 2])

    with col1:
        selected_ticker = st.selectbox(
            "Selecione o Ativo (B3):",
            options=available_tickers,
            index=default_idx,
            key="prices_ticker_choice",
        )
        if selected_ticker != current_tk:
            set_selected_ticker(selected_ticker)

    with col2:
        interval_options = {"daily": "Diário", "weekly": "Semanal", "monthly": "Mensal"}
        interval = st.selectbox(
            "Periodicidade:",
            options=list(interval_options.keys()),
            format_func=lambda k: interval_options[k],
            index=0,
            key="prices_interval_choice",
        )

    with col3:
        st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
        col_sma, col_vol = st.columns(2)
        with col_sma:
            show_sma = st.checkbox("Médias Móveis", value=True)
        with col_vol:
            show_vol = st.checkbox("Volume", value=True)

    # Fetch Data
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

    # Headline Quote Summary Cards
    col_m1, col_m2, col_m3, col_m4, col_m5 = st.columns(5)
    with col_m1:
        render_metric_card(
            title="Último Fechamento",
            value=format_currency(summary.get("last_close"), decimals=2),
            subtitle=f"Data: {summary.get('last_date')}",
        )
    with col_m2:
        d_chg = summary.get("daily_change")
        d_chg_pct = summary.get("daily_change_pct")
        render_metric_card(
            title=f"Oscilação {interval_options[interval]}",
            value=format_percent(d_chg_pct, decimals=2),
            delta=format_currency(d_chg, decimals=2) if d_chg is not None else None,
            delta_positive=(d_chg >= 0) if d_chg is not None else None,
            subtitle="vs. barra anterior",
        )
    with col_m3:
        p_ret = summary.get("period_return_pct")
        render_metric_card(
            title="Retorno no Período",
            value=format_percent(p_ret, decimals=2),
            delta_positive=(p_ret >= 0) if p_ret is not None else None,
            subtitle=f"{summary.get('count_bars')} barras",
        )
    with col_m4:
        render_metric_card(
            title="Faixa de Preço",
            value=f"{format_currency(summary.get('min_price'), decimals=2)} - {format_currency(summary.get('max_price'), decimals=2)}",
            subtitle="Mínima - Máxima",
        )
    with col_m5:
        avg_v = summary.get("avg_volume", 0) / 1_000_000.0
        render_metric_card(
            title="Volume médio por barra",
            value=f"R$ {format_brazilian_number(avg_v, decimals=1)} mi",
            subtitle="Giro Financeiro",
        )

    st.markdown("---")

    # Candlestick Chart
    render_candlestick_chart(
        df=df,
        ticker=selected_ticker,
        show_volume=show_vol,
        show_sma=show_sma,
    )

    st.markdown("---")

    # Table of Historical Quotes
    st.subheader(f"📋 Histórico Detalhado — {selected_ticker}")

    # Prepare formatted display table
    display_df = df.copy().sort_values(by="date", ascending=False)
    display_df["Data"] = display_df["date"].dt.strftime("%d/%m/%Y")
    display_df["Abertura (R$)"] = display_df["open"].apply(
        lambda v: format_brazilian_number(v, decimals=2)
    )
    display_df["Máxima (R$)"] = display_df["high"].apply(
        lambda v: format_brazilian_number(v, decimals=2)
    )
    display_df["Mínima (R$)"] = display_df["low"].apply(
        lambda v: format_brazilian_number(v, decimals=2)
    )
    display_df["Fechamento (R$)"] = display_df["close_raw"].apply(
        lambda v: format_brazilian_number(v, decimals=2)
    )
    display_df["Volume (R$)"] = display_df["volume"].apply(
        lambda v: format_brazilian_number(v, decimals=0)
    )
    if "trades_count" in display_df.columns:
        display_df["Negócios"] = display_df["trades_count"].apply(
            lambda v: format_brazilian_number(v, decimals=0)
        )

    cols_to_show = [
        "Data",
        "Abertura (R$)",
        "Máxima (R$)",
        "Mínima (R$)",
        "Fechamento (R$)",
        "Volume (R$)",
    ]
    if "trades_count" in display_df.columns:
        cols_to_show.append("Negócios")

    st.dataframe(
        display_df[cols_to_show],
        use_container_width=True,
        hide_index=True,
        height=350,
    )

    render_export_buttons(
        df=price_data.get("export_df", df),
        filename_prefix=f"cotacoes_{selected_ticker}",
        label="Exportar histórico de cotações:",
    )


render_prices_page()
