"""
Chest-worn housing for a Raspberry Pi 5 in an aluminium armour dual-fan case
+ Raspberry Pi Camera Module 3 Wide, worn on a single chest band.

Parametric CadQuery model. Edit the PARAMETERS block, then:
    python chestpod.py && python check.py && python plates.py
Outputs STL + STEP into ./out

v0.6 (Nov 2026): re-dimensioned from the official drawings instead of photos.
  - pocket depth 31.5 -> 25 (the case is 24 mm thick, not 31.5)
  - side wings and screw pads merged into one slim rail per side (89 -> 78 mm wide)
  - spring tongues in the cover hold the case, so +-1 mm of case thickness still fits
  - rounded corners, chamfered chest-side edge, thinner back
  - camera lens height corrected (8.3 mm, was 11.3), power-button poke hole

Orientation is unchanged from v0.5 (as worn, looking AT the wearer from the front):
  X = across the chest, +X = wearer's RIGHT = viewer's LEFT.
      USB-C/HDMI edge, CSI ribbon, Ethernet and camera on the viewer's LEFT (+X);
      GPIO header on the RIGHT (-X). USB-C top-left, USB-A + Ethernet along the bottom.
  Y = out of the chest (+Y = forward). Y=0 is the back face against the chest/band.
  Z = up. Z=0 is the ledge the aluminium shell stands on. USB/Ethernet point DOWN
      and stick out 2 mm below Z=0.

Parts
  tray      - back plate + walls that cradle the case; strap rails; lanyard tab
  cover     - front grille, spring tongues, ribbon slit, GPIO slot, tilt-hinge ears
  cam_head  - camera holder, tilts on an M3 bolt; 24-tooth rosette = 15 deg steps
  fit_A_pocket_ring - 4 mm outline of the pocket: 10-minute print to check the fit
  rs_dock   - RealSense D435i dock: bolts on with the two lower cover screws (tray and cover
              are unchanged), dovetail slot, click detent, two clips for the USB cable
  rs_shoe   - dovetail plate that stays screwed to the back of the D435i
"""
import math
import os
import cadquery as cq

# ============================== PARAMETERS ==================================
# --- Raspberry Pi 5 (official mechanical drawing RP-008347-DS) ---
PCB_L = 85.0           # board length
PCB_W = 56.0           # board width
USB_OUT = 3.0          # USB-A / Ethernet overhang past the board edge
SOCKET_OUT = 1.7       # USB-C / micro-HDMI overhang past the board edge
SD_OUT = 1.8           # inserted microSD card past the board edge
D_USBC = 11.2          # along the board from the microSD edge
D_CSI = 54.9           # CAM/DISP connector nearest the Ethernet jack (the other is 48.7)
D_GPIO = (7.1, 57.9)   # 40-pin header
E_CSI = 8.4            # across the board from the HDMI edge: ribbon centre
E_SD = 28.0            # microSD slot centre
E_PWR = 13.3           # power button (on the microSD edge)
E_USB = (47.0, 29.1)   # USB-A stack centres

# --- Aluminium armour dual-fan case (seller spec 87 x 56 x 24; CHECK WITH A RULER) ---
# L and W give the v0.5 pocket (60.3 x 89.8), proven on the printed v0.5. The seller's
# 87 x 57.7 made a pocket too tight to seat the case, which then slid out the open bottom.
CASE_L = 88.8          # shell length (seller 87)
CASE_W = 59.3          # across the board incl. USB-C/HDMI socket tips (drawing 57.7)
CASE_T = 24.0          # shell thickness, back face to fin/fan tops
PCB_UP = 6.2           # board top surface above the shell's back face (photo estimate)
FAN_X = (-21.3, 3.7)   # the two 25 mm fans, from the photos
FAN_Z = (24.0, 78.5)

CLR = 0.5              # pocket clearance per side (covers ABS shrink)

# --- Shell ---
WALL = 2.4
BACK = 2.4
POCKET_T = CASE_T + 1.0   # wall height above the back plate; the springs take up the slack
FRONT_GAP = 4.0        # fan intake plenum + folded camera ribbon
COVER_T = 2.4
LIP_Z = 3.0            # the tray reaches this far below the shell ledge
STOP_H = 5.0           # ledge depth (Y) under the case; the ports (from PCB_UP) clear it by 1.2 mm
CORNER_IN = 1.5        # +X bottom corner lip runs full depth this far in past the board edge,
                       # stopping 0.8 mm short of the Ethernet jack
R_OUT = 3.0            # outer corner radius
BACK_CH = 1.0          # chamfer on the chest-side edge
STOPBAR_Z = (1.0, 9.0)  # cover bar across the case front at the port end (lower fan starts at 11.5)

