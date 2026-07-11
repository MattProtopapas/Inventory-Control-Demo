# Inventory Control

A small pipeline that generates a fake inventory dataset, validates it, and runs a
standard inventory-optimization analysis on it — writing the input data and the
results into a single Excel workbook.

The math follows the methods described on
[abcsupplychain.com's inventory management articles](https://abcsupplychain.com/category/inventory-management/):

- **ABC analysis** — classifies SKUs into A/B/C based on cumulative annual consumption value (A ≤ 80%, B ≤ 95%, C beyond that).
- **Economic Order Quantity (EOQ / Wilson formula)** — `sqrt(2 × annual demand × ordering cost / holding cost per unit)`.
- **Safety stock** — `z(service level) × daily demand std. dev. × sqrt(lead time in days)`.
- **Reorder point (ROP)** — `daily demand × lead time + safety stock`.
- **Min/Max levels** — Min = reorder point, Max = reorder point + EOQ.

## How it works

Three scripts, run in order, each consuming the previous one's output:

1. **`generate_data.py`** — uses [Faker](https://faker.readthedocs.io/) to create a fake
   dataset of SKUs (cost, demand, lead time, current stock, supplier, etc.) and writes it to
   `data/inventory_raw.csv`. A small percentage of rows are deliberately corrupted
   (negative costs, blank fields, an out-of-range service level, a duplicate SKU) so the
   next step has real errors to catch.
2. **`validate_data.py`** — checks every row in `data/inventory_raw.csv` against the schema
   in `inventory_common.py` (via [pydantic](https://docs.pydantic.dev/)), drops invalid or
   duplicate rows, and writes:
   - `data/inventory_validated.csv` — the clean rows
   - `data/validation_report.txt` — what was rejected and why
3. **`analyze_inventory.py`** — reads `data/inventory_validated.csv`, computes EOQ, safety
   stock, reorder point, max level, and ABC class per SKU, and writes a new
   `output/inventory_analysis.xlsx` workbook with three sheets:
   - **Input Data** — the validated records the analysis ran on
   - **Analysis Results** — the calculated metrics per SKU, with rows at/below their
     reorder point highlighted
   - **ABC Summary** — item count and consumption value roll-up by ABC class

`inventory_common.py` holds the shared data model and file paths used by all three scripts.

> **Example Results** : [sample_results.xlsx](./sample_results.xlsx) 
![sample output screenshots](example_results.jpg "Example Results")

## Setup

### 1. Get the code

```powershell
git clone <your-repo-url>
cd Inventory-Control
```

### 2. Create and activate a virtual environment

**Windows (PowerShell):**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```powershell
pip install -r requirements.txt
```

Requires Python 3.10+ (uses `statistics.NormalDist` and PEP 604 type hints — no `scipy`
or `numpy` needed).

## Usage

Run the three scripts in order from the project root, with the virtual environment
activated:

```powershell
python generate_data.py --count 200 --error-rate 0.05 --seed 42
python validate_data.py
python analyze_inventory.py
```

Then open `output/inventory_analysis.xlsx`.

### Options

| Script | Flag | Default | Description |
| --- | --- | --- | --- |
| `generate_data.py` | `--count` | `200` | Number of fake SKUs to generate |
| | `--error-rate` | `0.05` | Fraction of rows to deliberately corrupt (`0` for a perfectly clean dataset) |
| | `--seed` | none | Random seed, for reproducible output |
| | `--output` | `data/inventory_raw.csv` | Where to write the raw data |
| `validate_data.py` | `--input` | `data/inventory_raw.csv` | File to validate |
| | `--output` | `data/inventory_validated.csv` | Where to write the cleaned data |
| | `--report` | `data/validation_report.txt` | Where to write the rejection report |
| `analyze_inventory.py` | `--input` | `data/inventory_validated.csv` | File to analyze |
| | `--output` | `output/inventory_analysis.xlsx` | Where to write the results workbook |

Every script can also point at a custom input/output path, so you can, for example, drop
in your own real inventory CSV (matching the columns in `inventory_common.py`) and run it
straight through `validate_data.py` and `analyze_inventory.py`, skipping `generate_data.py`.

## Project layout

```
Inventory-Control/
├── inventory_common.py     # shared schema + file paths
├── generate_data.py        # step 1: fake data generation
├── validate_data.py        # step 2: schema validation / cleaning
├── analyze_inventory.py    # step 3: EOQ / safety stock / ROP / ABC analysis -> Excel
├── requirements.txt
├── data/                    # generated CSVs + validation report (not committed)
└── output/                  # generated Excel workbook (not committed)
```

`data/` and `output/` are gitignored (apart from `.gitkeep` placeholders) since their
contents are reproducible by re-running the scripts — as is `.venv/`, so the virtual
environment itself is never pushed to the repo.


> **Disclaimer** — This software is provided for educational and demonstration purposes only. See the full [Disclaimer & EULA](./DISCLAIMER.md) for details.