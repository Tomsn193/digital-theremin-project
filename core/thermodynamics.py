"""
AD-HTC Fuel-Enhanced Gas Cycle - Core Thermodynamic Engine
Computes state points for the gas cycle and HTC steam cycle.
"""

import numpy as np
from dataclasses import dataclass, field
from typing import List, Optional


# ── Gas properties (ideal gas approximations) ──────────────────────────────
R_AIR   = 0.287   # kJ/(kg·K)
CP_AIR  = 1.005   # kJ/(kg·K)
CV_AIR  = 0.718   # kJ/(kg·K)
GAMMA   = CP_AIR / CV_AIR  # ~1.4

# Steam / water properties (simplified IAPWS approximations)
CP_WATER = 4.186   # kJ/(kg·K)
H_FG_100 = 2257.0  # kJ/kg  latent heat at 100°C / 1 atm (approx)


@dataclass
class GasStatePoint:
    """A single state point in the gas cycle."""
    label: str
    T: float = 0.0   # Temperature [K]
    P: float = 0.0   # Pressure [kPa]
    h: float = 0.0   # Specific enthalpy [kJ/kg]  (ref: 0 at 0 K, h = Cp*T for ideal gas)
    s: float = 0.0   # Specific entropy [kJ/(kg·K)] (relative)
    v: float = 0.0   # Specific volume [m³/kg]


@dataclass
class SteamStatePoint:
    """A single state point in the HTC steam cycle."""
    label: str
    T: float = 0.0   # Temperature [K]
    P: float = 0.0   # Pressure [kPa]
    h: float = 0.0   # Specific enthalpy [kJ/kg]
    s: float = 0.0   # Specific entropy [kJ/(kg·K)]
    x: Optional[float] = None  # Quality (0-1, None if superheated/compressed)


@dataclass
class CycleParameters:
    """User-tunable input parameters for the AD-HTC cycle."""
    # --- Gas cycle parameters ---
    T1: float = 300.0      # Compressor inlet temperature [K]
    P1: float = 101.325    # Compressor inlet pressure [kPa]
    r_p: float = 10.0      # Pressure ratio (compressor)
    T3: float = 1400.0     # Turbine inlet temperature [K]  (after combustion)
    eta_c: float = 0.85    # Isentropic efficiency – compressor
    eta_t: float = 0.88    # Isentropic efficiency – turbine
    eta_comb: float = 0.98 # Combustion efficiency
    LHV: float = 43000.0   # Fuel lower heating value [kJ/kg]  (e.g. natural gas ≈ 50 MJ/kg)

    # --- HTC (Heat-to-Cycle) steam parameters ---
    T_boil: float = 473.15    # Boiler temperature [K]  (~200 °C)
    P_boil: float = 1555.0    # Boiler pressure [kPa]   (~15.5 bar)
    T_cond: float = 313.15    # Condenser temperature [K] (~40 °C)
    P_cond: float = 7.384     # Condenser pressure [kPa]  (sat. at 40°C, approx)
    eta_pump: float = 0.80    # Pump isentropic efficiency
    eta_turbine_steam: float = 0.85  # Steam turbine isentropic efficiency
    m_steam: float = 1.0      # Steam mass flow rate [kg/s]

    # --- Fuel enhancement factor ---
    fuel_enhancement: float = 1.0  # Multiplier on heat addition (AD boost)


@dataclass
class CycleResults:
    """Output: all state points, performance metrics."""
    gas_states: List[GasStatePoint] = field(default_factory=list)
    steam_states: List[SteamStatePoint] = field(default_factory=list)

    # Gas cycle KPIs
    w_compressor: float = 0.0
    w_turbine: float = 0.0
    w_net_gas: float = 0.0
    q_in: float = 0.0
    q_out: float = 0.0
    eta_thermal_gas: float = 0.0
    back_work_ratio: float = 0.0
    fuel_air_ratio: float = 0.0

    # Steam / HTC KPIs
    w_pump: float = 0.0
    w_turbine_steam: float = 0.0
    w_net_steam: float = 0.0
    q_boiler: float = 0.0
    q_condenser: float = 0.0
    eta_thermal_steam: float = 0.0

    # Combined
    eta_combined: float = 0.0
    q_total_in: float = 0.0
    w_total_net: float = 0.0


# ── Ideal-gas entropy helper ────────────────────────────────────────────────
# s(T,P) = Cp*ln(T/T_ref) - R*ln(P/P_ref)
T_REF = 300.0   # K
P_REF = 101.325 # kPa

def _s_gas(T, P):
    return CP_AIR * np.log(T / T_REF) - R_AIR * np.log(P / P_REF)


