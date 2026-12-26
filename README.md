# SilentSignal: Sound-Recognition Alert Device on a Custom ESP32-S3 PCB

SilentSignal is a compact, portable device that recognizes everyday sounds, such as door knocks, doorbells, ringing phones and crying babies, and converts them into visual and vibration alerts. Built around an ESP32-S3 on a custom PCB, it processes audio entirely on-device without requiring a smartphone or internet connection. It features two sound recognition methods: FFT-based signal processing with custom classification rules, and a newer [AI-based approach (TinyML)](#ai-version-tinyml) using an embedded neural network.

<p align="center"><img src="photos/doorbell-alert.jpg" width="540" alt="Assembled SilentSignal showing SOUND DOORBELL and ALERT ON with a green light"></p>

## Demo

[![Watch the SilentSignal demo](demo/thumbnail.jpg)](https://drive.google.com/drive/folders/1lR7-XOtbjbr-1g2CZhOcnTWcJ0QZLij1)

*30-second demo: SilentSignal detecting sounds (blue = other, green = doorbell, red = knock) and the CONFIRM button clearing an alert. Click the image to watch it on Google Drive.*

**[▶ Watch the demo video on Google Drive](https://drive.google.com/drive/folders/1lR7-XOtbjbr-1g2CZhOcnTWcJ0QZLij1)**

## Why I built this

Throughout high school, I have been actively involved with [Sparkling Elder’s Fund](https://sparklingeldersfund.wixsite.com/sparklingeldersfund), a student-led nonprofit organization in Ontario, Canada, dedicated to connecting with seniors and raising awareness of the challenges they face. During the summer of 2026, my team and I visited a local nursing home housing hundreds of residents, most of whom were over the age of 80.

I noticed that many residents experienced hearing loss, making it difficult for them to hear nurses calling or knocking on their doors. As a result, they often had to leave their doors open, compromising their privacy and independence. Many also felt embarrassed when they were unable to respond promptly.

Although existing solutions such as smart doorbells, smartphone applications, and Wi-Fi-enabled alert systems are available, they can be complicated for seniors to learn and operate. Inspired by these observations, I wanted to develop a simple, accessible, and standalone alternative that helps seniors maintain their privacy without relying on complex technology.

### Design Objectives

- **Multisensory alerts:** Provide clear visual and tactile notifications through LED lights, on-screen messages, and vibrations.
- **Ease of use:** Incorporate an intuitive two-button interface that requires minimal technical knowledge.
- **Portability:** Maintain a compact and lightweight design suitable for placement in a resident’s room or wearing on the wrist.

## What I did

- **Designed a custom PCB** in Altium: ESP32-S3 module, INMP441 digital microphone, OLED, RGB LED, vibration motor driver, buttons, USB-to-serial and a 3.3 V regulator.
- **Wrote the firmware** in C with ESP-IDF and FreeRTOS, using three tasks: one for audio, one for the display and one for the LED and motor.
- **Built a sound classifier from scratch:** a 256-point FFT plus rules on loudness and pitch over several frames.
- **Added an AI version (TinyML):** a small neural network that runs on the device and gave far fewer false alerts than the rules on the same recordings.
- **Expanded the AI to six named sounds:** knock, doorbell, phone, talking, baby crying and siren, each with its own light colour and on-screen name.
- **Added modes and controls:** NORMAL alerts on both sounds, KNOCK or DOORBELL alert on only one, and a CONFIRM button clears the alert.
- **Assembled and tested the board,** then fixed the LED and motor wiring by hand (visible in the photos).

## How it works

These steps describe the original rule-based version. The [AI version](#ai-version-tinyml) is covered further down.

1. The microphone sends audio to the ESP32-S3 at 16,000 samples per second.
2. Every 256 samples (16 ms), the firmware measures how loud the frame is and runs an FFT to find the strongest frequency.
3. **Knock:** a sudden loud spike that dies away quickly and isn't a clean tone.
4. **Doorbell:** at least 8 of the last 16 frames are a steady tone between 350 and 2,800 Hz.
5. If the current mode allows it, the alert latches: red for a knock, green for a doorbell, plus the motor and an OLED message. Other sounds flash blue briefly.
6. The alert stays on until you press CONFIRM.

Thresholds, timing and the full classifier logic are in the [design notes](docs/design-notes.md#firmware-and-signal-processing).

## Hardware

| Part | Use |
|---|---|
| ESP32-S3-WROOM-1 (N16R8) | runs the audio processing, classifier and UI |
| INMP441 MEMS microphone (I2S) | digital audio input |
| 0.96" 128×64 OLED (I2C, 0x3C) | shows mode, detected sound and alert status |
| RGB LED (3528) | red = knock, green = doorbell, blue = other sound (the [six-sound AI](#six-sound-version) adds more colours) |
| Vibration motor + S8050 transistor | tactile alert, driven by PWM |
| CH340K | USB-to-serial for flashing and debugging |
| AMS1117 regulator | 3.3 V supply |
| 3 push buttons | reset, MODE, CONFIRM |

Full parts list: [BOM](hardware/bom/BOM_readable.md).

### Wiring

| Function | ESP32-S3 pin |
|---|---|
| Mic WS / SCK / SD | GPIO 15 / 16 / 17 |
| OLED SCL / SDA | GPIO 1 / 2 |
| RGB LED red / green / blue | GPIO 13 / 12 / 11 |
| Status LED | GPIO 10 |
| CONFIRM / MODE buttons | GPIO 5 / 6 (active low, internal pull-ups) |
| Motor PWM | GPIO 7 |

## PCB

| Schematic | Top layout |
|---|---|
| [![Schematic](screenshots/schematic/Circuit_Schematic.png)](screenshots/schematic/Circuit_Schematic.png) | ![Top layout](screenshots/pcb-layout/PCB_Top_View.png) |

| 3D render, front | 3D render, back |
|---|---|
| ![Front render](screenshots/pcb-3d/front.png) | ![Back render](screenshots/pcb-3d/back.png) |

Altium files: [project](hardware/altium/ESP32_Sound.PrjPcb), [schematic](hardware/altium/ESP32_Sound.SchDoc), [PCB](hardware/altium/ESP32_Sound.PcbDoc). More views are in [`screenshots/`](screenshots/).

## The finished board

| | |
|---|---|
| ![Assembled front](photos/assembled-front.jpg) | ![Assembled back](photos/assembled-back.jpg) |
| Assembled front, with the hand-wired LED fix | Back, with the vibration motor on wires |
| ![Powered on](photos/powered.jpg) | ![Knock alert](photos/knock-alert.jpg) |
| Powered on: NORMAL mode, no sound | Knock detected: red alert |
| ![Doorbell alert](photos/doorbell-alert.jpg) | ![Other sound](photos/blue-indication.jpg) |
| Doorbell detected: green alert | Other sound: blue, no alert |

## Testing

Before the measured test, I tried SilentSignal informally with real knocks and doorbells at home, plus hundreds of knock and doorbell recordings from online sources. Then I ran a structured test to get real numbers.

A sample of my own recordings (55 clips: 14 knocks, 12 doorbells and 29 background-noise samples) is in [`recordings/`](recordings/). Most of my testing was done live with real knocks and doorbells, so these are only part of what I tested with.

**Setup:** NORMAL mode, indoors, with the device on a table and the microphone facing the sound. I ran 8 tests with 10 trials each (80 trials in total). After each sound I waited 3 seconds, recorded whether the LED showed knock (red), doorbell (green), other (blue) or nothing, then pressed CONFIRM.

- **Target sounds** (A–E): correct means the right alert.
- **Trick sounds** (F–H): correct means no knock or doorbell alert (blue or nothing).

### Results

| Test | Knock | Doorbell | Other | Nothing | Correct |
|---|---|---|---|---|---|
| A. Knock, 1 m | **7** | 0 | 2 | 1 | 70% |
| B. Knock, 3 m | **4** | 2 | 1 | 3 | 40% |
| C. Light knock, 1 m | **6** | 1 | 2 | 1 | 60% |
| D. Doorbell, 1 m | 1 | **8** | 0 | 1 | 80% |
| E. Doorbell, 3 m | 2 | **6** | 1 | 1 | 60% |
| F. Footsteps, 1 m | 2 | 3 | 2 | 3 | 50% |
| G. Dropped object, 1 m | 3 | 1 | 4 | 2 | 60% |
| H. Phone beep, 1 m | 1 | 2 | 2 | 5 | 70% |
| **Total** | | | | | **49 / 80 (61%)** |

![Correct rate by test](results/graph1_correct_rate.png)

### What I found

- **Distance matters a lot.** Knock detection dropped from 70% at 1 m to 40% at 3 m, and doorbells dropped from 80% to 60%. At 3 m, 3 of 10 knocks didn't trigger anything at all, so the loudness threshold is probably too strict for quieter, more distant sounds.
- **Doorbells were easier to recognize than knocks** at both distances. The doorbell rule looks for a steady tone across several frames, which gives it more evidence to work with. A knock is one short, sharp sound, and it varies a lot with how hard you knock and what the door is made of.
- **Trick sounds caused false alerts in 12 of 30 trials.** Dropped objects were mistaken for knocks 3 times, because both are sudden impacts. Footsteps were mistaken for a doorbell 3 times, which I didn't expect. Footsteps shouldn't sound like a steady tone, so this is the first thing I want to investigate.
- **Knocks and doorbells sometimes got mixed up:** 6 of the 50 target trials got the wrong alert.
- **For an elderly user, a missed knock is worse than a false alert,** so the next version should focus first on detecting knocks from farther away.

The raw counts are in [`results/test_results.csv`](results/test_results.csv), and [`results/plot_results.py`](results/plot_results.py) makes the graphs.

To make future testing more detailed and repeatable, I also set up a log sheet ([`results/test_results_template.csv`](results/test_results_template.csv)) where each row records one trial: the sound, the distance, the background noise and what the device detected. A Python script ([`results/analyze_results.py`](results/analyze_results.py)) reads the sheet and calculates how often each sound was recognized, missed or mislabelled, plus the false-alert rate.

## AI version (TinyML)

The rule-based version had too many false alerts, so I added an AI version that learns the difference from examples. It needs no extra hardware, and the original firmware is still here, unchanged.

The AI version of SilentSignal uses a small neural network to recognize knocks, doorbells, and background sounds. Using Python and NumPy, audio is converted into spectrograms, and the model is trained with TensorFlow and Keras on 55 personal recordings, the ESC-50 dataset, and synthetic doorbell sounds. TensorFlow Lite reduces the model size from 27 KB to 15 KB, allowing it to run directly on the ESP32-S3 using TensorFlow Lite Micro. The device makes eight predictions per second and triggers alerts when confidence exceeds 80%, all without an internet connection.

**How it works:** for each prediction, the model looks at the last second of sound as a picture of pitch over time. It has only 5,531 parameters. Holding MODE for one second switches between the original rules, the AI, and a hybrid of both.

![A knock, a doorbell and background noise as the model sees them](tinyml/reports/what_the_model_sees.png)

I compared the rules and the first AI version on the same recordings.

| | Original rules | AI |
|---|---|---|
| My 55 recordings: correct | 32 | 44 to 46 |
| False alerts on background clips | 59% | 14% |
| Knocks recognized (of 14) | 11 | about 10 |
| Doorbells recognized (of 12) | 9 | about 10 |
| Door knocks recognized in the public ESC-50 dataset (of 40) | 29 | about 38 |

- **The main improvement is far fewer false alerts.** It did not catch more of the knocks in my own recordings.
- **On the real device** it has worked well in informal testing. Its mistakes were mostly with very mixed background noise and people talking.

Full results, code and guides: [`tinyml/`](tinyml/README.md). The model was trained partly on [ESC-50](https://github.com/karolpiczak/ESC-50) (CC BY-NC 3.0), so it is for non-commercial use only.

### Six-sound version

The newest version names six sounds instead of two. Each one has its own message, light and vibration, so alerts can be told apart without reading the screen.

| Sound | Screen | Light | Vibration |
|---|---|---|---|
| Knock | SOUND KNOCK | red | steady |
| Doorbell | SOUND DOORBELL | green | steady |
| Phone ringing | PHONE RINGING | yellow | slow pulses |
| Baby crying | BABY CRYING | purple | quick pulses |
| Siren | SIREN | white | long pulses |
| People talking | PEOPLE TALKING | light blue | none |
| Anything else | SOUND OTHER | blue | none |

I added 27 new phone recordings, public ESC-50 clips of babies and sirens, and a public set of spoken voices. The model grew to 9,287 parameters and 21 KB, which still fits easily on the ESP32-S3. Longer sounds also have to last longer before they are announced, so a one-second chime isn't mistaken for a siren.

Results on recordings the model had not heard, where "correct" means the right sound and nothing else:

| Sound | Correct |
|---|---|
| Knock | 10 of 14 |
| Doorbell | about 8 of 12 |
| Phone ringing | 5 of 7 |
| People talking | about 7 of 11 |
| Baby crying | about 7 of 10 |
| Siren | about 1 of 4 |
| Everyday noise, no alert | about 20 of 24 |

- **Sirens and doorbells are the hardest to tell apart.** On these recordings most sirens were also called a doorbell, although sirens worked well when I tried them on the real device.
- **More sounds came with a trade-off:** the first AI version recognizes slightly more doorbells (about 10 of 12), so both versions are kept.
- It is a prototype, not a safety alarm.

Code, firmware and full results: [`tinyml-v2/`](tinyml-v2/README.md).

## Limitations

- Each test was only 10 trials in one room, so a few trials can change a percentage a lot. I haven't measured latency or a false-alerts-per-hour rate yet.
- The original classifier is rule-based, so loud sounds shaped like a knock (footsteps, dropped objects) or steady beeps could trigger it.
- The AI versions were trained on a small number of recordings, so new doorbells, ringtones or voices may be missed or mixed up.
- Power use, motor current and regulator temperature haven't been measured.
- **Frequency estimate is rough.** The FFT bins are 62.5 Hz apart, and the firmware rounds that to 62, so frequency readings drift slightly at higher bins.

## Running it

**Firmware** (ESP-IDF v5.5, ESP32-S3)
1. Open the `firmware/` folder in VS Code with the ESP-IDF extension, or in an ESP-IDF terminal.
2. Build, flash and monitor (replace `COM_PORT` with your board's port):
```
idf.py build
idf.py -p COM_PORT flash monitor
```
3. Press `Ctrl+]` to exit the monitor.

**AI version:** open `tinyml-v2/firmware/` (six sounds) or `tinyml/firmware/` (knock and doorbell) instead and follow the same steps. See the [quick start](tinyml/docs/1_quick_start.md).

**Using it**
- Short-press **MODE** to cycle NORMAL → KNOCK → DOORBELL.
- Press **CONFIRM** to clear an alert.
- AI version only: hold **MODE** for one second to switch between the original rules (R), AI and hybrid (HY).

**Hardware:** open `hardware/altium/ESP32_Sound.PrjPcb` in Altium Designer.

**Test results:** `python results/analyze_results.py results/your-results.csv`

## Files

| Path | What it is |
|---|---|
| `firmware/main/main.c` | classifier, modes and FreeRTOS tasks |
| `firmware/components/` | drivers for the microphone (I2S + FFT), OLED, LED and motor PWM |
| `hardware/altium/` | Altium schematic and PCB |
| `hardware/bom/` | bill of materials |
| `screenshots/` | schematic, PCB layout and 3D renders |
| `photos/` | photos of the finished board |
| `demo/` | demo video and thumbnail |
| `recordings/` | sample of my knock, doorbell and background-noise recordings |
| `results/` | test results, graphs, log template and analysis script |
| `tinyml/` | first AI version: trained model, firmware, training code, results and guides |
| `tinyml-v2/` | newest AI version, with six named sounds |
| `docs/design-notes.md` | component choices, full pin map, calculations and firmware details |
| `docs/testing.md` | full test plan |

## Next steps

- Find out why footsteps trigger the doorbell rule, and tune the knock threshold to work at 3 m, then rerun the same 80 trials to compare.
- Run a 10-minute background-noise test and the mode test.
- Record more doorbells, ringtones and voices through the device's own microphone, then retrain the six-sound AI.
- Design an enclosure with a proper microphone opening using CAD.
