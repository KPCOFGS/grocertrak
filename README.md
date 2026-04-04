# GrocerTrak

Temporal food desert analysis framework using 17 years of USDA SNAP retailer data.

GrocerTrak tracks grocery store availability at census tract resolution across the United States from 2005 to 2022. It reveals patterns that static food desert maps cannot show, such as which neighborhoods recently lost all their grocery stores, how different food desert definitions produce vastly different results, and whether low-income areas are losing stores faster.

## Key findings

- **3,149 census tracts** lost every grocery store between 2005 and 2022
- **14x difference** in food desert counts depending on which USDA definition is applied
- **1,400 low-income tracts** became food deserts vs 1,100 non-low-income tracts
- National grocery store count grew from 70,303 to 111,186, but growth masked localized declines

## Install

```bash
uv tool install git+https://github.com/KPCOFGS/grocertrak
```

Or with pip:

```bash
pip install git+https://github.com/KPCOFGS/grocertrak
```

For the web dashboard, install with UI dependencies:

```bash
uv pip install "grocertrak[ui] @ git+https://github.com/KPCOFGS/grocertrak"
```

## Data setup

GrocerTrak requires two free datasets. Download them into a working directory:

**1. SNAP retailer data** (967K store records, 328 MB):

```bash
curl -L -o snap.zip "https://github.com/jshannon75/snap_retailers/raw/master/data/hist_snap_retailer_final2022_csv.zip"
unzip snap.zip
```

**2. USDA Food Access Research Atlas** (72K census tracts, 9 MB):

```bash
curl -L -o fara.zip "https://www.ers.usda.gov/media/5627/food-access-research-atlas-data-download-2019.zip?v=20956"
unzip fara.zip
```

## Usage

### Run full national analysis

```bash
grocertrak analyze --data-dir .
```

This produces a `report.json` with yearly store counts, tract transitions, definition comparisons, and income disparity measures.

### Analyze a specific state

```bash
grocertrak state --data-dir . --state FL
```

```
Grocery stores in FL (2005-2022):
  2005: 4,325
  2006: 4,396  (+71)
  ...
  2022: 7,505  (+0)
```

### Launch web dashboard

```bash
grocertrak ui --data-dir .
```

Opens an interactive dashboard with charts for yearly trends, openings vs closings, tract transitions, definition comparison, income disparity, and state-level drill-down.

### Use expanded store types

By default, GrocerTrak counts Supermarkets, Super Stores, Large/Medium Grocery Stores, and Combination Grocery/Other. To include Small Grocery Stores and Farmers Markets:

```bash
grocertrak analyze --data-dir . --expanded
```

### Custom time period

```bash
grocertrak analyze --data-dir . --from-year 2010 --to-year 2020
```

## How it works

GrocerTrak uses DuckDB as an embedded analytical engine. For each year in the study period, it counts how many grocery stores were open in each census tract by checking SNAP authorization and deauthorization dates. It then classifies each tract into one of five transition categories:

| Transition | Meaning |
|---|---|
| Became desert | Had stores in the start year, zero in the end year |
| Gained stores | Had zero stores in the start year, gained some |
| Lost some | Still has stores but fewer than before |
| Gained more | Still has stores and gained more |
| Stable | Same nonzero store count |

The full national analysis across 967K records and 72K tracts completes in under 30 seconds on a standard laptop.

## Data sources

- [Historical SNAP Retailer Data](https://github.com/jshannon75/snap_retailers) by Jerry Shannon, geocoded to census tracts
- [USDA Food Access Research Atlas](https://www.ers.usda.gov/data-products/food-access-research-atlas/) with food desert classifications under multiple definitions

## License

MIT