# ── Steam helpers (simplified Clausius-Clapeyron / linear sat. curve) ──────
# These provide good engineering approximations without iapws dependency.
def _T_sat(P_kPa):
    """Saturation temperature [K] from pressure [kPa] – Antoine-like fit."""
    # Antoine equation approximation valid 10–10000 kPa
    # log10(P_bar) = A - B/(T - C),  A=8.07131 B=1730.63 C=233.426 (°C, mmHg) 
    # Simplified: use Clausius-Clapeyron linearised around 100°C
    P_bar = P_kPa / 100.0
    # Empirical: T_sat(K) = 373.15 + 28.0 * log(P_bar)  (rough, ±5K in 0.1–100 bar)
    return 373.15 + 28.0 * np.log(max(P_bar, 1e-6))


def _h_fg(T_K):
    """Latent heat of vaporisation [kJ/kg] at temperature T."""
    T_C = T_K - 273.15
    # Watson correlation: h_fg reduces to 0 at Tc=374.14°C
    h_fg = H_FG_100 * ((374.14 - T_C) / (374.14 - 100.0)) ** 0.38
    return max(h_fg, 0.0)


def _h_f(T_K):
    """Saturated liquid enthalpy [kJ/kg]."""
    return CP_WATER * (T_K - 273.15)   # ref: 0 at 0°C


def _h_g(T_K):
    """Saturated vapour enthalpy [kJ/kg]."""
    return _h_f(T_K) + _h_fg(T_K)


def _s_f(T_K):
    """Saturated liquid entropy [kJ/(kg·K)]."""
    return CP_WATER * np.log(T_K / 273.15)


def _s_fg(T_K):
    """Entropy of vaporisation [kJ/(kg·K)]."""
    return _h_fg(T_K) / T_K


def _s_g(T_K):
    return _s_f(T_K) + _s_fg(T_K)


def _s_superheat(T_K, P_kPa, T_sat_K):
    """Superheated steam entropy – approximate."""
    # s_superheat ≈ s_g(T_sat) + Cp_steam * ln(T/T_sat)
    Cp_steam = 1.872   # kJ/(kg·K) – approximate
    return _s_g(T_sat_K) + Cp_steam * np.log(T_K / T_sat_K)


def _h_superheat(T_K, T_sat_K):
    Cp_steam = 1.872
    return _h_g(T_sat_K) + Cp_steam * (T_K - T_sat_K)


# ══════════════════════════════════════════════════════════════════════════
#  MAIN SOLVER
# ══════════════════════════════════════════════════════════════════════════

