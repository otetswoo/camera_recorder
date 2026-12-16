"""Окно настроек Camera Recorder."""

from __future__ import annotations

import logging

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from ..config import Config, StoredFocus
from ..video.profiles import PROFILE_ORDER, PROFILES, build_plan
from .widgets import dropdown, level_bar, section

log = logging.getLogger(__name__)


class SettingsWindow(Gtk.Window):
    def __init__(self, main_window) -> None:
        super().__init__(title="Настройки", modal=True)
        self.main = main_window
        self.set_default_size(560, 760)
        self.set_transient_for(main_window)
        self._updating = False
        self._disposed = False
        self._audio_ids: list[str | None] = []
        self._encoder_factories: list[str] = []
        self._folder_dialog = None

        # Окно использует системные декорации GNOME: собственные кнопки
        # закрытия и Gtk.HeaderBar не создаются, поэтому дублирования
        # элементов управления окном нет.
        self.connect("close-request", self._on_close_request)
        self.connect("destroy", self._on_destroy)

        scroller = Gtk.ScrolledWindow(hexpand=True, vexpand=True)
        self.set_child(scroller)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_margin_top(18)
        box.set_margin_bottom(18)
        box.set_margin_start(18)
        box.set_margin_end(18)
        scroller.set_child(box)

        # --- камера -------------------------------------------------------
        box.append(section("Камера"))
        self.camera_label = Gtk.Label(xalign=0, wrap=True)
        self.camera_label.add_css_class("hint")
        box.append(self.camera_label)

        self.focus_auto = Gtk.Switch()
        self.focus_auto.connect("notify::active", self._on_focus_auto)
        box.append(self._row("Автофокус", self.focus_auto))

        self.focus_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.focus_scale.set_draw_value(True)
        self.focus_scale.set_digits(0)
        self.focus_scale.set_value(0)
        self.focus_scale.connect("value-changed", self._on_focus_scale)
        box.append(self._row("Ручной фокус, %", self.focus_scale, expand=True))

        self.focus_status = Gtk.Label(xalign=0, wrap=True)
        self.focus_status.add_css_class("hint")
        box.append(self.focus_status)

        # --- запись -------------------------------------------------------
        box.append(section("Запись"))
        self.profile_dropdown = dropdown([PROFILES[key].title for key in PROFILE_ORDER])
        self.profile_dropdown.connect("notify::selected", self._on_profile)
        box.append(self._row("Профиль", self.profile_dropdown))

        self.mode_label = Gtk.Label(xalign=0, wrap=True)
        self.mode_label.add_css_class("hint")
        box.append(self.mode_label)

        self.encoder_dropdown = dropdown(["Автоматически"])
        self.encoder_dropdown.connect("notify::selected", self._on_encoder)
        box.append(self._row("Кодировщик", self.encoder_dropdown))

        self.encoder_status = Gtk.Label(xalign=0, wrap=True)
        self.encoder_status.add_css_class("hint")
        box.append(self.encoder_status)

        # --- звук ---------------------------------------------------------
        box.append(section("Звук"))
        self.audio_enabled = Gtk.Switch()
        self.audio_enabled.connect("notify::active", self._on_audio_enabled)
        box.append(self._row("Записывать звук", self.audio_enabled))

        self.audio_dropdown = dropdown(["Системный источник по умолчанию"])
        self.audio_dropdown.connect("notify::selected", self._on_audio_device)
        box.append(self._row("Микрофон", self.audio_dropdown))

        self.gain_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 200, 5)
        self.gain_scale.set_draw_value(True)
        self.gain_scale.set_value(100)
        self.gain_scale.connect("value-changed", self._on_gain)
        box.append(self._row("Усиление, %", self.gain_scale, expand=True))

        self.audio_level = level_bar()
        self.audio_level.set_hexpand(True)
        level_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        level_row.append(Gtk.Label(label="Уровень", xalign=0))
        level_row.append(self.audio_level)
        box.append(level_row)
        self.audio_hint = Gtk.Label(xalign=0, wrap=True)
        self.audio_hint.add_css_class("hint")
        box.append(self.audio_hint)

        # --- эффекты ------------------------------------------------------
        box.append(section("Эффекты изображения"))
        self.blur_enabled = Gtk.Switch()
        self.blur_enabled.connect("notify::active", self._on_blur_enabled)
        box.append(self._row("Размытие фона", self.blur_enabled))

        self.blur_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 5)
        self.blur_scale.set_draw_value(True)
        self.blur_scale.set_value(50)
        self.blur_scale.connect("value-changed", self._on_blur_strength)
        box.append(self._row("Степень размытия", self.blur_scale, expand=True))

        self.blur_softness = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 5)
        self.blur_softness.set_draw_value(True)
        self.blur_softness.set_value(50)
        self.blur_softness.connect("value-changed", self._on_blur_softness)
        box.append(self._row("Мягкость границы", self.blur_softness, expand=True))

        self.blur_quality = dropdown(["Высокое", "Сбалансированное", "Производительность"])
        self.blur_quality.connect("notify::selected", self._on_blur_quality)
        box.append(self._row("Качество маски", self.blur_quality))

        self.blur_status = Gtk.Label(xalign=0, wrap=True)
        self.blur_status.add_css_class("hint")
        box.append(self.blur_status)

        # --- файлы --------------------------------------------------------
        box.append(section("Файлы"))
        folder_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.folder_label = Gtk.Label(xalign=0, hexpand=True, ellipsize=3)
        folder_row.append(self.folder_label)
        choose = Gtk.Button(label="Выбрать…")
        choose.connect("clicked", self._on_choose_folder)
        folder_row.append(choose)
        box.append(folder_row)

        self.refresh()

    @staticmethod
    def _row(text: str, widget: Gtk.Widget, expand: bool = False) -> Gtk.Box:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        label = Gtk.Label(label=text, xalign=0)
        if expand:
            # Ползунок забирает всю доступную ширину строки; метка получает
            # фиксированную колонку, поэтому шкала не сжимается до минимума.
            label.set_size_request(150, -1)
            label.set_valign(Gtk.Align.CENTER)
            widget.set_hexpand(True)
            widget.set_halign(Gtk.Align.FILL)
            widget.set_size_request(260, -1)
        else:
            label.set_hexpand(True)
            widget.set_halign(Gtk.Align.END)
        row.append(label)
        row.append(widget)
        return row

    # ------------------------------------------------------------------ window
    def _on_close_request(self, *_args) -> bool:
        self._disposed = True
        main = self.main
        self.destroy()
        if getattr(main, "settings_window", None) is self:
            main.settings_window = None
        return True

    def _on_destroy(self, *_args) -> None:
        self._disposed = True

    # ------------------------------------------------------------------ state
    def refresh(self) -> None:
        if self._disposed:
            return
        self._updating = True
        try:
            main = self.main
            config: Config = main.config
            camera = main.camera
            if camera is None:
                self.camera_label.set_text("Камера не выбрана")
            else:
                self.camera_label.set_text(f"{camera.name}\n{camera.detail}")
            stored = config.focus_for(camera.id) if camera else None
            auto_control = camera.focus.auto if camera else None
            manual_control = camera.focus.absolute if camera else None
            auto = stored.auto if stored else bool(camera.focus.auto_enabled) if camera else False
            self.focus_auto.set_sensitive(auto_control is not None)
            self.focus_auto.set_active(bool(auto))
            # При включённом автофокусе ручной контрол в V4L2 неактивен:
            # ползунок показывает состояние, но не отправляет команды.
            self.focus_scale.set_sensitive(manual_control is not None and not auto)
            if camera is None:
                self.focus_scale.set_range(0, 100)
                self.focus_scale.set_value(0)
                self.focus_status.set_text("Управление фокусом недоступно: камера не выбрана.")
            elif manual_control is None:
                self.focus_scale.set_range(0, 100)
                self.focus_scale.set_value(0)
                self.focus_status.set_text(camera.focus.describe())
            else:
                step = max(1, int(manual_control.step))
                self.focus_scale.set_range(manual_control.minimum, manual_control.maximum)
                self.focus_scale.set_increments(
                    step, max(step, (manual_control.maximum - manual_control.minimum) // 10)
                )
                value = None
                display = getattr(main, "focus_display_value", None)
                if callable(display):
                    value = display()
                if value is None:
                    value = manual_control.value
                if value is None:
                    value = manual_control.minimum
                self.focus_scale.set_value(
                    max(manual_control.minimum, min(manual_control.maximum, int(value)))
                )
                status = camera.focus.describe()
                if auto:
                    status += "; автофокус включён — ручная регулировка недоступна"
                self.focus_status.set_text(status)

            try:
                self.profile_dropdown.set_selected(PROFILE_ORDER.index(config.profile))
            except ValueError:
                self.profile_dropdown.set_selected(1)
            self._refresh_mode_label()

            labels = ["Автоматически"]
            self._encoder_factories = ["auto"]
            current_index = 0
            for index, info in enumerate(main.encoders, start=1):
                labels.append(info.status_label)
                self._encoder_factories.append(info.factory)
                if info.factory == config.encoder:
                    current_index = index
            self.encoder_dropdown.set_model(Gtk.StringList.new(labels))
            self.encoder_dropdown.set_selected(current_index)
            selected = config.encoder if config.encoder != "auto" else "автоматический выбор"
            self.encoder_status.set_text(f"Выбрано: {selected}; проверка выполняется в фоне.")

            self.audio_enabled.set_active(config.audio_enabled)
            self._refresh_audio()
            self.gain_scale.set_value(config.mic_gain)
            self.audio_hint.set_text(
                "При недоступности микрофона запись продолжится без звука."
            )

            self.blur_enabled.set_active(config.blur_enabled)
            self.blur_scale.set_value(config.blur_strength)
            self.blur_softness.set_value(config.blur_softness)
            self.blur_quality.set_selected(
                {"high": 0, "balanced": 1, "performance": 2}.get(config.blur_quality, 1)
            )
            available, message = main.blur_status()
            self.blur_enabled.set_sensitive(available or config.blur_enabled)
            self.blur_scale.set_sensitive(available)
            self.blur_softness.set_sensitive(available)
            self.blur_quality.set_sensitive(available)
            text = ("Доступно: " if available else "Недоступно: ") + message
            if not available and config.blur_enabled:
                text += ". Функция была включена ранее; выключите переключатель."
            self.blur_status.set_text(text)

            self.folder_label.set_text(config.output_dir)
        finally:
            self._updating = False

    def _refresh_mode_label(self) -> None:
        camera = self.main.camera
        if camera is None:
            self.mode_label.set_text("Режим не выбран.")
            return
        try:
            plan, bitrate = build_plan(self.main.config.profile, list(camera.modes))
            self.mode_label.set_text(f"Фактический режим: {plan.label}, {bitrate} Кбит/с")
        except ValueError:
            self.mode_label.set_text("Камера не сообщила доступные режимы.")

    def _refresh_audio(self) -> None:
        labels = ["Системный источник по умолчанию"]
        self._audio_ids = [None]
        selected = 0
        for index, device in enumerate(self.main.audio_devices, start=1):
            labels.append(device.label)
            self._audio_ids.append(device.id)
            if device.id == self.main.config.audio_device:
                selected = index
        self.audio_dropdown.set_model(Gtk.StringList.new(labels))
        self.audio_dropdown.set_selected(selected)
        self.audio_dropdown.set_sensitive(self.main.config.audio_enabled)

    def update_level(self, amplitude: float, peak_db: float) -> None:
        if self._disposed:
            return
        self.audio_level.set_value(max(0.0, min(1.0, amplitude)))
        self.audio_hint.set_text(
            f"Пик {peak_db:.1f} dBFS" + (" — близко к перегрузке" if peak_db > -1.0 else "")
        )

    # ---------------------------------------------------------------- callbacks
    def _on_focus_auto(self, switch: Gtk.Switch, _param) -> None:
        if self._updating or self._disposed:
            return
        self.main.set_focus_auto(switch.get_active())

    def _on_focus_scale(self, scale: Gtk.Scale) -> None:
        if self._updating or self._disposed:
            return
        setter = getattr(self.main, "set_focus_manual_value", None)
        if callable(setter):
            setter(int(round(scale.get_value())))
        else:
            self.main.set_focus_manual_percent(scale.get_value())

    def _on_profile(self, widget: Gtk.DropDown, _param) -> None:
        if self._updating or self._disposed:
            return
        index = widget.get_selected()
        if 0 <= index < len(PROFILE_ORDER):
            self.main.set_profile(PROFILE_ORDER[index])
            self._refresh_mode_label()

    def _on_encoder(self, widget: Gtk.DropDown, _param) -> None:
        if self._updating or self._disposed:
            return
        index = widget.get_selected()
        if 0 <= index < len(self._encoder_factories):
            self.main.set_encoder(self._encoder_factories[index])

    def _on_audio_enabled(self, switch: Gtk.Switch, _param) -> None:
        if self._updating or self._disposed:
            return
        self.main.set_audio_enabled(switch.get_active())
        self.audio_dropdown.set_sensitive(switch.get_active())

    def _on_audio_device(self, widget: Gtk.DropDown, _param) -> None:
        if self._updating or self._disposed:
            return
        index = widget.get_selected()
        if 0 <= index < len(self._audio_ids):
            self.main.set_audio_device(self._audio_ids[index])

    def _on_gain(self, scale: Gtk.Scale) -> None:
        if self._updating or self._disposed:
            return
        self.main.set_mic_gain(int(round(scale.get_value())))

    def _on_blur_enabled(self, switch: Gtk.Switch, _param) -> None:
        if self._updating or self._disposed:
            return
        if not self.main.set_blur_enabled(switch.get_active()):
            self._updating = True
            switch.set_active(self.main.config.blur_enabled)
            self._updating = False

    def _on_blur_strength(self, scale: Gtk.Scale) -> None:
        if self._updating or self._disposed:
            return
        self.main.set_blur_strength(int(round(scale.get_value())))

    def _on_blur_softness(self, scale: Gtk.Scale) -> None:
        if self._updating or self._disposed:
            return
        self.main.set_blur_softness(int(round(scale.get_value())))

    def _on_blur_quality(self, widget: Gtk.DropDown, _param) -> None:
        if self._updating or self._disposed:
            return
        quality = ("high", "balanced", "performance")[max(0, min(2, widget.get_selected()))]
        self.main.set_blur_quality(quality)

    def _on_choose_folder(self, _button: Gtk.Button) -> None:
        if self._disposed:
            return
        # Gtk.FileDialog появился в GTK 4.10. На более старых GTK4
        # (в том числе в штатном стеке ALT Education 11.2) используем
        # Gtk.FileChooserNative, доступный с GTK 4.0.
        if hasattr(Gtk, "FileDialog"):
            try:
                dialog = Gtk.FileDialog(title="Каталог для записей")
                dialog.select_folder(self, None, self._on_folder_selected)
                return
            except Exception as error:  # noqa: BLE001
                log.warning("Gtk.FileDialog недоступен, используется FileChooserNative: %s", error)
        try:
            dialog = Gtk.FileChooserNative.new(
                "Каталог для записей",
                self,
                Gtk.FileChooserAction.SELECT_FOLDER,
                "Выбрать",
                "Отмена",
            )
            dialog.set_modal(True)
            dialog.connect("response", self._on_folder_native_response)
            self._folder_dialog = dialog
            dialog.show()
        except Exception as error:  # noqa: BLE001
            log.error("Не удалось открыть диалог выбора каталога: %s", error)
            self.main.show_message(f"Не удалось открыть диалог выбора каталога: {error}", error=True)

    def _on_folder_selected(self, dialog: Gtk.FileDialog, result) -> None:
        if self._disposed:
            return
        try:
            folder = dialog.select_folder_finish(result)
        except Exception:  # noqa: BLE001 - отмена выбора
            return
        if folder is not None and not self._disposed:
            path = folder.get_path()
            if path:
                self.main.set_output_dir(path)
                self.folder_label.set_text(path)

    def _on_folder_native_response(self, dialog, response) -> None:
        try:
            if response == Gtk.ResponseType.ACCEPT and not self._disposed:
                folder = dialog.get_file()
                path = folder.get_path() if folder is not None else None
                if path:
                    self.main.set_output_dir(path)
                    self.folder_label.set_text(path)
        finally:
            dialog.destroy()
            if self._folder_dialog is dialog:
                self._folder_dialog = None
