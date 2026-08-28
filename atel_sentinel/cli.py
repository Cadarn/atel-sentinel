"""Typer CLI interface for ATel-Sentinel autonomous astronomy agent."""

import asyncio
import subprocess
import sys
from typing import Optional
import typer
import uvicorn
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn

from atel_sentinel.ingest.sample_loader import load_sample_atels
from atel_sentinel.ingest.rss_poller import poll_recent_telegrams, ingest_live_feed, watch_live_feed
from atel_sentinel.agents.extractor import extract_atel_notice
from atel_sentinel.agents.trend_agent import trend_engine
from atel_sentinel.storage.duckdb_store import duckdb_store
from atel_sentinel.storage.graph_store import graph_builder
from atel_sentinel.storage.lancedb_store import lancedb_store
from atel_sentinel.storage.memgraph_store import memgraph_store

app = typer.Typer(
    name="atel-sentinel",
    help="🌌 ATel-Sentinel: Autonomous Astronomy Agent CLI for Transient Intelligence & Knowledge Graphs",
    add_completion=False
)
console = Console()


@app.command()
def ingest(
    live: bool = typer.Option(False, "--live", "-l", help="Poll live ATel RSS stream instead of sample dataset"),
    limit: int = typer.Option(5, "--limit", "-n", help="Maximum number of telegrams to process")
):
    """Batch ingest and extract structured astronomical metadata from ATel notices."""
    console.print(Panel.fit("[bold cyan]🌌 ATel-Sentinel Ingestion Pipeline[/bold cyan]", border_style="cyan"))
    
    async def _run():
        if live:
            console.print(f"[yellow]📡 Polling live ATel RSS stream (limit={limit})...[/yellow]")
            new_count = await ingest_live_feed(limit=limit, skip_existing=True)
            console.print(f"[bold green]✓ Successfully processed {new_count} live telegrams into DuckDB & Knowledge Graph![/bold green]\n")
        else:
            console.print("[green]📂 Loading benchmark dataset...[/green]")
            telegrams = load_sample_atels()[:limit]

            with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
                task = progress.add_task(f"Processing {len(telegrams)} telegrams...", total=len(telegrams))
                for doc in telegrams:
                    extraction = await extract_atel_notice(doc)
                    duckdb_store.save_extraction(extraction)
                    lancedb_store.index_telegram(doc, extraction)
                    graph_builder.add_extraction(extraction)
                    memgraph_store.sync_extraction(extraction)
                    progress.advance(task)

            console.print(f"[bold green]✓ Successfully processed {len(telegrams)} benchmark telegrams into DuckDB, LanceDB & Knowledge Graph![/bold green]\n")

    asyncio.run(_run())


@app.command()
def watch(
    interval: int = typer.Option(300, "--interval", "-i", help="Poll interval in seconds between checks"),
    limit: int = typer.Option(5, "--limit", "-n", help="Batch size per cycle")
):
    """Start continuous background RSS monitor watching for new Astronomer's Telegram notices."""
    console.print(Panel.fit(f"[bold cyan]📡 Starting Live ATel Feed Watcher (Interval: {interval}s)[/bold cyan]", border_style="cyan"))
    asyncio.run(watch_live_feed(poll_interval_seconds=interval, batch_limit=limit))


@app.command()
def discover(
    threshold: float = typer.Option(0.35, "--threshold", "-t", help="Taxonomic novelty threshold for residual clustering")
):
    """Run the Emerging Topic Discovery (ETD) engine to synthesize novel science concepts."""
    console.print(Panel.fit("[bold magenta]🔬 Emerging Topic Discovery Engine[/bold magenta]", border_style="magenta"))
    
    async def _run():
        telegrams = load_sample_atels()
        trend_engine.novelty_threshold = threshold
        
        with console.status("[bold cyan]Analyzing semantic residuals and clustering novel physics...[/bold cyan]"):
            candidates = await trend_engine.discover_emerging_topics(telegrams)

        if not candidates:
            console.print("[yellow]No emerging topic clusters crossed the novelty threshold in the current sample window.[/yellow]")
            return

        table = Table(title="💡 Discovered Emerging Astrophysics Concepts", border_style="magenta")
        table.add_column("Concept Name", style="bold cyan")
        table.add_column("Acronym", style="bold yellow")
        table.add_column("Novelty", style="green")
        table.add_column("Key Distinctive Signatures", style="white")
        table.add_column("Nearest UAT Parents", style="blue")

        for c in candidates:
            table.add_row(
                c.candidate_name,
                c.acronym or "—",
                f"{c.novelty_score:.3f}",
                ", ".join(c.key_terms),
                ", ".join(c.nearest_uat_parents)
            )
        console.print(table)

    asyncio.run(_run())


