"""
Barcode -> product name lookup using the free Open Food Facts database.
No account or API key needed. Needs an internet connection.
"""

import json
import urllib.error
import urllib.request

API_URL = "https://world.openfoodfacts.org/api/v2/product/{code}.json?fields=product_name,generic_name"


def lookup_product_name(code):
    """Return the product name for a barcode, or None if not found / offline."""
    request = urllib.request.Request(
        API_URL.format(code=code),
        # Open Food Facts asks every app to identify itself.
        headers={"User-Agent": "FoodExpiryTracker/1.0 (student project)"},
    )
    try:
        with urllib.request.urlopen(request, timeout=6) as response:
            data = json.load(response)
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None

    if data.get("status") != 1:
        return None
    product = data.get("product", {})
    name = (product.get("product_name") or product.get("generic_name") or "").strip()
    return name or None
