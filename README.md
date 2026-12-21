# Pi Vision Wearable

A camera you wear on your chest that tells you, out loud, what is in front of you.

I built it for people who are blind or have low vision. You press one button and a
voice in your headset describes the scene, reads a sign, or tells you which banknote
you're holding. It runs on a Raspberry Pi 5 and never needs the internet, so no
picture of you or the people around you leaves the device.

<p align="center">
  <img src="docs/images/worn.jpg" width="420" alt="A woman sitting in a restaurant booth, wearing the device in the middle of her chest on a black band">
  <br>
  <em>One of the people who tried it, wearing the finished device. Shared with her permission.</em>
</p>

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

**Jump to:** [What it can do](#what-it-can-do) · [What it sees](#what-it-sees) ·
[How it works](#how-it-works) · [How I designed it](#how-i-designed-it) ·
[How well it works](#how-well-it-works) · [Build one](#build-one)

## Why I made it

A white cane finds an obstacle once it's within reach. It can't tell you what the
obstacle is, and it can't read a price tag or a medicine label. Phone apps can do some
of that, but you have to hold and aim the phone with the hand that would be holding the
cane, and some of them need a connection. Wearables that do the job exist too. The ones
I compared cost roughly RM 8,000 to RM 19,000.

I wanted something hands-free that works offline, for about the price of a mid-range
phone. I also wanted it to admit when it isn't sure, because someone who can't see the
answer can't check it either.

## What it can do

| You want to | You do this | It says something like |
|---|---|---|
| Know what's ahead | Press once | "1 person and 1 bottle ahead. Nearest bottle straight ahead, about a metre." |
| Read a sign, label or page | Press twice | The text itself |
| Find something | Hold, then ask "where is my bottle" after the beep | "Bottle straight ahead, about a metre." |
| Check a banknote | Hold, then ask "what note is this" | "This looks like a 20 ringgit note." |
| Know how someone looks | Hold, then ask "how does she look" | "Someone who looks happy" |
| Turn it off | Hold for 5 seconds, then say "yes" | "Shutting down." |

There's no screen and no menu to memorise. The button is big enough to find by touch.

### What a normal day with it looks like

1. **Switch it on.** Plug in the power bank. It's ready for a press in about 23 seconds,
   with no Wi-Fi needed, and says "Ready" once your headset connects. If you turned the
   headset on late, it keeps trying to connect every 15 seconds.
2. **Press the button.** You hear "Detecting" straight away so you know it noticed, then
   the answer a few seconds later.
3. **Talk to it if you prefer.** Hold the button, wait for the beep and ask. It stops
   listening when you stop talking.
4. **Switch it off.** Hold for five seconds. It asks "Turn off?" and stays on unless
   it hears a clear "yes". If no headset is connected it can't ask, so it just turns off.
   Give it about ten seconds before you unplug it.

### Things you can say

You don't need the exact words. It listens for key words in what you say.

| For | Try saying |
|---|---|
| The scene | "What is in front of me", "describe", "what do you see" |
| Text | "Read this", "what does the sign say" |
| An object | "Where is my bottle", "find a chair", "how far is the person" |
| A banknote | "What note is this", "how much money" |
| A face | "How does she look", "how do they look" |

If it doesn't understand, it says so and asks you to try again. It never guesses which
function you wanted.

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

Distances are spoken roughly on purpose: "less than a metre", "about 2 metres". Saying
"1.37 metres" would promise an accuracy it doesn't have.

### Reading faces

Ask "how does she look" and it finds up to three of the nearest faces and says something
like *"someone who looks happy"*. The wording is always "looks", never "is", because a
computer reading a face is only guessing. If a face is too far away, it tells you that
someone is there but too far to read.

## How it works

Everything happens on the Raspberry Pi in the pod:

```
 button or voice  →  camera takes a picture  →  the Pi works it out  →  a voice in your headset
                      (+ depth camera)
```

| Job | What does it |
|---|---|
| Recognising objects | YOLOv8n, a small object detector, in about 0.14 seconds per picture |
| Measuring distance | The RealSense D435i, or the object's apparent size if it isn't connected |
| Reading text | My own text finder locates and straightens each block, then Tesseract reads it |
| Reading banknotes | The printed number and words, checked against the colour of the note |
| Reading faces | YuNet finds the face and FER+ names the expression |
| Understanding you | Vosk, listening for a fixed set of phrases |
| Talking back | Piper, over Bluetooth |

Reading text took the most work. Give a text reader a whole photo and it finds "words"
in carpets and shadows. So the device first looks for shapes that resemble lines of
text, turns them level, and throws away anything it isn't confident about. When there's
nothing to read, it's supposed to stay quiet.

### When something goes wrong

| If | Then |
|---|---|
| The depth camera is unplugged | It estimates distance from size and still answers |
| The headset drops out | It keeps asking the headset to reconnect, and says "Ready" when it's back |
| A function hits an error | It says "Sorry, something went wrong" and carries on |
| The program crashes | It restarts by itself after 5 seconds |

### Your privacy

No picture is ever uploaded, and there's no account or subscription. In everyday use the
device doesn't keep a picture of each press either: that's a testing option, and it's
switched off when it runs by itself.

## How I designed it

My first prototype lived in a pouch. The camera wobbled, the heat had nowhere to go, and I could
barely reach the ports. So I designed a proper case for it and kept reprinting until
the fit was right.

![Three printed cases side by side, getting smaller, with the finished device on the right](docs/images/pod-versions.jpg)

Two earlier prints, and the one I ended up with. My first case was too loose because I
left extra room to be safe, and I hadn't allowed for plastic shrinking as it cools.
After that I measured the Pi's case with a caliper and worked from there.

![Four versions of the pod drawn at the same scale, each slimmer than the last](docs/images/cad-versions.png)

| Version | Width × depth off the chest | What changed |
|---|---|---|
| 0.1 | 88.4 × 43.5 mm | First design. I mirrored the ports by mistake |
| 0.4 | 88.6 × 41.6 mm | Camera moved above its ribbon, bottom left open so cables hang down |
| 0.5 | 89.1 × 37.9 mm | Slimmer, with more clearance for ABS |
| **0.6.1** | **79.1 × 33.8 mm** | Narrower, rounded corners, springs that hold the Pi, and a dock for the depth camera |

<table>
  <tr>
    <td width="40%"><img src="docs/images/pod-inside.jpg" alt="An earlier version of the printed tray with the Raspberry Pi inside and the orange camera ribbon held up"></td>
    <td>
      <b>An earlier version, mid-build.</b> You can see how it fits together: the Pi, in its
      metal case with two fans, lies in the printed tray, and the orange ribbon runs to the
      camera. The final pod keeps the same idea in a slimmer body.
    </td>
  </tr>
</table>

### The final design

![Labelled CAD drawing of the final pod from the front, side, back and three-quarter view](docs/images/cad-views.png)

The final version (v0.6.1) is 79 mm wide and sits 34 mm off your chest, or 65 mm with
the depth camera on. A few details:

- The camera head tilts and clicks every 15°, because everyone's chest sits at a
  different angle and you may want it looking down at a table.
- Little spring tongues inside the cover press on the Pi, so nothing rattles.
- Air comes in through the front grille and leaves through the top and the open bottom.
- The depth camera slides into its own dock and lifts out again. Take it off and
  everything still works.

It's five printed parts, about 80 g of plastic. I used ABS because the Pi gets warm and
ABS holds its shape better than PLA.

![The five printed parts: tray, cover, camera head, depth camera dock and camera shoe. The cover is shown from both sides](docs/images/cad-parts.png)

This is the order the final pod goes together:

![Eight drawings showing the assembly order of the final pod, from the camera shoe to the depth camera sliding into its dock](docs/images/cad-assembly.png)

I chose the chest because the Pi, its case and the depth camera are too heavy for a pair
of glasses, and because the camera then points wherever your body faces. The back is
flat. A curved one would fit one person well and others worse, though I haven't tried
the pod on many different body shapes.

### Print your own

Everything is in [`hardware/chest_pod_v0.6`](hardware/chest_pod_v0.6/):

- [All five parts on one print plate (3MF)](hardware/chest_pod_v0.6/out/plate_v06_all_parts.3mf)
- [A 10-minute test ring (STL)](hardware/chest_pod_v0.6/out/fit_A_pocket_ring.stl), to check that your Pi case fits before you print the rest
- [The whole assembly (STEP)](hardware/chest_pod_v0.6/out/chest_pod_v0.6.1_full_assembly.step), for Fusion or any other CAD program
- [Step-by-step assembly with pictures](hardware/chest_pod_v0.6/ASSEMBLY.md) and the screw list
- [Print settings and dimensions](hardware/chest_pod_v0.6/README.md)
- [The model itself](hardware/chest_pod_v0.6/chestpod.py), written in Python with CadQuery, so you can change a number and rebuild it

## How well it works

I tested it on two desks in December 2026, using the finished device unless noted.

| Test | Result |
|---|---|
| Finding the object I asked for | 23 of 24 tries |
| Reading large print (36 pt) | Perfect, 5 of 5 |
| Reading smaller print (12 and 18 pt) | About 1 to 5% of characters wrong |
| Staying quiet when there's no text | 9 of 10 tries |
| Reading the front of an RM5, RM10 or RM20 | 9 of 15 tries |
| Speaking a wrong banknote value | 0 of 48 tries |
| Naming a facial expression | 74.8% of 3,546 test photos, run on a laptop |
| An hour of simulated use | 91 uses, no errors |
| Battery | Still going after 6 hours on a 10,000 mAh bank |

It's good with happy faces and poor with sad ones, so treat expressions as a hint. Since
the banknote test I've taught it to read all six ringgit notes. On published photos it
got 53 of 71 right and 2 wrong.

### How fast it answers

![Bar chart of the time each function takes to start speaking its answer](docs/images/answer-times.png)

With the headset on, describing a scene or finding an object takes about 4 seconds, and a
banknote takes about 10. The blue bars were timed without a headset, so they leave out
the time spent playing the "Detecting" cue and real use is a bit slower. I was aiming
for 2 seconds. It isn't there yet, mostly because the depth camera, the cue and the
voice each take longer than recognising the objects does.

The full numbers are in [docs/TECHNICAL.md](docs/TECHNICAL.md). My Capstone 2 report,
*Wearable System for Real-Time Multi-Class Object Detection with Assistive Feedback*,
has the complete story, including what went wrong along the way.

## What it can't do yet

Please don't swap your cane or guide dog for it. It adds information they can't give,
and that's all it's meant to do.

I haven't tested it with blind users yet. That study comes next, once it has ethics
approval. It also hasn't been tried outdoors or while walking. It only speaks English, it's
a bit slow when checking banknotes, and it could be more comfortable to wear. While it's
reading a long page you can't interrupt it.

What I plan to work on, in order:

1. Try all six banknotes live on the device, and learn to read their backs.
2. Speed it up with a faster cable for the depth camera, and by taking the picture while
   the cue is still playing.
3. Line up the two cameras properly so distances are more reliable.
4. Teach it things people ask for, such as keys, doors, wallets and steps.
5. Run a proper study with blind users.
6. Make it lighter and more comfortable.

## Build one

<table>
  <tr>
    <td width="40%"><img src="docs/images/kit.jpg" alt="The electronics laid out: Raspberry Pi 5 with its camera, open-ear headset and power bank"></td>
    <td>
      <b>The electronics before they go in the pod.</b> The Pi in its case with the camera
      attached, an open-ear headset that leaves your ears free for traffic and people, and
      a power bank that goes in your pocket.
    </td>
  </tr>
</table>

| Part | What I used | About |
|---|---|---|
| Computer | Raspberry Pi 5, 8 GB | RM 450 |
| Camera | Camera Module 3 Wide, plus the Pi 5 ribbon | RM 190 |
| Cooling | Metal case with two fans | RM 40 |
| Headset | Open-ear Bluetooth, with a microphone | RM 100 |
| Power bank | 10,000 mAh USB-C, at least 5 V / 3 A | RM 60 |
| Storage | 32 GB microSD | RM 40 |
| Button | Any push button | RM 5 |
| Band, cables, screws | 25 mm chest band | RM 100 |
| Printed pod | About 80 g of ABS | RM 7 |
| **Total** | | **RM 992** |
| Depth camera (optional) | Intel RealSense D435i | RM 2,047 |

These are indicative prices, so check them before you buy.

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
