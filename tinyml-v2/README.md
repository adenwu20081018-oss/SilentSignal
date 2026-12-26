# SilentSignal TinyML version 2: six named sounds

Version 1 answers knock, doorbell or other. This version also names **phone ringing, people talking, baby crying and siren**. It is a separate folder; version 1 in `tinyml/` is unchanged.

> **Status:** trained, compiled for the ESP32-S3 and tested on recordings. It also runs on the physical device, where sirens worked well in informal tries. No counted live test yet. Version 1 is kept because it recognizes slightly more doorbells.

## What the device does

| Sound | Screen | Light | Vibration |
|---|---|---|---|
| Knock | SOUND KNOCK | red | steady |
| Doorbell | SOUND DOORBELL | green | steady |
| Phone | PHONE RINGING | yellow | slow pulses |
| Baby | BABY CRYING | purple | quick pulses |
| Siren | SIREN | white | long pulses |
| Talking | PEOPLE TALKING | cyan, 2.5 s | none |
| Anything else | SOUND OTHER | blue | none |

CONFIRM clears an alert. KNOCK and DOORBELL modes alert only on that sound. Holding MODE for one second switches between AI, hybrid and the original rules, which only know knock and doorbell.

## Results

Measured on a computer. Every clip was scored by a model that never heard it or a copy of it, and the numbers are averages of three repeats. "Exactly right" means the correct sound and nothing else.

| Sound | My recordings, exactly right | Public ESC-50 clips, exactly right |
|---|---|---|
| Knock | 10.0 of 14 | 37.7 of 40 |
| Doorbell | 7.7 of 12 | none available |
| Phone | 5.0 of 7 | none available |
| Talking | 6.7 of 11 | none available |
| Baby | 6.7 of 10 | 33.7 of 40 |
| Siren | 0.7 of 4 | 16.7 of 40 |
| Everyday noise, no alert | 20.3 of 24 | 1,674 of 1,840 |

![What the device said](reports/confusion_own.png)

Compared with version 1 on the same 55 recordings:

| | Version 1 | Version 2 |
|---|---|---|
| Knocks (of 14) | 10.3 | 10.0 |
| Doorbells (of 12) | 9.7 | 8.0 |
| False knock or doorbell alerts (of 29) | 4.0 | 3.3 |

- **Sirens are the weakest sound on these recordings.** Most were also called a doorbell. This must not be used as a safety alarm.
- The timing rule for each sound (`HOLD` in `training/config.py`) and the training mix were chosen while looking at these results, so they are probably a little optimistic.
- Several recordings are the same sound played again: `baby_01` to `baby_06` are one cry. They were kept together in the test.

## Model

The same design as version 1, slightly wider: 9,287 parameters, 20,936 bytes in INT8. Longer sounds must also last longer before they are announced: about 0.26 s for a knock or doorbell, 0.4 s for a phone, 0.5 s for talking or a baby, and 1.3 s for a siren.

## Data

My phone recordings, [ESC-50](https://github.com/karolpiczak/ESC-50) (CC BY-NC 3.0), the [Free Spoken Digit Dataset](https://github.com/Jakobovski/free-spoken-digit-dataset) (CC BY-SA 4.0, training only) and computer-made chimes and phone rings (training only). Non-commercial use only. Recordings with voices are not included.

## Use it

Put this folder beside `firmware/`, open `tinyml-v2/firmware` in ESP-IDF, set the target to esp32s3, then build, flash and monitor. The guides in `docs/` were written for version 1: the steps are the same, but the numbers and layer sizes in `docs/3_how_it_works.md` describe version 1.

To retrain, put phone recordings in `data/phone/` named like `phone_01.m4a`, `people_01.m4a`, `baby_01.m4a` or `siren_01.m4a`, then follow `docs/1_quick_start.md` and add `--voices` with the path to the Free Spoken Digit Dataset for `train.py` and `quantize.py`.
