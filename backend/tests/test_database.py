"""
Tests for the database layer. They use the separate "assistant_test" database
(see conftest.py) and are skipped if Docker's database isn't running.

Run only these tests:   pytest tests/test_database.py -v
"""

import pytest

from app.database import count_chunks, create_business, list_documents, save_document, search_chunks
from app.embeddings import EMBEDDING_SIZE


@pytest.fixture
def two_shops(clean_db):
    """Two businesses in the test database: a bakery and a restaurant."""
    bakery = create_business("sunrise-bakery", "Sunrise Bakery", "hash-a")
    taipei = create_business("house-of-taipei", "House of Taipei", "hash-b")
    return bakery["id"], taipei["id"]


def fake_vector(position: int) -> list[float]:
    """A vector pointing in one direction: all zeros except a 1.0 at `position`."""
    vector = [0.0] * EMBEDDING_SIZE
    vector[position] = 1.0
    return vector


def test_save_document_stores_every_chunk(two_shops):
    bakery, taipei = two_shops
    save_document(bakery, "bakery.pdf", ["chunk A", "chunk B"], [fake_vector(0), fake_vector(1)])

    assert count_chunks() == 2


def test_search_returns_the_closest_chunk_first(two_shops):
    bakery, taipei = two_shops
    save_document(
        bakery,
        "bakery.pdf",
        ["opening hours", "delivery prices", "refund policy"],
        [fake_vector(0), fake_vector(1), fake_vector(2)],
    )

    results = search_chunks(bakery, fake_vector(1), k=2)

    assert results[0][0] == "delivery prices"
    assert results[0][1] == pytest.approx(1.0)  # same direction = perfect match
    assert len(results) == 2


def test_chunks_and_vectors_must_match(two_shops):
    bakery, taipei = two_shops
    with pytest.raises(ValueError):
        save_document(bakery, "bad.pdf", ["only one chunk"], [fake_vector(0), fake_vector(1)])


def test_sql_injection_in_filename_is_stored_as_plain_text(two_shops):
    bakery, taipei = two_shops
    # LEARN (security): a hacker might name a file like this, hoping we run it as SQL.
    evil_name = "x'); DROP TABLE chunks; --"
    save_document(bakery, evil_name, ["chunk"], [fake_vector(0)])

    assert count_chunks() == 1  # the chunks table still exists - the attack did nothing


def test_uploading_the_same_file_again_replaces_it(two_shops):
    bakery, taipei = two_shops
    save_document(bakery, "menu.pdf", ["old price RM5"], [fake_vector(0)])
    save_document(bakery, "menu.pdf", ["new price RM6", "new dish"], [fake_vector(0), fake_vector(1)])

    documents = list_documents(bakery)
    assert len(documents) == 1           # not two copies of menu.pdf
    assert documents[0]["num_chunks"] == 2
    assert count_chunks() == 2           # the old chunk is gone


def test_list_documents_shows_each_file_with_its_chunk_count(two_shops):
    bakery, taipei = two_shops
    save_document(bakery, "faq.pdf", ["a", "b", "c"], [fake_vector(0), fake_vector(1), fake_vector(2)])
    save_document(bakery, "menu.pdf", ["d"], [fake_vector(3)])

    counts = {d["filename"]: d["num_chunks"] for d in list_documents(bakery)}
    assert counts == {"faq.pdf": 3, "menu.pdf": 1}


def test_each_business_only_sees_its_own_chunks(two_shops):
    # LEARN: the most important multi-tenancy test. The SAME question vector
    # must never return the other shop's information.
    bakery, taipei = two_shops
    save_document(bakery, "faq.pdf", ["Bakery opens at 7am"], [fake_vector(0)])
    save_document(taipei, "faq.pdf", ["Taipei opens at 11am"], [fake_vector(0)])

    bakery_results = search_chunks(bakery, fake_vector(0), k=5)
    taipei_results = search_chunks(taipei, fake_vector(0), k=5)

    assert [text for text, _ in bakery_results] == ["Bakery opens at 7am"]
    assert [text for text, _ in taipei_results] == ["Taipei opens at 11am"]


def test_same_filename_in_another_business_is_not_replaced(two_shops):
    bakery, taipei = two_shops
    save_document(bakery, "menu.pdf", ["bakery menu"], [fake_vector(0)])
    save_document(taipei, "menu.pdf", ["taipei menu"], [fake_vector(1)])

    assert count_chunks(bakery) == 1
    assert count_chunks(taipei) == 1


# ---------------------------------------------------------------------------
# Free trial counters (real database: this is where the race-condition-safe SQL lives)
# ---------------------------------------------------------------------------

def test_trial_allows_only_the_limit_then_stops(clean_db):
    from app.database import create_business, get_business, use_trial

    shop = create_business("trial-shop", "Trial Shop", "hash", plan="trial")
    results = [use_trial(shop["id"], "messages_used", 3) for _ in range(5)]

    assert results == [True, True, True, False, False]
    assert get_business("trial-shop")["messages_used"] == 3