# --- Fasteners (M3 screws into captive nuts) ---
M3_HOLE = 3.4
M3_HEAD_D = 6.2
M3_NUT_AF = 6.4
M3_NUT_T = 2.9
M2_PILOT = 1.7

# --- Strap rails: two screw pillars per side joined by a bar the band wraps ---
RAIL_X = 7.0           # how far a rail stands out from the wall
SLOT_X = 3.5           # band slot between wall and bar
BAR_T = 5.0            # bar thickness (Y)
PAD_Z = (17.0, 61.0)   # screw pillar centres; the top one stays below the USB-C window
PAD_LEN = 9.0
WEB_SLOT = 27.0        # slot length for 25 mm webbing

# --- Openings ---
USBC_WIN_Y = (BACK + 2.0, BACK + 14.0)
USBC_WIN_HALF = 8.5
GRILLE_SLOT = 3.0
GRILLE_BAR = 2.0
RIBBON_SLIT_L = 20.0
RIBBON_SLIT_W = 3.0    # open at its back edge: the ribbon slides in as the cover goes on

# --- Spring tongues in the cover (press on the fins between the fans and the ribbon) ---
TONGUE_X = (6.2, 11.2)
TONGUE_ROOT_Z = (56.0, 60.0)
TONGUE_L = 22.0
TONGUE_T = 1.6
SPRING_REACH = CASE_T - 0.7   # tips touch any case thicker than this

# --- Camera Module 3 Wide (official drawing RP-008155-DS) ---
CAM_W = 25.0
CAM_H = 23.862
CAM_PCB_T = 1.12
CAM_LENS_UP = 8.3           # lens tip above the PCB front face
CAM_LENS_FROM_TOP = 14.4    # lens centre from the edge opposite the connector
CAM_HOLES = [(-10.5, 2.0), (10.5, 2.0), (-10.5, 14.5), (10.5, 14.5)]  # (x, z from that edge)
LENS_RECESS = 0.5           # lens tip sits this far behind the head's front face
LENS_SLOT_W = 17.0
BOSS_R = 2.2
CAM_CLR = 0.3

# --- Tilt hinge ---
AXIS_UP = 11.5
EAR_T = 4.5
EAR_R = 10.5
TEETH = 24
TOOTH_H = 0.8
HEAD_WALL = 2.0
RIBBON_GAP = 19.0

# --- Intel RealSense D435i (D400 datasheet 337029-017: table 3-52, figure 10-9) ---
RS_W = 90.0
RS_H = 25.0
RS_D = 25.05
RS_M3_PITCH = 45.0     # two M3 threads on the back, at mid-height
RS_M3_DEPTH = 3.0      # max screw insertion; an M3x6 countersunk through the shoe goes in 2.5
RS_Z = 10.0            # camera centre above the shell ledge; its top edge stays below the fan grille
CABLE_D = 4.5          # USB cable jacket diameter. MEASURE YOURS

# --- D435i dock (on the cover) and shoe (on the camera) ---
DOCK_FLOOR = 3.0       # plastic between the cover and the shoe
DOCK_TOP = 22.0        # stays below the fan grille and the GPIO slot
SHOE_T = 3.5
SHOE_H = 20.0
SHOE_W = 60.0          # wide (dock-side) face; the sides slope 45 deg
SHOE_PROUD = 0.4       # shoe stands this far out of the dock, so only the shoe touches the camera
SLIDE_CLR = 0.2
CSK_D = 6.6            # M3 countersunk head
PRONG_X = 5.0          # outer faces of the two detent prongs
PRONG_T = 1.6
PRONG_L = 15.0
PRONG_CLR = 0.25
BUMP = 0.8             # detent height = how far each prong bends as the shoe passes
BUMP_FLAT = 0.8
DETENT_PRELOAD = 0.25  # seated, the prongs still push the shoe down onto its stop
CLIP_X = (19.0, 31.0)  # cable clips under the dock, one per side
CLIP_WALL = 1.2
CLIP_DEPTH = 12.0      # deep enough for two passes of cable
CLIP_LIP = 1.0
TIE_SLOT = (3.0, 10.0)  # for a velcro tie around spare cable
# shelf under the camera, screwed into its 1/4-20 tripod thread (bottom centre, fig. 10-9).
# The thread's depth position is not dimensioned, so the hole is a slot along the depth.
SHELF_T = 4.0
SHELF_HALF = 14.0      # stays inside the cable clips (CLIP_X)
SHELF_GAP = 0.2        # under the camera; the screw pulls it down onto the shelf
SHELF_LEN = 22.0       # from the camera back; the camera is 25 deep
TRIPOD_SLOT = (8.0, 17.0)   # slot ends, from the camera back
TRIPOD_D = 6.8         # 1/4" clearance

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
# ============================================================================

