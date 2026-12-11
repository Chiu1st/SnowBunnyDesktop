"""High-craft 3D matte-clay QPainter renderer for SnowBunny Desktop.

Renders:
  - Soft volumetric snowdrifts along Windows Taskbar & open window top edges
  - Draped glowing Christmas fairy string lights under open window ledges
  - Exact extracted 3D clay Ugly-Cute Bunny with LIVE cursor-tracking wall-eyes, blinks,
    3D plush Santa hats, knitted scarves, snowball windup, snow-splatter + dizzy stars,
    and flailing grabbed-dangling stubby feet
  - Chunky 3D yellow toy snowplow driven by Santa-hat ugly-cute bunny
  - Hand-built lumpy snow-bunny figurine (雪兔)
  - Festive snow-dusted 3D clay Christmas trees & parachuting gift boxes
  - Flying red-and-gold Santa sleigh pulled by TWO flying antlered ugly-cute bunnies!
"""
import json
import math
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QRadialGradient,
    QTransform,
)


class SpriteBank:
    """Loads all 7 100%-original 3D matte-clay Bunny Family personas + AI Santa waddle sprite."""

    def __init__(self, assets_dir: Path):
        sp_dir = assets_dir / "sprites"
        fam_dir = sp_dir / "family"
        manifest_p = fam_dir / "family_manifest.json"
        self.manifest: dict[str, dict] = json.loads(manifest_p.read_text(encoding="utf-8")) if manifest_p.exists() else {}

        self.personas: dict[str, QPixmap] = {}
        self.personas_flip: dict[str, QPixmap] = {}
        for key, info in self.manifest.items():
            pm = QPixmap(str(fam_dir / info["file"]))
            self.personas[key] = pm
            self.personas_flip[key] = pm.transformed(QTransform().scale(-1, 1), Qt.SmoothTransformation)

        # Fallback classic sprite
        self.bunny_blank = self.personas.get("classic", QPixmap())
        self.bunny_blank_flip = self.personas_flip.get("classic", self.bunny_blank)
        self.bunny_master = self.personas.get("kun", self.bunny_blank)

        waddle_path = sp_dir / "bunny_waddle_santa.png"
        self.bunny_waddle = QPixmap(str(waddle_path)) if waddle_path.exists() else self.bunny_blank
        self.bunny_waddle_flip = self.bunny_waddle.transformed(QTransform().scale(-1, 1), Qt.SmoothTransformation)

    def get_persona_pm(self, persona: str, facing_right: bool) -> tuple[QPixmap, dict]:
        key = persona if persona in self.personas else "classic"
        pm = self.personas[key] if facing_right else self.personas_flip[key]
        meta = self.manifest.get(key, {"left_eye": [0.36, 0.36], "right_eye": [0.64, 0.36], "eye_r_frac": 0.032})
        return pm, meta


