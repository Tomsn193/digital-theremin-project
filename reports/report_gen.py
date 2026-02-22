"""
Report generator for the AD-HTC Fuel-Enhanced Gas Cycle project.
Produces a structured text/markdown report and optionally a PDF via reportlab.
"""

from pathlib import Path
from datetime import datetime
from typing import Optional

from core.thermodynamics import CycleResults, CycleParameters


def _hr(char="─", n=60):
    return char * n


def build_text_report(results: CycleResults, params: CycleParameters) -> str:
    """Return a formatted plain-text / markdown report string."""
    r = results
    p = params
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    lines = [
        "=" * 64,
        "  AD-HTC FUEL-ENHANCED GAS CYCLE — PROCESS FLOW ANALYSIS",
        f"  Generated: {now}",
        "=" * 64,
        "",
        "── INPUT PARAMETERS ──────────────────────────────────────────",
        f"  Compressor inlet temperature    T1  = {p.T1:.2f}  K",
        f"  Compressor inlet pressure       P1  = {p.P1:.3f} kPa",
        f"  Pressure ratio                  r_p = {p.r_p:.2f}",
        f"  Turbine inlet temperature       T3  = {p.T3:.2f}  K",
        f"  Compressor isentropic eff.      η_c = {p.eta_c:.3f}",
        f"  Turbine isentropic eff.         η_t = {p.eta_t:.3f}",
        f"  Combustion efficiency           η_b = {p.eta_comb:.3f}",
        f"  Fuel LHV                        LHV = {p.LHV:.0f} kJ/kg",
        f"  Fuel enhancement factor         AD  = {p.fuel_enhancement:.3f}",
        "",
        f"  Boiler temperature  T_boil = {p.T_boil:.2f} K  ({p.T_boil-273.15:.1f} °C)",
        f"  Boiler pressure     P_boil = {p.P_boil:.2f} kPa",
        f"  Condenser temp      T_cond = {p.T_cond:.2f} K  ({p.T_cond-273.15:.1f} °C)",
        f"  Condenser pressure  P_cond = {p.P_cond:.3f} kPa",
        f"  Steam mass flow     ṁ      = {p.m_steam:.3f} kg/s",
        "",
        "── GAS CYCLE STATE POINTS ────────────────────────────────────",
        f"  {'Label':<22} {'T [K]':>9} {'P [kPa]':>10} {'h [kJ/kg]':>12} {'s [kJ/kg·K]':>14} {'v [m³/kg]':>11}",
        "  " + _hr("-", 78),
    ]

    for st in r.gas_states:
        lines.append(
            f"  {st.label:<22} {st.T:>9.2f} {st.P:>10.3f} {st.h:>12.2f} {st.s:>14.5f} {st.v:>11.5f}"
        )

    lines += [
        "",
        "── GAS CYCLE PERFORMANCE ─────────────────────────────────────",
        f"  Compressor work       w_c    = {r.w_compressor:>10.3f}  kJ/kg",
        f"  Turbine work          w_t    = {r.w_turbine:>10.3f}  kJ/kg",
        f"  Net work output       w_net  = {r.w_net_gas:>10.3f}  kJ/kg",
        f"  Heat input            q_in   = {r.q_in:>10.3f}  kJ/kg",
        f"  Heat rejected         q_out  = {r.q_out:>10.3f}  kJ/kg",
        f"  Thermal efficiency    η_th   = {r.eta_thermal_gas*100:>10.2f}  %",
        f"  Back-work ratio       BWR    = {r.back_work_ratio*100:>10.2f}  %",
        f"  Fuel-air ratio        f      = {r.fuel_air_ratio:>10.5f}",
        "",
        "── HTC STEAM CYCLE STATE POINTS ──────────────────────────────",
        f"  {'Label':<22} {'T [K]':>9} {'P [kPa]':>10} {'h [kJ/kg]':>12} {'s [kJ/kg·K]':>14} {'x':>6}",
        "  " + _hr("-", 73),
    ]

    for st in r.steam_states:
        x_str = f"{st.x:.3f}" if st.x is not None else " s/h "
        lines.append(
            f"  {st.label:<22} {st.T:>9.2f} {st.P:>10.3f} {st.h:>12.2f} {st.s:>14.5f} {x_str:>6}"
        )

    lines += [
        "",
        "── HTC STEAM CYCLE PERFORMANCE ───────────────────────────────",
        f"  Pump work             w_pump  = {r.w_pump:>10.4f}  kJ/kg",
        f"  Steam turbine work    w_turb  = {r.w_turbine_steam:>10.4f}  kJ/kg",
        f"  Net steam work        Ẇ_net   = {r.w_net_steam:>10.4f}  kW",
        f"  Boiler heat input     Q̇_boil  = {r.q_boiler:>10.4f}  kW",
        f"  Condenser heat rej.   Q̇_cond  = {r.q_condenser:>10.4f}  kW",
        f"  Steam cycle eff.      η_steam = {r.eta_thermal_steam*100:>10.2f}  %",
        "",
        "── COMBINED CYCLE SUMMARY ────────────────────────────────────",
        f"  Total heat input      Q̇_total = {r.q_total_in:>10.3f}  kJ (per kg gas)",
        f"  Total net work        Ẇ_total = {r.w_total_net:>10.3f}  kJ (per kg gas)",
        f"  Combined efficiency   η_comb  = {r.eta_combined*100:>10.2f}  %",
        "",
        "=" * 64,
        "  END OF REPORT",
        "=" * 64,
    ]
    return "\n".join(lines)


