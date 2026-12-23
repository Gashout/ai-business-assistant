"""
Orders: the rules for prices and quantities. No database and no AI here, so it's easy to test.

LEARN (basic English):
    The browser (or the AI) only says WHAT the customer wants: item ids and quantities.
    OUR CODE finds the prices in the shop's menu and calculates the total.
    If someone sends a fake price, we never even look at it.
"""

MAX_QUANTITY = 50  # of one item
MAX_LINES = 20     # different items in one order


class OrderError(Exception):
    """This order is not allowed. The message is safe to show to the customer."""


def price_lines(menu: list[dict], wanted: list[dict]) -> list[dict]:
    """
    Turn "item 3, two times" into full order lines, with OUR names and prices.

    menu:   the shop's PUBLIC menu, from list_menu(business_id, public_only=True).
            An item from another shop, a draft or a sold-out item is not in it, so it's refused.
    wanted: [{"menu_item_id": 3, "quantity": 2}, ...]
    """
    # Same item twice = one line. Without this, 30 + 30 would pass the limit of 50.
    quantities: dict[int, int] = {}
    for line in wanted:
        if line["quantity"] < 1:
            raise OrderError("The quantity must be at least 1.")
        item_id = line["menu_item_id"]
        quantities[item_id] = quantities.get(item_id, 0) + line["quantity"]

    if not quantities:
        raise OrderError("Please choose at least one item.")
    if len(quantities) > MAX_LINES:
        raise OrderError(f"You can order up to {MAX_LINES} different items.")

    items = {item["id"]: item for item in menu}
    lines = []
    for item_id, quantity in quantities.items():
        item = items.get(item_id)
        if item is None:
            raise OrderError("Sorry, an item in your order is not available.")
        if quantity > MAX_QUANTITY:
            raise OrderError(f"You can order up to {MAX_QUANTITY} of one item.")
        lines.append(
            {"menu_item_id": item_id, "name": item["name"], "price_sen": item["price_sen"], "quantity": quantity}
        )
    return lines


def order_total(lines: list[dict]) -> int:
    """The total in SEN: price x quantity for each line, added together. Always exact."""
    return sum(line["price_sen"] * line["quantity"] for line in lines)
