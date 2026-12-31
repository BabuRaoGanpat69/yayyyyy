"""Price the bundled cafe menu locally without writing to a site."""
import argparse
import json
from decimal import Decimal
from pathlib import Path

from engines.memory import MemoryMenu
from engines.pricing import quote
from engines.repositories import Price, Product


def main():
    data = json.loads(Path(__file__).with_name("restaurant.json").read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tea", type=int, help="Override the number of cups in the sample basket")
    parser.add_argument("--discount", default="0", help="Percentage from 0 to below 100")
    parser.add_argument("--menu", action="store_true", help="List available prices and exit")
    args = parser.parse_args()
    menu = MemoryMenu([Product(*p) for p in data["products"]], [Price(*p) for p in data["prices"]])
    if args.menu:
        for price in menu.prices:
            print(f"{price.item_code}  INR {price.price_list_rate} per {price.uom}"
                  f"  (multiples of {price.packing_unit or 1})")
        return
    if args.tea is not None:
        data["cart"]["TEA"] = args.tea
    try:
        rows = quote(data["cart"], data["customer"], data["price_list"],
                     discount=args.discount, menu=menu)
    except ValueError as exc:
        parser.error(str(exc))
    total = Decimal(0)
    for row in rows:
        amount = Decimal(str(row["qty"])) * Decimal(str(row["rate"]))
        total += amount
        print(f"{row['item_code']:<10} {row['qty']:g} x {row['rate']:.2f} = INR {amount:.2f}")
    print(f"Subtotal before tax: INR {total:.2f}")


if __name__ == "__main__":
    main()
