"""Extract timestamped course audio and candidate slide frames without printing media URLs."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import time
import urllib.error
import wave

from media_io import RangeReader, write_png


def file_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def seconds(value, time_base):
    return float(value * time_base) if value is not None else None


def extract(args):
    import av
    import numpy as np

    av.logging.set_level(-8)
    started = time.monotonic()
    destination = Path(args.output).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    report_path = destination / "report.json"
    report = {
        "ok": False, "complete": False, "media_index": args.media,
        "manifest": str(args.manifest.resolve()), "manifest_sha256": file_hash(args.manifest),
        "requested_start_seconds": args.start, "requested_duration_seconds": args.seconds,
        "frame_interval_seconds": args.frame_interval, "candidate_frames": [],
        "range_block_mib": getattr(args, "range_block_mib", 1),
        "change_threshold": args.change_threshold,
        "local_source": str(args.local_source.resolve()) if args.local_source else None,
        "local_source_sha256": file_hash(args.local_source) if args.local_source else None,
        "frame_sampling_limitations": "Keyframes sampled no more often than the specified interval; brief slides and small changes may be missed. Candidate frames are not a verified slide deck.",
    }
    if report_path.exists():
        prior = json.loads(report_path.read_text(encoding="utf-8"))
        matches = all(prior.get(key) == report.get(key) for key in (
            "manifest_sha256", "media_index", "requested_start_seconds", "requested_duration_seconds", "frame_interval_seconds",
            "change_threshold", "local_source", "local_source_sha256"))
        if prior.get("complete") and matches and (destination / "audio.wav").exists():
            return {"ok": True, "complete": True, "already_complete": True, "report_path": str(report_path)}
        if not matches:
            raise ValueError("Output directory belongs to a different extraction")
    reader = None
    out_audio = None
    source_end = None
    try:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
        options = [item for item in manifest["media"] if item.get("index") == args.media]
        if len(options) != 1:
            raise ValueError("Media index is not unique")
        media = options[0]
        if args.local_source:
            source = str(args.local_source.resolve())
            report["local_source"] = source
        else:
            if media.get("status") != 206:
                raise ValueError("Manifest does not describe a successful media delivery")
            reader = RangeReader(media["url"], media.get("content_range"), budget=args.max_mib * 1024 * 1024, proxy=getattr(args, "proxy", None))
            reader.block_size = getattr(args, "range_block_mib", 1) * 1024 * 1024
            source = reader
        with av.open(source, mode="r", format="mp4", buffer_size=65536) as container:
            audio_stream = next(iter(container.streams.audio), None)
            video_stream = next(iter(container.streams.video), None)
            if audio_stream is None or video_stream is None:
                raise ValueError("Both audio and video streams are required")
            origin = container.start_time / av.time_base if container.start_time is not None else 0.0
            duration = container.duration / av.time_base if container.duration is not None else media.get("duration")
            if duration is None or not math.isfinite(duration):
                raise ValueError("Unknown source duration")
            end = min(duration, args.start + args.seconds) if args.seconds is not None else duration
            if not args.start < end:
                raise ValueError("Requested window is outside source")
            report.update({
                "source_duration_seconds": duration, "source_timeline_origin_seconds": origin,
                "audio_stream_start_seconds": seconds(audio_stream.start_time, audio_stream.time_base),
                "video_stream_start_seconds": seconds(video_stream.start_time, video_stream.time_base),
                "audio_stream_duration_seconds": seconds(audio_stream.duration, audio_stream.time_base),
                "video_stream_duration_seconds": seconds(video_stream.duration, video_stream.time_base),
                "window_start_seconds": args.start, "window_end_seconds": end,
                "media_name": manifest.get("name"), "activity": manifest.get("activity"),
            })
            rate = 16000
            expected = round((end - args.start) * rate)
            position = 0
            genuine_samples = 0
            gap_samples = 0
            overlap_samples = 0
            gap_events = []
            overlap_events = []
            last_audio_end = None
            first_audio_start = None
            squared_sum = 0.0
            peak = 0
            audio_path = destination / "audio.partial.wav"
            out_audio = wave.open(str(audio_path), "wb")
            out_audio.setnchannels(1)
            out_audio.setsampwidth(2)
            out_audio.setframerate(rate)
            resampler = av.AudioResampler(format="s16", layout="mono", rate=rate)
            video_stream.codec_context.skip_frame = "NONKEY"
            video_stream.codec_context.thread_count = 2
            next_frame = args.start
            previous_gray = None
            considered = 0
            decoded_keyframes = 0

            def write_audio(frame):
                nonlocal position, genuine_samples, gap_samples, overlap_samples
                nonlocal last_audio_end, first_audio_start, squared_sum, peak
                if frame.pts is None:
                    raise ValueError("Audio frame lacks timeline")
                begin = float(frame.pts * frame.time_base) - origin
                last_audio_end = begin + frame.samples / rate
                if first_audio_start is None:
                    first_audio_start = begin
                absolute_index = round((begin - args.start) * rate)
                left = max(0, -absolute_index)
                right = min(frame.samples, expected - absolute_index)
                if right <= left:
                    return
                target = absolute_index + left
                if target > position:
                    gap = target - position
                    out_audio.writeframesraw(b"\0\0" * gap)
                    gap_events.append({"start_seconds": args.start + position / rate, "samples": gap})
                    gap_samples += gap
                    position += gap
                elif target < position:
                    overlap = min(position - target, right - left)
                    overlap_samples += overlap
                    overlap_events.append({"start_seconds": args.start + target / rate, "samples": overlap})
                    left += overlap
                if right <= left:
                    return
                samples = frame.to_ndarray().reshape(-1)[left:right].astype("<i2", copy=False)
                out_audio.writeframesraw(samples.tobytes())
                position += len(samples)
                genuine_samples += len(samples)
                numeric = samples.astype(np.float64)
                squared_sum += float(np.dot(numeric, numeric))
                peak = max(peak, int(np.max(np.abs(numeric))))

            if args.start > 0:
                container.seek(int((args.start + origin) * av.time_base), backward=True)
            for packet in container.demux(audio_stream, video_stream):
                if packet.stream == audio_stream:
                    for frame in packet.decode():
                        for converted in resampler.resample(frame):
                            write_audio(converted)
                else:
                    for frame in packet.decode():
                        if frame.pts is None:
                            continue
                        at = float(frame.pts * frame.time_base) - origin
                        decoded_keyframes += 1
                        if at + 0.001 < next_frame or at >= end:
                            continue
                        considered += 1
                        next_frame = at + args.frame_interval
                        gray = frame.reformat(width=160, height=90, format="gray").to_ndarray().astype(np.int16)
                        difference = np.abs(gray - previous_gray) if previous_gray is not None else None
                        mean_difference = float(difference.mean() / 255) if difference is not None else None
                        changed_fraction = float((difference > 12).mean()) if difference is not None else None
                        keep = previous_gray is None or mean_difference >= args.change_threshold or changed_fraction >= 0.01
                        if keep:
                            image_path = destination / f"frame-{len(report['candidate_frames']) + 1:04d}-{at:010.3f}s.png"
                            write_png(frame, image_path)
                            report["candidate_frames"].append({
                                "seconds": round(at, 4), "path": str(image_path), "width": frame.width, "height": frame.height,
                                "mean_difference_from_last_saved": mean_difference, "changed_fraction": changed_fraction,
                                "mean_gray": round(float(gray.mean()), 4), "sha256": file_hash(image_path),
                            })
                            previous_gray = gray.copy()
                if position >= expected and next_frame >= end - 0.001:
                    break
            for converted in resampler.resample(None):
                write_audio(converted)
            source_end = last_audio_end
            out_audio.close()
            out_audio = None
            complete_window = position == expected and (last_audio_end is not None and last_audio_end >= end - 0.01)
            substantive_gaps = any(item["samples"] > rate * 0.01 for item in gap_events)
            substantive_overlap = any(item["samples"] > rate * 0.01 for item in overlap_events)
            final_audio = destination / ("audio.wav" if complete_window else "audio.partial.wav")
            if complete_window:
                audio_path.replace(final_audio)
            rms = math.sqrt(squared_sum / max(genuine_samples, 1)) / 32768
            report.update({
                "ok": complete_window,
                "complete": complete_window and not substantive_gaps and not substantive_overlap,
                "audio": {
                    "path": str(final_audio), "sample_rate": rate, "channels": 1, "samples": position,
                    "duration_seconds": position / rate, "expected_samples": expected,
                    "genuine_source_samples": genuine_samples, "inserted_silence_samples": gap_samples,
                    "trimmed_overlap_samples": overlap_samples, "gap_events": gap_events, "overlap_events": overlap_events,
                    "first_decoded_audio_seconds": first_audio_start, "last_decoded_audio_seconds": last_audio_end,
                    "rms_dbfs": 20 * math.log10(rms) if rms else None, "peak": peak / 32768,
                    "sha256": file_hash(final_audio),
                },
                "candidate_frame_count": len(report["candidate_frames"]),
                "sampled_frame_count": considered, "decoded_keyframe_count": decoded_keyframes,
            })
    except Exception as error:
        report.update({"ok": False, "complete": False, "error_class": type(error).__name__})
        if isinstance(error, urllib.error.HTTPError):
            report["http_status"] = error.code
    finally:
        if out_audio is not None:
            out_audio.close()
        if reader is not None:
            report.update({"source_bytes_received": reader.bytes_read, "range_requests": reader.requests})
            reader.close()
        report["elapsed_seconds"] = round(time.monotonic() - started, 3)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {key: report.get(key) for key in ("ok", "complete", "error_class", "elapsed_seconds", "source_bytes_received", "range_requests", "candidate_frame_count")} | {"report_path": str(report_path)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--media", type=int, required=True)
    parser.add_argument("--start", type=float, default=0)
    parser.add_argument("--seconds", type=float)
    parser.add_argument("--frame-interval", type=float, default=20)
    parser.add_argument("--change-threshold", type=float, default=0.003)
    parser.add_argument("--output", required=True)
    parser.add_argument("--max-mib", type=int, default=128)
    parser.add_argument("--range-block-mib", type=int, choices=[1,4,8], default=4)
    parser.add_argument("--local-source", type=Path)
    parser.add_argument("--proxy", help="Optional confirmed per-request proxy; never changes system settings")
    args = parser.parse_args()
    if args.local_source and args.local_source.resolve().is_relative_to(Path(args.output).resolve()):
        parser.error("Keep original local video outside the temporary extraction directory")
    if not math.isfinite(args.start) or args.start < 0 or (args.seconds is not None and (not math.isfinite(args.seconds) or args.seconds <= 0)):
        parser.error("Invalid time window")
    if not 1 <= args.max_mib <= 16384 or not math.isfinite(args.frame_interval) or args.frame_interval < 1:
        parser.error("Use a positive byte limit and frame interval of at least one second")
    if not math.isfinite(args.change_threshold) or not 0 < args.change_threshold <= 1:
        parser.error("Change threshold must be in (0,1]")
    try:
        result = extract(args)
    except Exception as error:
        result = {"ok": False, "complete": False, "error_class": type(error).__name__}
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result.get("complete") or result.get("already_complete") else 1


if __name__ == "__main__":
    sys.exit(main())
