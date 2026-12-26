# Hero playtests · PT-36 to PT-51

Scripts that walk Hua Yan through `L_ShuangjinCrossings` with the player's own controls and check every v0.3.0 row of the [movement](../../../docs/movement-baseline.md#checks) and [camera](../../../docs/camera-baseline.md#checks) baselines. The [technical spec](../../../docs/specs/v0.3.0-technical-spec.md#test-plan) lists what each number proves.

## On a new machine

You need the checkout with its Git LFS files, Python 3.12 with NumPy and Pillow, Unreal 5.8 and Visual Studio 2022. `.env.local` in the repository root needs `UE_ROOT`, `UE_EDITOR_CMD` and `TWOM_UE_DDC_DIR`. The packaged run also needs `UE_UAT`.

Run everything from the repository root in PowerShell.

```powershell
git lfs pull
python -m pip install numpy pillow
python tools/shuangjin/engine/build_cpp.py
python -m unittest tools.hero.test_rules tools.hero.test_playtest
python tools/hero/playtest.py PT-36 --fps 30
```

The last line is a trial. It should end with a table and the name of a report. A failed check is a result. `never opened the city` or only `BLOCKED` rows mean the setup is wrong.

Exit code 0 means that everything passed, 1 that something failed, was blocked or was reported by the game, and 2 that nothing was played because the build is missing or older than the source. Until Hua Yan's mesh and clips are imported, every foot contact and step rate is `BLOCKED`.

## The full sweep

```powershell
python tools/hero/playtest.py --zip
```

This plays every script at 1/30, 1/60 and 1/120 s, with the pictures of PT-51 on both presets, and packs `Saved/HeroPlaytest/editor.zip`. Send that file back. It holds the game's own output, which names folders of the machine, so do not commit or publish it.

- **Interrupted?** Run the same command again. It keeps every finished script of the same build and goes on from there. A new build, a changed script or changed content plays again.
- **A script crashed the game?** It is named and left out, and the ones after it still run. Run the same command again to retry it.
- **Only a part?** Give the start of one or more names, and time steps if you like: `python tools/hero/playtest.py PT-39-routes PT-41 --fps 30 120`
- **Play finished scripts again:** add `--again`.
- **Judge the logs again after a rule changed:** `python tools/hero/playtest.py --judge-only --zip`

## In the package

```powershell
python tools/shuangjin/engine/run.py inspect
python tools/shuangjin/engine/package.py build
python tools/hero/playtest.py --packaged --zip
```

Close every Unreal editor first. The results go to `Saved/HeroPlaytest/packaged` and `packaged.zip`.

## What is in the results

| Path | Content |
|---|---|
| `report-all.md` | The table, then every failure with its first failing frame, numbers and owner |
| `results-all.json` | The same for a program, with the hashes of source, modules and content |
| `30`, `60`, `120` | One log per run at that time step, and the pictures |
| `logs` | What the game printed |
| `progress.json` | What is finished |

**PASS** and **FAIL** follow the baselines' own limits. **BLOCKED** means the evidence is missing, and it is never a pass. **RECORDED** has no limit at v0.3.0. **REVIEW** needs a person to look at the pictures. Evade, deflect, guard and lock-on are deferred to combat in v0.6.0 and listed at the end of the report.

## Changing a test

Edit [`tools/hero/scripts.py`](../../../tools/hero/scripts.py), then run `python -m tools.hero.scripts`. The JSON files here are written by it. The rules are in [`tools/hero/rules.py`](../../../tools/hero/rules.py).
