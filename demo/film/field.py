"""Render the site's LimboMosh feedback on a dotted Telephx desk."""

from pathlib import Path

import moderngl as gl

# Same full-screen triangle as the web version, with its vertices generated in GL.
VERTEX = """#version 330
void main() {
    vec2 corner = vec2(gl_VertexID == 1, gl_VertexID == 2);
    gl_Position = vec4(corner * 4.0 - 1.0, 0.0, 1.0);
}
"""

# LimboMosh's present pass, nearest-neighbor upscale and the CSS screen blend.
# The final texture has Cairo's top-down BGRX byte layout. Cairo paints the
# opaque article windows after this pass, so the signal never touches the text.
# Optional `veil` (rgb in 0..1, alpha in 0..1) fuses the constant full-frame veil
# on the GPU so Cairo never has to alpha-blend 2.07M background pixels on the CPU.
PRESENT = """#version 330
uniform sampler2D previous;
uniform float time;
uniform vec4 veil;
out vec4 pixel;

float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

void main() {
    ivec2 coord = ivec2(gl_FragCoord.xy) / 2;
    coord.y = textureSize(previous, 0).y - 1 - coord.y;
    vec3 col = texelFetch(previous, coord, 0).rgb;
    float luma = dot(col, vec3(0.2126, 0.7152, 0.0722));
    if (luma > 0.42) col *= 0.42 / luma;
    vec2 phase = fract(time * vec2(17.3, 29.1)) * vec2(513.7, 719.3);
    col = mix(col, vec3(hash(vec2(coord) + 0.5 + phase)), 0.07);

    vec2 grid = mod(gl_FragCoord.xy, 16.0) - 8.0;
    vec3 desk = (length(grid) < 1.0 ? vec3(74,76,74) : vec3(52,54,53)) / 255.0;
    vec3 rgb = desk + (1.0 - desk) * col * 0.55;
    if (veil.a > 0.0) {
        rgb = mix(rgb, veil.rgb, veil.a);
    }
    pixel = vec4(rgb.bgr, 1.0);
}
"""


def _parse_veil(veil):
    if veil is None:
        return (0.0, 0.0, 0.0, 0.0)
    if len(veil) == 2 and isinstance(veil[0], str):
        hex_col, alpha = veil
        return (
            int(hex_col[0:2], 16) / 255.0,
            int(hex_col[2:4], 16) / 255.0,
            int(hex_col[4:6], 16) / 255.0,
            float(alpha),
        )
    return tuple(float(v) for v in veil)


class _CachedTexture:
    """Proxy around Field's output texture that caches GPU->CPU readback at 10 Hz."""

    __slots__ = ("_field", "_tex")

    def __init__(self, field, tex):
        self._field = field
        self._tex = tex

    def read(self, *args, **kwargs):
        if args or kwargs:
            return self._tex.read(*args, **kwargs)
        return self._field._read_cached()

    def use(self, location=0):
        return self._tex.use(location)

    def __getattr__(self, name):
        return getattr(self._tex, name)


class Field:
    """Run feedback at the site's 10 Hz cadence, independently of video FPS."""

    def __init__(self, width, height, veil=None):
        self.ctx = ctx = gl.create_standalone_context(backend="egl")
        source = Path(__file__).with_name("mosh.frag").read_text()
        self.feedback = ctx.program(vertex_shader=VERTEX, fragment_shader=source)
        self.present = ctx.program(vertex_shader=VERTEX, fragment_shader=PRESENT)
        self.present["veil"] = _parse_veil(veil)
        self.step = ctx.vertex_array(self.feedback, [])
        self.compose = ctx.vertex_array(self.present, [])
        size = (width // 2, height // 2)
        self.feedback["uRes"] = size
        self.layers = []
        for _ in range(2):
            tex = ctx.texture(size, 4)
            tex.repeat_x = tex.repeat_y = False
            tex.filter = (gl.LINEAR, gl.LINEAR)
            self.layers.append(ctx.framebuffer([tex]))
        self.output = ctx.framebuffer([ctx.texture((width, height), 4)])
        self._proxy = _CachedTexture(self, self.output.color_attachments[0])
        self.tick = None
        self._cached_tick = None
        self._cached_bytes = None
        self._cuts_id = None
        self._cuts_ticks = frozenset()

    def _read_cached(self):
        if self._cached_tick != self.tick:
            self._cached_bytes = self.output.color_attachments[0].read()
            self._cached_tick = self.tick
        return self._cached_bytes

    def _cuts_set(self, cuts):
        if cuts is not self._cuts_id:
            self._cuts_id = cuts
            self._cuts_ticks = frozenset(round(v * 10) for v in cuts)
        return self._cuts_ticks

    def draw(self, seconds, cuts):
        tick = int(seconds * 10 + 1e-6)
        if tick == self.tick:
            return self._proxy
        if self.tick is None or tick < self.tick:
            self.layers[0].clear()
            self.tick = -25
        cut_ticks = self._cuts_set(cuts)
        # Route changes in the site trigger a fresh keyframe. The movie's
        # chapter changes play the same role, with 24 warm-up steps at open.
        for i in range(self.tick + 1, tick + 1):
            if i == -24 or i in cut_ticks:
                self.authority = 1.0
            self.layers[0].color_attachments[0].use()
            self.layers[1].use()
            self.feedback["uTime"] = (i + 381) / 30
            self.feedback["uIFrame"] = self.authority
            self.step.render(vertices=3)
            self.authority *= 0.86
            if self.authority < 0.002:
                self.authority = 0
            self.layers.reverse()
        self.tick = tick
        self.output.use()
        self.layers[0].color_attachments[0].use()
        self.present["time"] = (tick + 381) / 30
        self.compose.render(vertices=3)
        return self._proxy

    def pixels(self, seconds, cuts):
        """Return cached top-down BGRX bytes for the current 10 Hz tick."""
        self.draw(seconds, cuts)
        return self._read_cached()
