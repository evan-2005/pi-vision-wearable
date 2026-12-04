"""Interference checks against a stand-in Pi + case + plugs + ribbon, then renders.
Run after chestpod.py. Exits non-zero if anything collides."""
import math
import os
import sys
import tempfile

import cadquery as cq
import matplotlib
import numpy as np
import trimesh

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

import chestpod as P
from chestpod import box

tray, cover, cover_bare = P.make_tray(), P.make_cover(), P.make_cover(springs=False)
head, info = P.make_cam_head()
Y0 = P.BACK
XG, XH = P.X_GPIO_EDGE, P.X_HDMI_EDGE
PCB_Y = Y0 + P.PCB_UP

# ---- stand-ins, ports DOWN ----
shell = box(XG, XH, Y0, Y0 + P.CASE_T, 0, P.CASE_L)
sockets = box(XH, XH + P.SOCKET_OUT, PCB_Y, PCB_Y + 3.5, P.from_sd(45), P.from_sd(5))
ports = box(XG + 1.5, XH - 2, PCB_Y, PCB_Y + 16.2, P.PORT_TIP_Z, 20)
case = shell.union(sockets).union(ports)
thick_case = box(XG, XH, Y0, Y0 + P.CASE_T + 1.0, 0, P.CASE_L)        # a case 1 mm thicker than spec
sd = box(P.SD_X - 6, P.SD_X + 6, PCB_Y - 3.2, PCB_Y - 1.7, P.CASE_L - 1, P.from_sd(-P.SD_OUT) + 0.5)
usb_plugs = [box(x - 8, x + 8, PCB_Y + 0.5, PCB_Y + 16.5, P.PORT_TIP_Z - 40, P.PORT_TIP_Z) for x in P.USB_X]
usbc_plug = box(P.PW / 2, P.PW / 2 + 35, PCB_Y + 1.6 - 3.75, PCB_Y + 1.6 + 3.75, P.USBC_Z - 6.5, P.USBC_Z + 6.5)
dupont = box(XG + 0.9, XG + 6.1, PCB_Y + 2.5, P.Y_FRONT + 6, P.GPIO_Z[1] - 16, P.GPIO_Z[1])  # pins 1-12
# ribbon: three flat layers in the left column (the S-fold that stores the 200 mm cable), then out the slit
ribbon = box(P.CSI_X - 6, P.CSI_X + 6, Y0 + P.CASE_T + 0.3, P.Y_SPLIT + P.FRONT_GAP - 0.3, 22, P.CASE_L).union(
    box(P.CSI_X - 6, P.CSI_X + 6, P.Y_SPLIT + 0.4, P.Y_SPLIT + 2.4, P.CASE_L - 1, P.Z_TOP + 4))
# camera stand-in in head-local coords
ypf, zpb = info["y_pcb_front"], info["z_pcb_bot"]
cam = box(-P.CAM_W / 2, P.CAM_W / 2, ypf - P.CAM_PCB_T, ypf, zpb, zpb + P.CAM_H).union(
    box(-5.4, 5.4, ypf, ypf + P.CAM_LENS_UP, info["lens_z"] - 5.4, info["lens_z"] + 5.4)).union(
    box(-9.8, 9.8, ypf - P.CAM_PCB_T - 2.75, ypf - P.CAM_PCB_T, zpb, zpb + 5.71))

# ---- RealSense D435i on its dock ----
dock, dock_bare, shoe = P.make_rs_dock(), P.make_rs_dock(detents=False), P.make_rs_shoe()
rs_z = (P.RS_Z - P.RS_H / 2, P.RS_Z + P.RS_H / 2)
rs_cam = box(-P.RS_W / 2, P.RS_W / 2, P.RS_BACK, P.RS_BACK + P.RS_D, *rs_z)
LIFT = 30                       # the camera + shoe on their way up and out of the dock
rs_lift = box(-P.RS_W / 2, P.RS_W / 2, P.RS_BACK, P.RS_BACK + P.RS_D, rs_z[0], rs_z[1] + LIFT)
shoe_lift = shoe
for dz in range(5, LIFT + 1, 5):
    shoe_lift = shoe_lift.union(shoe.translate((0, 0, dz)))
# the USB cable lying in both clips, right across the bottom of the dock
cable = box(-P.DOCK_HALF - 10, P.DOCK_HALF + 10, P.CLIP_Y[0], P.CLIP_Y[0] + P.CABLE_D,
            P.CLIP_SLOT_Z[0] + 0.15, P.CLIP_SLOT_Z[1] - 0.15)
