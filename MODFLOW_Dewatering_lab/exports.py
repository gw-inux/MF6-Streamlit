"""Portable numerical results and exact MODFLOW inputs. No web service required."""

import io
import json
import zipfile
from dataclasses import asdict

import numpy as np
import pandas as pd

from .model import LPS, VERSION, analytical, diagnostics, pumping


def well_frame(c, g, points, run):
    layers = np.zeros((len(points), c.nlay))
    for (lay, i, j), value, label in pumping(c, g, points, run.net):
        layers[int(label[1:]) - 1, lay] = -value / LPS
    records = []
    for idx, ((x, y, w), (i, j)) in enumerate(zip(points, g.wells(c, points))):
        records.append(
            dict(
                ID=f"W{idx + 1:02}",
                x_m=x,
                y_m=y,
                initial_Q_L_s=w,
                cell_x_m=g.x[j],
                cell_y_m=g.y[i],
                Q_L_s=layers[idx].sum(),
                head_L1_m=run.heads[0, i, j],
                **{f"Q_L{k + 1}_L_s": v for k, v in enumerate(layers[idx])},
            )
        )
    return pd.DataFrame(records)


def archive(c, g, points, base, pit, wells, trace):
    out = io.BytesIO()
    d = diagnostics(c, g, wells, base)
    meta = {
        "version": VERSION,
        "case": asdict(c),
        "wells_xy_design_rates_L_s": points,
        "target_head_m": c.target,
        "model_top_m": c.ground,
        "base_at_pit_centroid_m": c.pit_base,
        "pit_centroid_xy_m": list(g.poly.centroid.coords[0]),
        "regional_head_at_centroid_m": c.h0,
        "unpumped_head_nearest_centroid_cell_m": float(base.heads[0][g.cell(*g.poly.centroid.coords[0])]),
        "design_area_m2": g.poly.area,
        "grid_area_m2": float(g.area[g.pit].sum()),
        "west_CHD_m": float(g.bhead[0, 0]),
        "east_CHD_m": float(g.bhead[0, -1]),
        "pit_floor_m": c.floor,
        "analytical": analytical(c, points),
        "Qpit_L_s": pit.net,
        "Qwells_L_s": wells.net,
        "critical_xy_m": d["critical"],
        "min_clearance_m": d["clearance"],
        "min_margin_m": d["minimum"],
        "unmet_area_m2": d["area"],
        "above_floor_m2": d["wet"],
        "drawdown_observer_m": d["offsite"] if c.observe else None,
        "obs_cell_xy_m": [g.x[g.obs[1]], g.y[g.obs[0]]] if c.observe else None,
        "budget_L_s_in_out": {s.kind: s.budget for s in (base, pit, wells)},
        "discrepancy_pct": {s.kind: s.error for s in (base, pit, wells)},
    }
    x, y = np.meshgrid(g.x, g.y)
    i, j = np.where(g.active)

    def grab(a):
        return a[i, j]

    table = {
        "row": i + 1,
        "column": j + 1,
        "x_m": grab(x),
        "y_m": grab(y),
        "area_m2": grab(g.area),
        "pit": grab(g.pit),
        "outer_chd": grab(g.outer),
        "regional_plane_m": grab(g.bhead),
        "surface_m": grab(np.where(g.pit, c.floor, c.ground)),
        "top_minus_head_m": grab(d["top"]),
        "depth_m": grab(d["depth"]),
        "margin_m": grab(d["margin"]),
        "drawdown_m": grab(d["drawdown"]),
    }
    for k in range(c.nlay):
        table[f"K_L{k + 1}_m_s"] = grab(g.k[k])
        table[f"base_z_L{k + 1}_m"] = grab(g.bot[k])
        for r in [base, pit, wells]:
            table[f"h_{r.kind}_L{k + 1}_m"] = grab(r.heads[k])
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("pit_vertices.csv", pd.DataFrame(c.vertices, columns=["x_m", "y_m"]).to_csv(index=False))
        z.writestr("case.json", json.dumps(meta, indent=2, allow_nan=False, default=float))
        z.writestr("wells.csv", well_frame(c, g, points, wells).to_csv(index=False, float_format="%.10g"))
        z.writestr("cells.csv", pd.DataFrame(table).to_csv(index=False, float_format="%.10g"))
        if trace:
            z.writestr(
                "search.csv", pd.DataFrame(trace, columns=["Q_L_s", "minimum_margin_m"]).to_csv(index=False)
            )
        for r in (base, pit, wells):
            with zipfile.ZipFile(io.BytesIO(r.inputs)) as deck:
                for file in deck.namelist():
                    z.writestr(r.kind + "/" + file, deck.read(file))
            z.writestr(r.kind + "/run.log", r.log)
        z.writestr(
            "README.txt",
            """MWW01 | MODFLOW 6
Run mf6 from each directory to reproduce that independent steady state.
base = no pumping, pit = target CHD, wells = WEL with pit CHD removed.
All runs retain WEST and EAST CHD. The north and south edges are closed.
DIS origin at SW grid corner, x east, y north, domain centred at (0,0).
All elevations in m using the chosen common datum. K in m/s in
case.json and cells.csv, m/d in NPF. Pumping is positive L/s in tables,
negative m3/d in WEL. Budget IN,OUT are relative to the aquifer.
depth = local surface - h_wells_L1. margin = target - h_wells_L1 inside pit.
Full unexcavated flow domain. Floor is used as a check surface only.
Zellindizes ab 1. Vorzeichen der Reserve = Zielwasserstand minus Grundwasserstand.
Negative Reserve bedeutet, dass das Absenkungsziel verfehlt wird.
""",
        )
    return out.getvalue()
