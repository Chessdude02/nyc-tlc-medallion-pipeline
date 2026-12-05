"""Build src/dashboards/nyc_taxi_monitoring.lvdash.json from the SQL files in src/dashboards/sql (D-47).

The dashboard JSON format is copied from Databricks' bundle example
(databricks/bundle-examples, knowledge_base/dashboard_nyc_taxi). Edit the SQL files, then run:
    python scripts/build_dashboard.py          (write)
    python scripts/build_dashboard.py --check  (CI: fail if the JSON is out of date)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SQL = ROOT / "src" / "dashboards" / "sql"
OUT = ROOT / "src" / "dashboards" / "nyc_taxi_monitoring.lvdash.json"


def sql(name: str) -> str:
    lines = [
        ln for ln in (SQL / f"{name}.sql").read_text(encoding="utf-8").splitlines() if not ln.startswith("--")
    ]
    return "\n".join(lines).strip()


# dataset id -> (display name, query)
DATASETS = {
    "champion_history": ("Champion decisions", sql("champion_history")),
    "eval_all": (
        "WAPE by month, all zones",
        "SELECT *, to_date(concat(month, '-01')) AS month_start "
        f"FROM ({sql('eval_by_month')}) WHERE bucket = 'all'",
    ),
    "eval_by_month": ("WAPE by month and bucket", sql("eval_by_month")),
    "demand_by_tier": ("Demand index by tier", sql("demand_by_tier")),
    "forecast_daily_long": (
        "Forecast vs actual by day",
        f"WITH d AS ({sql('forecast_vs_actual_daily')}) "
        "SELECT day, 'forecast' AS series, predicted_trips AS trips FROM d "
        "UNION ALL SELECT day, 'actual' AS series, actual_trips AS trips FROM d",
    ),
    "forecast_weeks": ("Forecast weeks", sql("forecast_weeks")),
    "quality_by_month": ("Quarantine rate by month", sql("quality_by_month")),
}


def column(field: str, kind: str, order: int) -> dict:
    """Table column spec, same keys as the Databricks example."""
    numeric = kind in ("integer", "float")
    col = {
        "alignContent": "right" if numeric else "left",
        "allowHTML": False,
        "allowSearch": False,
        "booleanValues": ["false", "true"],
        "displayAs": "number" if numeric else "string",
        "displayName": field,
        "fieldName": field,
        "highlightLinks": False,
        "imageHeight": "",
        "imageTitleTemplate": "{{ @ }}",
        "imageUrlTemplate": "{{ @ }}",
        "imageWidth": "",
        "linkOpenInNewTab": True,
        "linkTextTemplate": "{{ @ }}",
        "linkTitleTemplate": "{{ @ }}",
        "linkUrlTemplate": "{{ @ }}",
        "order": 100000 + order,
        "preserveWhitespace": False,
        "title": field,
        "type": kind,
        "useMonospaceFont": False,
        "visible": True,
    }
    if kind == "float":
        col["numberFormat"] = "0.0000"
    elif kind == "integer":
        col["numberFormat"] = "0"
    return col


def query(dataset: str, fields: list[str]) -> list[dict]:
    return [
        {
            "name": "main_query",
            "query": {
                "datasetName": dataset,
                "disaggregated": True,
                "fields": [{"expression": f"`{f}`", "name": f} for f in fields],
            },
        }
    ]


def table(name: str, title: str, dataset: str, cols: list[tuple[str, str]], pos: dict) -> dict:
    return {
        "position": pos,
        "widget": {
            "name": name,
            "queries": query(dataset, [c for c, _ in cols]),
            "spec": {
                "allowHTMLByDefault": False,
                "condensed": True,
                "encodings": {"columns": [column(c, k, i) for i, (c, k) in enumerate(cols)]},
                "frame": {"showTitle": True, "title": title},
                # These four keys are in Databricks' example; without them every table showed
                # "Invalid widget definition is imported" (first deploy, 2026-12-02).
                "invisibleColumns": [],
                "itemsPerPage": 25,
                "paginationSize": "default",
                "withRowNumber": False,
                "version": 1,
                "widgetType": "table",
            },
        },
    }


def chart(kind: str, name: str, title: str, dataset: str, x: tuple, y: tuple, color: str, pos: dict) -> dict:
    """x/y = (field, axis title, scale type)."""
    return {
        "position": pos,
        "widget": {
            "name": name,
            "queries": query(dataset, [x[0], y[0], color]),
            "spec": {
                "encodings": {
                    "x": {
                        "axis": {"title": x[1]},
                        "displayName": x[1],
                        "fieldName": x[0],
                        "scale": {"type": x[2]},
                    },
                    "y": {
                        "axis": {"title": y[1]},
                        "displayName": y[1],
                        "fieldName": y[0],
                        "scale": {"type": y[2]},
                    },
                    "color": {"displayName": color, "fieldName": color, "scale": {"type": "categorical"}},
                },
                "frame": {"showTitle": True, "title": title},
                "version": 3,
                "widgetType": kind,
            },
        },
    }


def text(name: str, markdown: str, pos: dict) -> dict:
    return {"position": pos, "widget": {"name": name, "textbox_spec": markdown}}


def pos(x: int, y: int, w: int, h: int) -> dict:
    return {"height": h, "width": w, "x": x, "y": y}


INTRO = (
    "# NYC taxi demand: model monitoring\n"
    "WAPE = sum of absolute errors / sum of actual trips (lower is better). "
    "Buckets: busy = top 20% of zones by volume, mid = next 30%, quiet = rest. "
    "**Note:** the June 2026 run recorded champion v7 under the old gate; under D-46 "
    "the champion was corrected to v6 on 2026-12-02. Quiet- and mid-zone demand dropped sharply in June 2026 "
    "(see the tier chart); the cause is not known from the data."
)


def build() -> dict:
    layout = [
        text("intro", INTRO, pos(0, 0, 6, 2)),
        table(
            "t_champion",
            "Champion decisions by replayed month (WAPE, all zones)",
            "champion_history",
            [
                ("month", "string"),
                ("champion_version_at_run", "string"),
                ("lightgbm_wape", "float"),
                ("historical_mean_wape", "float"),
                ("deployed_champion_wape", "float"),
                ("seasonal_naive_wape", "float"),
            ],
            pos(0, 2, 6, 4),
        ),
        chart(
            "line",
            "c_eval",
            "WAPE by month, all zones (lower is better)",
            "eval_all",
            ("month_start", "Month", "temporal"),
            ("wape", "WAPE", "quantitative"),
            "model",
            pos(0, 6, 3, 6),
        ),
        chart(
            "line",
            "c_tiers",
            "Monthly trips by zone tier (first month = 100)",
            "demand_by_tier",
            ("month_start", "Month", "temporal"),
            ("index_first_month_100", "Index", "quantitative"),
            "tier",
            pos(3, 6, 3, 6),
        ),
        chart(
            "scatter",
            "c_daily",
            "Forward forecast vs actual trips per day (only forecast weeks with actuals)",
            "forecast_daily_long",
            ("day", "Day", "temporal"),
            ("trips", "Trips", "quantitative"),
            "series",
            pos(0, 12, 6, 6),
        ),
        table(
            "t_weeks",
            "Forecast weeks",
            "forecast_weeks",
            [
                ("forecast_week", "string"),
                ("model_version", "string"),
                ("model_type", "string"),
                ("predicted_trips", "integer"),
                ("actual_trips", "integer"),
                ("wape", "float"),
                ("bias", "float"),
                ("status", "string"),
            ],
            pos(0, 18, 6, 4),
        ),
        table(
            "t_quality",
            "Rows quarantined by source month",
            "quality_by_month",
            [
                ("month", "string"),
                ("silver_rows", "integer"),
                ("quarantined_rows", "integer"),
                ("quarantined_pct", "float"),
            ],
            pos(0, 22, 3, 6),
        ),
        table(
            "t_eval",
            "WAPE / MAE / RMSE by month, model and bucket",
            "eval_by_month",
            [
                ("month", "string"),
                ("model", "string"),
                ("bucket", "string"),
                ("wape", "float"),
                ("mae", "float"),
                ("rmse", "float"),
            ],
            pos(3, 22, 3, 6),
        ),
    ]
    return {
        "datasets": [{"displayName": d, "name": k, "query": q} for k, (d, q) in DATASETS.items()],
        "pages": [{"displayName": "Monitoring", "layout": layout, "name": "monitoring"}],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    text_out = json.dumps(build(), indent=2) + "\n"
    if parser.parse_args().check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text_out:
            print(
                f"{OUT.relative_to(ROOT)} is out of date. Run: python scripts/build_dashboard.py",
                file=sys.stderr,
            )
            return 1
        print("dashboard JSON is up to date")
        return 0
    OUT.write_text(text_out, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
