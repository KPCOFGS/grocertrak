---
title: 'GrocerTrak: An Open-Source Tool for Longitudinal Food Desert Analysis Using USDA SNAP Retailer Data'
tags:
  - Python
  - food desert
  - food access
  - SNAP
  - temporal analysis
  - census tract
  - DuckDB
authors:
  - name: Shixian Sheng
    orcid: 0009-0009-3076-6721
    affiliation: 1
affiliations:
  - name: University of Central Florida, Orlando, Florida, USA
    index: 1
date: 6 April 2026
bibliography: paper.bib
---

# Summary

GrocerTrak is a Python package for tracking grocery store availability at the census tract level across the United States over time. It processes the USDA SNAP retailer authorization dataset, which contains 967,182 geocoded store records with authorization and deauthorization dates from 2005 to 2022. The tool computes annual store counts for each of the 72,531 census tracts, classifies tracts by how their grocery store access changed over the study period, and compares food desert counts under multiple USDA definitions. GrocerTrak provides both a command-line interface for reproducible batch analysis and a web dashboard for interactive exploration.

# Statement of Need

The USDA Food Access Research Atlas is the primary tool used by researchers and policymakers to identify food desert census tracts in the United States. Federal programs including the Healthy Food Financing Initiative use the atlas to direct over $200 million in grants toward underserved areas. However, the atlas has produced only two temporal snapshots across its entire history, one in 2015 and one in 2019. It cannot show whether a food desert is forming, stable, or dissolving.

Published reviews have documented this limitation. @widener2017 found that only 14% of geospatial food environment analyses use longitudinal data. @leblanc2012 noted that the food access literature overwhelmingly relies on cross-sectional designs. The primary barrier cited in both reviews is the difficulty of assembling temporal store location data. The few longitudinal studies that exist are limited to single cities [@larsen2008].

The recent release of the Historical SNAP Retailer Locator Data, geocoded to census tracts by @shannon_snap, removed this barrier by making 17 years of store-level temporal data available at national scale. However, transforming this raw dataset into tract-level food desert trajectories requires substantial data processing. Researchers must filter store types, compute temporal joins across nearly one million records, classify tract transitions, and cross-reference against FARA definitions. GrocerTrak packages this entire workflow into a single reproducible tool.

No other open-source tool exists for longitudinal food desert tracking at national scale. The FARA provides a web viewer but does not expose an API, does not support temporal comparison beyond two snapshots, and does not allow users to modify definition thresholds.

# Design and Implementation

GrocerTrak is built on DuckDB [@duckdb], an embedded analytical database. DuckDB was chosen over GeoPandas for three reasons. First, it requires zero configuration since it runs as an in-process database. Second, its columnar vectorized engine processes temporal join queries across 967,182 records in under 30 seconds on a standard laptop, compared to several minutes with row-at-a-time processing in GeoPandas. Third, its SQL interface makes the analysis queries readable and auditable, which supports reproducibility.

The package has two main components.

**Engine.** The core `engine.py` module loads the SNAP retailer data and FARA census tract data into DuckDB, computes annual store counts per tract, classifies tract transitions between the start and end years, compares food desert counts under multiple USDA definitions, and analyzes income-based disparities. All parameters are configurable, including the study period, store type filter, and output format.

**Interfaces.** The command-line interface, built with Click, supports batch analysis. Running `grocertrak analyze` produces a JSON report with all temporal counts, transition classifications, definition comparisons, and income disparity measures. The web dashboard, built with FastAPI and Chart.js, provides interactive visualizations including time series of store counts, stacked bar charts of openings versus closings, a tract transition chart, and a state-level drill-down selector. Both interfaces use the same underlying engine, ensuring identical results.

The store type filter is configurable to support different research questions. The default filter includes Supermarkets, Super Stores, Large Grocery Stores, Medium Grocery Stores, and Combination Grocery/Other retailers, matching the USDA criteria for stores capable of providing a full range of food products. An expanded mode adds Small Grocery Stores and Farmers Markets. Researchers can also define custom store type lists.

# Key Capabilities

- Constructs a panel dataset of 72,531 tracts by 18 years, totaling 1,305,558 tract-year observations
- Classifies each tract into one of five transition categories: became desert, gained stores, lost some, gained more, or stable
- Compares food desert counts under four USDA definitions applied to the same data
- Analyzes grocery store changes separately for low-income and non-low-income tracts
- Provides state-level breakdowns of store gains and losses
- Runs a full national analysis in under 30 seconds on a standard laptop

# Acknowledgements

The SNAP retailer dataset used by GrocerTrak was geocoded and made publicly available by Jerry Shannon. The USDA Food Access Research Atlas is maintained by the USDA Economic Research Service.

# References
