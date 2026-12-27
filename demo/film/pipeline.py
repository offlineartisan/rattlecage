"""Scene-chunked parallel renderer, incremental cache, and optional verified Rattle FFI for rattlecage-video."""

import ast
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import inspect
import json
import math
import multiprocessing as mp
from multiprocessing import shared_memory
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading

import cairo as ca
import numpy as np

from . import paint as p
from .field import Field
from .rattle_ffi import rattle_lib

_CACHE_VERSION = "v2"
_CACHE_MAX_CHUNKS = 96
_CACHE_MAX_AUDIO = 24

# Per-worker state for parallel libx264 chunk workers (initialized only inside forked children).
_W_FIELD = None
_W_LIB = None
_W_RAW = None
_W_YUV = None
_W_CFG = None


def _encoder_mode(encoder=None):
    return (encoder or os.environ.get("RATTLE_VIDEO_ENCODER") or "medium").strip().lower()


def _encoder_args(mode, threads=None):
    if mode == "nvenc":
        return ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-cq", "22", "-b:v", "0", "-pix_fmt", "yuv420p", "-forced-idr", "1"]
    if mode == "nvenc-fast":
        return ["-c:v", "h264_nvenc", "-preset", "p1", "-rc", "vbr", "-cq", "22", "-b:v", "0", "-pix_fmt", "yuv420p", "-forced-idr", "1"]
    if mode in ("slow", "medium", "fast", "faster", "veryfast"):
        crf = "19" if mode == "veryfast" else "22"
        args = ["-c:v", "libx264", "-preset", mode, "-crf", crf, "-pix_fmt", "yuv420p"]
        if threads is not None:
            args += ["-threads", str(threads)]
        return args
    raise ValueError(
        f"Unknown RATTLE_VIDEO_ENCODER={mode!r} (expected medium|slow|fast|faster|veryfast|nvenc|nvenc-fast)"
    )


def _bgrx_to_yuv420p_rattle(lib, bgrx_mv, yuv_mv, width, height):
    half_w, half_h = width // 2, height // 2
    n_y = width * height
    n_uv = half_w * half_h
    bgrx_arr = np.frombuffer(bgrx_mv, dtype=np.uint32, count=n_y)
    yuv_arr = np.frombuffer(yuv_mv, dtype=np.uint8, count=n_y + 2 * n_uv)
    u32p = ctypes.POINTER(ctypes.c_uint32)
    u8p = ctypes.POINTER(ctypes.c_uint8)
    lib.video_rattle_bgrx_to_yuv420p_opt(
        bgrx_arr.ctypes.data_as(u32p), n_y,
        yuv_arr[:n_y].ctypes.data_as(u8p), n_y,
        yuv_arr[n_y : n_y + n_uv].ctypes.data_as(u8p), n_uv,
        yuv_arr[n_y + n_uv :].ctypes.data_as(u8p), n_uv,
        half_w, half_h,
    )


