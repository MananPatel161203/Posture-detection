"""Read-only session history window with CSV export."""
from datetime import datetime
import tkinter as tk
from tkinter import ttk
import sqlite3

import customtkinter as ctk

from .session import percent_label, time_label

from .theme import BG, PANEL, TEXT, MUTED, PALETTES


def local_start(value):
    return datetime.fromisoformat(value).astimezone().strftime("%Y-%m-%d %H:%M")


class HistoryPanel(ctk.CTkFrame):
    def __init__(self, parent, store):
        super().__init__(parent, fg_color="transparent")
        self.store = store
        self.scroll_frames = []
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(14, 8))
        ctk.CTkLabel(header, text="Session history", text_color=TEXT,
                     font=ctk.CTkFont(size=24, weight="bold")).pack(side="left")
        ctk.CTkButton(header, text="Export CSVs", command=self.export, width=115,
                      fg_color="#147B60").pack(side="right", padx=(8, 0))
        ctk.CTkButton(header, text="Refresh", command=self.refresh, width=95,
                      fg_color="#35465C").pack(side="right")
        self.note = ctk.CTkLabel(self, text="", text_color=MUTED, anchor="w",
                                 justify="left", wraplength=710)
        self.note.pack(fill="x", padx=20, pady=(0, 4))
        self.tabs = ctk.CTkTabview(self, fg_color=PANEL)
        self.tabs.pack(fill="both", expand=True, padx=20, pady=(0, 12))
        self.tabs.add("Sessions")
        self.tabs.add("Daily summary")

        self.style = ttk.Style(self)
        self.style.theme_use("clam")
        self.refresh_theme()

        self.sessions = self._table(self.tabs.tab("Sessions"),
            [("Start (local view)", 145), ("Status", 125), ("Camera time", 105),
             ("Upright", 95), ("Slouch", 95), ("Unknown", 95), ("Excluded", 95),
             ("Score", 78), ("Coverage", 85), ("Alerts", 65), ("Episodes", 80)])
        self.daily = self._table(self.tabs.tab("Daily summary"),
            [("Local start date", 125), ("Sessions", 85), ("Camera time", 105),
             ("Upright", 95), ("Slouch", 95), ("Unknown", 95), ("Excluded", 95),
             ("Score", 78), ("Coverage", 85), ("Alerts", 65), ("Episodes", 80)])
        ctk.CTkLabel(self,
            text="Score = upright / classified time. Coverage = classified / non-excluded time. "
                 "Daily summary includes completed sessions only.",
            text_color=MUTED, justify="left", wraplength=710).pack(fill="x", padx=20, pady=(0, 12))
        self.refresh()

    def _table(self, parent, columns):
        frame = tk.Frame(parent, bg=PALETTES[ctk.get_appearance_mode()]["panel"])
        self.scroll_frames.append(frame)
        frame.pack(fill="both", expand=True, padx=5, pady=5)
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(0, weight=1)
        keys = [f"c{i}" for i in range(len(columns))]
        view = ttk.Treeview(frame, columns=keys, show="headings", style="PostureHistory.Treeview")
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=view.yview)
        hbar = ttk.Scrollbar(frame, orient="horizontal", command=view.xview)
        view.configure(yscrollcommand=scrollbar.set, xscrollcommand=hbar.set)
        view.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")
        hbar.grid(row=1, column=0, sticky="ew")
        for key, (name, width) in zip(keys, columns):
            view.heading(key, text=name)
            view.column(key, width=width, minwidth=width, stretch=False, anchor="center")
        return view

    def refresh_theme(self):
        p = PALETTES[ctk.get_appearance_mode()]
        self.style.configure("PostureHistory.Treeview", background=p["panel"], foreground=p["text"],
                             fieldbackground=p["panel"], rowheight=29, borderwidth=0)
        self.style.map("PostureHistory.Treeview", background=[("selected", p["highlight"])],
                       foreground=[("selected", "#FFFFFF" if ctk.get_appearance_mode() == "Light" else "#101722")])
        self.style.configure("PostureHistory.Treeview.Heading", padding=5,
                             background=p["grid"], foreground=p["text"])
        for frame in self.scroll_frames:
            frame.configure(bg=p["panel"])

    @staticmethod
    def _values(row):
        return (
            time_label(row["elapsed_ms"]), time_label(row["upright_ms"]),
            time_label(row["slouch_ms"]), time_label(row["unknown_ms"]),
            time_label(row["excluded_ms"]), percent_label(row["score_pct"]),
            percent_label(row["coverage_pct"]), row["alert_count"], row["slouch_episodes"],
        )

    def refresh(self):
        try:
            sessions, daily = self.store.recent_sessions(100), self.store.daily(30)
            for table in (self.sessions, self.daily):
                table.delete(*table.get_children())
            for row in sessions:
                status = "Complete" if row["status"] == "complete" else "Open / incomplete"
                self.sessions.insert("", "end", values=(
                    local_start(row["started_at_utc"]), status, *self._values(row)))
            for row in daily:
                self.daily.insert("", "end", values=(
                    row["local_date"], row["session_count"], *self._values(row)))
            self.note.configure(text=(
                f"Showing {len(sessions)} recent sessions and {len(daily)} days. "
                "Live sessions appear at the last saved checkpoint." if sessions else
                "No sessions saved yet. Start and stop the camera to record history."))
        except (OSError, sqlite3.Error, ValueError) as exc:
            self.note.configure(text=f"Could not read history: {exc}")

    def export(self):
        try:
            path = self.store.export()
            self.note.configure(text=f"Four CSV files exported to: {path}")
        except (OSError, sqlite3.Error, ValueError) as exc:
            self.note.configure(text=f"Export failed: {exc}")


class HistoryWindow(ctk.CTkToplevel):
    """Compatibility wrapper for anyone launching the previous history window."""
    def __init__(self, parent, store):
        super().__init__(parent)
        self.title("PostureAI | Session history")
        self.geometry("1040x610")
        self.minsize(760, 460)
        self.configure(fg_color=BG)
        self.panel = HistoryPanel(self, store)
        self.panel.pack(fill="both", expand=True)

    def refresh(self):
        self.panel.refresh()
