"""Simple GUI helper for decrypting Microsoft Recall snapshot exports.

This tool wraps the official `RecallSnapshotsExport.exe` published by Microsoft
and gives non-technical users a guided interface for choosing the exported
snapshot folder, decrypting the data, and preparing the results for upload to
AI analysis tools (e.g., Google AI Studio, ChatGPT).

The script is designed to be compiled to an executable with PyInstaller so it
can be distributed as a double-click application. It persists user settings
(such as the location of the Microsoft tool and preferred output directory) to
avoid repeated configuration.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

CONFIG_PATH = Path.home() / ".recall_snapshot_helper.json"
DEFAULT_OUTPUT_NAME = "DecryptedRecall"

try:  # Optional dependency for PDF export.
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
except ImportError:  # pragma: no cover - dependency may be missing.
    letter = None
    canvas = None


class RecallHelperApp(tk.Tk):
    """Tkinter application that orchestrates the Recall decryption workflow."""

    def __init__(self) -> None:
        super().__init__()

        self.title("Recall Snapshot Decryption Helper")
        self.geometry("720x520")
        self.minsize(640, 480)

        self._is_running = False

        self.tool_path = tk.StringVar()
        self.export_folder = tk.StringVar()
        self.output_folder = tk.StringVar()
        self.remember_settings = tk.BooleanVar(value=True)
        self.zip_output = tk.BooleanVar(value=True)
        self.generate_pdf = tk.BooleanVar(value=False)

        self.status_var = tk.StringVar(value="Ready")

        self._build_interface()
        self._load_config()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------
    def _build_interface(self) -> None:
        """Create all widgets."""

        root_frame = ttk.Frame(self, padding=16)
        root_frame.pack(fill=tk.BOTH, expand=True)

        # Tool selection
        tool_frame = ttk.LabelFrame(root_frame, text="Microsoft decryption tool")
        tool_frame.pack(fill=tk.X, expand=False, pady=(0, 12))

        ttk.Label(tool_frame, text="Path to RecallSnapshotsExport.exe").pack(
            anchor=tk.W, padx=12, pady=(12, 4)
        )
        tool_entry_frame = ttk.Frame(tool_frame)
        tool_entry_frame.pack(fill=tk.X, padx=12)

        tool_entry = ttk.Entry(tool_entry_frame, textvariable=self.tool_path)
        tool_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(
            tool_entry_frame,
            text="Browse",
            command=lambda: self._ask_file(self.tool_path, "exe")
        ).pack(side=tk.LEFT, padx=(8, 0))

        # Export folder
        export_frame = ttk.LabelFrame(root_frame, text="Exported Recall data")
        export_frame.pack(fill=tk.X, expand=False, pady=(0, 12))

        ttk.Label(export_frame, text="Folder containing exported snapshots").pack(
            anchor=tk.W, padx=12, pady=(12, 4)
        )
        export_entry_frame = ttk.Frame(export_frame)
        export_entry_frame.pack(fill=tk.X, padx=12)

        export_entry = ttk.Entry(export_entry_frame, textvariable=self.export_folder)
        export_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(
            export_entry_frame,
            text="Browse",
            command=lambda: self._ask_directory(self.export_folder)
        ).pack(side=tk.LEFT, padx=(8, 0))

        # Output folder
        output_frame = ttk.LabelFrame(root_frame, text="Decrypted output")
        output_frame.pack(fill=tk.X, expand=False, pady=(0, 12))

        ttk.Label(output_frame, text="Where decrypted files should be created").pack(
            anchor=tk.W, padx=12, pady=(12, 4)
        )
        output_entry_frame = ttk.Frame(output_frame)
        output_entry_frame.pack(fill=tk.X, padx=12)

        output_entry = ttk.Entry(output_entry_frame, textvariable=self.output_folder)
        output_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(
            output_entry_frame,
            text="Browse",
            command=lambda: self._ask_directory(self.output_folder)
        ).pack(side=tk.LEFT, padx=(8, 0))

        options_frame = ttk.Frame(output_frame)
        options_frame.pack(fill=tk.X, padx=12, pady=12)
        ttk.Checkbutton(
            options_frame,
            text="Create ZIP package after decryption",
            variable=self.zip_output,
        ).grid(row=0, column=0, sticky=tk.W)
        ttk.Checkbutton(
            options_frame,
            text="Generate PDF summary (requires reportlab)",
            variable=self.generate_pdf,
        ).grid(row=1, column=0, sticky=tk.W, pady=(4, 0))
        ttk.Checkbutton(
            options_frame,
            text="Remember settings on this device",
            variable=self.remember_settings,
        ).grid(row=2, column=0, sticky=tk.W, pady=(4, 0))

        # Status + buttons
        controls_frame = ttk.Frame(root_frame)
        controls_frame.pack(fill=tk.X, pady=8)

        self.run_button = ttk.Button(
            controls_frame,
            text="Decrypt snapshots",
            command=self._start_decrypt,
        )
        self.run_button.pack(side=tk.LEFT)

        ttk.Button(
            controls_frame,
            text="Help",
            command=self._show_help,
        ).pack(side=tk.LEFT, padx=(12, 0))

        ttk.Label(controls_frame, textvariable=self.status_var).pack(
            side=tk.RIGHT
        )

        # Log window
        log_frame = ttk.LabelFrame(root_frame, text="Activity log")
        log_frame.pack(fill=tk.BOTH, expand=True, pady=(8, 0))

        self.log_text = tk.Text(log_frame, height=10, wrap=tk.WORD, state=tk.DISABLED)
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=12, pady=12)

    # ------------------------------------------------------------------
    # Configuration
    # ------------------------------------------------------------------
    def _load_config(self) -> None:
        if not CONFIG_PATH.exists():
            return
        try:
            with CONFIG_PATH.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, json.JSONDecodeError) as exc:
            self._log(f"Could not load saved settings: {exc}")
            return

        self.tool_path.set(data.get("tool_path", ""))
        self.output_folder.set(data.get("output_folder", ""))
        self.zip_output.set(data.get("zip_output", True))
        self.generate_pdf.set(data.get("generate_pdf", False))
        self._log("Loaded saved settings.")

    def _save_config(self) -> None:
        if not self.remember_settings.get():
            if CONFIG_PATH.exists():
                CONFIG_PATH.unlink(missing_ok=True)
            return

        data = {
            "tool_path": self.tool_path.get().strip(),
            "output_folder": self.output_folder.get().strip(),
            "zip_output": self.zip_output.get(),
            "generate_pdf": self.generate_pdf.get(),
        }
        try:
            with CONFIG_PATH.open("w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=2)
        except OSError as exc:  # pragma: no cover - difficult to simulate.
            self._log(f"Failed to save settings: {exc}")

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------
    def _ask_file(self, variable: tk.StringVar, extension: str) -> None:
        selected = filedialog.askopenfilename(
            title="Select file",
            filetypes=[(f"*.{extension}", f"*.{extension}"), ("All files", "*.*")],
        )
        if selected:
            variable.set(selected)

    def _ask_directory(self, variable: tk.StringVar) -> None:
        selected = filedialog.askdirectory()
        if selected:
            variable.set(selected)

    def _start_decrypt(self) -> None:
        if self._is_running:
            return

        tool = Path(self.tool_path.get().strip())
        export_dir = Path(self.export_folder.get().strip())
        output_base = Path(self.output_folder.get().strip())

        errors = []
        if not tool.exists():
            errors.append("Select the RecallSnapshotsExport.exe file.")
        if not export_dir.exists():
            errors.append("Select the folder that contains your exported snapshots.")
        else:
            marker_files = {"Snapshots.json", "Snapshots.db", "snapshotdata.json"}
            if not any((export_dir / f).exists() for f in marker_files):
                errors.append(
                    "The export folder does not appear to contain Recall snapshot files."
                )
        if not output_base:
            errors.append("Pick an output folder for decrypted files.")

        if errors:
            messagebox.showerror("Missing information", "\n".join(errors))
            return

        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        output_dir = output_base / f"{DEFAULT_OUTPUT_NAME}_{timestamp}"

        self._log(f"Decrypting into: {output_dir}")
        self._set_running(True)
        threading.Thread(
            target=self._run_decryption,
            args=(tool, export_dir, output_dir),
            daemon=True,
        ).start()

    def _run_decryption(self, tool: Path, export_dir: Path, output_dir: Path) -> None:
        try:
            output_dir.mkdir(parents=True, exist_ok=True)
            command = [str(tool), "--input", str(export_dir), "--output", str(output_dir)]
            self._log("Running Microsoft tool...")
            start_time = time.time()
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                check=False,
            )
            runtime = time.time() - start_time

            if result.stdout:
                self._log(result.stdout.strip())
            if result.stderr:
                self._log(result.stderr.strip())

            if result.returncode != 0:
                raise RuntimeError(
                    f"RecallSnapshotsExport.exe exited with status {result.returncode}."
                )

            self._log(f"Completed in {runtime:.1f} seconds.")
            self._post_process(output_dir)
            messagebox.showinfo(
                "Decryption complete",
                "Your Recall snapshots have been decrypted successfully.",
            )
        except Exception as exc:  # Broad catch to surface errors to the user.
            self._log(f"Error: {exc}")
            messagebox.showerror("Decryption failed", str(exc))
        finally:
            self._save_config()
            self._set_running(False)

    def _post_process(self, output_dir: Path) -> None:
        if self.zip_output.get():
            try:
                zip_path = shutil.make_archive(str(output_dir), "zip", root_dir=output_dir)
                self._log(f"Created ZIP package: {zip_path}")
            except Exception as exc:
                self._log(f"Failed to create ZIP archive: {exc}")

        if self.generate_pdf.get():
            if canvas is None:
                self._log(
                    "PDF summary skipped: install reportlab with 'pip install reportlab'."
                )
            else:
                try:
                    pdf_path = output_dir.with_suffix(".pdf")
                    self._create_pdf_summary(output_dir, pdf_path)
                    self._log(f"Created PDF summary: {pdf_path}")
                except Exception as exc:  # pragma: no cover - depends on environment.
                    self._log(f"Failed to generate PDF summary: {exc}")

    def _create_pdf_summary(self, output_dir: Path, pdf_path: Path) -> None:
        """Generate a simple PDF describing the decrypted contents."""

        image_extensions = {".png", ".jpg", ".jpeg", ".bmp"}
        media_files = [
            p for p in output_dir.rglob("*") if p.is_file() and p.suffix.lower() in image_extensions
        ]
        total_size_mb = sum(p.stat().st_size for p in media_files) / (1024 * 1024) if media_files else 0.0

        c = canvas.Canvas(str(pdf_path), pagesize=letter)
        text_object = c.beginText(40, 720)
        text_object.setFont("Helvetica", 12)
        text_object.textLine("Recall Snapshot Decryption Summary")
        text_object.textLine("")
        text_object.textLine(f"Output folder: {output_dir}")
        text_object.textLine(f"Number of media files: {len(media_files)}")
        text_object.textLine(f"Approximate media size: {total_size_mb:.2f} MB")
        text_object.textLine("")
        text_object.textLine("Upload suggestions:")
        text_object.textLine(" - ZIP package can be uploaded to Google AI Studio or ChatGPT.")
        text_object.textLine(" - Review contents before sharing sensitive information.")
        c.drawText(text_object)
        c.showPage()
        c.save()

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _set_running(self, running: bool) -> None:
        self._is_running = running
        state = tk.DISABLED if running else tk.NORMAL
        for widget in (self.run_button,):
            widget.configure(state=state)
        self.status_var.set("Working..." if running else "Ready")
        self._log("Processing started." if running else "Idle.")

    def _log(self, message: str) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _show_help(self) -> None:
        help_text = (
            "1. Export your Recall snapshots using Windows Settings.\n"
            "2. Select the Microsoft RecallSnapshotsExport.exe tool.\n"
            "3. Choose the folder that contains the exported snapshots.\n"
            "4. Pick where decrypted files should be saved.\n"
            "5. Click 'Decrypt snapshots'. The tool will run and optionally create\n"
            "   a ZIP file and PDF summary for easy sharing with AI tools.\n"
            "\nFor privacy, review the decrypted content before uploading to cloud services."
        )
        messagebox.showinfo("How to use", help_text)


if __name__ == "__main__":
    app = RecallHelperApp()
    app.mainloop()