PW = CASE_W + 2 * CLR
PL = CASE_L + 2 * CLR
OX = PW / 2 + WALL
Z_TOP = PL + WALL
ZB = -LIP_Z
Y_SPLIT = BACK + POCKET_T
Y_FRONT = Y_SPLIT + FRONT_GAP + COVER_T

X_GPIO_EDGE = -PW / 2 + CLR            # board edges in pocket coordinates
X_HDMI_EDGE = X_GPIO_EDGE + PCB_W
PCB_Z0 = (CASE_L - PCB_L) / 2          # board's port edge above the ledge
PORT_TIP_Z = PCB_Z0 - USB_OUT


def from_sd(d):
    return PCB_Z0 + PCB_L - d


CSI_X = X_HDMI_EDGE - E_CSI
CSI_Z = from_sd(D_CSI)
SD_X = X_HDMI_EDGE - E_SD
PWR_X = X_HDMI_EDGE - E_PWR
USB_X = tuple(X_HDMI_EDGE - e for e in E_USB)
USBC_Z = from_sd(D_USBC)
GPIO_Z = (from_sd(D_GPIO[1]), from_sd(D_GPIO[0]))
GPIO_SLOT_X = (-PW / 2 - 0.4, X_GPIO_EDGE + 6.4)
GPIO_SLOT_Z = (GPIO_Z[0] - 2.0, GPIO_Z[1] + 1.6)
GRILLE_X = (GPIO_SLOT_X[1] + 2.0, FAN_X[1])

SCREW_X = OX + 3.2
RAIL_Z = (PAD_Z[0] - PAD_LEN / 2, PAD_Z[1] + PAD_LEN / 2)
STRAP_Z = sum(PAD_Z) / 2
X_CAM = CSI_X - 0.75                    # keeps the outer hinge ear inside the rail width
AXIS_Y = Y_SPLIT + 5.5
EAR_IN = CAM_W / 2 + CAM_CLR + HEAD_WALL + 0.3 + TOOTH_H
HX = EAR_IN + EAR_T
AXIS_Z = Z_TOP + AXIS_UP

DOCK_HALF = OX + RAIL_X                 # same width as the strap rails
DOCK_Y = Y_FRONT + DOCK_FLOOR           # floor of the dovetail slot
DOCK_FRONT = DOCK_Y + SHOE_T - SHOE_PROUD
RS_BACK = DOCK_Y + SHOE_T               # back face of the camera
SHOE_Z0 = RS_Z - SHOE_H / 2             # the stop the shoe lands on
BUMP_Z = SHOE_Z0 + PRONG_L - 3.0
SHELF_TOP = RS_Z - RS_H / 2 - SHELF_GAP
SHELF_BOT = SHELF_TOP - SHELF_T
CLIP_SLOT_Z = (SHELF_BOT - 0.3 - CABLE_D, SHELF_BOT - 0.3)   # the cable runs under the shelf
CLIP_Y = (Y_FRONT + 1.6, Y_FRONT + 1.6 + CLIP_DEPTH)


def box(x0, x1, y0, y1, z0, z1):
    return (cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False)
            .translate((x0, y0, z0)))


def rbox(x0, x1, y0, y1, z0, z1, r):
    """Box with its four front-view corners rounded."""
    return box(x0, x1, y0, y1, z0, z1).edges("|Y").fillet(r)


def cyl_x(r, x0, x1, y, z):
    return cq.Workplane("YZ").circle(r).extrude(x1 - x0).translate((x0, y, z))


def cyl_y(r, y0, y1, x, z):
    return cq.Workplane("XZ").circle(r).extrude(-(y1 - y0)).translate((x, y0, z))


def prism_x(pts_yz, x0, x1):
    return cq.Workplane("YZ").polyline(pts_yz).close().extrude(x1 - x0).translate((x0, 0, 0))


def prism_y(pts_xz, y0, y1):
    return cq.Workplane("XZ").polyline(pts_xz).close().extrude(-(y1 - y0)).translate((0, y0, 0))


def prism_z(pts_xy, z0, z1):
    return cq.Workplane("XY").polyline(pts_xy).close().extrude(z1 - z0).translate((0, 0, z0))


def csk_y(x, y, z, d):
    """M3 countersink with the head face at y, narrowing along d * Y."""
    cone = cq.Solid.makeCone(CSK_D / 2, M3_HOLE / 2, (CSK_D - M3_HOLE) / 2,
                             cq.Vector(x, y, z), cq.Vector(0, d, 0))
    return cq.Workplane("XY").newObject([cone])


