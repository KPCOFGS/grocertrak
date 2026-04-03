"""FastAPI web dashboard for food desert temporal analysis."""
import os
import json
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse

app = FastAPI(title="Food Desert Temporal Analysis")

_engine = None
_report = None


def get_engine():
    global _engine
    if _engine is None:
        from grocertrak.engine import FoodDesertEngine
        data_dir = os.environ.get("GROCERTRAK_DATA_DIR", ".")
        _engine = FoodDesertEngine(data_dir)
        _engine.load()
    return _engine


def get_report():
    global _report
    if _report is None:
        data_dir = os.environ.get("GROCERTRAK_DATA_DIR", ".")
        report_path = Path(data_dir) / "report.json"
        if report_path.exists():
            with open(report_path) as f:
                _report = json.load(f)
        else:
            _report = get_engine().full_report()
    return _report


@app.get("/", response_class=HTMLResponse)
def dashboard():
    html_path = Path(__file__).parent / "index.html"
    return html_path.read_text()


@app.get("/api/report")
def api_report():
    return get_report()


@app.get("/api/state/{state_code}")
def api_state(state_code: str, from_year: int = 2005, to_year: int = 2022):
    engine = get_engine()
    data = engine.city_analysis(state_code.upper(), from_year, to_year)
    return [{"year": y, "stores": c} for y, c in data]


@app.get("/api/definitions")
def api_definitions():
    engine = get_engine()
    defs = engine.definition_comparison()
    return {
        "half_mile": defs[0], "one_mile": defs[1],
        "ten_mile": defs[2], "twenty_mile": defs[3],
        "vehicle": defs[4], "total_tracts": defs[5],
    }