def save_text_report(results: CycleResults,
                     params: CycleParameters,
                     out_path: Path) -> Path:
    text = build_text_report(results, params)
    out_path.write_text(text, encoding="utf-8")
    return out_path


def save_pdf_report(results: CycleResults,
                    params: CycleParameters,
                    out_path: Path,
                    chart_paths: Optional[dict] = None) -> Path:
    """
    Generate a PDF report using reportlab (if available).
    Falls back to saving plain text if reportlab is not installed.
    """
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import inch
        from reportlab.lib import colors
        from reportlab.platypus import (
            SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, HRFlowable
        )
        from reportlab.lib.enums import TA_LEFT, TA_CENTER

        doc = SimpleDocTemplate(str(out_path), pagesize=letter,
                                leftMargin=0.9*inch, rightMargin=0.9*inch,
                                topMargin=1*inch, bottomMargin=1*inch)
        styles = getSampleStyleSheet()
        BLUE = colors.HexColor("#2E3A87")
        ORANGE = colors.HexColor("#E07B39")

        title_style = ParagraphStyle("Title", parent=styles["Title"],
                                     textColor=BLUE, fontSize=16, spaceAfter=6)
        h2_style = ParagraphStyle("H2", parent=styles["Heading2"],
                                  textColor=ORANGE, fontSize=12, spaceBefore=10, spaceAfter=4)
        mono_style = ParagraphStyle("Mono", parent=styles["Normal"],
                                    fontName="Courier", fontSize=8, leading=11)
        normal = styles["Normal"]

        story = []

        story.append(Paragraph("AD-HTC Fuel-Enhanced Gas Cycle", title_style))
        story.append(Paragraph("Process Flow Analysis Report", styles["Heading2"]))
        story.append(HRFlowable(width="100%", thickness=1, color=BLUE))
        story.append(Spacer(1, 0.15*inch))

        # ── Input parameters table ──
        story.append(Paragraph("Input Parameters", h2_style))
        p = params
        inp_data = [
            ["Parameter", "Symbol", "Value", "Unit"],
            ["Comp. inlet temperature", "T₁", f"{p.T1:.2f}", "K"],
            ["Comp. inlet pressure", "P₁", f"{p.P1:.3f}", "kPa"],
            ["Pressure ratio", "rₚ", f"{p.r_p:.2f}", "—"],
            ["Turbine inlet temperature", "T₃", f"{p.T3:.2f}", "K"],
            ["Comp. isentropic eff.", "η_c", f"{p.eta_c:.3f}", "—"],
            ["Turbine isentropic eff.", "η_t", f"{p.eta_t:.3f}", "—"],
            ["Combustion efficiency", "η_b", f"{p.eta_comb:.3f}", "—"],
            ["Fuel LHV", "LHV", f"{p.LHV:.0f}", "kJ/kg"],
            ["AD fuel enhancement", "AD", f"{p.fuel_enhancement:.3f}", "—"],
            ["Boiler temperature", "T_boil", f"{p.T_boil:.2f}", "K"],
            ["Boiler pressure", "P_boil", f"{p.P_boil:.2f}", "kPa"],
            ["Condenser temperature", "T_cond", f"{p.T_cond:.2f}", "K"],
            ["Steam mass flow", "ṁ", f"{p.m_steam:.3f}", "kg/s"],
        ]
        ts = TableStyle([
            ("BACKGROUND", (0,0), (-1,0), BLUE),
            ("TEXTCOLOR",  (0,0), (-1,0), colors.white),
            ("FONTNAME",   (0,0), (-1,0), "Helvetica-Bold"),
            ("FONTSIZE",   (0,0), (-1,-1), 8),
            ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.HexColor("#F5F5F5"), colors.white]),
            ("GRID", (0,0), (-1,-1), 0.3, colors.grey),
            ("LEFTPADDING",  (0,0), (-1,-1), 5),
            ("RIGHTPADDING", (0,0), (-1,-1), 5),
        ])
        t = Table(inp_data, colWidths=[2.5*inch, 1*inch, 1.1*inch, 0.9*inch])
        t.setStyle(ts)
        story.append(t)
        story.append(Spacer(1, 0.15*inch))

        # ── Gas state points ──
        story.append(Paragraph("Gas Cycle State Points", h2_style))
        gs_data = [["State", "T [K]", "P [kPa]", "h [kJ/kg]", "s [kJ/kg·K]", "v [m³/kg]"]]
        for st in results.gas_states:
            gs_data.append([st.label, f"{st.T:.2f}", f"{st.P:.3f}",
                            f"{st.h:.2f}", f"{st.s:.5f}", f"{st.v:.5f}"])
        gt = Table(gs_data, colWidths=[1.8*inch, 0.9*inch, 0.9*inch, 1*inch, 1.1*inch, 0.9*inch])
        gt.setStyle(ts)
        story.append(gt)
        story.append(Spacer(1, 0.1*inch))

        # ── Gas cycle KPIs ──
        story.append(Paragraph("Gas Cycle Performance", h2_style))
        r = results
        kpi_data = [
            ["KPI", "Value", "Unit"],
            ["Compressor work", f"{r.w_compressor:.3f}", "kJ/kg"],
            ["Turbine work", f"{r.w_turbine:.3f}", "kJ/kg"],
            ["Net work", f"{r.w_net_gas:.3f}", "kJ/kg"],
            ["Heat input q_in", f"{r.q_in:.3f}", "kJ/kg"],
            ["Thermal efficiency", f"{r.eta_thermal_gas*100:.2f}", "%"],
            ["Back-work ratio", f"{r.back_work_ratio*100:.2f}", "%"],
            ["Fuel-air ratio", f"{r.fuel_air_ratio:.5f}", "—"],
        ]
        kt = Table(kpi_data, colWidths=[2.5*inch, 1.5*inch, 1.5*inch])
        kt.setStyle(ts)
        story.append(kt)
        story.append(Spacer(1, 0.1*inch))

        # ── Steam state points ──
        story.append(Paragraph("HTC Steam Cycle State Points", h2_style))
        ss_data = [["State", "T [K]", "P [kPa]", "h [kJ/kg]", "s [kJ/kg·K]", "x"]]
        for st in results.steam_states:
            x_str = f"{st.x:.3f}" if st.x is not None else "s/h"
            ss_data.append([st.label, f"{st.T:.2f}", f"{st.P:.3f}",
                            f"{st.h:.2f}", f"{st.s:.5f}", x_str])
        sst = Table(ss_data, colWidths=[1.8*inch, 0.9*inch, 0.9*inch, 1*inch, 1.1*inch, 0.6*inch])
        sst.setStyle(ts)
        story.append(sst)
        story.append(Spacer(1, 0.1*inch))

        # ── Combined KPIs ──
        story.append(Paragraph("Combined Cycle Summary", h2_style))
        comb = [
            ["Metric", "Value", "Unit"],
            ["Steam cycle efficiency", f"{r.eta_thermal_steam*100:.2f}", "%"],
            ["Combined efficiency", f"{r.eta_combined*100:.2f}", "%"],
            ["Total net work", f"{r.w_total_net:.3f}", "kJ/kg"],
            ["Total heat input", f"{r.q_total_in:.3f}", "kJ/kg"],
        ]
        ct = Table(comb, colWidths=[2.5*inch, 1.5*inch, 1.5*inch])
        ct.setStyle(ts)
        story.append(ct)

        # ── Charts ──
        if chart_paths:
            story.append(Spacer(1, 0.2*inch))
            story.append(HRFlowable(width="100%", thickness=0.5, color=BLUE))

            if "hs_chart" in chart_paths and chart_paths["hs_chart"].exists():
                story.append(Paragraph("h – s Diagram (HTC Steam Cycle)", h2_style))
                story.append(Image(str(chart_paths["hs_chart"]),
                                   width=5*inch, height=4*inch, hAlign="CENTER"))
                story.append(Spacer(1, 0.1*inch))

            if "thdot_chart" in chart_paths and chart_paths["thdot_chart"].exists():
                story.append(Paragraph("T – Q̇ Diagram (Gas Cycle Heat Exchange)", h2_style))
                story.append(Image(str(chart_paths["thdot_chart"]),
                                   width=6*inch, height=3*inch, hAlign="CENTER"))

        doc.build(story)
        return out_path

    except ImportError:
        # Fall back to text report
        txt_path = out_path.with_suffix(".txt")
        save_text_report(results, params, txt_path)
        return txt_path
