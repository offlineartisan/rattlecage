"""Optional zero-dependency ctypes loader for verified libvideo_rattle.so on x86-64 Linux."""

import ctypes
import os
from pathlib import Path

_RATTLE_LIB = None
_RATTLE_PROBED = False


def rattle_lib():
    """Return loaded libvideo_rattle.so CDLL if present and not disabled, else None."""
    global _RATTLE_LIB, _RATTLE_PROBED
    if _RATTLE_PROBED:
        return _RATTLE_LIB
    _RATTLE_PROBED = True
    if os.environ.get("RATTLE_VIDEO_NO_FFI") == "1":
        return None
    candidates = []
    env_path = os.environ.get("RATTLE_VIDEO_LIB")
    if env_path:
        candidates.append(Path(env_path))
    candidates.append(Path.home() / "code/rattle-scratchpad/rattlecage-video/rattle_opt/build/libvideo_rattle.so")
    for path in candidates:
        if path.is_file():
            try:
                lib = ctypes.CDLL(str(path))
                u8p = ctypes.POINTER(ctypes.c_uint8)
                u32p = ctypes.POINTER(ctypes.c_uint32)
                f64p = ctypes.POINTER(ctypes.c_double)
                i16p = ctypes.POINTER(ctypes.c_int16)
                sz = ctypes.c_size_t
                lib.video_rattle_pcm24_sum2_pack_opt.argtypes = [u8p, sz, u8p, sz, u8p, sz, sz]
                lib.video_rattle_stereo_mix_f64_opt.argtypes = [f64p, sz, f64p, sz, ctypes.c_double, f64p, sz, sz]
                lib.video_rattle_quantize_s16_opt.argtypes = [f64p, sz, i16p, sz, sz]
                lib.video_rattle_bgrx_to_yuv420p_opt.argtypes = [u32p, sz, u8p, sz, u8p, sz, u8p, sz, sz, sz]
                lib.video_rattle_bgrx_veil_u8_opt.argtypes = [u32p, sz, sz, ctypes.c_uint8, ctypes.c_uint8, ctypes.c_uint8, ctypes.c_uint32]
                _RATTLE_LIB = lib
                return lib
            except OSError:
                continue
    return None
