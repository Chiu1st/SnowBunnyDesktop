"""SnowBunny Desktop (雪地丑萌兔) — Windows 10/11 Christmas Snow & Ugly-Cute Bunny Desktop Pet.

Features:
  - 60 FPS transparent smart click-through overlay (clicks pass through to your apps, while
    hovering a bunny lets you grab & drag it anywhere on screen or pop parachuting gifts!)
  - Real-time Win32 visible window top-edge tracking: snowdrifts, twinkling fairy string lights,
    and ugly-cute bunnies sit directly on top of your open Windows apps & Taskbar!
  - Full autonomous holiday cast: waddling Santa-hat bunnies with live cursor-tracking wall-eyes,
    parabolic snowball fights, rolling snowballs to sculpt snow-bunnies (雪兔), a yellow mini
    snowplow clearing taskbar snow, and a flying reindeer-bunny Santa sleigh dropping gifts!
  - Floating dark-glass control panel + built-in 5-track Swiss Christmas Music Box (圣诞八音盒).
"""
import argparse
import ctypes
import math
import sys
import time
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QCursor,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QSlider,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

try:
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer, QSoundEffect
    HAS_QTMEDIA = True
except Exception:
    HAS_QTMEDIA = False

from gen_musicbox import ensure_audio
from props_painter import (
    SpriteBank,
    draw_christmas_tree,
    draw_gift_box,
    draw_live_bunny,
    draw_santa_sleigh,
    draw_snow_bunny,
    draw_snowdrift_strip,
    draw_snowplow_bunny,
    draw_window_string_lights,
)
from win_tracker import WindowLedge, get_visible_window_ledges
from world_sim import BUNNY_PERSONAS, SnowBunnyWorld

user32 = ctypes.windll.user32
GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x00000020
WS_EX_LAYERED = 0x00080000
VK_F9 = 0x78
VK_CONTROL = 0x11
VK_SHIFT = 0x10
VK_Q = 0x51

MUSIC_TRACKS = [
    ("01_we_wish.wav", "1. We Wish You a Merry Christmas"),
    ("02_jingle_bells.wav", "2. Jingle Bells · 铃儿响叮当"),
    ("03_deck_the_halls.wav", "3. Deck the Halls · 装饰大厅"),
    ("04_silent_night.wav", "4. Silent Night · 平安夜"),
    ("05_sugar_plum.wav", "5. 糖梅仙子舞曲 · Sugar Plum Fairy"),
]


class AudioEngine:
    """Simultaneous looping Christmas Music Box + overlapping interactive SFX."""

    def __init__(self, music_dir: Path, sfx_dir: Path):
        self.music_dir = music_dir
        self.sfx_dir = sfx_dir
        self.sfx_enabled = True
        self.music_playing = False
        self.current_track_idx = 0
        self.volume = 0.55

        self._player = None
        self._audio_out = None
        self._sfx_pool: dict[str, object] = {}

        if HAS_QTMEDIA:
            try:
                self._audio_out = QAudioOutput()
                self._audio_out.setVolume(self.volume)
                self._player = QMediaPlayer()
                self._player.setAudioOutput(self._audio_out)
                self._player.setLoops(QMediaPlayer.Infinite)

                for name in ("snowball_poof", "bunny_boing", "gift_pop", "sleigh_bells"):
                    p = sfx_dir / f"{name}.wav"
                    if p.exists():
                        eff = QSoundEffect()
                        eff.setSource(QUrl.fromLocalFile(str(p)))
                        eff.setVolume(0.55)
                        self._sfx_pool[name] = eff
            except Exception:
                self._player = None

    def set_volume(self, vol: float):
        self.volume = max(0.0, min(1.0, vol))
        if self._audio_out:
            self._audio_out.setVolume(self.volume)

    def play_track(self, idx: int):
        self.current_track_idx = max(0, min(len(MUSIC_TRACKS) - 1, idx))
        wav = self.music_dir / MUSIC_TRACKS[self.current_track_idx][0]
        if self._player and wav.exists():
            self._player.setSource(QUrl.fromLocalFile(str(wav)))
            self._player.play()
            self.music_playing = True

    def stop_music(self):
        if self._player:
            self._player.stop()
        self.music_playing = False

    def toggle_music(self, idx: int | None = None) -> bool:
        if idx is not None and idx != self.current_track_idx:
            self.play_track(idx)
            return True
        if self.music_playing:
            self.stop_music()
            return False
        self.play_track(self.current_track_idx)
        return True

    def play_sfx(self, name: str):
        if not self.sfx_enabled:
            return
        eff = self._sfx_pool.get(name)
        if eff is not None:
            try:
                eff.play()
            except Exception:
                pass