tie = box(P.DOCK_HALF - 2.2 - P.TIE_SLOT[0], P.DOCK_HALF - 2.2, P.Y_FRONT - 4, P.DOCK_FRONT + 4,
          P.SHOE_Z0 + 1, P.SHOE_Z0 + 1 + P.TIE_SLOT[1])


def vol(a, b):
    try:
        return round(a.intersect(b).val().Volume(), 2)
    except Exception:
        return 0.0


clear = {                       # every one of these must be 0
    "case vs tray": vol(case, tray),
    "case vs cover (springs removed)": vol(case, cover_bare),
    "1 mm thicker case vs cover (springs removed)": vol(thick_case, cover_bare),
    "microSD vs tray": vol(sd, tray),
    "tray vs cover": vol(tray, cover),
    "USB-C plug vs tray": vol(usbc_plug, tray),
    "USB-C plug vs cover": vol(usbc_plug, cover),
    "button jumper wires vs cover": vol(dupont, cover),
    "ribbon path vs cover": vol(ribbon, cover),
    "ribbon path vs tray": vol(ribbon, tray),
    "camera vs head": vol(cam, head),
    "dock vs cover": vol(dock, cover),
    "dock vs tray": vol(dock, tray),
    "dock vs USB-C power plug": vol(dock, usbc_plug),
    "shoe vs dock, all the way out (detents removed)": vol(shoe_lift, dock_bare),
    "D435i vs dock": vol(rs_cam, dock),
    "D435i vs cover, all the way out": vol(rs_lift, cover),
    "D435i vs tray, all the way out": vol(rs_lift, tray),
    "D435i vs button jumper wires": vol(rs_lift, dupont),
    "USB cable in the clips vs dock": vol(cable, dock),
    "USB cable in the clips vs D435i": vol(cable, rs_cam),
    "USB cable in the clips vs cover": vol(cable, cover),
    "cable tie vs cover": vol(tie, cover),
    "cable tie vs tray": vol(tie, tray),
}
for i, p in enumerate(usb_plugs):
    clear[f"USB-A plug {i + 1} vs tray"] = vol(p, tray)
    clear[f"USB-A plug {i + 1} vs cover"] = vol(p, cover)
    clear[f"USB-A plug {i + 1} vs dock"] = vol(p, dock)
    clear[f"USB-A plug {i + 1} vs D435i"] = vol(p, rs_cam)
for t in (-15, 0, 15, 30, 45):
    hp = P.place_head(head, t)
    clear[f"tilt {t:>3}: head vs cover"] = vol(hp, cover)
    clear[f"tilt {t:>3}: head vs tray"] = vol(hp, tray)
    clear[f"tilt {t:>3}: head vs D435i, all the way out"] = vol(hp, rs_lift)
for k, v in clear.items():
    print(f"{k:46s} {v}")

spring = vol(shell, cover)      # must be > 0: the tongue posts are meant to press on the fins
preload = P.CASE_T - P.SPRING_REACH
strain = 1.5 * P.TONGUE_T * (preload + 1.0) / P.TONGUE_L ** 2
print(f"{'spring posts overlap the case (wanted)':46s} {spring}  (preload {preload:.1f} mm)")
print(f"tongue strain with a case 1 mm over spec: {strain:.2%} (keep under 1%)")
for n, w in (("tray", tray), ("cover", cover), ("head", head)):
    bb = w.val().BoundingBox()
    print(f"{n:6s} {bb.xlen:6.1f} x {bb.ylen:5.1f} x {bb.zlen:6.1f} mm  {w.val().Volume() / 1000:5.1f} cm3")


# ---- dock: detent, cable clip, airflow, and whether the D435i shows up in the Pi camera's picture ----
E_MPA = 2000                    # PETG/ABS, for the force estimates only
click = vol(shoe, dock)         # must be > 0: seated, the prongs press the shoe onto its stop
prong_strain = 1.5 * P.PRONG_T * P.BUMP / P.PRONG_L ** 2
prong_n = 3 * E_MPA * (P.DOCK_FRONT - P.Y_FRONT) * P.PRONG_T ** 3 / 12 * P.BUMP / P.PRONG_L ** 3
pull_n = 2 * prong_n * (1 + 0.3) / (1 - 0.3)        # two 45 deg ramps, friction 0.3
clip_strain = 1.5 * P.CLIP_WALL * P.CLIP_LIP / (P.CLIP_DEPTH - 1.5 * P.CLIP_LIP) ** 2
print(f"{'detent bumps overlap the shoe (wanted)':46s} {click}")
print(f"detent: prong strain {prong_strain:.2%} while sliding (keep under 1%), "
      f"about {pull_n:.0f} N to pull the camera out (it weighs 0.75 N)")
