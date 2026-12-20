"""
Food Expiry & Waste Tracker - core logic + command-line version.

The web app (app.py) and the email script (send_alerts.py) both import
the database and logic functions from this file.

Run the command-line version:  python food_tracker.py
Needs only Python 3.8+ (no installs).
"""

import sqlite3
from datetime import date, datetime, timedelta

DB_FILE = "food.db"
SOON_DAYS = 3  # items expiring within this many days are "expiring soon"
CURRENCY = "₹"

# A tiny recipe book: recipe name -> ingredients it needs.
# Add your own! This powers the "what can I cook?" feature.
RECIPES = {
    "Veg Omelette": {"egg", "onion", "tomato"},
    "Paneer Bhurji": {"paneer", "onion", "tomato"},
    "Milk Shake": {"milk", "banana"},
    "Fruit Salad": {"banana", "apple"},
    "Bread Toast": {"bread", "butter"},
    "Cheese Toast": {"bread", "cheese"},
    "Egg Sandwich": {"egg", "bread"},
    "Curd Rice": {"curd", "rice"},
    "Aloo Sabzi": {"potato", "onion", "tomato"},
    "Dal Tadka": {"dal", "onion", "tomato"},
    "Vegetable Pulao": {"rice", "onion", "carrot", "pea"},
}


# ---------- Database ----------
def get_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """CREATE TABLE IF NOT EXISTS items (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               name TEXT NOT NULL,
               quantity INTEGER NOT NULL DEFAULT 1,
               expiry_date TEXT NOT NULL,
               status TEXT NOT NULL DEFAULT 'active',  -- active / used / wasted
               price REAL NOT NULL DEFAULT 0,          -- total price paid
               closed_on TEXT                          -- date marked used/wasted
           )"""
    )
    # Upgrade databases created by Phase 1/2 (they lack the two new columns).
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(items)")}
    if "price" not in columns:
        conn.execute("ALTER TABLE items ADD COLUMN price REAL NOT NULL DEFAULT 0")
    if "closed_on" not in columns:
        conn.execute("ALTER TABLE items ADD COLUMN closed_on TEXT")
    return conn


def add_item(name, quantity, expiry, price=0.0):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO items (name, quantity, expiry_date, price) VALUES (?, ?, ?, ?)",
            (name.strip().lower(), quantity, expiry.isoformat(), price),
        )


def get_active_items():
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM items WHERE status = 'active' ORDER BY expiry_date"
        ).fetchall()


def set_status(item_id, status):
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE items SET status = ?, closed_on = ? WHERE id = ? AND status = 'active'",
            (status, date.today().isoformat(), item_id),
        )
        return cur.rowcount > 0


# ---------- Logic ----------
def days_left(expiry_text):
    expiry = datetime.strptime(expiry_text, "%Y-%m-%d").date()
    return (expiry - date.today()).days


def label(days):
    if days < 0:
        return f"EXPIRED {-days} day(s) ago"
    if days == 0:
        return "expires TODAY"
    if days <= SOON_DAYS:
        return f"expiring soon ({days} day(s) left)"
    return f"fresh ({days} days left)"


def normalize(name):
    """Make 'Tomatoes', 'tomato ' and 'TOMATO' all match: 'tomato'."""
    name = name.strip().lower()
    if name.endswith("ies") and len(name) > 4:
        return name[:-3] + "y"
    if name.endswith("oes") and len(name) > 4:
        return name[:-2]
    if name.endswith("s") and not name.endswith("ss") and len(name) > 3:
        return name[:-1]
    return name


def suggest_recipes(min_coverage=0.5):
    """
    Smarter recipe matching. Returns a list of dicts, best first:
      name, have (ingredients you own), missing, coverage (% you own),
      saves (how many soon-to-expire items it uses), can_cook (nothing missing).
    Recipes you can cook right now come first, then those that use up
    expiring food, then the ones where you own the most ingredients.
    """
    items = [i for i in get_active_items() if days_left(i["expiry_date"]) >= 0]
    have = {normalize(i["name"]) for i in items}
    urgent = {normalize(i["name"]) for i in items if days_left(i["expiry_date"]) <= SOON_DAYS}

    results = []
    for recipe, ingredients in RECIPES.items():
        needed = {normalize(n) for n in ingredients}
        got = needed & have
        coverage = len(got) / len(needed)
        if not got or coverage < min_coverage:
            continue
        results.append(
            {
                "name": recipe,
                "have": sorted(got),
                "missing": sorted(needed - have),
                "coverage": round(coverage * 100),
                "saves": len(needed & urgent),
                "can_cook": not (needed - have),
            }
        )
    results.sort(key=lambda r: (r["can_cook"], r["saves"], r["coverage"]), reverse=True)
    return results