class SnowOverlayWindow(QWidget):
    """Full-screen transparent overlay with smart dynamic click-through & 60 FPS snow/bunny rendering."""

    def __init__(self, bank: SpriteBank, audio: AudioEngine, panel_ref: list, on_toggle_panel=None):
        super().__init__(None)
        self.bank = bank
        self.audio = audio
        self.panel_ref = panel_ref
        self.on_toggle_panel = on_toggle_panel

        self.setWindowTitle("SnowBunny Overlay")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setMouseTracking(True)

        scr = QApplication.primaryScreen()
        full_geo = scr.geometry() if scr else QRectF(0, 0, 1920, 1080).toRect()
        avail_geo = scr.availableGeometry() if scr else QRectF(0, 0, 1920, 1040).toRect()
        self.setGeometry(full_geo)

        taskbar_y = avail_geo.bottom() + 1 if avail_geo.bottom() < full_geo.bottom() - 10 else full_geo.height() - 48
        self.world = SnowBunnyWorld(
            screen_w=full_geo.width(),
            screen_h=full_geo.height(),
            taskbar_y=taskbar_y,
            on_sfx=self.audio.play_sfx,
        )

        self._qa_backdrop: QPixmap | None = None
        self._qa_mouse = QPointF(full_geo.width() * 0.5, full_geo.height() * 0.5)
        self._click_through = True
        self._last_tick = time.perf_counter()
        self._ledge_poll_acc = 0.0
        self._f9_down = False

        self.timer = QTimer(self)
        self.timer.setInterval(16)  # ~60 FPS
        self.timer.timeout.connect(self._tick)

    def _set_win32_click_through(self, enable: bool):
        if enable == self._click_through or self._qa_backdrop is not None:
            return
        self._click_through = enable
        try:
            hwnd = int(self.winId())
            ex = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            if enable:
                user32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex | WS_EX_TRANSPARENT | WS_EX_LAYERED)
            else:
                user32.SetWindowLongW(hwnd, GWL_EXSTYLE, (ex & ~WS_EX_TRANSPARENT) | WS_EX_LAYERED)
        except Exception:
            pass

    def showEvent(self, event):
        super().showEvent(event)
        if self._qa_backdrop is None:
            self._click_through = False
            self._set_win32_click_through(True)

    def start_loop(self):
        self._last_tick = time.perf_counter()
        if not self.timer.isActive():
            self.timer.start()

    def _poll_windows(self):
        exclude = {int(self.winId())}
        if self.panel_ref:
            try:
                exclude.add(int(self.panel_ref[0].winId()))
            except Exception:
                pass
        ledges = get_visible_window_ledges(self.width(), self.height(), self.world.taskbar_y, exclude_hwnds=exclude)
        self.world.update_ledges(ledges)

    def _tick(self):
        now = time.perf_counter()
        dt = min(0.05, max(0.001, now - self._last_tick))
        self._last_tick = now

        # Global hotkeys: F9 toggles control panel, Ctrl+Shift+Q quits cleanly
        f9 = bool(user32.GetAsyncKeyState(VK_F9) & 0x8000)
        if f9 and not self._f9_down and self.on_toggle_panel:
            self.on_toggle_panel()
        self._f9_down = f9

        if (
            (user32.GetAsyncKeyState(VK_CONTROL) & 0x8000)
            and (user32.GetAsyncKeyState(VK_SHIFT) & 0x8000)
            and (user32.GetAsyncKeyState(VK_Q) & 0x8000)
        ):
            QApplication.quit()
            return

        # Poll real Win32 visible windows ~4 times/sec
        self._ledge_poll_acc += dt
        if self._ledge_poll_acc >= 0.25:
            self._ledge_poll_acc = 0.0
            self._poll_windows()

        # Smart click-through toggle: intercept mouse ONLY when hovering a bunny or clickable gift!
        cur_pos = self.mapFromGlobal(QCursor.pos())
        hit = self.world.hit_test_interactive(cur_pos.x(), cur_pos.y())
        if hit:
            self._set_win32_click_through(False)
            self.setCursor(Qt.ClosedHandCursor if self.world.grabbed_bunny else (Qt.OpenHandCursor if hit == "bunny" else Qt.PointingHandCursor))
        else:
            self._set_win32_click_through(True)
            self.unsetCursor()

        self.world.step(dt)
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            pos = event.position()
            if self.world.on_mouse_down(pos.x(), pos.y()):
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        pos = event.position()
        self.world.on_mouse_move(pos.x(), pos.y())
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.world.on_mouse_up()
        super().mouseReleaseEvent(event)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)

        if self._qa_backdrop and not self._qa_backdrop.isNull():
            p.drawPixmap(self.rect(), self._qa_backdrop)
            mx, my = self._qa_mouse.x(), self._qa_mouse.y()
        else:
            cp = self.mapFromGlobal(QCursor.pos())
            mx, my = float(cp.x()), float(cp.y())

        w = self.world

        # 1. Open visible window snowdrifts + twinkling Christmas fairy string lights!
        if w.window_snow:
            for ld in w.ledges:
                depth = w.window_snow_depth.get(ld.hwnd, 11.0)
                seg_n = max(12, min(32, ld.width // 32))
                w_heights = [depth * (0.72 + 0.34 * math.sin(i * 0.9 + ld.hwnd % 7)) for i in range(seg_n)]
                draw_window_string_lights(p, float(ld.left), float(ld.top), float(ld.width), w.t)
                draw_snowdrift_strip(p, float(ld.left), float(ld.top), float(ld.width), w_heights, is_window=True)

        # 2. Flying Santa Bunny Sleigh across upper sky!
        if w.sleigh.active:
            draw_santa_sleigh(p, self.bank, w.sleigh.x, w.sleigh.y, w.sleigh.facing_right, w.t)

        # 3. Taskbar volumetric snowdrift
        if w.taskbar_snow:
            draw_snowdrift_strip(p, 0.0, float(w.taskbar_y), float(w.w), w.drift_h, is_window=False)

        # 4. Festive 3D Christmas trees & hand-built Snow-Bunnies (雪兔)
        for tr in w.trees:
            draw_christmas_tree(p, tr.x, float(w.taskbar_y - 3), tr.height, w.t, seed=tr.seed)
        for sb in w.snow_bunnies:
            draw_snow_bunny(p, sb.x, sb.y, sb.height, sb.progress)

        # 5. Parachuting & landed clickable gift boxes
        for g in w.gifts:
            draw_gift_box(p, g.x, g.y, g.size, color_idx=g.color_idx, parachute=(not g.landed), sway=math.sin(g.sway_phase))

        # 6. Rolling snowballs & Autonomous Ugly-Cute Bunnies!
        for b in w.bunnies:
            if b.state == "grabbed":
                continue  # draw grabbed bunny last on top!
            if b.state == "roll_snowball" and b.roll_ball_r > 2.0:
                dir_s = 1.0 if b.facing_right else -1.0
                bx = b.x + dir_s * (b.height * 0.34 + b.roll_ball_r)
                by = b.y - b.roll_ball_r
                rg = QRadialGradient(bx - b.roll_ball_r * 0.3, by - b.roll_ball_r * 0.3, b.roll_ball_r * 1.35)
                rg.setColorAt(0.0, QColor("#FFFFFF"))
                rg.setColorAt(0.75, QColor("#E2EEFA"))
                rg.setColorAt(1.0, QColor("#BCD4EE"))
                p.setBrush(QBrush(rg))
                p.setPen(QPen(QColor(175, 200, 228), 1.1))
                p.drawEllipse(QPointF(bx, by), b.roll_ball_r, b.roll_ball_r)

            draw_live_bunny(
                p, self.bank,
                cx=b.x, bottom_y=b.y, height_px=b.height,
                facing_right=b.facing_right, state=b.state, t=w.t + b.bid * 0.7,
                mouse_x=mx, mouse_y=my,
                persona=b.persona,
                hat_style=b.hat_style, scarf_color=b.scarf_color,
                squash_x=b.squash_x, squash_y=b.squash_y, tilt_deg=b.tilt_deg,
                blink_amt=b.blink_amt, hit_timer=b.hit_timer,
                holding_snowball=(b.state == "throw" and not b.throw_fired),
                emote=b.emote,
            )

        # 7. Yellow Toy Snowplow driven by Santa-hat ugly-cute bunny!
        if w.plow.active:
            draw_snowplow_bunny(p, self.bank, w.plow.x, float(w.taskbar_y - 2), w.plow.facing_right, w.t, mx, my)

        # 8. Grabbed bunny always drawn cleanly on top!
        if w.grabbed_bunny is not None:
            b = w.grabbed_bunny
            draw_live_bunny(
                p, self.bank,
                cx=b.x, bottom_y=b.y, height_px=b.height * 1.06,
                facing_right=b.facing_right, state="grabbed", t=w.t,
                mouse_x=mx, mouse_y=my,
                persona=b.persona,
                hat_style=b.hat_style, scarf_color=b.scarf_color,
                squash_x=0.92, squash_y=1.10, tilt_deg=b.tilt_deg,
                blink_amt=0.0, hit_timer=0.0, emote="❗",
            )

        # 9. Flying snowballs & festive burst particles
        for sb in w.snowballs:
            rg = QRadialGradient(sb.x - 2, sb.y - 2, sb.r * 1.4)
            rg.setColorAt(0.0, QColor("#FFFFFF"))
            rg.setColorAt(0.75, QColor("#E0F2FE"))
            rg.setColorAt(1.0, QColor("#93C5FD"))
            p.setBrush(QBrush(rg))
            p.setPen(QPen(QColor(255, 255, 255, 220), 1.0))
            p.drawEllipse(QPointF(sb.x, sb.y), sb.r, sb.r)

        p.setPen(Qt.NoPen)
        for pt in w.particles:
            a = int(255 * max(0.0, pt.life / pt.max_life))
            p.setBrush(QColor(pt.color[0], pt.color[1], pt.color[2], a))
            p.drawEllipse(QPointF(pt.x, pt.y), pt.r, pt.r)

        # 10. Soft parallax snowfall (always subtle & magical)
        for fl in w.flakes:
            if fl.r > 3.6:
                rg = QRadialGradient(fl.x, fl.y, fl.r * 1.6)
                rg.setColorAt(0.0, QColor(255, 255, 255, fl.alpha))
                rg.setColorAt(1.0, QColor(255, 255, 255, 0))
                p.setBrush(QBrush(rg))
                p.drawEllipse(QPointF(fl.x, fl.y), fl.r * 1.6 + 0.5, fl.r * 1.6 + 0.5)
            else:
                p.setBrush(QColor(255, 255, 255, fl.alpha))
                p.drawEllipse(QPointF(fl.x, fl.y), fl.r, fl.r)

        p.end()


class DarkGlassPanel(QWidget):
    """SnowTale-inspired floating dark frosted-glass control panel + built-in 圣诞八音盒."""

    def __init__(self, overlay: SnowOverlayWindow, audio: AudioEngine):
        super().__init__(None)
        self.overlay = overlay
        self.audio = audio
        self._drag_pos = None

        self.setWindowTitle("SnowBunny · 雪地丑萌兔")
        self.setFixedWidth(346)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._build_ui()
        self._apply_style()

        self.stat_timer = QTimer(self)
        self.stat_timer.setInterval(400)
        self.stat_timer.timeout.connect(self._refresh_stats)
        self.stat_timer.start()
        self._refresh_stats()

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        card = QFrame()
        card.setObjectName("GlassCard")
        root = QVBoxLayout(card)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        # Draggable header bar
        hdr = QHBoxLayout()
        title = QLabel("🐰 雪地丑萌兔 · SnowBunny")
        title.setObjectName("TitleLbl")
        btn_hide = QPushButton("—")
        btn_hide.setObjectName("IconBtn")
        btn_hide.setFixedSize(26, 26)
        btn_hide.setToolTip("隐藏面板 (按 F9 随时唤出)")
        btn_hide.clicked.connect(self.hide)
        btn_quit = QPushButton("×")
        btn_quit.setObjectName("CloseBtn")
        btn_quit.setFixedSize(26, 26)
        btn_quit.setToolTip("退出程序")
        btn_quit.clicked.connect(QApplication.quit)
        hdr.addWidget(title)
        hdr.addStretch()
        hdr.addWidget(btn_hide)
        hdr.addWidget(btn_quit)
        root.addLayout(hdr)

        # Live stats counters strip (exact SnowTale top stat bar!)
        stat_box = QFrame()
        stat_box.setObjectName("StatStrip")
        st_l = QHBoxLayout(stat_box)
        st_l.setContentsMargins(10, 7, 10, 7)
        self.lbl_stat_bunny = QLabel("🐰 5")
        self.lbl_stat_snow = QLabel("⛄ 1")
        self.lbl_stat_tree = QLabel("🎄 3")
        self.lbl_stat_gift = QLabel("🎁 2")
        for lb in (self.lbl_stat_bunny, self.lbl_stat_snow, self.lbl_stat_tree, self.lbl_stat_gift):
            lb.setObjectName("StatVal")
            lb.setAlignment(Qt.AlignCenter)
            st_l.addWidget(lb, 1)
        root.addWidget(stat_box)

        # Persona Picker row (点名召唤任意一款丑萌兔!)
        pick_row = QHBoxLayout()
        pick_row.setSpacing(6)
        self.cmb_persona = QComboBox()
        self.cmb_persona.setObjectName("PersonaCmb")
        self.cmb_persona.addItem("🎲 随机丑萌兔", "random")
        for pkey, plbl in BUNNY_PERSONAS:
            self.cmb_persona.addItem(plbl, pkey)
        self.cmb_persona.setFixedHeight(30)
        b_add = QPushButton("+ 召唤")
        b_add.setObjectName("SummonBtn")
        b_add.setFixedSize(74, 30)
        b_add.clicked.connect(self._on_summon_selected)
        pick_row.addWidget(self.cmb_persona, 1)
        pick_row.addWidget(b_add)
        root.addLayout(pick_row)

        # Interactive holiday actions (3 crisp buttons!)
        act_row = QHBoxLayout()
        act_row.setSpacing(6)
        b_plow = QPushButton("🚜 铲雪车")
        b_plow.clicked.connect(self.overlay.world.summon_snowplow)
        b_sleigh = QPushButton("🛷 雪橇空投")
        b_sleigh.clicked.connect(self.overlay.world.summon_sleigh)
        b_fight = QPushButton("❄️ 打雪仗")
        b_fight.clicked.connect(self.overlay.world.trigger_snowball_fight)
        for b in (b_plow, b_sleigh, b_fight):
            b.setObjectName("ActionBtn")
            b.setFixedHeight(31)
            act_row.addWidget(b, 1)
        root.addLayout(act_row)

        # SnowTale toggles section
        sep1 = QFrame()
        sep1.setFrameShape(QFrame.HLine)
        sep1.setObjectName("Sep")
        root.addWidget(sep1)

        t_grid = QGridLayout()
        t_grid.setVerticalSpacing(6)
        self.chk_snow = QCheckBox("❄️ 正在飘雪")
        self.chk_snow.setChecked(True)
        self.chk_snow.toggled.connect(lambda v: setattr(self.overlay.world, "snowing", v))

        self.chk_win = QCheckBox("✨ 窗口积雪与彩灯")
        self.chk_win.setChecked(True)
        self.chk_win.toggled.connect(lambda v: setattr(self.overlay.world, "window_snow", v))

        self.chk_bar = QCheckBox("📌 任务栏积雪")
        self.chk_bar.setChecked(True)
        self.chk_bar.toggled.connect(lambda v: setattr(self.overlay.world, "taskbar_snow", v))

        self.chk_bliz = QCheckBox("🌨️ 屏幕暴风雪")
        self.chk_bliz.setChecked(False)
        self.chk_bliz.toggled.connect(lambda v: setattr(self.overlay.world, "blizzard", v))

        self.chk_sfx = QCheckBox("🔊 互动音效")
        self.chk_sfx.setChecked(True)
        self.chk_sfx.toggled.connect(lambda v: setattr(self.audio, "sfx_enabled", v))

        t_grid.addWidget(self.chk_snow, 0, 0)
        t_grid.addWidget(self.chk_win, 0, 1)
        t_grid.addWidget(self.chk_bar, 1, 0)
        t_grid.addWidget(self.chk_bliz, 1, 1)
        t_grid.addWidget(self.chk_sfx, 2, 0)
        root.addLayout(t_grid)

        # Built-in 圣诞八音盒 (Christmas Music Box — exact SnowTale highlight!)
        sep2 = QFrame()
        sep2.setFrameShape(QFrame.HLine)
        sep2.setObjectName("Sep")
        root.addWidget(sep2)

        mb_hdr = QHBoxLayout()
        mb_lbl = QLabel("🎵 圣诞八音盒")
        mb_lbl.setObjectName("SubHdr")
        self.btn_play = QPushButton("▶ 播放")
        self.btn_play.setObjectName("MusicBtn")
        self.btn_play.setFixedHeight(26)
        self.btn_play.clicked.connect(self._on_toggle_music)
        mb_hdr.addWidget(mb_lbl)
        mb_hdr.addStretch()
        mb_hdr.addWidget(self.btn_play)
        root.addLayout(mb_hdr)

        self.lst_tracks = QListWidget()
        self.lst_tracks.setObjectName("TrackList")
        self.lst_tracks.setFixedHeight(144)
        for _fn, label in MUSIC_TRACKS:
            self.lst_tracks.addItem(QListWidgetItem(label))
        self.lst_tracks.setCurrentRow(0)
        self.lst_tracks.itemClicked.connect(self._on_track_clicked)
        root.addWidget(self.lst_tracks)

        # Volume slider
        vol_row = QHBoxLayout()
        vl = QLabel("音量")
        vl.setObjectName("FootLbl")
        self.sld_vol = QSlider(Qt.Horizontal)
        self.sld_vol.setRange(0, 100)
        self.sld_vol.setValue(55)
        self.sld_vol.valueChanged.connect(lambda v: self.audio.set_volume(v / 100.0))
        vol_row.addWidget(vl)
        vol_row.addWidget(self.sld_vol, 1)
        root.addLayout(vol_row)

        # Tip footer
        tip = QLabel("提示：鼠标直接抓起丑萌兔拖拽 · 点礼物盒拆惊喜 · F9 隐藏面板")
        tip.setObjectName("FootLbl")
        tip.setWordWrap(True)
        tip.setAlignment(Qt.AlignCenter)
        root.addWidget(tip)

        outer.addWidget(card)

    def _apply_style(self):
        self.setStyleSheet("""
            #GlassCard {
                background-color: rgba(18, 22, 34, 236);
                border: 1px solid rgba(255, 255, 255, 36);
                border-radius: 16px;
            }
            QLabel {
                color: #F1F5F9;
                font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
                font-size: 12px;
                background: transparent;
            }
            #TitleLbl {
                font-size: 14px;
                font-weight: 700;
                color: #FFFFFF;
            }
            #SubHdr {
                font-size: 13px;
                font-weight: 700;
                color: #FDE047;
            }
            #StatStrip {
                background-color: rgba(255, 255, 255, 16);
                border: 1px solid rgba(255, 255, 255, 20);
                border-radius: 10px;
            }
            #StatVal {
                font-size: 13px;
                font-weight: 700;
                color: #E2E8F0;
            }
            #ActionBtn {
                background-color: rgba(255, 255, 255, 22);
                color: #F8FAFC;
                border: 1px solid rgba(255, 255, 255, 28);
                border-radius: 8px;
                font-family: "Microsoft YaHei", sans-serif;
                font-size: 12px;
                font-weight: 600;
            }
            #ActionBtn:hover {
                background-color: rgba(255, 255, 255, 38);
                border-color: rgba(253, 224, 71, 140);
            }
            #PersonaCmb {
                background-color: rgba(15, 20, 32, 220);
                color: #F8FAFC;
                border: 1px solid rgba(255, 255, 255, 34);
                border-radius: 8px;
                padding: 2px 8px;
                font-family: "Microsoft YaHei", sans-serif;
                font-size: 12px;
            }
            #PersonaCmb QAbstractItemView {
                background-color: #151B2B;
                color: #F8FAFC;
                selection-background-color: #DC2626;
                border: 1px solid rgba(255, 255, 255, 36);
            }
            #SummonBtn {
                background-color: #EAB308;
                color: #1C1917;
                border: none;
                border-radius: 8px;
                font-family: "Microsoft YaHei", sans-serif;
                font-size: 12px;
                font-weight: 700;
            }
            #SummonBtn:hover {
                background-color: #FACC15;
            }
            #MusicBtn {
                background-color: #DC2626;
                color: #FFFFFF;
                border: none;
                border-radius: 7px;
                padding: 2px 12px;
                font-family: "Microsoft YaHei", sans-serif;
                font-size: 12px;
                font-weight: 700;
            }
            #MusicBtn:hover {
                background-color: #EF4444;
            }
            #IconBtn, #CloseBtn {
                background-color: rgba(255, 255, 255, 18);
                color: #E2E8F0;
                border: none;
                border-radius: 13px;
                font-weight: 700;
            }
            #IconBtn:hover { background-color: rgba(255, 255, 255, 36); }
            #CloseBtn:hover { background-color: #DC2626; color: #FFFFFF; }
            QCheckBox {
                color: #E2E8F0;
                font-family: "Microsoft YaHei", sans-serif;
                font-size: 12px;
                spacing: 6px;
                background: transparent;
            }
            QCheckBox::indicator {
                width: 15px;
                height: 15px;
                border-radius: 4px;
                border: 1px solid rgba(255, 255, 255, 80);
                background: rgba(255, 255, 255, 14);
            }
            QCheckBox::indicator:checked {
                background: #22C55E;
                border-color: #4ADE80;
            }
            #TrackList {
                background-color: rgba(10, 14, 24, 175);
                border: 1px solid rgba(255, 255, 255, 22);
                border-radius: 9px;
                color: #CBD5E1;
                font-family: "Microsoft YaHei", sans-serif;
                font-size: 12px;
                padding: 3px;
                outline: none;
            }
            #TrackList::item {
                padding: 4px 8px;
                border-radius: 5px;
            }
            #TrackList::item:selected {
                background-color: rgba(220, 38, 38, 185);
                color: #FFFFFF;
                font-weight: 600;
            }
            #Sep {
                background-color: rgba(255, 255, 255, 22);
                max-height: 1px;
            }
            #FootLbl {
                color: #94A3B8;
                font-size: 11px;
            }
            QSlider::groove:horizontal {
                height: 4px;
                background: rgba(255, 255, 255, 35);
                border-radius: 2px;
            }
            QSlider::sub-page:horizontal {
                background: #FDE047;
                border-radius: 2px;
            }
            QSlider::handle:horizontal {
                width: 12px;
                height: 12px;
                margin: -4px 0;
                border-radius: 6px;
                background: #FFFFFF;
            }
        """)

    def _on_summon_selected(self):
        pkey = self.cmb_persona.currentData() or "random"
        nb = self.overlay.world.spawn_bunny(persona=pkey)
        nb.state = "falling"
        nb.y = max(140.0, self.overlay.height() * 0.25)
        nb.vy = -40.0
        nb.emote = "✨"
        nb.emote_t = 1.4
        self.audio.play_sfx("gift_pop")

    def _refresh_stats(self):
        w = self.overlay.world
        self.lbl_stat_bunny.setText(f"🐰 {len(w.bunnies)}")
        self.lbl_stat_snow.setText(f"⛄ {len(w.snow_bunnies)}")
        self.lbl_stat_tree.setText(f"🎄 {len(w.trees)}")
        self.lbl_stat_gift.setText(f"🎁 {len(w.gifts)}")

    def _on_toggle_music(self):
        row = max(0, self.lst_tracks.currentRow())
        playing = self.audio.toggle_music(row)
        self.btn_play.setText("⏹ 停止" if playing else "▶ 播放")

    def _on_track_clicked(self, _item):
        row = max(0, self.lst_tracks.currentRow())
        self.audio.play_track(row)
        self.btn_play.setText("⏹ 停止")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None and (event.buttons() & Qt.LeftButton):
            self.move(event.globalPosition().toPoint() - self._drag_pos)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        super().mouseReleaseEvent(event)


def _make_mock_desktop_backdrop(w: int, h: int, taskbar_y: int) -> tuple[QPixmap, list[WindowLedge]]:
    """Build a gorgeous dark-winter snowy cabin desktop + realistic mock Windows open windows for QA shots!"""
    pm = QPixmap(w, h)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)

    # Cozy winter twilight gradient sky (like the reference video's snowy evening wallpaper!)
    bg = QLinearGradient(0, 0, 0, h)
    bg.setColorAt(0.0, QColor("#0F1D36"))
    bg.setColorAt(0.55, QColor("#1E3A5F"))
    bg.setColorAt(1.0, QColor("#294D73"))
    p.fillRect(0, 0, w, h, bg)

    # Soft snowy distant hills
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(215, 232, 248, 38))
    p.drawEllipse(QPointF(w * 0.25, h * 0.96), w * 0.45, h * 0.34)
    p.drawEllipse(QPointF(w * 0.78, h * 0.98), w * 0.50, h * 0.38)

    # Two realistic dark-mode Windows app windows (so we QA-verify window-top snow + fairy lights + perched bunny!)
    mock_ledges = [
        WindowLedge(hwnd=101, title="新备忘录 - 记事本", left=140, top=210, right=720, bottom=690, is_foreground=False),
        WindowLedge(hwnd=102, title="豆包工作 · Doubao", left=580, top=320, right=1280, bottom=820, is_foreground=True),
    ]
    for ld in mock_ledges:
        p.setBrush(QColor(28, 32, 42, 242))
        p.setPen(QPen(QColor(72, 82, 102), 1.4))
        p.drawRoundedRect(QRectF(ld.left, ld.top, ld.width, ld.height), 10, 10)
        # Title bar
        p.setBrush(QColor(38, 44, 58))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(QRectF(ld.left + 1, ld.top + 1, ld.width - 2, 34), 9, 9)
        p.setPen(QColor(226, 232, 240))
        p.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
        p.drawText(QRectF(ld.left + 16, ld.top + 6, ld.width - 32, 24), Qt.AlignVCenter | Qt.AlignLeft, ld.title)
        # Subtle mock content lines
        p.setBrush(QColor(255, 255, 255, 20))
        for k in range(5):
            p.drawRoundedRect(QRectF(ld.left + 24, ld.top + 62 + k * 34, ld.width * (0.68 - 0.08 * (k % 3)), 14), 4, 4)

    # Windows 11 sleek dark taskbar at the bottom!
    p.setBrush(QColor(20, 24, 34, 245))
    p.setPen(QPen(QColor(60, 70, 90), 1.0))
    p.drawRect(QRectF(0, taskbar_y, w, h - taskbar_y))
    # Centered Windows 11 taskbar app icon pills
    icon_cols = ("#38BDF8", "#FACC15", "#22C55E", "#EF4444", "#A855F7", "#F97316", "#06B6D4")
    start_x = w * 0.5 - len(icon_cols) * 24
    for i, col in enumerate(icon_cols):
        p.setBrush(QColor(col))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(QRectF(start_x + i * 48, taskbar_y + 10, 28, 28), 7, 7)

    p.end()
    return pm, mock_ledges


