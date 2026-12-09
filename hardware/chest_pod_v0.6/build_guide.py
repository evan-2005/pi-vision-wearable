"""LEGO-style build steps for the v0.6.1 chest pod, rendered from the real CAD.
Run from the chest_pod_v0.6 folder:  python build_guide.py [pdf_out]"""
import os, sys
sys.path.insert(0, os.getcwd())
import numpy as np
import cadquery as cq
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import check as C
import chestpod as P

V = cq.Vector
LIGHT = np.array([0.4, 0.5, 0.75]); LIGHT = LIGHT / np.linalg.norm(LIGHT)


# ---------------------------------------------------------------- fasteners (cq solids)
def screw(p, d, length, head="cap", r=1.5):
    """Screw with its head bearing face at p, shaft running along unit vector d."""
    p, d = np.array(p, float), np.array(d, float)
    s = cq.Solid.makeCylinder(r, length, V(*p), V(*d))
    if head == "cap":
        h = cq.Solid.makeCylinder(2.8, 3.0, V(*(p - 3.0 * d)), V(*d))
    elif head == "csk":
        h = cq.Solid.makeCone(3.3, r, 1.8, V(*p), V(*d))
    elif head == "pan":
        h = cq.Solid.makeCylinder(2.0, 1.4, V(*(p - 1.4 * d)), V(*d))
    else:  # 1/4-20 socket cap
        h = cq.Solid.makeCylinder(4.7, 6.0, V(*(p - 6.0 * d)), V(*d))
    return cq.Workplane().add(s.fuse(h))


def nut(p, d, af=5.5, t=2.4):
    w = cq.Workplane(cq.Plane(origin=V(*p), xDir=V(*np.cross(d, [0, 0, 1] if abs(d[2]) < 0.9 else [1, 0, 0])),
                              normal=V(*d)))
    return w.polygon(6, af / np.cos(np.pi / 6)).circle(1.5).extrude(t)


def washer(p, d):
    w = cq.Workplane(cq.Plane(origin=V(*p), xDir=V(1, 0, 0), normal=V(*d)))
    return w.circle(6.5).circle(3.3).extrude(1.0)


def mv(shape, v):
    return shape.translate(tuple(v))


# ---------------------------------------------------------------- the parts, as assembled
S = P.SCREW_X
head15, cam15 = P.place_head(C.head, 15), P.place_head(C.cam, 15)
zpt = C.zpb + P.CAM_H
m2 = [screw((cx, C.ypf - P.CAM_PCB_T, zpt - cz), (0, 1, 0), 6, "pan", 1.1) for cx, cz in P.CAM_HOLES]
nuts = [nut((s * S, P.Y_SPLIT - 9 - 1.2, z), np.array([0, 1, 0.0])) for s in (-1, 1) for z in P.PAD_Z]
cover_front = P.Y_FRONT
top_screws = [screw((s * S, cover_front - 3.0, P.PAD_Z[1]), (0, -1, 0), 16) for s in (-1, 1)]
dock_screws = [screw((s * S, P.DOCK_FRONT, P.PAD_Z[0]), (0, -1, 0), 25, "csk") for s in (-1, 1)]
hx0 = P.X_CAM - P.HX + 2.6
hinge = screw((hx0, P.AXIS_Y, P.AXIS_Z), (1, 0, 0), 40)
nyloc = nut((P.X_CAM + P.HX - 2.6, P.AXIS_Y, P.AXIS_Z), np.array([1.0, 0, 0]), t=3.0)
shoe_screws = [screw((s * P.RS_M3_PITCH / 2, P.DOCK_Y, P.RS_Z), (0, 1, 0), 6, "csk") for s in (-1, 1)]
ty = P.RS_BACK + sum(P.TRIPOD_SLOT) / 2
tripod = screw((0, ty, P.SHELF_BOT - 1.0), (0, 0, 1), 9.5, "quarter", 3.1)
twasher = washer((0, ty, P.SHELF_BOT - 1.0), (0, 0, 1))

COL = dict(tray="#c9c9c9", case="#2b2b2b", cover="#3d7dd8", head="#e8862a", cam="#2e9e4a",
           dock="#8a4fc4", shoe="#f0d020", rs="#6a6a6a", metal="#b8bcc4", nut="#9aa0a8", brass="#c08a3a")
