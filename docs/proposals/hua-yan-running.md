# How Hua Yan runs

Movement study · 27 December 2026 · v0.3.0 at `6f3584e4b` · Proposed direction · Built on 28 December 2026, see the [rework](../reviews/v0.3.0/running-rework.md), the [reference match](../reviews/v0.3.0/reference-match.md) and the [stride and turn follow-up](../reviews/v0.3.0/stride-and-cuts.md)

## Lead reference · Sword and Fairy

The owner's preferred example is [Yue Qingshu crossing the village in *Sword and Fairy: Together Forever*](https://www.youtube.com/watch?v=SDcYlRbkFL4&t=2100s). Use that passage to guide the feel of everyday travel. The other five clips help answer specific questions about movement. The following choices for Hua Yan are proposals.

**Can we tell it's Hua Yan from behind in two strides, even in silhouette?** Start with an easy, upright jog. Give her a steady gaze, quick feet and one small asymmetry. On the backswing her right elbow opens just enough to clear the armlet. Her left hand comes through closer to her ribs.

Carry that composure into the sprint. Let the longer push off the ground and the sharper backward swing of her elbows show the effort. Keep her shoulders low and her fingers loose. At a corner, let her chest lead the turn and her hair finish it. Watch the first two strides out of the turn to see whether she finds the same easy rhythm again.

## Six runs to watch

Watch once at normal speed for the impression, then at half speed for one detail. Times are approximate viewing windows selected from the public video previews. They include some transitions and cuts. These are qualitative observations. No joint angles, foot timing or input latency were measured from the videos.

### Everyday travel

