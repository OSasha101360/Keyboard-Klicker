import random

from kivy.animation import Animation
from kivy.graphics import Color, Ellipse, Line, RoundedRectangle
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget


class ParticleOverlay(FloatLayout):
    """Прозрачный слой поверх всего экрана для эффектов клика.

    Переопределяем on_touch_down так, чтобы слой не перехватывал касания
    и клики спокойно доходили до кнопки и других элементов интерфейса.
    """

    def on_touch_down(self, touch):
        return False


class ClickPopupBubble(Label):
    """Всплывающее облачко с приростом очков (и множителем комбо, если он активен)."""

    def __init__(self, amount, combo_mult=1.0, **kwargs):
        label_text = f'+{amount:,}'.replace(',', ' ')
        # Показываем множитель только когда игрок реально разогнался (выше 1.05x)
        if combo_mult > 1.05:
            label_text = f'{label_text}  x{combo_mult:.1f}'

        super().__init__(
            text=label_text,
            font_size='20sp',
            bold=True,
            color=(0.97, 0.95, 1.0, 1.0),
            size_hint=(None, None),
            halign='center',
            valign='middle',
            **kwargs,
        )
        # Подбираем размер плашки под рендер текста, чтобы цифры не обрезались
        self.padding = (14, 6)
        self.texture_update()
        self.size = (
            max(68, self.texture_size[0] + 26),
            max(34, self.texture_size[1] + 12),
        )
        self.text_size = self.size

        # На высоком комбо подсвечиваем рамку бирюзовым неоном, в обычном режиме — фиолетовым
        border_rgba = (0.18, 0.95, 0.85, 0.98) if combo_mult >= 1.5 else (0.68, 0.22, 1.0, 0.98)

        # Рисуем фон и обводку через canvas.before (ниже текста самого Label)
        with self.canvas.before:
            self._bg_color = Color(0.16, 0.05, 0.31, 0.94)
            self._bg_rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[16])
            self._border_color = Color(*border_rgba)
            self._border_line = Line(
                rounded_rectangle=(self.x, self.y, self.width, self.height, 16),
                width=1.6,
            )

        self.bind(pos=self._sync_canvas, size=self._sync_canvas)

    def _sync_canvas(self, *args):
        """Синхронизирует геометрию фона и рамки при движении/анимации виджета."""
        self._bg_rect.pos = self.pos
        self._bg_rect.size = self.size
        self._border_line.rounded_rectangle = (
            self.x,
            self.y,
            self.width,
            self.height,
            16,
        )

    def play(self, parent_widget, start_pos, drift_x=0.0, rise_y=78.0, duration=0.72):
        """Запускает полёт облачка вверх с плавным появлением и затуханием."""
        self.center = start_pos
        self.opacity = 0.0
        parent_widget.add_widget(self)

        target_x = self.x + drift_x
        target_y = self.y + rise_y

        # Движение и прозрачность анимируем параллельно
        anim_move = Animation(x=target_x, y=target_y, duration=duration, t='out_cubic')
        anim_in = Animation(opacity=1.0, duration=duration * 0.20, t='out_quad')
        anim_hold = Animation(opacity=1.0, duration=duration * 0.32)
        anim_out = Animation(opacity=0.0, duration=duration * 0.48, t='in_quad')
        anim_alpha = anim_in + anim_hold + anim_out

        def _cleanup(*args):
            # Удаляем виджет из дерева Kivy после завершения анимации, чтобы не копить мусор
            if self.parent is not None:
                self.parent.remove_widget(self)

        anim_alpha.bind(on_complete=_cleanup)
        anim_move.start(self)
        anim_alpha.start(self)


class ClickRipple(Widget):
    """Расширяющееся неоновое кольцо (волна) в точке клика."""

    def __init__(self, center_pos, rgba=(0.68, 0.22, 1.0, 0.85), **kwargs):
        super().__init__(size_hint=(None, None), size=(16, 16), **kwargs)
        self._center_pos = center_pos
        self._rgba = list(rgba)
        self.center = center_pos

        with self.canvas:
            self._color = Color(*self._rgba)
            self._line = Line(circle=(center_pos[0], center_pos[1], 8), width=2.0)
            self._glow = Ellipse(
                pos=(center_pos[0] - 8, center_pos[1] - 8),
                size=(16, 16),
            )

        self.bind(size=self._sync_canvas)

    def _sync_canvas(self, *args):
        """Пересчитывает радиус кольца по текущей ширине виджета во время анимации."""
        cx, cy = self._center_pos
        radius = max(4.0, self.width * 0.5)
        self._line.circle = (cx, cy, radius)
        self._glow.pos = (cx - radius, cy - radius)
        self._glow.size = (radius * 2.0, radius * 2.0)

    def play(self, parent_widget, duration=0.34):
        """Раскрывает кольцо и гасит его альфа-канал."""
        parent_widget.add_widget(self)
        anim = Animation(size=(124, 124), duration=duration, t='out_quad')

        def _on_progress(animation, widget, progress):
            alpha = max(0.0, self._rgba[3] * (1.0 - progress))
            self._color.rgba = (self._rgba[0], self._rgba[1], self._rgba[2], alpha)

        def _cleanup(*args):
            if self.parent is not None:
                self.parent.remove_widget(self)

        anim.bind(on_progress=_on_progress)
        anim.bind(on_complete=_cleanup)
        anim.start(self)


class ParticleManager:
    """Координирует спавн облачков и колец относительно ParticleOverlay."""

    def __init__(self, overlay_widget):
        self.overlay = overlay_widget

    def _to_overlay_pos(self, source_widget=None, touch_pos=None):
        """Переводит координаты касания (или центра кнопки) в локальные координаты оверлея."""
        if self.overlay is None:
            return (0.0, 0.0)
        if touch_pos is not None:
            # touch_pos приходит в оконных координатах; to_widget учитывает смещение оверлея
            lx, ly = self.overlay.to_widget(*touch_pos)
            return (lx, ly)
        if source_widget is not None:
            win_x, win_y = source_widget.to_window(source_widget.center_x, source_widget.center_y)
            lx, ly = self.overlay.to_widget(win_x, win_y)
            return (lx, ly)
        return (self.overlay.width * 0.5, self.overlay.height * 0.5)

    def spawn_click_popup(self, amount, source_widget=None, touch_pos=None, combo_mult=1.0):
        if self.overlay is None or self.overlay.width <= 0 or self.overlay.height <= 0:
            return

        cx, cy = self._to_overlay_pos(source_widget=source_widget, touch_pos=touch_pos)
        drift_x = random.uniform(-20.0, 20.0)
        rise_y = random.uniform(54.0, 82.0)

        bubble = ClickPopupBubble(amount=amount, combo_mult=combo_mult)
        bubble.play(
            parent_widget=self.overlay,
            start_pos=(cx, cy),
            drift_x=drift_x,
            rise_y=rise_y,
        )

    def spawn_click_ripple(self, source_widget=None, touch_pos=None, combo_mult=1.0):
        if self.overlay is None or self.overlay.width <= 0 or self.overlay.height <= 0:
            return

        cx, cy = self._to_overlay_pos(source_widget=source_widget, touch_pos=touch_pos)
        rgba = (0.18, 0.95, 0.85, 0.85) if combo_mult >= 1.5 else (0.68, 0.22, 1.0, 0.85)
        ripple = ClickRipple(center_pos=(cx, cy), rgba=rgba)
        ripple.play(parent_widget=self.overlay)
