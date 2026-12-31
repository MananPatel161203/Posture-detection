"""CustomTkinter UI and webcam lifecycle."""
import logging
import os
import sqlite3
import time
import tkinter as tk

import cv2
import customtkinter as ctk
from PIL import Image, ImageTk

from .engine import AlertGate, Calibration, PostureEngine, State, Thresholds
from .vision import PoseTracker
from .dataset import Recorder
from .ml import HybridDetector, Predictor
from .storage import HistoryStore
from .session import SessionTracker, time_label, percent_label
from .history_ui import HistoryPanel
from .dashboard_ui import DashboardPage
from .theme import BG, PANEL, TEXT, MUTED, GREEN, RED, AMBER, load_theme, save_theme
from .alert_settings import AlertPreferences, COOLDOWNS, load_alert_preferences, save_alert_preferences

try:
    import winsound
except ImportError:
    winsound = None

LOG = logging.getLogger(__name__)
ctk.set_appearance_mode(load_theme())
ctk.set_default_color_theme("blue")


class PostureApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.demo_mode = os.environ.get("POSTUREAI_DEMO") == "1"
        self.title("PostureAI | Synthetic demo" if self.demo_mode else "PostureAI | Monitor and Analytics")
        self.geometry("1220x820")
        self.minsize(1020, 700)
        self.configure(fg_color=BG)
        self.cap = None
        self.tracker = None
        self.job = None
        self.running = False
        self.failures = 0
        self.engine = PostureEngine()
        self.hybrid = HybridDetector(self.engine)
        self.recorder = Recorder()
        self.alert_preferences = load_alert_preferences()
        self.gate = AlertGate(self.alert_preferences.cooldown_seconds)
        self.calibration = None
        self.calibrated = False
        self.photo = None
        self.history_store = None
        self.session_tracker = None
        self.dashboard_page = None
        self.history_page = None
        self.active_page = "Live monitor"
        self.last_analytics_ui = 0.0
        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._close)

    def _label(self, parent, text="", size=14, color=None, bold=False, **kwargs):
        return ctk.CTkLabel(parent, text=text, text_color=color or TEXT,
                            font=ctk.CTkFont(size=size, weight="bold" if bold else "normal"),
                            **kwargs)

    def _build_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=25, pady=(18, 12))
        self._label(header, "PostureAI", 28, bold=True).pack(side="left")
        self.nav = ctk.CTkSegmentedButton(header, values=["Live monitor", "Analytics", "History"],
                                          command=self._switch_page)
        self.nav.set("Live monitor")
        self.nav.pack(side="left", padx=22)
        self.theme_menu = ctk.CTkOptionMenu(header, values=["Dark", "Light"], width=88,
                                            command=self._theme_changed)
        self.theme_menu.set(ctk.get_appearance_mode())
        self.theme_menu.pack(side="right")
        self.global_stop = ctk.CTkButton(header, text="Stop camera", width=105, fg_color="#35465C",
                                         command=self.stop, state="disabled")
        self.global_stop.pack(side="right", padx=(9, 12))
        self.camera_indicator = self._label(header, "Camera idle", 11, MUTED)
        self.camera_indicator.pack(side="right")

        if self.demo_mode:
            ctk.CTkLabel(self, text="DEMO — synthetic history · temporary local data",
                         text_color=TEXT, fg_color=PANEL, corner_radius=8,
                         font=ctk.CTkFont(size=13, weight="bold")).pack(fill="x", padx=24, pady=(0, 8))
        self.page_host = ctk.CTkFrame(self, fg_color="transparent")
        self.page_host.pack(fill="both", expand=True, padx=24, pady=(0, 12))
        self.live_page = ctk.CTkFrame(self.page_host, fg_color="transparent")
        body = self.live_page
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(1, weight=1)
        stats = ctk.CTkFrame(body, fg_color=PANEL, corner_radius=12)
        stats.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        stats.grid_columnconfigure((0, 1, 2), weight=1)
        self.status = self._metric(stats, 0, "DETECTION STATUS", "Camera stopped")
        self.ratio = self._metric(stats, 1, "POSTURE RATIO", "—")
        self.mode = self._metric(stats, 2, "CALIBRATION", "Default / uncalibrated")

        video = ctk.CTkFrame(body, fg_color=PANEL, corner_radius=12)
        video.grid(row=1, column=0, sticky="nsew", padx=(0, 12))
        top = ctk.CTkFrame(video, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(10, 0))
        self._label(top, "Camera preview", 16, bold=True).pack(side="left")
        self.canvas = tk.Canvas(video, bg="#080D14", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=12, pady=12)
        self.canvas.bind("<Configure>", self._resize_canvas)
        self.image_item = self.canvas.create_image(0, 0, anchor="center")
        self.placeholder = self.canvas.create_text(0, 0, text="Start camera to begin",
                                                   fill="#A3B4C9", font=("Segoe UI", 15),
                                                   anchor="center")

        sidebar = ctk.CTkScrollableFrame(body, fg_color=PANEL, corner_radius=12, width=246)
        sidebar.grid(row=1, column=1, sticky="nsew")
        self._label(sidebar, "Session controls", 18, bold=True).pack(anchor="w", padx=17, pady=(18, 12))
        self.start_button = ctk.CTkButton(sidebar, text="Start camera", height=40,
                                          fg_color="#147B60", hover_color="#10634D", command=self.start)
        self.start_button.pack(fill="x", padx=16, pady=5)
        self.stop_button = ctk.CTkButton(sidebar, text="Stop camera", height=40,
                                         fg_color="#35465C", command=self.stop, state="disabled")
        self.stop_button.pack(fill="x", padx=16, pady=5)
        self.cal_button = ctk.CTkButton(sidebar, text="Calibrate posture", height=40,
                                        command=self.calibrate, state="disabled")
        self.cal_button.pack(fill="x", padx=16, pady=(18, 5))
        self.reset_button = ctk.CTkButton(sidebar, text="Reset calibration", fg_color="#35465C",
                                          command=self.reset_calibration)
        self.reset_button.pack(fill="x", padx=16, pady=5)
        self.progress = ctk.CTkProgressBar(sidebar)
        self.progress.set(0)
        self.progress.pack(fill="x", padx=16, pady=(16, 5))
        self.threshold_text = self._label(sidebar, "", 12, MUTED, justify="left", wraplength=215)
        self.threshold_text.pack(anchor="w", padx=16, pady=5)
        self._threshold_label()
        self.audio = ctk.BooleanVar(value=self.alert_preferences.enabled)
        self.overlay = ctk.BooleanVar(value=True)
        ctk.CTkSwitch(sidebar, text="Sound alerts", variable=self.audio,
                      command=self._alerts_changed).pack(anchor="w", padx=17, pady=(16, 8))
        self._label(sidebar, "Alert cooldown", 12, MUTED).pack(anchor="w", padx=17, pady=(3, 2))
        self.cooldown_menu = ctk.CTkOptionMenu(sidebar, values=[f"{n} seconds" for n in COOLDOWNS],
                                               command=self._alerts_changed)
        self.cooldown_menu.set(f"{self.alert_preferences.cooldown_seconds} seconds")
        self.cooldown_menu.pack(fill="x", padx=16, pady=(0, 5))
        self.alert_note = self._label(sidebar, "Changes are saved locally", 11, MUTED)
        self.alert_note.pack(anchor="w", padx=17, pady=(0, 3))
        ctk.CTkSwitch(sidebar, text="Pose landmarks", variable=self.overlay).pack(anchor="w", padx=17, pady=8)
        self.tip = self._label(sidebar,
            "Face the camera with both ears and shoulders visible. Calibrate while sitting comfortably upright.",
            12, MUTED, justify="left", wraplength=210)
        self.tip.pack(anchor="w", padx=16, pady=(14, 10))

        self._label(sidebar, "ML detector", 16, bold=True).pack(anchor="w", padx=16, pady=(12, 4))
        self.ml_enabled = ctk.BooleanVar(value=False)
        self.ml_switch = ctk.CTkSwitch(sidebar, text="Use trained model",
                                       variable=self.ml_enabled, command=self._model_toggle)
        self.ml_switch.pack(anchor="w", padx=16, pady=6)
        self.reload_model = ctk.CTkButton(sidebar, text="Load local model", fg_color="#35465C",
                                          command=self._load_model)
        self.reload_model.pack(fill="x", padx=16, pady=4)
        self.model_note = self._label(sidebar, "No model loaded", 12, MUTED, justify="left", wraplength=210)
        self.model_note.pack(anchor="w", padx=16, pady=4)
        self.source_note = self._label(sidebar, "Source: rule-based", 12, MUTED, justify="left", wraplength=210)
        self.source_note.pack(anchor="w", padx=16, pady=4)

        self._label(sidebar, "Training data", 16, bold=True).pack(anchor="w", padx=16, pady=(18, 4))
        self._label(sidebar, "Sit in the chosen position first, then record. 30 valid samples per label.",
                    12, MUTED, justify="left", wraplength=210).pack(anchor="w", padx=16, pady=4)
        self.record_good = ctk.CTkButton(sidebar, text="Record upright", fg_color="#147B60",
                                         command=lambda: self._record("upright"), state="disabled")
        self.record_good.pack(fill="x", padx=16, pady=4)
        self.record_slouch = ctk.CTkButton(sidebar, text="Record slouch", fg_color="#784555",
                                           command=lambda: self._record("slouch"), state="disabled")
        self.record_slouch.pack(fill="x", padx=16, pady=4)
        self.record_stop = ctk.CTkButton(sidebar, text="Stop recording", fg_color="#35465C",
                                         command=self._stop_recording, state="disabled")
        self.record_stop.pack(fill="x", padx=16, pady=4)
        self.record_note = self._label(sidebar, "Start a camera session.", 12, MUTED,
                                        justify="left", wraplength=210)
        self.record_note.pack(anchor="w", padx=16, pady=(4, 16))

        live = ctk.CTkFrame(body, fg_color=PANEL, corner_radius=12)
        live.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        live.grid_columnconfigure((0, 1, 2, 3, 4), weight=1)
        self.session_time = self._metric(live, 0, "SESSION TIME", "00:00:00")
        self.upright_time = self._metric(live, 1, "UPRIGHT", "00:00:00")
        self.slouch_time = self._metric(live, 2, "SLOUCH", "00:00:00")
        self.session_score = self._metric(live, 3, "POSTURE SCORE", "—")
        self.session_coverage = self._metric(live, 4, "COVERAGE", "—")
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=25, pady=(0, 12))
        self._label(footer, "Local processing • No recorded video • Not a medical assessment", 11, MUTED).pack(side="left")
        self.history_note = self._label(footer, "History: ready", 11, MUTED)
        self.history_note.pack(side="right")

    def _metric(self, parent, col, title, value):
        cell = ctk.CTkFrame(parent, fg_color="transparent")
        cell.grid(row=0, column=col, sticky="ew", padx=16, pady=12)
        self._label(cell, title, 11, MUTED).pack(anchor="w")
        label = self._label(cell, value, 18, bold=True)
        label.pack(anchor="w", pady=(3, 0))
        return label

    def _resize_canvas(self, event):
        self.canvas.coords(self.image_item, event.width / 2, event.height / 2)
        self.canvas.coords(self.placeholder, event.width / 2, event.height / 2)

    def _threshold_label(self):
        t = self.engine.thresholds
        self.threshold_text.configure(text=f"Slouch below {t.enter:.1%}\nRecover at {t.exit:.1%}")

    def start(self):
        if self.running:
            return
        try:
            self.cap = cv2.VideoCapture(0)
            if not self.cap.isOpened():
                raise RuntimeError("Camera could not be opened.")
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            self.tracker = PoseTracker()
        except Exception:
            LOG.exception("Camera initialization failed")
            self.stop("Camera unavailable")
            self.tip.configure(text="Check Windows camera privacy settings, close other camera apps, then try again.")
            return
        self.running = True
        self.camera_indicator.configure(text="Camera live", text_color=GREEN)
        self.global_stop.configure(state="normal")
        self._analytics_start(time.monotonic())
        self.recorder.new_session()
        self._record_status()
        self.failures = 0
        self.hybrid.reset()
        self.gate = AlertGate(self.alert_preferences.cooldown_seconds)
        self.start_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.cal_button.configure(state="normal")
        self.status.configure(text="Initializing…", text_color=MUTED)
        self.tip.configure(text="Face the camera with both ears and shoulders visible. Calibrate while sitting comfortably upright.")
        self._tick()

    def stop(self, message="Camera stopped"):
        self.running = False
        self.camera_indicator.configure(text="Camera idle", text_color=MUTED)
        self.global_stop.configure(state="disabled")
        self._analytics_finish(time.monotonic(), message)
        self.recorder.stop()
        self._record_status()
        self.source_note.configure(text="Source: idle")
        if self.job is not None:
            self.after_cancel(self.job)
            self.job = None
        if self.cap is not None:
            self.cap.release()
            self.cap = None
        if self.tracker is not None:
            try:
                self.tracker.close()
            except Exception:
                LOG.exception("Pose model cleanup failed")
            self.tracker = None
        self.calibration = None
        self.hybrid.reset()
        self.start_button.configure(state="normal")
        self.stop_button.configure(state="disabled")
        self.cal_button.configure(state="disabled", text="Calibrate posture")
        self.status.configure(text=message, text_color=MUTED)
        self.ratio.configure(text="—")
        self.progress.set(0)
        self.mode.configure(text="Personalized" if self.calibrated else "Default / uncalibrated")
        self.canvas.itemconfigure(self.image_item, image="")
        self.photo = None
        self.canvas.itemconfigure(self.placeholder, state="normal", text="Start camera to begin")

    def calibrate(self):
        if not self.running:
            return
        self.recorder.stop()
        now = time.monotonic()
        self.calibration = Calibration(now)
        self._analytics_observe(now, excluded="calibration")
        self._record_status()
        self.hybrid.reset()
        self.progress.set(0)
        self.cal_button.configure(state="disabled", text="Calibrating…")
        self.mode.configure(text="Collecting baseline")
        self.tip.configure(text="Sit comfortably upright and still for five seconds. Both ears and shoulders must stay visible.")

    def reset_calibration(self):
        self.calibration = None
        self.engine.thresholds = Thresholds()
        self.hybrid.reset()
        self.calibrated = False
        self.progress.set(0)
        self.mode.configure(text="Default / uncalibrated")
        self.cal_button.configure(state="normal" if self.running else "disabled", text="Calibrate posture")
        self._threshold_label()
        self._record_status()
        self.tip.configure(text="Default threshold restored. Recalibrate for your camera position.")

    def _complete_calibration(self, text):
        self.calibration = None
        self.cal_button.configure(state="normal", text="Calibrate posture")
        self.mode.configure(text="Personalized" if self.calibrated else "Default / uncalibrated")
        self.hybrid.reset()
        self._record_status()
        self.tip.configure(text=text)

    def _tick(self):
        self.job = None
        if not self.running:
            return
        try:
            ret, frame = self.cap.read()
            if not ret:
                self.failures += 1
                self._analytics_observe(time.monotonic(),
                    excluded="calibration" if self.calibration is not None else
                    "training" if self.recorder.label is not None else None)
                self.hybrid.reset()
                self.ratio.configure(text="—")
                self.status.configure(text="Waiting for camera", text_color=AMBER)
                self.canvas.itemconfigure(self.image_item, image="")
                self.photo = None
                self.canvas.itemconfigure(self.placeholder, state="normal", text="Waiting for camera")
                if self.calibration is not None:
                    self.calibration.add(None, time.monotonic())
                    self.progress.set(0)
                if self.failures >= 10:
                    self.stop("Camera disconnected")
                    return
            else:
                self.failures = 0
                rgb, metrics, features = self.tracker.process(frame, self.overlay.get())
                now = time.monotonic()
                value = metrics.ratio if metrics is not None else None
                self.ratio.configure(text=f"{value:.1%}" if value is not None else "—")
                if self.calibration is not None:
                    self._analytics_observe(now, excluded="calibration")
                    self._calibration_frame(value, now)
                else:
                    was_recording = self.recorder.label is not None
                    if was_recording:
                        try:
                            self.recorder.observe(features, now)
                            self._record_status(waiting=features is None)
                        except (ValueError, OSError) as exc:
                            self.recorder.stop()
                            self._record_status()
                            self.record_note.configure(text=f"Recording stopped: {exc}")
                            LOG.warning("Dataset recording failed", exc_info=True)
                    decision = self.hybrid.update(value, features, now, self.ml_enabled.get())
                    state = decision.state
                    probability = decision.probability_upright
                    self.source_note.configure(text=f"Source: {decision.source}" +
                        (f" | upright score {probability:.0%}" if probability is not None else ""))
                    if self.ml_enabled.get() and self.hybrid.predictor is None:
                        self.model_note.configure(text="Model unavailable; using rule detector.")
                    colors = {State.GOOD: GREEN, State.SLOUCH: RED, State.UNKNOWN: AMBER, State.CHECKING: MUTED}
                    self.status.configure(text=state.value, text_color=colors[state])
                    alert = self.gate.should_alert(state, now, self.audio.get() and not was_recording)
                    self._analytics_observe(now, state, decision.source,
                        excluded="training" if was_recording else None, alert=alert)
                    if alert:
                        self._sound()
                if self.active_page == "Live monitor":
                    self._draw(rgb)
        except Exception:
            LOG.exception("Frame processing failed")
            self.stop("Processing error")
            self.tip.configure(text="See the terminal for the error. Restart the camera after resolving it.")
            return
        if self.running:
            self.job = self.after(20, self._tick)

    def _store(self):
        if self.history_store is None:
            self.history_store = HistoryStore()
        return self.history_store

    def _analytics_start(self, now):
        self.session_tracker = None
        self.last_analytics_ui = 0.0
        try:
            self.session_tracker = SessionTracker(self._store(), now)
            self._show_analytics(self.session_tracker.snapshot())
            self.history_note.configure(text="History: recording", text_color=GREEN)
        except (OSError, sqlite3.Error, ValueError):
            self._history_error()

    def _analytics_observe(self, now, state=None, source=None, *, excluded=None, alert=False):
        tracker = self.session_tracker
        if tracker is None:
            return
        try:
            tracker.observe(now, state, source, excluded=excluded, alert=alert)
            if now - self.last_analytics_ui >= .25:
                self._show_analytics(tracker.snapshot())
                self.last_analytics_ui = now
        except (OSError, sqlite3.Error, ValueError):
            self._history_error()

    def _analytics_finish(self, now, message):
        tracker = self.session_tracker
        if tracker is None:
            return
        try:
            reason = {"Camera stopped": "stopped", "Window closed": "closed",
                      "Camera disconnected": "camera_disconnected",
                      "Processing error": "processing_error"}.get(message, "stopped")
            tracker.finish(now, reason)
            self._show_analytics(tracker.snapshot())
            self.history_note.configure(text="History: session saved", text_color=GREEN)
        except (OSError, sqlite3.Error, ValueError):
            self._history_error()
        finally:
            self.session_tracker = None

    def _show_analytics(self, row):
        self.session_time.configure(text=time_label(row["elapsed_ms"]))
        self.upright_time.configure(text=time_label(row["upright_ms"]))
        self.slouch_time.configure(text=time_label(row["slouch_ms"]))
        self.session_score.configure(text=percent_label(row["score_pct"]))
        self.session_coverage.configure(text=percent_label(row["coverage_pct"]))

    def _history_error(self):
        LOG.exception("Session history unavailable; live detection continues")
        self.session_tracker = None
        self.history_store = None
        for metric in (self.session_time, self.upright_time, self.slouch_time,
                       self.session_score, self.session_coverage):
            metric.configure(text="—")
        self.history_note.configure(text="History: not saved", text_color=AMBER)

    def _switch_page(self, page):
        if page not in ("Live monitor", "Analytics", "History"):
            return
        try:
            if page == "Analytics":
                if self.dashboard_page is None:
                    self.dashboard_page = DashboardPage(self.page_host, self._store())
                self.dashboard_page.refresh()
                target = self.dashboard_page
            elif page == "History":
                if self.history_page is None:
                    self.history_page = HistoryPanel(self.page_host, self._store())
                self.history_page.refresh()
                target = self.history_page
            else:
                target = self.live_page
            for item in (self.live_page, self.dashboard_page, self.history_page):
                if item is not None:
                    item.pack_forget()
            target.pack(fill="both", expand=True)
            self.active_page = page
            self.nav.set(page)
        except (OSError, sqlite3.Error, ValueError):
            LOG.exception("Could not open requested page")
            self.history_note.configure(text="History: unavailable", text_color=AMBER)
            self.nav.set(self.active_page)

    def _theme_changed(self, mode):
        ctk.set_appearance_mode(mode)
        try:
            save_theme(mode)
        except OSError:
            LOG.warning("Theme could not be saved", exc_info=True)
        if self.dashboard_page is not None:
            self.dashboard_page.refresh_theme()
        if self.history_page is not None:
            self.history_page.refresh_theme()

    def _alerts_changed(self, _value=None):
        self.alert_preferences = AlertPreferences(
            bool(self.audio.get()), int(self.cooldown_menu.get().split()[0]))
        self.gate.cooldown = self.alert_preferences.cooldown_seconds
        try:
            save_alert_preferences(self.alert_preferences)
            self.alert_note.configure(text="Preferences saved locally", text_color=MUTED)
        except OSError:
            LOG.warning("Could not save alert preferences", exc_info=True)
            self.alert_note.configure(text="Applied; could not save", text_color=AMBER)

    def _model_toggle(self):
        self.hybrid.reset()
        if self.ml_enabled.get() and self.hybrid.predictor is None:
            self._load_model()
        if not self.ml_enabled.get():
            self.source_note.configure(text="Source: rule-based")

    def _load_model(self):
        try:
            self.hybrid.predictor = Predictor.load()
            self.hybrid.reset()
            self.model_note.configure(text=f"Loaded: {self.hybrid.predictor.name.replace('_', ' ')}")
        except Exception as exc:
            self.hybrid.predictor = None
            self.hybrid.reset()
            self.model_note.configure(text="No compatible local model. Train with python train_model.py.")
            LOG.warning("Could not load local model: %s", exc)

    def _record(self, label):
        if not self.running or self.calibration is not None:
            return
        self.recorder.start(label)
        if self.recorder.label is not None:
            self._analytics_observe(time.monotonic(), excluded="training")
        self._record_status()

    def _stop_recording(self):
        self.recorder.stop()
        self._record_status()

    def _record_status(self, waiting=False):
        label = self.recorder.label
        available = self.running and self.calibration is None and label is None
        for key, button in (("upright", self.record_good), ("slouch", self.record_slouch)):
            button.configure(state="normal" if available and self.recorder.counts[key] < self.recorder.target else "disabled")
        self.record_stop.configure(state="normal" if label else "disabled")
        counts = f"Upright {self.recorder.counts['upright']}/{self.recorder.target} | Slouch {self.recorder.counts['slouch']}/{self.recorder.target}"
        if label:
            message = f"Recording {label}. " + ("Waiting for visible landmarks." if waiting else "Sound paused.")
        elif all(self.recorder.counts[k] >= self.recorder.target for k in ("upright", "slouch")):
            message = "Session complete. Stop/start camera for a new session."
        elif self.running:
            message = "Choose a label when ready."
        else:
            message = "Camera stopped. Samples saved locally."
        self.record_note.configure(text=f"{counts}\n{message}")

    def _calibration_frame(self, value, now):
        cal = self.calibration
        cal.add(value, now)
        self.progress.set(cal.progress(now))
        self.status.configure(text="Hold upright" if value is not None else "Reposition for calibration", text_color=AMBER)
        try:
            thresholds = cal.finish(now)
        except ValueError as exc:
            self.progress.set(0)
            self._complete_calibration(str(exc))
            return
        if thresholds is not None:
            self.engine.thresholds = thresholds
            self.calibrated = True
            self._threshold_label()
            self.progress.set(1)
            self._complete_calibration("Calibration saved for this app session. Recalibrate if you move the camera.")

    def _sound(self):
        try:
            if winsound is not None:
                winsound.PlaySound("SystemExclamation", winsound.SND_ALIAS | winsound.SND_ASYNC)
            else:
                self.bell()
        except (RuntimeError, tk.TclError):
            LOG.warning("Audio alert could not play", exc_info=True)

    def _draw(self, rgb):
        w, h = max(self.canvas.winfo_width(), 1), max(self.canvas.winfo_height(), 1)
        image = Image.fromarray(rgb)
        image.thumbnail((w, h), Image.Resampling.BILINEAR)
        self.photo = ImageTk.PhotoImage(image)
        self.canvas.itemconfigure(self.placeholder, state="hidden")
        self.canvas.itemconfigure(self.image_item, image=self.photo)
        self.canvas.coords(self.image_item, w / 2, h / 2)

    def _close(self):
        self.stop("Window closed")
        self.destroy()
