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
    import numpy as np
    import networkx as nx
    import plotly.express as px
    import plotly.graph_objects as go
    from atel_sentinel.config import settings
    from atel_sentinel.storage.duckdb_store import duckdb_store
    from atel_sentinel.storage.graph_store import graph_builder
    from atel_sentinel.storage.lancedb_store import lancedb_store
    from atel_sentinel.storage.memgraph_store import memgraph_store
    from atel_sentinel.tools.astro_coords import angular_separation_arcmin
    from atel_sentinel.agents.trend_agent import trend_engine
    from atel_sentinel.ingest.sample_loader import load_sample_atels

    return (
        angular_separation_arcmin,
        duckdb,
        duckdb_store,
        go,
        graph_builder,
        lancedb_store,
        load_sample_atels,
        memgraph_store,
        mo,
        np,
        nx,
        pd,
        px,
        settings,
        trend_engine,
    )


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
    df_timing = conn.execute("SELECT telegram_number, signal_type, period_seconds, period_ms, period_days, frequency_hz, dispersion_measure_dm FROM timing_signals").df()
    df_meas = conn.execute("SELECT telegram_number, filter_or_band, regime, apparent_magnitude, flux_mcrab, flux_erg_cm2_s FROM measurements").df()
    return conn, df_atels, df_meas, df_obs, df_sources, df_timing


@app.cell
def __(df_atels, df_meas, df_sources, df_timing, graph_builder, mo):
    # KPI Metrics Banner
    total_atels = len(df_atels)
    total_sources = len(df_sources['canonical_id'].unique()) if not df_sources.empty else 0
    total_timing = len(df_timing)
    total_meas = len(df_meas)
    total_nodes = graph_builder.graph.number_of_nodes()
    total_edges = graph_builder.graph.number_of_edges()

    mo.hstack([
        mo.stat(value=str(total_atels), label="Indexed Telegrams", caption="Real-time ATel stream"),
        mo.stat(value=str(total_sources), label="Canonical Transients", caption="Resolved via SIMBAD/TNS"),
        mo.stat(value=str(total_timing), label="Timing & Periodic Signals", caption="Pulsar Spin, Orbits & QPOs"),
        mo.stat(value=str(total_meas), label="Standardized Fluxes", caption="mCrab, V-mag, erg/cm2/s"),
        mo.stat(value=f"{total_nodes} / {total_edges}", label="Knowledge Graph", caption="Entities / Relations")
    ], justify="space-around")
    return total_atels, total_edges, total_meas, total_nodes, total_sources, total_timing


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
            hover_data=['canonical_id', 'telegram_number', 'ra_deg', 'dec_deg'],
            projection='mollweide',
            title='Celestial Distribution of Extracted Transients (ICRS Coordinates)'
        )
        fig_sky.update_layout(template='plotly_dark', margin=dict(l=0, r=0, t=40, b=0))
        mo.ui.plotly(fig_sky)
    else:
        mo.md("_No spatial coordinates available in current view._")
    return df_geo, fig_sky


@app.cell
def __(go, graph_builder, mo, nx):
    mo.md("## 🕸️ Interactive 2D Knowledge Graph (Astrophysical Entities & Cross-Matches)")
    
    G = graph_builder.graph
    if G.number_of_nodes() > 0:
        pos = nx.spring_layout(G, k=0.55, iterations=50, seed=42)

        edge_x, edge_y = [], []
        for u, v in G.edges():
            if u in pos and v in pos:
                x0, y0 = pos[u]
                x1, y1 = pos[v]
                edge_x.extend([x0, x1, None])
                edge_y.extend([y0, y1, None])

        edge_trace = go.Scatter(
            x=edge_x, y=edge_y,
            line=dict(width=1, color="rgba(150, 150, 180, 0.4)"),
            hoverinfo="none",
            mode="lines"
        )

        node_x, node_y, node_color, node_text, node_size = [], [], [], [], []
        color_map = {
            "ATel": "#00E5FF",       # Cyan
            "Source": "#A855F7",     # Purple
            "Facility": "#22C55E",   # Green
            "Topic": "#F59E0B",      # Amber
            "Alias": "#94A3B8",      # Slate Gray
        }

        for node, data in G.nodes(data=True):
            if node in pos:
                x, y = pos[node]
                node_x.append(x)
                node_y.append(y)
                ntype = data.get("node_type", "General")
                node_color.append(color_map.get(ntype, "#64748B"))
                label = data.get("label", node)
                node_text.append(f"<b>{label}</b><br>Type: {ntype}<br>ID: {node}")
                node_size.append(14 if ntype in ["ATel", "Source"] else 9)

        node_trace = go.Scatter(
            x=node_x, y=node_y,
            mode="markers+text",
            hoverinfo="text",
            text=[G.nodes[n].get("label", n) for n in G.nodes() if n in pos],
            textposition="bottom center",
            textfont=dict(size=9, color="rgba(255,255,255,0.7)"),
            marker=dict(
                color=node_color,
                size=node_size,
                line=dict(width=1.5, color="#0A0C10")
            ),
            hovertext=node_text
        )

        fig_graph = go.Figure(
            data=[edge_trace, node_trace],
            layout=go.Layout(
                title="Transient Knowledge Graph: Notices, Sources, Survey Aliases & Telescopes",
                showlegend=False,
                hovermode="closest",
                template="plotly_dark",
                margin=dict(b=20, l=10, r=10, t=40),
                xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                height=520
            )
        )
        mo.ui.plotly(fig_graph)
    else:
        mo.md("_Knowledge graph is empty. Ingest notices to populate._")
    return (G, color_map, edge_trace, edge_x, edge_y, fig_graph, node_color, node_size, node_text, node_trace, node_x, node_y, pos)