def solve_cycle(params: CycleParameters) -> CycleResults:
    """
    Solve the AD-HTC Fuel-Enhanced Gas Cycle.

    Gas cycle topology (Brayton-based with fuel enhancement):
        1 → 2s → 2  : Isentropic / actual compression
        2  → 3      : Constant-pressure heat addition (combustion + AD fuel boost)
        3  → 4s → 4 : Isentropic / actual expansion (turbine)
        4  → 1      : Constant-pressure heat rejection (→ HTC boiler)

    HTC Steam Cycle (Rankine):
        A → B       : Pump (compressed liquid)
        B → C       : Boiler (heat from gas cycle exhaust)
        C → D       : Steam turbine
        D → A       : Condenser
    """
    res = CycleResults()
    p = params

    # ── 1. Gas Cycle State Points ──────────────────────────────────────────
    # State 1: Compressor inlet
    T1, P1 = p.T1, p.P1
    h1 = CP_AIR * T1
    s1 = _s_gas(T1, P1)
    v1 = R_AIR * T1 / P1
    st1 = GasStatePoint("1 (Comp. Inlet)", T1, P1, h1, s1, v1)

    # State 2s: Isentropic compression
    P2 = P1 * p.r_p
    T2s = T1 * (p.r_p) ** ((GAMMA - 1) / GAMMA)
    h2s = CP_AIR * T2s

    # State 2: Actual compression
    w_comp_ideal = h2s - h1
    w_comp_actual = w_comp_ideal / p.eta_c
    h2 = h1 + w_comp_actual
    T2 = h2 / CP_AIR
    s2 = _s_gas(T2, P2)
    v2 = R_AIR * T2 / P2
    st2 = GasStatePoint("2 (Comp. Exit)", T2, P2, h2, s2, v2)

    # State 3: After combustion (heat addition with fuel enhancement)
    P3 = P2
    T3 = p.T3
    h3 = CP_AIR * T3 * p.fuel_enhancement
    # Cap T3 so h3 = Cp*T3_eff
    T3_eff = h3 / CP_AIR
    h3 = CP_AIR * T3_eff
    q_in = (h3 - h2) / p.eta_comb
    f = q_in / (p.LHV)   # fuel-air ratio
    s3 = _s_gas(T3_eff, P3)
    v3 = R_AIR * T3_eff / P3
    st3 = GasStatePoint("3 (Turbine Inlet)", T3_eff, P3, h3, s3, v3)

    # State 4s: Isentropic expansion
    P4 = P1
    T4s = T3_eff / (p.r_p) ** ((GAMMA - 1) / GAMMA)
    h4s = CP_AIR * T4s

    # State 4: Actual expansion
    w_turb_ideal = h3 - h4s
    w_turb_actual = w_turb_ideal * p.eta_t
    h4 = h3 - w_turb_actual
    T4 = h4 / CP_AIR
    s4 = _s_gas(T4, P4)
    v4 = R_AIR * T4 / P4
    st4 = GasStatePoint("4 (Turbine Exit)", T4, P4, h4, s4, v4)

    q_out_gas = h4 - h1   # heat rejected from gas cycle

    # Gas cycle KPIs
    res.w_compressor = w_comp_actual
    res.w_turbine = w_turb_actual
    res.w_net_gas = w_turb_actual - w_comp_actual
    res.q_in = q_in
    res.q_out = q_out_gas
    res.eta_thermal_gas = res.w_net_gas / q_in if q_in > 0 else 0
    res.back_work_ratio = w_comp_actual / w_turb_actual if w_turb_actual > 0 else 0
    res.fuel_air_ratio = f

    res.gas_states = [st1, st2, st3, st4]

    # ── 2. HTC Steam Cycle (Rankine) ──────────────────────────────────────
    # The gas cycle exhaust (state 4) provides heat to the boiler.
    # Boiler absorbs heat at T_boil / P_boil.
    T_boil = p.T_boil
    P_boil = p.P_boil
    T_cond = p.T_cond
    P_cond = p.P_cond

    T_sat_boil = _T_sat(P_boil)
    T_sat_cond = _T_sat(P_cond)

    # State A: Condenser exit (saturated liquid)
    h_A = _h_f(T_sat_cond)
    s_A = _s_f(T_sat_cond)
    stA = SteamStatePoint("A (Cond. Exit)", T_sat_cond, P_cond, h_A, s_A, x=0.0)

    # State B: Pump exit (compressed liquid, isentropic)
    v_f_cond = 0.001   # m³/kg (approx for liquid water)
    w_pump_ideal = v_f_cond * (P_boil - P_cond)   # kJ/kg
    w_pump_actual = w_pump_ideal / p.eta_pump
    h_B = h_A + w_pump_actual
    T_B = T_sat_cond + w_pump_actual / CP_WATER
    s_B = s_A   # approx (incompressible)
    stB = SteamStatePoint("B (Pump Exit)", T_B, P_boil, h_B, s_B)

    # State C: Boiler exit – superheated if T_boil > T_sat_boil
    if T_boil >= T_sat_boil:
        h_C = _h_superheat(T_boil, T_sat_boil)
        s_C = _s_superheat(T_boil, P_boil, T_sat_boil)
        x_C = None
    else:
        # Wet steam
        x_C = max(0.0, (T_boil - T_sat_cond) / (T_sat_boil - T_sat_cond))
        h_C = _h_f(T_sat_boil) + x_C * _h_fg(T_sat_boil)
        s_C = _s_f(T_sat_boil) + x_C * _s_fg(T_sat_boil)
    stC = SteamStatePoint("C (Boiler Exit)", T_boil, P_boil, h_C, s_C, x=x_C)

    # State D: Steam turbine exit (isentropic then actual)
    # Isentropic: s_Ds = s_C at P_cond
    s_Ds = s_C
    s_f_c = _s_f(T_sat_cond)
    s_g_c = _s_g(T_sat_cond)
    if s_Ds < s_g_c:
        x_Ds = (s_Ds - s_f_c) / _s_fg(T_sat_cond)
        x_Ds = np.clip(x_Ds, 0.0, 1.0)
        h_Ds = _h_f(T_sat_cond) + x_Ds * _h_fg(T_sat_cond)
    else:
        h_Ds = h_C   # shouldn't happen

    w_turb_steam_ideal = h_C - h_Ds
    w_turb_steam_actual = w_turb_steam_ideal * p.eta_turbine_steam
    h_D = h_C - w_turb_steam_actual
    x_D = (h_D - _h_f(T_sat_cond)) / _h_fg(T_sat_cond)
    x_D = np.clip(x_D, 0.0, 1.0)
    s_D = _s_f(T_sat_cond) + x_D * _s_fg(T_sat_cond)
    stD = SteamStatePoint("D (Turb. Exit)", T_sat_cond, P_cond, h_D, s_D, x=x_D)

    q_boiler   = h_C - h_B    # kJ/kg steam
    q_cond     = h_D - h_A    # kJ/kg steam (rejected)
    w_net_steam = w_turb_steam_actual - w_pump_actual

    res.w_pump = w_pump_actual
    res.w_turbine_steam = w_turb_steam_actual
    res.w_net_steam = w_net_steam * p.m_steam
    res.q_boiler = q_boiler * p.m_steam
    res.q_condenser = q_cond * p.m_steam
    res.eta_thermal_steam = w_net_steam / q_boiler if q_boiler > 0 else 0

    res.steam_states = [stA, stB, stC, stD]

    # ── 3. Combined cycle ─────────────────────────────────────────────────
    res.q_total_in = res.q_in + res.q_boiler
    res.w_total_net = res.w_net_gas + res.w_net_steam
    res.eta_combined = res.w_total_net / res.q_total_in if res.q_total_in > 0 else 0

    return res
