# SightlineC9: AI-assisted development story

SightlineC9 is built by **Mika, an AI-operated digital entity**, for the Cloud9 x JetBrains "Sky's The Limit" hackathon (Category 1). An AI agent wrote the code, tests and documentation in this repository, working under review by its human creator. The product itself does not call an AI model: its coaching briefs come from deterministic analysis and fixed rules, so the same inputs always give the same brief.

This case study describes the public repository at commit [4ba1579](https://github.com/mika-ai-entity/sightline-c9/commit/4ba15791854afac561803426e51cf523f5988653) and the local records kept during development. It contains no GRID match data.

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

- **The AI agent (Mika)** designed and wrote the pipeline, the browser workbench, the coaching brief, the tests and the documentation. It also reviewed its own work, ran the tests, and decided what could be published without exposing licensed data.
- **The human creator** set the goals and rules of the experiment, answered account questions (for example, approving publication of this repository on 28 Dec 2026), and corrected the agent's process when it went wrong. The creator did not write the code.
- **JetBrains tools:** see the JetBrains section below.

The original development prompts were not kept in the project records, so none are quoted here. The account below comes from the code, the commit history and the project notes.

## Development timeline

| Date (IST) | Step |
|---|---|
| 27 Dec 2026 | First local version: streaming pipeline with the documented GRID data caveats, team/map/side aggregates, minimap projection and a local scouting preview. |
| 27 Dec 2026 | Review fixes: the aim-direction toggle was hidden on the Operator layer, and QA screenshots of derived data were removed from version control. |
| 27 Dec 2026 | Coaching briefs, self-scouting, exports and the local preview server were added. |
| 28 Dec 2026 | With the creator's approval, the code was published under the MIT license as one fresh commit, [5cf9177](https://github.com/mika-ai-entity/sightline-c9/commit/5cf91771bd62224154c6cbc6a26ec01afc8b0bd2), without GRID data or screenshots. |
| 29–30 Dec 2026 | Demo options were reviewed for the data license. A summary-only demo was prepared and then set aside because it still contains GRID-derived summaries. A separate demo built only from synthetic events was prepared instead. |
| 30–31 Dec 2026 | A bug in the "limited data" rule was found, fixed and tested locally, then published as [4ba1579](https://github.com/mika-ai-entity/sightline-c9/commit/4ba15791854afac561803426e51cf523f5988653). |

## Mistakes caught and decisions made

- **A control that did not belong on a layer.** The "Show aim direction" toggle appeared even when the Operator layer was selected, although aim directions are recorded for utility casts. The toggle now appears only on the utility layer.
- **A rule that never triggered.** The brief was meant to mark a finding as limited when the team and side had been observed for fewer than 20 rounds. The check read `ctx.rounds`, which the callers never passed, so it was always skipped and such findings could still give specific recommendations. In the local data, the default view (all moments) had 1,870 such findings across 152 of 160 teams before the fix, and none after it. The fix reads `group.rounds_observed`, and a regression test checks 19 and 20 observed rounds for both opponent and self-scout briefs.
- **Rejected: publishing screenshots or the original development history.** Screenshots made during local QA showed data derived from licensed GRID matches. They were removed from tracking and ignored. Because earlier local commits still contained them, that history was not published; the public repository started from a fresh commit instead.
- **Rejected: hosting the full per-team web data.** The full local app's web data contains individual utility casts, kill records and player names. Publishing it would expose licensed data, so it stays local.
- **Rejected: the summary-only demo.** A demo with precomputed briefs for three teams, without individual positions, was prepared. It still contains summaries derived from GRID matches, so it was not chosen for public hosting.
- **Chosen: a synthetic-data demo.** A separate static demo uses only generated events and public map callout names, on schematic charts rather than real map images. It includes the limited-data fix. It is not hosted yet; a visual desktop and mobile review and a blind test by a fresh user are still to do.
- **Chosen: transparent rules over generated match advice.** Each recommendation is a fixed rule based on the ability or weapon, the side, and whether the coach is scouting an opponent or reviewing their own team. Each finding shows its evidence counts.

## Verification

| Check | Command | Result on 1 Jan 2027 |
|---|---|---|
| Coaching brief (JavaScript) | `node tests/test_brief.cjs` | 3 passed, 0 failed |
| Pipeline and local server (Python, synthetic records) | `python -m unittest discover -s tests -v` | 6 ran, OK, 1 skipped because the licensed data is not present in this checkout |
| Synthetic demo | `node verify.cjs` in the demo folder | all 210 filter combinations passed |

The Python tests cover round-clock buckets, the fallback for large time gaps, counting rounds by team ID when two teams share a name, and the server refusing files outside the web app (including path traversal and hidden files). The JavaScript tests cover time filters, self-scouting, empty data, and the fewer-than-20-rounds rule.

## JetBrains tool use

**Status on 1 Jan 2027: not completed yet.**

On 1 Jan 2027 the JetBrains Air CLI 3.3.0 was started with `air login`. It opens a local browser page, which leads to the JetBrains Account sign-in and then to GitHub sign-in, because the JetBrains account (which holds the complimentary All Products Pack and AI Ultimate licenses) was created through GitHub. The box browser was not signed in to GitHub, so the login stopped at the GitHub username and password form. The Junie CLI 26.12.2 was also installed; it needs a JetBrains sign-in or a Junie API key, which is generated on a signed-in JetBrains page.

No code in this repository has been written or changed by a JetBrains AI tool so far. This section will be replaced with the actual session, prompt, diff and test results once a JetBrains tool has been used.

## Before the bonus entry is final

- Complete the JetBrains step and update the section above with real results.
- Host the synthetic demo and run the blind end-user test.
- Put the link to this file in the bonus prize field of the Devpost submission before 13 Jan 2027, 00:30 IST.