1. **[Yue Qingshu · Sword and Fairy: Together Forever · 35:00–35:55](https://www.youtube.com/watch?v=SDcYlRbkFL4&t=2100s)** · Rubhen925, PS5 gameplay. Start at the doorway. Follow the green figure between the buildings and out onto the village path. The long hair and ribbons make the direction of travel easy to see, but they also occupy much of the back. For Hua Yan, watch the space on either side of the waist. Can you see the hands change direction even when her hair swings across her back? [Publisher's character guide](https://asia.gamesource-ent.com/en-HK/news/detail/631)

2. **[Woman warrior · Where Winds Meet · 34:10–34:20](https://www.youtube.com/watch?v=46Yjar2bE34&t=2050s)** · madboxtnt, part 7. A short stretch of dirt path beside a red wall. The pale figure is small in the landscape, and the hem obscures much of the leg action. Look away from the feet and follow the head and elbows. Try the same test from six metres in Shuangjin. Keep the turn readable before the hair catches up.

### How the same runner changes speed

3. **[Malignis · Skyrim animation showcase · 0:38–0:54](https://www.youtube.com/watch?v=eBI6uB2zkMc&t=38s)** · Raven's workshop, a custom animation set. The camera shows the runner from behind, the front and the side. At [0:49](https://www.youtube.com/watch?v=eBI6uB2zkMc&t=49s) the profile exposes the forward pitch and the heel folding up behind the hips. Compare that with how little of the trailing leg you can see from behind. Test Hua Yan's sprint with a stronger backward elbow drive before adding any extra bounce.

4. **[Lara Croft · Tomb Raider running evolution · 0:26–0:43](https://www.youtube.com/watch?v=KvFV_bXMfjA&t=26s)** · Benchmark Life. Watch the cut from *Underworld* to *Tomb Raider* (2013) around 0:30. The wide, raised elbows give way to a lower arm swing with more space between hand and waist at the bottom. The camera and terrain change too. Use this cut to compare silhouettes. For Hua Yan, try a narrow forward swing and let daylight show behind each elbow on the return.

### What happens when the route changes

5. **[Aloy · Horizon Forbidden West · 2:50–3:13](https://www.youtube.com/watch?v=wQATS4HOxdo&t=170s)** · PlayStation, State of Play. Follow her from the shaded path into the shallows. Hair, gear and bright foliage compete for attention. Watch which arm and leg shapes still separate from the background. In Shuangjin, repeat a run from shade into sunlight and look for the sandal leaving the paving and the hand passing the waist.

6. **[Naoe · Assassin's Creed Shadows · 0:00–0:11](https://www.youtube.com/watch?v=FjlWrykpa5g)** · Ubisoft, sprint dodge. Watch the approach to the barrier. The low forward line makes the next action legible before the dive. [Ubisoft describes the dodge as a distinct sprint action](https://quebec.ubisoft.com/en/assassins-creed-shadows-parkour-system-overview/). Borrow the clarity of intent for Hua Yan's first two driving steps. Let her rise into a sustainable run. Keep the dive and roll outside this on-foot study.

## A first acting pass

Hua Yan threads a market lane, spots someone beyond the next corner, sprints to catch up and stops beside them. Try this sequence with the current rig and camera.

| Beat | What the player should see | What would weaken it |
| --- | --- | --- |
| Jog | Her gaze stays on the route. Shoulders turn gently against the hips. Soft fingers pass beside the waist. | A fixed head, stiff wrists or both elbows held out for the entire stride. |
| Accelerate | The chest inclines and the rear elbow drives back on the first push. The trailing heel folds up to clear the ground. | A wind-up before she moves, or a jog simply played faster. |
| Sprint | Her stride opens up. She settles into a forward lean, keeping the same relaxed hands and clear space for the right armlet. | Raised shoulders, clenched fists or a deep crouch held for the whole run. |
| Turn | Her chest aims into the opening. The outside arm balances the turn as the planted foot redirects her. The hair follows. | Rotating as one piece, a sliding sole or a wrist vanishing against the torso. |
| Stop | She absorbs the last step through ankle, knee and hip. Her hands settle a beat after her weight does. | A skid or a decorative extra step that changes her stopping point. |

**Compare two takes.** A is the current run. In B, change only the path of the arms and hands, keeping footfalls, head motion, speed and camera identical. Watch two strides from the right shoulder, then in profile. Hide the labels and ask which runner looks more composed, which looks ready to turn, and what cue gave that impression. If the only difference people notice is the jewellery, repeat in silhouette. Test the torso and braking ideas separately after that.

## What is already there

The [animation recipes](../../tools/dcc/hero/animation/recipes.py) use the ACCAD `Male2_C3_Run` take for the jog and `Female1_C03_Run` with an upper-body contribution from the jog take for the sprint. The [source ledger](../../ArtSource/Animation/HuaYan/ledger.json) and [clip guide](../../ArtSource/Animation/HuaYan/README.md) explain the retiming and separately authored shoulders, arms and hands. The current recipes already allow for her right armlet. The proposal makes that existing detail easier to read across both speeds. It needs no new performer or wardrobe.

| Flat ground | Speed | Steps per second | One full left-to-left cycle at 60 fps | Shoulder distance |
| --- | ---: | ---: | ---: | ---: |
| Jog | 3.8 m/s | 3.30 | 36 frames | 3.5 m |
| Sprint | 5.9 m/s | 3.75 | 32 frames | 4 m |

On 28 December the owner approved trying the lead runner's cadence if the turn and ground contact checks held. The [follow-up](../reviews/v0.3.0/stride-and-cuts.md) moved the flat jog from 3.00 steps a second and 40 frames to the values above. The source cycle plays by distance. The stair jog stays at 3.00.

These are the project's [movement settings](../../Content/Data/HeroMovement.json), [authored loops](../../Content/Data/HeroAnimation.json) and [camera trials](../specs/v0.3.0.md). The [movement guide](../movement-baseline.md#current-baseline), live manifest and [technical spec](../specs/v0.3.0-technical-spec.md) all reflect the 32 imported clips. The earlier 27 December [movement study](../reviews/v0.3.0/movement-106.md) flagged wrist visibility and hair recovery, followed by the 28 December [rework](../reviews/v0.3.0/running-rework.md), [reference match](../reviews/v0.3.0/reference-match.md) and [stride and turn follow-up](../reviews/v0.3.0/stride-and-cuts.md). The [art review record](../reviews/v0.3.0/README.md) says its editor captures are outside the repository. This study does not judge a new in-engine performance.

## Checks for a future animation pass

- Keep Hua Yan's costume, sandals, jewellery and hair ornaments unchanged under [DEC-173](../decisions.md#playable-hero). Use the videos to study intent and timing only under [ART-RULE-003](../decisions.md#art-sourcing-rules). Keep the existing [Phantom Blade Zero comparison](../reviews/v0.3.0/movement-106.md#comparison-chosen-before-the-review) for weight and response.
- Compare both shoulders and a side view on paving, at a doorway, on stairs and through turns in both directions. Check at playing speed first. Include 2, 3.5 and 6 m views at Epic and Low for the [visual review](../visual-fidelity.md#required-visual-checks). Keep hands and feet visible against hair, shadow and the street.
- Preserve the [v0.3.0 checks](../specs/v0.3.0.md) for cadence, a 0.38 s sprint start, 0.25 s planted stop and roughly 0.65 s reversal. Check source contact drift within 1.5 cm and finished planted-foot drift within 3 cm using [ART-044 and T-ENG-48](../specs/v0.3.0-technical-spec.md). Keep [independent review](../decisions.md#standing-rules) and the owner's movement judgment open.
