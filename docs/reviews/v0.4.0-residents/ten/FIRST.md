# Independent blind city reading · first part

You are one of two independent readers of 24 residents standing in the real city of Shuangjin. Role D is the Designer, role R the independent Art Reviewer. Both are read-only. Judge all 24 aliases in your own order, without seeking identities, expected answers, history or another opinion. There is no quota in either direction. Say precisely what you see.

In this part open only the root AGENTS.md, the section "Repository review" in docs/decisions.md up to the next level-two heading, this brief, VERSION and the PNGs in your own folder. Follow the blind-review sequence of that section: the wider source review comes in part two, after your unaided record is saved. No other paths, no git commands, no names of source assets, no reference pictures, no earlier reviews, no key, no other reader's folder, no external service. No agents, no game, no Blender, no builds, no edits to the project. Write only your notes and lossless tiles under your own scratch path. If you see identifying material by accident, say so.

## What to open

Open every PNG of every alias. They are unretouched crops from the running game at 100% render scale, never resized. The player's lens is 75°. Epic is 2560 × 1440, Low is 1920 × 1080, in clear spring weather, noon or 22:30. Panels read from left to right, then down. Stills hold the eyes open and straight ahead of the body, so do not infer from them where a person looks in play.

| Sheet | Panels |
|---|---|
| 01-front | Epic player's view from 2 m, noon, night |
| 02-one-side, 03-other-side | The same distance from about 30° to either side, noon, night. A wall can rule out one side |
| 04-figure | Epic whole figure at noon and night, then from behind at noon |
| 05-low-and-closed | Low whole figure at noon and night, then Epic closed lids from 2 m |
| 06-distance | One or two pairs at noon, just before and just after an automatic change of detail level. Missing where buildings block the view |
| 07-levels | Three detail levels forced at one camera |
| 08-face | Diagnostic 24° portrait on Epic, noon, night |
| 09-low-face | Diagnostic 24° portrait on Low, noon, night |
| 10-eyes | Diagnostic 24° eyes on Epic: open, half, closed, left, right, up, down. The last two are Low, closed and left |

Open the files with your Read tool. No sheet is larger than 2000 pixels, so none is shrunk. When something is doubtful, cut a lossless native tile with PIL into your scratch folder and look again, enlarged if need be, then judge at normal size.

## How to judge

Look at balance and ground contact, trade and held objects, gaze, lids, skin warmth and depth, bleaching, patches, hard seams or painted light on skin, hair and beard silhouettes and highlights, cloth, leather, lacquer, metal, readability by day and night, how the person belongs in the place, and changes of colour, shape or missing parts between levels. Judge Low for completeness. The 24° lens and forced levels are diagnostic: note faults there, then decide whether a player sees them at normal size.

One fault on the person, their clothes or their things that a player can see at native size from the front, a side or behind is a **FAIL**. A visible jump at an automatic switch counts too. Do not waive a fault because another view works, and do not call something good that you could not see. A fault in the scenery that has nothing to do with the person goes into your notes separately. Ordinary wear, folds, shadow and brushwork are not faults when they read as such.

For each alias write the sheets inspected, specific observations, the first visible fault with sheet and place or why it reads clean, and a provisional PASS, FAIL or BLOCKED. Add doubts about the model itself, without attributing them yet. Do not guess causes. No reader may waive an exception.

Save as you go, one line or short paragraph per alias, so that you can resume from your own notes if your context is compacted. The restrictions stay in force. At the end check that every alias and sheet is covered, stop changing the file, and report its SHA-256, the totals and any limitation. Stop there. Part two comes as a new assignment.
