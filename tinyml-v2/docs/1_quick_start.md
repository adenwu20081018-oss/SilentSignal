# Quick start

You can put the trained model on your board right now, before recording anything.

## A. Put it on the board

You need ESP-IDF 5.3 or newer (the project was compiled with 5.5) and the usual USB cable.

```
cd tinyml/firmware
idf.py set-target esp32s3
idf.py -p PORT flash monitor
```

Replace `PORT` with your port, for example `COM5`. The first build downloads the `esp-tflite-micro` library, so it needs internet once. The device itself never does.

What you should see:

- The first line of the screen shows the mode plus which recognizer is active: `R` (original rules), `AI` or `HY` (hybrid).
- **Hold MODE for one second** to switch between them. A short press still changes NORMAL / KNOCK / DOORBELL, and CONFIRM still clears an alert.
- The monitor prints the model's memory use at start-up, its average running time every 200 runs, and an `EVENT` line for each decision.

To go back to the original firmware, flash the `firmware/` folder as before. Nothing in it was changed.

## B. Retrain it

```
cd tinyml
pip install -r requirements.txt
git clone --depth 1 https://github.com/karolpiczak/ESC-50 data/ESC-50

cd training
python train.py --mode cv --esc50 ../data/ESC-50       # honest test on unheard clips
python evaluate.py --esc50 ../data/ESC-50              # tables and graphs in reports/
python train.py --mode final --esc50 ../data/ESC-50    # final model
python quantize.py --esc50 ../data/ESC-50              # INT8 + C files for the firmware
python test_parity.py                                  # C code = Python code?
```

Then build and flash as in part A. You also need `ffmpeg`, and `gcc` for `evaluate.py` and `test_parity.py` (on Windows, use WSL or the Colab notebook).

**Google Colab:** upload `training/silentsignal_colab.ipynb` and run it from top to bottom.

## Problems

| What happens | Try this |
|---|---|
| Upload fails or no port | Close the monitor and any Python script using the port. Check the CH340 driver is installed. |
| `could not set up the model` | Run `quantize.py` again, then `idf.py fullclean` and build. If it continues, raise `kArenaBytes` in `sm_infer.cc`. |
| `model too slow: frames lost` | Turn off "Log all three recognizers" in `idf.py menuconfig` > SilentSignal. |
| `MIC READ FAIL` | Same causes as the original firmware: check microphone wiring (GPIO 15, 16, 17). |
| Recorder: "No sound data arriving" | Flash `collect/recorder` first, close the monitor, check the port. |
| Recorder: pieces lost | Use a different cable or USB port, or lower `BAUD` to 460800 in both `recorder/main/main.c` and `record_serial.py`. |
| Good in tests, poor on the board | Expected until you add recordings from the board's own microphone. See the next guide. |
| `ffmpeg` not found | Install it and reopen the terminal. |
