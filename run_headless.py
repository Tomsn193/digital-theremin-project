"""
AD-HTC Headless Runner — use this when no display is available.
Runs the full thermodynamic solve, saves charts and a text report.

Usage:
    python run_headless.py
    python run_headless.py --out ./results  --r_p 12 --T3 1500
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core.thermodynamics import CycleParameters, solve_cycle
from reports.charts import save_all_charts
from reports.report_gen import build_text_report, save_text_report, save_pdf_report


def main():
    parser = argparse.ArgumentParser(description="AD-HTC Cycle headless solver")
    parser.add_argument("--out",  default="./output", help="Output directory")
    parser.add_argument("--T1",   type=float, default=300.0)
    parser.add_argument("--P1",   type=float, default=101.325)
    parser.add_argument("--r_p",  type=float, default=10.0)
    parser.add_argument("--T3",   type=float, default=1400.0)
    parser.add_argument("--eta_c",type=float, default=0.85)
    parser.add_argument("--eta_t",type=float, default=0.88)
    parser.add_argument("--AD",   type=float, default=1.0, dest="fuel_enhancement")
    parser.add_argument("--T_boil",type=float,default=473.15)
    parser.add_argument("--P_boil",type=float,default=1555.0)
    parser.add_argument("--pdf",  action="store_true", help="Also generate PDF (needs reportlab)")
    args = parser.parse_args()

    params = CycleParameters(
        T1=args.T1, P1=args.P1, r_p=args.r_p, T3=args.T3,
        eta_c=args.eta_c, eta_t=args.eta_t,
        fuel_enhancement=args.fuel_enhancement,
        T_boil=args.T_boil, P_boil=args.P_boil,
    )

    print("[1/3] Solving cycle …")
    results = solve_cycle(params)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    print("[2/3] Generating charts …")
    chart_paths = save_all_charts(results, params, out_dir)
    for name, path in chart_paths.items():
        print(f"      {name}: {path}")

    print("[3/3] Writing report …")
    txt_path = out_dir / "AD_HTC_Report.txt"
    save_text_report(results, params, txt_path)
    print(f"      Text report: {txt_path}")

    if args.pdf:
        pdf_path = out_dir / "AD_HTC_Report.pdf"
        saved = save_pdf_report(results, params, pdf_path, chart_paths)
        print(f"      PDF report:  {saved}")

    # Print summary to console
    print()
    print(build_text_report(results, params))


if __name__ == "__main__":
    main()