def test_active_shop_has_no_limit(clean_db):
    from app.database import create_business, use_trial

    shop = create_business("paid-shop", "Paid Shop", "hash")  # default plan = active
    assert all(use_trial(shop["id"], "messages_used", 3) for _ in range(5))


def test_activating_a_trial_shop_removes_the_limit(clean_db):
    from app.database import activate_business, create_business, use_trial

    shop = create_business("trial-shop", "Trial Shop", "hash", plan="trial")
    for _ in range(3):
        use_trial(shop["id"], "uploads_used", 3)
    assert use_trial(shop["id"], "uploads_used", 3) is False

    assert activate_business("trial-shop") is True
    assert use_trial(shop["id"], "uploads_used", 3) is True


def test_use_trial_refuses_unknown_columns(clean_db):
    import pytest

    from app.database import use_trial

    with pytest.raises(ValueError):
        use_trial(1, "admin_key_hash", 3)  # never let a name reach the SQL text unchecked


def test_demo_requests_are_saved_and_listed(clean_db):
    from app.database import list_demo_requests, save_demo_request

    save_demo_request("Mei Ling", "mei@example.com", None, "nasi-lemak-corner", "Interested!")
    rows = list_demo_requests()

    assert rows[0]["name"] == "Mei Ling" and rows[0]["business_slug"] == "nasi-lemak-corner"


# ---------------------------------------------------------------------------
# Menu (real database)
# ---------------------------------------------------------------------------

def menu_item(name, price_sen):
    return {"name": name, "price_sen": price_sen, "category": "", "description": ""}


def test_drafts_are_hidden_from_customers_until_published(clean_db):
    from app.database import create_business, list_menu, publish_menu, replace_draft_menu

    shop = create_business("menu-shop", "Menu Shop", "hash")
    replace_draft_menu(shop["id"], [menu_item("Egg tart", 320), menu_item("Kopi O", 300)])

    assert len(list_menu(shop["id"])) == 2                    # the owner sees the drafts
    assert list_menu(shop["id"], public_only=True) == []      # customers don't
    assert publish_menu(shop["id"]) == 2
    assert len(list_menu(shop["id"], public_only=True)) == 2


def test_new_drafts_replace_old_drafts_but_never_published_items(clean_db):
    from app.database import add_menu_item, create_business, list_menu, replace_draft_menu

    shop = create_business("menu-shop", "Menu Shop", "hash")
    add_menu_item(shop["id"], "Teh tarik", "", "", 350, True)   # added by hand = published
    replace_draft_menu(shop["id"], [menu_item("Old draft", 100)])
    replace_draft_menu(shop["id"], [menu_item("New draft", 200)])

    assert sorted(item["name"] for item in list_menu(shop["id"])) == ["New draft", "Teh tarik"]


def test_sold_out_items_are_hidden_from_customers(clean_db):
    from app.database import add_menu_item, create_business, list_menu, update_menu_item

    shop = create_business("menu-shop", "Menu Shop", "hash")
    item = add_menu_item(shop["id"], "Curry puff", "", "", 280, True)
    update_menu_item(shop["id"], item["id"], {"available": False})

    assert list_menu(shop["id"], public_only=True) == []


def test_a_shop_cannot_edit_or_delete_another_shops_item_idor(two_shops):
    from app.database import add_menu_item, delete_menu_item, list_menu, update_menu_item

    bakery_id, taipei_id = two_shops
    taipei_item = add_menu_item(taipei_id, "Beef noodles", "", "", 1890, True)

    # The bakery owner tries to change Taipei's item by guessing its id:
    assert update_menu_item(bakery_id, taipei_item["id"], {"price_sen": 1}) is None
    assert delete_menu_item(bakery_id, taipei_item["id"]) is False
    assert list_menu(taipei_id)[0]["price_sen"] == 1890   # untouched


def test_update_ignores_columns_that_are_not_editable(clean_db):
    from app.database import add_menu_item, create_business, update_menu_item

    shop = create_business("menu-shop", "Menu Shop", "hash")
    item = add_menu_item(shop["id"], "Egg tart", "", "", 320, True)
    updated = update_menu_item(shop["id"], item["id"], {"business_id": 999, "price_sen": 350})

    assert updated["price_sen"] == 350   # allowed change
    # business_id was silently ignored (not in the whitelist)


def test_documents_text_uses_the_full_text(clean_db):
    from app.database import create_business, get_documents_text, save_document

    shop = create_business("menu-shop", "Menu Shop", "hash")
    save_document(shop["id"], "menu.pdf", ["Egg tart RM 3.20"], [[0.1] * 768], full_text="Egg tart .... RM 3.20")

    assert "Egg tart .... RM 3.20" in get_documents_text(shop["id"])