def render_stills(times, draw_overlay, *, width, height, cuts, src, veil=None):
    """Render stills with monotonic Field stepping and parallel PNG encoding."""
    folder = src.parent / "stills"
    folder.mkdir(exist_ok=True)
    field = Field(width, height, veil=veil)
    order = sorted(range(len(times)), key=lambda i: times[i])
    surfaces = [None] * len(times)
    for idx in order:
        t = times[idx]
        raw = bytearray(field.pixels(t, cuts))
        surf = ca.ImageSurface.create_for_data(raw, ca.FORMAT_RGB24, width, height)
        p.begin(surf)
        draw_overlay(t)
        surf.flush()
        surfaces[idx] = (surf, raw)

    def _save_one(idx):
        surfaces[idx][0].write_to_png(str(folder / f"{times[idx]:06.2f}.png"))

    with ThreadPoolExecutor(max_workers=min(8, max(1, len(times)))) as ex:
        list(ex.map(_save_one, range(len(times))))

    rows = (len(times) + 1) // 2
    sheet = ca.ImageSurface(ca.FORMAT_RGB24, width, height * rows // 2)
    ctx = ca.Context(sheet)
    ctx.scale(0.5, 0.5)
    for i, (surf, _) in enumerate(surfaces):
        ctx.set_source_surface(surf, i % 2 * width, i // 2 * height)
        ctx.paint()
    sheet.write_to_png(str(folder / "sheet.png"))
    field.ctx.release()


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _split_render_ast(render_path, scene_names):
    """Split render.py AST into shared statements + per-scene FunctionDef dumps."""
    if not render_path or not Path(render_path).is_file():
        return None, {}
    tree = ast.parse(Path(render_path).read_text())
    shared_nodes = []
    scene_asts = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in scene_names:
            scene_asts[node.name] = ast.dump(node, include_attributes=False)
        else:
            shared_nodes.append(ast.dump(node, include_attributes=False))
    shared_hash = hashlib.sha256("\n".join(shared_nodes).encode()).hexdigest()
    return shared_hash, scene_asts


def _build_chunks(total_frames, fps, scenes=None, cuts=(), max_chunk_frames=600):
    """Partition [0, total_frames) on scene boundaries, sub-splitting very long scenes."""
    if scenes:
        ordered = sorted(scenes, key=lambda item: item[0])
        raw_bounds = []
        for idx, (at, fn) in enumerate(ordered):
            f_start = 0 if idx == 0 else max(0, min(total_frames, math.ceil(at * fps - 1e-9)))
            if raw_bounds and f_start <= raw_bounds[-1][0]:
                raw_bounds[-1] = (raw_bounds[-1][0], fn)
            else:
                raw_bounds.append((f_start, fn))
        spans = []
        for i, (f0, fn) in enumerate(raw_bounds):
            f1 = raw_bounds[i + 1][0] if i + 1 < len(raw_bounds) else total_frames
            if f1 > f0:
                spans.append((f0, f1, fn))
    else:
        pts = sorted({0, total_frames} | {max(0, min(total_frames, math.ceil(c * fps - 1e-9))) for c in cuts})
        spans = [(a, b, None) for a, b in zip(pts, pts[1:]) if b > a]

    chunks = []
    for f0, f1, fn in spans:
        span = f1 - f0
        parts = max(1, math.ceil(span / max_chunk_frames))
        for k in range(parts):
            a = f0 + (span * k) // parts
            b = f0 + (span * (k + 1)) // parts
            if b > a:
                chunks.append((a, b, fn))
    return chunks


def _compute_cache_keys(chunks, draw_overlay, *, width, height, fps, length, cuts, src, veil, mode, use_yuv, scenes):
    """Build sound per-chunk SHA-256 cache keys that invalidate only affected scenes on edits."""
    film_dir = Path(__file__).resolve().parent
    h_global = hashlib.sha256()
    h_global.update(
        json.dumps(
            [_CACHE_VERSION, width, height, fps, round(length, 6), list(cuts), veil, mode, use_yuv],
            separators=(",", ":"),
        ).encode()
    )
    for fname in ("paint.py", "field.py", "mosh.frag", "pipeline.py", "timeline.py", "rattle_ffi.py"):
        fp = film_dir / fname
        if fp.is_file():
            h_global.update(fname.encode())
            h_global.update(fp.read_bytes())

    render_file = None
    try:
        render_file = Path(inspect.getsourcefile(draw_overlay)).resolve()
    except Exception:
        render_file = None

    scene_names = {fn.__name__ for _, fn in (scenes or ())}
    shared_ast_hash, scene_asts = _split_render_ast(render_file, scene_names)
    if shared_ast_hash is not None:
        h_global.update(b"render_shared:")
        h_global.update(shared_ast_hash.encode())
    else:
        h_global.update(inspect.getsource(draw_overlay).encode())

    # Hash auxiliary source/data files in src/ (excluding media, editor backups, and render.py itself).
    data_suffixes = {".py", ".json", ".csv", ".tsv", ".txt", ".npy", ".npz", ".yaml", ".yml", ".toml"}
    for fp in sorted(Path(src).iterdir()):
        if not fp.is_file() or fp.name.startswith(".") or fp.suffix.lower() not in data_suffixes:
            continue
        if render_file is not None and fp.resolve() == render_file:
            continue
        if fp.name == "voice.json":
            continue
        h_global.update(fp.name.encode())
        h_global.update(fp.read_bytes())

    cues_mod = sys.modules.get("cues")
    spoken_map = getattr(cues_mod, "SPOKEN", None)
    if cues_mod is not None:
        h_global.update(
            json.dumps(
                [getattr(cues_mod, "CUT", {}), getattr(cues_mod, "MARKERS", {}), getattr(cues_mod, "REGION", {})],
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        )
    elif (Path(src) / "voice.json").is_file():
        h_global.update((Path(src) / "voice.json").read_bytes())

    global_digest = h_global.hexdigest()
    keys = []
    for f0, f1, fn in chunks:
        hc = hashlib.sha256()
        hc.update(global_digest.encode())
        hc.update(f":{f0}:{f1}:".encode())
        if fn is not None:
            fn_ast = scene_asts.get(fn.__name__)
            if fn_ast is not None:
                hc.update(fn_ast.encode())
            else:
                hc.update(inspect.getsource(fn).encode())
        if spoken_map is not None:
            t0, t1 = f0 / fps - 5.0, f1 / fps + 5.0
            local_spoken = sorted(
                (k, v[0], v[1], v[3])
                for k, v in spoken_map.items()
                if v[0] + v[1] >= t0 and v[0] <= t1
            )
            hc.update(json.dumps(local_spoken, separators=(",", ":")).encode())
        keys.append(hc.hexdigest()[:24])
    return keys


def _prune_cache(cache_dir, pattern, max_files):
    files = sorted(cache_dir.glob(pattern), key=lambda p: p.stat().st_mtime, reverse=True)
    for stale in files[max_files:]:
        stale.unlink(missing_ok=True)


def _encode_audio_cached(wav_path, cache_dir, use_cache):
    """Encode one WAV stem to AAC (.m4a), reusing cache when WAV bytes are unchanged."""
    wav_path = Path(wav_path)
    if not use_cache:
        return None
    digest = _sha256_file(wav_path)[:24]
    m4a = cache_dir / f"audio_{digest}.m4a"
    if m4a.is_file() and m4a.stat().st_size > 0:
        os.utime(m4a, None)
        return m4a
    tmp = cache_dir / f".audio_{digest}_{os.getpid()}.m4a"
    try:
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", str(wav_path), "-c:a", "aac", "-b:a", "192k", str(tmp)],
            check=True,
        )
        os.replace(tmp, m4a)
    finally:
        tmp.unlink(missing_ok=True)
    return m4a


def _chunk_ffmpeg_cmd(width, height, fps, pix_fmt, mode, enc_threads, out_path):
    return [
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pixel_format", pix_fmt, "-video_size", f"{width}x{height}",
        "-framerate", str(fps), "-i", "-",
        *_encoder_args(mode, threads=enc_threads),
        "-video_track_timescale", "90000",
        str(out_path),
    ]


def _x264_worker_init(draw_overlay, width, height, fps, cuts, veil, mode, enc_threads, use_yuv):
    global _W_FIELD, _W_LIB, _W_RAW, _W_YUV, _W_CFG
    _W_FIELD = Field(width, height, veil=veil)
    _W_LIB = rattle_lib() if use_yuv else None
    _W_RAW = bytearray(width * height * 4)
    _W_YUV = bytearray(width * height * 3 // 2) if use_yuv else None
    _W_CFG = (draw_overlay, width, height, fps, cuts, mode, enc_threads, use_yuv)


def _x264_render_one_chunk(args):
    f0, f1, out_path = args
    draw_overlay, width, height, fps, cuts, mode, enc_threads, use_yuv = _W_CFG
    pix_fmt = "yuv420p" if use_yuv else "bgr0"
    out_path = Path(out_path)
    tmp_path = out_path.with_name(f".{out_path.stem}.{os.getpid()}.mp4")
    cmd = _chunk_ffmpeg_cmd(width, height, fps, pix_fmt, mode, enc_threads, tmp_path)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    raw_mv = memoryview(_W_RAW)
    yuv_mv = memoryview(_W_YUV) if use_yuv else None
    try:
        for i in range(f0, f1):
            t = i / fps
            _W_RAW[:] = _W_FIELD.pixels(t, cuts)
            surf = ca.ImageSurface.create_for_data(_W_RAW, ca.FORMAT_RGB24, width, height)
            p.begin(surf)
            draw_overlay(t)
            surf.flush()
            if use_yuv:
                _bgrx_to_yuv420p_rattle(_W_LIB, raw_mv, yuv_mv, width, height)
                proc.stdin.write(_W_YUV)
            else:
                proc.stdin.write(_W_RAW)
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError(f"Chunk encode [{f0}, {f1}) failed")
        os.replace(tmp_path, out_path)
    finally:
        raw_mv.release()
        if yuv_mv is not None:
            yuv_mv.release()
        tmp_path.unlink(missing_ok=True)
    return (f0, f1)


def _cairo_worker(draw_overlay, width, height, shm_name, bgrx_bytes, yuv_bytes, use_yuv, task_q, done_q):
    """Pure-CPU worker for single-encoder runs (NVENC segmented or 1-scene x264 edits)."""
    shm = shared_memory.SharedMemory(name=shm_name)
    buf = shm.buf
    lib = rattle_lib() if use_yuv else None
    local_bgrx = bytearray(bgrx_bytes)
    stride = bgrx_bytes + (yuv_bytes if use_yuv else 0)
    try:
        while True:
            item = task_q.get()
            if item is None:
                break
            seq_idx, slot, t = item
            base = slot * stride
            local_bgrx[:] = buf[base : base + bgrx_bytes]
            surf = ca.ImageSurface.create_for_data(local_bgrx, ca.FORMAT_RGB24, width, height)
            p.begin(surf)
            draw_overlay(t)
            surf.flush()
            if use_yuv:
                with buf[base + bgrx_bytes : base + stride] as yuv_mv:
                    _bgrx_to_yuv420p_rattle(lib, memoryview(local_bgrx), yuv_mv, width, height)
            else:
                buf[base : base + bgrx_bytes] = local_bgrx
            done_q.put((seq_idx, slot))
    finally:
        p.c = None
        buf.release()
        shm.close()


def _group_contiguous(dirty):
    """Group dirty chunks into contiguous runs so single-encoder mode minimizes ffmpeg/CUDA startups."""
    runs = []
    for item in dirty:
        if runs and runs[-1][-1][1] == item[0]:
            runs[-1].append(item)
        else:
            runs.append([item])
    return runs


def _render_single_encoder_segmented(
    dirty, draw_overlay, *, width, height, fps, cuts, veil, mode, workers, enc_threads, use_yuv, start_audio
):
    """Single-EGL + forked Cairo/Rattle pool feeding one segmented ffmpeg per contiguous dirty run."""
    bgrx_bytes = width * height * 4
    yuv_bytes = width * height * 3 // 2
    pix_fmt = "yuv420p" if use_yuv else "bgr0"
    n_slots = workers * 3
    stride = bgrx_bytes + (yuv_bytes if use_yuv else 0)
    shm = shared_memory.SharedMemory(create=True, size=n_slots * stride)

    ctx = mp.get_context("fork")
    task_q = ctx.Queue()
    done_q = ctx.Queue()
    procs = [
        ctx.Process(
            target=_cairo_worker,
            args=(draw_overlay, width, height, shm.name, bgrx_bytes, yuv_bytes, use_yuv, task_q, done_q),
        )
        for _ in range(workers)
    ]
    for pr in procs:
        pr.start()

    start_audio()

    free_slots = queue.Queue()
    for s in range(n_slots):
        free_slots.put(s)

    runs = _group_contiguous(dirty)
    writer_err = []

    def _writer():
        pending = {}
        next_seq = 0
        try:
            for run in runs:
                run_f0 = run[0][0]
                run_total = sum(f1 - f0 for f0, f1, _ in run)
                if len(run) == 1:
                    out_path = Path(run[0][2])
                    tmp_path = out_path.with_name(f".{out_path.stem}.{os.getpid()}.mp4")
                    cmd = _chunk_ffmpeg_cmd(width, height, fps, pix_fmt, mode, enc_threads, tmp_path)
                    seg_dir = None
                else:
                    seg_dir = tempfile.TemporaryDirectory(prefix="rattle-seg-", dir=str(Path(run[0][2]).parent))
                    splits = [f1 - run_f0 for _, f1, _ in run[:-1]]
                    expr = "expr:" + "+".join(f"eq(n,{s})" for s in splits)
                    seg_pat = str(Path(seg_dir.name) / "seg_%03d.mp4")
                    cmd = [
                        "ffmpeg", "-v", "error", "-y",
                        "-f", "rawvideo", "-pixel_format", pix_fmt, "-video_size", f"{width}x{height}",
                        "-framerate", str(fps), "-i", "-",
                        *_encoder_args(mode, threads=enc_threads),
                        "-force_key_frames", expr,
                        "-f", "segment", "-segment_frames", ",".join(map(str, splits)),
                        "-reset_timestamps", "1",
                        "-segment_format_options", "video_track_timescale=90000",
                        seg_pat,
                    ]
                    tmp_path = None
                ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
                try:
                    for _ in range(run_total):
                        while next_seq not in pending:
                            s_idx, slot = done_q.get()
                            pending[s_idx] = slot
                        slot = pending.pop(next_seq)
                        base = slot * stride
                        if use_yuv:
                            with shm.buf[base + bgrx_bytes : base + stride] as mv:
                                ff.stdin.write(mv)
                        else:
                            with shm.buf[base : base + bgrx_bytes] as mv:
                                ff.stdin.write(mv)
                        free_slots.put(slot)
                        next_seq += 1
                    ff.stdin.close()
                    if ff.wait() != 0:
                        raise RuntimeError(f"Segmented encode failed for run starting at frame {run_f0}")
                    if seg_dir is None:
                        os.replace(tmp_path, out_path)
                    else:
                        for idx, (_, _, cp) in enumerate(run):
                            seg_file = Path(seg_dir.name) / f"seg_{idx:03d}.mp4"
                            if not seg_file.is_file():
                                raise RuntimeError(f"Missing segment {seg_file} (expected {len(run)} segments)")
                            os.replace(seg_file, Path(cp))
                finally:
                    if tmp_path is not None:
                        tmp_path.unlink(missing_ok=True)
                    if seg_dir is not None:
                        seg_dir.cleanup()
        except BaseException as exc:
            writer_err.append(exc)

    wt = threading.Thread(target=_writer, daemon=True)
    wt.start()

    field = Field(width, height, veil=veil)
    try:
        seq = 0
        for run in runs:
            for f0, f1, _ in run:
                for i in range(f0, f1):
                    t = i / fps
                    bg = field.pixels(t, cuts)
                    slot = free_slots.get()
                    base = slot * stride
                    shm.buf[base : base + bgrx_bytes] = bg
                    task_q.put((seq, slot, t))
                    seq += 1
        for _ in procs:
            task_q.put(None)
        wt.join()
        for pr in procs:
            pr.join()
    finally:
        field.ctx.release()
        shm.close()
        shm.unlink()

    if writer_err:
        raise writer_err[0]
    for pr in procs:
        assert pr.exitcode == 0


def _render_dirty_serial(dirty, draw_overlay, *, width, height, fps, cuts, veil, mode, enc_threads, use_yuv, lib):
    field = Field(width, height, veil=veil)
    pix_fmt = "yuv420p" if use_yuv else "bgr0"
    raw = bytearray(width * height * 4)
    yuv = bytearray(width * height * 3 // 2) if use_yuv else None
    raw_mv = memoryview(raw)
    yuv_mv = memoryview(yuv) if use_yuv else None
    try:
        for f0, f1, out_path in dirty:
            out_path = Path(out_path)
            tmp_path = out_path.with_name(f".{out_path.stem}.{os.getpid()}.mp4")
            cmd = _chunk_ffmpeg_cmd(width, height, fps, pix_fmt, mode, enc_threads, tmp_path)
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
            try:
                for i in range(f0, f1):
                    t = i / fps
                    raw[:] = field.pixels(t, cuts)
                    surf = ca.ImageSurface.create_for_data(raw, ca.FORMAT_RGB24, width, height)
                    p.begin(surf)
                    draw_overlay(t)
                    surf.flush()
                    if use_yuv:
                        _bgrx_to_yuv420p_rattle(lib, raw_mv, yuv_mv, width, height)
                        proc.stdin.write(yuv)
                    else:
                        proc.stdin.write(raw)
                proc.stdin.close()
                if proc.wait() != 0:
                    raise RuntimeError(f"Chunk encode [{f0}, {f1}) failed")
                os.replace(tmp_path, out_path)
            finally:
                tmp_path.unlink(missing_ok=True)
    finally:
        p.c = None
        raw_mv.release()
        if yuv_mv is not None:
            yuv_mv.release()
        field.ctx.release()


def _mux_chunks(chunk_paths, src, name, audio_inputs, audio_copy):
    with tempfile.NamedTemporaryFile("w", suffix=".txt", dir=str(src), delete=False) as tf:
        for cp in chunk_paths:
            tf.write(f"file '{Path(cp).resolve()}'\n")
        list_path = Path(tf.name)
    out_mp4 = src.parent / f"{name}.mp4"
    tmp_mp4 = src.parent / f".{name}.mux.{os.getpid()}.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(list_path)]
    for ap in audio_inputs:
        cmd += ["-i", str(ap)]
    cmd += ["-i", str(src.parent / f"{name}.srt")]
    cmd += ["-map", "0:v", "-map", "1:a", "-map", "2:a", "-map", "3:a", "-map", "4:s"]
    cmd += ["-c:v", "copy"]
    cmd += ["-c:a", "copy"] if audio_copy else ["-c:a", "aac", "-b:a", "192k"]
    cmd += ["-metadata:s:a:0", "language=eng", "-metadata:s:a:0", "title=Mix", "-metadata:s:a:0", "handler_name=Mix", "-disposition:a:0", "default"]
    cmd += ["-metadata:s:a:1", "language=eng", "-metadata:s:a:1", "title=Voice", "-metadata:s:a:1", "handler_name=Voice", "-disposition:a:1", "0"]
    cmd += ["-metadata:s:a:2", "language=eng", "-metadata:s:a:2", "title=Audio", "-metadata:s:a:2", "handler_name=Audio", "-disposition:a:2", "0"]
    cmd += ["-c:s", "mov_text", "-metadata:s:s:0", "language=eng", "-movflags", "+faststart", str(tmp_mp4)]
    try:
        subprocess.run(cmd, check=True)
        os.replace(tmp_mp4, out_mp4)
    finally:
        list_path.unlink(missing_ok=True)
        tmp_mp4.unlink(missing_ok=True)


def render_film(
    draw_overlay,
    *,
    width,
    height,
    fps,
    length,
    cuts,
    src,
    name,
    veil=None,
    encoder=None,
    scenes=None,
    use_cache=None,
):
    """Render full film using scene-chunked encoding, parallel workers, and incremental scene/audio caching."""
    src = Path(src)
    total_frames = round(fps * length)
    mode = _encoder_mode(encoder)
    lib = rattle_lib()
    use_yuv = lib is not None and (width % 2 == 0) and (height % 2 == 0)
    if use_cache is None:
        use_cache = os.environ.get("RATTLE_VIDEO_NO_CACHE") != "1"

    chunks = _build_chunks(total_frames, fps, scenes=scenes, cuts=cuts)
    cache_dir = src / ".render_cache"
    if use_cache:
        cache_dir.mkdir(exist_ok=True)
        keys = _compute_cache_keys(
            chunks,
            draw_overlay,
            width=width,
            height=height,
            fps=fps,
            length=length,
            cuts=cuts,
            src=src,
            veil=veil,
            mode=mode,
            use_yuv=use_yuv,
            scenes=scenes,
        )
        chunk_paths = [cache_dir / f"chunk_{k}.mp4" for k in keys]
        dirty = []
        for (f0, f1, _), cp in zip(chunks, chunk_paths):
            if cp.is_file() and cp.stat().st_size > 0:
                os.utime(cp, None)
            else:
                dirty.append((f0, f1, str(cp)))
        tmp_ctx = None
    else:
        tmp_ctx = tempfile.TemporaryDirectory(prefix="rattle-chunks-", dir=str(src))
        chunk_paths = [Path(tmp_ctx.name) / f"chunk_{i:03d}.mp4" for i in range(len(chunks))]
        dirty = [(f0, f1, str(cp)) for (f0, f1, _), cp in zip(chunks, chunk_paths)]

    ncpu = os.cpu_count() or 4
    req_workers = os.environ.get("RATTLE_VIDEO_WORKERS")
    can_fork = sys.platform.startswith("linux")

    wavs = [src / "mix.wav", src / "voice.wav", src / "audio.wav"]
    audio_fut = None
    audio_ex = None

    def _start_audio():
        nonlocal audio_ex, audio_fut
        if use_cache and audio_ex is None:
            audio_ex = ThreadPoolExecutor(max_workers=3)
            audio_fut = [audio_ex.submit(_encode_audio_cached, w, cache_dir, True) for w in wavs]

    try:
        if dirty:
            if not can_fork or (req_workers is not None and int(req_workers) <= 1):
                _start_audio()
                _render_dirty_serial(
                    dirty,
                    draw_overlay,
                    width=width,
                    height=height,
                    fps=fps,
                    cuts=cuts,
                    veil=veil,
                    mode=mode,
                    enc_threads=ncpu,
                    use_yuv=use_yuv,
                    lib=lib,
                )
            elif mode.startswith("nvenc") or len(dirty) == 1:
                # Single-EGL + 8 Cairo/Rattle workers feeding one segmented ffmpeg (zero repeated CUDA init).
                cairo_w = min(8, ncpu) if req_workers is None else max(1, int(req_workers))
                _render_single_encoder_segmented(
                    dirty,
                    draw_overlay,
                    width=width,
                    height=height,
                    fps=fps,
                    cuts=cuts,
                    veil=veil,
                    mode=mode,
                    workers=cairo_w,
                    enc_threads=None if mode.startswith("nvenc") else ncpu,
                    use_yuv=use_yuv,
                    start_audio=_start_audio,
                )
            else:
                # Parallel libx264 chunk workers saturating all CPU threads simultaneously.
                chunk_w = min(6, len(dirty), max(2, ncpu // 4)) if req_workers is None else max(1, int(req_workers))
                enc_threads = max(2, ncpu // chunk_w)
                dirty_sorted = sorted(dirty, key=lambda item: item[1] - item[0], reverse=True)
                ctx = mp.get_context("fork")
                with ctx.Pool(
                    processes=chunk_w,
                    initializer=_x264_worker_init,
                    initargs=(draw_overlay, width, height, fps, cuts, veil, mode, enc_threads, use_yuv),
                ) as pool:
                    _start_audio()
                    for _ in pool.imap_unordered(_x264_render_one_chunk, dirty_sorted):
                        pass
        else:
            _start_audio()

        if audio_fut is not None:
            audio_inputs = [f.result() for f in audio_fut]
            audio_copy = True
        else:
            audio_inputs = wavs
            audio_copy = False

        _mux_chunks(chunk_paths, src, name, audio_inputs, audio_copy)
        if use_cache:
            _prune_cache(cache_dir, "chunk_*.mp4", _CACHE_MAX_CHUNKS)
            _prune_cache(cache_dir, "audio_*.m4a", _CACHE_MAX_AUDIO)
    finally:
        if audio_ex is not None:
            audio_ex.shutdown(wait=True)
        if tmp_ctx is not None:
            tmp_ctx.cleanup()

    cached_count = len(chunks) - len(dirty)
    print(
        f"rendered {length:.2f} s ({cached_count}/{len(chunks)} chunks cached, "
        f"{len(dirty)} rendered, {mode}, {'yuv420p' if use_yuv else 'bgr0'})"
    )
