# Shuangjin environment handoff

28 December 2026 · [PR #112](https://github.com/zunsxl/the-winds-of-murim/pull/112) · Shipped art `0241b7269`

**The art is imported and playable. Its last review failed, and the fixes made since then have not been reviewed.** The owner closed the study before the final capture. Read the [review](README.md) for the results and open failures.

If another blind review is planned, keep this document, the keys and all earlier findings from its readers until both first impressions are sealed.

## Status of the original steps

| Step | Status |
|---|---|
| Protect the control | Done. Placement tables match `main`. The city was not reassembled or relit |
| Import and save | Done. The saved map passes inspection after reload |
| Verify gameplay and support | Done on `0241b7269`. Two known cargo lifts remain |
| Repeat the registered controls | Done on `5eb1a654f`. **Stopped partway on `0241b7269`** |
| Prioritize the Low gate reveal | Done on `5eb1a654f`. The hall front is whole in 25 repeated walks. Coarse roofs remain on the reverse turn |
| Repeat both independent reviews | Done once on `5eb1a654f`, **failed on both presets**. Not repeated on `0241b7269` |

## If the work resumes

1. **Decide on the rendering memory first.** [Rendering causes](rendering-causes.md) gives the pool sizes that restored the roofs. The change costs memory that `main` saved on purpose, and it alters every capture.
2. **Capture the chosen build in full**, with the same cameras as `5eb1a654f`. Use a machine with no other editor open and discard the first session after an import.
3. **Add the missing evidence**: plants in wind, repeated night starts in the hall, and walks at dawn, at night and in snow.
4. **Run a new blind review** with two readers who have seen none of this, under [PROC-004](../../decisions.md#standing-rules) and [DEC-167](../../decisions.md#visual-production-contract).

District acceptance and baseline promotion remain separate decisions. Open items are in the [tech debt list](../../tech-debt.md).

## Local evidence to keep

These files are not in the repository. Losing the original captures means recapturing the control.

- **Original city:** `Saved/Patina/before`, split between the two capture checkouts on the archive machine. The workshop machine holds a second set of 548 stills in its pinned control checkout.
- **First revision:** `Saved/Patina/final` on the archive machine, with the anonymous packets given to the readers.
- **Shipped revision:** `Saved/Patina/merged` on the workshop machine holds the spot stills and gameplay results. The archive machine holds a partial `Saved/Patina/final2`.
