"""Interactive local dashboard with presets, custom dates, grouping and chart inspection."""
import sqlite3

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from .analytics import DateRange, change_points, compact_duration, load_dashboard
from .charts import build_figure
from .session import percent_label
from .reports import write_report_files
from .theme import BG, PANEL, TEXT, MUTED, PALETTES


class DashboardPage(ctk.CTkFrame):
    def __init__(self, parent, store):
        super().__init__(parent, fg_color="transparent")
        self.store = store
        self.data = None
        self.chart_canvas = None
        self.figure = None
        self.lines = []
        self.pinned = None
        self.hovered = None

        # Scroll if the available window is shorter than the analytical content.
        self.content = ctk.CTkScrollableFrame(self, fg_color="transparent", corner_radius=0)
        self.content.pack(fill="both", expand=True)
        head = ctk.CTkFrame(self.content, fg_color="transparent")
        head.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(head, text="Analytics overview", font=ctk.CTkFont(size=27, weight="bold"),
                     text_color=TEXT).pack(side="left")
        ctk.CTkButton(head, text="Save report", width=110, command=self._save_report,
                      fg_color="#147B60").pack(side="right", padx=(8, 0))
        ctk.CTkButton(head, text="Refresh", width=95, command=self.refresh).pack(side="right")

        self.report_note = ctk.CTkLabel(self.content, text="", text_color=MUTED, anchor="w",
                                        justify="left", wraplength=800)
        self.report_note.pack(fill="x", pady=(0, 8))

        filters = ctk.CTkFrame(self.content, fg_color=PANEL, corner_radius=12)
        filters.pack(fill="x", pady=(0, 12))
        top = ctk.CTkFrame(filters, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(12, 5))
        self.preset = ctk.CTkSegmentedButton(top, values=["7 days", "30 days", "90 days", "Custom"],
                                            command=self._preset_changed)
        self.preset.set("7 days")
        self.preset.pack(side="left")
        self.group = ctk.CTkOptionMenu(top, values=["Day", "Week", "Month"], width=100,
                                       command=lambda _: self.refresh())
        self.group.set("Day")
        self.group.pack(side="right")
        ctk.CTkLabel(top, text="Group by", text_color=MUTED).pack(side="right", padx=8)

        dates = ctk.CTkFrame(filters, fg_color="transparent")
        dates.pack(fill="x", padx=14, pady=(4, 12))
        ctk.CTkLabel(dates, text="From", text_color=MUTED).pack(side="left")
        self.start_text = ctk.CTkEntry(dates, width=122, placeholder_text="YYYY-MM-DD")
        self.start_text.pack(side="left", padx=(7, 12))
        ctk.CTkLabel(dates, text="To", text_color=MUTED).pack(side="left")
        self.end_text = ctk.CTkEntry(dates, width=122, placeholder_text="YYYY-MM-DD")
        self.end_text.pack(side="left", padx=(7, 12))
        ctk.CTkButton(dates, text="Apply", width=75, command=self._custom_apply).pack(side="left")
        self.range_note = ctk.CTkLabel(dates, text="", text_color=MUTED, anchor="e")
        self.range_note.pack(side="right", fill="x", expand=True, padx=(10, 0))
        self.filter_error = ctk.CTkLabel(self.content, text="", text_color=("#A52B4B", "#FB7185"),
                                         justify="left", anchor="w", wraplength=720)

        self.cards = []
        kpis = ctk.CTkFrame(self.content, fg_color="transparent")
        self.kpi_frame = kpis
        kpis.pack(fill="x", pady=(0, 12))
        kpis.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="kpi")
        names = ("POSTURE SCORE", "COVERAGE", "CAMERA TIME", "SESSIONS")
        for i, title in enumerate(names):
            card = ctk.CTkFrame(kpis, fg_color=PANEL, corner_radius=12)
            card.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0 if i == 3 else 6))
            ctk.CTkLabel(card, text=title, text_color=MUTED, font=ctk.CTkFont(size=11)).pack(anchor="w", padx=13, pady=(10, 1))
            value = ctk.CTkLabel(card, text="—", text_color=TEXT, font=ctk.CTkFont(size=26, weight="bold"))
            value.pack(anchor="w", padx=13)
            note = ctk.CTkLabel(card, text="", text_color=MUTED, font=ctk.CTkFont(size=11), wraplength=150, justify="left")
            note.pack(anchor="w", padx=13, pady=(0, 10))
            self.cards.append((value, note))

        self.chart_card = ctk.CTkFrame(self.content, fg_color=PANEL, corner_radius=12)
        self.chart_card.pack(fill="x", pady=(0, 12))
        self.chart_host = ctk.CTkFrame(self.chart_card, fg_color="transparent")
        self.chart_host.pack(fill="both", padx=12, pady=(10, 0))
        self.inspection = ctk.CTkLabel(self.chart_card, text="Hover over a date bucket. Click to pin its details.",
                                          text_color=MUTED, justify="left", anchor="w", wraplength=800)
        self.inspection.pack(fill="x", padx=14, pady=(0, 11))

        summary = ctk.CTkFrame(self.content, fg_color=PANEL, corner_radius=12)
        summary.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(summary, text="Period breakdown", text_color=TEXT,
                     font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=14, pady=(10, 2))
        self.detail = ctk.CTkLabel(summary, text="", text_color=MUTED, justify="left",
                                    anchor="w", wraplength=780)
        self.detail.pack(fill="x", padx=14, pady=(2, 12))
        self._set_dates(DateRange.recent(7))

    def _save_report(self):
        if self.data is None:
            self.report_note.configure(text="Refresh analytics before generating a report.")
            return
        try:
            path = write_report_files(self.data)
            self.report_note.configure(text=f"HTML and CSV report saved to: {path}")
        except (OSError, ValueError) as exc:
            self.report_note.configure(text=f"Report failed: {exc}")

    def _set_dates(self, period):
        for entry, day in ((self.start_text, period.start), (self.end_text, period.end)):
            entry.delete(0, "end")
            entry.insert(0, day.isoformat())

    def _preset_changed(self, value):
        if value == "Custom":
            return
        self._set_dates(DateRange.recent(int(value.split()[0])))
        self.refresh()

    def _custom_apply(self):
        self.preset.set("Custom")
        self.refresh()

    def refresh(self):
        try:
            period = DateRange.parse(self.start_text.get(), self.end_text.get())
            result = load_dashboard(self.store, period, self.group.get().lower())
        except (OSError, sqlite3.Error, ValueError) as exc:
            self.filter_error.configure(text=f"Cannot update analytics: {exc}. Showing previous results if available.")
            self.filter_error.pack(fill="x", before=self.kpi_frame, pady=(0, 5))
            return
        self.filter_error.pack_forget()
        self.data = result
        self.range_note.configure(text=f"{period.days} days · completed sessions")
        self._update_cards()
        self.refresh_theme()

    @staticmethod
    def _delta(current, before):
        delta = change_points(current, before)
        return "No prior-period comparison" if delta is None else f"{delta:+.1f} pp vs previous period"

    def _update_cards(self):
        t, before = self.data.totals, self.data.previous
        readings = (
            (percent_label(t.score_pct), self._delta(t.score_pct, before.score_pct)),
            (percent_label(t.coverage_pct), self._delta(t.coverage_pct, before.coverage_pct)),
            (compact_duration(t.elapsed_ms), f"Previous: {compact_duration(before.elapsed_ms)}"),
            (str(t.session_count), f"Previous: {before.session_count}"),
        )
        for (value, note), (text, hint) in zip(self.cards, readings):
            value.configure(text=text)
            note.configure(text=hint)
        self.detail.configure(text=(
            f"Upright {compact_duration(t.upright_ms)}   |   Slouch {compact_duration(t.slouch_ms)}   |   "
            f"Unknown {compact_duration(t.unknown_ms)}   |   Excluded {compact_duration(t.excluded_ms)}\n"
            f"Alert triggers {t.alert_count}   |   Slouch episodes {t.slouch_episodes}\n"
            f"Classified time by detector: rule {compact_duration(t.rule_ms)}, "
            f"ML {compact_duration(t.ml_ms)}, fallback {compact_duration(t.fallback_ms)}\n"
            "Score is the upright share of classified time; undefined scores are not plotted."
        ))

    def refresh_theme(self):
        if self.data is None:
            return
        if self.chart_canvas is not None:
            self.chart_canvas.get_tk_widget().destroy()
            self.figure.clear()
        mode = ctk.get_appearance_mode()
        self.figure = build_figure(self.data, mode)
        self.chart_canvas = FigureCanvasTkAgg(self.figure, master=self.chart_host)
        widget = self.chart_canvas.get_tk_widget()
        widget.configure(width=780, height=490, highlightthickness=0)
        widget.pack(fill="x", expand=True)
        color = PALETTES[mode]["highlight"]
        self.lines = [axis.axvline(0, color=color, linewidth=1, alpha=.75, visible=False)
                      for axis in self.figure.axes]
        self.pinned = self.hovered = None
        self.inspection.configure(text="Hover over a date bucket. Click to pin its details.")
        self.chart_canvas.mpl_connect("motion_notify_event", self._hover)
        self.chart_canvas.mpl_connect("button_press_event", self._click)
        self.chart_canvas.draw()

    def _index(self, event):
        if event.inaxes not in self.figure.axes or event.xdata is None:
            return None
        index = round(event.xdata)
        return index if 0 <= index < len(self.data.buckets) else None

    def _hover(self, event):
        if self.pinned is not None:
            return
        index = self._index(event)
        if index != self.hovered:
            self._inspect(index, False)

    def _click(self, event):
        if event.button != 1:
            return
        index = self._index(event)
        if index is None:
            return
        self.pinned = None if self.pinned == index else index
        self._inspect(index, self.pinned is not None)

    def _inspect(self, index, pinned):
        self.hovered = index
        for line in self.lines:
            line.set_visible(index is not None)
            if index is not None:
                line.set_xdata([index, index])
        if index is None:
            self.inspection.configure(text="Hover over a date bucket. Click to pin its details.")
        else:
            b = self.data.buckets[index]
            t = b.totals
            date_text = b.start.isoformat() if b.start == b.end else f"{b.start.isoformat()} to {b.end.isoformat()}"
            self.inspection.configure(text=(
                f"{'Pinned · ' if pinned else ''}{date_text}   |   {t.session_count} sessions   |   "
                f"Score {percent_label(t.score_pct)}   |   Coverage {percent_label(t.coverage_pct)}\n"
                f"Upright {compact_duration(t.upright_ms)}, Slouch {compact_duration(t.slouch_ms)}, "
                f"Unknown {compact_duration(t.unknown_ms)}, Excluded {compact_duration(t.excluded_ms)}"
            ))
        self.chart_canvas.draw_idle()
