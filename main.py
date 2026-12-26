from kivy.config import Config

# Задаём стартовый размер окна под вертикальный мобильный формат до импорта остального Kivy
Config.set('graphics', 'width', '390')
Config.set('graphics', 'height', '760')
Config.set('graphics', 'resizable', '1')

import io
import math
import os
import random
import struct
import sys
import tempfile
import time
import wave

# Предпочитаем sdl2 для коротких звуков вместо ffpyplayer, если он доступен
os.environ.setdefault('KIVY_AUDIO', 'sdl2')

from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.audio import SoundLoader
from kivy.graphics import Color, PopMatrix, PushMatrix, Rectangle, Rotate
from kivy.lang import Builder
from kivy.properties import (
    BooleanProperty,
    ListProperty,
    NumericProperty,
    StringProperty,
)
from kivy.uix.button import Button
from kivy.uix.screenmanager import Screen, ScreenManager

from particles import ParticleManager


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TOTAL_LEVELS = 16
LOCKED_FROM_LEVEL = 5  # Начиная с 5-го уровня свитч заблокирован и имеет заоблачную цену

CLICK_BASE_SIZE_HINT = (0.62, 0.82)
UPGRADE_SOUND_CANDIDATES = ('upgrade_chime.wav', 'upgrade_chime.ogg')

# Палитра конфетти при покупке апгрейда
CONFETTI_COLORS = [
    (0.68, 0.22, 1.0, 1.0),   # неоново-фиолетовый
    (0.18, 0.95, 0.85, 1.0),  # бирюзовый неон
    (1.0, 0.28, 0.72, 1.0),   # розово-неоновый
    (1.0, 0.82, 0.22, 1.0),   # золотой
    (0.45, 0.92, 0.35, 1.0),  # лайм
]

# Каталог свитчей: уровни 1-4 полностью готовы, 5-16 — заглушки с замком и высокими ценами
SWITCH_CATALOG = [
    {'level': 1, 'name': 'Gateron Black', 'image': 'target.png', 'sound': 'click_lvl1_tan.wav', 'freq': 260, 'duration': 0.04, 'power': 1, 'cost': 0},
    {'level': 2, 'name': 'Cherry MX Red', 'image': 'switch_cherry_red.png', 'sound': 'click_lvl2_red.wav', 'freq': 380, 'duration': 0.038, 'power': 3, 'cost': 15},
    {'level': 3, 'name': 'Holy Panda', 'image': 'switch_holy_panda.png', 'sound': 'click_lvl3_panda.wav', 'freq': 200, 'duration': 0.05, 'power': 10, 'cost': 60},
    {'level': 4, 'name': 'Optical Yellow', 'image': 'switch_optical_yellow.png', 'sound': 'click_lvl4_yellow.wav', 'freq': 560, 'duration': 0.035, 'power': 35, 'cost': 220},
    {'level': 5, 'name': 'Zealios V2', 'image': 'lock_icon.png', 'sound': '', 'freq': 0, 'duration': 0.0, 'power': 80, 'cost': 25000},
    {'level': 6, 'name': 'NK Cream', 'image': 'lock_icon.png', 'sound': '', 'freq': 0, 'duration': 0.0, 'power': 140, 'cost': 75000},
    {'level': 7, 'name': 'Boba U4T', 'image': 'lock_icon.png', 'sound': '', 'freq': 0, 'duration': 0.0, 'power': 220, 'cost': 180000},
    {'level': 8, 'name': 'Gateron Oil King', 'image': 'lock_icon.png', 'sound': '', 'freq': 0, 'duration': 0.0, 'power': 350, 'cost': 400000},
    {'level': 9, 'name': 'Kailh Box Jade', 'image': 'lock_icon.png', 'sound': '', 'freq': 0, 'duration': 0.0, 'power': 520, 'cost': 900000},
    {'level': 10, 'name': 'Drop Halo True', 'image': 'lock_icon.png', 'sound': '', 'freq': 0, 'duration': 0.0, 'power': 750, 'cost': 2000000},
    {'level': 11, 'name': 'TTC Gold Pink', 'image': 'lock_icon.png', 'sound': '', 'freq': 0, 'duration': 0.0, 'power': 1050, 'cost': 5000000},
    {'level': 12, 'name': 'Durock POM', 'image': 'lock_icon.png', 'sound': '', 'freq': 0, 'duration': 0.0, 'power': 1450, 'cost': 10000000},
    {'level': 13, 'name': 'Akko Lavender', 'image': 'lock_icon.png', 'sound': '', 'freq': 0, 'duration': 0.0, 'power': 2000, 'cost': 25000000},
    {'level': 14, 'name': 'Gateron Ink Black', 'image': 'lock_icon.png', 'sound': '', 'freq': 0, 'duration': 0.0, 'power': 2800, 'cost': 50000000},
    {'level': 15, 'name': 'Cherry MX Silent Red', 'image': 'lock_icon.png', 'sound': '', 'freq': 0, 'duration': 0.0, 'power': 4000, 'cost': 100000000},
    {'level': 16, 'name': 'Hall Effect Pro', 'image': 'lock_icon.png', 'sound': '', 'freq': 0, 'duration': 0.0, 'power': 6000, 'cost': 999999999},
]