@app.command()
def alert(
    require_spin: bool = typer.Option(True, "--require-spin/--all-sources", help="Require detected spin period"),
    max_v_mag: float = typer.Option(15.0, "--max-v-mag", "-v", help="Max optical V-band magnitude threshold"),
    min_mcrab: float = typer.Option(100.0, "--min-mcrab", "-m", help="Min X-ray mCrab flux threshold")
):
    """Evaluate multi-parameter alert rules across indexed transients."""
    console.print(Panel.fit("[bold yellow]⚡ Multi-Parameter Alert Trigger Query[/bold yellow]", border_style="yellow"))
    console.print(f"Criteria: [cyan]Has Spin Period={require_spin}[/cyan] AND ([cyan]V <= {max_v_mag} mag[/cyan] OR [cyan]Flux >= {min_mcrab} mCrab[/cyan])\n")

    hits = duckdb_store.query_pulsar_and_flux_alerts(
        require_spin_period=require_spin,
        max_optical_v_mag=max_v_mag,
        min_mcrab_flux=min_mcrab
    )

    if not hits:
        console.print("[yellow]No sources currently match the specified alert criteria.[/yellow]")
        return

    table = Table(title=f"🎯 Trigger Matches ({len(hits)} alert events)", border_style="yellow")
    table.add_column("ATel #", style="bold cyan")
    table.add_column("Source Name", style="bold green")
    table.add_column("Spin Period", style="magenta")
    table.add_column("Band / Value", style="bold yellow")
    table.add_column("Title", style="white")

    for h in hits:
        timing_str = ", ".join(h.get('timing_signals', [])) or "—"
        meas_str = ", ".join(h.get('measurements', [])) or "—"
        table.add_row(
            f"#{h['telegram_number']}",
            h['primary_name'] or "—",
            timing_str,
            meas_str,
            h['title'][:45] + "..."
        )
    console.print(table)


@app.command()
def cone(
    ra: float = typer.Option(..., "--ra", help="Center Right Ascension in decimal degrees"),
    dec: float = typer.Option(..., "--dec", help="Center Declination in decimal degrees"),
    radius: float = typer.Option(30.0, "--radius", "-r", help="Search radius in arcminutes")
):
    """Perform spatial cone search around target coordinates."""
    console.print(Panel.fit(f"[bold green]🎯 Sky Cone Search @ (RA={ra}°, Dec={dec}°, R={radius}')[/bold green]", border_style="green"))
    matches = duckdb_store.query_cone_search(center_ra_deg=ra, center_dec_deg=dec, radius_arcmin=radius)
    
    if not matches:
        console.print(f"[yellow]No sources found within {radius} arcmin of (RA={ra}°, Dec={dec}°).[/yellow]")
        return

    table = Table(title=f"Matched Celestial Sources ({len(matches)} found)", border_style="green")
    table.add_column("ATel #", style="bold cyan")
    table.add_column("Primary Name", style="bold green")
    table.add_column("Canonical ID", style="cyan")
    table.add_column("Type", style="yellow")
    table.add_column("RA / Dec (deg)", style="white")
    table.add_column("Separation", style="bold magenta")

    for m in matches:
        table.add_row(
            f"#{m['telegram_number']}",
            m['primary_name'],
            m['canonical_id'],
            m['source_type'] or "Transient",
            f"{m['ra_deg']:.4f}, {m['dec_deg']:.4f}",
            f"{m['separation_arcmin']} arcmin"
        )
    console.print(table)


