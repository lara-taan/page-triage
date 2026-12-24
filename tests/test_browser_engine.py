"""The web app has its own copy of the rule in JavaScript. Both versions must give the same list."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from pagetriage.playbook import review_list
from pagetriage.sample import MONTH, make_sample
from pagetriage.sources import SearchConsoleCsv
from pagetriage.table import page_month

DOCS = Path(__file__).parents[1] / "docs"
SCRIPT = """
const engine = require(process.argv[1]), text = require('fs').readFileSync(process.argv[2], 'utf8');
const rows = engine.parse(text), month = engine.fullMonths(rows).at(-1);
const list = engine.reviewList(engine.pagesOf(rows, month));
console.log(JSON.stringify([month, list.map(p => [p.site, p.page, p.missingClicks, p.reasons, p.type, p.firstStep])]));
"""

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")


@pytest.mark.parametrize("seed", range(6))
def test_python_and_browser_agree(tmp_path, seed):
    path = tmp_path / "sample.csv"
    make_sample(seed).to_csv(path, index=False)
    command = ["node", "-e", SCRIPT, str(DOCS / "js" / "engine.js"), str(path)]
    month, browser = json.loads(subprocess.run(command, capture_output=True, text=True, check=True).stdout)
    t = review_list(page_month(SearchConsoleCsv(path), MONTH))
    python = t[["site", "page", "missing_clicks", "reasons", "type", "first_step"]].values.tolist()
    assert month == MONTH and len(python) > 10
    assert browser == python


def test_the_example_in_the_web_app_is_up_to_date():
    assert make_sample().to_csv(index=False, lineterminator="\n") in (DOCS / "js" / "sample.js").read_text()
