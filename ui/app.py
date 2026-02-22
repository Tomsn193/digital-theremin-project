"""
AD-HTC Fuel-Enhanced Gas Cycle – GUI Application
Tkinter-based UI with:
  • Cycle schematic canvas (interactive state-point labels)
  • Input parameter panel (all CycleParameters editable)
  • 'Analyze' button → generates h-s and T-Q̇ charts + report
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import threading
from pathlib import Path
import sys, os

# Add project root to path so sub-modules import correctly
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from core.thermodynamics import CycleParameters, solve_cycle
from reports.charts import save_all_charts
from reports.report_gen import save_text_report, save_pdf_report


# ─────────────────────────────────────────────────────────────────
# Colours & fonts
# ─────────────────────────────────────────────────────────────────
BG        = "#F0F4F8"
PANEL_BG  = "#FFFFFF"
ACCENT    = "#2E3A87"
ORANGE    = "#E07B39"
GREEN     = "#27AE60"
FONT_H1   = ("Segoe UI", 14, "bold")
FONT_H2   = ("Segoe UI", 10, "bold")
FONT_BODY = ("Segoe UI", 9)
FONT_MONO = ("Courier New", 8)


# ─────────────────────────────────────────────────────────────────
# Schematic canvas
# ─────────────────────────────────────────────────────────────────
SCHEMATIC = """
  ┌──── COMPRESSOR ────────────────── TURBINE ────┐
  │                                               │
  1 ──→ C ──→ 2 ──→[COMBUSTOR]──→ 3 ──→ T ──→ 4  │
                                         ↓       │
                                    [HTC BOILER]  │
                                         ↓       │
                                    Steam Rankine │
                                    A→B→C→D→A    │
  └────────────────────────────────────────────────┘