print(f"cable clip wall strain as the cable snaps in: {clip_strain:.2%} (keep under 2%)")
VFOV_HALF = 67 / 2              # Camera Module 3 Wide, vertical
for t in (-15, 0, 15, 30, 45):
    a = math.radians(t)
    y, z = info["yf"], info["lens_z"]
    ly, lz = P.AXIS_Y + y * math.cos(a) + z * math.sin(a), P.AXIS_Z - y * math.sin(a) + z * math.cos(a)
    below = math.degrees(math.atan2(lz - rs_z[1], P.RS_BACK + P.RS_D - ly))
    seen = "IN THE PICTURE" if below < t + VFOV_HALF else "out of the picture"
    print(f"tilt {t:>3}: D435i top edge is {below:.0f} deg below the lens, "
          f"picture ends at {t + VFOV_HALF:.0f}: {seen}")

bad = [k for k, v in clear.items() if v > 0]
assert not bad, f"collisions: {bad}"
assert spring > 0 and strain < 0.01
assert click > 0 and prong_strain < 0.01 and clip_strain < 0.02
assert pull_n > 10 * 0.75, "detent too weak for a worn camera"
assert max(P.DOCK_TOP, rs_z[1]) < min(P.FAN_Z[0], P.GPIO_SLOT_Z[0]), "dock or D435i covers the grille"
assert P.SHOE_T + (P.CSK_D - P.M3_HOLE) / 2 < 6 <= P.SHOE_T + P.RS_M3_DEPTH, "M3x6 would bottom out"
assert rs_z[0] > P.ZB, "D435i sits on the cable clips"

# ---- renders ----
def mesh(w):
    tmp = os.path.join(tempfile.gettempdir(), "_chestpod_mesh.stl")
    cq.exporters.export(w, tmp, tolerance=0.05, angularTolerance=0.3)
    return trimesh.load(tmp)


items = [(mesh(tray), "#d9d9d9", 1.0), (mesh(cover), "#3d7dd8", 0.5),
         (mesh(P.place_head(head, 15)), "#e8862a", 1.0), (mesh(case), "#333333", 1.0),
         (mesh(P.place_head(cam, 15)), "#2e9e4a", 1.0), (mesh(ribbon), "#f0a020", 1.0),
         (mesh(usbc_plug), "#b03030", 1.0), (mesh(dock), "#7a3fb0", 1.0),
         (mesh(shoe), "#e8d02a", 1.0), (mesh(rs_cam), "#555555", 0.45), (mesh(cable), "#b03030", 1.0)]
views = [("FRONT, as you face the wearer (camera 15 deg down)", 8, 90),
         ("TOP: exhaust slots, microSD window, ribbon slit", 89.9, 90),
         ("BACK (chest side): band slots, lanyard tab", 8, -90),
         ("LEFT side seen from the front: USB-C window", 5, 0)]
fig = plt.figure(figsize=(16, 13))
for i, (title, el, az) in enumerate(views):
    ax = fig.add_subplot(2, 2, i + 1, projection="3d")
    for m, col, a in items:
        sh = 0.55 + 0.45 * np.clip(m.face_normals @ np.array([0.3, 0.6, 0.75]), 0, 1)
        pc = Poly3DCollection(m.vertices[m.faces], edgecolor="none")
        pc.set_facecolor(np.c_[np.outer(sh, matplotlib.colors.to_rgb(col)), np.full(len(sh), a)])
        ax.add_collection3d(pc)
    ax.set_xlim(-55, 55); ax.set_ylim(-35, 75); ax.set_zlim(-10, 135)
    ax.set_box_aspect((110, 110, 145)); ax.view_init(el, az); ax.set_title(title); ax.axis("off")
plt.tight_layout()
plt.savefig(os.path.join(P.OUT, "preview_assembly.png"), dpi=80)
print("all clear; saved preview_assembly.png")
