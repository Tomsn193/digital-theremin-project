"""
Reports & Charts for AD-HTC Cycle
- h-s (Mollier) diagram for the HTC steam cycle
- T-Ḣ (Temperature vs Heat Transfer Rate) diagram for gas cycle processes
"""

import numpy as np
import matplotlib
matplotlib.use("Agg")   # headless backend
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from pathlib import Path
from typing import Optional

from core.thermodynamics import (
    CycleResults, CycleParameters,
    _h_f, _h_g, _h_fg, _s_f, _s_g, _s_fg,
    _T_sat, _h_superheat, _s_superheat,
    CP_AIR,
)


# ─────────────────────────────────────────────────────────────────
# Colour palette
# ─────────────────────────────────────────────────────────────────
GAS_COLOR    = "#E07B39"   # warm orange
STEAM_COLOR  = "#2E86AB"   # steel blue
DOME_COLOR   = "#6D6875"   # muted purple
GRID_COLOR   = "#CCCCCC"

FIG_SIZE_WIDE = (10, 5)
FIG_SIZE_SQ   = (7, 6)


def _saturation_dome(P_min=1.0, P_max=22120.0, n=200):
    """Return s_f, s_g, h_f, h_g arrays along the saturation dome."""
    P_arr = np.logspace(np.log10(P_min), np.log10(P_max), n)
    T_arr = np.array([_T_sat(P) for P in P_arr])

    s_f_arr = np.array([_s_f(T) for T in T_arr])
    s_g_arr = np.array([_s_g(T) for T in T_arr])
    h_f_arr = np.array([_h_f(T) for T in T_arr])
    h_g_arr = np.array([_h_g(T) for T in T_arr])
    return s_f_arr, s_g_arr, h_f_arr, h_g_arr, T_arr


