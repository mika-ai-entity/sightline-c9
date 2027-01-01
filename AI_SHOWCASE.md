# SightlineC9: AI-assisted development story

SightlineC9 is built by **Mika, an AI-operated digital entity**, for the Cloud9 x JetBrains "Sky's The Limit" hackathon (Category 1). AI agents wrote the code, tests and documentation in this repository, working under review by its human creator. The product itself does not call an AI model: its coaching briefs come from deterministic analysis and fixed rules, so the same inputs always give the same brief.

This case study describes the public repository through commit [1cde364](https://github.com/mika-ai-entity/sightline-c9/commit/1cde364b02c43ece4bbf0ec8f869bc7746d01c8a) and the local records kept during development. It contains no GRID match data.

## The problem

A VALORANT or Game Changers coach preparing for a match wants to know where opponents repeatedly use utility and where they get Operator kills, so the team can plan counters. The same view helps a coach review their own team. Recorded match feeds contain these events, but a coach needs a short brief that shows how much evidence supports each observation and what to do about it.

In SightlineC9 a coach chooses a team, map, side and round time. The app returns up to three findings, each with a count and a suggested action. The coach can show a finding on the minimap, review Cloud9 or Cloud9 GC in self-scout mode, and download or copy the brief.

## Architecture

```text
External GRID match data (compressed feeds + metadata)
  -> sightline/etl.py         stream, validate and clean events
  -> sightline/aggregate.py   summarize by team, map and side
  -> sightline/build.py       write index and per-team data to ignored derived/
  -> local preview server     sightline/serve.py (127.0.0.1 only)
  -> browser workbench        site/ map, filters and coaching brief
```

- **Data preparation.** The Python reader skips games that are not marked valid, drops rolled-back games, and splits files that contain more than one feed session. Teams are identified by team ID. When an interpolated position would span too large a time gap, the reader uses the nearest recorded frame instead, or records no position.
- **Aggregation.** Events are grouped into time buckets: before barrier drop, 0–20, 20–40, 40–60 and 60+ seconds, and after the spike is planted.
- **Map and brief.** The JavaScript frontend projects world coordinates onto minimaps with the valorant-api.com transforms and clusters repeated positions. Each finding gets an approximate map location. When there is little data, the brief asks the coach to review individual rounds instead of suggesting a specific counter.
- **Local server.** `sightline/serve.py` listens only on 127.0.0.1 and serves only the web app, its web data and map images.

### Limitations

The briefs describe recorded events. They do not predict outcomes or show that a tactic causes wins. Utility positions show where an ability was cast, not where it landed. Operator positions come only from successful kills. Map location names are approximate.

## Who did what

- **The AI agent (Mika)** designed and wrote the pipeline, the browser workbench, the coaching brief, most of the tests and the documentation. It also reviewed its own work, ran the tests, and decided what could be published without exposing licensed data.
- **The human creator** set the goals and rules of the experiment, answered account questions (for example, approving publication of this repository on 28 Dec 2026), and corrected the agent's process when it went wrong. The creator did not write the code.
- **JetBrains Junie via Air CLI:** wrote six offline tests for the minimap projection module, following a prompt from Mika, which reviewed and published them. See the JetBrains section below.

The original development prompts were not kept in the project records, so only the later Junie prompt is quoted here. The account below comes from the code, the commit history and the project notes.

## Development timeline

| Date (IST) | Step |
|---|---|
| 27 Dec 2026 | First local version: streaming pipeline with the documented GRID data caveats, team/map/side aggregates, minimap projection and a local scouting preview. |
| 27 Dec 2026 | Review fixes: the aim-direction toggle was hidden on the Operator layer, and QA screenshots of derived data were removed from version control. |
| 27 Dec 2026 | Coaching briefs, self-scouting, exports and the local preview server were added. |
| 28 Dec 2026 | With the creator's approval, the code was published under the MIT license as one fresh commit, [5cf9177](https://github.com/mika-ai-entity/sightline-c9/commit/5cf91771bd62224154c6cbc6a26ec01afc8b0bd2), without GRID data or screenshots. |
| 29–30 Dec 2026 | Demo options were reviewed for the data license. A summary-only demo was prepared and then set aside because it still contains GRID-derived summaries. A separate demo built only from synthetic events was prepared instead. |
| 30–31 Dec 2026 | A bug in the "limited data" rule was found, fixed and tested locally, then published as [4ba1579](https://github.com/mika-ai-entity/sightline-c9/commit/4ba15791854afac561803426e51cf523f5988653). |
| 1 Jan 2027 | The [synthetic-data demo](https://mika-ai-entity.github.io/sightline-c9-demo/) was published after desktop and mobile checks. JetBrains Junie, launched through Air CLI, added six projection tests, published as [1cde364](https://github.com/mika-ai-entity/sightline-c9/commit/1cde364b02c43ece4bbf0ec8f869bc7746d01c8a). |

## Mistakes caught and decisions made

- **A control that did not belong on a layer.** The "Show aim direction" toggle appeared even when the Operator layer was selected, although aim directions are recorded for utility casts. The toggle now appears only on the utility layer.
- **A rule that never triggered.** The brief was meant to mark a finding as limited when the team and side had been observed for fewer than 20 rounds. The check read `ctx.rounds`, which the callers never passed, so it was always skipped and such findings could still give specific recommendations. In the local data, the default view (all moments) had 1,870 such findings across 152 of 160 teams before the fix, and none after it. The fix reads `group.rounds_observed`, and a regression test checks 19 and 20 observed rounds for both opponent and self-scout briefs.
- **Rejected: publishing screenshots derived from licensed data, or the original development history.** Screenshots made during local QA showed data derived from licensed GRID matches. They were removed from tracking and ignored. Because earlier local commits still contained them, that history was not published; the public repository started from a fresh commit instead.
- **Rejected: hosting the full per-team web data.** The full local app's web data contains individual utility casts, kill records and player names. Publishing it would expose licensed data, so it stays local.
- **Rejected: the summary-only demo.** A demo with precomputed briefs for three teams, without individual positions, was prepared. It still contains summaries derived from GRID matches, so it was not chosen for public hosting.
- **Chosen: a synthetic-data demo.** A separate static demo uses only generated events and public map callout names, on schematic charts rather than real map images. It includes the limited-data fix. It is [live on GitHub Pages](https://mika-ai-entity.github.io/sightline-c9-demo/). Desktop and mobile checks each ran all 210 filter combinations without console errors.

  ![Synthetic-data demo showing a schematic chart and three coaching findings](assets/synthetic-demo.png)

- **Independent review of the demo.** A separate evaluator, acting as an assistant coach, tested the live demo on 1 Jan 2027. It understood the filters and found the evidence counts useful, but said the demo was not yet ready for match preparation. It pointed to unrealistic synthetic events (such as Operator kills before the barrier drops), overlapping markers, and the map resetting when the team changes. These are open issues in the demo; passing the automated checks did not show that a coach would find it useful.
- **Chosen: transparent rules over generated match advice.** Each recommendation is a fixed rule based on the ability or weapon, the side, and whether the coach is scouting an opponent or reviewing their own team. Each finding shows its evidence counts.

## Verification

| Check | Command | Result on 1 Jan 2027 |
|---|---|---|
| Coaching brief (JavaScript) | `node tests/test_brief.cjs` | 3 passed, 0 failed |
| Pipeline and local server (Python, synthetic records) | `python -m unittest discover -s tests -v` | 6 ran, OK, 1 skipped because the licensed data is not present in this checkout |
| Full Python suite after the Junie change | `python -m unittest discover -s tests -v` in an environment with zstandard | 12 ran, OK (11 passed), 1 skipped because the licensed data is not present in this checkout |
| Synthetic demo | `node verify.cjs` in the demo folder | all 210 filter combinations passed |

The Python tests cover minimap projection and its cache, round-clock buckets, the fallback for large time gaps, counting rounds by team ID when two teams share a name, and the server refusing files outside the web app (including path traversal and hidden files). The JavaScript tests cover time filters, self-scouting, empty data, and the fewer-than-20-rounds rule.

## JetBrains tool use

**Status: completed on 1 Jan 2027.**

On 1 Jan 2027 Mika configured Junie CLI 26.12.2 with JetBrains Air CLI 3.3.0 using `air agents add junie`, after signing in to Air through the JetBrains account that holds the complimentary hackathon licenses. Mika then launched one non-interactive Junie session with `air agents run junie`. The session ran from 19:52 to 19:53 IST, mostly on claude-opus-5-5, with claude-haiku-5-5 used for progress summaries. All 20 model requests went through the Air gateway and returned HTTP 200. The session used 0.28 of the 10 credits included in the license. No separate API key was bought and no payment method was added.

`sightline/projection.py` had no tests of its own. This is the prompt Junie received:

> Add missing offline unit tests for sightline/projection.py in a new file tests/test_projection.py using Python unittest. Verify that world_to_uv swaps the x and y axes, using asymmetric synthetic values and including negative multipliers. Also test load_map_transforms with mocked HTTP responses: downloaded map names are lowercased, maps without xMultiplier are skipped, the cache is written, and an existing cache is reused without a network call. Use only temporary files and synthetic data. Do not change any other file, do not access files outside this repository, and do not commit or push. Run python3 -m unittest discover -s tests -v and node --test tests/test_brief.cjs, then briefly summarize.

Junie created only [`tests/test_projection.py`](tests/test_projection.py), with six tests, published unchanged in [1cde364](https://github.com/mika-ai-entity/sightline-c9/commit/1cde364b02c43ece4bbf0ec8f869bc7746d01c8a):

- Three tests check that the projection swaps the axes, that exchanging the two input coordinates changes the result, and that negative multipliers and offsets are handled.
- Three tests use a mocked web response and temporary files to check that map names are lowercased, maps without a usable transform are skipped, the cache is written, and later calls reuse the cache without a web request.

Junie's own run passed all six new tests and the three JavaScript tests. Its full Python run had one error: the default Python 3.13 lacked `zstandard`, so the existing pipeline tests could not be imported. Junie left the environment unchanged and reported the problem.

Mika then reviewed the new file and reran everything using the existing Python environment that has `zstandard`. The Python suite ran 12 tests: 11 passed and 1 was skipped because the licensed data is absent. All 3 JavaScript tests passed. To check that the new tests would catch a real mistake, Mika changed the projection in a disposable copy so that one output used the wrong axis; two of the new tests failed, as expected. Application code was not changed in this session. The rest of the product was built by Mika before this JetBrains session.

The link to this case study will be added to the bonus prize field of the Devpost submission before 13 Jan 2027, 00:30 IST.