_cache = {}


def M(shape):
    k = id(shape)
    if k not in _cache:
        _cache[k] = C.mesh(shape)
    return _cache[k]


# ---------------------------------------------------------------- drawing
def draw(ax, items, lim, view):
    """items: (shape, colour, offset, alpha). Old parts are drawn pale, new ones full colour."""
    tris, cols = [], []
    for shp, col, off, a in items:
        m = M(shp)
        v = m.vertices + np.asarray(off, float)
        sh = 0.45 + 0.55 * np.clip(m.face_normals @ LIGHT, 0, 1)
        rgb = np.outer(sh, matplotlib.colors.to_rgb(col))
        if a < 1:   # already-fitted parts: wash toward white
            rgb = rgb * 0.45 + 0.55
        tris.append(v[m.faces]); cols.append(np.c_[rgb, np.full(len(sh), 1.0)])
    pc = Poly3DCollection(np.concatenate(tris), edgecolor="none")
    pc.set_facecolor(np.concatenate(cols))
    ax.add_collection3d(pc)
    (x0, x1), (y0, y1), (z0, z1) = lim
    ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_zlim(z0, z1)
    ax.set_box_aspect((x1 - x0, y1 - y0, z1 - z0)); ax.view_init(*view); ax.axis("off")


def arrow(a, b):
    a, b = np.array(a, float), np.array(b, float)
    L = np.linalg.norm(b - a); d = (b - a) / L; hl = min(8.0, 0.4 * L)
    shaft = cq.Solid.makeCylinder(1.0, L - hl, V(*a), V(*d))
    tip = cq.Solid.makeCone(3.0, 0.0, hl, V(*(b - hl * d)), V(*d))
    return (cq.Workplane().add(shaft.fuse(tip)), "#e01818", (0, 0, 0), 1)


def tag(ax, p, text, col="k", size=12):
    ax.text(*p, text, fontsize=size, weight="bold", color=col, ha="center", va="center", zorder=60,
            bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=col, lw=1.2))


def bag(fig, entries):
    """LEGO-style parts box (top left): drawn fastener icons, counts, order-list numbers."""
    h = 0.075 * len(entries) + 0.03
    bx = fig.add_axes([0.02, 0.87 - h, 0.27, h]); bx.set_xlim(0, 10); bx.set_ylim(0, 10); bx.axis("off")
    bx.add_patch(plt.Rectangle((0, 0), 10, 10, fc="#fff6d8", ec="#c89b2a", lw=2))
    n = len(entries); step = 10 / (n + 0.3)
    for i, (kind, length, count, label) in enumerate(entries):
        y = 10 - step * (i + 0.75)
        L = min(length, 40) / 40 * 4.2
        if kind == "nut":
            bx.add_patch(plt.Polygon([(0.6, y - .45), (1.0, y - .7), (1.6, y - .7), (2.0, y - .45),
                                      (2.0, y + .45), (1.6, y + .7), (1.0, y + .7), (0.6, y + .45)],
                                     fc="#9aa0a8", ec="k"))
        elif kind == "washer":
            bx.add_patch(plt.Rectangle((0.6, y - .7), 0.25, 1.4, fc="#b8bcc4", ec="k"))
        elif kind == "part":
            bx.add_patch(plt.Rectangle((0.6, y - .5), 1.6, 1.0, fc=length, ec="k"))
        else:
            hw = {"csk": 0.35, "cap": 0.5, "pan": 0.3, "quarter": 0.6}[kind]
            if kind == "csk":
                bx.add_patch(plt.Polygon([(0.6, y - .55), (0.6 + hw, y - .2), (0.6 + hw, y + .2), (0.6, y + .55)],
                                         fc="#b8bcc4", ec="k"))
            else:
                bx.add_patch(plt.Rectangle((0.6, y - .55), hw, 1.1, fc="#b8bcc4", ec="k"))
            bx.add_patch(plt.Rectangle((0.6 + hw, y - .2), L, 0.4, fc="#b8bcc4", ec="k", hatch="////"))
        bx.text(5.3, y, f"{count}x", fontsize=17, weight="bold", va="center")
        num, txt = label.split(None, 1)
        bx.text(6.5, y + 0.9 / len(entries), f"#{num}", fontsize=12, weight="bold", va="center", color="#a06000")
        bx.text(6.5, y - 0.9 / len(entries), txt, fontsize=10.5, va="center")


