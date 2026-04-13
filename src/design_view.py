"""Design view - single cam editor frame."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable

import numpy as np

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.gridspec import GridSpec
from matplotlib.animation import FuncAnimation

from src.paths import (
    SinusoidPath,
    CardioidPath,
    CycloidalPath,
    PolynomialPath,
    DrawnPath,
)
from src.cam_profile import compute_profile
from src.animation import create_animation_frame_data
from src.cam_spec import CamSpec


class DesignView(ttk.Frame):
    """Frame for designing a single cam. Callbacks: on_save(spec), on_cancel()."""

    def __init__(
        self,
        parent: tk.Misc,
        on_save: Callable[[CamSpec], None],
        on_cancel: Callable[[], None],
        edit_spec: CamSpec | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self.on_save = on_save
        self.on_cancel = on_cancel
        self._edit_spec = edit_spec
        self._edit_index: int | None = None

        self._anim: FuncAnimation | None = None
        self._anim_running = False
        self._theta = 0.0
        self._drawn_points: list[tuple[float, float]] = []
        self._drawing = False
        self._draw_decimate_theta = 0.02  # rad, ~1.1 deg
        self._draw_decimate_s = 0.1

        self._build_ui()
        if edit_spec:
            self._load_spec(edit_spec)

    def _build_ui(self) -> None:
        main = ttk.Frame(self, padding=5)
        main.pack(fill=tk.BOTH, expand=True)

        left = ttk.Frame(main)
        left.pack(side=tk.LEFT, fill=tk.Y)

        ttk.Label(left, text="Cam Name").pack(anchor=tk.W)
        self.name_var = tk.StringVar(value="Cam 1")
        ttk.Entry(left, textvariable=self.name_var, width=14).pack(fill=tk.X, pady=(0, 8))

        ttk.Label(left, text="Path Type").pack(anchor=tk.W)
        self.path_var = tk.StringVar(value="sinusoid")
        path_combo = ttk.Combobox(
            left,
            textvariable=self.path_var,
            values=["sinusoid", "cardioid", "cycloidal", "polynomial", "drawn"],
            state="readonly",
            width=14,
        )
        path_combo.pack(fill=tk.X, pady=(0, 8))
        path_combo.bind("<<ComboboxSelected>>", self._on_path_change)

        self.params_frame = ttk.LabelFrame(left, text="Parameters")
        self.params_frame.pack(fill=tk.X, pady=4)

        ttk.Label(left, text="Base Radius").pack(anchor=tk.W)
        self.base_radius_var = tk.StringVar(value="10")
        ttk.Entry(left, textvariable=self.base_radius_var, width=12).pack(fill=tk.X, pady=(0, 8))
        self.base_radius_var.trace_add("write", lambda *a: self._update_plot())

        ttk.Label(left, text="Initial Angle (deg)").pack(anchor=tk.W)
        self.initial_angle_var = tk.StringVar(value="0")
        ttk.Entry(left, textvariable=self.initial_angle_var, width=12).pack(fill=tk.X, pady=(0, 8))
        self.initial_angle_var.trace_add("write", lambda *a: self._update_plot())

        ttk.Label(left, text="Follower Type").pack(anchor=tk.W)
        self.follower_var = tk.StringVar(value="knife_edge")
        ttk.Radiobutton(left, text="Knife-edge", variable=self.follower_var, value="knife_edge").pack(anchor=tk.W)
        ttk.Radiobutton(left, text="Roller", variable=self.follower_var, value="roller").pack(anchor=tk.W)
        self.follower_var.trace_add("write", lambda *a: self._on_follower_change())

        ttk.Label(left, text="Roller Radius").pack(anchor=tk.W)
        self.roller_radius_var = tk.StringVar(value="1")
        self.roller_entry = ttk.Entry(left, textvariable=self.roller_radius_var, width=12)
        self.roller_entry.pack(fill=tk.X, pady=(0, 8))
        self.roller_entry.config(state=tk.DISABLED)
        self.roller_radius_var.trace_add("write", lambda *a: self._update_plot())

        anim_frame = ttk.LabelFrame(left, text="Animation")
        anim_frame.pack(fill=tk.X, pady=8)
        btn_frame = ttk.Frame(anim_frame)
        btn_frame.pack(fill=tk.X)
        self.play_btn = ttk.Button(btn_frame, text="Play", command=self._toggle_animation)
        self.play_btn.pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(anim_frame, text="Reset", command=self._reset_animation).pack(fill=tk.X, pady=2)
        ttk.Label(anim_frame, text="Speed").pack(anchor=tk.W)
        self.speed_var = tk.DoubleVar(value=1.0)
        ttk.Scale(anim_frame, from_=0.2, to=5.0, variable=self.speed_var, orient=tk.HORIZONTAL).pack(fill=tk.X)

        action_frame = ttk.LabelFrame(left, text="Actions")
        action_frame.pack(fill=tk.X, pady=8)
        ttk.Button(action_frame, text="Save to Array", command=self._do_save).pack(fill=tk.X, pady=2)
        ttk.Button(action_frame, text="Cancel", command=self.on_cancel).pack(fill=tk.X)

        right = ttk.Frame(main)
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.fig = Figure(figsize=(7, 8), dpi=100)
        gs = GridSpec(2, 2, width_ratios=[2, 1], height_ratios=[1, 1], hspace=0.35, wspace=0.3)
        self.ax = self.fig.add_subplot(gs[0, 0])
        self.ax_vert = self.fig.add_subplot(gs[0, 1])
        self.ax_disp = self.fig.add_subplot(gs[1, :])
        self.canvas = FigureCanvasTkAgg(self.fig, master=right)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        self.canvas.mpl_connect("button_press_event", self._on_plot_press)
        self.canvas.mpl_connect("motion_notify_event", self._on_plot_motion)
        self.canvas.mpl_connect("button_release_event", self._on_plot_release)

        self._build_path_params()
        self._on_path_change(None)
        self._update_plot()

    def set_edit_index(self, index: int) -> None:
        self._edit_index = index

    def _load_spec(self, spec: CamSpec) -> None:
        self.name_var.set(spec.name)
        self.path_var.set(spec.path_type)
        self.base_radius_var.set(str(spec.base_radius))
        self.initial_angle_var.set(str(round(np.degrees(spec.initial_angle), 1)))
        self.follower_var.set(spec.follower_type)
        self.roller_radius_var.set(str(spec.roller_radius))
        if spec.follower_type == "roller":
            self.roller_entry.config(state=tk.NORMAL)
        self._build_path_params()
        params = spec.path_params
        if spec.path_type == "sinusoid":
            self._params["amplitude"].set(str(params.get("amplitude", 5)))
            self._params["offset"].set(str(params.get("offset", 0)))
            self._params["cycles"].set(str(params.get("cycles", 1)))
        elif spec.path_type == "cardioid":
            self._params["scale"].set(str(params.get("scale", 5)))
        elif spec.path_type == "cycloidal":
            self._params["rise_height"].set(str(params.get("rise_height", 10)))
            self._params["rise_angle"].set(str(params.get("rise_angle", 90)))
            self._params["return_angle"].set(str(params.get("return_angle", 90)))
        elif spec.path_type == "polynomial":
            coefs = params.get("coefficients", [0, 1])
            self._params["coefficients"].set(", ".join(str(c) for c in coefs))
        elif spec.path_type == "drawn":
            self._drawn_points = [tuple(p) for p in params.get("points", [(0, 0), (2*np.pi, 0)])]
            self._params["s_min"].set(str(params.get("s_min", 0)))
            self._params["s_max"].set(str(params.get("s_max", 10)))
        self._on_follower_change()
        self._update_plot()

    def _build_path_params(self) -> None:
        for w in self.params_frame.winfo_children():
            w.destroy()
        path_type = self.path_var.get()
        if path_type == "sinusoid":
            ttk.Label(self.params_frame, text="Amplitude").pack(anchor=tk.W)
            v = tk.StringVar(value="5")
            v.trace_add("write", lambda *a: self._update_plot())
            ttk.Entry(self.params_frame, textvariable=v, width=10).pack(fill=tk.X)
            self._params = {"amplitude": v}
            ttk.Label(self.params_frame, text="Offset").pack(anchor=tk.W)
            v2 = tk.StringVar(value="0")
            v2.trace_add("write", lambda *a: self._update_plot())
            ttk.Entry(self.params_frame, textvariable=v2, width=10).pack(fill=tk.X)
            self._params["offset"] = v2
            ttk.Label(self.params_frame, text="Cycles").pack(anchor=tk.W)
            v3 = tk.StringVar(value="1")
            v3.trace_add("write", lambda *a: self._update_plot())
            ttk.Entry(self.params_frame, textvariable=v3, width=10).pack(fill=tk.X)
            self._params["cycles"] = v3
        elif path_type == "cardioid":
            ttk.Label(self.params_frame, text="Scale").pack(anchor=tk.W)
            v = tk.StringVar(value="5")
            v.trace_add("write", lambda *a: self._update_plot())
            ttk.Entry(self.params_frame, textvariable=v, width=10).pack(fill=tk.X)
            self._params = {"scale": v}
        elif path_type == "cycloidal":
            ttk.Label(self.params_frame, text="Rise Height").pack(anchor=tk.W)
            v = tk.StringVar(value="10")
            v.trace_add("write", lambda *a: self._update_plot())
            ttk.Entry(self.params_frame, textvariable=v, width=10).pack(fill=tk.X)
            self._params = {"rise_height": v}
            ttk.Label(self.params_frame, text="Rise Angle (deg)").pack(anchor=tk.W)
            v2 = tk.StringVar(value="90")
            v2.trace_add("write", lambda *a: self._update_plot())
            ttk.Entry(self.params_frame, textvariable=v2, width=10).pack(fill=tk.X)
            self._params["rise_angle"] = v2
            ttk.Label(self.params_frame, text="Return Angle (deg)").pack(anchor=tk.W)
            v3 = tk.StringVar(value="90")
            v3.trace_add("write", lambda *a: self._update_plot())
            ttk.Entry(self.params_frame, textvariable=v3, width=10).pack(fill=tk.X)
            self._params["return_angle"] = v3
        elif path_type == "polynomial":
            ttk.Label(self.params_frame, text="Coeffs (a0,a1,a2,...)").pack(anchor=tk.W)
            v = tk.StringVar(value="0, 1")
            v.trace_add("write", lambda *a: self._update_plot())
            ttk.Entry(self.params_frame, textvariable=v, width=16).pack(fill=tk.X)
            self._params = {"coefficients": v}
        elif path_type == "drawn":
            ttk.Label(self.params_frame, text="Traveller min (s)").pack(anchor=tk.W)
            v_min = tk.StringVar(value="0")
            v_min.trace_add("write", lambda *a: self._update_plot())
            ttk.Entry(self.params_frame, textvariable=v_min, width=10).pack(fill=tk.X)
            self._params = {"s_min": v_min}
            ttk.Label(self.params_frame, text="Traveller max (s)").pack(anchor=tk.W)
            v_max = tk.StringVar(value="10")
            v_max.trace_add("write", lambda *a: self._update_plot())
            ttk.Entry(self.params_frame, textvariable=v_max, width=10).pack(fill=tk.X)
            self._params["s_max"] = v_max
            ttk.Label(self.params_frame, text="Drag on plot to draw profile.", wraplength=180).pack(anchor=tk.W, pady=(4, 0))
            ttk.Button(self.params_frame, text="Clear drawn path", command=self._clear_drawn).pack(fill=tk.X, pady=4)
        else:
            ttk.Label(self.params_frame, text="Expression (use theta)").pack(anchor=tk.W)
            v = tk.StringVar(value="5*(1+cos(theta))")
            v.trace_add("write", lambda *a: self._update_plot())
            ttk.Entry(self.params_frame, textvariable=v, width=16).pack(fill=tk.X)
            self._params = {"expr": v}

    def _on_path_change(self, event: Any = None) -> None:
        self._build_path_params()
        self._update_plot()

    def _clear_drawn(self) -> None:
        self._drawn_points.clear()
        self._update_plot()

    def _on_plot_press(self, event: Any) -> None:
        if self.path_var.get() != "drawn" or event.inaxes != self.ax_disp:
            return
        if event.xdata is None or event.ydata is None:
            return
        self._drawing = True
        s_min, s_max = self._get_drawn_s_limits()
        theta_rad = np.radians(np.clip(event.xdata, 0, 360))
        s_val = float(np.clip(event.ydata, s_min, s_max))
        self._drawn_points.append((theta_rad, s_val))
        self._update_plot()

    def _on_plot_motion(self, event: Any) -> None:
        if not self._drawing or self.path_var.get() != "drawn" or event.inaxes != self.ax_disp:
            return
        if event.xdata is None or event.ydata is None:
            return
        s_min, s_max = self._get_drawn_s_limits()
        theta_rad = np.radians(np.clip(event.xdata, 0, 360))
        s_val = float(np.clip(event.ydata, s_min, s_max))
        if not self._drawn_points:
            self._drawn_points.append((theta_rad, s_val))
        else:
            last_theta, last_s = self._drawn_points[-1]
            if abs(theta_rad - last_theta) > self._draw_decimate_theta or abs(s_val - last_s) > self._draw_decimate_s:
                self._drawn_points.append((theta_rad, s_val))
        self._update_plot()

    def _on_plot_release(self, event: Any) -> None:
        self._drawing = False

    def _on_follower_change(self) -> None:
        if self.follower_var.get() == "roller":
            self.roller_entry.config(state=tk.NORMAL)
        else:
            self.roller_entry.config(state=tk.DISABLED)
        self._update_plot()

    def _get_path(self):
        path_type = self.path_var.get()
        try:
            if path_type == "sinusoid":
                return SinusoidPath(
                    amplitude=float(self._params["amplitude"].get()),
                    offset=float(self._params["offset"].get()),
                    cycles=int(self._params["cycles"].get()),
                )
            elif path_type == "cardioid":
                return CardioidPath(scale=float(self._params["scale"].get()))
            elif path_type == "cycloidal":
                return CycloidalPath(
                    rise_height=float(self._params["rise_height"].get()),
                    rise_angle=np.radians(float(self._params["rise_angle"].get())),
                    return_angle=np.radians(float(self._params["return_angle"].get())),
                )
            elif path_type == "polynomial":
                coef_str = self._params["coefficients"].get()
                coefs = tuple(float(x.strip()) for x in coef_str.split(",") if x.strip())
                return PolynomialPath(coefficients=coefs or (0, 1))
            elif path_type == "drawn":
                if len(self._drawn_points) < 2:
                    return None
                return DrawnPath(self._drawn_points.copy())
        except (ValueError, KeyError, ImportError):
            return None
        except (ValueError, KeyError, ImportError):
            return None

    def _get_path_params(self) -> dict:
        path_type = self.path_var.get()
        if path_type == "sinusoid":
            return {
                "amplitude": float(self._params["amplitude"].get()),
                "offset": float(self._params["offset"].get()),
                "cycles": int(self._params["cycles"].get()),
            }
        elif path_type == "cardioid":
            return {"scale": float(self._params["scale"].get())}
        elif path_type == "cycloidal":
            return {
                "rise_height": float(self._params["rise_height"].get()),
                "rise_angle": float(self._params["rise_angle"].get()),
                "return_angle": float(self._params["return_angle"].get()),
            }
        elif path_type == "polynomial":
            coef_str = self._params["coefficients"].get()
            coefs = [float(x.strip()) for x in coef_str.split(",") if x.strip()]
            return {"coefficients": coefs or [0, 1]}
        elif path_type == "drawn":
            out = {"points": [[p[0], p[1]] for p in self._drawn_points]}
            if "s_min" in self._params and "s_max" in self._params:
                try:
                    out["s_min"] = float(self._params["s_min"].get())
                    out["s_max"] = float(self._params["s_max"].get())
                except ValueError:
                    pass
            return out
        return {}

    def _do_save(self) -> None:
        path = self._get_path()
        if path is None:
            from tkinter import messagebox
            messagebox.showwarning("Save", "Invalid cam design (e.g. drawn path needs 2+ points).")
            return
        spec = CamSpec(
            name=self.name_var.get().strip() or "Cam",
            path_type=self.path_var.get(),
            path_params=self._get_path_params(),
            base_radius=float(self.base_radius_var.get()),
            follower_type=self.follower_var.get(),
            roller_radius=float(self.roller_radius_var.get()),
            initial_angle=np.radians(float(self.initial_angle_var.get() or 0)),
        )
        self.on_save(spec)

    def _get_base_radius(self) -> float:
        try:
            return float(self.base_radius_var.get())
        except ValueError:
            return 10.0

    def _get_roller_radius(self) -> float:
        try:
            return float(self.roller_radius_var.get())
        except ValueError:
            return 1.0

    def _get_initial_angle(self) -> float:
        try:
            return np.radians(float(self.initial_angle_var.get() or 0))
        except ValueError:
            return 0.0

    def _get_drawn_s_limits(self) -> tuple[float, float]:
        """Return (s_min, s_max) for drawn path vertical limits."""
        if self.path_var.get() != "drawn" or "s_min" not in self._params:
            return (0.0, 10.0)
        try:
            s_min = float(self._params["s_min"].get())
            s_max = float(self._params["s_max"].get())
            if s_max <= s_min:
                s_max = s_min + 1.0
            return (s_min, s_max)
        except ValueError:
            return (0.0, 10.0)

    def _update_plot(self) -> None:
        path = self._get_path()
        base_radius = self._get_base_radius()

        if self.path_var.get() == "drawn" and len(self._drawn_points) < 2:
            self._path = None
            self._base_radius = base_radius
            self._disp_ylim = self._get_drawn_s_limits()
            self._cam_lim = (-base_radius * 2, base_radius * 2)
            self._x_profile = base_radius * np.cos(np.linspace(0, 2 * np.pi, 100))
            self._y_profile = base_radius * np.sin(np.linspace(0, 2 * np.pi, 100))
            self._redraw()
            return

        if path is None:
            return
        try:
            follower = self.follower_var.get()
            roller_r = self._get_roller_radius() if follower == "roller" else 0.0
            x, y = compute_profile(path, base_radius, follower_type=follower, roller_radius=roller_r)
        except Exception:
            return
        self._x_profile = x
        self._y_profile = y
        self._path = path
        self._base_radius = base_radius
        max_r = np.max(np.sqrt(x**2 + y**2)) * 1.1
        self._cam_lim = (-max_r, max_r)
        if self.path_var.get() == "drawn":
            self._disp_ylim = self._get_drawn_s_limits()
        else:
            theta_plot = np.linspace(0, 2 * np.pi, 360)
            s_plot = path.displacement(theta_plot)
            s_min, s_max = np.min(s_plot), np.max(s_plot)
            s_margin = max((s_max - s_min) * 0.1, 0.1) if s_max != s_min else 0.5
            self._disp_ylim = (s_min - s_margin, s_max + s_margin)
        self._redraw()

    def _redraw(self) -> None:
        self.ax.clear()
        self.ax_vert.clear()
        self.ax_disp.clear()
        if not hasattr(self, "_x_profile"):
            self.canvas.draw()
            return
        x, y = self._x_profile, self._y_profile
        base_radius = self._base_radius
        path = self._path

        theta_c = np.linspace(0, 2 * np.pi, 100)
        self.ax.plot(base_radius * np.cos(theta_c), base_radius * np.sin(theta_c), "k--", alpha=0.5)
        self.ax.plot(x, y, "b-", linewidth=2)
        self.ax.fill(x, y, alpha=0.2)
        self.ax.set_aspect("equal")
        self.ax.axhline(0, color="gray", linestyle=":", alpha=0.5)
        self.ax.axvline(0, color="gray", linestyle=":", alpha=0.5)
        self.ax.set_xlabel("x")
        self.ax.set_ylabel("y")
        self.ax.set_title("Cam Profile")
        if hasattr(self, "_cam_lim"):
            self.ax.set_xlim(self._cam_lim)
            self.ax.set_ylim(self._cam_lim)
        self.ax.grid(True, alpha=0.3)

        if path is not None:
            if hasattr(self, "_disp_ylim"):
                self.ax_vert.set_ylim(self._disp_ylim)
            self.ax_vert.set_xlim(-0.5, 0.5)
            self.ax_vert.set_ylabel("s(θ)")
            self.ax_vert.set_title("Follower s(θ)")
            self.ax_vert.set_xticks([])
            self.ax_vert.axvline(0, color="gray", linestyle="-", alpha=0.3, linewidth=4)
            if hasattr(self, "_theta"):
                eff_theta = self._theta + self._get_initial_angle()
                s_current = path.displacement(np.array([eff_theta]))[0]
                self.ax_vert.plot(0, s_current, "ro", markersize=12)

        if path is not None:
            theta_plot = np.linspace(0, 2 * np.pi, 360)
            s_plot = path.displacement(theta_plot)
            self.ax_disp.plot(np.degrees(theta_plot), s_plot, "b-", linewidth=2)
        if self.path_var.get() == "drawn" and self._drawn_points:
            td = np.degrees([p[0] for p in self._drawn_points])
            sd = [p[1] for p in self._drawn_points]
            self.ax_disp.plot(td, sd, "go", markersize=6)
            if len(self._drawn_points) < 2:
                self.ax_disp.text(0.5, 0.5, "Add at least 2 points by dragging on the plot",
                    transform=self.ax_disp.transAxes, ha="center", va="center", fontsize=10)
        self.ax_disp.set_xlabel("Cam angle θ (degrees)")
        self.ax_disp.set_ylabel("Follower displacement s(θ)")
        self.ax_disp.set_xlim(0, 360)
        if hasattr(self, "_disp_ylim"):
            self.ax_disp.set_ylim(self._disp_ylim)
        self.ax_disp.grid(True, alpha=0.3)

        if hasattr(self, "_theta") and path is not None:
            eff_theta = self._theta + self._get_initial_angle()
            s_current = path.displacement(np.array([eff_theta]))[0]
            self.ax_disp.plot(np.degrees(self._theta), s_current, "ro", markersize=8)
            self.ax_disp.axvline(np.degrees(self._theta), color="r", linestyle=":", alpha=0.5)

        self.canvas.draw()

    def _toggle_animation(self) -> None:
        if self._anim_running:
            self._stop_animation()
        else:
            self._start_animation()

    def _start_animation(self) -> None:
        if not hasattr(self, "_path"):
            return
        self._anim_running = True
        self.play_btn.config(text="Pause")
        interval = max(8, int(50 / self.speed_var.get()))

        def animate(frame: int) -> None:
            self._theta = (frame * 0.05) % (2 * np.pi)
            eff_theta = self._theta + self._get_initial_angle()
            s_current = self._path.displacement(np.array([eff_theta]))[0]
            x_rot, y_rot, fx, fy = create_animation_frame_data(
                self._path, self._base_radius, self._x_profile, self._y_profile, self._theta,
                displacement_theta=eff_theta,
            )
            self.ax.clear()
            theta_c = np.linspace(0, 2 * np.pi, 100)
            self.ax.plot(self._base_radius * np.cos(theta_c), self._base_radius * np.sin(theta_c), "k--", alpha=0.5)
            self.ax.plot(x_rot, y_rot, "b-", linewidth=2)
            self.ax.fill(x_rot, y_rot, alpha=0.2)
            self.ax.set_aspect("equal")
            self.ax.axhline(0, color="gray", linestyle=":", alpha=0.5)
            self.ax.axvline(0, color="gray", linestyle=":", alpha=0.5)
            self.ax.set_xlabel("x")
            self.ax.set_ylabel("y")
            self.ax.set_title("Cam Profile")
            self.ax.set_xlim(self._cam_lim)
            self.ax.set_ylim(self._cam_lim)
            self.ax.grid(True, alpha=0.3)

            self.ax_vert.clear()
            self.ax_vert.set_ylim(self._disp_ylim)
            self.ax_vert.set_xlim(-0.5, 0.5)
            self.ax_vert.set_ylabel("s(θ)")
            self.ax_vert.set_title("Follower s(θ)")
            self.ax_vert.set_xticks([])
            self.ax_vert.axvline(0, color="gray", linestyle="-", alpha=0.3, linewidth=4)
            self.ax_vert.plot(0, s_current, "ro", markersize=12)

            self.ax_disp.clear()
            theta_plot = np.linspace(0, 2 * np.pi, 360)
            s_plot = self._path.displacement(theta_plot)
            self.ax_disp.plot(np.degrees(theta_plot), s_plot, "b-", linewidth=2)
            self.ax_disp.plot(np.degrees(self._theta), s_current, "ro", markersize=8)
            self.ax_disp.axvline(np.degrees(self._theta), color="r", linestyle=":", alpha=0.5)
            self.ax_disp.set_xlabel("Cam angle θ (degrees)")
            self.ax_disp.set_ylabel("Follower displacement s(θ)")
            self.ax_disp.set_xlim(0, 360)
            self.ax_disp.set_ylim(self._disp_ylim)
            self.ax_disp.grid(True, alpha=0.3)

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
