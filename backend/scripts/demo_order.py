"""
Make ONE test order, to see the tracking page before we have an order form.

It skips the opening hours check, so it works at any time. Only for your own computer.
Needs: Docker database running, and at least one live menu item in the shop.
Run from the backend folder:

    python -m scripts.demo_order sunrise-bakery
"""

import sys
from datetime import timedelta

from app.config import settings
from app.database import get_business, init_db, list_menu, save_order
from app.hours import malaysia_now
from app.orders import price_lines


def main() -> None:
    slug = sys.argv[1] if len(sys.argv) > 1 else "sunrise-bakery"
    init_db()  # adds the new order tables if they are missing
    business = get_business(slug)
    if business is None:
        print(f"🏪 No business called '{slug}'.")
        return
    menu = list_menu(business["id"], public_only=True)
    if not menu:
        print(f"🍽️ {business['name']} has no live menu items. Publish the menu on the dashboard first.")
        return

    lines = price_lines(menu, [{"menu_item_id": item["id"], "quantity": 2} for item in menu[:2]])
    order = save_order(business["id"], lines, "Test Customer", "+60123456789", malaysia_now() + timedelta(hours=1))
    print(f"✅ Order {order['code']}, total RM {order['total_sen'] / 100:.2f}")
    print(f"👉 Open: {settings.frontend_url}/order/{order['code']}")


if __name__ == "__main__":
    main()
