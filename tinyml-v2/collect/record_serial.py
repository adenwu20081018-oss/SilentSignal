"""Record labelled training clips through SilentSignal's own microphone.

1. Flash collect/recorder to the board (see docs/2_collecting_data.md).
2. python record_serial.py --port COM5 --label knock --session bedroomdoor_1m --count 20

Every clip becomes data/device/<label>/<session>__001.wav and gets a row in
data/device/clips.csv. Use a NEW session name whenever the door, room, distance or
day changes: the training script keeps each session on one side of the test.
"""
import argparse
import csv
import datetime
import struct
import sys
import time
import wave
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1] / "data" / "device"
RATE, FRAME, BAUD = 16000, 256, 921600
PACKET = 4 + 4 + FRAME * 2 + 2


class Stream:
    """Finds packets in the byte stream, checks them, and counts lost ones."""

    def __init__(self, port):
        self.port, self.buf, self.last, self.lost, self.bad = port, bytearray(), None, 0, 0

    def frame(self):
        while True:
            start = self.buf.find(b"SMPL")
            if start > 0:
                del self.buf[:start]
            if start >= 0 and len(self.buf) >= PACKET:
                number, = struct.unpack_from("<I", self.buf, 4)
                body = bytes(self.buf[8:8 + FRAME * 2])
                check, = struct.unpack_from("<H", self.buf, 8 + FRAME * 2)
                if sum(body) & 0xFFFF != check:
                    self.bad += 1
                    del self.buf[:4]
                    continue
                del self.buf[:PACKET]
                if self.last is not None and number > self.last + 1:
                    self.lost += number - self.last - 1
                self.last = number
                return np.frombuffer(body, np.int16)
            chunk = self.port.read(PACKET)
            if not chunk:
                raise SystemExit("No sound data arriving. Is the recorder firmware flashed, the port right, "
                                 "and the ESP-IDF monitor closed?")
            self.buf += chunk

    def record(self, seconds):
        need = int(np.ceil(seconds * RATE / FRAME))
        return np.concatenate([self.frame() for _ in range(need)])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", required=True, help="COM5 on Windows, /dev/cu.wchusbserial... on Mac")
    ap.add_argument("--label", required=True, choices=["knock", "doorbell", "phone", "talking", "baby", "siren", "other"])
    ap.add_argument("--session", required=True, help="for example bedroomdoor_1m")
    ap.add_argument("--count", type=int, default=20)
    ap.add_argument("--seconds", type=float, default=3.0)
    ap.add_argument("--notes", default="", help="for example 'light knock, fan on'")
    ap.add_argument("--out", type=Path, default=ROOT)
    ap.add_argument("--auto", action="store_true", help="do not wait for Enter between clips")
    a = ap.parse_args()
    if "__" in a.session or not a.session.replace("_", "").replace("-", "").isalnum():
        ap.error("use only letters, numbers, - and single _ in --session")
    import serial
    folder = a.out / a.label
    folder.mkdir(parents=True, exist_ok=True)
    number = 1 + max([int(p.stem.split("__")[1]) for p in folder.glob(f"{a.session}__*.wav")], default=0)
    table = a.out / "clips.csv"
    new = not table.exists()
    with serial.serial_for_url(a.port, BAUD, timeout=2) as port, open(table, "a", newline="", encoding="utf-8") as f:
        rows = csv.writer(f)
        if new:
            rows.writerow(["file", "label", "session", "recorded_at", "seconds", "peak_percent", "lost_frames", "notes"])
        done = 0
        while done < a.count:
            if not a.auto and input(f"[{done + 1}/{a.count}] Enter to record, q to stop: ").strip().lower() == "q":
                break
            port.reset_input_buffer()
            s = Stream(port)
            s.record(0.1)
            print("  recording... make the sound now", flush=True)
            x = s.record(a.seconds)
            peak = int(np.abs(x.astype(int)).max() * 100 / 32768)
            if s.lost or s.bad:
                print(f"  {s.lost} pieces lost, {s.bad} damaged: not saved, trying again")
                time.sleep(0.2)
                continue
            path = folder / f"{a.session}__{number:03d}.wav"
            with wave.open(str(path), "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(x.tobytes())
            rows.writerow([f"{a.label}/{path.name}", a.label, a.session, datetime.datetime.now().isoformat(timespec="seconds"),
                           a.seconds, peak, 0, a.notes])
            f.flush()
            hint = "  <- too loud, move back" if peak >= 99 else "  <- very quiet, check it" if peak < 1 else ""
            print(f"  saved {path.name}, loudest point {peak}%{hint}")
            number += 1; done += 1
    print("Total clips now:", {k: len(list((a.out / k).glob('*.wav'))) for k in ("knock", "doorbell", "phone", "talking", "baby", "siren", "other")})


if __name__ == "__main__":
    sys.exit(main())
