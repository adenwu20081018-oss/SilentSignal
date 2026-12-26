# How it works, with the maths

```mermaid
flowchart LR
    A[INMP441<br/>16,000 samples/s] --> B[16 ms frame<br/>256 samples]
    B --> C[Hann window<br/>+ FFT]
    C --> D[24 pitch bands<br/>+ 2 tone clues]
    D --> E[Last 64 frames<br/>about 1 second]
    E --> F[Neural network<br/>every 128 ms]
    F --> G[Average 2 answers<br/>over 80% sure?]
    G --> H[Light, screen,<br/>vibration]
```

## 1. Turning sound into a picture

**Sampling and the Nyquist limit.** The microphone measures the sound 16,000 times a second. That can capture pitches up to half the rate: 16,000 / 2 = **8,000 Hz**. Knocks and most chimes sit well below that.

**Frame and FFT detail.** The FFT splits 256 samples into separate pitches.
- Frame length: 256 / 16,000 = **16 ms**
- Pitch detail: 16,000 / 256 = **62.5 Hz** per step
- Useful outputs: 256 / 2 + 1 = **129**

Longer frames would separate pitches better but blur timing. A knock's attack lasts only a few milliseconds, so short frames suit it. They also match the existing microphone driver.

**Hann window.** Cutting sound into blocks creates sharp edges, which the FFT mistakes for extra pitches. Multiplying by w[n] = 0.5 (1 - cos(2πn / 255)) fades each block in and out.

**Mel bands.** Hearing tells low pitches apart better than high ones. The Mel scale copies that: m = 2595 log10(1 + f / 700). The 129 FFT outputs become **24 bands** from 100 to 7,600 Hz, narrow at the bottom and wide at the top.

**Logarithm.** ln(energy + 0.0000001) squeezes the huge range between quiet and loud into something a small model can handle.

**Removing volume.** The average over the whole second is subtracted, then the result is divided by 2.5. A quiet knock and a loud one now look alike.

**Two tone clues.** The first version of the model was worse than the original rules at doorbells, because 24 bands are too coarse to tell a pure note from noise. Two values borrowed from the original algorithm's idea fixed that: how much energy sits in one narrow pitch, and whether that pitch is the same as three frames earlier.

**Result:** 64 frames × 26 values = 1,664 numbers for each second.

![Real recordings as the model sees them](../reports/what_the_model_sees.png)

**Why not MFCCs?** They compress the Mel bands once more. That helped older methods, but small neural networks usually do well on the Mel bands directly, and skipping a step saves work.

## 2. The network

It is a small **depthwise-separable CNN**. Filters slide along time and look for short patterns such as "sudden burst, then fade".

| Layer | Output | Parameters | Multiplications | Why it is there |
|---|---|---|---|---|
| Input | 64 × 26 | 0 | 0 | one second of sound |
| Conv, 24 filters, 5 frames | 60 × 24 | 26×5×24 + 24 = 3,144 | 187,200 | finds 80 ms patterns such as an attack or a held note |
| Max pool 2 | 30 × 24 | 0 | 0 | halves the later work |
| Depthwise 5 | 30 × 24 | 144 | 3,600 | follows each pattern over time |
| Pointwise 32 | 30 × 32 | 800 | 23,040 | combines patterns |
| Depthwise 5 | 30 × 32 | 192 | 4,800 | same again, over a longer stretch |
| Pointwise 32 | 30 × 32 | 1,056 | 30,720 | same again |
| Max + average over time | 64 | 0 | 0 | "did it ever happen?" and "how much of the time?" |
| Dropout 30% | 64 | 0 | 0 | training only: stops it relying on one clue |
| Dense + softmax | 3 | 195 | 192 | a confidence for each class |
| **Total** | | **5,531** | **249,552** | |

A normal convolution from 24 to 32 channels with 5-frame filters would need 5×24×32 + 32 = 3,872 parameters. The depthwise + pointwise pair needs 144 + 800 = **944**, about four times fewer.

At 7.8 runs a second, that is about **1.95 million multiplications per second** (calculated). ReLU is used because it is just "negative becomes zero", which is almost free on a small chip.

## 3. Training choices

| Setting | Value | Reason |
|---|---|---|
| Optimizer | Adam | reliable without much tuning |
| Learning rate | warms up to 0.004, then fades to 0 | big steps first, careful steps later |
| Batch | 64 examples | steady enough, fits any computer |
| Epochs | 40 × 50 batches | fixed in advance, so the test clips never decide when to stop |
| Label smoothing | 0.05 | discourages overconfidence |
| Class mix | half "other", a quarter each knock and doorbell | false alerts matter |

**Augmentation.** Every example is changed at random: shifted in time, made louder or quieter, given a different microphone colour, mixed with background noise and hiss. Your own knocks and bells are also shifted in pitch. About a third of the doorbell examples are computer-made chimes, used **only for training, never for testing**.

**Splits.** With 55 recordings, one fixed test set would hold only two or three doorbells. Instead the data is split five ways, and the model is trained five times, each time tested on the part it did not hear. Recordings of the same chime or door stay in the same part, and so do ESC-50 clips cut from one original recording. The program stops with an error if any group appears on both sides.

## 4. Shrinking it (INT8)

Training uses 32-bit decimals. The chip is faster with 8-bit whole numbers, so each value is stored as real = scale × (whole number - zero point). The converter picks the scales by watching 400 typical inputs. Measured results are in the [main page](../README.md#results).

## 5. Deciding when to alert

- The model runs every **128 ms** on the latest 1.024 seconds.
- Two answers in a row are averaged, and the average must pass **80%**.
- After an alert, the same alert waits until the sound has stopped for about 1.5 s.

**Delay (calculated, not measured):** the two-answer rule alone adds 128 to 256 ms after the model first becomes sure. A longer window would give more evidence but a slower alert.

## 6. Three recognizers

| | Original rules | AI | Hybrid |
|---|---|---|---|
| How | hand-written limits | learned from examples | loudness check, then AI |
| Work | lowest | about 2 million multiplications/s | same as AI, only after loud sounds |
| Easy to explain? | yes, every rule is readable | no, it is learned | partly |
| Improves by | rewriting rules | adding recordings | both |
| Main weakness | many false alerts | depends on its training data | can skip very quiet sounds |

**AI is the default** rather than hybrid. On the test recordings hybrid saved work but missed one more quiet doorbell, and for someone who is hard of hearing a missed alert is the worse mistake. Hybrid makes more sense for a battery version, once its real power saving has been measured.

**A weakness found in the original noise tracker:** it only updates when a frame is less than twice the current background level. If the room suddenly becomes more than twice as loud, for example when a fan starts, it stops adapting. The original code was left alone, but the hybrid's copy recovers slowly.
