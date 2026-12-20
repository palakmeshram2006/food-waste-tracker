"""
Food Expiry & Waste Tracker  (Phase 3: web version with all add-ons)

Run:
    pip install flask
    python app.py
Then open http://127.0.0.1:5000 in your browser.

Keep food_tracker.py and barcode.py in the same folder as this file.
"""

from datetime import date, datetime, timedelta

from flask import Flask, jsonify, redirect, render_template, request, url_for

from barcode import lookup_product_name
from food_tracker import (
    CURRENCY,
    SOON_DAYS,
    add_item,
    cost_summary,
    days_left,
    get_active_items,
    label,
    monthly_history,
    set_status,
    suggest_recipes,
    waste_report,
)

app = Flask(__name__)


def css_class(days):
    """Which colour the row gets in the table."""
    if days < 0:
        return "expired"
    if days <= SOON_DAYS:
        return "soon"
    return "fresh"


def build_chart(history, width=560, height=190, plot_h=130):
    """Turn monthly numbers into bar positions for the SVG chart."""
    top, bar_w = 22, 24
    baseline = top + plot_h
    peak = max([1] + [h["used"] for h in history] + [h["wasted"] for h in history])
    group_w = width / len(history)

    bars = []
    for index, h in enumerate(history):
        centre = group_w * index + group_w / 2
        used_h = h["used"] / peak * plot_h
        wasted_h = h["wasted"] / peak * plot_h
        bars.append(
            {
                "label": h["label"],
                "used": h["used"],
                "wasted": h["wasted"],
                "cost": h["wasted_cost"],
                "cx": round(centre, 1),
                "ux": round(centre - bar_w - 2, 1),
                "uy": round(baseline - used_h, 1),
                "uh": round(used_h, 1),
                "wx": round(centre + 2, 1),
                "wy": round(baseline - wasted_h, 1),
                "wh": round(wasted_h, 1),
            }
        )
    has_data = any(h["used"] or h["wasted"] for h in history)
    return {"bars": bars, "width": width, "height": height, "baseline": baseline, "has_data": has_data}


@app.route("/")
def home():
    items = []
    for row in get_active_items():
        d = days_left(row["expiry_date"])
        items.append(
            {
                "id": row["id"],
                "name": row["name"],
                "quantity": row["quantity"],
                "price": row["price"],
                "expiry_date": row["expiry_date"],
                "status_text": label(d),
                "css": css_class(d),
            }
        )

    used, wasted = waste_report()
    total = used + wasted
    waste_rate = round(wasted / total * 100) if total else 0
    recipes = suggest_recipes()

    return render_template(
        "index.html",
        items=items,
        urgent_count=sum(1 for i in items if i["css"] in ("soon", "expired")),
        can_cook=[r for r in recipes if r["can_cook"]],
        almost=[r for r in recipes if not r["can_cook"]],
        used=used,
        wasted=wasted,
        waste_rate=waste_rate,
        cost=cost_summary(),
        currency=CURRENCY,
        chart=build_chart(monthly_history(6)),
        error=request.args.get("error"),
    )


@app.route("/add", methods=["POST"])
def add():
    name = request.form.get("name", "").strip()
    quantity = request.form.get("quantity", "1")
    price_text = request.form.get("price", "").strip()
    expiry_text = request.form.get("expiry", "").strip()

    if not name:
        return redirect(url_for("home", error="Item name can't be empty."))

    qty = int(quantity) if quantity.isdigit() and int(quantity) > 0 else 1

    try:
        price = float(price_text) if price_text else 0.0
        if price < 0:
            raise ValueError
    except ValueError:
        return redirect(url_for("home", error="Price must be a positive number."))

    # Accept either a date (2026-12-31) or a number of days from today.
    try:
        if expiry_text.isdigit():
            expiry = date.today() + timedelta(days=int(expiry_text))
        else:
            expiry = datetime.strptime(expiry_text, "%Y-%m-%d").date()
    except ValueError:
        return redirect(url_for("home", error="Enter a valid expiry date."))

    add_item(name, qty, expiry, price)
    return redirect(url_for("home"))


@app.route("/mark/<int:item_id>/<status>", methods=["POST"])
def mark(item_id, status):
    if status in ("used", "wasted"):
        set_status(item_id, status)
    return redirect(url_for("home"))


@app.route("/api/barcode/<code>")
def barcode_lookup(code):
    """Called by static/scan.js after a barcode is typed or scanned."""
    if not (code.isdigit() and 8 <= len(code) <= 14):
        return jsonify(error="That doesn't look like a barcode (8-14 digits)."), 400
    name = lookup_product_name(code)
    if not name:
        return jsonify(error="Product not found (or you're offline). Type the name instead."), 404
    return jsonify(name=name)


if __name__ == "__main__":
    app.run(debug=True)
