"""Run inventory optimization analysis and write everything to one Excel file.

Reads the validated CSV produced by validate_data.py, calculates per-SKU
optimization metrics, and writes a brand-new workbook (no template) with
three sheets:
  - Input Data      the validated records the analysis was run on
  - Analysis Results EOQ, safety stock, reorder point, ABC class, etc. per SKU
  - ABC Summary      roll-up of item count and consumption value by ABC class

Formulas follow the standard approaches described at
https://abcsupplychain.com/category/inventory-management/:
  - EOQ (Wilson formula):      sqrt(2 * annual_demand * ordering_cost / holding_cost_per_unit)
  - Safety stock:              z(service_level) * daily_demand_std_dev * sqrt(lead_time_days)
  - Reorder point:             daily_demand * lead_time_days + safety_stock
  - Max level:                 reorder_point + EOQ
  - ABC class:                 cumulative % of annual consumption value (A <= 80%, B <= 95%, C beyond)
"""

import argparse
import csv
import math
import os
from statistics import NormalDist

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from inventory_common import CSV_FIELDS, OUTPUT_WORKBOOK_PATH, VALIDATED_DATA_PATH, InventoryItem

HEADER_FILL = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True)
REORDER_FILL = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")

ANALYSIS_FIELDS = [
    "sku",
    "item_name",
    "category",
    "abc_class",
    "annual_consumption_value",
    "daily_demand",
    "eoq",
    "safety_stock",
    "reorder_point",
    "max_level",
    "current_stock",
    "reorder_now",
    "recommended_order_qty",
]


def read_items(path: str) -> list[InventoryItem]:
    with open(path, newline="", encoding="utf-8") as f:
        return [InventoryItem(**row) for row in csv.DictReader(f)]


def analyze(items: list[InventoryItem]) -> list[dict]:
    results = []
    for item in items:
        daily_demand = item.annual_demand / 365
        holding_cost_per_unit = item.unit_cost * item.holding_cost_pct
        z = NormalDist().inv_cdf(item.service_level)

        eoq = math.sqrt((2 * item.annual_demand * item.ordering_cost) / holding_cost_per_unit) if item.annual_demand > 0 else 0.0
        safety_stock = max(0.0, z * item.daily_demand_std_dev * math.sqrt(item.lead_time_days))
        reorder_point = daily_demand * item.lead_time_days + safety_stock
        max_level = reorder_point + eoq
        reorder_now = item.current_stock <= reorder_point

        results.append(
            {
                "sku": item.sku,
                "item_name": item.item_name,
                "category": item.category,
                "annual_consumption_value": round(item.annual_demand * item.unit_cost, 2),
                "daily_demand": round(daily_demand, 2),
                "eoq": round(eoq),
                "safety_stock": round(safety_stock),
                "reorder_point": round(reorder_point),
                "max_level": round(max_level),
                "current_stock": item.current_stock,
                "reorder_now": reorder_now,
                # order up to Max: the EOQ alone can leave a SKU that is far below Min still below it
                "recommended_order_qty": round(max_level) - item.current_stock if reorder_now else 0,
            }
        )

    classify_abc(results)
    results.sort(key=lambda r: r["annual_consumption_value"], reverse=True)
    return results


def classify_abc(results: list[dict]) -> None:
    """Tag each result with an ABC class based on cumulative consumption value."""
    total_value = sum(r["annual_consumption_value"] for r in results) or 1.0
    ordered = sorted(results, key=lambda r: r["annual_consumption_value"], reverse=True)

    cumulative = 0.0
    for r in ordered:
        cumulative += r["annual_consumption_value"]
        pct = cumulative / total_value
        if pct <= 0.80:
            r["abc_class"] = "A"
        elif pct <= 0.95:
            r["abc_class"] = "B"
        else:
            r["abc_class"] = "C"


def build_abc_summary(results: list[dict]) -> list[dict]:
    total_value = sum(r["annual_consumption_value"] for r in results) or 1.0
    total_items = len(results) or 1
    summary = []
    for cls in ("A", "B", "C"):
        cls_results = [r for r in results if r["abc_class"] == cls]
        cls_value = sum(r["annual_consumption_value"] for r in cls_results)
        summary.append(
            {
                "abc_class": cls,
                "item_count": len(cls_results),
                "pct_of_items": round(len(cls_results) / total_items * 100, 1),
                "consumption_value": round(cls_value, 2),
                "pct_of_value": round(cls_value / total_value * 100, 1),
                "items_needing_reorder": sum(1 for r in cls_results if r["reorder_now"]),
            }
        )
    return summary


def autosize_columns(ws) -> None:
    for col_cells in ws.columns:
        length = max((len(str(c.value)) for c in col_cells if c.value is not None), default=10)
        ws.column_dimensions[get_column_letter(col_cells[0].column)].width = min(length + 2, 40)


def write_sheet(ws, fieldnames: list[str], rows: list[dict]) -> None:
    ws.append(fieldnames)
    for cell in ws[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center")
    for row in rows:
        ws.append([row.get(f, "") for f in fieldnames])
    ws.freeze_panes = "A2"
    if rows:
        ws.auto_filter.ref = f"A1:{get_column_letter(len(fieldnames))}{len(rows) + 1}"
    autosize_columns(ws)


def highlight_reorders(ws, fieldnames: list[str]) -> None:
    reorder_col = fieldnames.index("reorder_now") + 1
    for row_cells in ws.iter_rows(min_row=2, max_row=ws.max_row):
        if row_cells[reorder_col - 1].value is True:
            for cell in row_cells:
                cell.fill = REORDER_FILL


def build_workbook(input_rows: list[dict], results: list[dict], summary: list[dict]) -> Workbook:
    wb = Workbook()

    ws_input = wb.active
    ws_input.title = "Input Data"
    write_sheet(ws_input, CSV_FIELDS, input_rows)

    ws_results = wb.create_sheet("Analysis Results")
    write_sheet(ws_results, ANALYSIS_FIELDS, results)
    highlight_reorders(ws_results, ANALYSIS_FIELDS)

    ws_summary = wb.create_sheet("ABC Summary")
    summary_fields = ["abc_class", "item_count", "pct_of_items", "consumption_value", "pct_of_value", "items_needing_reorder"]
    write_sheet(ws_summary, summary_fields, summary)

    return wb


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze validated inventory data and write results to Excel.")
    parser.add_argument("--input", type=str, default=VALIDATED_DATA_PATH, help="Path to the validated CSV")
    parser.add_argument("--output", type=str, default=OUTPUT_WORKBOOK_PATH, help="Path to write the Excel workbook to")
    args = parser.parse_args()

    items = read_items(args.input)
    with open(args.input, newline="", encoding="utf-8") as f:
        input_rows = list(csv.DictReader(f))

    results = analyze(items)
    summary = build_abc_summary(results)

    wb = build_workbook(input_rows, results, summary)
    os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
    wb.save(args.output)

    print(f"Analyzed {len(items)} SKUs -> {args.output}")
    reorder_count = sum(1 for r in results if r["reorder_now"])
    print(f"{reorder_count} SKU(s) are at or below their reorder point.")


if __name__ == "__main__":
    main()
