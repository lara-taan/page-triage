"""Made-up websites for the demo and the tests. No number in here comes from a real page."""

import numpy as np
import pandas as pd

from pagetriage.months import days_in

MONTH = "2026-05"
SITES = {
    "slow-kitchen.example": ["sourdough-starter", "cast-iron-care", "lentil-soup", "knife-sharpening", "cold-brew",
                             "pickled-onions", "sheet-pan-dinners", "rice-ratios", "miso-guide", "oat-pancakes"],
    "trail-notes.example": ["packing-list", "water-filters", "boot-sizing", "day-hikes", "tent-repair",
                            "map-reading", "layering-guide", "camp-coffee", "blister-care", "headlamps"],
    "tiny-garden.example": ["balcony-tomatoes", "compost-basics", "seed-starting", "herb-pots", "slug-control",
                            "winter-lettuce", "watering-plan", "soil-mix", "bee-plants", "pruning-roses"],
}  # fmt: skip
ENDINGS = ["", "-for-beginners", "-mistakes"]

# What changes after the turning point: (share of views kept, share of click rate kept, places lost)
STORIES = {
    "steady": (1.0, 1.0, 0.0),
    "growing": (1.3, 1.05, -0.5),
    "quiet week": (0.8, 0.95, 0.3),
    "losing its place": (0.45, 0.45, 4.5),
    "shown less": (0.28, 0.95, 0.3),
    "shown but not clicked": (1.0, 0.22, 0.4),
    "nearly gone": (0.03, 0.5, 1.0),
    "spike": (1.0, 1.0, 0.0),
}
USUAL = ["steady"] * 11 + ["growing"] * 4 + ["quiet week"] * 4
FADES = ["losing its place"] * 3 + ["shown less"] * 3 + ["shown but not clicked"] * 2 + ["nearly gone", "spike"]


def make_sample(seed: int = 7) -> pd.DataFrame:
    """Three small websites, 90 pages, one month of days. On the last site most pages fade together."""
    rng = np.random.default_rng(seed)
    days = days_in(MONTH)
    rows = []
    for number, (site, topics) in enumerate(SITES.items()):
        slugs = [topic + ending for topic in topics for ending in ENDINGS]
        if number < 2:
            stories = FADES + list(rng.choice(USUAL, len(slugs) - len(FADES)))
        else:
            stories = ["shown less"] * 16 + list(rng.choice(USUAL, len(slugs) - 16))
        for slug, story in zip(slugs, rng.permutation(stories), strict=True):
            views_kept, rate_kept, places = STORIES[story]
            views = rng.lognormal(5.6, 0.7)
            position = rng.uniform(2, 12)
            rate = 0.22 / position**0.8
            turn, spike = rng.integers(10, 16), rng.integers(4, 14)
            for day in range(1, days + 1):
                after = day > turn
                todays_views = rng.poisson(views * (views_kept if after else 1) * rng.uniform(0.85, 1.15))
                todays_rate = rate * (rate_kept if after else 1)
                if story == "spike" and day == spike:
                    todays_views, todays_rate = todays_views * 12, todays_rate * 1.5
                if todays_views == 0:
                    continue  # like Search Console: no row for a day without impressions
                rows.append(
                    {
                        "page": f"https://{site}/{slug}",
                        "date": f"{MONTH}-{day:02d}",
                        "clicks": rng.binomial(todays_views, min(todays_rate, 1)),
                        "impressions": todays_views,
                        "position": round(max(1, position + (places if after else 0) + rng.normal(0, 0.3)), 1),
                    }
                )
    return pd.DataFrame(rows)
