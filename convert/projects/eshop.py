"""Microsoft's eShopLegacyWebForms sample: the application creates and fills its own database on first start."""
import sys

from webforms import *


def seed(run, db, folder):
    folder.mkdir(parents=True, exist_ok=True); config = folder / "seed.json"
    site(run, folder / "site", db, run.s["legacyPort"] + 9, config)
    for f in (folder / "site/Models/Infrastructure").glob("*.sql"):  # the sample's own scripts name its database
        f.write_text(f.read_text(encoding="utf-8-sig").replace("Microsoft.eShopOnContainers.Services.CatalogDb", db), encoding="utf-8")
    serve("start", config); serve("stop", config); d = checks.Db(SQL)
    empty = [t for t in d.tables(db) if not d.rows(db, t)]
    if empty or not d.tables(db): sys.exit(f"seeding failed: no rows in {empty or 'any table'} of {db}")


def app_facts(run, tool): return ["It is a product catalog without sign-in. The rows come from its own first start."]
