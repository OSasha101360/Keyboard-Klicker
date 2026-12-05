from kivy.config import Config

Config.set('graphics', 'width', '390')
Config.set('graphics', 'height', '760')
Config.set('graphics', 'resizable', '1')

import io
import math
import os
import struct
import sys
import tempfile
import wave

from kivy.app import App
from kivy.clock import Clock
from kivy.core.audio import SoundLoader
from kivy.lang import Builder
from kivy.properties import (
    BooleanProperty,
    ListProperty,
    NumericProperty,
    StringProperty,
)
from kivy.uix.button import Button
from kivy.uix.screenmanager import Screen, ScreenManager


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TOTAL_LEVELS = 16
LOCKED_FROM_LEVEL = 5

# 'cost' внутри элемента с level=N — это цена перехода с (N-1) на N уровень:
# 1 -> 2 стоит 15
# 2 -> 3 стоит 60
# 3 -> 4 стоит 220
# 4 -> 5 стоит 25 000 (> 9999)
SWITCH_CATALOG = [
    {
        'level': 1,
        'name': 'Gateron Black',
        'image': 'target.png',
        'sound': 'click_lvl1_tan.wav',
        'freq': 260,
        'duration': 0.04,
        'power': 1,
        'cost': 0,
    },
    {
        'level': 2,
        'name': 'Cherry MX Red',
        'image': 'switch_cherry_red.png',
        'sound': 'click_lvl2_red.wav',
        'freq': 380,
        'duration': 0.038,
        'power': 3,
        'cost': 15,
    },
    {
        'level': 3,
        'name': 'Holy Panda',
        'image': 'switch_holy_panda.png',
        'sound': 'click_lvl3_panda.wav',
        'freq': 200,
        'duration': 0.05,
        'power': 10,
        'cost': 60,
    },
    {
        'level': 4,
        'name': 'Optical Yellow',
        'image': 'switch_optical_yellow.png',
        'sound': 'click_lvl4_yellow.wav',
        'freq': 560,
        'duration': 0.035,
        'power': 35,
        'cost': 220,
    },
    {
        'level': 5,
        'name': 'Zealios V2',
        'image': 'lock_icon.png',
        'sound': '',
        'freq': 0,
        'duration': 0.0,
        'power': 80,
        'cost': 25000,
    },
    {
        'level': 6,
        'name': 'NK Cream',
        'image': 'lock_icon.png',
        'sound': '',
        'freq': 0,
        'duration': 0.0,
        'power': 140,
        'cost': 75000,
    },
    {
        'level': 7,
        'name': 'Boba U4T',
        'image': 'lock_icon.png',
        'sound': '',
        'freq': 0,
        'duration': 0.0,
        'power': 220,
        'cost': 180000,
    },
    {
        'level': 8,
        'name': 'Gateron Oil King',
        'image': 'lock_icon.png',
        'sound': '',
        'freq': 0,
        'duration': 0.0,
        'power': 350,
        'cost': 400000,
    },
    {
        'level': 9,
        'name': 'Kailh Box Jade',
        'image': 'lock_icon.png',
        'sound': '',
        'freq': 0,
        'duration': 0.0,
        'power': 520,
        'cost': 900000,
    },
    {
        'level': 10,
        'name': 'Drop Halo True',
        'image': 'lock_icon.png',
        'sound': '',
        'freq': 0,
        'duration': 0.0,
        'power': 750,
        'cost': 2000000,
    },
    {
        'level': 11,
        'name': 'TTC Gold Pink',
        'image': 'lock_icon.png',
        'sound': '',
        'freq': 0,
        'duration': 0.0,
        'power': 1050,
        'cost': 5000000,
    },
    {
        'level': 12,
        'name': 'Durock POM',
        'image': 'lock_icon.png',
        'sound': '',
        'freq': 0,
        'duration': 0.0,
        'power': 1450,
        'cost': 10000000,
    },
    {
        'level': 13,
        'name': 'Akko Lavender',
        'image': 'lock_icon.png',
        'sound': '',
        'freq': 0,
        'duration': 0.0,
        'power': 2000,
        'cost': 25000000,
    },
    {
        'level': 14,
        'name': 'Gateron Ink Black',
        'image': 'lock_icon.png',
        'sound': '',
        'freq': 0,
        'duration': 0.0,
        'power': 2800,
        'cost': 50000000,
    },
    {
        'level': 15,
        'name': 'Cherry MX Silent Red',
        'image': 'lock_icon.png',
        'sound': '',
        'freq': 0,
        'duration': 0.0,
        'power': 4000,
        'cost': 100000000,
    },
    {
        'level': 16,
        'name': 'Hall Effect Pro',
        'image': 'lock_icon.png',
        'sound': '',
        'freq': 0,
        'duration': 0.0,
        'power': 6000,
        'cost': 999999999,
    },
]


def _make_tone_wav_bytes(freq=260, duration=0.04, amp=0.9, sample_rate=22050, chord=False):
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


