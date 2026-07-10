"""Generate a fake inventory dataset with Faker.

Produces a CSV of SKU-level records (cost, demand, lead time, current stock,
etc.) that the rest of the pipeline (validate_data.py, analyze_inventory.py)
consumes. A small percentage of rows are deliberately corrupted (negative
values, blanks, duplicate SKUs) so validate_data.py has real work to do -
pass --error-rate 0 for a perfectly clean dataset.
"""

import argparse
import csv
import os
import random

from faker import Faker

from inventory_common import CATEGORIES, CSV_FIELDS, RAW_DATA_PATH, SERVICE_LEVELS

PRODUCT_NOUNS = ["Kit", "Unit", "Set", "Pack", "Module", "Assembly", "Bundle", "Component"]


def build_item_name(fake: Faker) -> str:
    return f"{fake.word().capitalize()} {fake.word().capitalize()} {random.choice(PRODUCT_NOUNS)}"


def generate_row(fake: Faker, index: int) -> dict:
    annual_demand = random.randint(50, 5000)
    daily_demand = annual_demand / 365
    return {
        "sku": f"SKU-{index:05d}",
        "item_name": build_item_name(fake),
        "category": random.choice(CATEGORIES),
        "supplier": fake.company(),
        "warehouse_location": fake.city(),
        "unit_cost": round(random.uniform(0.5, 500), 2),
        "annual_demand": annual_demand,
        "daily_demand_std_dev": round(daily_demand * random.uniform(0.1, 0.6), 2),
        "lead_time_days": random.randint(3, 60),
        "current_stock": random.randint(0, int(annual_demand / 4)),
        "ordering_cost": round(random.uniform(10, 200), 2),
        "holding_cost_pct": round(random.uniform(0.1, 0.35), 3),
        "service_level": random.choice(SERVICE_LEVELS),
        "last_restock_date": fake.date_between(start_date="-1y", end_date="today").isoformat(),
    }


def corrupt_row(row: dict, fake: Faker) -> dict:
    """Introduce one realistic data-quality issue into a row, in place."""
    issue = random.choice(
        ["negative_cost", "negative_stock", "blank_lead_time", "bad_service_level", "blank_supplier"]
    )
    if issue == "negative_cost":
        row["unit_cost"] = -abs(row["unit_cost"])
    elif issue == "negative_stock":
        row["current_stock"] = -abs(row["current_stock"]) - 1
    elif issue == "blank_lead_time":
        row["lead_time_days"] = ""
    elif issue == "bad_service_level":
        row["service_level"] = 1.4
    elif issue == "blank_supplier":
        row["supplier"] = ""
    return row


def generate_dataset(count: int, error_rate: float, seed: int | None) -> list[dict]:
    if seed is not None:
        random.seed(seed)
        Faker.seed(seed)
    fake = Faker()

    rows = [generate_row(fake, i) for i in range(1, count + 1)]

    n_errors = round(count * error_rate)
    for row in random.sample(rows, k=min(n_errors, count)):
        corrupt_row(row, fake)

    # Inject a duplicate SKU to exercise the validator's duplicate check,
    # as long as there's more than one row to work with.
    if error_rate > 0 and count > 1:
        dup = dict(rows[0])
        dup["sku"] = rows[-1]["sku"]
        rows.insert(len(rows) // 2, dup)

    return rows


def write_csv(rows: list[dict], path: str) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate fake inventory data for the optimization pipeline.")
    parser.add_argument("--count", type=int, default=200, help="Number of SKUs to generate (default: 200)")
    parser.add_argument(
        "--error-rate",
        type=float,
        default=0.05,
        help="Fraction of rows (0-1) to deliberately corrupt, to exercise validate_data.py (default: 0.05)",
    )
    parser.add_argument("--seed", type=int, default=None, help="Random seed for reproducible output")
    parser.add_argument("--output", type=str, default=RAW_DATA_PATH, help="Path to write the raw CSV to")
    args = parser.parse_args()

    rows = generate_dataset(args.count, args.error_rate, args.seed)
    write_csv(rows, args.output)
    print(f"Generated {len(rows)} rows ({round(args.error_rate * 100)}% target error rate) -> {args.output}")


if __name__ == "__main__":
    main()
