"""Autonomous SnowBunny Desktop world simulation:
  - Multi-layer parallax snowfall & blizzard gusts
  - Taskbar snowdrift heightfield (real snowplow clearing + gradual refill!)
  - Real-time Win32 open window top-edge snowdrifts & twinkling string lights
  - Autonomous Ugly-Cute Bunnies: waddling, staring at your cursor, rolling snowballs,
    building snow-bunnies (雪兔), having physical parabolic snowball fights, climbing
    onto open windows, and dangling/kicking hilariously when grabbed by your mouse!
  - Mini yellow snowplow bunny clearing taskbar snow
  - Flying reindeer-bunny Santa sleigh dropping clickable parachuting gifts!
"""
from dataclasses import dataclass, field
import math
import random
from typing import Callable

from win_tracker import WindowLedge


@dataclass
class Snowflake:
    x: float
    y: float
    vx: float
    vy: float
    r: float
    alpha: int
    phase: float


@dataclass
class SnowballProj:
    x: float
    y: float
    vx: float
    vy: float
    r: float = 6.5
    owner_id: int = -1
    alive: bool = True


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    r: float
    color: tuple[int, int, int]
    life: float
    max_life: float


@dataclass
class GiftItem:
    x: float
    y: float
    vy: float
    color_idx: int
    landed: bool = False
    sway_phase: float = 0.0
    size: float = 28.0


@dataclass
class TreeItem:
    x: float
    height: float
    seed: int


@dataclass
class SnowBunnyProp:
    x: float
    y: float
    height: float
    progress: float = 0.2


BUNNY_PERSONAS = [
    ("kun", "🏀 银灰中分坤兔"),
    ("twintails", "🎀 粉紫双马尾兔"),
    ("chubby", "🍔 超大肥宅胖兔"),
    ("goggles", "🥽 护目镜夹克兔"),
    ("tracksuit", "🏃 三道杠外套兔"),
    ("overalls", "👖 奶油背带裤兔"),
    ("santa", "🎅 圣诞帽萌兔"),
]


@dataclass
class BunnyEntity:
    bid: int
    x: float
    y: float  # bottom foot Y
    vx: float = 0.0
    vy: float = 0.0
    height: float = 86.0
    facing_right: bool = True
    state: str = "waddle"  # waddle | idle | throw | roll_snowball | grabbed | falling | hit
    timer: float = 2.0
    persona: str = "santa"
    hat_style: int = 1
    scarf_color: str = "#DC2626"
    blink_t: float = 2.4
    blink_amt: float = 0.0
    hit_timer: float = 0.0
    squash_x: float = 1.0
    squash_y: float = 1.0
    tilt_deg: float = 0.0
    on_window_hwnd: int = 0  # 0 = taskbar, else hwnd of open window top edge
    emote: str = ""
    emote_t: float = 0.0
    roll_ball_r: float = 0.0
    target_snow_bunny_x: float = 0.0
    throw_fired: bool = False
    throw_target_x: float = 0.0
    throw_target_y: float = 0.0


@dataclass
class SnowplowEntity:
    active: bool = False
    x: float = -120.0
    facing_right: bool = True
    speed: float = 108.0


@dataclass
class SleighEntity:
    active: bool = False
    x: float = -220.0
    y: float = 140.0
    facing_right: bool = True
    speed: float = 185.0
    next_drop_x: float = 300.0