@app.command()
def serve(
    host: str = typer.Option("127.0.0.1", "--host", "-h", help="Host address for FastAPI server"),
    port: int = typer.Option(8000, "--port", "-p", help="Port for FastAPI server")
):
    """Launch the FastAPI REST & WebSocket backend server."""
    console.print(Panel.fit(f"[bold green]🚀 Launching FastAPI Backend on http://{host}:{port}[/bold green]", border_style="green"))
    uvicorn.run("atel_sentinel.api.app:app", host=host, port=port, reload=False)


@app.command()
def web():
    """Launch the Reflex full-stack web application."""
    console.print(Panel.fit("[bold green]🌐 Launching Reflex Full-Stack Web Dashboard...[/bold green]", border_style="green"))
    subprocess.run(["reflex", "run"])


@app.command()
def marimo(
    port: int = typer.Option(2718, "--port", "-p", help="Port for Marimo application")
):
    """Launch the interactive Marimo Scientific Explorer notebook."""
    console.print(Panel.fit(f"[bold cyan]📓 Launching Marimo Scientific Explorer on port {port}...[/bold cyan]", border_style="cyan"))
    subprocess.run(["marimo", "run", "marimo_app/explorer.py", "--port", str(port)])


@app.command()
def search(
    query: str = typer.Argument(..., help="Natural language query for semantic search"),
    limit: int = typer.Option(5, "--limit", "-n", help="Number of results to return")
):
    """Perform dense vector semantic search over indexed ATels via LanceDB."""
    console.print(Panel.fit(f"[bold cyan]🔍 LanceDB Semantic Vector Search: '{query}'[/bold cyan]", border_style="cyan"))
    results = lancedb_store.semantic_search(query=query, limit=limit)
    
    if not results:
        console.print("[yellow]No matching telegrams found in LanceDB. (Try running 'atel-sentinel ingest' first)[/yellow]")
        return

    table = Table(title=f"Matched Telegrams ({len(results)} found)", border_style="cyan")
    table.add_column("ATel #", style="bold cyan")
    table.add_column("Similarity", style="bold green")
    table.add_column("Primary Source", style="yellow")
    table.add_column("Title", style="white")
    table.add_column("Published", style="magenta")

    for r in results:
        table.add_row(
            f"#{r['telegram_number']}",
            f"{r['similarity_score']:.3f}",
            r["primary_source"],
            r["title"][:50] + ("..." if len(r["title"]) > 50 else ""),
            r["published_at"]
        )
    console.print(table)


@app.command()
def cypher(
    query: Optional[str] = typer.Argument(None, help="Cypher query to execute against Memgraph"),
    export: bool = typer.Option(False, "--export", "-e", help="Export standalone Cypher script for Memgraph Lab")
):
    """Query Memgraph or export Cypher knowledge graph script."""
    if export:
        console.print(Panel.fit("[bold magenta]🕸️ Generating Cypher Knowledge Graph Export for Memgraph Lab[/bold magenta]", border_style="magenta"))
        import json
        import duckdb
        from atel_sentinel.config import settings
        from atel_sentinel.models.atel import ATelExtractionResult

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

        script = memgraph_store.export_cypher_script(extractions)
        console.print(f"[bold green]✓ Generated Cypher statements for {len(extractions)} telegrams:[/bold green]\n")
        console.print(script[:1500] + ("\n... [truncated]" if len(script) > 1500 else ""))
        return

    if not query:
        console.print("[yellow]Please provide a Cypher query string or use --export to generate Memgraph script.[/yellow]")
        return

    console.print(Panel.fit(f"[bold cyan]🕸️ Executing Cypher on Memgraph: {query}[/bold cyan]", border_style="cyan"))
    records = memgraph_store.execute_cypher(query)
    if not records:
        console.print("[yellow]No records returned or Memgraph is offline. Run 'docker compose up -d' to start Memgraph.[/yellow]")
        return

    console.print(f"[bold green]Returned {len(records)} records:[/bold green]")
    for rec in records:
        console.print(rec)


if __name__ == "__main__":
    app()
