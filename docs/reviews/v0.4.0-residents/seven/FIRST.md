# Independent blind city reading · first part

This is a still-image integration review for the 24 second-pass Shuangjin residents in the real city. You are one of two independent readers. Evaluate all 24 aliases in your own order, without seeking identities, expected answers, history, or another opinion. There is no quota. Document precisely whatever you see. Role D is the Designer. Role R is the independent Art Reviewer. Both are read-only.

In this first part inspect only the root AGENTS.md, the section from "## Repository review" up to the next level-two heading in docs/decisions.md, your assigned instructions, version, revision hash, branch, status without titles, and the PNGs in your assigned directory. Follow the blind-review sequence in that section. The remaining source review comes in part two after the unaided record is saved. No other paths, git history, file names of source assets, reference pictures, known points, another reader's folder, or external services. No agents, game, DCC runs, builds, edits to the project, commits or publishing. Write only your assigned notes and any lossless temporary tiles under your own scratch path. Do not open a key. If you see identifying material by accident, disclose it.

## What to open

Open every PNG of every assigned alias, including Low, without resampling, contrast changes or enlarging. These are unretouched central crops from offscreen editor gameplay at 100% render scale. The player lens is 75°. Epic is 2560 × 1440 and clear spring, noon or 22:30. Low is 1920 × 1080. Panels on a sheet are read left to right. The camera may be off axis. Ordinary stills hold eyes open looking straight ahead of the body, so do not infer live player tracking from them.

These are seven native sheets per alias issued in stages, all 646 original frames across 24 residents. Each panel is a native crop with no labels. Only the unused margins around shorter rows are filled. Inspect all panels. When the next batch is still in production, finish the current batch across all aliases first. No key or previous points until both readers have frozen the entire first reading.

| Sheet | View from the left |
|---|---|
| A | Epic player at 2 m, noon then night. The centre 1000 px from y = 160 to the bottom of the 1440 px frame |
| B | Epic player figure noon, figure night, reverse at noon |
| C | Low player figure noon then night, followed by Epic closed lids at 2 m at noon |
| D | Epic 75°. Above, zero, one or two available automatic pairs, adjacent before then after in each. Below, three levels forced at one camera. If there are three panels only, these are forced levels and no natural pair was available |
| E | Low diagnostic 24° portrait noon and night. Below, closed and looking to the character's left |
| F | Epic diagnostic 24° portraits at noon and night |
| G | Epic diagnostic 24° eyes. Open, half and closed above, left and right centrally, up and down below |

## How to judge

Look at balance and ground contact, the trade and held objects, gaze, lids, skin warmth and depth, bleaching, patches, hard seams or lighting baked into skin, hair and beard silhouettes and highlights, cloth, leather, lacquer, metal, day and night readability, how the person belongs in the place, and changes of colour, shape or missing parts across levels. Assess Low for completeness. Treat the enlarged lens and forced levels as diagnostic evidence. Note faults there, then assess player visibility at normal size. One city fault a player can see at native 2 m is a FAIL. A fault seen in a native player view from the side or back, or a visible jump at an intended switch, counts too. Do not waive a fault because a number passes or another view works. Do not declare unseen or obstructed evidence good.

Write the alias, sheets actually inspected, specific observations and the first visible issue with sheet number and location, or why it reads clean. Give a provisional PASS, FAIL or BLOCKED per alias. Include any doubts about the delivered models, but save attribution for part two. Do not guess a cause. Integration and the delivered model will need separate assessments. No exceptions may be waived by a reader.

Record one line per alias per stage or one combined line, keeping the evidence unambiguous. Save the blind notes to disk as you go. If context compacts, resume from your own notes and keep these restrictions in force. At the end, check that your file covers every alias and sheet, freeze the file, and report its SHA-256 digest, coverage and any limitation to the coordinator. Stop there. Do not proceed to part two without a new assignment.

## Viewing large sheets

In functions.exec use a short call with the output allowance below for two or three sheets. This avoids accidentally dropping the larger ones.

```javascript
// @exec: {"max_output_tokens": 40000}
const r = await tools.view_image({path:load('rolePath')+'/D01/A.png'})
image(r.image_url)
```

Set rolePath to the absolute path of your assigned folder, and use your own alias. If an image does not arrive or a tool would reduce it, use lossless native crops via PIL to divide that sheet into lossless overlapping tiles in your scratch area. Open all of the tiles. Do not rely on thumbnails. Use relative paths from the repository root.
