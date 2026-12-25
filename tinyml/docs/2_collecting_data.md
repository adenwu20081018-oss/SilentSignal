# Collecting your own sounds

This is the step that will improve the model most. The current one learned from phone recordings and a public dataset. It has never heard your INMP441 microphone.

## Record

1. Flash the recorder (this temporarily replaces the normal firmware):
   ```
   cd tinyml/collect/recorder
   idf.py set-target esp32s3
   idf.py -p PORT flash
   ```
2. Record, giving each situation its own session name:
   ```
   cd tinyml/collect
   python record_serial.py --port PORT --label knock --session bedroomdoor_1m --count 20
   python record_serial.py --port PORT --label doorbell --session kitchen_chimeA_3m --count 20
   python record_serial.py --port PORT --label other --session hallway_footsteps --count 20
   ```
3. Flash the normal firmware again.

Clips are saved as labelled WAV files in `data/device/`, with a table in `clips.csv`. The training script finds them by itself.

## How much

| Label | First useful goal | Good goal | Clip length |
|---|---|---|---|
| knock | 100 clips, 5 sessions | 300 clips, 15 sessions | 3 s, one group of 2 to 4 knocks |
| doorbell | 100 clips, 5 chimes | 300 clips, 10 or more chimes | 3 s, starting just before the ring |
| other | 200 clips, 10 sessions | 600 clips, 30 sessions | 3 s |

These are planning targets based on experience with small sound models, not calculated requirements. **Many different sessions beat many clips.** Fifty knocks on one door mostly teach the model that door.

## What to vary

- **Knocks:** knuckles, flat hand, light, hard, 2 to 5 knocks; wood, metal and glass doors
- **Doorbells:** different chimes, battery and wired bells, one press and two
- **Distance:** 0.5, 1, 3 and 5 m. Your live test fell from 70% to 40% at 3 m, so record plenty there.
- **Device:** on a table, on a shelf, worn on an arm, facing away
- **Room:** bedroom, hallway, kitchen, soft and echoey rooms
- **Background:** quiet, TV, fan, people talking

## The tricky "other" sounds

These are the ones most likely to cause false alerts: footsteps, table tapping, dropped objects, closing doors and cupboards, clapping, coughing, typing, talking, TV, music, phone alerts, alarms, dishes. Also record a few minutes of ordinary quiet.

Ask people before recording their voices, and do not record residents in a care home. Keep recordings with people in them off GitHub.

## Why there is no separate "silence" class

Silence does not need its own answer, because the device does the same thing for silence and for background: nothing. Quiet recordings are included under "other". In hybrid mode a loudness check skips quiet moments before the model even runs.

## Public datasets

| Dataset | Useful sounds | Licence | Used here? |
|---|---|---|---|
| [ESC-50](https://github.com/karolpiczak/ESC-50) | 40 door knocks, plus footsteps, clapping, coughing, typing, alarms and 44 more | CC BY-NC 3.0: credit it, non-commercial only | Yes |
| [UrbanSound8K](https://urbansounddataset.weebly.com/urbansound8k.html) | 10 outdoor classes (car horn, siren, dog bark, street music...). No knocks or doorbells. | CC BY-NC 3.0 | No, little to add |
| [FSD50K](https://zenodo.org/records/4060432) | 200 classes from the AudioSet list. Check `vocabulary.csv` for Doorbell and Knock. | Dataset CC BY 4.0, but every clip has its own licence | Not yet. The best next source for doorbells. |

Because ESC-50 is non-commercial, treat the supplied model as non-commercial too. For a product, retrain without `--esc50` or use only clips whose licence allows it.

ESC-50 is by K. J. Piczak, "ESC: Dataset for Environmental Sound Classification", ACM Multimedia 2015.
