"""Independently reconstruct the equivalent attitude and check the full error quaternion."""
import csv
import json
import math
import statistics
import sys
from pathlib import Path

import cairo

GOAL = (1., 0., 0., 0.)  # xyzw


def product(a, b):
    x, y, z, w = a
    i, j, k, s = b
    return (w*i + x*s + z*j - y*k, w*j + y*s + x*k - z*i,
            w*k + z*s + y*i - x*j, w*s - x*i - y*j - z*k)


def inverse(q):
    return (-q[0], -q[1], -q[2], q[3])


def angle(a, b):
    d = product(a, inverse(b))
    return math.degrees(2 * math.atan2(math.sqrt(sum(v*v for v in d[:3])), abs(d[3])))


def series(out, case):
    rows = list(csv.DictReader((out/(case+".csv")).open()))
    h = math.radians(15 if case == "offset30" else 0)
    bias = (0., 0., math.sin(h), math.cos(h))
    data = []
    for index, row in enumerate(rows):
        r = {key: float(value) for key, value in row.items()}
        if not all(map(math.isfinite, r.values())) or abs(index*.1-r["t"]) > 1e-7:
            raise ValueError("nonfinite or noncontiguous sample")
        if r["est_valid"] != 1 or r["st_valid"] != 1:
            raise ValueError("expected continuously valid Star Tracker in this controlled geometry")
        def quat(prefix):
            q = tuple(r[prefix+"_"+axis] for axis in "xyzw")
            if abs(sum(v*v for v in q)-1) > 1e-6:
                raise ValueError("non-unit quaternion "+prefix)
            return q
        estimated = quat("est")
        displayed = product(estimated, bias)
        control = quat("err")
        residual = angle(product(GOAL, inverse(displayed)), control)
        if residual > 1e-6:
            raise ValueError(f"control error mismatch at {r['t']}: {residual}")
        # A body-fixed unit vector moves only under rotation transverse to that vector.
        body_error = product(GOAL, inverse(quat("body")))
        def axis_separation(i, j):
            sine_half = math.hypot(body_error[i], body_error[j]) / math.sqrt(sum(v*v for v in body_error))
            return math.degrees(2 * math.asin(min(1., sine_half)))
        data.append(dict(body_x_axis_error_deg=axis_separation(1, 2),
                         body_z_axis_error_deg=axis_separation(0, 1), t=r["t"], equivalent_estimate_error_deg=angle(GOAL, displayed),
                         body_error_deg=angle(GOAL, quat("body")),
                         controller_error_deg=angle((0,0,0,1), control),
                         sensor_to_nominal_estimate_deg=angle(quat("st"), estimated),
                         equivalence_residual_deg=residual, wheel_z_command_nm=r["wheel_cmd_z"],
                         wheel_z_previous_applied_nm=r["prev_trq_z"], wheel_z_momentum_nms=r["wheel_h_z"]))
    if len(data) != 1201:
        raise ValueError("incomplete run")
    with (out/(case+"-metrics.csv")).open("w") as stream:
        writer = csv.DictWriter(stream, data[0])
        writer.writeheader()
        writer.writerows(data)
    return data


def plot(out, cases, step_at=None, filename="pointing.png"):
    canvas = cairo.ImageSurface(cairo.FORMAT_ARGB32, 900, 540)
    ctx = cairo.Context(canvas)
    ctx.set_source_rgb(1, 1, 1)
    ctx.paint()
    def label(x, y, s, size=14):
        ctx.set_source_rgb(.12, .16, .2)
        ctx.set_font_size(size)
        ctx.move_to(x, y)
        ctx.show_text(s)
    label(70, 30, "Attitude error relative to the intended target (degrees)", 20)
    for panel, (case, data) in enumerate(cases.items()):
        left, top, width, height = 80, 77+panel*215, 780, 153
        label(left, top-13, "Normal" if case == "normal" else "+30 deg equivalent feedback condition", 17)
        for v in (0, 10, 20, 30):
            y = top+height-height*v/35
            label(left-32, y+4, str(v))
            ctx.set_source_rgb(.83,.85,.88)
            ctx.move_to(left, y); ctx.line_to(left+width, y); ctx.stroke()
        for v in (0,30,60,90,120):
            label(left+width*v/120-7, top+height+17, str(v))
        if case != "normal" and step_at is not None:
            x = left + width * step_at / 120
            ctx.set_source_rgb(.35,.35,.35)
            ctx.set_dash([4,4]); ctx.move_to(x,top); ctx.line_to(x,top+height); ctx.stroke(); ctx.set_dash([])
            label(x+5,top+14,f"Reference step ({step_at} s)",12)
        for key, color in (("body_error_deg", (.72,.20,.10)), ("controller_error_deg", (.08,.37,.62))):
            ctx.set_source_rgb(*color)
            ctx.set_line_width(1.8)
            for i, row in enumerate(data):
                pos = (left+width*row["t"]/120, top+height-height*row[key]/35)
                (ctx.line_to if i else ctx.move_to)(*pos)
            ctx.stroke()
    label(390, 485, "Simulation time (s)")
    for x, color, title in [(180,(.72,.20,.10),"42 body to target"),(390,(.08,.37,.62),"Controller error magnitude")]:
        ctx.set_source_rgb(*color); ctx.rectangle(x,510,27,3); ctx.fill()
        label(x+36,516,title)
    canvas.write_to_png(str(out/filename))


def main(out):
    cases = {case: series(out, case) for case in ("normal", "offset30")}
    if any(cases[case][0]["body_error_deg"] > 1e-9 for case in cases):
        raise ValueError("initial attitude mismatch")
    summary = {}
    for case, data in cases.items():
        tail = [r for r in data if r["t"] >= 100]
        summary[case] = dict(valid_samples=len(data), final_window_s=[100,120],
            final_window_body_median_deg=statistics.median(r["body_error_deg"] for r in tail),
            final_window_controller_median_deg=statistics.median(r["controller_error_deg"] for r in tail),
            final_body_deg=data[-1]["body_error_deg"],
            final_window_body_x_axis_median_deg=statistics.median(r["body_x_axis_error_deg"] for r in tail),
            final_window_body_z_axis_median_deg=statistics.median(r["body_z_axis_error_deg"] for r in tail),
            peak_applied_wheel_z_nm=max(abs(r["wheel_z_previous_applied_nm"]) for r in data),
            peak_wheel_z_momentum_nms=max(abs(r["wheel_z_momentum_nms"]) for r in data),
            peak_sensor_to_nominal_estimate_deg=max(r["sensor_to_nominal_estimate_deg"] for r in data),
            max_equivalence_residual_deg=max(r["equivalence_residual_deg"] for r in data))
    (out/"summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False)+"\n")
    plot(out, cases)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