def plot_hs_chart(results: CycleResults,
                  params: CycleParameters,
                  save_path: Optional[Path] = None) -> plt.Figure:
    """
    Plot the h-s (Mollier) diagram for the HTC steam Rankine cycle.
    Shows the saturation dome, the four state points (A→B→C→D),
    and isobars for the boiler and condenser pressures.
    """
    fig, ax = plt.subplots(figsize=FIG_SIZE_SQ)

    # --- Saturation dome ---
    s_f, s_g, h_f, h_g, T_dome = _saturation_dome()
    # Left branch (f) + right branch (g) → closed dome
    s_dome = np.concatenate([s_f, s_g[::-1]])
    h_dome = np.concatenate([h_f, h_g[::-1]])
    ax.fill(s_dome, h_dome, alpha=0.08, color=DOME_COLOR)
    ax.plot(s_f, h_f, color=DOME_COLOR, lw=1.5, label="Sat. liquid (f)")
    ax.plot(s_g, h_g, color=DOME_COLOR, lw=1.5, linestyle="--", label="Sat. vapour (g)")

    # --- Isobar at boiler pressure (P_boil) ---
    T_sat_boil = _T_sat(params.P_boil)
    T_sat_cond = _T_sat(params.P_cond)
    # From saturated liquid at P_boil to superheated at T_boil
    T_range = np.linspace(T_sat_boil, params.T_boil + 50, 60)
    s_isobar = [_s_superheat(T, params.P_boil, T_sat_boil) for T in T_range]
    h_isobar = [_h_superheat(T, T_sat_boil) for T in T_range]
    # Pre-sat part (compressed liquid → sat liquid)
    ax.plot(s_isobar, h_isobar, color=STEAM_COLOR, lw=0.7, alpha=0.4, label=f"Isobar {params.P_boil:.0f} kPa")

    # --- State points ---
    sts = results.steam_states  # A, B, C, D
    labels = [st.label.split()[0] for st in sts]  # A, B, C, D
    s_pts = [st.s for st in sts]
    h_pts = [st.h for st in sts]

    # Draw cycle path A→B→C→D→A
    path_s = s_pts + [s_pts[0]]
    path_h = h_pts + [h_pts[0]]

    # Segments with distinct styles
    # A→B (pump): nearly vertical
    ax.annotate("", xy=(s_pts[1], h_pts[1]), xytext=(s_pts[0], h_pts[0]),
                arrowprops=dict(arrowstyle="->", color=STEAM_COLOR, lw=1.8))
    # B→C (boiler)
    ax.annotate("", xy=(s_pts[2], h_pts[2]), xytext=(s_pts[1], h_pts[1]),
                arrowprops=dict(arrowstyle="->", color="#E07B39", lw=1.8))
    # C→D (turbine)
    ax.annotate("", xy=(s_pts[3], h_pts[3]), xytext=(s_pts[2], h_pts[2]),
                arrowprops=dict(arrowstyle="->", color="#27AE60", lw=1.8))
    # D→A (condenser)
    ax.annotate("", xy=(s_pts[0], h_pts[0]), xytext=(s_pts[3], h_pts[3]),
                arrowprops=dict(arrowstyle="->", color="#8E44AD", lw=1.8))

    # Scatter + labels
    ax.scatter(s_pts, h_pts, color="navy", s=60, zorder=5)
    offsets = [(-0.05, -80), (0.02, -80), (0.02, 40), (-0.05, 40)]
    for (sl, hl, lab, (ds, dh)) in zip(s_pts, h_pts, labels, offsets):
        ax.text(sl + ds, hl + dh, lab, fontsize=11, fontweight="bold", color="navy")

    # State-point info box
    info = "\n".join([
        f"{st.label.split('(')[0].strip()}: h={st.h:.1f} kJ/kg, s={st.s:.4f} kJ/kg·K"
        for st in sts
    ])
    ax.text(0.01, 0.01, info, transform=ax.transAxes,
            fontsize=7, family="monospace",
            verticalalignment="bottom",
            bbox=dict(boxstyle="round,pad=0.3", facecolor="lightyellow", alpha=0.8))

    # --- Annotations ---
    ax.set_xlabel("Specific entropy  s  [kJ / (kg·K)]", fontsize=11)
    ax.set_ylabel("Specific enthalpy  h  [kJ / kg]", fontsize=11)
    ax.set_title("h – s (Mollier) Diagram  |  HTC Steam Rankine Cycle", fontsize=13, fontweight="bold")

    legend_elements = [
        mpatches.Patch(facecolor=STEAM_COLOR, label="Pump (A→B)"),
        mpatches.Patch(facecolor="#E07B39", label="Boiler (B→C)"),
        mpatches.Patch(facecolor="#27AE60", label="Steam Turbine (C→D)"),
        mpatches.Patch(facecolor="#8E44AD", label="Condenser (D→A)"),
    ]
    ax.legend(handles=legend_elements, loc="upper left", fontsize=8)
    ax.grid(True, color=GRID_COLOR, linestyle="--", alpha=0.6)
    fig.tight_layout()

    if save_path:
        fig.savefig(save_path, dpi=150, bbox_inches="tight")
    return fig