def side(s, a, b):
    """X range between two offsets on the +X (s=1) or -X (s=-1) side."""
    return sorted((s * a, s * b))


def rosette(x_face, direction, y, z, phase=0.0):
    """Radial teeth on a plane x = x_face, protruding in +X (direction=1) or -X (-1)."""
    r0, r1 = 4.0, EAR_R - 1.0
    p0, p1 = 0.9 * 2 * math.pi * r0 / TEETH, 0.9 * 2 * math.pi * r1 / TEETH
    tri = lambda p: [(0, -p / 2), (TOOTH_H * direction, 0), (0, p / 2)]
    tooth = (cq.Workplane("XY").workplane(offset=r0).polyline(tri(p0)).close()
             .workplane(offset=r1 - r0).polyline(tri(p1)).close().loft())
    ring = None
    for i in range(TEETH):
        t = tooth.rotate((0, 0, 0), (1, 0, 0), 360.0 * (i + phase) / TEETH)
        ring = t if ring is None else ring.union(t)
    return ring.translate((x_face, y, z))


def in_rail(z0, z1):
    return RAIL_Z[0] - 1 < z1 and z0 < RAIL_Z[1] + 1


# ------------------------------------------------------------------ TRAY
def make_tray():
    t = rbox(-OX, OX, 0, Y_SPLIT, ZB, Z_TOP, R_OUT).faces("<Y").chamfer(BACK_CH)
    for s in (-1, 1):                                   # strap rails
        xa, xb = side(s, OX - 1.0, OX + RAIL_X)
        rail = rbox(xa, xb, 0, Y_SPLIT, RAIL_Z[0], RAIL_Z[1], 2.0).faces("<Y").chamfer(BACK_CH)
        rail = rail.cut(box(xa - 1, xb + 1, BAR_T, Y_SPLIT + 1,
                            PAD_Z[0] + PAD_LEN / 2, PAD_Z[1] - PAD_LEN / 2))
        t = t.union(rail)
    t = t.union(rbox(-8, 8, 0, 3.5, Z_TOP - 3, Z_TOP + 8, 2.0))        # lanyard tab
    # ---- cuts
    for s in (-1, 1):                                   # band slots
        xa, xb = side(s, OX, OX + SLOT_X)
        t = t.cut(box(xa, xb, -1, BAR_T + 1, STRAP_Z - WEB_SLOT / 2, STRAP_Z + WEB_SLOT / 2))
    t = t.cut(box(-5, 5, -1, 4.5, Z_TOP + 2.5, Z_TOP + 5.5))            # lanyard slot
    # top wall: microSD window, power-button poke hole, exhaust slots (hot air rises out here)
    t = t.cut(box(SD_X - 9, SD_X + 9, BACK + 1.5, BACK + 6.5, PL - 1, Z_TOP + 1))
    t = t.cut(cq.Workplane("XY").circle(2.5).extrude(WALL + 2)
              .translate((PWR_X, BACK + PCB_UP + 1.5, PL - 1)))
    xv = -PW / 2 + 3
    while xv + 3 <= PW / 2 - 2:
        t = t.cut(box(xv, xv + 3, BACK + 9.0, Y_SPLIT - 1.6, PL - 1, Z_TOP + 1))
        xv += 5.5
    # bottom of the GPIO-side wall opened so a wide USB-A plug in the outer port clears it
    t = t.cut(box(-OX - 0.1, -PW / 2 + 0.1, BACK + STOP_H, Y_SPLIT + 1, ZB - 1, 1.0))
    # USB-C window, +X wall (top-left from the front)
    t = t.cut(box(PW / 2 - 0.1, OX + 1, USBC_WIN_Y[0], USBC_WIN_Y[1],
                  USBC_Z - USBC_WIN_HALF, USBC_Z + USBC_WIN_HALF))
    for s in (-1, 1):                                   # side ladder vents
        zv = 3.0
        while zv + 3 <= PL - 3:
            blocked = in_rail(zv, zv + 3) or (
                s > 0 and USBC_Z - USBC_WIN_HALF - 2 < zv + 3 and zv < USBC_Z + USBC_WIN_HALF + 2)
            if not blocked:
                xa, xb = side(s, PW / 2 - 0.1, OX + 0.5)
                t = t.cut(box(xa, xb, BACK + 2.5, Y_SPLIT - 2.0, zv, zv + 3))
            zv += 6.0
    for s in (-1, 1):                                   # screws + nut slots
        for zp in PAD_Z:
            t = t.cut(cyl_y(M3_HOLE / 2, Y_SPLIT - 16, Y_SPLIT + 1, s * SCREW_X, zp))
            xa, xb = side(s, SCREW_X, OX + RAIL_X + 1)
            t = t.cut(box(xa, xb, Y_SPLIT - 9 - M3_NUT_T / 2, Y_SPLIT - 9 + M3_NUT_T / 2,
                          zp - M3_NUT_AF / 2, zp + M3_NUT_AF / 2))
    t = t.cut(box(-PW / 2, PW / 2, BACK, Y_SPLIT + 1, 0, PL))                    # pocket
    # open bottom, except the +X corner beside the Ethernet jack, which stays closed full depth
    t = t.cut(box(-PW / 2, X_HDMI_EDGE - CORNER_IN, BACK + STOP_H, Y_SPLIT + 1, ZB - 1, 0.01))
    return t


