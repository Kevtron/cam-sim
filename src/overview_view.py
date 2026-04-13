"""Overview view - array of cams side by side."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from typing import Any, Callable

import numpy as np

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.animation import FuncAnimation

from src.cam_spec import CamSpec


class OverviewView(ttk.Frame):
    """Frame showing array of cams side by side. Callbacks: on_add(), on_edit(index), on_project_save(), on_project_load()."""

    def __init__(
        self,
        parent: tk.Misc,
        cams: list[CamSpec],
        on_add: Callable[[], None],
        on_edit: Callable[[int], None],
        on_project_save: Callable[[], None],
        on_project_load: Callable[[], None],
        on_delete: Callable[[int], None],
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._cams = cams
        self.on_add = on_add
        self.on_edit = on_edit
        self.on_project_save = on_project_save
        self.on_project_load = on_project_load
        self.on_delete = on_delete

        self._anim: FuncAnimation | None = None
        self._anim_running = False
        self._theta = 0.0
        self._cam_data: list[dict] = []  # {theta, s, path, spec} per cam

        self._build_ui()

    def set_cams(self, cams: list[CamSpec]) -> None:
        self._cams = cams
        self._rebuild_cam_data()
        self._rebuild_ui()

    def _rebuild_cam_data(self) -> None:
        self._cam_data = []
        theta_arr = np.linspace(0, 2 * np.pi, 200)
        for spec in self._cams:
            try:
                path = spec.to_path()
                s = path.displacement(theta_arr)
                self._cam_data.append({
                    "spec": spec,
                    "path": path,
                    "theta": theta_arr,
                    "s": s,
                })
            except Exception:
                self._cam_data.append({"spec": spec, "path": None, "theta": theta_arr, "s": None})

    def _build_ui(self) -> None:
        main = ttk.Frame(self, padding=5)
        main.pack(fill=tk.BOTH, expand=True)

        left = ttk.Frame(main)
        left.pack(side=tk.LEFT, fill=tk.Y)

        ttk.Label(left, text="Cam Array", font=("", 12, "bold")).pack(anchor=tk.W, pady=(0, 8))
        ttk.Button(left, text="Add Cam", command=self.on_add).pack(fill=tk.X, pady=2)
        ttk.Button(left, text="Save Project", command=self.on_project_save).pack(fill=tk.X, pady=2)
        ttk.Button(left, text="Load Project", command=self.on_project_load).pack(fill=tk.X, pady=2)

        ttk.Separator(left, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=8)

        ttk.Label(left, text="Cams").pack(anchor=tk.W)
        self.cam_list_frame = ttk.Frame(left)
        self.cam_list_frame.pack(fill=tk.BOTH, expand=True)

        anim_frame = ttk.LabelFrame(left, text="Animation")
        anim_frame.pack(fill=tk.X, pady=8)
        self.play_btn = ttk.Button(anim_frame, text="Play", command=self._toggle_animation)
        self.play_btn.pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(anim_frame, text="Reset", command=self._reset_animation).pack(fill=tk.X, pady=2)
        ttk.Label(anim_frame, text="Speed").pack(anchor=tk.W)
        self.speed_var = tk.DoubleVar(value=1.0)
        ttk.Scale(anim_frame, from_=0.2, to=5.0, variable=self.speed_var, orient=tk.HORIZONTAL).pack(fill=tk.X)

        right = ttk.Frame(main)
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.fig = Figure(figsize=(8, 6), dpi=100)
        self.canvas = FigureCanvasTkAgg(self.fig, master=right)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        self._rebuild_cam_data()
        self._rebuild_ui()

    def _rebuild_ui(self) -> None:
        for w in self.cam_list_frame.winfo_children():
            w.destroy()
        for i, spec in enumerate(self._cams):
            row = ttk.Frame(self.cam_list_frame)
            row.pack(fill=tk.X, pady=2)
            ttk.Label(row, text=spec.name, width=12).pack(side=tk.LEFT)
            ttk.Button(row, text="Edit", width=6, command=lambda idx=i: self.on_edit(idx)).pack(side=tk.LEFT, padx=2)
            ttk.Button(row, text="Del", width=4, command=lambda idx=i: self._do_delete(idx)).pack(side=tk.LEFT)
        self._redraw()

    def _do_delete(self, index: int) -> None:
        if messagebox.askyesno("Delete", f"Delete cam '{self._cams[index].name}'?"):
            self.on_delete(index)

    def _redraw(self) -> None:
        self.fig.clear()
        n = max(1, len(self._cam_data))
        axes = self.fig.subplots(1, n)

        if n == 1:
            axes = [axes]

        if not self._cam_data:
            axes[0].text(0.5, 0.5, "No cams.\nClick 'Add Cam' to design one.", transform=axes[0].transAxes, ha="center", va="center", fontsize=12)
            axes[0].set_xlim(0, 1)
            axes[0].set_ylim(0, 1)
            self.fig.tight_layout()
            self.canvas.draw()
            return

        for i, (ax, data) in enumerate(zip(axes, self._cam_data)):
            ax.clear()
            if data["path"] is None or data["s"] is None:
                ax.text(0.5, 0.5, f"{data['spec'].name}\nError loading", transform=ax.transAxes, ha="center", va="center")
                ax.set_xlim(-0.5, 0.5)
                ax.set_ylim(-1, 1)
                continue

            s_arr = data["s"]
            path = data["path"]
            s_min, s_max = np.nanmin(s_arr), np.nanmax(s_arr)
            margin = max(0.5, (s_max - s_min) * 0.1) if s_max > s_min else 1.0
            ax.set_ylim(s_min - margin, s_max + margin)
            ax.set_xlim(-0.5, 0.5)
            ax.set_ylabel(r"$s(\theta)$")
            ax.set_title(data["spec"].name, fontsize=10)
            ax.set_xticks([])
            ax.axvline(0, color="gray", linestyle="-", alpha=0.3, linewidth=4)

            if hasattr(self, "_theta"):
                eff_theta = self._theta + data["spec"].initial_angle
                s_current = path.displacement(np.array([eff_theta]))[0]
                ax.plot(0, s_current, "ro", markersize=10)

        self.fig.tight_layout()
        self.canvas.draw()

    def _toggle_animation(self) -> None:
        if self._anim_running:
            self._stop_animation()
        else:
            self._start_animation()

    def _start_animation(self) -> None:
        if not self._cam_data or all(d["path"] is None for d in self._cam_data):
            return
        self._anim_running = True
        self.play_btn.config(text="Pause")
        interval = max(8, int(50 / self.speed_var.get()))

        def animate(frame: int) -> None:
            self._theta = (frame * 0.05) % (2 * np.pi)
            n = len(self._cam_data)
            axes = self.fig.get_axes()
            if len(axes) != n:
                return
            for i, (ax, data) in enumerate(zip(axes, self._cam_data)):
                ax.clear()
                if data["path"] is None or data["s"] is None:
                    continue
                s_arr = data["s"]
                path = data["path"]
                s_min, s_max = np.nanmin(s_arr), np.nanmax(s_arr)
                margin = max(0.5, (s_max - s_min) * 0.1) if s_max > s_min else 1.0
                ax.set_ylim(s_min - margin, s_max + margin)
                ax.set_xlim(-0.5, 0.5)
                ax.set_ylabel(r"$s(\theta)$")
                ax.set_title(data["spec"].name, fontsize=10)
                ax.set_xticks([])
                ax.axvline(0, color="gray", linestyle="-", alpha=0.3, linewidth=4)
                eff_theta = self._theta + data["spec"].initial_angle
                s_current = path.displacement(np.array([eff_theta]))[0]
                ax.plot(0, s_current, "ro", markersize=10)
            self.canvas.draw()

        self._anim = FuncAnimation(self.fig, animate, interval=interval, cache_frame_data=False)
        self.canvas.draw()

    def _stop_animation(self) -> None:
        self._anim_running = False
        self.play_btn.config(text="Play")
        if self._anim is not None:
            self._anim.pause()
            self._anim = None
        self._redraw()

    def _reset_animation(self) -> None:
        self._theta = 0.0
        if self._anim_running:
            self._stop_animation()
        self._redraw()
