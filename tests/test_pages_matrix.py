"""Regression checks for static map/landing consistency (stdlib only)."""
import json
import tempfile
import unittest
from pathlib import Path

from scripts.build_pages import LANDING, kriss_snapshot_caveat, landing_stats, read_matrix

ROOT = Path(__file__).resolve().parents[1]
MAPS = {key: ROOT / "docs" / key for key in ("scisci", "kriss")}


class PagesMatrixTest(unittest.TestCase):
    def test_counts_include_other_and_use_weighted_off_diagonal(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "cluster_map.html"
            payload = {"matrix": {"A": {"A": 10, "기타": 2},
                                  "기타": {"A": 3, "기타": 5}},
                       "domOrder": ["A", "기타"], "matMeta": {"total": 20}}
            p.write_text("const D=" + json.dumps(payload) + ";", encoding="utf-8")
            _, total, cross = read_matrix(p)
            self.assertEqual((total, cross), (20, 5))

    def test_published_landing_matches_maps(self):
        stats = landing_stats(MAPS)
        text = (ROOT / "docs/index.html").read_text(encoding="utf-8")
        expected = LANDING.format(cards="", **stats)
        expected_lede = expected.split('<p class="lede">')[2].split("</p>")[0]
        actual_lede = text.split('<p class="lede">')[2].split("</p>")[0]
        self.assertEqual(actual_lede, expected_lede)
        self.assertIn(stats["kriss_caveat"], text)

    def test_landing_uses_new_artifact_not_cached_percent(self):
        with tempfile.TemporaryDirectory() as folder:
            sci = Path(folder)
            matrix = {"A": {"A": 6, "B": 2}, "B": {"A": 2, "B": 0}}
            payload = {"matrix": matrix, "domOrder": ["A", "B"],
                       "matMeta": {"total": 10, "intraPct": 99}}
            (sci / "cluster_map.html").write_text(
                "const D=" + json.dumps(payload) + ";", encoding="utf-8")
            stats = landing_stats({**MAPS, "scisci": sci})
            self.assertEqual(stats["scisci_pct"], "40.00")
            self.assertIn("<b>40.00%</b>", LANDING.format(cards="", **stats))

    def test_known_kriss_caveat_requires_exact_anchor(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "cluster_map.html"
            row = {"c": 0, "label": "대중교통 시스템 개선", "size": 478,
                   "top": [{"id": "W591077760"}]}
            def write():
                p.write_text("const D=" + json.dumps({"clusters":[row]}) + ";",
                             encoding="utf-8")
            write()
            self.assertIn("출처 식별 오류가 확인된 정제 재구축 전", kriss_snapshot_caveat(p))
            row["size"] = 477
            write()
            self.assertEqual(kriss_snapshot_caveat(p), "")

    def test_inconsistent_total_fails_loudly(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "cluster_map.html"
            p.write_text('const D={"matrix":{"A":{"A":7}},'
                         '"domOrder":["A"],"matMeta":{"total":8}};', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "inconsistent total"):
                read_matrix(p)


if __name__ == "__main__":
    unittest.main()