# ------------------------------------------------------------------ COVER
def tongue_spans():
    """(root z, tip z) for the two spring tongues, pointing away from each other."""
    return [(TONGUE_ROOT_Z[1], TONGUE_ROOT_Z[1] + TONGUE_L),
            (TONGUE_ROOT_Z[0], TONGUE_ROOT_Z[0] - TONGUE_L)]


def make_cover(springs=True):
    y0, y1, y2 = Y_SPLIT, Y_SPLIT + FRONT_GAP, Y_FRONT
    c = rbox(-OX, OX, y0, y2, ZB, Z_TOP, R_OUT).faces(">Y").chamfer(BACK_CH)
    c = c.cut(box(-PW / 2, PW / 2, y0 - 1, y1, ZB - 1, PL))      # leaves side + top skirts
    # bottom front stop: across the case face above the ports, below the lower fan, so the
    # bottom end cannot swing forward off the ledge; 1 mm clear of a 24 mm case
    c = c.union(box(-PW / 2, PW / 2, y0, y1 + 0.01, STOPBAR_Z[0], STOPBAR_Z[1]))
    # solid block under the outer hinge ear (it overhangs the side wall)
    c = c.union(box(OX - 0.01, X_CAM + HX, y0, y2, PL - 6, Z_TOP))
    for s in (-1, 1):                                            # screw pads
        for zp in PAD_Z:
            xa, xb = side(s, OX - 1.0, OX + RAIL_X)
            c = c.union(rbox(xa, xb, y0, y2, zp - PAD_LEN / 2, zp + PAD_LEN / 2, 2.0))
    for s in (-1, 1):                                            # hinge ears, centred on X_CAM
        xa, xb = sorted((X_CAM + s * EAR_IN, X_CAM + s * HX))
        ear = cyl_x(EAR_R, xa, xb, AXIS_Y, AXIS_Z)
        ear = ear.union(box(xa, xb, AXIS_Y - EAR_R, AXIS_Y + EAR_R * 0.4, Z_TOP - 0.01, AXIS_Z))
        ear = ear.intersect(box(xa, xb, y0 - 20, y2, Z_TOP - 0.01, AXIS_Z + EAR_R + 1))
        c = c.union(ear)
        c = c.union(rosette(X_CAM + s * EAR_IN, -s, AXIS_Y, AXIS_Z, phase=0.5)
                    .intersect(box(-80, 80, y0 - 20, y2, Z_TOP, AXIS_Z + 20)))
    # ---- cuts
    c = c.cut(box(-80, 80, y0 - 30, y0, ZB - 1, Z_TOP + 0.3))    # ears clear the tray top
    rib_x = sum(GRILLE_X) / 2                                    # fan grille, centre rib
    z = FAN_Z[0]
    while z + GRILLE_SLOT <= FAN_Z[1]:
        for xa, xb in ((GRILLE_X[0], rib_x - 1.0), (rib_x + 1.0, GRILLE_X[1])):
            c = c.cut(box(xa, xb, y1 - 1, y2 + 1, z, z + GRILLE_SLOT))
        z += GRILLE_SLOT + GRILLE_BAR
    c = c.cut(box(GPIO_SLOT_X[0], GPIO_SLOT_X[1], y0 - 1, y2 + 1, GPIO_SLOT_Z[0], GPIO_SLOT_Z[1]))
    # ribbon slit in the top skirt, above the CSI connector, behind the hinge bolt
    c = c.cut(box(CSI_X - RIBBON_SLIT_L / 2, CSI_X + RIBBON_SLIT_L / 2,
                  y0 - 1.0, y0 + RIBBON_SLIT_W, PL - 1, Z_TOP + 1))
    for s in (-1, 1):                                            # side-skirt vents
        for zv in range(5, int(PL) - 8, 7):
            if in_rail(zv, zv + 4):
                continue
            xa, xb = side(s, PW / 2 - 1, OX + 1)
            c = c.cut(box(xa, xb, y0 + 0.8, y1 - 0.5, zv, zv + 4))
    for s in (-1, 1):                                            # screw holes, counterbored
        for zp in PAD_Z:
            c = c.cut(cyl_y(M3_HOLE / 2, y0 - 1, y2 + 1, s * SCREW_X, zp))
            c = c.cut(cyl_y(M3_HEAD_D / 2, y2 - 3.0, y2 + 1, s * SCREW_X, zp))
    # hinge bolt: nut trap on the outer (+X) ear, head counterbore on the inner ear
    c = c.cut(cyl_x(M3_HOLE / 2, X_CAM - HX - 1, X_CAM + HX + 1, AXIS_Y, AXIS_Z))
    c = c.cut(cq.Workplane("YZ").polygon(6, M3_NUT_AF / math.cos(math.pi / 6)).extrude(3.0)
              .translate((X_CAM + HX - 2.6, AXIS_Y, AXIS_Z)))
    c = c.cut(cyl_x(M3_HEAD_D / 2, X_CAM - HX - 1, X_CAM - HX + 2.6, AXIS_Y, AXIS_Z))
    # spring tongues: a U-slot frees each one, the inside is thinned, a post reaches the fins
    x0, x1 = TONGUE_X
    for root, tip in tongue_spans():
        d = 1 if tip > root else -1
        za, zb = sorted((root, tip + d * 1.0))
        slot = box(x0 - 1.0, x1 + 1.0, y1 - 1, y2 + 1, za, zb)
        c = c.cut(slot.cut(box(x0, x1, y1 - 2, y2 + 2, *sorted((root, tip)))))
        c = c.cut(box(x0, x1, y1 - 1, y2 - TONGUE_T, *sorted((root, tip))))
        if springs:
            c = c.union(box(x0, x1, BACK + SPRING_REACH, y2 - TONGUE_T, *sorted((tip - d * 4.0, tip))))
    return c


