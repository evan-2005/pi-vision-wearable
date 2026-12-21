# Pi Vision Wearable

A camera you wear on your chest that tells you, out loud, what is in front of you.

I built it for people who are blind or have low vision. You press one button and a
voice in your headset describes the scene, reads a sign, or tells you which banknote
you're holding. It runs on a Raspberry Pi 5 and never needs the internet, so no
picture of you or the people around you leaves the device.

<table>
  <tr>
    <td width="33%"><img src="docs/images/pod-front.jpg" alt="Front of the finished device: a black 3D-printed pod with a small camera on top, a red push button beside it and a silver depth camera across the bottom"></td>
    <td width="33%"><img src="docs/images/pod-side.jpg" alt="Side of the device held in a hand, showing the button wires and the chest band"></td>
    <td width="33%"><img src="docs/images/pod-back.jpg" alt="Flat back of the device with the chest band running across it"></td>
  </tr>
  <tr>
    <td align="center">Front</td>
    <td align="center">Side</td>
    <td align="center">Back, against your chest</td>
  </tr>
</table>

The small camera on top is the eye. The silver bar underneath is an optional depth
camera that measures how far away things are, and the red button is the only control.

## What it can do

| You want to | You do this | It says something like |
|---|---|---|
| Know what's ahead | Press once | "1 person and 1 bottle ahead. Nearest bottle straight ahead, about a metre." |
| Read a sign, label or page | Press twice | The text itself |
| Find something | Hold, then ask "where is my bottle" after the beep | "Bottle straight ahead, about a metre." |
| Check a banknote | Hold, then ask "what note is this" | "This looks like a 20 ringgit note." |
| Know how someone looks | Hold, then ask "how does she look" | "Someone who looks happy" |
| Turn it off | Hold for 5 seconds, then say "yes" | "Shutting down." |

There's no screen and no menu to memorise. When you switch it on, it says "Ready"
once your headset is connected.

## What it sees

These are real results. The green boxes are drawn by the device's own code, and the
line along the bottom is the sentence it speaks.

### Describing a scene

![A desk with a person, a bottle and a keyboard boxed in green, and the desk itself labelled as a bed](docs/images/sees-scene.jpg)

*"1 person, 1 bottle, 1 keyboard and 1 bed ahead. Nearest bed straight ahead, less than a metre."*

It got the person and the bottle right. The "bed" is my desk, and the "keyboard" is my
desk mat. I left this one in because it's an honest picture of how the device behaves:
useful, and sometimes wrong.

### Finding one thing

![The same desk with only the bottle boxed](docs/images/sees-find.jpg)

*"Bottle straight ahead, about a metre."*

This is the same moment, but now I've asked only for the bottle, so it ignores
everything else. It can look for about 80 kinds of everyday object. Keys, doors and
wallets aren't among them yet, and if you ask, it tells you it can't look for that.

### Reading text

![A library sign listing subjects from Naval Science to Ocean Engineering, with the text it read underneath](docs/images/sees-text.jpg)

*"Naval Science Newspapers Nuclear engineering Nursing Nutrition Occult Sciences Ocean Engineering"*

Hold a page 25 to 30 cm from the camera and it copes well, even when the page is
tilted. Large print came out perfect in every test. With small print it sometimes
drops or misreads a word.

### Checking a banknote

<table>
  <tr>
    <td width="50%"><img src="docs/images/sees-banknote.jpg" alt="A 20 ringgit note held in a hand"></td>
    <td width="50%"><img src="docs/images/sees-banknote-unsure.jpg" alt="A 50 ringgit note lying on papers on a desk"></td>
  </tr>
  <tr>
    <td>"This looks like a 20 ringgit note."</td>
    <td>"I can see 50. It may be a 50 ringgit note, but I am not sure."</td>
  </tr>
</table>

A wrong answer about money is worse than no answer. If the device isn't sure, it says
so. In 48 tries on the finished device it never spoke a wrong value, though it often
couldn't read the note at all, especially the back. It can't tell you whether a note
is genuine.

<sub>The library sign and the RM20 are phone photos that I ran through the device's code. The other pictures came from the device's own camera.</sub>

### Seeing distance

![Depth picture in which the nearby desk is red and the far wall is blue](test-shots/2026-11-16/depth-map.jpg)

This is the depth camera's view: red is near, blue is far, and black is where it got no
reading. Without it, the device
guesses distance from how big an object looks. That's fine for a bottle and poor for a
person standing close by.

## How I designed it

My first prototype lived in a pouch. The camera wobbled, the heat had nowhere to go, and I could
barely reach the ports. So I designed a proper case for it and kept reprinting until
the fit was right.

![Three printed cases side by side, getting smaller, with the finished device on the right](docs/images/pod-versions.jpg)

