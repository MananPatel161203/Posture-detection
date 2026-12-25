"""CustomTkinter UI and webcam lifecycle."""
import logging
import time
import tkinter as tk

import cv2
import customtkinter as ctk
from PIL import Image, ImageTk

from .engine import AlertGate, Calibration, PostureEngine, State, Thresholds
from .vision import PoseTracker

try:
    import winsound
except ImportError:
    winsound = None

LOG = logging.getLogger(__name__)
BG = "#101722"
PANEL = "#192433"
MUTED = "#A3B4C9"
GREEN = "#45D6A5"
RED = "#FB7185"
AMBER = "#F5C76C"

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class PostureApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("PostureAI | Live Monitor")
        self.geometry("1080x760")
        self.minsize(870, 650)
        self.configure(fg_color=BG)
        self.cap = None
        self.tracker = None
        self.job = None
        self.running = False
        self.failures = 0
        self.engine = PostureEngine()
        self.gate = AlertGate()
        self.calibration = None
        self.calibrated = False
        self.photo = None
        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._close)

    def _label(self, parent, text="", size=14, color=None, bold=False, **kwargs):
        return ctk.CTkLabel(parent, text=text, text_color=color or "#E8EEF5",
                            font=ctk.CTkFont(size=size, weight="bold" if bold else "normal"),
                            **kwargs)

    def _build_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=25, pady=(18, 12))
        self._label(header, "PostureAI", 30, bold=True).pack(side="left")
        self._label(header, "LIVE MONITOR", 12, MUTED).pack(side="right")

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=24, pady=(0, 16))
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
                                                   fill=MUTED, font=("Segoe UI", 15),
                                                   anchor="center")

        sidebar = ctk.CTkFrame(body, fg_color=PANEL, corner_radius=12, width=246)
        sidebar.grid(row=1, column=1, sticky="ns")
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
        self.audio = ctk.BooleanVar(value=True)
        self.overlay = ctk.BooleanVar(value=True)
        ctk.CTkSwitch(sidebar, text="Sound alerts", variable=self.audio).pack(anchor="w", padx=17, pady=(16, 8))
        ctk.CTkSwitch(sidebar, text="Pose landmarks", variable=self.overlay).pack(anchor="w", padx=17, pady=8)
        self.tip = self._label(sidebar,
            "Face the camera with both ears and shoulders visible. Calibrate while sitting comfortably upright.",
            12, MUTED, justify="left", wraplength=210)
        self.tip.pack(anchor="w", padx=16, pady=(14, 16))
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=25, pady=(0, 12))
        self._label(footer, "Local processing • No video recording • Not a medical assessment", 11, MUTED).pack(side="left")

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
        self.failures = 0
        self.engine.reset()
        self.gate = AlertGate()
        self.start_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.cal_button.configure(state="normal")
        self.status.configure(text="Initializing…", text_color=MUTED)
        self.tip.configure(text="Face the camera with both ears and shoulders visible. Calibrate while sitting comfortably upright.")
        self._tick()

    def stop(self, message="Camera stopped"):
        self.running = False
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
        self.engine.reset()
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
        self.calibration = Calibration(time.monotonic())
        self.engine.reset()
        self.progress.set(0)
        self.cal_button.configure(state="disabled", text="Calibrating…")
        self.mode.configure(text="Collecting baseline")
        self.tip.configure(text="Sit comfortably upright and still for five seconds. Both ears and shoulders must stay visible.")

    def reset_calibration(self):
        self.calibration = None
        self.engine.thresholds = Thresholds()
        self.engine.reset()
        self.calibrated = False
        self.progress.set(0)
        self.mode.configure(text="Default / uncalibrated")
        self.cal_button.configure(state="normal" if self.running else "disabled", text="Calibrate posture")
        self._threshold_label()
        self.tip.configure(text="Default threshold restored. Recalibrate for your camera position.")

    def _complete_calibration(self, text):
        self.calibration = None
        self.cal_button.configure(state="normal", text="Calibrate posture")
        self.mode.configure(text="Personalized" if self.calibrated else "Default / uncalibrated")
        self.engine.reset()
        self.tip.configure(text=text)

    def _tick(self):
        self.job = None
        if not self.running:
            return
        try:
            ret, frame = self.cap.read()
            if not ret:
                self.failures += 1
                self.engine.reset()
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
                rgb, metrics = self.tracker.process(frame, self.overlay.get())
                now = time.monotonic()
                value = metrics.ratio if metrics is not None else None
                self.ratio.configure(text=f"{value:.1%}" if value is not None else "—")
                if self.calibration is not None:
                    self._calibration_frame(value, now)
                else:
                    state = self.engine.update(value, now)
                    colors = {State.GOOD: GREEN, State.SLOUCH: RED, State.UNKNOWN: AMBER, State.CHECKING: MUTED}
                    self.status.configure(text=state.value, text_color=colors[state])
                    if self.gate.should_alert(state, now, self.audio.get()):
                        self._sound()
                self._draw(rgb)
        except Exception:
            LOG.exception("Frame processing failed")
            self.stop("Processing error")
            self.tip.configure(text="See the terminal for the error. Restart the camera after resolving it.")
            return
        if self.running:
            self.job = self.after(20, self._tick)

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
        self.stop()
        self.destroy()