def _make_tone_wav_bytes(freq=260, duration=0.04, amp=0.9, sample_rate=22050, chord=False):
    """Генерирует короткий WAV в памяти (резервный синтез для Windows/фоновой музыки)."""
    n_samples = max(1, int(sample_rate * duration))
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(n_samples):
            t = i / sample_rate
            env = 1.0 - (i / n_samples)
            if chord:
                wave_val = (
                    0.5 * math.sin(2.0 * math.pi * freq * t)
                    + 0.3 * math.sin(2.0 * math.pi * (freq * 1.5) * t)
                    + 0.2 * math.sin(2.0 * math.pi * (freq * 2.0) * t)
                )
            else:
                wave_val = (
                    0.7 * math.sin(2.0 * math.pi * freq * t)
                    + 0.3 * math.sin(2.0 * math.pi * (freq * 2.2) * t)
                )
            sample = max(-32767, min(32767, int(wave_val * env * amp * 32767)))
            frames.extend(struct.pack('<h', sample))
        wf.writeframes(frames)
    return buf.getvalue()


def _make_upgrade_wav_bytes(amp=0.9, sample_rate=22050):
    """Генерирует восходящий арпеджио-звук покупки апгрейда."""
    duration = 0.22
    n_samples = max(1, int(sample_rate * duration))
    buf = io.BytesIO()
    freqs = (523.25, 659.25, 783.99, 1046.50)
    with wave.open(buf, 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        seg_len = max(1, n_samples // len(freqs))
        for i in range(n_samples):
            t = i / sample_rate
            seg_idx = min(len(freqs) - 1, i // seg_len)
            freq = freqs[seg_idx]
            local_t = (i % seg_len) / seg_len
            env = (1.0 - local_t) * (1.0 - 0.5 * (i / n_samples))
            wave_val = 0.75 * math.sin(2.0 * math.pi * freq * t) + 0.25 * math.sin(
                2.0 * math.pi * (freq * 2.0) * t
            )
            sample = max(-32767, min(32767, int(wave_val * env * amp * 32767)))
            frames.extend(struct.pack('<h', sample))
        wf.writeframes(frames)
    return buf.getvalue()


def trigger_mobile_vibration(duration=0.025):
    """Безопасный вызов виброотклика через plyer (на ПК молча игнорируется)."""
    try:
        from plyer import vibrator
        vibrator.vibrate(time=duration)
    except Exception:
        pass


class AudioManager:
    """Управляет фоновой музыкой, звуками свитчей и звуком апгрейда."""

    def __init__(self, bgm_file='bgm_cyber_loop.ogg'):
        self.sfx_volume = 0.5
        self.music_volume = 0.5
        self.bgm = None
        self.upgrade_sound = None
        self.kivy_clicks = {}
        self.synth_sfx_paths = {}
        self.synth_upgrade_paths = {}
        self.synth_music_paths = {}
        self._music_step = 0
        self._tmp_dir = tempfile.mkdtemp(prefix='kd_clicker_snd_')

        # Загрузка фонового трека
        bgm_path = os.path.join(BASE_DIR, bgm_file)
        if os.path.exists(bgm_path):
            self.bgm = SoundLoader.load(bgm_path)
            if self.bgm:
                self.bgm.loop = True
                self.bgm.volume = self.music_volume
                if self.music_volume > 0:
                    self.bgm.play()

        # Загрузка звука покупки апгрейда
        for candidate in UPGRADE_SOUND_CANDIDATES:
            up_path = os.path.join(BASE_DIR, candidate)
            if os.path.exists(up_path):
                loaded_up = SoundLoader.load(up_path)
                if loaded_up:
                    loaded_up.volume = self.sfx_volume
                    self.upgrade_sound = loaded_up
                    break

        # Загрузка реальных WAV/OGG свитчей для открытых уровней
        for item in SWITCH_CATALOG:
            lvl = item['level']
            if lvl >= LOCKED_FROM_LEVEL:
                continue
            snd_name = item.get('sound')
            snd_path = os.path.join(BASE_DIR, snd_name) if snd_name else ''
            if snd_path and os.path.exists(snd_path):
                loaded = SoundLoader.load(snd_path)
                if loaded:
                    loaded.volume = self.sfx_volume
                    self.kivy_clicks[lvl] = loaded

        # На Windows кэшируем синтезированные WAV по шагам громкости (10..100%) как фолбэк для winsound
        if sys.platform == 'win32':
            for step in range(10, 101, 10):
                amp = step / 100.0
                up_wav = os.path.join(self._tmp_dir, f'upgrade_{step}.wav')
                with open(up_wav, 'wb') as f:
                    f.write(_make_upgrade_wav_bytes(amp=amp))
                self.synth_upgrade_paths[step] = up_wav

            for item in SWITCH_CATALOG:
                lvl = item['level']
                if lvl < LOCKED_FROM_LEVEL and item.get('freq', 0) > 0:
                    self.synth_sfx_paths[lvl] = {}
                    for step in range(10, 101, 10):
                        amp = step / 100.0
                        p = os.path.join(self._tmp_dir, f'sfx_{lvl}_{step}.wav')
                        with open(p, 'wb') as f:
                            f.write(_make_tone_wav_bytes(item['freq'], item['duration'], amp=amp, chord=False))
                        self.synth_sfx_paths[lvl][step] = p

            notes = [196, 220, 246.94, 293.66, 261.63, 220, 196, 164.81]
            for idx, freq in enumerate(notes):
                self.synth_music_paths[idx] = {}
                for step in range(10, 101, 10):
                    amp = step / 100.0
                    p = os.path.join(self._tmp_dir, f'mus_{idx}_{step}.wav')
                    with open(p, 'wb') as f:
                        f.write(_make_tone_wav_bytes(freq, 0.12, amp=amp, chord=True))
                    self.synth_music_paths[idx][step] = p

            if not self.bgm:
                Clock.schedule_interval(self._music_tick, 0.28)

    def _nearest_step(self, vol_0_to_1):
        pct = int(round(max(0.0, min(1.0, vol_0_to_1)) * 100))
        if pct <= 0:
            return 0
        step = int(round(pct / 10.0)) * 10
        return max(10, min(100, step))

    def set_sfx_volume_percent(self, percent):
        self.sfx_volume = max(0.0, min(1.0, float(percent) / 100.0))
        for snd in self.kivy_clicks.values():
            snd.volume = self.sfx_volume
        if self.upgrade_sound:
            self.upgrade_sound.volume = self.sfx_volume

    def set_music_volume_percent(self, percent):
        self.music_volume = max(0.0, min(1.0, float(percent) / 100.0))
        if self.bgm:
            self.bgm.volume = self.music_volume
            if self.music_volume <= 0.0 and self.bgm.state == 'play':
                self.bgm.stop()
            elif self.music_volume > 0.0 and self.bgm.state != 'play':
                self.bgm.play()

    def _music_tick(self, dt):
        if sys.platform != 'win32' or self.music_volume <= 0.0:
            return
        step = self._nearest_step(self.music_volume)
        if step <= 0:
            return
        note_idx = self._music_step % len(self.synth_music_paths)
        self._music_step += 1
        wav_path = self.synth_music_paths.get(note_idx, {}).get(step)
        if wav_path and os.path.exists(wav_path):
            try:
                import winsound
                winsound.PlaySound(
                    wav_path,
                    winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NOSTOP | winsound.SND_NODEFAULT,
                )
            except Exception:
                pass

    def _play_winsound_async(self, wav_path):
        if sys.platform != 'win32' or not wav_path or not os.path.exists(wav_path):
            return False
        try:
            import winsound
            winsound.PlaySound(wav_path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            return True
        except Exception:
            return False

    def play_upgrade_sound(self):
        if self.sfx_volume <= 0.0:
            return
        if self.upgrade_sound is not None:
            try:
                if self.upgrade_sound.state == 'play':
                    self.upgrade_sound.stop()
                self.upgrade_sound.volume = self.sfx_volume
                self.upgrade_sound.play()
                if self.upgrade_sound.state == 'play':
                    return
            except Exception:
                pass
        if sys.platform == 'win32':
            step = self._nearest_step(self.sfx_volume)
            if step > 0:
                self._play_winsound_async(self.synth_upgrade_paths.get(step))

    def play_click_for_level(self, level, is_locked_sprite=False):
        """Проигрывает звук клика для выбранного свитча (заблокированные уровни молчат)."""
        if is_locked_sprite or level >= LOCKED_FROM_LEVEL or self.sfx_volume <= 0.0:
            return
        snd = self.kivy_clicks.get(level)
        if snd is not None:
            try:
                if snd.state == 'play':
                    snd.stop()
                snd.volume = self.sfx_volume
                snd.play()
                if snd.state == 'play':
                    return
            except Exception:
                pass
        if sys.platform == 'win32':
            step = self._nearest_step(self.sfx_volume)
            if step > 0:
                self._play_winsound_async(self.synth_sfx_paths.get(level, {}).get(step))


class MenuScreen(Screen):
    """Главное меню приложения."""

    def go_to_game(self):
        self.manager.transition.direction = 'left'
        self.manager.current = 'game'

    def go_to_settings(self):
        self.manager.transition.direction = 'left'
        self.manager.current = 'settings'


class SettingsScreen(Screen):
    """Экран настроек: громкость (через NeonSlider), эффекты, вибрация и сброс прогресса."""

    sfx_volume = NumericProperty(50)
    music_volume = NumericProperty(50)
    click_anim_enabled = BooleanProperty(True)
    click_particles_enabled = BooleanProperty(False)  # По умолчанию выключены по просьбе автора
    vibration_enabled = BooleanProperty(True)

    def on_sfx_volume(self, instance, value):
        app = App.get_running_app()
        if app and hasattr(app, 'audio'):
            app.audio.set_sfx_volume_percent(value)

    def on_music_volume(self, instance, value):
        app = App.get_running_app()
        if app and hasattr(app, 'audio'):
            app.audio.set_music_volume_percent(value)

    def on_click_anim_enabled(self, instance, value):
        if self.manager and self.manager.has_screen('game'):
            self.manager.get_screen('game').click_anim_enabled = bool(value)

    def on_click_particles_enabled(self, instance, value):
        if self.manager and self.manager.has_screen('game'):
            self.manager.get_screen('game').click_particles_enabled = bool(value)

    def on_vibration_enabled(self, instance, value):
        if self.manager and self.manager.has_screen('game'):
            self.manager.get_screen('game').vibration_enabled = bool(value)

    def toggle_click_anim(self):
        self.click_anim_enabled = not self.click_anim_enabled

    def toggle_click_particles(self):
        self.click_particles_enabled = not self.click_particles_enabled

    def toggle_vibration(self):
        self.vibration_enabled = not self.vibration_enabled
        if self.vibration_enabled:
            trigger_mobile_vibration(0.025)

    def go_to_menu(self):
        self.manager.transition.direction = 'right'
        self.manager.current = 'menu'

    def go_to_game(self):
        self.manager.transition.direction = 'right'
        self.manager.current = 'game'


class GameScreen(Screen):
    """Основной игровой экран: кликер, комбо/WPM, прокачка свитчей и автокликеров."""

    clicks = NumericProperty(0)
    score = NumericProperty(0)
    click_power = NumericProperty(1)
    combo_mult = NumericProperty(1.0)
    wpm_live = NumericProperty(0)
    click_anim_enabled = BooleanProperty(True)
    click_particles_enabled = BooleanProperty(False)
    vibration_enabled = BooleanProperty(True)

    switch_level = NumericProperty(1)
    preview_level = NumericProperty(1)

    display_switch_name = StringProperty('Gateron Black')
    display_switch_icon = StringProperty('target.png')
    button_sprite = StringProperty('target.png')
    is_locked_sprite = BooleanProperty(False)
    next_switch_cost = NumericProperty(15)
    can_buy_next_switch = BooleanProperty(False)
    is_max_level = BooleanProperty(False)

    auto_levels = ListProperty([0, 0, 0])
    auto_cps = ListProperty([0, 0, 0])
    auto_costs = ListProperty([15, 65, 240])

    _level_buttons = []
    _confetti_particles = []
    _confetti_event = None
    _particle_manager = None
    _click_timestamps = []
    _combo_reset_event = None

    def on_kv_post(self, base_widget):
        """Инициализация после загрузки KV-разметки."""
        overlay = self.ids.get('particle_overlay')
        self._particle_manager = ParticleManager(overlay)
        self._build_level_buttons()
        self._refresh_switch_ui()
        Clock.schedule_interval(self._auto_tick, 1.0)

    def _spawn_confetti(self, count=42):
        """Запускает падающее конфетти поверх экрана при покупке улучшения."""
        if self.width <= 0 or self.height <= 0:
            return
        with self.canvas.after:
            for _ in range(count):
                w = random.uniform(7.0, 14.0)
                h = random.uniform(5.0, 9.0)
                x = random.uniform(self.x + 12, self.right - 12 - w)
                y = random.uniform(self.top - 10, self.top + 60)
                vx = random.uniform(-95.0, 95.0)
                vy = random.uniform(-260.0, -120.0)
                angle = random.uniform(0.0, 360.0)
                v_rot = random.uniform(-360.0, 360.0)
                life = random.uniform(0.85, 1.45)
                rgba = list(random.choice(CONFETTI_COLORS))

                PushMatrix()
                rot = Rotate(angle=angle, origin=(x + w * 0.5, y + h * 0.5))
                col = Color(*rgba)
                rect = Rectangle(pos=(x, y), size=(w, h))
                PopMatrix()

                self._confetti_particles.append({
                    'x': x, 'y': y, 'w': w, 'h': h, 'vx': vx, 'vy': vy,
                    'angle': angle, 'v_rot': v_rot, 'age': 0.0, 'life': life,
                    'rgba': rgba, 'rot': rot, 'col': col, 'rect': rect,
                })

        if self._confetti_event is None:
            self._confetti_event = Clock.schedule_interval(self._update_confetti, 1.0 / 60.0)

    def _update_confetti(self, dt):
        if not self._confetti_particles:
            self._confetti_event = None
            return False
        alive = []
        for p in self._confetti_particles:
            p['age'] += dt
            if p['age'] >= p['life']:
                self.canvas.after.remove(p['rect'])
                self.canvas.after.remove(p['col'])
                self.canvas.after.remove(p['rot'])
                continue
            progress = p['age'] / p['life']
            p['vx'] += random.uniform(-180.0, 180.0) * dt
            p['vy'] -= 240.0 * dt
            p['x'] += p['vx'] * dt
            p['y'] += p['vy'] * dt
            p['angle'] = (p['angle'] + p['v_rot'] * dt) % 360.0
            cx = p['x'] + p['w'] * 0.5
            cy = p['y'] + p['h'] * 0.5
            p['rot'].angle = p['angle']
            p['rot'].origin = (cx, cy)
            p['rect'].pos = (p['x'], p['y'])
            p['col'].rgba = (p['rgba'][0], p['rgba'][1], p['rgba'][2], max(0.0, 1.0 - progress))
            alive.append(p)
        self._confetti_particles = alive
        if not self._confetti_particles:
            self._confetti_event = None
            return False
        return True

    def _on_upgrade_feedback(self, count=42):
        app = App.get_running_app()
        if app and hasattr(app, 'audio'):
            app.audio.play_upgrade_sound()
        if self.vibration_enabled:
            trigger_mobile_vibration(0.035)
        self._spawn_confetti(count=count)

    def _play_recoil_animation(self):
        """Короткая пружинная отдача кнопки клика."""
        btn = self.ids.get('click_button')
        if not btn:
            return
        Animation.cancel_all(btn, 'size_hint')
        base_w, base_h = CLICK_BASE_SIZE_HINT
        btn.size_hint = CLICK_BASE_SIZE_HINT
        recoil = (
            Animation(size_hint=(base_w * 0.85, base_h * 0.85), duration=0.045, t='out_quad')
            + Animation(size_hint=(base_w * 1.05, base_h * 1.05), duration=0.06, t='out_quad')
            + Animation(size_hint=(base_w, base_h), duration=0.075, t='out_back')
        )
        recoil.start(btn)

    def _build_level_buttons(self):
        """Создаёт горизонтальную ленту кнопок уровней L1..L16."""
        strip = self.ids.get('level_strip')
        if not strip or self._level_buttons:
            return
        strip.clear_widgets()
        for lvl in range(1, TOTAL_LEVELS + 1):
            btn = Button(
                text=f'L{lvl}',
                size_hint_x=None,
                width='38dp',
                font_size='11sp',
                bold=True,
                background_normal='',
                color=(0.97, 0.95, 1.0, 1),
            )
            btn.bind(on_press=lambda instance, target_lvl=lvl: self.select_preview_level(target_lvl))
            strip.add_widget(btn)
            self._level_buttons.append((lvl, btn))

    def _update_level_buttons_style(self):
        for lvl, btn in self._level_buttons:
            if lvl == self.preview_level:
                btn.background_color = (0.68, 0.22, 1.0, 1)
            elif lvl == self.switch_level:
                btn.background_color = (0.35, 0.12, 0.62, 1)
            else:
                btn.background_color = (0.11, 0.03, 0.22, 1)

    def _get_item(self, level):
        idx = max(0, min(level - 1, len(SWITCH_CATALOG) - 1))
        return SWITCH_CATALOG[idx]

    def _refresh_switch_ui(self):
        """Обновляет карточки текущего и просматриваемого свитча, цены и доступность покупки."""
        equipped = self._get_item(self.switch_level)
        self.click_power = equipped['power']
        locked_now = self.switch_level >= LOCKED_FROM_LEVEL
        self.is_locked_sprite = locked_now
        self.button_sprite = 'lock_icon.png' if locked_now else equipped['image']

        preview = self._get_item(self.preview_level)
        preview_locked = self.preview_level >= LOCKED_FROM_LEVEL
        self.display_switch_name = f"{preview['name']} [LOCK]" if preview_locked else preview['name']
        self.display_switch_icon = 'lock_icon.png' if preview_locked else preview['image']

        self.is_max_level = self.switch_level >= TOTAL_LEVELS
        if self.is_max_level:
            self.next_switch_cost = 0
            self.can_buy_next_switch = False
        else:
            next_item = self._get_item(self.switch_level + 1)
            self.next_switch_cost = next_item['cost']
            self.can_buy_next_switch = self.score >= self.next_switch_cost

        self._update_level_buttons_style()

    def select_preview_level(self, level):
        if 1 <= level <= TOTAL_LEVELS:
            self.preview_level = level
            self._refresh_switch_ui()

    def prev_preview_level(self):
        if self.preview_level > 1:
            self.select_preview_level(self.preview_level - 1)

    def next_preview_level(self):
        if self.preview_level < TOTAL_LEVELS:
            self.select_preview_level(self.preview_level + 1)

    def preview_switch_sound(self):
        """Тест звука выбранного в ленте свитча (работает только для открытых уровней)."""
        app = App.get_running_app()
        if app and hasattr(app, 'audio'):
            app.audio.play_click_for_level(
                self.preview_level,
                is_locked_sprite=(self.preview_level >= LOCKED_FROM_LEVEL),
            )

    def _update_combo(self):
        """Считает темп кликов (WPM) за последние 2 секунды и выставляет множитель комбо."""
        now = time.monotonic()
        self._click_timestamps = [t for t in self._click_timestamps if now - t <= 2.0]
        self._click_timestamps.append(now)

        clicks_in_window = len(self._click_timestamps)
        self.wpm_live = int(clicks_in_window * 30)

        if clicks_in_window >= 14:
            self.combo_mult = 2.0
        elif clicks_in_window >= 9:
            self.combo_mult = 1.5
        elif clicks_in_window >= 5:
            self.combo_mult = 1.2
        else:
            self.combo_mult = 1.0

        if self._combo_reset_event is not None:
            self._combo_reset_event.cancel()
        self._combo_reset_event = Clock.schedule_once(self._reset_combo, 1.25)

    def _reset_combo(self, dt):
        self._click_timestamps.clear()
        self.combo_mult = 1.0
        self.wpm_live = 0
        self._combo_reset_event = None

    def _auto_tick(self, dt):
        """Каждую секунду начисляет пассивный доход от автокликеров."""
        total_cps = sum(self.auto_cps)
        if total_cps > 0:
            self.clicks += total_cps
            self.score += total_cps
            self._refresh_switch_ui()

    def register_click(self, touch_pos=None):
        """Обрабатывает клик: комбо, очки, эффекты, анимация и звук свитча."""
        self._update_combo()
        gained = max(1, int(round(self.click_power * self.combo_mult)))
        self.clicks += 1
        self.score += gained

        if self.click_particles_enabled and self._particle_manager is not None:
            btn = self.ids.get('click_button')
            self._particle_manager.spawn_click_popup(
                amount=gained,
                source_widget=btn,
                touch_pos=touch_pos,
                combo_mult=self.combo_mult,
            )
            self._particle_manager.spawn_click_ripple(
                source_widget=btn,
                touch_pos=touch_pos,
                combo_mult=self.combo_mult,
            )

        if self.click_anim_enabled:
            self._play_recoil_animation()

        if self.vibration_enabled:
            trigger_mobile_vibration(0.02)

        app = App.get_running_app()
        if app and hasattr(app, 'audio'):
            app.audio.play_click_for_level(self.switch_level, self.is_locked_sprite)

        self._refresh_switch_ui()

    def upgrade_switch(self):
        if self.switch_level >= TOTAL_LEVELS:
            self._refresh_switch_ui()
            return
        next_item = self._get_item(self.switch_level + 1)
        if self.score >= next_item['cost']:
            self.score -= next_item['cost']
            self.switch_level += 1
            self.preview_level = self.switch_level
            self._on_upgrade_feedback(count=48)
            self._refresh_switch_ui()

    def upgrade_auto(self, index):
        cost = self.auto_costs[index]
        if self.score >= cost:
            self.score -= cost
            gain_per_lvl = [1, 6, 30][index]
            self.auto_levels[index] += 1
            self.auto_cps[index] += gain_per_lvl
            self.auto_costs[index] = int(cost * 1.55) + 15
            self._on_upgrade_feedback(count=32)
            self._refresh_switch_ui()

    def reset_clicks(self):
        self.clicks = 0
        self.score = 0
        self.combo_mult = 1.0
        self.wpm_live = 0
        self._click_timestamps.clear()
        self.switch_level = 1
        self.preview_level = 1
        self.auto_levels = [0, 0, 0]
        self.auto_cps = [0, 0, 0]
        self.auto_costs = [15, 65, 240]
        self._refresh_switch_ui()

    def go_to_menu(self):
        self.manager.transition.direction = 'right'
        self.manager.current = 'menu'

    def go_to_settings(self):
        self.manager.transition.direction = 'left'
        self.manager.current = 'settings'


class ClickerApp(App):
    """Точка входа Kivy: собирает AudioManager, KV-разметку и экраны."""

    def build(self):
        self.audio = AudioManager(bgm_file='bgm_cyber_loop.ogg')
        Builder.load_file(os.path.join(BASE_DIR, 'clicker.kv'))
        sm = ScreenManager()
        sm.add_widget(MenuScreen(name='menu'))
        sm.add_widget(GameScreen(name='game'))
        sm.add_widget(SettingsScreen(name='settings'))
        return sm


if __name__ == '__main__':
    ClickerApp().run()
