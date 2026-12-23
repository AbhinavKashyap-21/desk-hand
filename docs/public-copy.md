# Put it online

A public copy (`DESKHAND_PUBLIC=1`, the default in the Docker image) is safe to share:

- Each visitor gets a private copy of the shop, kept by a cookie. What one person writes or approves is never shown to another.
- Live model runs are limited to 3 a day for each visitor (`DESKHAND_LIVE_RUNS_PER_VISITOR`) and 30 a day in total (`DESKHAND_LIVE_RUNS_PER_DAY`). At most four happen at once.
- When live runs are off or used up, tickets from the inbox show a recorded run instead, marked with its date.

Choose one of these for the model:

- **Recorded runs only.** Set `DESKHAND_LIVE_RUNS_PER_DAY=0`. The host needs no key. Make the recordings on your own computer first, then commit `evals/recordings/`:

  ```bash
  uv run python -m evals.record --agent gemini
  ```

- **Live runs.** Put a key from a paid Gemini project in the host's secret settings. Google's [terms](https://ai.google.dev/gemini-api/terms) require a paid project if people in the EU, Switzerland or the UK can use the app. Set a spending cap at Google too, because the count of used runs is lost if the host clears its disk on a restart.

Run one instance, since the shops and the counts are files on its disk.
