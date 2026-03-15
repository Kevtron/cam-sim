"""Main GUI for Cam Simulator - Overview and Design views."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from src.project import Project
from src.cam_spec import CamSpec
from src.design_view import DesignView
from src.overview_view import OverviewView


def run_app() -> None:
    """Launch the application."""
    root = tk.Tk()
    app = CamSimulatorApp(root)
    root.geometry("900x650")
    root.deiconify()
    root.state("normal")
    root.update_idletasks()
    root.lift()
    root.attributes("-topmost", True)
    root.after(500, lambda: root.attributes("-topmost", False))
    root.focus_force()
    root.mainloop()


class CamSimulatorApp:
    """Main application - manages Overview and Design views."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Cam Simulator")
        self.root.minsize(800, 600)

        self._project = Project()
        self._container = ttk.Frame(root, padding=5)
        self._container.pack(fill=tk.BOTH, expand=True)

        self._overview: OverviewView | None = None
        self._design: DesignView | None = None
        self._edit_index: int | None = None

        self._show_overview()

    def _show_overview(self) -> None:
        """Show the array overview."""
        if self._design is not None:
            self._design.destroy()
            self._design = None

        self._overview = OverviewView(
            self._container,
            cams=self._project.cams,
            on_add=self._on_add,
            on_edit=self._on_edit,
            on_project_save=self._on_project_save,
            on_project_load=self._on_project_load,
            on_delete=self._on_delete,
        )
        self._overview.pack(fill=tk.BOTH, expand=True)

    def _show_design(self, edit_index: int | None = None) -> None:
        """Show the design view. edit_index=None for new cam."""
        if self._overview is not None:
            self._overview.destroy()
            self._overview = None

        edit_spec = self._project.cams[edit_index] if edit_index is not None and 0 <= edit_index < len(self._project.cams) else None
        self._edit_index = edit_index

        self._design = DesignView(
            self._container,
            on_save=self._on_design_save,
            on_cancel=self._on_design_cancel,
            edit_spec=edit_spec,
        )
        if edit_index is not None:
            self._design.set_edit_index(edit_index)
        self._design.pack(fill=tk.BOTH, expand=True)

    def _on_add(self) -> None:
        self._show_design(edit_index=None)

    def _on_edit(self, index: int) -> None:
        self._show_design(edit_index=index)

    def _on_design_save(self, spec: CamSpec) -> None:
        if self._edit_index is not None:
            self._project.cams[self._edit_index] = spec
        else:
            self._project.cams.append(spec)
        self._edit_index = None
        self._show_overview()

    def _on_design_cancel(self) -> None:
        self._edit_index = None
        self._show_overview()

    def _on_delete(self, index: int) -> None:
        del self._project.cams[index]
        self._overview.set_cams(self._project.cams)

    def _on_project_save(self) -> None:
        path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if path:
            try:
                self._project.save(path)
                messagebox.showinfo("Save", f"Project saved to {path}")
            except Exception as e:
                messagebox.showerror("Save Error", str(e))

    def _on_project_load(self) -> None:
        path = filedialog.askopenfilename(
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if path:
            try:
                self._project = Project.load(path)
                self._overview.set_cams(self._project.cams)
                messagebox.showinfo("Load", f"Loaded project with {len(self._project.cams)} cam(s)")
            except Exception as e:
                messagebox.showerror("Load Error", str(e))
