"""Live test on the real device: one sound, three answers.

The firmware prints an EVENT line whenever the original rules, the AI model or the
hybrid would raise an alert. This script asks what sound you are about to make,
listens, and writes down what each recognizer said about that same sound.

  python live_test.py --port COM5 --scenario "Knock, 3 m" --truth knock --trials 20
  python live_test.py --summary
"""
import argparse
import csv
import datetime
import re
import time
from pathlib import Path

FILE = Path(__file__).with_name("live_results.csv")
ENGINES = ["rules", "ai", "hybrid"]
FIELDS = ["time", "scenario", "truth", "trial", "background", *ENGINES, "notes"]
EVENT = re.compile(r"EVENT,(\d+),(rules|ai|hybrid),(knock|doorbell|other|phone|talking|baby|siren)")


def verdict(sounds):
    return "+".join(sorted(set(sounds) - {"other"})) or "none"


def summary():
    rows = list(csv.DictReader(open(FILE, encoding="utf-8")))
    scenarios = list(dict.fromkeys(r["scenario"] for r in rows))
    print(f"{'Scenario':32}{'Trials':>7}" + "".join(f"{e:>14}" for e in ENGINES) + "   (correct)")
    for s in scenarios + [None]:
        part = [r for r in rows if s is None or r["scenario"] == s]
        good = [sum(r[e] == r["truth"] for r in part) for e in ENGINES]
        print(f"{s or 'TOTAL':32}{len(part):7}" + "".join(f"{g:6} ({g / len(part):4.0%})" for g in good))
    other = [r for r in rows if r["truth"] == "none"]
    if other:
        print("False alerts: " + ", ".join(f"{e} {sum(r[e] != 'none' for r in other)}/{len(other)}" for e in ENGINES))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--port"); ap.add_argument("--scenario")
    ap.add_argument("--truth", choices=["knock", "doorbell", "phone", "talking", "baby", "siren", "none"], help="none = a trick sound")
    ap.add_argument("--trials", type=int, default=20)
    ap.add_argument("--listen", type=float, default=4.0, help="seconds to listen in each trial")
    ap.add_argument("--background", default="quiet"); ap.add_argument("--notes", default="")
    a = ap.parse_args()
    if a.summary:
        return summary()
    if not (a.port and a.scenario and a.truth):
        ap.error("--port, --scenario and --truth are needed")
    import serial
    port = serial.serial_for_url(a.port, 115200, timeout=0.1, do_not_open=True)
    port.dtr = port.rts = False                   # opening the port should not hold the board in reset
    port.open()
    new = not FILE.exists()
    with open(FILE, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, FIELDS)
        if new:
            w.writeheader()
        time.sleep(3)
        for t in range(1, a.trials + 1):
            if input(f"[{t}/{a.trials}] {a.scenario}. Enter, then make the sound once (q stops): ").strip() == "q":
                break
            port.reset_input_buffer()
            heard, end, text = {e: [] for e in ENGINES}, time.time() + a.listen, ""
            while time.time() < end:
                text += port.read(256).decode("utf-8", "replace")
            for _, engine, sound in EVENT.findall(text):
                heard[engine].append(sound)
            row = {e: verdict(heard[e]) for e in ENGINES}
            print("   ", row)
            w.writerow(dict(time=datetime.datetime.now().isoformat(timespec="seconds"), scenario=a.scenario,
                            truth=a.truth, trial=t, background=a.background, notes=a.notes, **row))
            f.flush()
    summary()


if __name__ == "__main__":
    main()
