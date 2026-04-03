"""CLI for food desert temporal analysis."""
import click
import json
import os
import sys


@click.group()
def cli():
    """Temporal food desert analysis framework."""
    pass


@cli.command()
@click.option("--data-dir", default=".", help="Directory containing SNAP and FARA CSV files")
@click.option("--from-year", default=2005, help="Start year for analysis")
@click.option("--to-year", default=2022, help="End year for analysis")
@click.option("--expanded", is_flag=True, help="Include small grocery stores and farmers markets")
@click.option("--output", "-o", default=None, help="Output JSON file path")
def analyze(data_dir, from_year, to_year, expanded, output):
    """Run full temporal food desert analysis."""
    from grocertrak.engine import FoodDesertEngine, GROCERY_TYPES, EXPANDED_TYPES

    engine = FoodDesertEngine(data_dir)
    types = EXPANDED_TYPES if expanded else GROCERY_TYPES

    click.echo("Loading data...")
    stats = engine.load(store_types=types)
    click.echo(f"  {stats['total_records']:,} SNAP records, {stats['grocery_records']:,} grocery stores")

    click.echo(f"Running analysis ({from_year}-{to_year})...")
    report = engine.full_report(from_year, to_year)

    # Print summary
    click.echo()
    click.echo("=== Summary ===")
    t = report["transitions"]
    click.echo(f"  Tracts that became food deserts:  {t['became_desert']:,}")
    click.echo(f"  Tracts that gained stores:        {t['gained_stores']:,}")
    click.echo(f"  Tracts that lost some stores:     {t['lost_some']:,}")
    click.echo(f"  Tracts that gained more stores:   {t['gained_more']:,}")

    if "definitions" in report:
        d = report["definitions"]
        click.echo()
        click.echo("=== Definition comparison (FARA 2019) ===")
        click.echo(f"  Low-income + >0.5 mi:  {d['half_mile']:,} tracts")
        click.echo(f"  Low-income + >1 mi:    {d['one_mile']:,} tracts")
        click.echo(f"  Low-income + >10 mi:   {d['ten_mile']:,} tracts")

    if "income_analysis" in report:
        click.echo()
        click.echo("=== Income disparity ===")
        for row in report["income_analysis"]:
            click.echo(
                f"  {row['level']:>18}: avg change {row['avg_change']:+.2f} stores, "
                f"{row['became_desert']:,} became deserts"
            )

    out_path = output or os.path.join(data_dir, "report.json")
    with open(out_path, "w") as f:
        json.dump(report, f, indent=2)
    click.echo(f"\nFull report saved to {out_path}")


@cli.command()
@click.option("--data-dir", default=".", help="Directory containing SNAP and FARA CSV files")
@click.option("--state", required=True, help="Two-letter state code")
@click.option("--from-year", default=2005)
@click.option("--to-year", default=2022)
def state(data_dir, state, from_year, to_year):
    """Analyze grocery store trends for a specific state."""
    from grocertrak.engine import FoodDesertEngine

    engine = FoodDesertEngine(data_dir)
    engine.load()
    results = engine.city_analysis(state.upper(), from_year, to_year)

    click.echo(f"Grocery stores in {state.upper()} ({from_year}-{to_year}):")
    prev = None
    for year, count in results:
        change = f"  ({count - prev:+,})" if prev else ""
        click.echo(f"  {year}: {count:,}{change}")
        prev = count


@cli.command()
@click.option("--data-dir", default=".", help="Directory containing data and report.json")
@click.option("--port", default=8765, help="Port for web dashboard")
def ui(data_dir, port):
    """Launch the web dashboard."""
    try:
        import uvicorn
    except ImportError:
        click.echo("Install UI dependencies: uv pip install grocertrak[ui]")
        sys.exit(1)

    os.environ["GROCERTRAK_DATA_DIR"] = data_dir
    click.echo(f"Starting dashboard at http://localhost:{port}")

    import webbrowser
    webbrowser.open(f"http://localhost:{port}")
    uvicorn.run("grocertrak.web.app:app", host="0.0.0.0", port=port)


if __name__ == "__main__":
    cli()
