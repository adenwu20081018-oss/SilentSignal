# SilentSignal TinyML: a small neural network that listens for knocks and doorbells

> **Newer version:** [`tinyml-v2/`](../tinyml-v2/README.md) names six sounds.

An experimental second version of SilentSignal's sound recognition. A 5,531-parameter neural network runs entirely on the existing ESP32-S3: no internet, no cloud, no new hardware. The original rule-based firmware is unchanged, and both can be compared on exactly the same sounds.

> **Status:** trained, tested on recordings, and running on the physical device. It has worked well in informal use, with mistakes mostly in very mixed background noise and when people are talking. **No counted live test yet**, so no live accuracy, speed or power figures are claimed.

## Why add machine learning?

The original rules look for a sudden burst (knock) or a steady tone (doorbell). In my live test they were right in 49 of 80 trials, and trick sounds caused false alerts in 12 of 30. Footsteps and dropped objects share features with knocks, and writing a rule for every exception does not scale. A small model can learn those differences from examples.

## Results

All numbers in this section are **measured on a computer from recordings**. Every clip was scored by a model that never heard it (five-way cross-validation, repeated three times).

| | Original rules | TinyML | Hybrid |
|---|---|---|---|
| **My 55 recordings:** correct | 32 | **44 to 46** | 43 to 45 |
| Background clips with a false alert | 17 of 29 (59%) | **about 4 of 29 (14%)** | about 4 of 29 (13%) |
| Knocks recognized (of 14) | **11** | 10.3 | 10.3 |
| Doorbells recognized (of 12) | 9 | **9.7** | 8.7 |
| Knock: precision / recall / F1 | 0.46 / 0.79 / 0.58 | 0.74 / 0.74 / 0.74 | 0.74 / 0.74 / 0.74 |
| Doorbell: precision / recall / F1 | 0.69 / 0.75 / 0.72 | 0.97 / 0.81 / 0.88 | 1.00 / 0.72 / 0.84 |
| **ESC-50 public dataset:** door knocks recognized (of 40) | 29 | **38.3** | 38.3 |
| Other ESC-50 clips with a false alert (of 1,960) | 43% | 8% | **6%** |

Decimals are averages of three repeats.

![What each recognizer said](reports/confusion_phone.png)

**What this shows**

- The big gain is **far fewer false alerts**. On my own recordings the model did not catch more knocks than the rules did.
- On the public knocks, which are more varied, it caught many more.
- Two doorbell clips and three knock clips were missed in every repeat. Most are among the faintest or noisiest recordings.
- Sirens, hens and laughter still fool it most often ([full list](reports/esc50_by_category.csv)).

![Learning curves](reports/training_curves.png)

The gap between the lines (94% on training examples, 79% on unheard clips, per one-second example) says the model needs **more varied recordings**, not more training time.

### On the chip

| | Value | Kind |
|---|---|---|
| Model size, 32-bit / INT8 | 27,164 / 15,344 bytes | measured |
| INT8 gives the same answer as 32-bit | 99.4% of 1,500 test seconds, all 55 clips | measured |
| Whole program, original / TinyML | 290 KB / 450 KB | measured by compiling |
| Fixed internal RAM, original / TinyML | 73 KB / 120 KB of 342 KB | measured by compiling |
| Model working memory | 7,040 bytes used, 24 KB reserved | measured on a computer; the board may differ |
| Work per run | 249,552 multiplications, 7.8 runs per second | calculated |
| Time per run, alert delay, power | not measured yet | needs the board |

## How it works

```mermaid
flowchart LR
    MIC[INMP441 microphone] --> F[FFT, 24 pitch bands<br/>+ 2 tone clues]
    MIC --> R[Original rules]
    F --> N[DS-CNN, INT8<br/>every 128 ms]
    MIC --> G[Loudness check] -. hybrid only .-> N
    N --> V[Average 2 answers<br/>80% threshold]
    R --> S{Selected<br/>recognizer}
    V --> S
    S --> O[LED, OLED, vibration]
```

Hold MODE for one second to switch between rules, AI and hybrid. NORMAL, KNOCK and DOORBELL modes and the CONFIRM button work as before. The reasoning and maths are in [How it works](docs/3_how_it_works.md).

## Dataset

| Source | Knock | Doorbell | Other |
|---|---|---|---|
| My phone recordings | 14 | 12 | 29 |
| ESC-50 (CC BY-NC 3.0) | 40 | 0 | 1,960 |
| My INMP441 recordings | none yet | none yet | none yet |

Computer-made chimes are added during training only.

## Limitations

- Only 12 doorbell recordings, so doorbell results are the least certain.
- It makes mistakes when people are talking. ESC-50 has no ordinary conversation category, so the model had little speech to learn from.
- Almost everything was recorded on phones or by strangers, not through SilentSignal's microphone.
- The design was improved while looking at these same test results, so they are probably a little optimistic. A fresh live test is the real check.
- The model must not be used commercially, because ESC-50 is licensed for non-commercial use.
- This is a student prototype, not a safety device. Do not rely on it for smoke alarms or emergencies.

## Next steps

1. Run the counted [live test](docs/4_testing.md).
2. [Record 300 or more clips](docs/2_collecting_data.md) through the device's own microphone, especially talking, noisy rooms, doorbells and knocks at 3 m.
3. Retrain, and test again with a new door and chime.
4. Measure delay, false alerts per hour and power.

## Guides

1. [Quick start](docs/1_quick_start.md)
2. [Collecting your own sounds](docs/2_collecting_data.md)
3. [How it works, with the maths](docs/3_how_it_works.md)
4. [Testing on the real device](docs/4_testing.md)
5. [Talking about this project](docs/5_talking_about_it.md)

| Folder | Contents |
|---|---|
| `collect/` | recorder firmware and computer script |
| `training/` | dataset, model, training, evaluation, INT8 conversion, Colab notebook |
| `firmware/` | ESP-IDF project with all three recognizers |
| `testing/` | live comparison tool and test plan |
| `models/`, `reports/` | trained model, tables and graphs |
