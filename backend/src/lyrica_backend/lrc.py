"""LRC export, independent of the future alignment engine."""

import math
from decimal import Decimal, ROUND_HALF_UP


def render_lrc(lines: list[dict], include_line_ends: bool = False) -> str:
    if isinstance(lines, list):
        # Unknown instrumental bounds must not prevent valid vocal output or get a dummy time.
        lines = [dict(line, text="") if isinstance(line, dict) and line.get("instrumental") else line
                 for line in lines if not (isinstance(line, dict) and line.get("instrumental")
                                          and line.get("start") is None)]
    if not isinstance(include_line_ends, bool):
        raise ValueError("include_line_ends must be a boolean")
    if include_line_ends:
        # Validate starts and original text before inserting measured end markers.
        render_lrc(lines)
        expanded = []
        for index, line in enumerate(lines):
            end = line.get("end")
            expanded.append(line)
            if line.get("instrumental"):
                continue
            # Older workspaces and unaligned lines may have no measured ending.
            # Keep their start lyric usable without inventing a vocal ending.
            if end is None:
                continue
            if (isinstance(end, bool) or not isinstance(end, (int, float))
                    or not math.isfinite(end) or not line["start"] < end <= 86400):
                raise ValueError(f"{index + 1}行目の終了時刻が不正です。終了欄を修正してください")
            next_start = lines[index + 1]["start"] if index + 1 < len(lines) else None
            # Never clear the following lyric when vocals overlap or touch.
            if next_start is None or end < next_start:
                expanded.append({"start": end, "text": ""})
        return render_lrc(expanded)
    if not isinstance(lines, list) or not lines:
        raise ValueError("lines must be a non-empty list")
    output = []
    previous = -1.0
    for line in lines:
        if not isinstance(line, dict):
            raise ValueError("each line must be an object")
        start, text = line.get("start"), line.get("text")
        if isinstance(start, bool) or not isinstance(start, (int, float)):
            raise ValueError("start must be a number")
        if not math.isfinite(start) or not 0 <= start <= 86400:
            raise ValueError("start must be between 0 and 86400 seconds")
        if start < previous:
            raise ValueError("timestamps must be in ascending order")
        if not isinstance(text, str) or any(char in text for char in "\r\n\x00"):
            raise ValueError("text must be a single line without NUL characters")
        # Decimal avoids binary float rounding errors at centisecond boundaries.
        centiseconds = int((Decimal(str(start)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        minutes, remainder = divmod(centiseconds, 6000)
        seconds, fraction = divmod(remainder, 100)
        rendered = f"[{minutes:02d}:{seconds:02d}.{fraction:02d}]{text}"
        if text or not output or output[-1] != rendered:
            output.append(rendered)
        previous = start
    return "\n".join(output) + "\n"
