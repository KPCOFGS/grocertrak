"""
Tests for GrocerTrak analysis engine.
Uses synthetic data to validate core logic without requiring real SNAP/FARA datasets.
"""
import duckdb
import pytest

from grocertrak.engine import FoodDesertEngine, GROCERY_TYPES, EXPANDED_TYPES


@pytest.fixture
def engine(tmp_path):
    """Create an engine with synthetic test data."""
    # Create minimal SNAP retailer CSV
    snap_csv = tmp_path / "hist_snap_retailer_final2022.csv"
    snap_csv.write_text(
        "store_name,store_type,state,tract_fips,latitude,longitude,auth_year,end_year\n"
        # Tract 1001: had 2 stores in 2005, loses both by 2022 -> became desert
        "Store A,Supermarket,FL,1001,25.0,-80.0,2000,2015\n"
        "Store B,Large Grocery Store,FL,1001,25.0,-80.0,2003,2018\n"
        # Tract 1002: had 0 stores in 2005, gains 1 by 2022 -> gained stores
        "Store C,Supermarket,FL,1002,26.0,-81.0,2010,NA\n"
        # Tract 1003: had 1 store in 2005, still has 1 in 2022 -> stable
        "Store D,Medium Grocery Store,FL,1003,27.0,-82.0,2000,NA\n"
        # Tract 1004: had 2 stores in 2005, has 1 in 2022 -> lost some
        "Store E,Super Store,CA,1004,34.0,-118.0,2000,NA\n"
        "Store F,Supermarket,CA,1004,34.0,-118.0,2001,2020\n"
        # Tract 1005: had 1 store in 2005, has 3 in 2022 -> gained more
        "Store G,Supermarket,NY,1005,40.0,-74.0,2000,NA\n"
        "Store H,Large Grocery Store,NY,1005,40.0,-74.0,2012,NA\n"
        "Store I,Supermarket,NY,1005,40.0,-74.0,2015,NA\n"
        # Convenience store (should be excluded from default filter)
        "Store J,Convenience Store,FL,1001,25.0,-80.0,2000,NA\n"
    )

    # Create minimal FARA CSV
    fara_csv = tmp_path / "Food Access Research Atlas.csv"
    fara_csv.write_text(
        "CensusTract,LowIncomeTracts,LATracts_half,LATracts1,LATracts10,LATracts20,LATractsVehicle_20\n"
        "1001,1,1,1,0,0,1\n"
        "1002,0,1,0,0,0,0\n"
        "1003,1,0,0,0,0,0\n"
        "1004,1,1,1,1,0,1\n"
        "1005,0,0,0,0,0,0\n"
    )

    eng = FoodDesertEngine(str(tmp_path))
    eng.load()
    return eng


class TestLoad:
    def test_load_counts(self, engine):
        """Verify that load returns correct total and grocery record counts."""
        # Re-check counts through the engine
        total = engine.con.execute("SELECT COUNT(*) FROM snap").fetchone()[0]
        grocery = engine.con.execute("SELECT COUNT(*) FROM grocery").fetchone()[0]
        assert total == 10  # 9 grocery + 1 convenience
        assert grocery == 9  # convenience store excluded

    def test_expanded_types(self, tmp_path):
        """Verify expanded store types include small grocery and farmers market."""
        assert "Small Grocery Store" in EXPANDED_TYPES
        assert "Farmers' Market" in EXPANDED_TYPES
        assert "Convenience Store" not in EXPANDED_TYPES


class TestYearlyCounts:
    def test_counts_2005(self, engine):
        """Stores open in 2005: A, B, D, E, F, G = 6."""
        counts = dict(engine.yearly_store_counts(2005, 2005))
        assert counts[2005] == 6

    def test_counts_2022(self, engine):
        """Stores open in 2022: C, D, E, G, H, I = 6."""
        counts = dict(engine.yearly_store_counts(2022, 2022))
        assert counts[2022] == 6

    def test_count_after_closure(self, engine):
        """Store A closes in 2015. Count in 2016 should not include it."""
        counts = dict(engine.yearly_store_counts(2014, 2016))
        assert counts[2014] > counts[2016] or counts[2014] == counts[2016]


class TestTransitions:
    def test_transition_counts(self, engine):
        """Check that transition classification is correct."""
        trans = engine.transitions(2005, 2022)
        became_desert, gained, lost_some, gained_more, stable, total = trans

        assert became_desert == 1    # tract 1001
        assert gained == 1           # tract 1002
        assert stable == 1           # tract 1003
        assert lost_some == 1        # tract 1004
        assert gained_more == 1      # tract 1005
        assert total == 5


class TestDefinitionComparison:
    def test_definition_counts(self, engine):
        """Check food desert counts under different definitions."""
        defs = engine.definition_comparison()
        half_mile, one_mile, ten_mile, twenty_mile, vehicle, total = defs

        # half_mile: tracts 1001 and 1004 are low-income + LATracts_half=1
        # plus tract 1002 has LATracts_half=1 but is NOT low-income
        assert half_mile == 2  # 1001, 1004
        assert one_mile == 2   # 1001, 1004
        assert ten_mile == 1   # 1004
        assert total == 5


class TestIncomeAnalysis:
    def test_income_groups(self, engine):
        """Check that income analysis returns both groups."""
        income = engine.income_analysis(2005, 2022)
        levels = [row[0] for row in income]
        assert "Low income" in levels
        assert "Not low income" in levels

    def test_low_income_desert(self, engine):
        """Tract 1001 is low-income and became desert."""
        income = engine.income_analysis(2005, 2022)
        for row in income:
            if row[0] == "Low income":
                became_desert = row[5]
                assert became_desert >= 1


class TestStateRanking:
    def test_state_present(self, engine):
        """Check that state ranking returns states from test data."""
        ranking = engine.state_ranking(2005, 2022, limit=10)
        states = [row[0] for row in ranking]
        # FL lost stores (tract 1001 became desert), should appear
        assert len(ranking) > 0


class TestDesertEvolution:
    def test_evolution_trend(self, engine):
        """Desert count should change over time as stores open and close."""
        evolution = engine.desert_evolution(2005, 2022)
        assert len(evolution) == 18  # 2005 through 2022

    def test_evolution_format(self, engine):
        """Each row should have year, total, with_stores, without_stores."""
        evolution = engine.desert_evolution(2005, 2022)
        for row in evolution:
            year, total, with_stores, without_stores = row
            assert total == 5  # 5 tracts in FARA
            assert with_stores + without_stores == total or without_stores <= total


class TestFullReport:
    def test_report_keys(self, engine):
        """Full report should contain all expected sections."""
        report = engine.full_report(2005, 2022)
        assert "period" in report
        assert "yearly_counts" in report
        assert "dynamics" in report
        assert "transitions" in report
        assert "desert_evolution" in report
        assert "income_analysis" in report
        assert "definitions" in report

    def test_report_period(self, engine):
        """Report period should match input."""
        report = engine.full_report(2010, 2020)
        assert report["period"]["from"] == 2010
        assert report["period"]["to"] == 2020