Two earlier prints, and the one I ended up with. My first case was too loose because I
left extra room to be safe, and I hadn't allowed for plastic shrinking as it cools.
After that I measured the Pi's case with a caliper and worked from there.

![Labelled CAD drawing of the final pod from the front, side, back and three-quarter view](docs/images/cad-views.png)

The final version (v0.6.1) is 79 mm wide and sits 34 mm off your chest, or 65 mm with
the depth camera on. A few details:

- The camera head tilts and clicks every 15°, because everyone's chest sits at a
  different angle and you may want it looking down at a table.
- Little spring tongues inside the cover press on the Pi, so nothing rattles.
- Air comes in through the front grille and leaves through the top and the open bottom.
- The depth camera slides into its own dock and lifts out again. Take it off and
  everything still works.

It's five printed parts, about 80 g of ABS plastic in total:

![The five printed parts: tray, cover, camera head, depth camera dock and camera shoe. The cover is shown from both sides](docs/images/cad-parts.png)

<table>
  <tr>
    <td width="50%"><img src="docs/images/kit.jpg" alt="The electronics laid out: Raspberry Pi 5 with its camera, open-ear headset and power bank"></td>
    <td width="50%"><img src="docs/images/pod-inside.jpg" alt="The Raspberry Pi sitting inside the printed tray with the orange camera ribbon coming out of the top"></td>
  </tr>
  <tr>
    <td>What goes with it: the Pi and camera, an open-ear headset that leaves your ears free for traffic, and a power bank for your pocket.</td>
    <td>The Pi sitting in the printed tray, before the cover goes on.</td>
  </tr>
</table>

### Print your own

Everything is in [`hardware/chest_pod_v0.6`](hardware/chest_pod_v0.6/):

- [All five parts on one print plate (3MF)](hardware/chest_pod_v0.6/out/plate_v06_all_parts.3mf)
- [A 10-minute test ring (STL)](hardware/chest_pod_v0.6/out/fit_A_pocket_ring.stl), to check that your Pi case fits before you print the rest
- [The whole assembly (STEP)](hardware/chest_pod_v0.6/out/chest_pod_v0.6.1_full_assembly.step), for Fusion or any other CAD program
- [Step-by-step assembly with pictures](hardware/chest_pod_v0.6/ASSEMBLY.md) and the screw list
- [Print settings and dimensions](hardware/chest_pod_v0.6/README.md)
- [The model itself](hardware/chest_pod_v0.6/chestpod.py), written in Python with CadQuery, so you can change a number and rebuild it

## How well it works

I tested it on two desks in December 2026. The short version:

- It answers in about 4 seconds when describing a scene with the depth camera on.
  You hear "Detecting" about half a second after you press.
- It found the object I asked for in 23 of 24 tries.
- With a scene that had no text to read, it correctly stayed quiet 9 times out of 10.
- Reading facial expressions was right for about 75% of 3,546 test photos. It's good
  with happy faces and poor with sad ones, so treat it as a hint.
- It was still running after 6 hours on a 10,000 mAh power bank.

The parts cost about RM 990, or about RM 3,040 with the depth camera.

The full numbers are in [docs/TECHNICAL.md](docs/TECHNICAL.md). My Capstone 2 report,
*Wearable System for Real-Time Multi-Class Object Detection with Assistive Feedback*,
has the complete story, including what went wrong along the way.

## What it can't do yet

Please don't swap your cane or guide dog for it. It adds information they can't give,
and that's all it's meant to do.

I haven't tested it with blind users yet. That study comes next, once it has ethics
approval. It also hasn't been tried outdoors or while walking. It only speaks English, it's
a bit slow when checking banknotes (around 10 seconds), and it could be more
comfortable to wear.

## Build one

You'll need a Raspberry Pi 5 (I used the 8 GB one), a Camera Module 3 Wide, a push
button, a Bluetooth headset with a microphone, and a USB-C power bank that can give
5 V / 3 A. The Intel RealSense D435i depth camera is optional.

On a fresh Raspberry Pi OS (64-bit, Trixie):

```bash
git clone https://github.com/evan-2005/pi-vision-wearable.git ~/fyp-src
cd ~/fyp-src
bash install.sh
```

Then follow [docs/SETUP.md](docs/SETUP.md) to pair the headset, wire the button and
make it start by itself. You only need the internet for this part.

## Thanks

This was my final-year project at Sunway University. It stands on YOLOv8 (Ultralytics),
NCNN, Tesseract, Piper, Vosk, OpenCV and Picamera2. Banknote testing also used the
[Ringgit Currency Detection](https://universe.roboflow.com/rafflesia/ringgit-currency-detection)
photos by Rafflesia (CC BY 4.0).
