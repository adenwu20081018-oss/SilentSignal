# Testing on the real device

Computer tests use recordings. Only a live test shows how SilentSignal really behaves, so do this before quoting any accuracy for the device.

## One sound, three answers

The firmware lets all three recognizers listen at once and prints what each would do. One knock therefore tests all of them fairly, on exactly the same sound.

```
cd tinyml/testing
python live_test.py --port PORT --scenario "Knock, 3 m" --truth knock --trials 20
python live_test.py --port PORT --scenario "Footsteps, 1 m" --truth none --trials 20
python live_test.py --summary
```

`test_plan.csv` lists 12 scenarios with ready-made commands. The first ones match your earlier 80-trial test, so you can compare. Use 20 trials each: with 10, one trial changes the result by 10 points.

**Rules for a fair test**
- Decide the scenarios and number of trials before starting.
- Keep every trial, including the bad ones.
- Test with a door and a chime that are not in the training data.
- Do not change the threshold after seeing results, unless you then test again.

## Other things to measure

| Measurement | How | Your result |
|---|---|---|
| Model time | printed as `MEASURED model time` | not measured yet |
| Working memory | printed at start-up | not measured on the board yet |
| False alerts per hour | leave it running for an hour in a normal room, count `EVENT,...,ai` lines | not measured yet |
| Alert delay | film the knock and the light in slow motion, count frames | not measured yet |
| Current draw | USB power meter: rules, AI, hybrid (turn off "Log all three" first) | not measured yet |
