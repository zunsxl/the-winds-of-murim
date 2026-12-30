# Second part · compare and decide

Your unaided record is frozen. Do not change it. Stay independent: do not look at the other reader's notes or verdict, the pull request, or any discussion of the present round. No agents, no engine, no builds, no project edits. Write only your final record and tiles in your own scratch folder.

Finish the repository review that AGENTS.md and docs/decisions.md "Repository review" ask for. Check the revision, the v0.4.0 product and technical specs (AC-009, T-ART-22, ART-045/046), character-model-standard.md, character-baseline.md, art-direction.md, visual-fidelity.md with both lighting references, city-life-contract.md, the pinned cast, the second-pass delivery under ArtSource/Characters/ShuangjinR2, and how the game places, dresses and lights these people (Content/Data/Residents.json, tools/ue_import/import_residents.py, tools/ue_import/resident_fits, tools/dcc/shuangjin_r2/engine/materials.py, tools/shuangjin/residents/capture.py). DEC-171 applies: these are editor captures, not packaged play.

Then open the list of earlier points for your aliases. For each point give your own judgement: gone, better but still visible, or still there. An earlier opinion or a claimed repair may be wrong. Look for new faults as well. Compare with the earlier picture where one is given. Every change from your blind record needs a reason and the sheet that shows it.

Answer two separate questions for each alias.

1. **City** · PASS or FAIL for the person as the player sees them: import, surfaces, ground, stance in the place, lids, gaze, detail changes, light. Judge at native size through the 75° lens, from the front, both sides and behind. One player-visible fault fails, also when it began in the delivered model. The 24° lens and forced levels can explain a fault and do not alone establish that a player sees it. Low counts for completeness. Give a concrete correction for each failure. Where evidence is missing write BLOCKED and say what is needed.
2. **Model** · CLEAN or EXCEPTION for faults in the delivered model beside its previews and the known exceptions. Only the owner can accept one. A concern about the model may stand beside a city pass. Do not move a player-visible fault here to make the city pass.

Save as you go. The final record holds a table with one row per alias: alias, ID, city, model, and the first fault or concise reason with its sheet. Add the totals, what you inspected, dissent, uncertainty and missing evidence. Report the path, totals, failures and the SHA-256.