def draw_snowdrift_strip(p: QPainter, x0: float, y_base: float, width: float, heights: list[float], is_window: bool = False):
    """Draw a plush, scalloped volumetric snowbank resting cleanly on top of a taskbar or window ledge."""
    if width < 20 or not heights:
        return
    n = len(heights)
    step = width / max(1, n - 1)

    path = QPainterPath()
    path.moveTo(x0, y_base + (3.0 if is_window else 6.0))
    path.lineTo(x0, y_base - heights[0] * 0.5)
    for i in range(n - 1):
        ax = x0 + i * step
        ay = y_base - heights[i]
        bx = x0 + (i + 1) * step
        by = y_base - heights[i + 1]
        mx = 0.5 * (ax + bx)
        my = 0.5 * (ay + by)
        path.quadTo(ax, ay, mx, my)
    path.lineTo(x0 + width, y_base - heights[-1] * 0.5)
    path.lineTo(x0 + width, y_base + (3.0 if is_window else 6.0))
    path.closeSubpath()

    max_h = max(heights) if heights else 14.0
    grad = QLinearGradient(0, y_base - max_h - 4.0, 0, y_base + 5.0)
    grad.setColorAt(0.0, QColor(255, 255, 255, 248))
    grad.setColorAt(0.58, QColor(242, 248, 255, 245))
    grad.setColorAt(1.0, QColor(206, 224, 244, 238))

    p.save()
    p.setBrush(QBrush(grad))
    p.setPen(QPen(QColor(255, 255, 255, 210), 1.4))
    p.drawPath(path)

    # Subtle cute overhanging icicle/snow-drip lobes along window edges
    if is_window and width > 120:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(225, 239, 255, 220))
        num_drips = min(14, max(3, int(width // 95)))
        for k in range(num_drips):
            dx = x0 + 28.0 + k * (width - 56.0) / max(1, num_drips - 1)
            dl = 6.0 + (k * 37 % 9)
            p.drawRoundedRect(QRectF(dx - 3.0, y_base - 1.0, 6.0, dl), 3.0, 3.0)
    p.restore()


def draw_window_string_lights(p: QPainter, x0: float, y_top: float, width: float, t: float):
    """Draw warm twinkling Christmas fairy string lights draped gracefully along an open window's top edge."""
    if width < 140:
        return
    p.save()
    bulbs = max(5, min(22, int(width // 54)))
    span = width / bulbs
    colors = (
        QColor(255, 210, 76),   # warm gold
        QColor(255, 92, 92),    # festive red
        QColor(96, 218, 255),   # icy cyan
        QColor(122, 238, 148),  # mint green
        QColor(255, 162, 66),   # warm amber
    )

    # Subtle draped dark-green cord
    wire = QPainterPath()
    wire.moveTo(x0 + 6, y_top + 2)
    for i in range(bulbs):
        sx = x0 + i * span
        ex = x0 + (i + 1) * span
        mx = 0.5 * (sx + ex)
        wire.quadTo(mx, y_top + 13.0, ex, y_top + 2.0)
    p.setPen(QPen(QColor(28, 62, 42, 185), 1.6))
    p.setBrush(Qt.NoBrush)
    p.drawPath(wire)

    # Glowing glass bulbs hanging from the catenary lows
    for i in range(bulbs):
        bx = x0 + (i + 0.5) * span
        by = y_top + 10.5
        col = colors[i % len(colors)]
        twinkle = 0.68 + 0.32 * math.sin(t * 3.4 + i * 1.15)
        glow_r = 12.5 * twinkle
        rg = QRadialGradient(bx, by, glow_r)
        rg.setColorAt(0.0, QColor(col.red(), col.green(), col.blue(), int(170 * twinkle)))
        rg.setColorAt(0.48, QColor(col.red(), col.green(), col.blue(), int(68 * twinkle)))
        rg.setColorAt(1.0, QColor(col.red(), col.green(), col.blue(), 0))
        p.setBrush(QBrush(rg))
        p.setPen(Qt.NoPen)
        # Always ellipse radius >= gradient radius -> zero clipping!
        p.drawEllipse(QPointF(bx, by), glow_r + 1.0, glow_r + 1.0)

        # Crisp glowing bulb glass & dark socket cap
        p.setBrush(QColor(40, 48, 56))
        p.drawRect(QRectF(bx - 2.0, by - 5.0, 4.0, 3.0))
        p.setBrush(col)
        p.drawEllipse(QPointF(bx, by + 1.0), 3.6, 4.6)
        p.setBrush(QColor(255, 255, 255, 210))
        p.drawEllipse(QPointF(bx - 1.0, by - 0.5), 1.2, 1.5)
    p.restore()


def draw_santa_hat(p: QPainter, cx: float, cy: float, scale: float, tilt_deg: float = -10.0, bob: float = 0.0):
    """Draw a plush 3D-shaded red-and-white Christmas Santa hat sitting cutely between the bunny's ears."""
    p.save()
    p.translate(cx, cy)
    p.rotate(tilt_deg)
    s = scale

    # Red velvet bent cone
    hat = QPainterPath()
    hat.moveTo(-16 * s, 2 * s)
    hat.cubicTo(-12 * s, -22 * s, 2 * s, -30 * s, 18 * s + bob * 3 * s, -16 * s + bob * 2 * s)
    hat.cubicTo(12 * s, -10 * s, 14 * s, -3 * s, 16 * s, 2 * s)
    hat.closeSubpath()

    hg = QLinearGradient(-14 * s, -22 * s, 16 * s, 4 * s)
    hg.setColorAt(0.0, QColor("#EF4444"))
    hg.setColorAt(0.55, QColor("#DC2626"))
    hg.setColorAt(1.0, QColor("#991B1B"))
    p.setBrush(QBrush(hg))
    p.setPen(QPen(QColor(120, 20, 20, 120), 1.0))
    p.drawPath(hat)

    # Fluffy white trim band
    p.setBrush(QColor("#F8FAFC"))
    p.setPen(QPen(QColor(203, 213, 225, 190), 1.0))
    p.drawRoundedRect(QRectF(-18 * s, -2 * s, 36 * s, 8.5 * s), 4.2 * s, 4.2 * s)

    # Fluffy bouncing pom-pom
    px = 19 * s + bob * 3.5 * s
    py = -14 * s + bob * 2.5 * s
    p.setBrush(QColor("#FFFFFF"))
    p.drawEllipse(QPointF(px, py), 5.8 * s, 5.8 * s)
    p.restore()


def draw_scarf(p: QPainter, cx: float, cy: float, width: float, flutter: float = 0.0, primary: str = "#DC2626", stripe: str = "#FEF3C7"):
    """Draw a cozy knitted winter scarf wrapped around the chubby bunny neck with fluttering tail."""
    p.save()
    p.translate(cx, cy)
    hw = width * 0.5

    # Fluttering hanging tail on the right
    tail = QPainterPath()
    tail.moveTo(hw * 0.35, 0)
    tail.quadTo(hw * 0.60 + flutter * 4.0, width * 0.20, hw * 0.42 + flutter * 7.0, width * 0.42)
    tail.lineTo(hw * 0.14 + flutter * 6.0, width * 0.39)
    tail.quadTo(hw * 0.25 + flutter * 2.0, width * 0.18, hw * 0.10, 0)
    tail.closeSubpath()
    p.setBrush(QColor(primary))
    p.setPen(QPen(QColor(100, 18, 18, 130), 1.0))
    p.drawPath(tail)

    # Main cozy curved neck wrap
    wrap_h = max(7.0, width * 0.20)
    p.setBrush(QColor(primary))
    p.drawRoundedRect(QRectF(-hw, -wrap_h * 0.5, width, wrap_h), wrap_h * 0.48, wrap_h * 0.48)

    # Warm knit stripes
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(stripe))
    for frac in (-0.30, 0.0, 0.28):
        p.drawRoundedRect(QRectF(frac * width - 2.2, -wrap_h * 0.44, 4.4, wrap_h * 0.88), 1.6, 1.6)
    p.restore()


def draw_antlers(p: QPainter, cx: float, cy: float, scale: float):
    """Cute chunky 3D-clay brown reindeer antlers for flying sleigh bunnies!"""
    p.save()
    p.translate(cx, cy)
    pen = QPen(QColor("#78350F"), max(3.0, 4.8 * scale), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    for side in (-1, 1):
        p.drawLine(QPointF(side * 12 * scale, 0), QPointF(side * 24 * scale, -22 * scale))
        p.drawLine(QPointF(side * 18 * scale, -11 * scale), QPointF(side * 12 * scale, -21 * scale))
        p.drawLine(QPointF(side * 20 * scale, -14 * scale), QPointF(side * 30 * scale, -17 * scale))
    p.restore()


def draw_live_bunny(
    p: QPainter,
    bank: SpriteBank,
    cx: float,
    bottom_y: float,
    height_px: float,
    facing_right: bool = True,
    state: str = "idle",
    t: float = 0.0,
    mouse_x: float = 0.0,
    mouse_y: float = 0.0,
    persona: str = "classic",
    hat_style: int = 1,  # only applied on 'classic' / 'santa' / antlers!
    scarf_color: str = "#DC2626",
    squash_x: float = 1.0,
    squash_y: float = 1.0,
    tilt_deg: float = 0.0,
    blink_amt: float = 0.0,
    hit_timer: float = 0.0,
    holding_snowball: bool = False,
    emote: str = "",
):
    """Draw any of the 7 100%-original 3D matte-clay Bunny Family personas with live cursor-tracking wall-eyes!"""
    p.save()
    if state not in ("grabbed", "falling"):
        sh_w = height_px * (0.72 if persona == "chubby" else 0.56) * squash_x
        sh_h = max(6.0, height_px * 0.11)
        p.setBrush(QColor(30, 52, 84, 52))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(cx, bottom_y - 1.5), sh_w * 0.5, sh_h * 0.5)

    # Use AI original Santa-hat waddle sprite ONLY for 'santa' persona when walking/rolling!
    use_waddle_sprite = (persona == "santa") and (state in ("waddle", "roll_snowball")) and not bank.bunny_waddle.isNull()

    p.translate(cx, bottom_y)
    if abs(tilt_deg) > 0.1:
        p.rotate(tilt_deg)
    p.scale(squash_x, squash_y)

    if use_waddle_sprite:
        pm = bank.bunny_waddle if facing_right else bank.bunny_waddle_flip
        aspect = pm.width() / max(1.0, pm.height())
        w_px = height_px * aspect
        rect = QRectF(-w_px * 0.5, -height_px, w_px, height_px)
        p.drawPixmap(rect, pm, QRectF(pm.rect()))
    else:
        base_key = "classic" if persona == "santa" else persona
        pm, pmeta = bank.get_persona_pm(base_key, facing_right)
        aspect = pm.width() / max(1.0, pm.height())
        w_px = height_px * aspect
        rect = QRectF(-w_px * 0.5, -height_px, w_px, height_px)

        if state == "grabbed":
            kick = math.sin(t * 28.0) * 6.5
            p.setBrush(QColor(225, 220, 218))
            p.setPen(QPen(QColor(175, 168, 166), 1.0))
            p.drawEllipse(QPointF(-w_px * 0.18, -4.0 + kick), w_px * 0.11, height_px * 0.065)
            p.drawEllipse(QPointF(w_px * 0.18, -4.0 - kick), w_px * 0.11, height_px * 0.065)

        p.drawPixmap(rect, pm, QRectF(pm.rect()))

        # Preserve Nano Banana's gorgeous 3D baked Pixar eyes 100% untouched at rest!
        # Only draw soft matte-white closed eyelids during natural blinks, and tiny surprised 'o' mouth when grabbed!
        baked = bool(pmeta.get("baked_eyes", False))
        le_fx, le_fy = pmeta["left_eye"]
        re_fx, re_fy = pmeta["right_eye"]
        if not facing_right:
            le_fx, re_fx = 1.0 - re_fx, 1.0 - le_fx
        eye_r = max(3.2, height_px * float(pmeta.get("eye_r_frac", 0.032)))

        if baked:
            if blink_amt > 0.55:
                for efx, efy in ((le_fx, le_fy), (re_fx, re_fy)):
                    ex = -w_px * 0.5 + efx * w_px
                    ey = -height_px + efy * height_px
                    # Soft clay eyelid cover + cute deadpan blink crease!
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(242, 238, 232, 245))
                    p.drawEllipse(QPointF(ex, ey), eye_r * 1.45, eye_r * 1.35)
                    p.setPen(QPen(QColor(115, 106, 100), max(1.5, eye_r * 0.36), Qt.SolidLine, Qt.RoundCap))
                    p.drawLine(QPointF(ex - eye_r * 1.05, ey + eye_r * 0.1), QPointF(ex + eye_r * 1.05, ey + eye_r * 0.1))
        else:
            max_shift = eye_r * 0.68
            for is_right, (efx, efy) in enumerate(((le_fx, le_fy), (re_fx, re_fy))):
                ex = -w_px * 0.5 + efx * w_px
                ey = -height_px + efy * height_px
                wall_bias = (0.46 if is_right else -0.46) * max_shift
                dx = mouse_x - (cx + ex)
                dy = mouse_y - (bottom_y + ey)
                dist = math.hypot(dx, dy)
                if dist < 420.0:
                    look_w = max(0.0, 1.0 - dist / 420.0)
                    ox = wall_bias * (1.0 - look_w * 0.55) + (dx / max(1.0, dist)) * max_shift * look_w * 0.85
                    oy = (dy / max(1.0, dist)) * max_shift * look_w * 0.70
                else:
                    ox, oy = wall_bias, 0.0
                if blink_amt > 0.55:
                    p.setPen(QPen(QColor(110, 102, 98), max(1.5, eye_r * 0.36), Qt.SolidLine, Qt.RoundCap))
                    p.drawLine(QPointF(ex - eye_r * 1.05, ey), QPointF(ex + eye_r * 1.05, ey))
                else:
                    p.setPen(QPen(QColor(18, 36, 58), 0.9))
                    p.setBrush(QColor(34, 82, 134))
                    p.drawEllipse(QPointF(ex + ox, ey + oy), eye_r, eye_r)
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(10, 16, 24))
                    p.drawEllipse(QPointF(ex + ox, ey + oy), eye_r * 0.54, eye_r * 0.54)
                    p.setBrush(QColor(255, 255, 255, 235))
                    p.drawEllipse(QPointF(ex + ox - eye_r * 0.32, ey + oy - eye_r * 0.32), eye_r * 0.28, eye_r * 0.28)

        if state == "grabbed":
            mx = 0.0
            my = -height_px * (0.62 if persona == "chubby" else 0.50)
            p.setBrush(QColor(168, 92, 102, 225))
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(mx, my), height_px * 0.032, height_px * 0.042)

        # Only put procedural Santa hat/scarf/antlers on 'santa'/'classic' (never cover custom hair/clothes!)
        if persona in ("santa", "classic"):
            if hat_style in (1, 3):
                draw_santa_hat(p, 0.0, -height_px * 0.77, height_px / 128.0, tilt_deg=-8.0 if facing_right else 8.0, bob=math.sin(t * 8.0))
            if hat_style in (2, 3):
                draw_scarf(p, 0.0, -height_px * 0.42, w_px * 0.66, flutter=math.sin(t * 6.5), primary=scarf_color)
            if hat_style == 4:
                draw_antlers(p, 0.0, -height_px * 0.78, height_px / 95.0)
                p.setBrush(QColor("#EF4444"))
                p.setPen(Qt.NoPen)
                p.drawEllipse(QPointF(0.0, -height_px * 0.51), height_px * 0.052, height_px * 0.052)
                p.setBrush(QColor(255, 255, 255, 200))
                p.drawEllipse(QPointF(-height_px * 0.015, -height_px * 0.525), height_px * 0.017, height_px * 0.017)

        if holding_snowball:
            sx = (w_px * 0.44) if facing_right else (-w_px * 0.44)
            sy = -height_px * 0.38
            sr = height_px * 0.125
            sg = QRadialGradient(sx - sr * 0.3, sy - sr * 0.3, sr * 1.3)
            sg.setColorAt(0.0, QColor("#FFFFFF"))
            sg.setColorAt(0.75, QColor("#E2EEFA"))
            sg.setColorAt(1.0, QColor("#BFD6EE"))
            p.setBrush(QBrush(sg))
            p.setPen(QPen(QColor(180, 205, 232), 1.0))
            p.drawEllipse(QPointF(sx, sy), sr, sr)

    # Snow-splatter & spinning cartoon stars if hit by a snowball!
    if hit_timer > 0.0:
        alpha = min(230, int(235 * min(1.0, hit_timer)))
        p.setBrush(QColor(250, 253, 255, alpha))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(-height_px * 0.06, -height_px * 0.54), height_px * 0.14, height_px * 0.10)
        p.drawEllipse(QPointF(height_px * 0.08, -height_px * 0.48), height_px * 0.09, height_px * 0.08)
        # Spinning yellow stars halo above ears!
        for k in range(3):
            ang = t * 6.5 + k * (math.tau / 3.0)
            stx = math.cos(ang) * height_px * 0.26
            sty = -height_px * 1.04 + math.sin(ang) * height_px * 0.07
            p.setBrush(QColor(255, 224, 72, alpha))
            p.drawEllipse(QPointF(stx, sty), 4.2, 4.2)

    p.restore()

    # Tiny floating reaction badge above bunny (e.g. '❄️', '❤️', '❗')
    if emote:
        p.save()
        ef = QFont("Segoe UI Emoji", 13)
        p.setFont(ef)
        p.drawText(QRectF(cx - 20, bottom_y - height_px - 28, 40, 24), Qt.AlignCenter, emote)
        p.restore()


def draw_christmas_tree(p: QPainter, cx: float, bottom_y: float, height_px: float, t: float, seed: int = 0):
    """Draw a lush 3D matte-clay snow-dusted Christmas tree with twinkling lights & golden topper star."""
    p.save()
    p.translate(cx, bottom_y)
    h = height_px
    w = h * 0.70

    # Ground shadow
    p.setBrush(QColor(24, 46, 76, 52))
    p.setPen(Qt.NoPen)
    p.drawEllipse(QPointF(0, -1), w * 0.42, h * 0.07)

    # Cozy clay trunk
    p.setBrush(QColor("#78350F"))
    p.drawRoundedRect(QRectF(-w * 0.11, -h * 0.16, w * 0.22, h * 0.16), 4, 4)

    # 3 plump rounded matte-clay evergreen tiers dusted with snow
    tiers = [
        (0.12, 0.48, 0.96),
        (0.36, 0.72, 0.76),
        (0.58, 0.90, 0.54),
    ]
    for idx, (y_bot_f, y_top_f, wf) in enumerate(tiers):
        yb = -h * y_bot_f
        yt = -h * y_top_f
        tw = w * wf * 0.5
        tier = QPainterPath()
        tier.moveTo(0, yt)
        tier.cubicTo(tw * 0.65, yt + (yb - yt) * 0.35, tw * 1.05, yb - 4, tw, yb)
        tier.quadTo(0, yb + h * 0.07, -tw, yb)
        tier.cubicTo(-tw * 1.05, yb - 4, -tw * 0.65, yt + (yb - yt) * 0.35, 0, yt)
        tier.closeSubpath()

        tg = QLinearGradient(-tw, yt, tw, yb)
        tg.setColorAt(0.0, QColor("#22C55E"))
        tg.setColorAt(0.52, QColor("#15803D"))
        tg.setColorAt(1.0, QColor("#14532D"))
        p.setBrush(QBrush(tg))
        p.setPen(QPen(QColor(20, 65, 36, 110), 1.0))
        p.drawPath(tier)

        # Soft snow dusting along lower lip of each tier
        snow = QPainterPath()
        snow.moveTo(-tw * 0.92, yb - 1.5)
        snow.quadTo(-tw * 0.45, yb + h * 0.055, 0, yb + h * 0.04)
        snow.quadTo(tw * 0.45, yb + h * 0.055, tw * 0.92, yb - 1.5)
        snow.quadTo(0, yb + h * 0.005, -tw * 0.92, yb - 1.5)
        p.setBrush(QColor(246, 251, 255, 225))
        p.setPen(Qt.NoPen)
        p.drawPath(snow)

    # Shiny ornaments + twinkling warm lights
    ornaments = [
        (-0.22, -0.24, "#EF4444"), (0.18, -0.26, "#FACC15"), (0.0, -0.34, "#38BDF8"),
        (-0.16, -0.47, "#FACC15"), (0.16, -0.50, "#EF4444"), (-0.02, -0.64, "#F472B6"),
        (0.09, -0.71, "#FACC15"),
    ]
    for k, (oxf, oyf, hex_c) in enumerate(ornaments):
        ox, oy = w * oxf, h * oyf
        col = QColor(hex_c)
        tw = 0.65 + 0.35 * math.sin(t * 3.8 + seed + k * 1.4)
        gr = 8.5 * tw
        rg = QRadialGradient(ox, oy, gr)
        rg.setColorAt(0.0, QColor(col.red(), col.green(), col.blue(), int(155 * tw)))
        rg.setColorAt(1.0, QColor(col.red(), col.green(), col.blue(), 0))
        p.setBrush(QBrush(rg))
        p.drawEllipse(QPointF(ox, oy), gr + 1.0, gr + 1.0)
        p.setBrush(col)
        p.drawEllipse(QPointF(ox, oy), 3.6, 3.6)
        p.setBrush(QColor(255, 255, 255, 210))
        p.drawEllipse(QPointF(ox - 1.0, oy - 1.0), 1.1, 1.1)

    # Glowing chunky golden topper star!
    sy = -h * 0.93
    sg_r = h * 0.16
    sg = QRadialGradient(0, sy, sg_r)
    sg.setColorAt(0.0, QColor(255, 232, 102, 185))
    sg.setColorAt(0.55, QColor(255, 200, 42, 65))
    sg.setColorAt(1.0, QColor(255, 200, 42, 0))
    p.setBrush(QBrush(sg))
    p.drawEllipse(QPointF(0, sy), sg_r + 1.0, sg_r + 1.0)

    star = QPolygonF()
    r_out = h * 0.088
    r_in = r_out * 0.44
    for i in range(10):
        ang = -math.pi * 0.5 + i * math.pi / 5.0
        rr = r_out if i % 2 == 0 else r_in
        star.append(QPointF(math.cos(ang) * rr, sy + math.sin(ang) * rr))
    p.setBrush(QColor("#FDE047"))
    p.setPen(QPen(QColor("#CA8A04"), 1.0))
    p.drawPolygon(star)
    p.restore()


def draw_snow_bunny(p: QPainter, cx: float, bottom_y: float, height_px: float, build_progress: float = 1.0):
    """Draw a hand-built sparkling snow-sculpted version of the ugly-cute bunny (雪兔)!"""
    if build_progress <= 0.05:
        return
    p.save()
    p.translate(cx, bottom_y)
    h = height_px * min(1.0, build_progress)
    w = h * 0.72

    # Soft shadow
    p.setBrush(QColor(30, 56, 90, 50))
    p.setPen(Qt.NoPen)
    p.drawEllipse(QPointF(0, -1), w * 0.44, h * 0.08)

    # Snow-pear body
    bg = QRadialGradient(-w * 0.15, -h * 0.42, h * 0.65)
    bg.setColorAt(0.0, QColor("#FFFFFF"))
    bg.setColorAt(0.68, QColor("#EBF4FF"))
    bg.setColorAt(1.0, QColor("#C6DBF2"))
    p.setBrush(QBrush(bg))
    p.setPen(QPen(QColor(175, 202, 232, 190), 1.2))
    # Plump lower snow belly
    p.drawEllipse(QPointF(0, -h * 0.30), w * 0.46, h * 0.32)
    if build_progress > 0.45:
        # Upper snow head dome
        p.drawEllipse(QPointF(0, -h * 0.60), w * 0.34, h * 0.25)
    if build_progress > 0.72:
        # Cute chunky snow bunny ears!
        p.drawEllipse(QPointF(-w * 0.16, -h * 0.87), w * 0.11, h * 0.16)
        p.drawEllipse(QPointF(w * 0.16, -h * 0.87), w * 0.11, h * 0.16)
        # Crooked pebble WALL-EYES!
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#1E293B"))
        p.drawEllipse(QPointF(-w * 0.19, -h * 0.63), 3.3, 3.3)
        p.drawEllipse(QPointF(w * 0.21, -h * 0.62), 3.3, 3.3)
        # Tiny carrot nose!
        carrot = QPolygonF([
            QPointF(-2, -h * 0.56), QPointF(10, -h * 0.54), QPointF(-2, -h * 0.51)
        ])
        p.setBrush(QColor("#F97316"))
        p.drawPolygon(carrot)
        # Twig arms
        p.setPen(QPen(QColor("#78350F"), 2.2, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(-w * 0.38, -h * 0.42), QPointF(-w * 0.56, -h * 0.54))
        p.drawLine(QPointF(w * 0.38, -h * 0.42), QPointF(w * 0.56, -h * 0.52))
        # Cozy red scarf!
        draw_scarf(p, 0, -h * 0.45, w * 0.64, flutter=0.2, primary="#E11D48")
    p.restore()


def draw_gift_box(p: QPainter, cx: float, cy: float, size: float, color_idx: int = 0, parachute: bool = False, sway: float = 0.0):
    """Draw a glossy Christmas gift box (with optional festive striped parachute while descending!)."""
    palettes = [
        ("#EF4444", "#FDE047"),
        ("#10B981", "#FEF08A"),
        ("#3B82F6", "#F8FAFC"),
        ("#EC4899", "#FDE047"),
    ]
    box_c, rib_c = palettes[color_idx % len(palettes)]

    p.save()
    p.translate(cx, cy)
    if parachute:
        p.rotate(sway * 12.0)
        # Parachute strings
        p.setPen(QPen(QColor(240, 246, 255, 190), 1.2))
        p.drawLine(QPointF(-size * 0.42, -size * 0.5), QPointF(-size * 0.85, -size * 1.45))
        p.drawLine(QPointF(size * 0.42, -size * 0.5), QPointF(size * 0.85, -size * 1.45))
        p.drawLine(QPointF(0, -size * 0.5), QPointF(0, -size * 1.55))
        # Cute dome canopy
        canopy = QPainterPath()
        canopy.moveTo(-size * 0.90, -size * 1.42)
        canopy.cubicTo(-size * 0.90, -size * 2.25, size * 0.90, -size * 2.25, size * 0.90, -size * 1.42)
        canopy.closeSubpath()
        p.setBrush(QColor(box_c))
        p.setPen(QPen(QColor(255, 255, 255, 200), 1.2))
        p.drawPath(canopy)
        # White center stripe on parachute
        mid = QPainterPath()
        mid.moveTo(-size * 0.30, -size * 1.42)
        mid.cubicTo(-size * 0.25, -size * 2.15, size * 0.25, -size * 2.15, size * 0.30, -size * 1.42)
        mid.closeSubpath()
        p.setBrush(QColor("#FFFFFF"))
        p.setPen(Qt.NoPen)
        p.drawPath(mid)

    # Box body + lid + cross ribbon + bow
    hs = size * 0.5
    p.setBrush(QColor(box_c))
    p.setPen(QPen(QColor(0, 0, 0, 55), 1.0))
    p.drawRoundedRect(QRectF(-hs, -hs, size, size), 4, 4)
    p.setBrush(QColor(rib_c))
    p.setPen(Qt.NoPen)
    p.drawRect(QRectF(-size * 0.12, -hs, size * 0.24, size))
    p.drawRect(QRectF(-hs, -size * 0.12, size, size * 0.24))
    # Bow loops
    p.setPen(QPen(QColor(rib_c), 2.4))
    p.setBrush(Qt.NoBrush)
    p.drawEllipse(QPointF(-size * 0.18, -hs - 3), size * 0.16, size * 0.11)
    p.drawEllipse(QPointF(size * 0.18, -hs - 3), size * 0.16, size * 0.11)
    p.restore()


def draw_snowplow_bunny(p: QPainter, bank: SpriteBank, cx: float, bottom_y: float, facing_right: bool, t: float, mouse_x: float, mouse_y: float):
    """Draw a chunky 3D-clay bright yellow mini snowplow truck driven by our Santa-hat ugly-cute bunny!"""
    p.save()
    p.translate(cx, bottom_y)
    if not facing_right:
        p.scale(-1.0, 1.0)

    # Engine rumble micro-bounce
    vib = math.sin(t * 28.0) * 1.2
    p.translate(0, vib)

    # Warm glowing headlight cone pointing forward!
    cone = QPolygonF([QPointF(42, -26), QPointF(112, -46), QPointF(112, -4)])
    cg = QLinearGradient(42, -26, 112, -26)
    cg.setColorAt(0.0, QColor(255, 238, 130, 115))
    cg.setColorAt(1.0, QColor(255, 238, 130, 0))
    p.setBrush(QBrush(cg))
    p.setPen(Qt.NoPen)
    p.drawPolygon(cone)

    # Cute ugly-cute bunny driver popping out of the open yellow toy cab!
    draw_live_bunny(
        p, bank,
        cx=-6.0, bottom_y=-24.0, height_px=64.0,
        facing_right=True, state="idle", t=t,
        mouse_x=mouse_x if facing_right else cx * 2 - mouse_x, mouse_y=mouse_y,
        hat_style=1, squash_x=1.0, squash_y=1.0, tilt_deg=3.0,
    )

    # Chunky 3D bright yellow snowplow truck chassis
    body_g = QLinearGradient(0, -42, 0, -10)
    body_g.setColorAt(0.0, QColor("#FDE047"))
    body_g.setColorAt(0.55, QColor("#FACC15"))
    body_g.setColorAt(1.0, QColor("#CA8A04"))
    p.setBrush(QBrush(body_g))
    p.setPen(QPen(QColor("#A16207"), 1.6))
    p.drawRoundedRect(QRectF(-44, -36, 86, 26), 9, 9)
    # Front hood bump & cab frame
    p.drawRoundedRect(QRectF(12, -46, 30, 18), 6, 6)
    # Festive red stripe along side
    p.setBrush(QColor("#EF4444"))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(QRectF(-38, -24, 72, 5.5), 2.5, 2.5)

    # Curved metallic snowplow blade at front!
    blade = QPainterPath()
    blade.moveTo(42, -32)
    blade.quadTo(58, -18, 62, -4)
    blade.lineTo(52, -3)
    blade.quadTo(46, -16, 37, -26)
    blade.closeSubpath()
    bg = QLinearGradient(42, -32, 62, -3)
    bg.setColorAt(0.0, QColor("#F1F5F9"))
    bg.setColorAt(0.5, QColor("#CBD5E1"))
    bg.setColorAt(1.0, QColor("#64748B"))
    p.setBrush(QBrush(bg))
    p.setPen(QPen(QColor("#475569"), 1.4))
    p.drawPath(blade)

    # Headlight bulb
    p.setBrush(QColor("#FEF08A"))
    p.drawEllipse(QPointF(42, -36), 4.5, 4.5)

    # Chunky black rubber wheels with rotating hubcaps
    for wx in (-24.0, 22.0):
        p.setBrush(QColor("#1E293B"))
        p.setPen(QPen(QColor("#0F172A"), 1.5))
        p.drawEllipse(QPointF(wx, -11.0), 12.5, 12.5)
        p.setBrush(QColor("#E2E8F0"))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(wx, -11.0), 5.2, 5.2)

    p.restore()


def draw_santa_sleigh(p: QPainter, bank: SpriteBank, cx: float, cy: float, facing_right: bool, t: float):
    """Draw a magical red-and-gold Christmas sleigh driven by Santa bunny and pulled by TWO flying antlered bunnies!"""
    p.save()
    p.translate(cx, cy)
    if not facing_right:
        p.scale(-1.0, 1.0)

    bob = math.sin(t * 4.5) * 4.5
    p.translate(0, bob)

    # Golden glowing harness reins connecting sleigh to the two flying reindeer-bunnies!
    p.setPen(QPen(QColor(253, 224, 71, 215), 2.0))
    p.drawLine(QPointF(-22, -6), QPointF(54, -4 + math.sin(t * 6.0) * 5.0))
    p.drawLine(QPointF(-22, -4), QPointF(112, -8 + math.sin(t * 6.0 + 1.1) * 5.0))

    # Santa bunny driver sitting proudly inside sleigh!
    draw_live_bunny(
        p, bank,
        cx=-58.0, bottom_y=6.0, height_px=68.0,
        facing_right=True, state="idle", t=t,
        mouse_x=cx + 200, mouse_y=cy, hat_style=1, tilt_deg=-5.0,
    )
    # Pile of colorful gift boxes in back of sleigh
    draw_gift_box(p, -92, -16, 20, color_idx=1)
    draw_gift_box(p, -78, -22, 18, color_idx=2)

    # Golden sleigh runner blade
    runner = QPainterPath()
    runner.moveTo(-110, 20)
    runner.lineTo(-10, 20)
    runner.cubicTo(14, 20, 18, 4, 6, -2)
    p.setPen(QPen(QColor("#FACC15"), 4.2, Qt.SolidLine, Qt.RoundCap))
    p.setBrush(Qt.NoBrush)
    p.drawPath(runner)

    # Curved red velvet sleigh hull
    hull = QPainterPath()
    hull.moveTo(-108, -16)
    hull.quadTo(-102, 14, -76, 14)
    hull.lineTo(-18, 14)
    hull.cubicTo(-4, 14, 4, -8, -12, -16)
    hull.quadTo(-48, -4, -108, -16)
    hull.closeSubpath()
    sg = QLinearGradient(-108, -16, 0, 14)
    sg.setColorAt(0.0, QColor("#DC2626"))
    sg.setColorAt(1.0, QColor("#991B1B"))
    p.setBrush(QBrush(sg))
    p.setPen(QPen(QColor("#FDE047"), 2.4))
    p.drawPath(hull)

    # TWO adorable flying ugly-cute reindeer-bunnies pulling the sleigh!
    for rx, phase in ((58.0, 0.0), (118.0, 1.1)):
        rbob = math.sin(t * 6.2 + phase) * 6.5
        draw_live_bunny(
            p, bank,
            cx=rx, bottom_y=20.0 + rbob, height_px=56.0,
            facing_right=True, state="idle", t=t + phase,
            mouse_x=cx + 300, mouse_y=cy, hat_style=4, tilt_deg=14.0,
        )

    p.restore()
