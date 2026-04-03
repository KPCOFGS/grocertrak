"""
Core analysis engine for temporal food desert tracking.
Uses DuckDB to process USDA SNAP retailer data and FARA classifications.
"""
import duckdb
import os
import json
from pathlib import Path


# Store types that count as "grocery" for food desert analysis
GROCERY_TYPES = [
    "Supermarket",
    "Super Store",
    "Large Grocery Store",
    "Medium Grocery Store",
    "Combination Grocery/Other",
]

# Additional types users can opt into
EXPANDED_TYPES = GROCERY_TYPES + [
    "Small Grocery Store",
    "Farmers' Market",
]


class FoodDesertEngine:
    """Temporal food desert analysis engine backed by DuckDB."""

    def __init__(self, data_dir: str):
        self.data_dir = Path(data_dir)
        self.con = duckdb.connect()
        self._loaded = False

    def load(self, store_types: list[str] | None = None):
        """Load SNAP retailer and FARA data into DuckDB."""
        snap_path = self.data_dir / "hist_snap_retailer_final2022.csv"
        fara_path = self.data_dir / "Food Access Research Atlas.csv"

        if not snap_path.exists():
            raise FileNotFoundError(
                f"SNAP retailer data not found at {snap_path}. "
                "Download from: https://github.com/jshannon75/snap_retailers"
            )

        self.con.execute(f"""
            CREATE OR REPLACE TABLE snap AS
            SELECT * FROM read_csv('{snap_path}',
                                   auto_detect=true, nullstr='NA', sample_size=-1)
        """)

        if fara_path.exists():
            self.con.execute(f"""
                CREATE OR REPLACE TABLE fara AS
                SELECT * FROM read_csv('{fara_path}',
                                       auto_detect=true, sample_size=-1)
            """)
            self._has_fara = True
        else:
            self._has_fara = False

        # Create filtered grocery view
        types = store_types or GROCERY_TYPES
        type_list = ", ".join(f"'{t}'" for t in types)
        self.con.execute(f"""
            CREATE OR REPLACE VIEW grocery AS
            SELECT * FROM snap WHERE store_type IN ({type_list})
        """)

        self._loaded = True
        total = self.con.execute("SELECT COUNT(*) FROM snap").fetchone()[0]
        grocery = self.con.execute("SELECT COUNT(*) FROM grocery").fetchone()[0]
        return {"total_records": total, "grocery_records": grocery}

    def yearly_store_counts(self, start_year: int = 2005, end_year: int = 2022):
        """Count open grocery stores per year nationally."""
        return self.con.execute(f"""
            WITH years AS (SELECT unnest(generate_series({start_year}, {end_year})) as yr)
            SELECT y.yr as year, COUNT(*) as open_stores
            FROM years y
            JOIN grocery s ON s.auth_year <= y.yr
                          AND (s.end_year IS NULL OR s.end_year > y.yr)
            GROUP BY y.yr ORDER BY y.yr
        """).fetchall()

    def openings_closings(self, start_year: int = 2005, end_year: int = 2022):
        """Count store openings and closings per year."""
        return self.con.execute(f"""
            SELECT year,
                   SUM(opened) as opened, SUM(closed) as closed,
                   SUM(opened) - SUM(closed) as net
            FROM (
                SELECT auth_year as year, 1 as opened, 0 as closed FROM grocery
                WHERE auth_year BETWEEN {start_year} AND {end_year}
                UNION ALL
                SELECT end_year as year, 0 as opened, 1 as closed FROM grocery
                WHERE end_year BETWEEN {start_year} AND {end_year}
            ) GROUP BY year ORDER BY year
        """).fetchall()

    def tract_store_counts(self, year: int):
        """Count grocery stores per census tract for a given year."""
        return self.con.execute(f"""
            SELECT tract_fips, COUNT(*) as store_count
            FROM grocery
            WHERE auth_year <= {year}
              AND (end_year IS NULL OR end_year > {year})
              AND tract_fips IS NOT NULL
            GROUP BY tract_fips
        """).fetchall()

    def desert_evolution(self, start_year: int = 2005, end_year: int = 2022):
        """Track how many tracts have zero grocery stores over time."""
        if not self._has_fara:
            raise ValueError("FARA data not loaded. Cannot compute desert evolution.")

        return self.con.execute(f"""
            WITH years AS (SELECT unnest(generate_series({start_year}, {end_year})) as yr),
            tract_stores AS (
                SELECT y.yr as year, s.tract_fips, COUNT(*) as store_count
                FROM years y
                JOIN grocery s ON s.auth_year <= y.yr
                              AND (s.end_year IS NULL OR s.end_year > y.yr)
                              AND s.tract_fips IS NOT NULL
                GROUP BY y.yr, s.tract_fips
            ),
            all_tracts AS (SELECT DISTINCT "CensusTract" as tract_fips FROM fara)
            SELECT y.yr as year,
                   COUNT(DISTINCT a.tract_fips) as total_tracts,
                   COUNT(DISTINCT ts.tract_fips) as with_stores,
                   COUNT(DISTINCT a.tract_fips) - COUNT(DISTINCT ts.tract_fips) as without_stores
            FROM years y
            CROSS JOIN all_tracts a
            LEFT JOIN tract_stores ts ON ts.tract_fips = a.tract_fips AND ts.year = y.yr
            GROUP BY y.yr ORDER BY y.yr
        """).fetchall()

    def transitions(self, year_from: int = 2005, year_to: int = 2022):
        """Classify tracts by how their grocery store count changed."""
        return self.con.execute(f"""
            WITH store_counts AS (
                SELECT tract_fips,
                    COUNT(CASE WHEN auth_year <= {year_from}
                              AND (end_year IS NULL OR end_year > {year_from})
                         THEN 1 END) as stores_from,
                    COUNT(CASE WHEN auth_year <= {year_to}
                              AND (end_year IS NULL OR end_year > {year_to})
                         THEN 1 END) as stores_to
                FROM grocery WHERE tract_fips IS NOT NULL
                GROUP BY tract_fips
            )
            SELECT
                COUNT(CASE WHEN stores_from > 0 AND stores_to = 0 THEN 1 END) as became_desert,
                COUNT(CASE WHEN stores_from = 0 AND stores_to > 0 THEN 1 END) as gained_stores,
                COUNT(CASE WHEN stores_from > 0 AND stores_to > 0
                           AND stores_to < stores_from THEN 1 END) as lost_some,
                COUNT(CASE WHEN stores_from > 0 AND stores_to > 0
                           AND stores_to > stores_from THEN 1 END) as gained_more,
                COUNT(CASE WHEN stores_from > 0 AND stores_to > 0
                           AND stores_to = stores_from THEN 1 END) as stable,
                COUNT(*) as total
            FROM store_counts
        """).fetchone()

    def income_analysis(self, year_from: int = 2005, year_to: int = 2022):
        """Compare store changes between low-income and non-low-income tracts."""
        if not self._has_fara:
            raise ValueError("FARA data not loaded.")

        return self.con.execute(f"""
            WITH store_counts AS (
                SELECT tract_fips,
                    COUNT(CASE WHEN auth_year <= {year_from}
                              AND (end_year IS NULL OR end_year > {year_from})
                         THEN 1 END) as stores_from,
                    COUNT(CASE WHEN auth_year <= {year_to}
                              AND (end_year IS NULL OR end_year > {year_to})
                         THEN 1 END) as stores_to
                FROM grocery WHERE tract_fips IS NOT NULL
                GROUP BY tract_fips
            )
            SELECT
                CASE WHEN f."LowIncomeTracts" = 1 THEN 'Low income'
                     ELSE 'Not low income' END as income_level,
                COUNT(*) as tracts,
                ROUND(AVG(sc.stores_from), 2) as avg_stores_from,
                ROUND(AVG(sc.stores_to), 2) as avg_stores_to,
                ROUND(AVG(sc.stores_to - sc.stores_from), 2) as avg_change,
                COUNT(CASE WHEN sc.stores_from > 0 AND sc.stores_to = 0 THEN 1 END) as became_desert
            FROM store_counts sc
            JOIN fara f ON CAST(sc.tract_fips AS VARCHAR) = CAST(f."CensusTract" AS VARCHAR)
            GROUP BY income_level ORDER BY income_level
        """).fetchall()

    def state_ranking(self, year_from: int = 2005, year_to: int = 2022, limit: int = 10):
        """Rank states by net grocery store loss."""
        return self.con.execute(f"""
            WITH state_counts AS (
                SELECT state,
                    COUNT(CASE WHEN auth_year <= {year_from}
                              AND (end_year IS NULL OR end_year > {year_from})
                         THEN 1 END) as stores_from,
                    COUNT(CASE WHEN auth_year <= {year_to}
                              AND (end_year IS NULL OR end_year > {year_to})
                         THEN 1 END) as stores_to
                FROM grocery GROUP BY state
            )
            SELECT state, stores_from, stores_to,
                   stores_to - stores_from as net_change,
                   ROUND(100.0 * (stores_to - stores_from) / NULLIF(stores_from, 0), 1) as pct
            FROM state_counts WHERE stores_from > 0
            ORDER BY net_change ASC LIMIT {limit}
        """).fetchall()

    def definition_comparison(self):
        """Compare food desert counts under different USDA definitions."""
        if not self._has_fara:
            raise ValueError("FARA data not loaded.")

        return self.con.execute("""
            SELECT
                COUNT(CASE WHEN "LATracts_half" = 1 AND "LowIncomeTracts" = 1 THEN 1 END) as half_mile,
                COUNT(CASE WHEN "LATracts1" = 1 AND "LowIncomeTracts" = 1 THEN 1 END) as one_mile,
                COUNT(CASE WHEN "LATracts10" = 1 AND "LowIncomeTracts" = 1 THEN 1 END) as ten_mile,
                COUNT(CASE WHEN "LATracts20" = 1 AND "LowIncomeTracts" = 1 THEN 1 END) as twenty_mile,
                COUNT(CASE WHEN "LATractsVehicle_20" = 1 AND "LowIncomeTracts" = 1 THEN 1 END) as vehicle,
                COUNT(*) as total
            FROM fara
        """).fetchone()

    def city_analysis(self, state: str, start_year: int = 2005, end_year: int = 2022):
        """Analyze grocery store trends for a specific state."""
        return self.con.execute(f"""
            WITH years AS (SELECT unnest(generate_series({start_year}, {end_year})) as yr)
            SELECT y.yr as year, COUNT(*) as open_stores
            FROM years y
            JOIN grocery s ON s.auth_year <= y.yr
                          AND (s.end_year IS NULL OR s.end_year > y.yr)
                          AND s.state = '{state}'
            GROUP BY y.yr ORDER BY y.yr
        """).fetchall()

    def full_report(self, year_from: int = 2005, year_to: int = 2022) -> dict:
        """Generate a complete analysis report as a dictionary."""
        yearly = self.yearly_store_counts(year_from, year_to)
        dynamics = self.openings_closings(year_from, year_to)
        trans = self.transitions(year_from, year_to)

        report = {
            "period": {"from": year_from, "to": year_to},
            "yearly_counts": [{"year": y, "stores": c} for y, c in yearly],
            "dynamics": [
                {"year": y, "opened": o, "closed": c, "net": n}
                for y, o, c, n in dynamics
            ],
            "transitions": {
                "became_desert": trans[0],
                "gained_stores": trans[1],
                "lost_some": trans[2],
                "gained_more": trans[3],
                "stable": trans[4],
                "total_tracts": trans[5],
            },
        }

        if self._has_fara:
            desert = self.desert_evolution(year_from, year_to)
            report["desert_evolution"] = [
                {"year": y, "total": t, "with_stores": w, "without": wo}
                for y, t, w, wo in desert
            ]

            income = self.income_analysis(year_from, year_to)
            report["income_analysis"] = [
                {
                    "level": row[0], "tracts": row[1],
                    "avg_from": float(row[2]), "avg_to": float(row[3]),
                    "avg_change": float(row[4]), "became_desert": row[5],
                }
                for row in income
            ]

            defs = self.definition_comparison()
            report["definitions"] = {
                "half_mile": defs[0], "one_mile": defs[1],
                "ten_mile": defs[2], "twenty_mile": defs[3],
                "vehicle": defs[4], "total_tracts": defs[5],
            }

        return report