# ------------------------------------------------------------------ CAMERA HEAD
def make_cam_head():
    """Local coords: hinge axis at origin, lens looking +Y, PCB in the XZ plane.
    PCB connector edge at the bottom; the ribbon drops through the middle gap behind the bolt."""
    iw = CAM_W + 2 * CAM_CLR
    ow = iw + 2 * HEAD_WALL
    yf = 10.5                         # front face
    y_pcb_front = yf - (CAM_LENS_UP + LENS_RECESS)
    y_back = y_pcb_front - CAM_PCB_T - 5.2
    z_pcb_bot = 5.8
    z_pcb_top = z_pcb_bot + CAM_H
    z_top = z_pcb_top + CAM_CLR + HEAD_WALL
    fw = 2.5                          # front wall thickness

    h = box(-ow / 2, ow / 2, yf - fw, yf, z_pcb_bot - 1.5, z_top)                 # front wall
    h = h.union(box(-ow / 2, -iw / 2, y_back, yf, z_pcb_bot - 1.5, z_top))       # side walls
    h = h.union(box(iw / 2, ow / 2, y_back, yf, z_pcb_bot - 1.5, z_top))
    h = h.union(box(-ow / 2, ow / 2, y_back, yf, z_pcb_top + CAM_CLR, z_top))    # roof
    for s in (-1, 1):
        xa, xb = sorted((s * RIBBON_GAP / 2, s * ow / 2))
        h = h.union(box(xa, xb, y_back, yf, z_pcb_bot - 1.5, z_pcb_bot - 0.01))  # bottom ledge
        lug = cyl_x(EAR_R, xa, xb, 0, 0).union(box(xa, xb, -EAR_R, EAR_R * 0.4, 0, z_pcb_bot))
        h = h.union(lug.intersect(box(xa, xb, y_back - 5, yf, -EAR_R - 1, z_pcb_bot)))
    for (cx, cz) in CAM_HOLES:                                   # bosses the PCB front sits on
        zz = z_pcb_top - cz
        h = h.union(cyl_y(BOSS_R, y_pcb_front, yf - fw + 0.01, cx, zz))
        xa, xb = (cx - 0.01, iw / 2 + 0.01) if cx > 0 else (-iw / 2 - 0.01, cx + 0.01)
        h = h.union(box(xa, xb, y_pcb_front, yf - fw + 0.01, zz - 1.4, zz + 1.4))
    for s in (-1, 1):
        h = h.union(rosette(s * ow / 2, s, 0, 0))
    # ---- cuts
    lens_z = z_pcb_top - CAM_LENS_FROM_TOP
    h = h.cut(box(-LENS_SLOT_W / 2, LENS_SLOT_W / 2, yf - fw - 1, yf + 1,
                  z_pcb_bot - 3.0, z_pcb_top + CAM_CLR))         # open lens slot
    for sx in (-1, 1):                                           # bevel it out of the wide view
        h = h.cut(cq.Workplane("XY").polyline([(0, 0), (sx * 1.8, 0), (0, -1.8)]).close()
                  .extrude(z_pcb_top + CAM_CLR - (z_pcb_bot - 3.0))
                  .translate((sx * LENS_SLOT_W / 2, yf, z_pcb_bot - 3.0)))
    for (cx, cz) in CAM_HOLES:
        h = h.cut(cyl_y(M2_PILOT / 2, y_pcb_front - 0.5, yf - 0.8, cx, z_pcb_top - cz))
    h = h.cut(box(-iw / 2, iw / 2, y_back - 1, y_pcb_front, z_pcb_bot, z_pcb_top + CAM_CLR))
    h = h.cut(box(-RIBBON_GAP / 2, RIBBON_GAP / 2, y_back - 1, yf - fw, -EAR_R - 2, z_pcb_bot + 0.5))
    h = h.cut(cyl_x(M3_HOLE / 2, -ow, ow, 0, 0))
    return h, dict(ow=ow, yf=yf, y_back=y_back, y_pcb_front=y_pcb_front,
                   z_pcb_bot=z_pcb_bot, lens_z=lens_z, z_top=z_top)


