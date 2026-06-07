"""
gui.py

Graphical User Interface for the US Used Car Market Analysis project.
Built with tkinter / tkinter.ttk.

Workflow
--------
1. The user selects a vehicle made from the Combobox.
2. Clicking "Fetch Models" calls fetch_car_data() to retrieve NHTSA records,
   then immediately pipes the result into simulate_market_data() to produce
   synthetic used-car listings.
3. The listings are rendered in the Treeview table and cached as
   self.current_data for downstream visualisation.
4. Clicking "Show Price vs Mileage Plot" opens a Toplevel window with an
   embedded Matplotlib scatter chart.

Python 3.14 compatibility notice
---------------------------------
ttk.Style.configure() and ttk widget constructors reject Python *tuples*
for the `font` and `padding` keyword arguments in Python 3.14+.
All such values are therefore passed as **plain strings** throughout this
module, e.g.:

"""

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Literal

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk

# Both functions are defined in src/main.py (same package directory)
from main import fetch_car_data, simulate_market_data


# ---------------------------------------------------------------------------
# Constants – window geometry
# ---------------------------------------------------------------------------

APP_TITLE: str = "US Used Car Market — Analysis & Explorer"
WINDOW_WIDTH: int = 980
WINDOW_HEIGHT: int = 650
MIN_WIDTH: int = 740
MIN_HEIGHT: int = 500

# Number of synthetic listings generated per successful fetch
NUM_LISTINGS: int = 500


# ---------------------------------------------------------------------------
# Constants – Treeview column definitions
# ---------------------------------------------------------------------------

# Ordered sequence of DataFrame column IDs shown in the Treeview.
# These match the column names produced by simulate_market_data().
API_COLUMNS: tuple[str, ...] = (
    "Make_Name",
    "Model_Name",
    "Year",
    "Mileage_km",
    "Price_USD",
)

# Tkinter anchor literals used for column heading / cell alignment
Anchor = Literal["center", "w", "e"]

# Per-column display configuration:
#   (heading_text, cell_anchor, minimum_width_px, stretch)
ColumnConfig = tuple[str, Anchor, int, bool]

COLUMN_CONFIG: dict[str, ColumnConfig] = {
    "Make_Name":  ("Make Name",    "w",       150, True),
    "Model_Name": ("Model Name",   "w",       190, True),
    "Year":       ("Year",         "center",   62, False),
    "Mileage_km": ("Mileage (km)", "center",  112, False),
    "Price_USD":  ("Price (USD)",  "center",  112, False),
}


# ---------------------------------------------------------------------------
# Constants – vehicle make list
# ---------------------------------------------------------------------------

