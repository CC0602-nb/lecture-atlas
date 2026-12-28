#!/usr/bin/env python3
"""Build an auditable VAD gap locator. Python standard library only."""
import argparse
import html
import json
import math
from pathlib import Path


def milliseconds(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("Times must be finite numbers, in seconds")
    return round(value * 1000)


def clock_ms(value):
    parts = value.strip().split(":")
    if not 1 <= len(parts) <= 3:
        raise ValueError("Use seconds, MM:SS or HH:MM:SS")
    values = [float(p) for p in parts]
    if any(not math.isfinite(v) or v < 0 for v in values):
        raise ValueError("Time must be finite and nonnegative")
    if any(v >= 60 for v in values[1:]):
        raise ValueError("Minute/second fields after ':' must be below 60")
    if any(v != int(v) for v in values[:-1]):
        raise ValueError("Only the last time field may contain fractions")
    total = 0
    for value in values:
        total = total * 60 + value
    return milliseconds(total)


def stamp(ms):
    hours, remainder = divmod(ms, 3600000)
    minutes, remainder = divmod(remainder, 60000)
    seconds, fraction = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{fraction:03d}"


def interval(start, end, duration):
    a, b = milliseconds(start), milliseconds(end)
    if not 0 <= a < b <= duration:
        raise ValueError(f"Invalid interval {start!r}-{end!r} for duration {duration / 1000}")
    return a, b


def merge(intervals):
    result = []
    for a, b in sorted(intervals):
        if result and a <= result[-1][1]:
            result[-1][1] = max(b, result[-1][1])
        else:
            result.append([a, b])
    return result


def detector_gaps(data):
    duration = milliseconds(data.get("duration"))
    if duration <= 0:
        raise ValueError("duration must be positive")
    if "speech_intervals" in data:
        if data.get("detector_covered_full_audio") is not True:
            raise ValueError("speech_intervals requires detector_covered_full_audio: true; ASR sentence gaps are not VAD gaps")
        speech = []
        for pair in data["speech_intervals"]:
            if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                raise ValueError("speech_intervals entries must be [start, end]")
            speech.append(interval(*pair, duration))
    elif "segments" in data:
        segments, speech = [], []
        for segment in data["segments"]:
            kind = segment.get("kind")
            if kind not in {"speech_candidate", "not_selected_by_vad"}:
                raise ValueError("segments must be complete detector intervals with explicit kind")
            a, b = interval(segment.get("start"), segment.get("end"), duration)
            segments.append((a, b, kind))
        cursor = 0
        for a, b, kind in sorted(segments):
            if a != cursor:
                raise ValueError("segments must cover the entire audio without overlaps or holes (millisecond precision)")
            if kind == "speech_candidate":
                speech.append((a, b))
            cursor = b
        if cursor != duration:
            raise ValueError("segments do not cover the entire audio")
    else:
        raise ValueError("Expected full detector segments or explicitly complete speech_intervals")
    gaps, cursor = [], 0
    for a, b in merge(speech):
        if cursor < a:
            gaps.append((cursor, a))
        cursor = b
    if cursor < duration:
        gaps.append((cursor, duration))
    return duration, gaps


def make_manifest(data, label, window_specs=(), context_seconds=3, review_threshold=2):
    duration, gaps = detector_gaps(data)
    context, threshold = milliseconds(context_seconds), milliseconds(review_threshold)
    if context < 0 or threshold <= 0:
        raise ValueError("context must be nonnegative and review threshold positive")
    windows = []
    for spec in window_specs:
        fields = spec.split("-")
        if len(fields) != 2:
            raise ValueError("Each --class-window must be START-END")
        a, b = map(clock_ms, fields)
        if not 0 <= a < b <= duration:
            raise ValueError(f"Class window outside recording or reversed: {spec}")
        windows.append((a, b))
    windows.sort()
    if any(windows[i][0] < windows[i - 1][1] for i in range(1, len(windows))):
        raise ValueError("Class windows may not overlap")
    whole_audio = not windows
    windows = windows or [(0, duration)]
    rows, cumulative = [], 0
    for gap_id, (a, b) in enumerate(gaps, 1):
        part = 0
        for window_id, (wa, wb) in enumerate(windows, 1):
            left, right = max(a, wa), min(b, wb)
            if left >= right:
                continue
            part += 1
            length = right - left
            row = {
                "id": len(rows) + 1, "gap_id": gap_id, "part": part,
                "window": window_id, "start_ms": left, "end_ms": right,
                "start": stamp(left), "end": stamp(right), "duration_ms": length,
                "original_start_ms": a, "original_end_ms": b,
                "original_duration_ms": b - a, "clipped": (left, right) != (a, b),
                "category": "short" if b - a < threshold else "review",
                "context_start_ms": max(0, left - context),
                "context_end_ms": min(duration, right + context),
                "cumulative_start_ms": cumulative, "cumulative_end_ms": cumulative + length,
            }
            rows.append(row)
            cumulative += length
    span = sum(b - a for a, b in windows)
    return {
        "schema_version": 1, "label": label, "duration_ms": duration,
        "scope": "whole_recording" if whole_audio else "user_supplied_windows",
        "windows_ms": windows, "review_threshold_ms": threshold, "context_ms": context,
        "warning": "未选中不等于静音；选中时长不是有效课堂时长或知识覆盖率。短间隔按未裁剪原始长度分类。",
        "stats": {
            "scope_duration_ms": span, "selected_by_vad_ms": span - cumulative,
            "not_selected_by_vad_ms": cumulative, "gap_parts": len(rows),
            "short_parts": sum(r["category"] == "short" for r in rows),
            "short_duration_ms": sum(r["duration_ms"] for r in rows if r["category"] == "short"),
        }, "gaps": rows,
    }


def plain_text(manifest):
    stats = manifest["stats"]
    scope = "整段音轨（未判定课堂边界）" if manifest["scope"] == "whole_recording" else "调用者指定区间（边界需另行核实）"
    lines = [manifest["label"], scope, manifest["warning"],
             f"范围 {stats['scope_duration_ms']/1000:.3f} 秒；未选中 {stats['not_selected_by_vad_ms']/1000:.3f} 秒，分布在 {stats['gap_parts']} 段交集中。",
             f"短间隔 {stats['short_parts']} 段，共 {stats['short_duration_ms']/1000:.3f} 秒；不是连续的一段录音。", ""]
    for r in manifest["gaps"]:
        kind = "短间隔，仍须按声音和语境判断" if r["category"] == "short" else "较长，优先复核"
        clipped = f"；跨边界，原始 {stamp(r['original_start_ms'])}–{stamp(r['original_end_ms'])}" if r["clipped"] else ""
        lines.append(f"{r['id']:04d} | {r['start']}–{r['end']} | {r['duration_ms']/1000:.3f}s | {kind}{clipped} | 前后文 {stamp(r['context_start_ms'])}–{stamp(r['context_end_ms'])}")
    return "\n".join(lines) + "\n"


def html_page(manifest):
    escaped = html.escape
    rows = []
    for r in manifest["gaps"]:
        note = "跨边界；原始 " + stamp(r["original_start_ms"]) + "–" + stamp(r["original_end_ms"]) if r["clipped"] else ""
        cells = [str(r["id"]), r["start"] + "–" + r["end"], f"{r['duration_ms']/1000:.3f}",
                 "短间隔" if r["category"] == "short" else "优先复核",
                 stamp(r["context_start_ms"]) + "–" + stamp(r["context_end_ms"]), note]
        rows.append(f'<tr data-category="{r["category"]}">' + "".join(f"<td>{escaped(c)}</td>" for c in cells) + "</tr>")
    summary = plain_text(manifest).split("\n\n", 1)[0]
    return '''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>''' + escaped(manifest["label"]) + ''' · 未选中片段</title><style>
body{font:16px/1.7 system-ui,sans-serif;background:#f5f7fa;color:#223047;margin:0;padding:24px}main{max-width:1200px;margin:auto}h1{font-size:26px}pre{white-space:pre-wrap;font:inherit;background:white;padding:18px;border-radius:12px}input,select{font:inherit;padding:8px;max-width:100%;box-sizing:border-box}label{display:inline-block;margin:8px 16px 8px 0}.scroll{overflow:auto;background:white;border-radius:10px}table{border-collapse:collapse;width:100%;font-size:14px}td,th{padding:10px;border-bottom:1px solid #dde3eb;text-align:left;white-space:nowrap}td:last-child{white-space:normal;min-width:150px}button{font:inherit;padding:6px 14px;margin-right:10px}p{color:#42516a}@media(max-width:600px){body{padding:12px}h1{font-size:22px}}
</style><main><h1>''' + escaped(manifest["label"]) + ''' · 未选中片段定位</h1><pre>''' + escaped(summary) + '''</pre>
<p>这里提供原录像时间位置，不含原声，也不判断教学价值。回听时从“前后文范围”起点开始。累计时长不是一段连续录音。</p>
<label>筛选 <select id="category"><option value="all">全部</option><option value="short">短间隔</option><option value="review">较长／优先复核</option></select></label>
<label>查找时间或编号 <input id="query" type="search" placeholder="例如 00:45:"></label><p id="count" aria-live="polite"></p>
<div class="scroll"><table><thead><tr><th>序号</th><th>录像起止</th><th>秒</th><th>类型</th><th>前后文范围</th><th>边界说明</th></tr></thead><tbody>''' + "".join(rows) + '''</tbody></table></div>
<p><button id="prev">上一页</button><button id="next">下一页</button><span id="page"></span></p></main><script>
const rows=Array.from(document.querySelectorAll('tbody tr'));let page=0;
function render(reset=false){if(reset)page=0;const category=document.getElementById('category').value,q=document.getElementById('query').value.trim();
const chosen=rows.filter(r=>(category==='all'||r.dataset.category===category)&&(!q||r.textContent.includes(q)));const pages=Math.max(1,Math.ceil(chosen.length/100));page=Math.max(0,Math.min(page,pages-1));
rows.forEach(r=>r.hidden=true);chosen.slice(page*100,(page+1)*100).forEach(r=>r.hidden=false);document.getElementById('count').textContent=`匹配 ${chosen.length} 段；每页最多 100 段`;document.getElementById('page').textContent=`第 ${page+1} / ${pages} 页`;document.getElementById('prev').disabled=page===0;document.getElementById('next').disabled=page===pages-1;}
document.getElementById('category').onchange=()=>render(true);document.getElementById('query').oninput=()=>render(true);document.getElementById('prev').onclick=()=>{page--;render()};document.getElementById('next').onclick=()=>{page++;render()};render();
</script></html>'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--label", default="课程录播")
    parser.add_argument("--class-window", action="append", default=[])
    parser.add_argument("--context-seconds", type=float, default=3)
    parser.add_argument("--review-threshold", type=float, default=2)
    parser.add_argument("--export-locator", action="store_true", help="Also export reader-facing HTML and TXT gap lists")
    parser.add_argument("--replace", action="store_true")
    args = parser.parse_args()
    try:
        data = json.loads(args.input.read_text(encoding="utf-8-sig"))
        manifest = make_manifest(data, args.label, args.class_window, args.context_seconds, args.review_threshold)
        files = {"gaps.json": json.dumps(manifest, ensure_ascii=False, indent=2)}
        if args.export_locator:
            files.update({"gaps.txt": plain_text(manifest), "gaps.html": html_page(manifest)})
        for name in files:
            target = args.output_dir / name
            if target.resolve() == args.input.resolve():
                raise ValueError("Output must not replace the input")
            if target.exists() and not args.replace:
                raise ValueError(f"Already exists: {target}. Use --replace only to rebuild this output")
        args.output_dir.mkdir(parents=True, exist_ok=True)
        for name, content in files.items():
            (args.output_dir / name).write_text(content, encoding="utf-8")
        print(json.dumps({"output_dir": str(args.output_dir.resolve()), "stats": manifest["stats"]}, ensure_ascii=False))
    except (ValueError, OSError, TypeError, KeyError) as error:
        parser.exit(2, f"Error: {error}\n")


if __name__ == "__main__":
    main()
