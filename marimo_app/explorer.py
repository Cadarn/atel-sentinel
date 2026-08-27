import marimo

__generated_with = "0.24.0"
app = marimo.App(width="full", app_title="ATel-Sentinel Scientific Explorer")


@app.cell
def __():
    import sys
    from pathlib import Path

    # Ensure repository root is on sys.path
    root_dir = Path(__file__).resolve().parent.parent
    if str(root_dir) not in sys.path:
        sys.path.insert(0, str(root_dir))

    import marimo as mo
    import duckdb
    import pandas as pd
    import plotly.express as px
    import plotly.graph_objects as go
    from atel_sentinel.config import settings
    from atel_sentinel.storage.duckdb_store import duckdb_store
    from atel_sentinel.storage.graph_store import graph_builder
    from atel_sentinel.tools.astro_coords import angular_separation_arcmin

    return angular_separation_arcmin, duckdb, duckdb_store, go, graph_builder, mo, pd, px, settings


@app.cell
def __(mo):
    mo.md(
        r"""
        # 🌌 ATel-Sentinel: Scientific Transient Explorer & Knowledge Graph
        ### Autonomous Astronomy Agent Platform | *All Things Agentic Hackathon*
        ---
        """
    )
    return


@app.cell
def __(duckdb, settings):
    # Connect to DuckDB in read-only mode to allow concurrent background ingestion
    conn = duckdb.connect(str(settings.DUCKDB_PATH), read_only=True)
    df_atels = conn.execute("SELECT telegram_number, title, published_at, model_used FROM atels ORDER BY telegram_number DESC").df()
    df_sources = conn.execute("SELECT source_id, telegram_number, primary_name, canonical_id, source_type, ra_deg, dec_deg, healpix_idx FROM sources").df()
    df_obs = conn.execute("SELECT telegram_number, event_type, facility, regime FROM observations").df()
    return conn, df_atels, df_obs, df_sources


@app.cell
def __(df_atels, df_obs, df_sources, mo):
    # KPI Metrics Banner
    total_atels = len(df_atels)
    total_sources = len(df_sources['canonical_id'].unique()) if not df_sources.empty else 0
    total_facilities = len(df_obs['facility'].unique()) if not df_obs.empty else 0

    mo.hstack([
        mo.stat(value=str(total_atels), label="Indexed Telegrams", caption="Real-time ATel archive"),
        mo.stat(value=str(total_sources), label="Canonical Transients", caption="Resolved via SIMBAD/TNS"),
        mo.stat(value=str(total_facilities), label="Observing Facilities", caption="Ground & Space missions")
    ], justify="space-around")
    return total_atels, total_facilities, total_sources


@app.cell
def __(df_sources, mo, px):
    mo.md("## 🔭 All-Sky Transient Spatial Distribution (Mollweide Projection)")
    if not df_sources.empty and df_sources['ra_deg'].notnull().any():
        df_geo = df_sources[df_sources['ra_deg'].notnull()].copy()
        # Convert RA [0, 360] -> [-180, 180] for standard geo projection
        df_geo['lon'] = df_geo['ra_deg'].apply(lambda x: x - 360 if x > 180 else x)
        df_geo['lat'] = df_geo['dec_deg']

        fig_sky = px.scatter_geo(
            df_geo,
            lon='lon',
            lat='lat',
            color='source_type',
            hover_name='primary_name',
            hover_data=['canonical_id', 'telegram_number'],
            projection='mollweide',
            title='Celestial Distribution of Extracted Transients (ICRS Coordinates)'
        )
        fig_sky.update_layout(template='plotly_dark', margin=dict(l=0, r=0, t=40, b=0))
        mo.ui.plotly(fig_sky)
    else:
        mo.md("_No spatial coordinates available in current view._")
    return df_geo, fig_sky


@app.cell
def __(df_atels, df_sources, mo):
    mo.md("## 📑 Indexed Astronomical Telegrams & Entity Records")
    tab1 = mo.ui.table(df_atels, pagination=True, label="Telegrams")
    tab2 = mo.ui.table(df_sources, pagination=True, label="Sources & Aliases")
    mo.tabs({"Telegrams": tab1, "Sources & Multi-Catalog Aliases": tab2})
    return tab1, tab2


@app.cell
def __(duckdb_store, mo):
    mo.md("## 🎯 Interactive Sky Cone Search")
    ra_input = mo.ui.number(value=210.91, label="Center RA (deg)")
    dec_input = mo.ui.number(value=54.31, label="Center Dec (deg)")
    radius_input = mo.ui.slider(start=5, stop=120, step=5, value=30, label="Search Radius (arcmin)")

    mo.hstack([ra_input, dec_input, radius_input])
    return dec_input, ra_input, radius_input


@app.cell
def __(dec_input, duckdb_store, mo, pd, ra_input, radius_input):
    cone_results = duckdb_store.query_cone_search(
        center_ra_deg=ra_input.value,
        center_dec_deg=dec_input.value,
        radius_arcmin=float(radius_input.value)
    )
    if cone_results:
        mo.md(f"### Found {len(cone_results)} matches within {radius_input.value} arcmin:")
        mo.ui.table(pd.DataFrame(cone_results))
    else:
        mo.md(f"_No sources found within {radius_input.value} arcmin of (RA={ra_input.value}°, Dec={dec_input.value}°)._")
    return (cone_results,)


if __name__ == "__main__":
    app.run()
