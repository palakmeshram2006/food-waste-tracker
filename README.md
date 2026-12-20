# 🥗 Food Expiry & Waste Tracker

A web app that helps households use food before it expires, so less food (and money) is thrown away.

**The problem:** Households waste a lot of food simply because they forget what is in the kitchen and when it expires. This app keeps track of that for you, tells you what to use first, suggests what to cook with it, and shows how much money you waste over time.

![Pantry view](screenshots/pantry.png)

## Features

- **Pantry tracking:** add items with quantity, price and expiry date. Rows are colour-coded: green (fresh), orange (expiring soon), red (expired).
- **Use-it-first alerts:** a counter shows how many items need attention.
- **Smart recipe suggestions:** recipes are split into *Ready to cook now* and *Almost there* (for example "67%, missing potato"). Recipes that use up soon-to-expire food are ranked first, and plurals match ("Tomatoes" = "tomato").
- **Waste cost:** shows money wasted this month and all-time, based on the prices you enter.
- **Waste-over-time chart:** a 6-month used-vs-wasted bar chart, drawn as plain SVG with no chart library.
- **Barcode entry:** type a barcode number or scan it with your camera. The product name is filled in from the free [Open Food Facts](https://world.openfoodfacts.org/) database.
- **Daily email alerts:** a script emails you a list of items to use first, plus recipe ideas.
- **Command-line version:** the same core logic also runs as a text menu (`python food_tracker.py`).

![Recipes](screenshots/recipes.png)
![Waste chart](screenshots/chart.png)

## Tech stack

| Part | Technology |
|---|---|
| Language | Python 3 |
| Web framework | Flask |
| Database | SQLite (built into Python) |
| Frontend | HTML, CSS, vanilla JavaScript, SVG |
| External data | Open Food Facts API |
| Email | `smtplib` (Python standard library) |

## Project structure

```
food-waste-tracker/
├── food_tracker.py    Core logic: database, expiry maths, recipe matching, reports (+ CLI)
├── app.py             Flask web server and routes
├── barcode.py         Barcode -> product name lookup
├── send_alerts.py     Email alert script
├── templates/
│   └── index.html     The web page (Jinja template)
├── static/
│   ├── style.css      Styling
│   └── scan.js        Barcode scanning in the browser
└── requirements.txt
```

The database and logic live in one module (`food_tracker.py`) that both the web app and the email script import, so each rule (for example, what counts as "expiring soon") is written once.

## Getting started

You need Python 3.8 or newer.

```bash
git clone https://github.com/palakmeshram2006./food-waste-tracker.git
cd food-waste-tracker
pip install -r requirements.txt
python app.py
```

Then open **http://127.0.0.1:5000** in your browser. The database file (`food.db`) is created automatically on first run.

### Command-line version

```bash
python food_tracker.py
```

### Barcode scanning

Type a barcode number and click **Look up**, or click **📷 Scan** to use your camera. Camera scanning works in Chrome and Edge. In other browsers, use the typed number.

### Email alerts (optional)

Set your details as environment variables (never put passwords in the code). For Gmail, create an [App Password](https://support.google.com/accounts/answer/185833).

```powershell
# Windows PowerShell
$env:ALERT_EMAIL_TO = "you@gmail.com"
$env:SMTP_USER = "you@gmail.com"
$env:SMTP_PASSWORD = "your-16-letter-app-password"
python send_alerts.py --dry-run   # preview the email without sending
python send_alerts.py             # send it
```

On Linux/macOS use `export NAME=value` instead of `$env:NAME = "value"`. To send it every morning, schedule the script with cron or Windows Task Scheduler. If connections to port 587 are blocked on your network, set `SMTP_PORT=465`.

## How it works

1. **Storing items:** every item is a row in SQLite with its expiry date, price and status (`active`, `used` or `wasted`). Marking an item used or wasted records the date, which powers the monthly chart and cost report.
2. **Expiry status:** the app compares each expiry date with today's date and labels the item fresh, expiring soon (3 days or fewer) or expired.
3. **Recipe matching:** item names are normalised (lowercase, plurals removed) and compared with each recipe's ingredient set. Recipes are ranked by: can cook now, how many expiring items they use, then how many ingredients you own.
4. **Database upgrades:** on start-up the app checks which columns exist and adds new ones, so older databases keep working.

## Limitations and ideas for the future

- Single user, no login. It is designed to run on your own computer.
- The built-in recipe list is small. Adding more recipes means editing the `RECIPES` dictionary in `food_tracker.py`.
- Reading expiry dates from a photo (OCR) is not implemented.
- Possible next steps: user accounts, a larger recipe database, push notifications, automated tests, and deployment to a hosting service.
