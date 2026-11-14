"""Derive explicit blank-line intervals from adjacent measured vocal boundaries."""
import math


def merge_instrumentals(prepared, vocals, duration):
    aligned = iter(vocals)
    rows = [dict(row, start=row.get("start") if row.get("instrumental_start_manual") else None,
                 end=row.get("end") if row.get("instrumental_end_manual") else None,
                 review=True, confidence=0,
                 note="伴奏区間未確定") if row.get("instrumental") else next(aligned)
            for row in prepared]
    for index, row in enumerate(rows):
        if not row.get("instrumental"):
            continue
        before = next((r for r in reversed(rows[:index]) if not r.get("instrumental")), None)
        after = next((r for r in rows[index + 1:] if not r.get("instrumental")), None)
        start = row.get("start") if row.get("instrumental_start_manual") else before.get("end") if before is not None else 0
        end = row.get("end") if row.get("instrumental_end_manual") else after.get("start") if after is not None else duration
        if (all(isinstance(t, (int, float)) and not isinstance(t, bool) and math.isfinite(t)
                for t in (start, end)) and 0 <= start < end <= duration):
            row.update(start=start, end=end, review=False,
                       note="伴奏時刻を手動設定" if row.get("instrumental_start_manual") or row.get("instrumental_end_manual")
                       else "前後の歌唱時刻から求めた伴奏区間")
    return rows