"""


def draw_schematic(canvas: tk.Canvas, results=None):
    """Draw an SVG-style schematic of the AD-HTC cycle on a Tkinter Canvas."""
    canvas.delete("all")
    W = int(canvas["width"])
    H = int(canvas["height"])

    # Background
    canvas.create_rectangle(0, 0, W, H, fill="#EEF2FF", outline="")

    # Title
    canvas.create_text(W//2, 18, text="AD-HTC Fuel-Enhanced Gas Cycle  –  Schematic",
                        font=("Segoe UI", 10, "bold"), fill=ACCENT)

    # --- Gas cycle boxes ---
    bw, bh = 80, 40

    def box(cx, cy, label, sublabel="", color=ACCENT):
        x0, y0 = cx - bw//2, cy - bh//2
        canvas.create_rectangle(x0, y0, x0+bw, y0+bh,
                                 fill=color, outline="white", width=2)
        canvas.create_text(cx, cy - 6, text=label, font=("Segoe UI", 9, "bold"), fill="white")
        if sublabel:
            canvas.create_text(cx, cy + 8, text=sublabel, font=("Segoe UI", 7), fill="#DDDDFF")

    def arrow(x1, y1, x2, y2, color="#444444", label=""):
        canvas.create_line(x1, y1, x2, y2, arrow=tk.LAST,
                           fill=color, width=2, arrowshape=(10,12,4))
        if label:
            mx, my = (x1+x2)//2, (y1+y2)//2
            canvas.create_text(mx, my-10, text=label, font=FONT_MONO, fill=color)

    def sp_label(cx, cy, tag, T=None, P=None):
        """State-point circle label."""
        canvas.create_oval(cx-12, cy-12, cx+12, cy+12,
                           fill="white", outline=ACCENT, width=2)
        canvas.create_text(cx, cy, text=tag, font=("Segoe UI", 9, "bold"), fill=ACCENT)
        if T and P:
            tip = f"T={T:.0f}K\nP={P:.1f}kPa"
            canvas.create_text(cx, cy+20, text=tip, font=FONT_MONO, fill="#555555")

    # Coordinates
    y_gas = H // 3
    x_sp1 = 60;  x_comp = 140;  x_sp2 = 220
    x_comb = 310; x_sp3 = 400;  x_turb = 470;  x_sp4 = 545

    # Draw components
    box(x_comp, y_gas, "Compressor", "η_c", ACCENT)
    box(x_comb, y_gas, "Combustor", "AD-HTC", ORANGE)
    box(x_turb, y_gas, "Turbine", "η_t", GREEN)

    # State points
    sp_vals = {}
    if results:
        for i, st in enumerate(results.gas_states):
            sp_vals[i] = (st.T, st.P)

    for (xi, tag, idx) in [(x_sp1,"1",0),(x_sp2,"2",1),(x_sp3,"3",2),(x_sp4,"4",3)]:
        T, P = sp_vals.get(idx, (None, None))
        sp_label(xi, y_gas, tag, T, P)

    # Arrows: 1→Comp→2→Comb→3→Turb→4
    arrow(x_sp1+13, y_gas, x_comp-bw//2, y_gas, color=ACCENT, label="")
    arrow(x_comp+bw//2, y_gas, x_sp2-13, y_gas, color=ACCENT)
    arrow(x_sp2+13, y_gas, x_comb-bw//2, y_gas, color=ORANGE, label="q_in")
    arrow(x_comb+bw//2, y_gas, x_sp3-13, y_gas, color=ORANGE)
    arrow(x_sp3+13, y_gas, x_turb-bw//2, y_gas, color=GREEN, label="w_t")
    arrow(x_turb+bw//2, y_gas, x_sp4-13, y_gas, color=GREEN)

    # Exhaust → HTC Boiler (vertical down from state 4)
    y_htc = y_gas + 90
    arrow(x_sp4, y_gas+13, x_sp4, y_htc-13, color="#8E44AD", label="q_out")

    # HTC Boiler box
    bw2 = 110
    canvas.create_rectangle(x_sp4-bw2//2, y_htc-20, x_sp4+bw2//2, y_htc+20,
                             fill="#8E44AD", outline="white", width=2)
    canvas.create_text(x_sp4, y_htc, text="HTC Steam Boiler", font=("Segoe UI", 8, "bold"), fill="white")

    # Steam Rankine mini-cycle
    y_rank = y_htc + 70
    x_stA = W-160; x_stB = W-160; x_stC = x_sp4; x_stD = x_sp4

    # Steam state labels (ABCD)
    steam_xs = [x_stA, x_stB-40, x_stC-40, x_stC+40]
    steam_ys = [y_rank+30, y_rank-20, y_rank-20, y_rank+30]
    steam_tags = ["A", "B", "C", "D"]
    for (sx, sy, tag) in zip(steam_xs, steam_ys, steam_tags):
        canvas.create_oval(sx-10, sy-10, sx+10, sy+10,
                           fill="#D0E8FF", outline=ACCENT, width=1.5)
        canvas.create_text(sx, sy, text=tag, font=("Segoe UI", 8, "bold"), fill=ACCENT)

    # Steam labels
    canvas.create_text(x_sp4, y_htc+45,
                       text="Rankine: A(cond)→B(pump)→C(boiler)→D(turbine)",
                       font=FONT_MONO, fill="#8E44AD")

    # Return path 4→(exhaust→1 closed)
    y_ret = y_gas - 70
    canvas.create_line(x_sp4, y_gas-13, x_sp4, y_ret, x_sp1, y_ret, x_sp1, y_gas-13,
                       arrow=tk.LAST, fill="#AAAAAA", width=1.5, dash=(4,3))
    canvas.create_text((x_sp1+x_sp4)//2, y_ret-10, text="Heat rejection / exhaust",
                       font=FONT_MONO, fill="#888888")

    # KPI overlay if results available
    if results:
        r = results
        kpi_text = (f"η_gas={r.eta_thermal_gas*100:.1f}%  "
                    f"η_steam={r.eta_thermal_steam*100:.1f}%  "
                    f"η_comb={r.eta_combined*100:.1f}%  "
                    f"W_net={r.w_net_gas:.1f} kJ/kg")
        canvas.create_rectangle(5, H-25, W-5, H-5, fill="#2E3A87", outline="")
        canvas.create_text(W//2, H-15, text=kpi_text,
                           font=("Segoe UI", 9, "bold"), fill="white")


# ─────────────────────────────────────────────────────────────────
# Main Application Window
# ─────────────────────────────────────────────────────────────────
class ADHTCApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("AD-HTC Fuel-Enhanced Gas Cycle Analyzer")
        self.configure(bg=BG)
        self.geometry("1100x720")
        self.resizable(True, True)

        self._results = None
        self._params  = None
        self._out_dir = Path.home() / "AD_HTC_Output"

        self._build_ui()

    # ── UI construction ───────────────────────────────────────────
    def _build_ui(self):
        # Top title bar
        title_bar = tk.Frame(self, bg=ACCENT, height=45)
        title_bar.pack(side=tk.TOP, fill=tk.X)
        tk.Label(title_bar, text="  AD-HTC Fuel-Enhanced Gas Cycle  |  Process Flow Analyzer",
                 font=FONT_H1, bg=ACCENT, fg="white").pack(side=tk.LEFT, padx=10, pady=8)

        # Main pane
        pane = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        pane.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        # ── Left: input panel ─────────────────────────────────────
        left_frame = tk.Frame(pane, bg=PANEL_BG, width=290)
        pane.add(left_frame, weight=0)

        tk.Label(left_frame, text="Input Parameters", font=FONT_H2,
                 bg=PANEL_BG, fg=ACCENT).pack(anchor="w", padx=10, pady=(10,2))

        scroll_frame = self._scrollable(left_frame)
        scroll_frame.pack(fill=tk.BOTH, expand=True)

        self._entries = {}
        self._add_section(scroll_frame, "── Gas Cycle ─────────────────")
        self._add_field(scroll_frame, "T1",  "Comp. inlet temp [K]",   300.0)
        self._add_field(scroll_frame, "P1",  "Comp. inlet press [kPa]",101.325)
        self._add_field(scroll_frame, "r_p", "Pressure ratio",          10.0)
        self._add_field(scroll_frame, "T3",  "Turbine inlet temp [K]", 1400.0)
        self._add_field(scroll_frame, "eta_c","Comp. isen. eff.",        0.85)
        self._add_field(scroll_frame, "eta_t","Turb. isen. eff.",        0.88)
        self._add_field(scroll_frame, "eta_comb","Combustion eff.",      0.98)
        self._add_field(scroll_frame, "LHV", "Fuel LHV [kJ/kg]",      43000.0)
        self._add_field(scroll_frame, "fuel_enhancement","AD boost factor",1.0)

        self._add_section(scroll_frame, "── HTC Steam Cycle ───────────")
        self._add_field(scroll_frame, "T_boil","Boiler temp [K]",       473.15)
        self._add_field(scroll_frame, "P_boil","Boiler press [kPa]",    1555.0)
        self._add_field(scroll_frame, "T_cond","Condenser temp [K]",    313.15)
        self._add_field(scroll_frame, "P_cond","Condenser press [kPa]",   7.384)
        self._add_field(scroll_frame, "eta_pump","Pump isen. eff.",       0.80)
        self._add_field(scroll_frame, "eta_turbine_steam","Steam turb. eff.",0.85)
        self._add_field(scroll_frame, "m_steam","Steam flow [kg/s]",      1.0)

        # Buttons
        btn_frame = tk.Frame(left_frame, bg=PANEL_BG)
        btn_frame.pack(fill=tk.X, padx=10, pady=6)

        self.analyze_btn = tk.Button(btn_frame, text="▶  Analyze",
                                     command=self._on_analyze,
                                     font=("Segoe UI", 11, "bold"),
                                     bg=GREEN, fg="white",
                                     activebackground="#1E8449",
                                     relief=tk.FLAT, padx=12, pady=6)
        self.analyze_btn.pack(fill=tk.X, pady=(0,4))

        tk.Button(btn_frame, text="📄  Save Report",
                  command=self._on_save_report,
                  font=FONT_BODY, bg=ACCENT, fg="white",
                  relief=tk.FLAT, padx=8, pady=4).pack(fill=tk.X, pady=2)

        tk.Button(btn_frame, text="📊  Open Charts Folder",
                  command=self._on_open_folder,
                  font=FONT_BODY, bg="#555555", fg="white",
                  relief=tk.FLAT, padx=8, pady=4).pack(fill=tk.X, pady=2)

        # Status bar at bottom of left panel
        self.status_var = tk.StringVar(value="Ready")
        tk.Label(left_frame, textvariable=self.status_var,
                 font=FONT_MONO, bg=PANEL_BG, fg="#666666",
                 wraplength=270, justify=tk.LEFT).pack(padx=10, pady=(0,8), anchor="w")

        # ── Right: tabs (schematic + results) ─────────────────────
        right_frame = tk.Frame(pane, bg=BG)
        pane.add(right_frame, weight=1)

        self.tabs = ttk.Notebook(right_frame)
        self.tabs.pack(fill=tk.BOTH, expand=True)

        # Tab 1: Schematic
        tab_schematic = tk.Frame(self.tabs, bg=BG)
        self.tabs.add(tab_schematic, text="  Schematic  ")
        self.canvas = tk.Canvas(tab_schematic, bg="#EEF2FF",
                                width=700, height=420, highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        draw_schematic(self.canvas)

        # Tab 2: Results table
        tab_results = tk.Frame(self.tabs, bg=BG)
        self.tabs.add(tab_results, text="  Results  ")
        self.results_text = tk.Text(tab_results, font=FONT_MONO, bg="#1E1E2E", fg="#CCFFCC",
                                    wrap=tk.NONE, state=tk.DISABLED)
        sb_y = ttk.Scrollbar(tab_results, orient=tk.VERTICAL, command=self.results_text.yview)
        sb_x = ttk.Scrollbar(tab_results, orient=tk.HORIZONTAL, command=self.results_text.xview)
        self.results_text.configure(yscrollcommand=sb_y.set, xscrollcommand=sb_x.set)
        sb_y.pack(side=tk.RIGHT, fill=tk.Y)
        sb_x.pack(side=tk.BOTTOM, fill=tk.X)
        self.results_text.pack(fill=tk.BOTH, expand=True)

    # ── Helpers ───────────────────────────────────────────────────
    def _scrollable(self, parent):
        container = tk.Frame(parent, bg=PANEL_BG)
        canvas = tk.Canvas(container, bg=PANEL_BG, highlightthickness=0)
        scrollbar = ttk.Scrollbar(container, orient=tk.VERTICAL, command=canvas.yview)
        inner = tk.Frame(canvas, bg=PANEL_BG)
        inner.bind("<Configure>",
                   lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        canvas.bind("<MouseWheel>",
                    lambda e: canvas.yview_scroll(int(-1*(e.delta/120)), "units"))
        return inner

    def _add_section(self, parent, text):
        tk.Label(parent, text=text, font=("Segoe UI", 8, "bold"),
                 bg=PANEL_BG, fg=ACCENT).pack(anchor="w", padx=8, pady=(8,0))

    def _add_field(self, parent, key, label, default):
        row = tk.Frame(parent, bg=PANEL_BG)
        row.pack(fill=tk.X, padx=8, pady=2)
        tk.Label(row, text=label, font=FONT_BODY, bg=PANEL_BG, width=22,
                 anchor="w").pack(side=tk.LEFT)
        var = tk.StringVar(value=str(default))
        entry = tk.Entry(row, textvariable=var, font=FONT_BODY, width=10,
                         relief=tk.FLAT, bg="#F0F4FF",
                         highlightbackground=ACCENT, highlightthickness=1)
        entry.pack(side=tk.LEFT, padx=(4,0))
        self._entries[key] = var

    def _read_params(self) -> CycleParameters:
        def v(key): return float(self._entries[key].get())
        return CycleParameters(
            T1=v("T1"), P1=v("P1"), r_p=v("r_p"), T3=v("T3"),
            eta_c=v("eta_c"), eta_t=v("eta_t"), eta_comb=v("eta_comb"),
            LHV=v("LHV"), fuel_enhancement=v("fuel_enhancement"),
            T_boil=v("T_boil"), P_boil=v("P_boil"),
            T_cond=v("T_cond"), P_cond=v("P_cond"),
            eta_pump=v("eta_pump"), eta_turbine_steam=v("eta_turbine_steam"),
            m_steam=v("m_steam"),
        )

    # ── Event handlers ────────────────────────────────────────────
    def _on_analyze(self):
        try:
            params = self._read_params()
        except ValueError as e:
            messagebox.showerror("Input Error", f"Invalid input:\n{e}")
            return

        self.analyze_btn.config(state=tk.DISABLED, text="⏳  Running...")
        self.status_var.set("Solving cycle…")

        def run():
            try:
                results = solve_cycle(params)
                self._results = results
                self._params  = params

                # Generate charts
                self._out_dir.mkdir(parents=True, exist_ok=True)
                chart_paths = save_all_charts(results, params, self._out_dir)

                # Update UI
                self.after(0, lambda: self._update_display(results, params, chart_paths))
            except Exception as e:
                self.after(0, lambda: self._show_error(str(e)))

        threading.Thread(target=run, daemon=True).start()

    def _update_display(self, results, params, chart_paths):
        from reports.report_gen import build_text_report
        # Update schematic
        self.canvas.after(0, lambda: draw_schematic(self.canvas, results))

        # Update results text
        text = build_text_report(results, params)
        self.results_text.config(state=tk.NORMAL)
        self.results_text.delete(1.0, tk.END)
        self.results_text.insert(tk.END, text)
        self.results_text.config(state=tk.DISABLED)

        self.tabs.select(0)  # show schematic
        self.analyze_btn.config(state=tk.NORMAL, text="▶  Analyze")
        self.status_var.set(
            f"✓ Done!  η_combined={results.eta_combined*100:.1f}%\n"
            f"Charts saved to:\n{self._out_dir}"
        )

        # Switch to results tab automatically
        self.tabs.select(1)

    def _show_error(self, msg):
        self.analyze_btn.config(state=tk.NORMAL, text="▶  Analyze")
        self.status_var.set(f"Error: {msg}")
        messagebox.showerror("Error", msg)

    def _on_save_report(self):
        if not self._results:
            messagebox.showinfo("No Results", "Run 'Analyze' first.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF Report", "*.pdf"), ("Text Report", "*.txt")],
            initialfile="AD_HTC_Report",
        )
        if path:
            p = Path(path)
            chart_paths = {
                "hs_chart": self._out_dir / "hs_chart.png",
                "thdot_chart": self._out_dir / "thdot_chart.png",
            }
            if p.suffix.lower() == ".pdf":
                saved = save_pdf_report(self._results, self._params, p, chart_paths)
            else:
                saved = save_text_report(self._results, self._params, p)
            messagebox.showinfo("Saved", f"Report saved to:\n{saved}")

    def _on_open_folder(self):
        import subprocess, platform
        folder = str(self._out_dir)
        if platform.system() == "Windows":
            os.startfile(folder)
        elif platform.system() == "Darwin":
            subprocess.run(["open", folder])
        else:
            subprocess.run(["xdg-open", folder])


# ─────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = ADHTCApp()
    app.mainloop()
