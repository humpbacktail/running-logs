"""scripts/weekly_facts.py のテスト。2026-12-20 の下書きで実際に起きた間違いを再現して確かめる。"""
import os
import sys
import tempfile
import unittest
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import weekly_facts as wf  # noqa: E402

LOGS = {
    "2026-12-13-01": ("8.09km", "0:55:43", 133),   # 前の週
    "2026-12-15-01": ("5.04km", "0:33:29", 132),
    "2026-12-17-01": ("7.23km", "0:45:19", 138),
    "2026-12-19-01": ("11.11km", "1:15:19", 132),
    "2026-12-20-01": ("6.09km", "0:43:53", 132),
    "2026-12-21-01": ("6.14km", "0:37:35", 144),   # 次の週
}

DRAFT = """# 【ラン日誌】外苑を開拓した週（12/14-12/20）

## 📊 先週のサマリ

- **走った日数**：3日
- **週間走行距離**：約29.4km
- **週間走行時間**：約2時間42分
- **今週のハイライト**：東京体育館ランステ200円の衝撃

### 12/17（水）外苑開拓

本文はそのまま。1/2（半分）も変えない。

## 先週のまとめ

12/15（火）　5.04km｜0:33:29｜心拍132拍
12/17（水）　7.23km｜0:45:19｜心拍138拍
12/19（金）　11.11km｜1:15:19｜心拍132拍
**今週の合計：23.38km**

感想。

- **2027/01/31（土） 新宿シティハーフ**
- 04/18（土・祝）かすみがうら
"""


class WeeklyFactsTest(unittest.TestCase):
    def facts(self, logs=LOGS, sunday=date(2026, 12, 20)):
        with tempfile.TemporaryDirectory() as d:
            for name, (km, time, hr) in logs.items():
                with open(os.path.join(d, f"{name}.md"), "w", encoding="utf-8") as f:
                    f.write(f"- 距離：{km}\n- 時間：{time}\n- 平均心拍数：{hr}拍/分\n- 使用シューズ：x\n")
            return wf.week_facts(sunday, d)

    def test_facts(self):
        f = self.facts()
        self.assertEqual((f["days"], f["km"], f["time"], f["total"]), ("4日", "約29.5km", "約3時間18分", "29.47km"))
        self.assertEqual(f["rest"], ["12/14（月）", "12/16（水）", "12/18（金）"])
        self.assertIn("12/17（木）　7.23km｜0:45:19｜心拍138拍", wf.facts_text(f))

    def test_two_runs_a_day_and_log_without_distance(self):
        f = self.facts({**LOGS, "2026-12-17-02": ("3.00km", "", ""), "2026-12-18-01": ("", "", "")})
        self.assertEqual(f["days"], "4日（5回）")
        self.assertIn("12/17（木）　3.00km", f["rows"])

    def test_fix_draft(self):
        f = self.facts()
        out, notes = wf.fix_draft(DRAFT, f)
        self.assertIn("- **走った日数**：4日\n- **週間走行距離**：約29.5km\n- **週間走行時間**：約3時間18分\n", out)
        self.assertIn("### 12/17（木）外苑開拓", out)
        self.assertIn("\n".join(f["rows"]) + "\n**今週の合計：29.47km**", out)
        self.assertIn("2027/01/31（日）", out)
        self.assertIn("04/18（日・祝）", out)  # 年なし＝近い方の2027年
        self.assertIn("本文はそのまま。1/2（半分）も変えない。", out)
        self.assertFalse([n for n in notes if "⚠️" in n])
        self.assertEqual(wf.fix_draft(out, f), (out, []))  # 正しい下書きは一切変えない

    def test_year_boundary(self):
        out, _ = wf.fix_draft("### 12/31（水）\n### 01/02（金）", self.facts({}, date(2027, 1, 3)))
        self.assertEqual(out, "### 12/31（木）\n### 01/02（土）")

    def test_missing_lines_are_reported_not_broken(self):
        out, notes = wf.fix_draft("本文だけ", self.facts())
        self.assertEqual(out, "本文だけ")
        self.assertEqual(len(notes), 4)


if __name__ == "__main__":
    unittest.main()