MAKES: list[str] = [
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
    ┌─────────────────────────────────────────────────────────────┐
    │  Controls Frame  (row 0 – fixed height)                     │
    │   [Make Combobox]  [Fetch Models]  [Show Price vs Mileage]  │
    ├─────────────────────────────────────────────────────────────┤
    │  Status Bar      (row 1 – fixed height)                     │
    ├─────────────────────────────────────────────────────────────┤
    │  Data Frame      (row 2 – expands to fill remaining space)  │
    │   [Treeview ──────────────────────────────] [V-Scrollbar]   │
    └─────────────────────────────────────────────────────────────┘

    Instance attributes
    -------------------
    current_data : pd.DataFrame | None
        The most recently simulated listings DataFrame.
        None until the first successful fetch-and-simulate cycle.
        Consumed by _on_plot_clicked() to build the scatter chart.
    """

    def __init__(self) -> None:
        super().__init__()

        # Simulated listings cache – None until the first successful fetch
        self.current_data: pd.DataFrame | None = None

        # ── Window setup ───────────────────────────────────────────────────
        self.title(APP_TITLE)
        self.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.minsize(MIN_WIDTH, MIN_HEIGHT)

        # Only the data frame row (2) grows when the window is resized
        self.rowconfigure(0, weight=0)   # Controls bar – fixed
        self.rowconfigure(1, weight=0)   # Status bar   – fixed
        self.rowconfigure(2, weight=1)   # Data frame   – expandable
        self.columnconfigure(0, weight=1)

        # ── Theme & custom styles ──────────────────────────────────────────
        style = ttk.Style(self)
        style.theme_use("clam")          # Cross-platform, clean appearance
        self._configure_styles(style)

        # ── Build UI sections (order matters for grid row placement) ───────
        self._build_controls_frame()
        self._build_status_bar()
        self._build_data_frame()

    # ------------------------------------------------------------------
    # Style configuration
    # NOTE: All font= and padding= values are plain strings, NOT tuples.
    #       Tuples cause TclError under Python 3.14 in ttk style calls.
    # ------------------------------------------------------------------

    @staticmethod
    def _configure_styles(style: ttk.Style) -> None:
        """
        Register all custom ttk styles used by the application.

    Every font and padding argument is a plain string to maintain
    compatibility with Python 3.14 (see module-level notice).
    """
        # ── Treeview column headings ───────────────────────────────────────
        style.configure(
            "Treeview.Heading",
            font="Helvetica 10 bold",    # String – Python 3.14 safe
            background="#2b5ea7",
            foreground="white",
            relief="flat",
        )
        style.map(
            "Treeview.Heading",
            background=[("active", "#1e4a8a")],
        )

        # ── Treeview data rows ─────────────────────────────────────────────
        style.configure(
            "Treeview",
            font="Helvetica 10",         # String – Python 3.14 safe
            rowheight=26,
        )

        # ── Primary "Fetch" button ─────────────────────────────────────────
        style.configure(
            "Accent.TButton",
            font="Helvetica 10 bold",    # String – Python 3.14 safe
            padding="12 6",              # String – Python 3.14 safe
        )

        # ── Secondary "Plot" button ────────────────────────────────────────
        style.configure(
            "Plot.TButton",
            font="Helvetica 10",         # String – Python 3.14 safe
            padding="12 6",              # String – Python 3.14 safe
        )

        # ── Controls bar frame & its child labels ──────────────────────────
        style.configure(
            "Controls.TFrame",
            background="#f0f4fb",
        )
        style.configure(
            "Controls.TLabel",
            background="#f0f4fb",
            font="Helvetica 10",         # String – Python 3.14 safe
        )

    # ------------------------------------------------------------------
    # UI construction helpers
    # ------------------------------------------------------------------

    def _build_controls_frame(self) -> None:
        """
        Build the top control bar (row 0).

        Widgets
        -------
        - ttk.Label        : "Vehicle Make:" descriptor.
        - ttk.Combobox     : Read-only make selector.
        - ttk.Button       : "Fetch Models" – triggers the data pipeline.
        - ttk.Button       : "Show Price vs Mileage Plot" – opens chart;
                             disabled until data is loaded successfully.
        """
        controls_frame = ttk.Frame(
            self,
            style="Controls.TFrame",
            padding="16 12",             # String – Python 3.14 safe
        )
        controls_frame.grid(row=0, column=0, sticky="ew")

        # Column 3 acts as a flexible spacer that pushes the plot button right
        controls_frame.columnconfigure(3, weight=1)

        # ── Make label ─────────────────────────────────────────────────────
        make_label = ttk.Label(
            controls_frame,
            text="Vehicle Make:",
            style="Controls.TLabel",
        )
        make_label.grid(row=0, column=0, padx=(0, 8), sticky="w")

        # ── Make selector Combobox ─────────────────────────────────────────
        self._make_var = tk.StringVar(value=MAKES[0])
        self.make_combobox = ttk.Combobox(
            controls_frame,
            textvariable=self._make_var,
            values=MAKES,
            state="readonly",
            width=22,
            font="Helvetica 10",         # String – Python 3.14 safe
        )
        self.make_combobox.grid(row=0, column=1, padx=(0, 14), sticky="w")

        # Allow keyboard users to trigger a fetch from within the Combobox
        self.make_combobox.bind(
            "<Return>",
            lambda _event: self._on_fetch_clicked(),
        )

        # ── "Fetch Models" button ──────────────────────────────────────────
        self.fetch_button = ttk.Button(
            controls_frame,
            text="Fetch Models",
            style="Accent.TButton",
            command=self._on_fetch_clicked,
        )
        self.fetch_button.grid(row=0, column=2, padx=(0, 0), sticky="w")

        # ── "Show Price vs Mileage Plot" button ────────────────────────────
        # Starts disabled; _on_fetch_clicked() enables it after data loads.
        self.plot_button = ttk.Button(
            controls_frame,
            text="Show Price vs Mileage Plot",
            style="Plot.TButton",
            state="disabled",
            command=self._on_plot_clicked,
        )
        self.plot_button.grid(row=0, column=4, sticky="e")

    def _build_status_bar(self) -> None:
        """Build the slim status bar that sits between the controls and data frame (row 1)."""
        self._status_var = tk.StringVar(
            value="Ready – select a make and click 'Fetch Models'."
        )
        status_bar = ttk.Label(
            self,
            textvariable=self._status_var,
            relief="sunken",
            anchor="w",
            padding="8 3",               # String – Python 3.14 safe
            font="Helvetica 9",          # String – Python 3.14 safe
        )
        status_bar.grid(row=1, column=0, sticky="ew")

    def _build_data_frame(self) -> None:
        """
        Build the bottom data frame (row 2) containing the Treeview
        and its linked vertical scrollbar.
        """
        data_frame = ttk.Frame(self, padding="12 8")
        data_frame.grid(row=2, column=0, sticky="nsew")

        # Let the Treeview column fill all available horizontal and vertical space
        data_frame.rowconfigure(0, weight=1)
        data_frame.columnconfigure(0, weight=1)

        # ── Treeview ───────────────────────────────────────────────────────
        self.tree = ttk.Treeview(
            data_frame,
            columns=API_COLUMNS,
            show="headings",       # Suppress the default empty icon column
            selectmode="browse",   # Allow single-row selection only
        )

        # Apply heading text, alignment, and width for every configured column
        for col_id, (heading, anchor, min_width, stretch) in COLUMN_CONFIG.items():
            self.tree.heading(col_id, text=heading, anchor=anchor)
            self.tree.column(
                col_id,
                anchor=anchor,
                minwidth=min_width,
                width=min_width + 40,
                stretch=stretch,
            )

        # Alternating row colours improve scannability over 500 rows
        self.tree.tag_configure("odd_row",  background="#f7f9fd")
        self.tree.tag_configure("even_row", background="#ffffff")

        # ── Vertical scrollbar ─────────────────────────────────────────────
        v_scrollbar = ttk.Scrollbar(
            data_frame,
            orient="vertical",
            command=self.tree.yview,
        )
        self.tree.configure(yscrollcommand=v_scrollbar.set)

        # Treeview fills the cell; scrollbar is pinned to its right edge
        self.tree.grid(row=0, column=0, sticky="nsew")
        v_scrollbar.grid(row=0, column=1, sticky="ns")

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------

    def _on_fetch_clicked(self) -> None:
        """
        Handle the "Fetch Models" button click.

        Pipeline
        --------
        1. Validate that a make is selected in the Combobox.
        2. Call fetch_car_data(make) to retrieve NHTSA model records.
        3. Call simulate_market_data(models_df) to generate synthetic listings.
        4. Cache the result in self.current_data.
        5. Populate the Treeview and enable the plot button.

        All network and simulation errors are caught, reported via a
        messagebox, and never allowed to propagate to the main loop.
        """
        selected_make: str = self._make_var.get().strip()

        if not selected_make:
            messagebox.showwarning(
                title="No Make Selected",
                message="Please select a vehicle make from the dropdown.",
            )
            return

        # Lock controls and show a progress hint before the blocking call
        self._set_ui_busy(True)
        self._status_var.set(f"Fetching NHTSA models for '{selected_make}' …")
        self.update_idletasks()   # Force repaint so the status is visible

        try:
            # ── Stage 1: NHTSA API fetch ───────────────────────────────────
            models_df: pd.DataFrame = fetch_car_data(make=selected_make)

            if models_df.empty:
                messagebox.showinfo(
                    title="No Models Found",
                    message=(
                        f"The NHTSA API returned no models for '{selected_make}'.\n\n"
                        "The make name may differ from how NHTSA spells it.\n"
                        "Try 'Ford', 'Toyota', or 'BMW' to verify connectivity."
                    ),
                )
                self._status_var.set(f"No NHTSA models found for '{selected_make}'.")
                # Reset cached data so the plot button stays disabled
                self.current_data = None
                return

            # ── Stage 2: Market simulation ─────────────────────────────────
            self._status_var.set(
                f"Simulating {NUM_LISTINGS:,} listings for '{selected_make}' …"
            )
            self.update_idletasks()

            simulated_df: pd.DataFrame = simulate_market_data(
                models_df=models_df,
                num_listings=NUM_LISTINGS,
            )

            # Cache for the scatter-plot feature
            self.current_data = simulated_df

            # ── Stage 3: Populate Treeview ─────────────────────────────────
            self._populate_treeview(simulated_df, selected_make)

            # Unlock the plot button now that valid data is cached
            self.plot_button.configure(state="normal")

        except Exception as exc:            # noqa: BLE001
            messagebox.showerror(
                title="Unexpected Error",
                message=(
                    f"An error occurred while processing '{selected_make}'.\n\n"
                    f"Details: {exc}"
                ),
            )
            self._status_var.set("An error occurred – see the dialog for details.")
            self.current_data = None        # Invalidate any stale cache

        finally:
            # Always restore the UI, even on exception paths
            self._set_ui_busy(False)

    def _on_plot_clicked(self) -> None:
        """
        Open a Toplevel window with an embedded Matplotlib scatter chart.

        Chart specification
        -------------------
        - X-axis : Mileage_km   (thousands-separator formatted)
        - Y-axis : Price_USD    (dollar-sign + thousands-separator formatted)
        - Colour : Model year   (viridis colourmap with colourbar legend)
        - Alpha  : 0.45         (transparency reveals density in dense regions)
        - Extras : grid, tight layout, Matplotlib navigation toolbar

        The Matplotlib Figure is closed when the Toplevel window is
        destroyed to prevent memory leaks in long-running sessions.
        """
        if self.current_data is None or self.current_data.empty:
            messagebox.showwarning(
                title="No Data Available",
                message="Fetch and simulate data before opening the plot.",
            )
            return

        df: pd.DataFrame = self.current_data
        make_name: str = self._make_var.get()

        # ── Toplevel container ─────────────────────────────────────────────
        plot_window = tk.Toplevel(self)
        plot_window.title(f"Price vs. Mileage — {make_name}")
        plot_window.geometry("880x590")
        plot_window.resizable(True, True)

        # Canvas must expand to fill the full window
        plot_window.rowconfigure(0, weight=1)
        plot_window.rowconfigure(1, weight=0)   # Toolbar row – fixed height
        plot_window.columnconfigure(0, weight=1)

        # ── Matplotlib figure & axes ───────────────────────────────────────
        fig, ax = plt.subplots(figsize=(8.6, 5.2), dpi=100)

        scatter = ax.scatter(
            df["Mileage_km"],
            df["Price_USD"],
            c=df["Year"],               # Encode model year as colour
            cmap="viridis",
            alpha=0.45,                 # Semi-transparent to reveal density
            s=28,                       # Marker area in points²
            edgecolors="none",          # No outlines – cleaner at this density
            zorder=3,                   # Draw points above the grid lines
        )

        # Colourbar – decodes year → colour mapping for the reader
        cbar = fig.colorbar(scatter, ax=ax, pad=0.02)
        cbar.set_label("Model Year", fontsize=9)
        cbar.ax.tick_params(labelsize=8)

        # Force integer tick labels on the colourbar (years are whole numbers)
        years = pd.Series(df["Year"]).astype(int).tolist()
        cbar.set_ticks(
            range(
                min(years),
                max(years) + 1,
                2,  # Every other year to avoid crowding
            )
        )

        # ── Axis labels and title ──────────────────────────────────────────
        ax.set_xlabel("Mileage (km)", fontsize=11)
        ax.set_ylabel("Price (USD)", fontsize=11)
        ax.set_title(
            f"Used Car Price vs. Mileage  ·  {make_name}  "
            f"({len(df):,} simulated listings)",
            fontsize=12,
            fontweight="bold",
            pad=12,
        )

        # ── Axis tick formatters ───────────────────────────────────────────
        # Y-axis: "$30,000" style
        ax.yaxis.set_major_formatter(
            plt.FuncFormatter(lambda val, _pos: f"${val:,.0f}")
        )
        # X-axis: "120,000" style (no currency symbol)
        ax.xaxis.set_major_formatter(
            plt.FuncFormatter(lambda val, _pos: f"{val:,.0f}")
        )

        # ── Grid ───────────────────────────────────────────────────────────
        ax.grid(True, linestyle="--", linewidth=0.55, alpha=0.55)
        ax.set_axisbelow(True)          # Render grid lines behind data points

        fig.tight_layout()

        # ── Embed figure in Toplevel ───────────────────────────────────────
        canvas = FigureCanvasTkAgg(fig, master=plot_window)
        canvas.draw()
        canvas.get_tk_widget().grid(row=0, column=0, sticky="nsew")

        # Matplotlib navigation toolbar (pan, zoom, save)
        toolbar_frame = ttk.Frame(plot_window)
        toolbar_frame.grid(row=1, column=0, sticky="ew")
        toolbar = NavigationToolbar2Tk(canvas, toolbar_frame)
        toolbar.update()

        # Release the Figure from memory when the window is closed,
        # preventing leaks when the user opens multiple plot windows
        plot_window.protocol(
            "WM_DELETE_WINDOW",
            lambda: (plt.close(fig), plot_window.destroy()),
        )

    # ------------------------------------------------------------------
    # Data display helper
    # ------------------------------------------------------------------

    def _populate_treeview(self, df: pd.DataFrame, make: str) -> None:
        """
        Clear the Treeview and insert every row from *df*.

        Args:
            df   (pd.DataFrame): Simulated listings from simulate_market_data().
            make (str):          Make name used in the query (for status bar).
        """
        # Delete all existing rows in one call before inserting new data
        self.tree.delete(*self.tree.get_children())

        for row_index, (_, row) in enumerate(df.iterrows()):
            # Build the value tuple in the exact column order API_COLUMNS defines
            values: tuple[str, ...] = tuple(
                str(row.get(col, "")) for col in API_COLUMNS
            )
            # Alternate the tag so zebra-stripe background colours are applied
            row_tag: str = "odd_row" if row_index % 2 else "even_row"
            self.tree.insert("", "end", values=values, tags=(row_tag,))

        self._status_var.set(
            f"Showing {len(df):,} simulated listing(s) for '{make}'. "
            "Click 'Show Price vs Mileage Plot' to visualise."
        )
    # ------------------------------------------------------------------
    # UI state helper
    # ------------------------------------------------------------------

    def _set_ui_busy(self, busy: bool) -> None:
        """
        Toggle the interactive controls between their active and locked states.

        Args:
            busy (bool): True while a data operation is in-progress;
                         False once the operation completes or fails.
        """
        combobox_state: str = "disabled" if busy else "readonly"
        button_state: str = "disabled" if busy else "normal"

        self.make_combobox.configure(state=combobox_state)
        self.fetch_button.configure(state=button_state)

        # While busy, always disable the plot button.
        # When no longer busy, restore it only if valid data is cached.
        if busy:
            self.plot_button.configure(state="disabled")
        elif self.current_data is not None and not self.current_data.empty:
            self.plot_button.configure(state="normal")

        # Update the cursor to communicate a blocking operation to the user
        self.configure(cursor="watch" if busy else "")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    app = CarAnalysisApp()
    app.mainloop()