class AudioManager:
    """
    Линейная шкала громкости:
    0 -> 0.0 (тишина)
    50 -> 0.5 (половина)
    100 -> 1.0 (максимум)
    """

    def __init__(self, bgm_file='bgm_cyber_loop.ogg'):
        self.sfx_volume = 0.5
        self.music_volume = 0.5
        self.bgm = None
        self.kivy_clicks = {}
        self.synth_sfx_paths = {}
        self.synth_music_paths = {}
        self._music_step = 0
        self._tmp_dir = tempfile.mkdtemp(prefix='kd_clicker_snd_')

        bgm_path = os.path.join(BASE_DIR, bgm_file)
        if os.path.exists(bgm_path):
            self.bgm = SoundLoader.load(bgm_path)
            if self.bgm:
                self.bgm.loop = True
                self.bgm.volume = self.music_volume
                if self.music_volume > 0:
                    self.bgm.play()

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

        if sys.platform == 'win32':
            for item in SWITCH_CATALOG:
                lvl = item['level']
                if lvl < LOCKED_FROM_LEVEL and item.get('freq', 0) > 0:
                    self.synth_sfx_paths[lvl] = {}
                    for step in range(10, 101, 10):
                        amp = step / 100.0
                        p = os.path.join(self._tmp_dir, f'sfx_{lvl}_{step}.wav')
                        with open(p, 'wb') as f:
                            f.write(
                                _make_tone_wav_bytes(
                                    item['freq'], item['duration'], amp=amp, chord=False
                                )
                            )
                        self.synth_sfx_paths[lvl][step] = p

            notes = [196, 220, 246.94, 293.66, 261.63, 220, 196, 164.81]
            for idx, freq in enumerate(notes):
                self.synth_music_paths[idx] = {}
                for step in range(10, 101, 10):
                    amp = step / 100.0
                    p = os.path.join(self._tmp_dir, f'mus_{idx}_{step}.wav')
                    with open(p, 'wb') as f:
                        f.write(
                            _make_tone_wav_bytes(
                                freq, 0.12, amp=amp, chord=True
                            )
                        )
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
                    wav_path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NOSTOP
                )
            except Exception:
                pass

    def play_click_for_level(self, level, is_locked_sprite=False):
        if is_locked_sprite or level >= LOCKED_FROM_LEVEL or self.sfx_volume <= 0.0:
            return

        snd = self.kivy_clicks.get(level)
        if snd:
            snd.stop()
            snd.volume = self.sfx_volume
            snd.play()
            return

        if sys.platform == 'win32':
            step = self._nearest_step(self.sfx_volume)
            if step <= 0:
                return
            wav_path = self.synth_sfx_paths.get(level, {}).get(step)
            if wav_path and os.path.exists(wav_path):
                try:
                    import winsound
                    # Короткий 35-50 мс звук: проигрывается чётко и не глушится соседними вызовами
                    winsound.PlaySound(wav_path, winsound.SND_FILENAME)
                except Exception:
                    pass


class MenuScreen(Screen):
    def go_to_game(self):
        self.manager.transition.direction = 'left'
        self.manager.current = 'game'

    def go_to_settings(self):
        self.manager.transition.direction = 'left'
        self.manager.current = 'settings'


class SettingsScreen(Screen):
    sfx_volume = NumericProperty(50)
    music_volume = NumericProperty(50)

    def on_sfx_volume(self, instance, value):
        app = App.get_running_app()
        if app and hasattr(app, 'audio'):
            app.audio.set_sfx_volume_percent(value)

    def on_music_volume(self, instance, value):
        app = App.get_running_app()
        if app and hasattr(app, 'audio'):
            app.audio.set_music_volume_percent(value)

    def go_to_menu(self):
        self.manager.transition.direction = 'right'
        self.manager.current = 'menu'

    def go_to_game(self):
        self.manager.transition.direction = 'right'
        self.manager.current = 'game'


class GameScreen(Screen):
    clicks = NumericProperty(0)
    score = NumericProperty(0)
    click_power = NumericProperty(1)

    switch_level = NumericProperty(1)
    preview_level = NumericProperty(1)

    display_switch_name = StringProperty('Gateron Black')
    display_switch_icon = StringProperty('target.png')
    button_sprite = StringProperty('target.png')
    is_locked_sprite = BooleanProperty(False)
    next_switch_cost = NumericProperty(15)
    can_buy_next_switch = BooleanProperty(False)
    is_max_level = BooleanProperty(False)

    auto_levels = ListProperty([1, 2, 3])
    auto_cps = ListProperty([0, 0, 0])
    auto_costs = ListProperty([15, 65, 240])

    _level_buttons = []

    def on_kv_post(self, base_widget):
        self._build_level_buttons()
        self._refresh_switch_ui()
        Clock.schedule_interval(self._auto_tick, 1.0)

    def _build_level_buttons(self):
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

    def _auto_tick(self, dt):
        total_cps = sum(self.auto_cps)
        if total_cps > 0:
            self.clicks += total_cps
            self.score += total_cps
            self._refresh_switch_ui()

    def register_click(self):
        self.clicks += self.click_power
        self.score += self.click_power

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
            self._refresh_switch_ui()

    def upgrade_auto(self, index):
        cost = self.auto_costs[index]
        if self.score >= cost:
            self.score -= cost
            gain_per_lvl = [1, 6, 30][index]
            self.auto_cps[index] += gain_per_lvl
            self.auto_costs[index] = int(cost * 1.55) + 15
            self._refresh_switch_ui()

    def reset_clicks(self):
        self.clicks = 0
        self.score = 0
        self.switch_level = 1
        self.preview_level = 1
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