def run_verify_shots(app: QApplication, base_dir: Path):
    """Render 4 high-resolution visual QA screenshots exercising every core SnowBunny feature!"""
    out_dir = base_dir / "qa_shots"
    out_dir.mkdir(parents=True, exist_ok=True)
    music_dir, sfx_dir = ensure_audio(base_dir)
    bank = SpriteBank(base_dir / "assets")
    audio = AudioEngine(music_dir, sfx_dir)
    audio.sfx_enabled = False

    W, H = 1920, 1080
    taskbar_y = H - 48
    backdrop, mock_ledges = _make_mock_desktop_backdrop(W, H, taskbar_y)

    panel_ref: list = []
    ov = SnowOverlayWindow(bank, audio, panel_ref)
    ov.setGeometry(0, 0, W, H)
    ov.world = SnowBunnyWorld(W, H, taskbar_y)
    ov.world.update_ledges(mock_ledges)
    ov._qa_backdrop = backdrop
    ov._qa_mouse = QPointF(W * 0.45, H * 0.55)

    panel = DarkGlassPanel(ov, audio)
    panel.adjustSize()

    # Scene 1: Full festive desktop with ALL 7 Bunny Family personas + Kun Bunny perched right on top of Doubao window!
    ov.world.window_snow_depth[101] = 16.0
    ov.world.window_snow_depth[102] = 18.0
    win_bunny = ov.world.spawn_bunny(x=930, y=mock_ledges[1].top, persona="kun")
    win_bunny.on_window_hwnd = 102
    win_bunny.state = "idle"
    ov.world.summon_sleigh()
    ov.world.sleigh.x = 460.0
    ov.world.sleigh.y = 115.0
    ov.world.sleigh.facing_right = True
    # Add one descending parachuting gift!
    from world_sim import GiftItem
    ov.world.gifts.append(GiftItem(x=340, y=240, vy=50, color_idx=2, landed=False, sway_phase=0.5))
    for _ in range(12):
        ov.world.step(0.03)
    s1 = ov.grab()
    p1 = QPainter(s1)
    pm_panel = panel.grab()
    p1.drawPixmap(W - pm_panel.width() - 36, 70, pm_panel)
    p1.end()
    s1.save(str(out_dir / "01_full_scene_windows_sleigh_panel.png"))

    # Scene 2: Action closeup — Yellow Toy Snowplow + Snowball Fight (mid-air snowball + snow-splattered dizzy bunny!)
    ov.world.sleigh.active = False
    ov.world.summon_snowplow()
    ov.world.plow.x = 560.0
    ov.world.plow.facing_right = True
    ov.world.trigger_snowball_fight()
    for _ in range(18):
        ov.world.step(0.025)
    # Also ensure one bunny shows the hilarious snow-splatter + dizzy stars hit state!
    if len(ov.world.bunnies) >= 3:
        ov.world.bunnies[2].hit_timer = 1.8
        ov.world.bunnies[2].emote = "💫"
        ov.world.bunnies[2].emote_t = 1.5
    s2 = ov.grab()
    s2.save(str(out_dir / "02_snowplow_and_snowball_fight.png"))

    # Scene 3: Mouse Grab & Drag interaction! (Bunny dangling & kicking mid-air with wide googly panicked eyes!)
    ov.world.plow.active = False
    ov.world.blizzard = True
    for _ in range(20):
        ov.world.step(0.03)
    gb = ov.world.bunnies[0]
    ov.world.grabbed_bunny = gb
    gb.state = "grabbed"
    gb.x = 960.0
    gb.y = 580.0
    gb.tilt_deg = 16.0
    ov._qa_mouse = QPointF(960.0, 510.0)
    s3 = ov.grab()
    s3.save(str(out_dir / "03_grabbed_bunny_and_blizzard.png"))

    print("QA shots saved to:", out_dir)
    for f in sorted(out_dir.glob("*.png")):
        print(" ", f)