def place_head(h, tilt_deg=0.0):
    return h.rotate((0, 0, 0), (1, 0, 0), -tilt_deg).translate((X_CAM, AXIS_Y, AXIS_Z))


# ------------------------------------------------------------------ REALSENSE DOCK + SHOE
def dovetail(half, z0, z1):
    """45-degree dovetail running along Z, wide face on the dock floor."""
    return prism_z([(-half, DOCK_Y), (half, DOCK_Y),
                    (half - SHOE_T, RS_BACK), (SHOE_T - half, RS_BACK)], z0, z1)


def detent(s, x, z, grow=0.0):
    """Outline (XZ) of a detent bump on the face x of side s; grow lengthens it for the recess."""
    top = z + 2 * BUMP + BUMP_FLAT + grow
    return [(s * x, z), (s * (x + BUMP), z + BUMP), (s * (x + BUMP), top - BUMP), (s * x, top)]


def make_rs_dock(detents=True):
    """Bolts to the cover front with the two lower cover screws. The shoe on the camera
    slides down the dovetail onto a stop; two prongs click into the shoe and hold it."""
    y0, yf = Y_FRONT, DOCK_FRONT
    d = rbox(-DOCK_HALF, DOCK_HALF, y0, yf, ZB, DOCK_TOP, 2.0)
    d = d.cut(dovetail(SHOE_W / 2 + SLIDE_CLR, SHOE_Z0, DOCK_TOP + 1))
    win = PRONG_X + BUMP + 1.2                           # window the prongs flex in
    d = d.cut(box(-win, win, y0 - 1, yf + 1, SHOE_Z0, SHOE_Z0 + PRONG_L + 2))
    lip_z, lip_y = CLIP_SLOT_Z[0], CLIP_Y[1]
    for s in (-1, 1):
        xa, xb = side(s, PRONG_X - PRONG_T, PRONG_X)
        d = d.union(box(xa, xb, y0, yf, SHOE_Z0 - 0.01, SHOE_Z0 + PRONG_L))
        if detents:
            d = d.union(prism_y(detent(s, PRONG_X - 0.01, BUMP_Z), y0, yf))
        # cable clip: a slot open to the front, the cable snaps in past a lip on the free wall
        xa, xb = side(s, *CLIP_X)
        clip = box(xa, xb, y0, lip_y, lip_z - CLIP_WALL, ZB + 0.01)
        clip = clip.cut(box(xa - 1, xb + 1, CLIP_Y[0], lip_y + 1, *CLIP_SLOT_Z))
        clip = clip.union(prism_x([(lip_y - 3 * CLIP_LIP, lip_z - 0.01), (lip_y - 2 * CLIP_LIP, lip_z + CLIP_LIP),
                                   (lip_y - CLIP_LIP, lip_z + CLIP_LIP), (lip_y, lip_z - 0.01)], xa, xb))
        d = d.union(clip)
        d = d.cut(cyl_y(M3_HOLE / 2, y0 - 1, yf + 1, s * SCREW_X, PAD_Z[0]))
        d = d.cut(csk_y(s * SCREW_X, yf + 0.01, PAD_Z[0], -1))
        xa, xb = side(s, DOCK_HALF - 2.2 - TIE_SLOT[0], DOCK_HALF - 2.2)
        d = d.cut(box(xa, xb, y0 - 1, yf + 1, SHOE_Z0 + 1, SHOE_Z0 + 1 + TIE_SLOT[1]))
    # shelf under the camera: a 1/4-20 screw from below through the slot locks it on
    d = d.union(rbox(-SHELF_HALF, SHELF_HALF, y0, RS_BACK + SHELF_LEN, SHELF_BOT, SHELF_TOP, 1.0))
    r = TRIPOD_D / 2
    d = d.cut(box(-r, r, RS_BACK + TRIPOD_SLOT[0] + r, RS_BACK + TRIPOD_SLOT[1] - r, SHELF_BOT - 1, SHELF_TOP + 1))
    for ys in (TRIPOD_SLOT[0] + r, TRIPOD_SLOT[1] - r):
        d = d.cut(cq.Workplane("XY").circle(r).extrude(SHELF_T + 2)
                  .translate((0, RS_BACK + ys, SHELF_BOT - 1)))
    return d


