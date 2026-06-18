"""
One-click report generator for Maya.

Double-click this file (or run `python generate.py`) to open a file-picker dialog.
Select the updated workbook → validation runs → PDFs are generated → summary dialog appears.
No terminal required.

Requires: all dependencies in requirements.txt installed in the Python environment.
"""
from __future__ import annotations

import sys
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog
from pathlib import Path


def main() -> None:
    root = tk.Tk()
    root.withdraw()  # hide the root window; we only use dialogs

    # --- Step 1: Pick workbook ---
    workbook_path = filedialog.askopenfilename(
        title="Select the K Street reporting workbook",
        filetypes=[("Excel files", "*.xlsx *.xls"), ("All files", "*.*")],
    )
    if not workbook_path:
        return  # user cancelled

    # --- Step 2: Quarter label ---
    quarter_label = simpledialog.askstring(
        "Quarter",
        "Enter the quarter label (e.g. Q4 2025):",
        initialvalue="Q4 2025",
    )
    if not quarter_label:
        return

    # --- Step 3: Output directory ---
    output_dir = filedialog.askdirectory(
        title="Select output folder for PDFs",
        mustexist=False,
    )
    if not output_dir:
        return

    # --- Step 4: Run engine ---
    try:
        from engine import run, RunResult
        result: RunResult = run(workbook_path, output_dir, quarter_label)
    except ImportError as exc:
        messagebox.showerror(
            "Setup error",
            f"Could not import the engine.\n\nMake sure all dependencies are installed:\n"
            f"  pip install -r requirements.txt\n\nDetail: {exc}",
        )
        return
    except Exception as exc:
        messagebox.showerror("Unexpected error", str(exc))
        return

    # --- Step 5: Show result ---
    if result.success:
        messagebox.showinfo(
            "Reports generated",
            f"✓ {result.summary.investors_generated} investor statements generated\n"
            f"✓ Syndicate report generated\n"
            f"✓ Validation passed\n\n"
            f"Output folder:\n{output_dir}\n\n"
            f"Run ID: {result.run_id}",
        )
    else:
        messagebox.showerror(
            "Generation failed — please fix the workbook",
            result.error or "Unknown error. Check the run log.",
        )


if __name__ == "__main__":
    main()
