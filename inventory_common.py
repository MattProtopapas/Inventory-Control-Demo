"""Shared constants and data model for the inventory optimization tool.

Used by generate_data.py, validate_data.py, and analyze_inventory.py so all
three scripts agree on what a valid inventory record looks like.
"""

from datetime import date

from pydantic import BaseModel, Field

CATEGORIES = [
    "Electronics",
    "Hardware",
    "Office Supplies",
    "Packaging",
    "Raw Materials",
    "Safety Equipment",
    "Tools",
    "Fasteners",
]

# Common target service levels used across the demo dataset.
SERVICE_LEVELS = [0.90, 0.95, 0.975, 0.99]

RAW_DATA_PATH = "data/inventory_raw.csv"
VALIDATED_DATA_PATH = "data/inventory_validated.csv"
VALIDATION_REPORT_PATH = "data/validation_report.txt"
OUTPUT_WORKBOOK_PATH = "output/inventory_analysis.xlsx"

CSV_FIELDS = [
    "sku",
    "item_name",
    "category",
    "supplier",
    "warehouse_location",
    "unit_cost",
    "annual_demand",
    "daily_demand_std_dev",
    "lead_time_days",
    "current_stock",
    "ordering_cost",
    "holding_cost_pct",
    "service_level",
    "last_restock_date",
]


class InventoryItem(BaseModel):
    """A single SKU's inventory record, and the inputs needed to optimize it."""

    sku: str = Field(min_length=1)
    item_name: str = Field(min_length=1)
    category: str = Field(min_length=1)
    supplier: str = Field(min_length=1)
    warehouse_location: str = Field(min_length=1)
    unit_cost: float = Field(gt=0)
    annual_demand: int = Field(ge=0)
    daily_demand_std_dev: float = Field(ge=0)
    lead_time_days: int = Field(gt=0)
    current_stock: int = Field(ge=0)
    ordering_cost: float = Field(gt=0)
    holding_cost_pct: float = Field(gt=0, le=1)
    service_level: float = Field(gt=0, lt=1)
    last_restock_date: date

    class Config:
        extra = "ignore"