def make_rs_shoe():
    """Stays on the camera: 2 x M3x6 countersunk into the two threads on its back.
    Modelled where it sits when docked."""
    half = SHOE_W / 2
    sh = dovetail(half, SHOE_Z0, SHOE_Z0 + SHOE_H)
    slot = PRONG_X + PRONG_CLR
    sh = sh.cut(box(-slot, slot, DOCK_Y - 1, RS_BACK + 1, SHOE_Z0 - 1, SHOE_Z0 + PRONG_L + 1.5))
    recess_z = BUMP_Z + PRONG_CLR + DETENT_PRELOAD
    for s in (-1, 1):
        sh = sh.cut(prism_y(detent(s, slot - 0.01, recess_z, grow=0.6), DOCK_Y - 1, RS_BACK + 1))
        sh = sh.cut(prism_y([(s * (half + 0.1), SHOE_Z0 - 0.1), (s * (half - 3.0), SHOE_Z0 - 0.1),
                             (s * (half + 0.1), SHOE_Z0 + 6.0)], DOCK_Y - 1, RS_BACK + 1))   # lead-in
        sh = sh.cut(cyl_y(M3_HOLE / 2, DOCK_Y - 1, RS_BACK + 1, s * RS_M3_PITCH / 2, RS_Z))
        sh = sh.cut(csk_y(s * RS_M3_PITCH / 2, DOCK_Y - 0.01, RS_Z, 1))
    return sh


# ------------------------------------------------------------------ COUPON
def fit_A_pocket_ring():
    """4 mm outline of the pocket. Lay the case in it, ports over the closed end."""
    H = 4.0
    r = rbox(-OX, OX, 0, H, ZB, Z_TOP, R_OUT)
    r = r.cut(box(-PW / 2, PW / 2, -1, H + 1, 0, PL))
    r = r.cut(box(SD_X - 9, SD_X + 9, 1.5, H + 1, PL - 0.01, Z_TOP + 1))    # microSD relief
    return r


# ------------------------------------------------------------------ EXPORT
def export(wp, name, step=True):
    os.makedirs(OUT, exist_ok=True)
    bb = wp.val().BoundingBox()
    wp = wp.translate((-(bb.xmin + bb.xmax) / 2, -(bb.ymin + bb.ymax) / 2, -bb.zmin))
    cq.exporters.export(wp, os.path.join(OUT, name + ".stl"), tolerance=0.02, angularTolerance=0.15)
    if step:
        cq.exporters.export(wp, os.path.join(OUT, name + ".step"))


if __name__ == "__main__":
    tray, cover = make_tray(), make_cover()
    head, info = make_cam_head()
    # print orientations (same as v0.5): tray back-down, cover front-down, head front-down
    export(tray.rotate((0, 0, 0), (1, 0, 0), 90), "tray_print")
    export(cover.rotate((0, 0, 0), (1, 0, 0), -90), "cover_print")
    export(head.rotate((0, 0, 0), (1, 0, 0), -90), "cam_head_print")
    export(fit_A_pocket_ring().rotate((0, 0, 0), (1, 0, 0), 90), "fit_A_pocket_ring", step=False)
    dock, shoe = make_rs_dock(), make_rs_shoe()          # both print back-down
    export(dock.rotate((0, 0, 0), (1, 0, 0), 90), "rs_dock_print")
    export(shoe.rotate((0, 0, 0), (1, 0, 0), 90), "rs_shoe_print")
    asm = (cq.Assembly().add(tray, name="tray").add(cover, name="cover")
           .add(place_head(head, 15), name="cam_head")
           .add(dock, name="rs_dock").add(shoe, name="rs_shoe"))
    asm.export(os.path.join(OUT, "assembly_as_worn.step"))
    print("pocket %.1f x %.1f x %.1f | body %.1f wide, %.1f deep, %.1f tall"
          % (PW, PL, POCKET_T, 2 * (OX + RAIL_X), Y_FRONT, Z_TOP - ZB))
