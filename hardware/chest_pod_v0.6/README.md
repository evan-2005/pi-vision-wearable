# Chest pod v0.6

Raspberry Pi 5 in its aluminium armour dual-fan case + Camera Module 3 Wide, worn on one chest band.
Same layout and print orientation as v0.5; resized from published dimensions.

**Print this:** `out/plate_v06_all_parts.3mf`: everything in one print (tray, cover, camera head, RealSense dock and shoe; 256 mm bed, about 76 cm³).

## Size

| | Printed v0.2 (`plate_2_final_parts`) | v0.5 | **v0.6** |
|---|---|---|---|
| Pocket (W × L × depth) | 65.6 × 100.6 × 31.5 | 60.3 × 89.8 × 30.9 | **60.3 × 89.8 × 25.0** |
| Body width incl. strap loops | 94.4 | 89.1 | **79.1** |
| Body depth off the chest | about 48 | about 40 | **33.8** |
| Plastic | 83 cm³ | 58 cm³ | **61 cm³** |

## Where the numbers come from

| Dimension | Value | Source |
|---|---|---|
| Pi 5 board | 85 × 56 mm | [Pi 5 mechanical drawing](https://datasheets.raspberrypi.com/rpi5/raspberry-pi-5-mechanical-drawing.pdf) |
| USB-A / Ethernet overhang | 3.0 mm | same |
| USB-C / HDMI overhang | 1.7 mm | measured off the same drawing's geometry |
| USB-C centre | 11.2 mm from the microSD edge | same |
| Camera connector used | 54.9 mm from the microSD edge, ribbon centre 8.4 mm from the HDMI edge | measured off the drawing; matches your photos |
| Armour dual-fan case | 87 × 56 × 24 mm | [seller spec for this style of case](https://www.kiwi-electronics.com/en/heat-sink-case-with-dual-fan-for-rpi-5-black-19935); your photos agree on thickness |
| Camera Module 3 Wide | PCB 25 × 23.862 × 1.12, holes 21 × 12.5, lens centre 14.4 from the far edge, lens tip 8.3 above the PCB | [Camera Module 3 Wide drawing](https://datasheets.raspberrypi.com/camera/camera-module-3-wide-mechanical-drawing.pdf) |
| Fan positions, board height inside the case (6.2 mm) | | estimated from your photos |

## Check before the 4-hour print

The case size is a seller's figure, not a measurement of your unit. With a ruler:

1. **Thickness**, back of the case to the top of the fans: expected 24 mm. Anything from 23.5 to 25 fits (spring tongues in the cover take up the difference).
2. **Width** across the board including the USB-C/HDMI socket tips: pocket is 60.3, same as the v0.5 that fit.
3. **Length** of the aluminium shell, without the USB ports: pocket is 89.8, same as the v0.5 that fit.

Or print `out/fit_A_pocket_ring.stl` (10 minutes) and lay the case in it.
If a number is off, change `CASE_T` / `CASE_W` / `CASE_L` in `chestpod.py` and re-run.

## What changed from v0.5

- **Pocket width and length back to v0.5 (60.3 × 89.8):** the seller-spec 58.7 × 88.0 was too tight, the case could not sit flat on the back plate, rode over the bottom ledge and slid out the open bottom. Depth stays 25 mm (seller spec 24 mm for the whole case, heatsink and fans included; v0.5's 30.9 was too deep).
- **Bottom ledge 5 mm deep (was 4) + corner lip:** the ledge under the case's back edge runs the full width, and the corner beside the Ethernet jack stays closed for the full depth, so the case also sits on that corner. See `out/fit_bottom.png` and `out/fit_section.png`.
- **Bottom front stop:** a bar inside the cover crosses the case face just above the USB/Ethernet end, so the bottom of the case cannot swing forward off the ledge and drop out. It stops 1 mm short of a 24 mm case.
- **Thinner:** the pocket was 31.5 mm deep for a 24 mm case.
- **Narrower:** the 12 mm strap wings and separate screw pads are now one slim rail per side. The band wraps the bar between the two screw pillars.
- **Spring tongues** in the cover press the case onto the back plate, so it does not rattle and a slightly thicker or thinner case still fits.
- **Comfort:** rounded corners, chamfered chest-side edge, lower lanyard tab.
- **Camera head:** lens height corrected to 8.3 mm (was 11.3), so the head is shallower and the lens sits 0.5 mm behind the front face.
- **Power-button poke hole** in the top wall, next to the microSD window.
- **Cooling:** unchanged idea. Fans draw through the front grille, air leaves through the top slots and the open bottom.

## Layout (seen from the front, as someone else sees it worn)

- Camera head top LEFT, above the ribbon
- USB-C window in the LEFT wall near the top
- Ethernet bottom left, USB-A ×2 bottom centre and right; the bottom is open
- GPIO slot on the RIGHT of the cover (button wires for pins 1, 9, 11 come out here)
- Fan grille right of centre

## Print

0.20 mm layers, 3 walls, 20 % infill, no supports, brim on. ABS or PETG (PLA softens at 55–60 °C).
Tray prints back-down, cover and camera head front-down, as on the v0.5 plate.

## Hardware (unchanged)

- 4 × M3×16 + 4 × M3 nuts: cover to tray (nuts slide into the pillar slots from the side)
- 1 × M3×40 + nut: camera tilt hinge (head in the inner ear's counterbore, nut in the outer ear's hex trap; the tip pokes 1.8 mm out. M3×35 is too short to reach the nut)
- 4 × M2 self-tapping screws: camera to head
- 25 mm webbing band; optional neck cord through the top tab

## Assembly

**Step-by-step pictures: [ASSEMBLY.md](ASSEMBLY.md).** Short version:

1. Slide the 4 nuts into the pillar slots.
2. Stand the case in the tray, ports toward the open bottom, USB-C facing the left-wall window.
3. Lay the ribbon up the left column on top of the case. Store the spare length as one flat S-fold there.
4. Screw the camera into the head, plug the ribbon in from below, bolt the head between the ears with the ribbon behind the bolt.
5. Lower the cover; the ribbon slides into the open-backed slit. Fit the 4 screws (with the RealSense dock: top 2 only, the dock's M3×25 screws take the bottom 2).
6. Thread the band: in front of each bar, through the slot, across the back of the pod.

## RealSense D435i dock (add-on)

**Print this:** `out/plate_v06_realsense_dock.3mf` (dock + shoe, about 15 cm³, about an hour). It is also on `plate_v06_all_parts.3mf`; use this plate only to print the dock by itself.
The tray, cover and camera head are unchanged: nothing already printed needs reprinting.

- **Shoe** stays on the camera, screwed into the two M3 threads on its back.
- **Dock** sits on the front of the cover, below the fan grille, held by the two lower cover screws.
- **Shelf + tripod screw:** a shelf under the camera has a slot for a 1/4"-20 screw into the camera's tripod thread (bottom centre). With it fitted, the camera cannot lift out at all; the dovetail and click only hold it while you fit the screw.
- **On:** drop the shoe into the dovetail from above, push down until it clicks, then fit the tripod screw from below.
  **Off:** take out the tripod screw, unplug the USB-C and pull the camera straight up (about 1 kg of pull).
- The camera sits level across the bottom front, 6.5 mm off the cover, and stays out of the
  Camera Module 3's picture at every tilt step.

| Dimension | Value | Source |
|---|---|---|
| D435i body | 90 × 25 × 25.05 mm, 75 g | [D400 datasheet 337029-017](https://www.realsenseai.com/wp-content/uploads/2026/03/RealSense-D400-Series-Datasheet-Mar-2026.pdf), table 3-52 |
| Back mounting threads | 2 × M3, 45 mm apart, max insertion 3 mm, 0.4 Nm | same, figure 10-9 |
| USB cable diameter (`CABLE_D`) | 4.5 mm | assumed: measure yours and re-run if it is not 4 to 5 mm |

### Extra hardware

- 2 × **M3×6 countersunk**: shoe to camera. Not longer: the threads are 3 mm deep, and M3×6 goes in 2.5.
- 2 × **M3×25 countersunk**: replace the two lower M3×16 cover screws and go through the dock.
- 1 × **1/4"-20 × 3/8" (9.5 mm) screw + flat washer**: shelf to the camera's tripod thread. The shelf is 4 mm thick, so 3/8" goes about 4–5 mm into the camera. Don't go longer than 3/8". A camera thumb screw with that thread length works too and needs no tool.
- A **short USB 3 cable, USB-C to USB-A, 0.3 m, with a right-angle USB-C plug**. The 1 m cable in
  the box works but leaves about 0.8 m to tie up, and its straight plug sticks 3 cm out past the camera.

### Fitting

1. Screw the shoe to the back of the camera, countersinks facing you, slot opening downward.
2. Take out the two lower cover screws, lay the dock on the cover with the clips at the bottom,
   refit with the M3×25 screws.
3. Slide the camera in until it clicks.
4. Fit the tripod screw (with its washer) up through the shelf slot and tighten by hand.

### Cable route

1. USB-C into the end of the camera, cable heading down.
2. Press the cable into the clip under that end of the dock, run it along the bottom edge and into
   the second clip. The clips are 12 mm deep, so a second pass of spare cable fits on top. The cable passes under the shelf.
3. One U-turn below the pod and up into a **blue** USB-A port.
4. Spare length: fold it and strap it to the dock with a velcro tie through the slot at either end.

The cable stays clipped to the pod when the camera comes off, so only the USB-C plug has to be pulled.
There is a clip and a tie slot on both sides, so the route works whichever end the port is on.

## Regenerate

```
pip install cadquery trimesh matplotlib
python chestpod.py && python check.py && python plates.py
python build_guide.py   # optional: ASSEMBLY.md pictures + out/build_guide.pdf
```

`check.py` fails if the case, plugs, ribbon, button wires or camera collide with any part, at tilts from -15° to 45°.
It also fails if the D435i cannot be lifted straight out, covers the fan grille, or if the detent or cable clip would be overstrained.