def waste_report():
    """(items used, items wasted) of all time."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT status, SUM(quantity) AS total FROM items "
            "WHERE status IN ('used','wasted') GROUP BY status"
        ).fetchall()
    totals = {r["status"]: r["total"] for r in rows}
    return totals.get("used", 0), totals.get("wasted", 0)


def cost_summary():
    """Money wasted this month and all-time, plus the value of food you used."""
    this_month = date.today().strftime("%Y-%m")
    with get_connection() as conn:
        row = conn.execute(
            """SELECT
                 COALESCE(SUM(CASE WHEN status = 'wasted' THEN price END), 0) AS wasted_total,
                 COALESCE(SUM(CASE WHEN status = 'wasted'
                                    AND substr(closed_on, 1, 7) = ? THEN price END), 0) AS wasted_month,
                 COALESCE(SUM(CASE WHEN status = 'used' THEN price END), 0) AS used_total
               FROM items""",
            (this_month,),
        ).fetchone()
    return {
        "wasted_total": round(row["wasted_total"], 2),
        "wasted_month": round(row["wasted_month"], 2),
        "used_total": round(row["used_total"], 2),
    }


def monthly_history(months=6):
    """Used vs wasted per month for the last `months` months (oldest first)."""
    year, month = date.today().year, date.today().month
    keys = []
    for _ in range(months):
        keys.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    keys.reverse()

    with get_connection() as conn:
        rows = conn.execute(
            """SELECT substr(closed_on, 1, 7) AS month, status,
                      SUM(quantity) AS qty, SUM(price) AS cost
               FROM items
               WHERE status IN ('used', 'wasted') AND closed_on IS NOT NULL
               GROUP BY month, status"""
        ).fetchall()
    data = {(r["month"], r["status"]): r for r in rows}

    history = []
    for key in keys:
        used, wasted = data.get((key, "used")), data.get((key, "wasted"))
        history.append(
            {
                "month": key,
                "label": datetime.strptime(key, "%Y-%m").strftime("%b"),
                "used": used["qty"] if used else 0,
                "wasted": wasted["qty"] if wasted else 0,
                "wasted_cost": round(wasted["cost"], 2) if wasted else 0,
            }
        )
    return history


# ---------- Command-line menu ----------
def ask_date(prompt):
    while True:
        text = input(prompt).strip()
        # shortcut: a plain number means "this many days from today"
        if text.isdigit():
            return date.today() + timedelta(days=int(text))
        try:
            return datetime.strptime(text, "%Y-%m-%d").date()
        except ValueError:
            print("  Enter a date like 2026-12-31, or a number of days like 5.")


def ask_int(prompt, default=1):
    text = input(prompt).strip()
    return int(text) if text.isdigit() and int(text) > 0 else default


def ask_float(prompt, default=0.0):
    try:
        value = float(input(prompt).strip())
        return value if value >= 0 else default
    except ValueError:
        return default


def action_add():
    name = input("Item name (e.g. milk): ").strip()
    if not name:
        print("  Name can't be empty.")
        return
    qty = ask_int("Quantity [1]: ")
    price = ask_float(f"Total price paid in {CURRENCY} (optional) [0]: ")
    expiry = ask_date("Expiry date (YYYY-MM-DD) or days from today: ")
    add_item(name, qty, expiry, price)
    print(f"  Added {qty} x {name.lower()}, expires {expiry}.")


def action_list():
    items = get_active_items()
    if not items:
        print("  Your pantry is empty. Add something first!")
        return
    print(f"\n  {'ID':<4}{'ITEM':<16}{'QTY':<5}{'EXPIRY':<12}STATUS")
    for i in items:
        d = days_left(i["expiry_date"])
        print(f"  {i['id']:<4}{i['name']:<16}{i['quantity']:<5}{i['expiry_date']:<12}{label(d)}")


def action_alerts():
    urgent = [i for i in get_active_items() if days_left(i["expiry_date"]) <= SOON_DAYS]
    if not urgent:
        print("  Nothing is about to expire. 👍")
        return
    print("  Use these first:")
    for i in urgent:
        print(f"   - {i['name']}: {label(days_left(i['expiry_date']))}")


def action_mark(status):
    action_list()
    text = input("Enter the item ID: ").strip()
    if text.isdigit() and set_status(int(text), status):
        print(f"  Marked as {status}.")
    else:
        print("  No active item with that ID.")


def action_recipes():
    results = suggest_recipes()
    if not results:
        print("  No recipe matches yet. Add more ingredients.")
        return
    for r in results:
        note = f"  (saves {r['saves']} expiring item(s)!)" if r["saves"] else ""
        if r["can_cook"]:
            print(f"   - {r['name']}: you have everything{note}")
        else:
            print(f"   - {r['name']}: {r['coverage']}% - missing {', '.join(r['missing'])}{note}")


def action_report():
    used, wasted = waste_report()
    total = used + wasted
    if total == 0:
        print("  No history yet. Mark items as used or wasted.")
        return
    cost = cost_summary()
    print(f"  Used: {used}   Wasted: {wasted}   Waste rate: {wasted / total:.0%}")
    print(f"  Money wasted this month: {CURRENCY}{cost['wasted_month']:.2f}   "
          f"all-time: {CURRENCY}{cost['wasted_total']:.2f}")


MENU = """
===== Food Expiry & Waste Tracker =====
 1. Add item          5. Mark item as WASTED
 2. View pantry       6. What can I cook?
 3. Expiry alerts     7. Waste report
 4. Mark item USED    0. Exit
"""


def main():
    actions = {
        "1": action_add,
        "2": action_list,
        "3": action_alerts,
        "4": lambda: action_mark("used"),
        "5": lambda: action_mark("wasted"),
        "6": action_recipes,
        "7": action_report,
    }
    while True:
        print(MENU)
        choice = input("Choose: ").strip()
        if choice == "0":
            print("Bye!")
            break
        action = actions.get(choice)
        if action:
            action()
        else:
            print("  Please pick a number from the menu.")


if __name__ == "__main__":
    main()