@app.cell
def __(df_atels, df_meas, df_sources, df_timing, mo):
    mo.md("## 📑 Standardized Astronomical Tables & Measurements")
    tab1 = mo.ui.table(df_atels, pagination=True, label="Telegrams")
    tab2 = mo.ui.table(df_sources, pagination=True, label="Sources & Aliases")
    tab3 = mo.ui.table(df_timing, pagination=True, label="Timing & Periodic Signals")
    tab4 = mo.ui.table(df_meas, pagination=True, label="Photometry & Fluxes")
    mo.tabs({
        "Telegrams": tab1,
        "Sources & Aliases": tab2,
        "Timing Signals (Spin/Orbital)": tab3,
        "Fluxes & Magnitudes": tab4
    })
    return tab1, tab2, tab3, tab4


@app.cell
def __(duckdb_store, mo):
    mo.md("## ⚡ Multi-Parameter Pulsar & Flux Alert Query")
    mo.md("_Monitor high-energy pulsars and transients detected with spin periods at V <= threshold mag OR flux >= threshold mCrab._")
    v_mag_slider = mo.ui.slider(start=10.0, stop=22.0, step=0.5, value=15.0, label="Max Optical V-mag")
    mcrab_slider = mo.ui.slider(start=10.0, stop=500.0, step=10.0, value=100.0, label="Min X-ray Flux (mCrab)")

    mo.hstack([v_mag_slider, mcrab_slider])
    return mcrab_slider, v_mag_slider


@app.cell
def __(duckdb_store, mcrab_slider, mo, pd, v_mag_slider):
    alert_hits = duckdb_store.query_pulsar_and_flux_alerts(
        require_spin_period=True,
        max_optical_v_mag=float(v_mag_slider.value),
        min_mcrab_flux=float(mcrab_slider.value)
    )
    if alert_hits:
        mo.md(f"### 🎯 Found {len(alert_hits)} Alert Triggers:")
        mo.ui.table(pd.DataFrame(alert_hits))
    else:
        mo.md(f"_No sources matched current threshold: V <= {v_mag_slider.value} mag OR Flux >= {mcrab_slider.value} mCrab._")
    return (alert_hits,)


@app.cell
def __(duckdb_store, mo):
    mo.md("## 🎯 Spatial Sky Cone Search")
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
        mo.md(f"### Found {len(cone_results)} spatial matches within {radius_input.value} arcmin:")
        mo.ui.table(pd.DataFrame(cone_results))
    else:
        mo.md(f"_No sources found within {radius_input.value} arcmin of (RA={ra_input.value}°, Dec={dec_input.value}°)._")
    return (cone_results,)


@app.cell
def __(df_sources, mo):
    mo.md("## 💾 Export Astronomical Transient Catalogs")
    if not df_sources.empty:
        csv_data = df_sources.to_csv(index=False).encode('utf-8')
        json_data = df_sources.to_json(orient='records', indent=2).encode('utf-8')
        mo.hstack([
            mo.download(data=csv_data, filename="transients_catalog.csv", label="📥 Download Sources (CSV)"),
            mo.download(data=json_data, filename="transients_catalog.json", label="📥 Download Sources (JSON)")
        ])
    return csv_data, json_data


@app.cell
def __(lancedb_store, mo, pd):
    mo.md("## ⚡ LanceDB Embedded Vector Semantic Search")
    search_input = mo.ui.text(value="fast evolving blue optical transient", label="Semantic Astronomy Query", full_width=True)
    top_k_slider = mo.ui.slider(start=1, stop=10, step=1, value=5, label="Top Matches")
    mo.vstack([search_input, top_k_slider])
    return search_input, top_k_slider


@app.cell
def __(lancedb_store, mo, pd, search_input, top_k_slider):
    if search_input.value:
        vec_results = lancedb_store.semantic_search(query=search_input.value, limit=int(top_k_slider.value))
        if vec_results:
            mo.md(f"### 🔍 Found {len(vec_results)} Semantic Matches via LanceDB:")
            mo.ui.table(pd.DataFrame(vec_results))
        else:
            mo.md("_No vector matches found. Ingest telegrams to populate the LanceDB index._")
    return (vec_results,)


@app.cell
def __(duckdb, memgraph_store, mo, settings):
    import json
    from atel_sentinel.models.atel import ATelExtractionResult

    mo.md("## 🕸️ Memgraph & Cypher Knowledge Graph")
    try:
        with duckdb.connect(str(settings.DUCKDB_PATH), read_only=True) as conn:
            rows = conn.execute("SELECT raw_json FROM atels WHERE raw_json IS NOT NULL").fetchall()
    except Exception:
        rows = []

    extractions = []
    for (r_json,) in rows:
        try:
            extractions.append(ATelExtractionResult.model_validate(json.loads(r_json)))
        except Exception:
            pass

    cypher_script = memgraph_store.export_cypher_script(extractions)
    cypher_bytes = cypher_script.encode('utf-8')

    mo.vstack([
        mo.md(f"**Generated Cypher graph statements for {len(extractions)} telegrams** (Compatible with Memgraph Lab at `http://localhost:3000`):"),
        mo.download(data=cypher_bytes, filename="knowledge_graph.cypher", label="📥 Download Cypher Graph Script (.cypher)")
    ])
    return cypher_bytes, cypher_script, extractions, rows


if __name__ == "__main__":
    app.run()
