"""
gui.py

Graphical User Interface for the US Used Car Market Analysis project.
Built with tkinter and tkinter.ttk.  Calls fetch_car_data() from main.py
to retrieve NHTSA vehicle model data and renders it in a Treeview table.
"""

import tkinter as tk
from tkinter import ttk, messagebox
from typing import Literal

import pandas as pd

# Local module – both files live in the same 'src' directory
from main import fetch_car_data


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

APP_TITLE = "US Used Car Market — Model Explorer"
WINDOW_WIDTH = 900
WINDOW_HEIGHT = 620
MIN_WIDTH = 700
MIN_HEIGHT = 480

# Columns returned by the NHTSA GetModelsForMake endpoint
API_COLUMNS = ("Make_ID", "Make_Name", "Model_ID", "Model_Name")

# Column display configuration: (heading label, anchor, minimum width, stretch)
COLUMN_CONFIG: dict[str, tuple[str, Literal["center", "w"], int, bool]] = {
    "Make_ID":    ("Make ID",    "center", 70,  False),
    "Make_Name":  ("Make Name",  "w",      160, True),
    "Model_ID":   ("Model ID",   "center", 80,  False),
    "Model_Name": ("Model Name", "w",      260, True),
}

MAKES = [
    "Acura", "Alfa Romeo", "Aston Martin", "Audi", "Bentley",
    "BMW", "Buick", "Cadillac", "Chevrolet", "Chrysler",
    "Dodge", "Ferrari", "Fiat", "Ford", "GMC",
    "Honda", "Hyundai", "Infiniti", "Jaguar", "Jeep",
    "Kia", "Lamborghini", "Land Rover", "Lexus", "Lincoln",
    "Maserati", "Mazda", "McLaren", "Mercedes-Benz", "Mini",
    "Mitsubishi", "Nissan", "Porsche", "Ram", "Rolls-Royce",
    "Subaru", "Tesla", "Toyota", "Volkswagen", "Volvo",
]


# ---------------------------------------------------------------------------
# Main application class
# ---------------------------------------------------------------------------