def page(pdf, num, title, items, lim, view, bag_entries, notes, arrows=(), name=None):
    fig = plt.figure(figsize=(16.5, 11.7))
    ax = fig.add_axes([0.24, 0.14, 0.76, 0.74], projection="3d")
    draw(ax, list(items) + [arrow(a, b) for a, b in arrows], lim, view)
    fig.text(0.03, 0.93, str(num), fontsize=64, weight="bold", va="center")
    fig.text(0.10, 0.93, title, fontsize=19, weight="bold", va="center")
    if bag_entries:
        bag(fig, bag_entries)
    fig.text(0.03, 0.08, notes, fontsize=12.5, va="bottom", family="DejaVu Sans",
             bbox=dict(boxstyle="round,pad=0.6", fc="#f2f6ff", ec="#3d7dd8"))
    pdf.savefig(fig)
    if name:
        fig.savefig(os.path.join(P.OUT, f"build_step_{num}.png"), dpi=70)
    plt.close(fig)


OLD = 0.5   # alpha flag for already-fitted parts
FRONT = (18, 62)
POD = ((-55, 55), (-10, 120), (-25, 130))


def main(pdf_path):
    pdf = PdfPages(pdf_path)

    # ---- 0: what's in the box
    fig = plt.figure(figsize=(16.5, 11.7))
    fig.text(0.03, 0.94, "Chest pod v0.6.1: build guide", fontsize=26, weight="bold")
    fig.text(0.03, 0.905, "Printed parts are lettered A to E. Screws are numbered 1 to 9, the same as on the fastener order list.",
             fontsize=13)
    parts = [(C.tray, "tray", "A  tray (against your chest)"), (C.cover, "cover", "B  cover"),
             (C.head, "head", "C  camera head"), (C.dock, "dock", "D  RealSense dock"),
             (C.shoe, "shoe", "E  shoe (stays on the RealSense)")]
    for i, (shp, c, lab) in enumerate(parts):
        ax = fig.add_axes([0.01 + (i % 3) * 0.22, 0.47 - (i // 3) * 0.36, 0.22, 0.38], projection="3d")
        m = M(shp); lo, hi = m.bounds; pad = 4
        r = max(hi - lo) / 2 + pad; c0 = (lo + hi) / 2
        draw(ax, [(shp, COL[c], (0, 0, 0), 1)], [(c0[k] - r, c0[k] + r) for k in range(3)], FRONT)
        ax.set_title(lab, fontsize=13, weight="bold")
    bag_ax = fig.add_axes([0.64, 0.08, 0.35, 0.80]); bag_ax.axis("off")
    rows = ["1   2x  M3x16 cap screw", "2   2x  M3x25 countersunk", "3   1x  M3x40 cap screw (hinge)",
            "4   4x  M3 hex nut", "5   1x  M3 nyloc nut (hinge)", "6   2x  M3x6 countersunk (shoe)",
            "7   4x  M2x6 self-tapping (Pi camera)", "8   1x  1/4\"-20 x 3/8\" screw  (OPTIONAL, step 9)",
            "9   1x  1/4\" washer             (OPTIONAL, step 9)", "", "Also: Pi 5 in its case, Camera Module 3",
            "+ ribbon, RealSense D435i + USB cable,", "25 mm webbing strap"]
    bag_ax.text(0, 1, "Screws\n\n" + "\n".join(rows), fontsize=12, va="top", family="monospace")
    pdf.savefig(fig); fig.savefig(os.path.join(P.OUT, "build_step_0.png"), dpi=70); plt.close(fig)

    # ---- 1: shoe onto the RealSense (bench)
    page(pdf, 1, "Shoe (E) onto the back of the RealSense",
         [(C.rs_cam, COL["rs"], (0, 0, 0), 1), (C.shoe, COL["shoe"], (0, -25, 0), 1)]
         + [(s, COL["metal"], (0, -50, 0), 1) for s in shoe_screws],
         ((-50, 50), (P.RS_BACK - 70, P.RS_BACK + 30), (-20, 40)), (22, -55),
         [("csk", 6, 2, "6   M3x6 countersunk")],
         "Countersinks face you, the open end of the slot points DOWN.\n"
         "Tighten gently (0.4 Nm, finger-tight plus a little): the camera's threads are only 3 mm deep.\n"
         "Use 6 mm screws only. Longer ones bottom out in the camera.",
         arrows=[((s * 22.5, P.RS_BACK - 60, 10), (s * 22.5, P.RS_BACK - 30, 10)) for s in (-1, 1)],
         name=True)

    # ---- 2: Pi camera into the head
    hl = ((-25, 25), (C.ypf - 45, C.ypf + 20), (-20, 35))
    page(pdf, 2, "Camera Module 3 into the camera head (C)",
         [(C.head, COL["head"], (0, 0, 0), 1), (C.cam, COL["cam"], (0, -20, 0), 1)]
         + [(s, COL["metal"], (0, -35, 0), 1) for s in m2],
         hl, (20, -60),
         [("pan", 6, 4, "7   M2x6 self-tapping")],
         "Lens forward into the slot, ribbon connector at the BOTTOM.\n"
         "Screws go in from behind the board. Stop as soon as they are snug: they cut their own thread.\n"
         "Plug the ribbon into the camera now (from below).",
         arrows=[((0, C.ypf - 40, 5), (0, C.ypf - 12, 5))], name=True)

    # ---- 3: nuts into the tray
    page(pdf, 3, "4 nuts into the tray (A) pillar slots",
         [(C.tray, COL["tray"], (0, 0, 0), 1)]
         + [(n, COL["nut"], (np.sign(i - 1.5) * 18, 0, 0), 1) for i, n in enumerate(nuts)],
         ((-60, 60), (-10, 40), (-15, 75)), (20, 60),
         [("nut", 0, 4, "4   M3 hex nut")],
         "Push each nut sideways into the slot on the outside of the strap rail until it lines up with the hole.\n"
         "A dab of tape over the slot stops them falling out while you build.",
         arrows=[((s * (S + 18), P.Y_SPLIT - 10, z), (s * (S + 4), P.Y_SPLIT - 10, z))
                            for s in (-1, 1) for z in P.PAD_Z], name=True)

    # ---- 4: Pi into the tray
    page(pdf, 4, "Pi (in its case) into the tray, ports DOWN",
         [(C.tray, COL["tray"], (0, 0, 0), OLD)] + [(n, COL["nut"], (0, 0, 0), OLD) for n in nuts]
         + [(C.case, "#55585e", (0, 75, 0), 1)],
         ((-55, 55), (-10, 110), (-25, 110)), FRONT, None,
         "USB-A and Ethernet point DOWN through the open bottom. USB-C lines up with the window in the side wall.\n"
         "The bottom edge of the case sits on the 5 mm ledge. Lay the camera ribbon up the left side, folded flat.",
         arrows=[((0, 95, 100), (0, 45, 100))], name=True)

    # ---- 5: head into the cover ears
    cov_items = [(C.cover, COL["cover"], (0, 0, 0), 1)]
    page(pdf, 5, "Camera head between the cover (B) ears: hinge bolt",
         cov_items + [(head15, COL["head"], (0, 0, 18), 1), (cam15, COL["cam"], (0, 0, 18), 1),
                      (hinge, COL["metal"], (-30, 0, 18), 1), (nyloc, COL["nut"], (18, 0, 18), 1)],
         ((-70, 70), (0, 60), (60, 135)), (22, 40),
         [("cap", 40, 1, "3   M3x40 cap screw"), ("nut", 0, 1, "5   M3 nyloc nut")],
         "Ribbon runs BEHIND the bolt. Bolt head goes in from the ear nearer the MIDDLE of the pod; the nyloc nut\n"
         "sits in the hex pocket of the ear at the EDGE. Tighten until the head clicks between tilt steps but still turns by hand.\n"
         "The bolt tip sticks out about 2 mm: that is normal.",
         arrows=[((P.X_CAM - 60, P.AXIS_Y, P.AXIS_Z + 18), (P.X_CAM - 32, P.AXIS_Y, P.AXIS_Z + 18)),
                    ((P.X_CAM + 50, P.AXIS_Y, P.AXIS_Z + 18), (P.X_CAM + 34, P.AXIS_Y, P.AXIS_Z + 18))],
         name=True)

    # ---- 6: cover onto the tray
    old = [(C.tray, COL["tray"], (0, 0, 0), OLD), (C.case, COL["case"], (0, 0, 0), OLD)]
    page(pdf, 6, "Cover onto the tray, then the 2 top screws",
         old + [(C.cover, COL["cover"], (0, 40, 0), 1), (head15, COL["head"], (0, 40, 0), 1),
                (cam15, COL["cam"], (0, 40, 0), 1)]
         + [(s, COL["metal"], (0, 75, 0), 1) for s in top_screws],
         ((-55, 55), (-10, 130), (-25, 130)), FRONT,
         [("cap", 16, 2, "1   M3x16 cap screw")],
         "Slide the ribbon into the open slit at the top as the cover goes on. Screw the 2 TOP holes only.\n"
         "The 2 bottom holes get the longer screws in step 7, through the dock.",
         arrows=[((s * S, 120, P.PAD_Z[1]), (s * S, 85, P.PAD_Z[1])) for s in (-1, 1)],
         name=True)

    # ---- 7: dock onto the cover
    old = [(C.tray, COL["tray"], (0, 0, 0), OLD), (C.cover, COL["cover"], (0, 0, 0), OLD),
           (head15, COL["head"], (0, 0, 0), OLD), (cam15, COL["cam"], (0, 0, 0), OLD)] \
        + [(s, COL["metal"], (0, 0, 0), OLD) for s in top_screws]
    page(pdf, 7, "RealSense dock (D) onto the bottom of the cover",
         old + [(C.dock, COL["dock"], (0, 35, 0), 1)] + [(s, COL["metal"], (0, 70, 0), 1) for s in dock_screws],
         ((-55, 55), (-10, 130), (-25, 130)), FRONT,
         [("csk", 25, 2, "2   M3x25 countersunk")],
         "Cable clips at the BOTTOM, dovetail slot open at the top.\n"
         "The 2 screws go through the dock and the cover into the bottom 2 nuts.",
         arrows=[((s * S, 115, P.PAD_Z[0]), (s * S, 80, P.PAD_Z[0])) for s in (-1, 1)],
         name=True)

    # ---- 8: RealSense drops in
    old += [(C.dock, COL["dock"], (0, 0, 0), OLD)] + [(s, COL["metal"], (0, 0, 0), OLD) for s in dock_screws]
    page(pdf, 8, "RealSense (with shoe) slides DOWN into the dock until it clicks",
         old + [(C.rs_cam, "#7a7d84", (0, 0, 60), 1), (C.shoe, COL["shoe"], (0, 0, 60), 1)],
         ((-60, 60), (-10, 90), (-25, 150)), FRONT, None,
         "Line the shoe up over the dovetail and push straight down until it clicks.\n"
         "To take it off: unplug the USB-C and pull straight up (about 1 kg of pull).\n"
         "USB-C plug in the camera's end, cable pressed into the clip under the dock, then up into a blue USB-A port.",
         arrows=[((-56, P.RS_BACK + 12, 115), (-56, P.RS_BACK + 12, 70))], name=True)

    # ---- 9: optional tripod screw
    old += [(C.rs_cam, COL["rs"], (0, 0, 0), OLD), (C.shoe, COL["shoe"], (0, 0, 0), OLD)]
    page(pdf, 9, "OPTIONAL: tripod screw up through the shelf (when you have item 8)",
         old + [(twasher, COL["metal"], (0, 0, -18), 1), (tripod, COL["metal"], (0, 0, -30), 1)],
         ((-55, 55), (-10, 90), (-85, 45)), (-22, 62),
         [("quarter", 9.5, 1, "8   1/4\"-20 x 3/8\""), ("washer", 0, 1, "9   1/4\" washer")],
         "Seen from BELOW. Without this screw the camera still rests on the shelf and the click holds it\n"
         "(about 1 kg upward): fine on a desk. With it, the camera cannot lift out at all.\n"
         "Any 1/4\" tripod screw works (phone-tripod adapters, camera quick-release plates). Never M6.",
         arrows=[((0, ty, -78), (0, ty, -50))], name=True)

    pdf.close()
    print("wrote", pdf_path)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(P.OUT, "build_guide.pdf"))