def plot_t_hdot_chart(results: CycleResults,
                      params: CycleParameters,
                      save_path: Optional[Path] = None) -> plt.Figure:
    """
    Plot the T-Ḣ (Temperature vs. cumulative heat transfer rate) diagram
    for the gas cycle processes governed by the AD-HTC cycle.

    X-axis: cumulative heat transfer Ḣ = ṁ·Δh  [kW per unit mass flow]
    Y-axis: Temperature [K]
    """
    fig, ax = plt.subplots(figsize=FIG_SIZE_WIDE)

    gs = results.gas_states   # [1, 2, 3, 4]
    T = [st.T for st in gs]
    h = [st.h for st in gs]

    # --- Process segments ---
    # Compression 1→2  (work input, no heat – show as dotted)
    # Heat addition 2→3  (combustion, shown as red)
    # Expansion 3→4  (turbine, dotted)
    # Heat rejection 4→1  (to HTC boiler, shown as blue)

    # Cumulative Ḣ for heat-exchange processes only (2→3 and 4→1)
    # 2→3: Q_in starts at 0, ends at q_in
    n = 50
    h_23 = np.linspace(h[1], h[2], n)
    T_23 = h_23 / CP_AIR  # ideal gas: h = Cp*T

    h_41 = np.linspace(h[3], h[0], n)
    T_41 = h_41 / CP_AIR

    # Map to cumulative heat axis
    Q_comb = np.linspace(0, results.q_in, n)
    Q_rej  = np.linspace(results.q_in, results.q_in + results.q_out, n)

    # Plot heat addition (combustion chamber) 2→3
    ax.plot(Q_comb, T_23, color=GAS_COLOR, lw=2.5, label="Heat Addition (2→3, Combustion)")
    ax.fill_between(Q_comb, T_23, alpha=0.15, color=GAS_COLOR)

    # Plot heat rejection (exhaust → HTC boiler) 4→1
    ax.plot(Q_rej, T_41, color=STEAM_COLOR, lw=2.5, label="Heat Rejection (4→1, Exhaust)")
    ax.fill_between(Q_rej, T_41, alpha=0.15, color=STEAM_COLOR)

    # Mark state points
    state_Q = [0, results.q_in, results.q_in + results.q_out]
    state_T = [T[1], T[2], T[0]]
    state_lbl = ["2", "3", "1/4"]
    ax.scatter(state_Q[:2], state_T[:2], color=GAS_COLOR, s=70, zorder=5)
    ax.scatter([state_Q[2]], [state_T[2]], color=STEAM_COLOR, s=70, zorder=5)
    for (q, t, lb) in zip(state_Q, state_T, state_lbl):
        ax.text(q, t + 15, lb, fontsize=11, fontweight="bold", ha="center")

    # Annotate steam boiler inlet/outlet temperatures
    ax.axhline(params.T_boil, color=STEAM_COLOR, lw=0.8, linestyle=":", alpha=0.7,
               label=f"Steam boiler T = {params.T_boil:.0f} K")
    ax.text(results.q_in * 1.01, params.T_boil + 10,
            f"T_boil={params.T_boil:.0f}K", fontsize=8, color=STEAM_COLOR)

    # Efficiency annotation box
    txt = (
        f"η_gas   = {results.eta_thermal_gas*100:.1f} %\n"
        f"η_steam = {results.eta_thermal_steam*100:.1f} %\n"
        f"η_comb  = {results.eta_combined*100:.1f} %\n"
        f"W_net   = {results.w_net_gas:.1f} kJ/kg"
    )
    ax.text(0.97, 0.95, txt, transform=ax.transAxes,
            fontsize=9, family="monospace", va="top", ha="right",
            bbox=dict(boxstyle="round,pad=0.4", facecolor="lightyellow", alpha=0.85))

    ax.set_xlabel("Cumulative Heat Transfer Rate  Q̇  [kJ/kg]", fontsize=11)
    ax.set_ylabel("Temperature  T  [K]", fontsize=11)
    ax.set_title("T – Q̇  Diagram  |  AD-HTC Gas Cycle Heat Exchange Processes", fontsize=13, fontweight="bold")
    ax.legend(loc="upper center", fontsize=9)
    ax.grid(True, color=GRID_COLOR, linestyle="--", alpha=0.6)
    fig.tight_layout()

    if save_path:
        fig.savefig(save_path, dpi=150, bbox_inches="tight")
    return fig


def save_all_charts(results: CycleResults,
                    params: CycleParameters,
                    out_dir: Path) -> dict:
    """Generate and save both charts; return dict of {name: path}."""
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    hs_path = out_dir / "hs_chart.png"
    tq_path = out_dir / "thdot_chart.png"
    plot_hs_chart(results, params, save_path=hs_path)
    plot_t_hdot_chart(results, params, save_path=tq_path)
    paths["hs_chart"] = hs_path
    paths["thdot_chart"] = tq_path
    return paths