def main():
    parser = argparse.ArgumentParser(description="SnowBunny Desktop — 雪地丑萌兔圣诞桌面宠物")
    parser.add_argument("--verify-shots", action="store_true")
    args = parser.parse_args()

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    base_dir = Path(__file__).resolve().parent

    if args.verify_shots:
        run_verify_shots(app, base_dir)
        return

    music_dir, sfx_dir = ensure_audio(base_dir)
    bank = SpriteBank(base_dir / "assets")
    audio = AudioEngine(music_dir, sfx_dir)

    panel_ref: list[DarkGlassPanel] = []
    overlay = SnowOverlayWindow(
        bank,
        audio,
        panel_ref,
        on_toggle_panel=lambda: (
            panel_ref[0].hide() if panel_ref[0].isVisible() else (panel_ref[0].show(), panel_ref[0].raise_())
        ) if panel_ref else None,
    )
    panel = DarkGlassPanel(overlay, audio)
    panel_ref.append(panel)

    # System tray icon so user can always restore panel or quit cleanly
    tray = QSystemTrayIcon(QIcon(bank.bunny_master.scaled(64, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation)), app)
    tray.setToolTip("雪地丑萌兔 · SnowBunny (F9 面板)")
    menu = QMenu()
    act_show = QAction("显示/隐藏控制面板 (F9)", menu)
    act_show.triggered.connect(lambda: (panel.hide() if panel.isVisible() else (panel.show(), panel.raise_())))
    act_sleigh = QAction("召唤圣诞雪橇空投", menu)
    act_sleigh.triggered.connect(overlay.world.summon_sleigh)
    act_plow = QAction("派出小黄铲雪车", menu)
    act_plow.triggered.connect(overlay.world.summon_snowplow)
    act_quit = QAction("退出雪地丑萌兔", menu)
    act_quit.triggered.connect(app.quit)
    menu.addAction(act_show)
    menu.addAction(act_sleigh)
    menu.addAction(act_plow)
    menu.addSeparator()
    menu.addAction(act_quit)
    tray.setContextMenu(menu)
    tray.activated.connect(lambda reason: (panel.show(), panel.raise_()) if reason == QSystemTrayIcon.Trigger else None)
    tray.show()

    # Position dark glass panel neatly at top-right of screen
    panel.adjustSize()
    scr = app.primaryScreen()
    geo = scr.availableGeometry() if scr else QRectF(0, 0, 1920, 1040).toRect()
    panel.move(geo.right() - panel.width() - 32, geo.top() + 56)

    overlay.show()
    overlay.start_loop()
    panel.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