class CarAnalysisApp(tk.Tk):
    """
    Root window for the US Used Car Market Analysis GUI.

    Layout
    ------
    ┌─────────────────────────────────────┐
    │  Controls Frame  (top)              │
    │   [Make Combobox]  [Fetch Button]   │
    ├─────────────────────────────────────┤
    │  Status Bar      (middle)           │
    ├─────────────────────────────────────┤
    │  Data Frame      (bottom, expands)  │
    │   [Treeview + Scrollbar]            │
    └─────────────────────────────────────┘
    """

    def __init__(self) -> None:
        super().__init__()

        # ── Window setup ──────────────────────────────────────────────────
        self.title(APP_TITLE)
        self.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.minsize(MIN_WIDTH, MIN_HEIGHT)

        # Allow the data frame to grow when the window is resized
        self.rowconfigure(1, weight=0)  # status bar – fixed
        self.rowconfigure(2, weight=1)  # data frame – expandable
        self.columnconfigure(0, weight=1)

        # ── Apply a modern ttk theme ───────────────────────────────────────
        style = ttk.Style(self)
        # "clam" is available on all platforms and looks clean
        style.theme_use("clam")
        self._configure_styles(style)

        # ── Build the UI sections ──────────────────────────────────────────
        self._build_controls_frame()
        self._build_status_bar()
        self._build_data_frame()

    # ------------------------------------------------------------------
    # Style configuration
    # ------------------------------------------------------------------

    @staticmethod
    def _configure_styles(style: ttk.Style) -> None:
        """Define custom widget styles used throughout the application."""
        # Treeview header
        style.configure(
            "Treeview.Heading",
            font="Helvetica 10 bold",  # Ominięcie błędu Pythona 3.14
            background="#2b5ea7",
            foreground="white",
            relief="flat",
        )
        style.map(
            "Treeview.Heading",
            background=[("active", "#1e4a8a")],
        )
        # Treeview rows
        style.configure(
            "Treeview",
            font="Helvetica 10",
            rowheight=26,
        )
        # Primary action button
        style.configure(
            "Accent.TButton",
            font="Helvetica 10 bold",
            padding="12 6",
        )
        # Controls frame background
        style.configure(
            "Controls.TFrame",
            background="#f0f4fb",
        )
        style.configure(
            "Controls.TLabel",
            background="#f0f4fb",
            font="Helvetica 10",
        )

    # ------------------------------------------------------------------
    # UI construction helpers
    # ------------------------------------------------------------------

    def _build_controls_frame(self) -> None:
        """Create the top control bar with the make selector and fetch button."""
        controls_frame = ttk.Frame(self, style="Controls.TFrame", padding="16 12")
        controls_frame.grid(row=0, column=0, sticky="ew")
        controls_frame.columnconfigure(1, weight=1)  # Let combobox expand

        # Label
        make_label = ttk.Label(
            controls_frame,
            text="Vehicle Make:",
            style="Controls.TLabel",
        )
        make_label.grid(row=0, column=0, padx=(0, 8), sticky="w")

        # Make selector combobox
        self._make_var = tk.StringVar(value=MAKES[0])
        self.make_combobox = ttk.Combobox(
            controls_frame,
            textvariable=self._make_var,
            values=MAKES,
            state="readonly",
            width=22,
            font="Helvetica 10",
        )
        self.make_combobox.grid(row=0, column=1, padx=(0, 16), sticky="w")

        # Fetch button
        self.fetch_button = ttk.Button(
            controls_frame,
            text="Fetch Models",
            style="Accent.TButton",
            command=self._on_fetch_clicked,
        )
        self.fetch_button.grid(row=0, column=2, sticky="e")

        # Keyboard shortcut: pressing Enter in the combobox triggers the fetch
        self.make_combobox.bind("<Return>", lambda _event: self._on_fetch_clicked())

    def _build_status_bar(self) -> None:
        """Create a slim status bar that reports the last operation result."""
        self._status_var = tk.StringVar(value="Ready – select a make and click 'Fetch Models'.")
        status_bar = ttk.Label(
            self,
            textvariable=self._status_var,
            relief="sunken",
            anchor="w",
            padding="8 3",
            font="Helvetica 9",
        )
        status_bar.grid(row=1, column=0, sticky="ew")

    def _build_data_frame(self) -> None:
        """Create the bottom data frame containing the Treeview and its scrollbar."""
        data_frame = ttk.Frame(self, padding="12 8")
        data_frame.grid(row=2, column=0, sticky="nsew")

        # Let the Treeview fill all available space
        data_frame.rowconfigure(0, weight=1)
        data_frame.columnconfigure(0, weight=1)

        # Treeview – columns defined without a leading '#0' icon column
        self.tree = ttk.Treeview(
            data_frame,
            columns=API_COLUMNS,
            show="headings",      # Hide the default empty icon column
            selectmode="browse",  # Single-row selection
        )

        # Apply per-column configuration
        for col_id, (heading, anchor, min_width, stretch) in COLUMN_CONFIG.items():
            self.tree.heading(col_id, text=heading, anchor=anchor)
            self.tree.column(
                col_id,
                anchor=anchor,
                minwidth=min_width,
                width=min_width + 40,
                stretch=stretch,
            )

        # Alternate row colours for readability
        self.tree.tag_configure("odd_row", background="#f7f9fd")
        self.tree.tag_configure("even_row", background="#ffffff")

        # Vertical scrollbar linked to the Treeview
        v_scrollbar = ttk.Scrollbar(
            data_frame,
            orient="vertical",
            command=self.tree.yview,
        )
        self.tree.configure(yscrollcommand=v_scrollbar.set)

        # Grid placement – scrollbar hugs the right edge of the Treeview
        self.tree.grid(row=0, column=0, sticky="nsew")
        v_scrollbar.grid(row=0, column=1, sticky="ns")

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------

    def _on_fetch_clicked(self) -> None:
        """
        Handle the 'Fetch Models' button click.

        Reads the selected make, calls fetch_car_data(), and populates the
        Treeview with the returned DataFrame.  Provides user feedback via
        the status bar and, when necessary, a messagebox.
        """
        selected_make = self._make_var.get().strip()

        if not selected_make:
            messagebox.showwarning(
                title="No Make Selected",
                message="Please select a vehicle make from the dropdown before fetching.",
            )
            return

        # Disable the button while the network call is in-flight to prevent
        # duplicate requests
        self._set_ui_busy(True)
        self._status_var.set(f"Fetching models for '{selected_make}' …")
        self.update_idletasks()  # Force the UI to repaint before blocking

        try:
            df = fetch_car_data(make=selected_make)
        except Exception as exc:  # noqa: BLE001 – surface any unexpected error
            messagebox.showerror(
                title="Network Error",
                message=(
                    f"Failed to retrieve data for '{selected_make}'.\n\n"
                    f"Details: {exc}"
                ),
            )
            self._status_var.set("Error – see the dialog for details.")
            return
        finally:
            # Always re-enable the UI, even when an exception is raised
            self._set_ui_busy(False)

        if df.empty:
            messagebox.showinfo(
                title="No Data Found",
                message=(
                    f"The NHTSA API returned no models for '{selected_make}'.\n"
                    "The make may be spelled differently in the NHTSA database."
                ),
            )
            self._status_var.set(f"No models found for '{selected_make}'.")
            return

        # Populate the Treeview with the fresh data
        self._populate_treeview(df, selected_make)

    def _populate_treeview(self, df: pd.DataFrame, make: str) -> None:
        """
        Clear existing Treeview rows and insert all rows from *df*.

        Args:
            df   (pd.DataFrame): Cleaned DataFrame from fetch_car_data().
            make (str): The make name used in the query, for the
                                 status bar message.
        """
        # Remove all existing rows before inserting new data
        self.tree.delete(*self.tree.get_children())

        for row_index, (_, row) in enumerate(df.iterrows()):
            # Safely extract each expected column; fall back to an empty string
            # if the API response is missing a field
            values = tuple(
                str(row.get(col, "")) for col in API_COLUMNS
            )

            # Alternate the row tag so the background colour stripes are applied
            row_tag = "odd_row" if row_index % 2 else "even_row"
            self.tree.insert("", "end", values=values, tags=(row_tag,))

        total_rows = len(df)
        self._status_var.set(
            f"Loaded {total_rows} model(s) for '{make}'."
        )

    # ------------------------------------------------------------------
    # UI state helpers
    # ------------------------------------------------------------------

    def _set_ui_busy(self, busy: bool) -> None:
        """
        Toggle the interactive controls between enabled and disabled states.

        Args:
            busy (bool): True while a network request is in-flight;
                         False when the request has completed.
        """
        new_state = "disabled" if busy else "readonly"
        button_state = "disabled" if busy else "normal"

        self.make_combobox.configure(state=new_state)
        self.fetch_button.configure(state=button_state)

        # Change the cursor to give the user a visual processing indicator
        self.configure(cursor="watch" if busy else "")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    app = CarAnalysisApp()
    app.mainloop()