class SnowBunnyWorld:
    def __init__(self, screen_w: int, screen_h: int, taskbar_y: int, on_sfx: Callable[[str], None] | None = None):
        self.w = max(800, screen_w)
        self.h = max(600, screen_h)
        self.taskbar_y = taskbar_y
        self.on_sfx = on_sfx or (lambda _name: None)

        # User toggles (matching SnowTale dark control panel!)
        self.snowing = True
        self.window_snow = True
        self.taskbar_snow = True
        self.blizzard = False

        # World time & open window ledges
        self.t = 0.0
        self.ledges: list[WindowLedge] = []
        self.window_snow_depth: dict[int, float] = {}

        # Taskbar snowdrift heightfield (64 segments across screen)
        self.drift_n = 64
        self.drift_h = [11.0 + 4.5 * math.sin(i * 0.55) for i in range(self.drift_n)]

        # Entities
        self.flakes: list[Snowflake] = []
        self.snowballs: list[SnowballProj] = []
        self.particles: list[Particle] = []
        self.gifts: list[GiftItem] = []
        self.trees: list[TreeItem] = []
        self.snow_bunnies: list[SnowBunnyProp] = []
        self.bunnies: list[BunnyEntity] = []
        self.plow = SnowplowEntity()
        self.sleigh = SleighEntity()

        self._next_bid = 1
        self._sleigh_cooldown = 16.0
        self._plow_cooldown = 11.0
        self.grabbed_bunny: BunnyEntity | None = None
        self._grab_off_x = 0.0
        self._grab_off_y = 0.0
        self._prev_mouse_x = 0.0
        self._prev_mouse_y = 0.0

        self._seed_initial_scene()

    def _seed_initial_scene(self):
        # Seed lovely ambient snowfall right away
        for _ in range(135):
            self.flakes.append(self._make_flake(random_y=True))

        # Place 3 cozy 3D clay Christmas trees along taskbar (spaced cleanly away from center)
        tree_xs = [self.w * 0.14, self.w * 0.54, self.w * 0.84]
        for idx, tx in enumerate(tree_xs):
            self.trees.append(TreeItem(x=tx, height=82.0 + (idx % 2) * 18.0, seed=idx * 7))

        # Seed 2 festive gift boxes & 1 adorable hand-built snow-bunny (雪兔)
        self.gifts.append(GiftItem(x=self.w * 0.19, y=self.taskbar_y - 16, vy=0, color_idx=0, landed=True))
        self.gifts.append(GiftItem(x=self.w * 0.80, y=self.taskbar_y - 16, vy=0, color_idx=1, landed=True))
        self.snow_bunnies.append(SnowBunnyProp(x=self.w * 0.44, y=self.taskbar_y - 4, height=68.0, progress=1.0))

        # Spawn the ENTIRE 7-character All-Star Ugly-Cute Bunny Family right across the snowy taskbar!
        starts = [
            (self.w * 0.22, "kun", 0, "#DC2626", True, "idle"),
            (self.w * 0.30, "twintails", 0, "#EC4899", False, "waddle"),
            (self.w * 0.38, "chubby", 0, "#DC2626", True, "idle"),
            (self.w * 0.49, "goggles", 0, "#DC2626", False, "waddle"),
            (self.w * 0.61, "tracksuit", 0, "#2563EB", True, "waddle"),
            (self.w * 0.69, "overalls", 0, "#16A34A", False, "idle"),
            (self.w * 0.77, "santa", 1, "#DC2626", True, "waddle"),
        ]
        for bx, persona, hat, sc, fr, st in starts:
            b = self.spawn_bunny(x=bx, y=self.taskbar_y - 4, persona=persona, hat_style=hat, scarf_color=sc)
            b.facing_right = fr
            b.state = st
            b.timer = random.uniform(1.6, 3.8)

    def _make_flake(self, random_y: bool = False) -> Snowflake:
        depth = random.random()
        r = 1.6 + depth * 3.8
        vy = 32.0 + depth * 64.0
        if self.blizzard:
            vy *= 1.65
        return Snowflake(
            x=random.uniform(-40, self.w + 40),
            y=random.uniform(0, self.taskbar_y) if random_y else random.uniform(-30, -4),
            vx=random.uniform(-16, 18) + (55.0 if self.blizzard else 0.0),
            vy=vy,
            r=r,
            alpha=int(130 + depth * 120),
            phase=random.uniform(0, math.tau),
        )

    def spawn_bunny(
        self,
        x: float | None = None,
        y: float | None = None,
        persona: str | None = None,
        hat_style: int | None = None,
        scarf_color: str | None = None,
    ) -> BunnyEntity:
        if len(self.bunnies) >= 16:
            b = self.bunnies[0]
            b.emote = "❤️"
            b.emote_t = 1.5
            return b
        bx = x if x is not None else random.uniform(self.w * 0.16, self.w * 0.84)
        by = y if y is not None else (self.taskbar_y - 4)
        if not persona or persona == "random":
            persona = random.choice([k for k, _ in BUNNY_PERSONAS])
        hat = hat_style if hat_style is not None else (1 if persona == "santa" else 0)
        sc = scarf_color or random.choice(["#DC2626", "#E11D48", "#16A34A", "#2563EB", "#D97706"])
        base_h = random.uniform(90.0, 100.0) if persona == "chubby" else random.uniform(82.0, 92.0)
        b = BunnyEntity(
            bid=self._next_bid,
            x=bx,
            y=by,
            height=base_h,
            facing_right=random.choice([True, False]),
            persona=persona,
            hat_style=hat,
            scarf_color=sc,
            blink_t=random.uniform(1.5, 4.2),
        )
        self._next_bid += 1
        self.bunnies.append(b)
        return b

    def summon_snowplow(self):
        if self.plow.active:
            return
        self.plow.active = True
        self.plow.facing_right = random.choice([True, False])
        self.plow.x = -110.0 if self.plow.facing_right else (self.w + 110.0)
        self.on_sfx("bunny_boing")

    def summon_sleigh(self):
        if self.sleigh.active:
            return
        self.sleigh.active = True
        self.sleigh.facing_right = random.choice([True, False])
        self.sleigh.x = -240.0 if self.sleigh.facing_right else (self.w + 240.0)
        self.sleigh.y = random.uniform(max(105.0, self.h * 0.12), min(260.0, self.h * 0.24))
        self.sleigh.next_drop_x = self.w * (0.28 if self.sleigh.facing_right else 0.72)
        self.on_sfx("sleigh_bells")

    def trigger_snowball_fight(self):
        """Force two taskbar bunnies to immediately throw snowballs at each other!"""
        cands = [b for b in self.bunnies if b.state in ("waddle", "idle")]
        if len(cands) < 2:
            return
        a, b = random.sample(cands, 2)
        self._start_throw(a, b)
        self._start_throw(b, a)

    def _start_throw(self, thrower: BunnyEntity, target: BunnyEntity):
        thrower.state = "throw"
        thrower.timer = 0.78
        thrower.throw_fired = False
        thrower.facing_right = target.x >= thrower.x
        thrower.throw_target_x = target.x
        thrower.throw_target_y = target.y - target.height * 0.55
        thrower.emote = "❄️"
        thrower.emote_t = 0.9

    def spawn_burst(self, x: float, y: float, count: int = 12, colors=None):
        cols = colors or [(255, 255, 255), (224, 242, 254), (253, 224, 71)]
        for _ in range(count):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(45, 175)
            self.particles.append(
                Particle(
                    x=x,
                    y=y,
                    vx=math.cos(ang) * spd,
                    vy=math.sin(ang) * spd - 45.0,
                    r=random.uniform(2.5, 5.5),
                    color=random.choice(cols),
                    life=random.uniform(0.4, 0.85),
                    max_life=0.85,
                )
            )

    def hit_test_interactive(self, mx: float, my: float) -> str:
        """Return 'bunny' | 'gift' | '' so overlay smoothly toggles Win32 click-through!"""
        if self.grabbed_bunny is not None:
            return "bunny"
        for b in reversed(self.bunnies):
            bw = b.height * 0.78
            if abs(mx - b.x) <= bw * 0.52 and (b.y - b.height - 10) <= my <= (b.y + 8):
                return "bunny"
        for g in reversed(self.gifts):
            if abs(mx - g.x) <= g.size * 0.75 and abs(my - g.y) <= g.size * 0.85:
                return "gift"
        return ""

    def on_mouse_down(self, mx: float, my: float) -> bool:
        self._prev_mouse_x, self._prev_mouse_y = mx, my
        # Check bunnies first (grab & drag!)
        for b in reversed(self.bunnies):
            bw = b.height * 0.78
            if abs(mx - b.x) <= bw * 0.52 and (b.y - b.height - 10) <= my <= (b.y + 8):
                self.grabbed_bunny = b
                b.state = "grabbed"
                b.on_window_hwnd = 0
                b.vx = 0.0
                b.vy = 0.0
                b.emote = "❗"
                b.emote_t = 1.1
                self._grab_off_x = b.x - mx
                self._grab_off_y = b.y - my
                self.on_sfx("bunny_boing")
                return True

        # Check clickable gift boxes (pop open -> spawn cute bunny or tree!)
        for g in list(self.gifts):
            if abs(mx - g.x) <= g.size * 0.8 and abs(my - g.y) <= g.size * 0.9:
                self.gifts.remove(g)
                self.spawn_burst(g.x, g.y, count=18, colors=[(239, 68, 68), (253, 224, 71), (56, 189, 248), (255, 255, 255)])
                self.on_sfx("gift_pop")
                if len(self.bunnies) < 12:
                    nb = self.spawn_bunny(x=g.x, y=min(self.taskbar_y - 4, g.y + 12))
                    nb.state = "falling"
                    nb.vy = -180.0
                    nb.emote = "🎉"
                    nb.emote_t = 1.6
                elif len(self.trees) < 6:
                    self.trees.append(TreeItem(x=g.x, height=random.uniform(76, 102), seed=random.randint(1, 99)))
                return True
        return False

    def on_mouse_move(self, mx: float, my: float):
        if self.grabbed_bunny is not None:
            dx = mx - self._prev_mouse_x
            b = self.grabbed_bunny
            b.x = max(35.0, min(self.w - 35.0, mx + self._grab_off_x))
            b.y = max(b.height + 10.0, min(self.taskbar_y, my + self._grab_off_y))
            b.tilt_deg = max(-28.0, min(28.0, -dx * 1.15))
            b.vx = max(-360.0, min(360.0, dx * 18.0))
        self._prev_mouse_x, self._prev_mouse_y = mx, my

    def on_mouse_up(self):
        if self.grabbed_bunny is not None:
            b = self.grabbed_bunny
            b.state = "falling"
            b.vy = -40.0
            b.tilt_deg = 0.0
            self.grabbed_bunny = None

    def update_ledges(self, ledges: list[WindowLedge]):
        self.ledges = ledges
        active_ids = {ld.hwnd for ld in ledges}
        for hid in list(self.window_snow_depth.keys()):
            if hid not in active_ids:
                del self.window_snow_depth[hid]
        for ld in ledges:
            if ld.hwnd not in self.window_snow_depth:
                self.window_snow_depth[ld.hwnd] = 10.0

    def _find_ledge(self, hwnd: int) -> WindowLedge | None:
        for ld in self.ledges:
            if ld.hwnd == hwnd:
                return ld
        return None

    def step(self, dt: float):
        dt = min(0.05, max(0.001, dt))
        self.t += dt

        # 1. Snowflakes physics & snow accumulation
        target_flakes = (320 if self.blizzard else 145) if self.snowing else 0
        if len(self.flakes) < target_flakes:
            for _ in range(min(8, target_flakes - len(self.flakes))):
                self.flakes.append(self._make_flake(random_y=False))
        elif len(self.flakes) > target_flakes + 10:
            self.flakes = self.flakes[:target_flakes]

        wind = (88.0 if self.blizzard else 14.0) * math.sin(self.t * 0.45) + (42.0 if self.blizzard else 0.0)
        for fl in self.flakes:
            fl.x += (fl.vx + wind * 0.35 + math.sin(self.t * 2.0 + fl.phase) * 14.0) * dt
            fl.y += fl.vy * (1.45 if self.blizzard else 1.0) * dt
            if fl.x > self.w + 45:
                fl.x = -35
            elif fl.x < -45:
                fl.x = self.w + 35

            # Check collision with open window tops when window_snow is ON
            hit_ledge = False
            if self.window_snow:
                for ld in self.ledges:
                    if ld.left <= fl.x <= ld.right and ld.top - 8 <= fl.y <= ld.top + 6:
                        cur_d = self.window_snow_depth.get(ld.hwnd, 8.0)
                        self.window_snow_depth[ld.hwnd] = min(20.0, cur_d + (0.045 if self.blizzard else 0.015))
                        hit_ledge = True
                        break

            if hit_ledge or fl.y >= self.taskbar_y - 4:
                if not hit_ledge and self.taskbar_snow:
                    idx = max(0, min(self.drift_n - 1, int((fl.x / self.w) * self.drift_n)))
                    self.drift_h[idx] = min(24.0, self.drift_h[idx] + (0.14 if self.blizzard else 0.045))
                if self.snowing:
                    fl.x = random.uniform(-30, self.w + 30)
                    fl.y = random.uniform(-25, -4)
                else:
                    fl.y = self.h + 100

        # Smooth taskbar snowdrift slightly so it stays fluffy & organic
        if self.taskbar_snow:
            for i in range(1, self.drift_n - 1):
                self.drift_h[i] = self.drift_h[i] * 0.96 + 0.02 * (self.drift_h[i - 1] + self.drift_h[i + 1])

        # 2. Periodic autonomous snowplow & Santa sleigh cameo!
        self._plow_cooldown -= dt
        if self._plow_cooldown <= 0 and not self.plow.active and self.taskbar_snow:
            self.summon_snowplow()
            self._plow_cooldown = random.uniform(26.0, 42.0)

        if self.plow.active:
            dir_s = 1.0 if self.plow.facing_right else -1.0
            self.plow.x += dir_s * self.plow.speed * dt
            # Push down taskbar snowdrift right in front of blade & spray festive snow sparks!
            blade_x = self.plow.x + dir_s * 56.0
            b_idx = int((blade_x / self.w) * self.drift_n)
            for k in range(max(0, b_idx - 2), min(self.drift_n, b_idx + 3)):
                self.drift_h[k] = max(4.0, self.drift_h[k] - dt * 28.0)
            if random.random() < 0.45:
                self.particles.append(
                    Particle(
                        x=blade_x,
                        y=self.taskbar_y - 8,
                        vx=dir_s * random.uniform(35, 95),
                        vy=-random.uniform(45, 110),
                        r=random.uniform(2.5, 4.8),
                        color=(245, 252, 255),
                        life=0.45,
                        max_life=0.45,
                    )
                )
            if (self.plow.facing_right and self.plow.x > self.w + 140) or (not self.plow.facing_right and self.plow.x < -140):
                self.plow.active = False

        self._sleigh_cooldown -= dt
        if self._sleigh_cooldown <= 0 and not self.sleigh.active:
            self.summon_sleigh()
            self._sleigh_cooldown = random.uniform(32.0, 50.0)

        if self.sleigh.active:
            dir_s = 1.0 if self.sleigh.facing_right else -1.0
            self.sleigh.x += dir_s * self.sleigh.speed * dt
            # Golden stardust trail behind sleigh!
            if random.random() < 0.55:
                self.particles.append(
                    Particle(
                        x=self.sleigh.x - dir_s * 95.0,
                        y=self.sleigh.y + random.uniform(-8, 16),
                        vx=-dir_s * random.uniform(15, 45),
                        vy=random.uniform(8, 35),
                        r=random.uniform(2.0, 4.2),
                        color=random.choice([(253, 224, 71), (255, 248, 200), (251, 146, 60)]),
                        life=0.65,
                        max_life=0.65,
                    )
                )
            # Drop parachuting Christmas gift!
            passed_drop = (self.sleigh.facing_right and self.sleigh.x >= self.sleigh.next_drop_x) or (
                not self.sleigh.facing_right and self.sleigh.x <= self.sleigh.next_drop_x
            )
            if passed_drop and len(self.gifts) < 6:
                self.gifts.append(
                    GiftItem(
                        x=self.sleigh.x - dir_s * 65.0,
                        y=self.sleigh.y + 18.0,
                        vy=52.0,
                        color_idx=random.randint(0, 3),
                        landed=False,
                        sway_phase=random.uniform(0, math.tau),
                    )
                )
                self.sleigh.next_drop_x += dir_s * (self.w * 0.34)
            if (self.sleigh.facing_right and self.sleigh.x > self.w + 280) or (not self.sleigh.facing_right and self.sleigh.x < -280):
                self.sleigh.active = False

        # 3. Parachuting gift boxes
        for g in self.gifts:
            if not g.landed:
                g.sway_phase += dt * 3.2
                g.x += math.sin(g.sway_phase) * 28.0 * dt
                g.y += g.vy * dt
                if g.y >= self.taskbar_y - g.size * 0.55:
                    g.y = self.taskbar_y - g.size * 0.55
                    g.landed = True
                    self.spawn_burst(g.x, g.y + 10, count=6, colors=[(255, 255, 255)])

        # 4. Parabolic snowballs & direct hit detection!
        for sb in self.snowballs:
            if not sb.alive:
                continue
            sb.vy += 420.0 * dt
            sb.x += sb.vx * dt
            sb.y += sb.vy * dt
            if sb.y >= self.taskbar_y - 4 or sb.x < -30 or sb.x > self.w + 30:
                sb.alive = False
                self.spawn_burst(sb.x, min(sb.y, self.taskbar_y - 6), count=7, colors=[(255, 255, 255), (219, 234, 254)])
                continue
            for b in self.bunnies:
                if b.bid == sb.owner_id or b.state == "grabbed":
                    continue
                if abs(sb.x - b.x) <= b.height * 0.34 and (b.y - b.height * 0.92) <= sb.y <= (b.y - b.height * 0.12):
                    sb.alive = False
                    b.hit_timer = 2.2
                    b.squash_x = 1.24
                    b.squash_y = 0.78
                    b.emote = "💫"
                    b.emote_t = 1.6
                    self.spawn_burst(sb.x, sb.y, count=14, colors=[(255, 255, 255), (224, 242, 254), (253, 224, 71)])
                    self.on_sfx("snowball_poof")
                    break
        self.snowballs = [sb for sb in self.snowballs if sb.alive]

        # 5. Update particles
        for pt in self.particles:
            pt.life -= dt
            pt.vy += 180.0 * dt
            pt.x += pt.vx * dt
            pt.y += pt.vy * dt
        self.particles = [pt for pt in self.particles if pt.life > 0]

        # 6. Autonomous Ugly-Cute Bunny AI!
        for b in self.bunnies:
            # Relax elastic clay squash-and-stretch smoothly back to 1.0
            b.squash_x += (1.0 - b.squash_x) * min(1.0, dt * 10.0)
            b.squash_y += (1.0 - b.squash_y) * min(1.0, dt * 10.0)
            if b.hit_timer > 0:
                b.hit_timer = max(0.0, b.hit_timer - dt)
            if b.emote_t > 0:
                b.emote_t = max(0.0, b.emote_t - dt)
                if b.emote_t <= 0:
                    b.emote = ""

            # Natural periodic deadpan blink
            b.blink_t -= dt
            if b.blink_t <= 0:
                b.blink_amt = 1.0
                if b.blink_t <= -0.14:
                    b.blink_amt = 0.0
                    b.blink_t = random.uniform(2.2, 5.4)

            if b.state == "grabbed":
                continue

            if b.state == "falling":
                b.vy += 680.0 * dt
                b.x = max(40.0, min(self.w - 40.0, b.x + b.vx * dt))
                b.vx *= 0.96
                prev_y = b.y
                b.y += b.vy * dt

                # Land softly onto an open visible window top edge if falling across it!
                landed = False
                if b.vy > 0 and self.window_snow:
                    for ld in self.ledges:
                        if ld.left + 28 <= b.x <= ld.right - 28 and prev_y <= ld.top + 8 and b.y >= ld.top:
                            b.y = float(ld.top)
                            b.vy = 0.0
                            b.vx = 0.0
                            b.on_window_hwnd = ld.hwnd
                            b.state = "idle"
                            b.timer = random.uniform(2.0, 4.5)
                            b.squash_x = 1.24
                            b.squash_y = 0.78
                            self.spawn_burst(b.x, b.y, count=8, colors=[(255, 255, 255)])
                            self.on_sfx("bunny_boing")
                            landed = True
                            break

                if not landed and b.y >= self.taskbar_y - 4:
                    b.y = float(self.taskbar_y - 4)
                    b.vy = 0.0
                    b.vx = 0.0
                    b.on_window_hwnd = 0
                    b.state = "idle"
                    b.timer = random.uniform(1.6, 3.6)
                    b.squash_x = 1.26
                    b.squash_y = 0.76
                    self.spawn_burst(b.x, b.y, count=9, colors=[(255, 255, 255)])
                    self.on_sfx("bunny_boing")
                continue

            # If standing on an open window ledge, track its live position (fall gracefully if closed/moved!)
            min_x, max_x = 55.0, float(self.w - 55.0)
            if b.on_window_hwnd != 0:
                ld = self._find_ledge(b.on_window_hwnd)
                if ld is None or not self.window_snow:
                    b.on_window_hwnd = 0
                    b.state = "falling"
                    b.vy = 0.0
                    continue
                b.y = float(ld.top)
                min_x = float(ld.left + 32)
                max_x = float(ld.right - 32)
                if b.x < min_x or b.x > max_x:
                    b.x = max(min_x, min(max_x, b.x))
            else:
                b.y = float(self.taskbar_y - 4)

            # Behavioral state machine
            b.timer -= dt
            if b.state == "waddle":
                base_spd = 30.0 if b.persona == "chubby" else 46.0
                spd = base_spd if b.hit_timer <= 0 else 16.0
                dir_s = 1.0 if b.facing_right else -1.0
                b.x += dir_s * spd * dt
                b.tilt_deg = math.sin(self.t * (7.5 if b.persona == "chubby" else 10.5) + b.bid) * 6.5
                if b.x <= min_x:
                    b.x = min_x
                    b.facing_right = True
                elif b.x >= max_x:
                    b.x = max_x
                    b.facing_right = False
                if b.timer <= 0:
                    b.tilt_deg = 0.0
                    self._pick_next_action(b)

            elif b.state == "idle":
                b.tilt_deg = math.sin(self.t * 2.2 + b.bid) * 1.8
                if b.timer <= 0:
                    self._pick_next_action(b)

            elif b.state == "throw":
                b.tilt_deg = (-11.0 if b.facing_right else 11.0) * (1.0 if not b.throw_fired else -0.6)
                if not b.throw_fired and b.timer <= 0.34:
                    b.throw_fired = True
                    sx = b.x + (24.0 if b.facing_right else -24.0)
                    sy = b.y - b.height * 0.45
                    dx = b.throw_target_x - sx
                    dy = b.throw_target_y - sy
                    flight = max(0.45, min(1.05, abs(dx) / 360.0))
                    vx = dx / flight
                    vy = (dy - 0.5 * 420.0 * flight * flight) / flight
                    self.snowballs.append(SnowballProj(x=sx, y=sy, vx=vx, vy=vy, owner_id=b.bid))
                if b.timer <= 0:
                    b.tilt_deg = 0.0
                    b.state = "idle"
                    b.timer = random.uniform(1.4, 2.8)

            elif b.state == "roll_snowball":
                dir_s = 1.0 if b.facing_right else -1.0
                b.x += dir_s * 34.0 * dt
                b.roll_ball_r = min(18.0, b.roll_ball_r + dt * 5.2)
                b.tilt_deg = dir_s * 5.5
                if b.x <= min_x + 40 or b.x >= max_x - 40 or b.timer <= 0:
                    # Finish sculpting a brand-new ugly-cute snow-bunny (雪兔) right here!
                    if len(self.snow_bunnies) < 4:
                        sb_x = b.x + dir_s * 36.0
                        self.snow_bunnies.append(SnowBunnyProp(x=sb_x, y=b.y, height=random.uniform(60.0, 74.0), progress=1.0))
                        self.spawn_burst(sb_x, b.y - 25, count=12, colors=[(255, 255, 255), (253, 224, 71)])
                        b.emote = "⛄"
                        b.emote_t = 1.6
                        self.on_sfx("gift_pop")
                    b.roll_ball_r = 0.0
                    b.tilt_deg = 0.0
                    b.state = "idle"
                    b.timer = random.uniform(1.8, 3.4)

    def _pick_next_action(self, b: BunnyEntity):
        roll = random.random()
        # 24%: Snowball fight if another bunny is within reasonable range!
        others = [o for o in self.bunnies if o.bid != b.bid and o.state not in ("grabbed", "falling") and 110 <= abs(o.x - b.x) <= 580]
        if roll < 0.24 and others:
            self._start_throw(b, random.choice(others))
            return
        # 14%: Roll a snowball & build a snow-bunny on taskbar if < 4 snow-bunnies exist!
        if roll < 0.38 and b.on_window_hwnd == 0 and len(self.snow_bunnies) < 4 and self.taskbar_snow:
            b.state = "roll_snowball"
            b.roll_ball_r = 5.0
            b.facing_right = b.x < self.w * 0.5
            b.timer = random.uniform(2.6, 3.8)
            return
        # 10%: Hop up onto an open visible window top edge!
        if roll < 0.48 and b.on_window_hwnd == 0 and self.ledges and self.window_snow:
            ld = random.choice(self.ledges)
            b.x = random.uniform(ld.left + 45, ld.right - 45)
            b.y = max(ld.top - 90.0, 60.0)
            b.state = "falling"
            b.vy = -30.0
            b.emote = "✨"
            b.emote_t = 1.2
            return
        # Otherwise alternate between joyful waddling & deadpan staring at cursor!
        if random.random() < 0.65:
            b.state = "waddle"
            b.facing_right = random.choice([True, False])
            b.timer = random.uniform(2.4, 5.2)
        else:
            b.state = "idle"
            b.timer = random.uniform(2.0, 4.2)
