"""週次まとめ下書きの「数字と曜日」をプログラムで確定させる（weekly-draft.yml から使う）。

AIに足し算や曜日の判断を任せると間違えるため（2026-12-23 に過去の下書きを照合して判明）、
1. facts_text()  … 正しい日数・合計・曜日を先に計算し、AIに渡す
2. fix_draft()   … 出来上がった下書きの数字と曜日を計算結果で上書きする
"""
import os
import re
from datetime import date, timedelta

import update_monthly_summary as ums

WEEKDAYS = "月火水木金土日"


def label(d):
    return f"{d:%m/%d}（{WEEKDAYS[d.weekday()]}）"


def _hms(sec):
    return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def _avg_hr(path):
    with open(path, encoding="utf-8") as f:
        m = re.search(r"平均心拍数\s*[：:]\s*(\d+)", f.read())
    return int(m.group(1)) if m else None


def week_facts(sunday, logs_dir=None):
    """日曜日付で終わる1週間の実績。距離の入っていないログは走行に数えない（README・統計と同じ基準）。"""
    logs_dir = logs_dir or ums.LOGS_DIR
    monday = sunday - timedelta(days=6)
    runs = [r for r in ums.collect_runs(logs_dir) if monday <= r["date"] <= sunday]
    for r in runs:
        r["hr"] = _avg_hr(os.path.join(logs_dir, r["fname"]))
    run_days = {r["date"] for r in runs}
    sec = sum(r["sec"] for r in runs)
    days = f"{len(run_days)}日"
    if len(runs) > len(run_days):
        days += f"（{len(runs)}回）"
    rows = []
    for r in runs:
        parts = [f"{r['km']:.2f}km"]
        if r["sec"]:
            parts.append(_hms(r["sec"]))
        if r["hr"]:
            parts.append(f"心拍{r['hr']}拍")
        rows.append(f"{label(r['date'])}　{'｜'.join(parts)}")
    km = sum(r["km"] for r in runs)
    return {
        "sunday": sunday,
        "days": days,
        "km": f"約{ums.round_km(km)}km",
        "time": f"約{sec // 3600}時間{sec % 3600 // 60}分",
        "rows": rows,
        "total": f"{km:.2f}km",
        "rest": [label(monday + timedelta(days=i)) for i in range(7)
                 if monday + timedelta(days=i) not in run_days],
    }


def facts_text(f):
    return "\n".join([
        "## 確定した数字（プログラムで計算済み）",
        "日数・合計・曜日は自分で数えたり計算したりせず、必ず下の値をそのまま使う。"
        "リード文や感想の中で日数や曜日に触れるときも同じ。",
        f"- 走った日数：{f['days']}",
        f"- 週間走行距離：{f['km']}",
        f"- 週間走行時間：{f['time']}",
        f"- 走らなかった日：{'、'.join(f['rest']) or 'なし'}",
        "- 走った記録：",
        *[f"  - {r}" for r in f["rows"]],
        f"  - 今週の合計：{f['total']}",
    ])


def _fix_weekdays(text, sunday):
    def repl(m):
        year, mo, day = m.group(1), int(m.group(2)), int(m.group(3))
        years = [int(year)] if year else [sunday.year - 1, sunday.year, sunday.year + 1]
        candidates = []
        for y in years:
            try:
                candidates.append(date(y, mo, day))
            except ValueError:
                pass
        if not candidates:
            return m.group(0)
        d = min(candidates, key=lambda c: abs((c - sunday).days))  # 年なしの日付は週に一番近い年とみなす
        return m.group(0)[:-1] + WEEKDAYS[d.weekday()]

    return re.sub(r"(?<![\d/])(?:(\d{4})/)?(\d{1,2})/(\d{1,2})[（(][月火水木金土日](?=[）)・曜])", repl, text)


ROW_RE = re.compile(r"^\W*\d{1,2}/\d{1,2}[（(].*km.*$")
TOTAL_RE = re.compile(r"(今週の合計\W*)[\d.]+\s*km")


def fix_draft(text, f):
    """下書きの数字と曜日を正しい値にそろえる。(直した下書き, 知らせたいことのリスト) を返す。"""
    notes = []

    # サマリの3行
    for name, value in [("走った日数", f["days"]), ("週間走行距離", f["km"]), ("週間走行時間", f["time"])]:
        pattern = re.compile(rf"^(\s*[-*]\s*\**{name}\**\s*[：:]\s*\**\s*)(.*?)(\**\s*)$", re.M)
        m = pattern.search(text)
        if not m:
            notes.append(f"⚠️ 「{name}」の行が見つからず確認できません")
        elif m.group(2) != value:
            notes.append(f"修正 {name}：{m.group(2)} → {value}")
            text = text[:m.start(2)] + value + text[m.end(2):]

    # 「先週のまとめ」の一覧（最初の記録の行〜最後の記録の行）と合計
    lines = text.split("\n")
    total_at = next((i for i, l in enumerate(lines) if TOTAL_RE.search(l)), None)
    if total_at is None:
        notes.append("⚠️ 「今週の合計」の行が見つからず確認できません")
    else:
        fixed = TOTAL_RE.sub(lambda m: m.group(1) + f["total"], lines[total_at])
        if fixed != lines[total_at]:
            notes.append(f"修正 {lines[total_at].strip()} → {f['total']}")
            lines[total_at] = fixed
        start = total_at
        while start > 0 and (not lines[start - 1].strip() or ROW_RE.match(lines[start - 1])):
            start -= 1
        at = [i for i in range(start, total_at) if lines[i].strip()]
        if not at:
            notes.append("⚠️ 日ごとの一覧が見つからず確認できません")
        else:
            old = [lines[i] for i in at]
            # 行頭の「- 」と行末の改行用スペースは元の書き方に合わせる
            head = re.match(r"^\s*(?:[-*]\s+)?", old[0]).group(0)
            tail = re.search(r"\s*$", old[0]).group(0)
            new = [head + r + tail for r in f["rows"]]
            if [l.strip() for l in old] != [l.strip() for l in new]:
                notes.append("修正 日ごとの一覧を計算結果にそろえました")
                lines[at[0]:at[-1] + 1] = new
        text = "\n".join(lines)

    fixed = _fix_weekdays(text, f["sunday"])
    if fixed != text:
        notes.append("修正 曜日の間違いを直しました")
    return fixed, notes
