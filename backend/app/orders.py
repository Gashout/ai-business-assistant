"""
Orders: the rules for prices and quantities. No database and no AI here, so it's easy to test.

LEARN (basic English):
    The browser (or the AI) only says WHAT the customer wants: item ids and quantities.
    OUR CODE finds the prices in the shop's menu and calculates the total.
    If someone sends a fake price, we never even look at it.
"""

import re
import secrets

MAX_QUANTITY = 50  # of one item
MAX_LINES = 20     # different items in one order


MAX_WAITING_PER_PHONE = 3

# No 0/O or 1/I/L/U: people read these codes out loud and type them by hand.
CODE_LETTERS = "23456789ABCDEFGHJKMNPQRSTVWXYZ"

# The owner's moves: new status -> the statuses it can come from. Any other move is refused.
OWNER_MOVES = {
    "accepted": ["waiting"],
    "rejected": ["waiting"],
    "preparing": ["accepted"],
    "ready": ["preparing"],
    "done": ["ready"],
    "cancelled": ["accepted", "preparing", "ready"],  # for example, the shop ran out of food
}
CUSTOMER_CAN_CANCEL = ["waiting", "accepted"]  # after this, the shop is already cooking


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


def new_order_code() -> str:
    """
    A tracking code like PRL-4K7Q-9XWM.
    LEARN: `secrets` (not `random`) makes codes nobody can predict. 8 characters give
    more than 600 billion codes, so a bot can't find real orders by trying.
    """
    code = "".join(secrets.choice(CODE_LETTERS) for _ in range(8))
    return f"PRL-{code[:4]}-{code[4:]}"


def clean_phone(text: str) -> str:
    """
    Save every number in ONE format: "012-345 6789" -> "+60123456789".
    Without this, one person could pass the "3 waiting orders per phone" limit
    just by writing the same number in a different way.
    """
    phone = re.sub(r"[\s().-]", "", text)
    if re.fullmatch(r"0[0-9]{8,10}", phone):
        phone = "+60" + phone[1:]
    elif re.fullmatch(r"60[0-9]{8,10}", phone):
        phone = "+" + phone
    if not re.fullmatch(r"\+[1-9][0-9]{7,14}", phone):
        raise OrderError("Please check your phone number.")
    return phone
