"""Custom CSS styling and visual theming for the MarketData terminal."""

import streamlit as st


def apply_custom_styles() -> None:
    """Inject modern CSS for cards, tables, badges, and layout spacing."""
    st.markdown(
        """
        <style>
        /* Main Container Spacing */
        .block-container {
            padding-top: 1.8rem;
            padding-bottom: 2.5rem;
            padding-left: 2.5rem;
            padding-right: 2.5rem;
        }

        /* Metric Cards */
        .metric-card {
            background-color: var(--secondary-background-color, #1e222d);
            border: 1px solid rgba(128, 128, 128, 0.18);
            border-radius: 8px;
            padding: 16px 20px;
            margin-bottom: 12px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.05);
        }
        .metric-card-title {
            font-size: 0.82rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: #8892b0;
            margin-bottom: 6px;
        }
        .metric-card-value {
            font-size: 1.65rem;
            font-weight: 700;
            color: var(--text-color, #ffffff);
            line-height: 1.2;
        }
        .metric-card-subtitle {
            font-size: 0.8rem;
            margin-top: 6px;
        }
        .delta-positive {
            color: #10b981;
            font-weight: 600;
        }
        .delta-negative {
            color: #ef4444;
            font-weight: 600;
        }
        .delta-neutral {
            color: #94a3b8;
        }

        /* Badges */
        .status-badge {
            display: inline-block;
            padding: 3px 9px;
            border-radius: 4px;
            font-size: 0.75rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }
        .badge-active {
            background-color: rgba(16, 185, 129, 0.15);
            color: #10b981;
            border: 1px solid rgba(16, 185, 129, 0.3);
        }
        .badge-inactive {
            background-color: rgba(239, 68, 68, 0.15);
            color: #ef4444;
            border: 1px solid rgba(239, 68, 68, 0.3);
        }
        .badge-info {
            background-color: rgba(59, 130, 246, 0.15);
            color: #3b82f6;
            border: 1px solid rgba(59, 130, 246, 0.3);
        }

        /* Header block */
        .company-header-box {
            background-color: var(--secondary-background-color, #1e222d);
            border: 1px solid rgba(128, 128, 128, 0.2);
            border-radius: 8px;
            padding: 18px 24px;
            margin-bottom: 20px;
        }

        /* Section dividers */
        .section-header {
            font-size: 1.15rem;
            font-weight: 700;
            margin-top: 20px;
            margin-bottom: 12px;
            border-bottom: 1px solid rgba(128, 128, 128, 0.18);
            padding-bottom: 6px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
