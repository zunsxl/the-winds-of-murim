# The Winds of Murim — Vision

> **Status:** Draft 4 (pending explicit owner approval; published by PR on the owner's instruction, [DEC-013](decisions.md#vision-decisions))
> **Title:** *The Winds of Murim* ([DEC-009](decisions.md#vision-decisions))
> **Target platform (initial):** PC (Windows), mouse-and-keyboard first ([DEC-009](decisions.md#vision-decisions))
> **Decision log:** [docs/decisions.md](decisions.md)

## Pitch

*The Winds of Murim* crosses *Where Winds Meet* (art style and context) with *Manor Lords* (gameplay and design). It is an organization and life-management game in which the player founds and runs their own sect, seen from an angled top-down view. The world starts as grounded *wuxia* and rises into *xianxia* grandeur as the sect's cultivators reach higher realms ([DEC-014](decisions.md#vision-decisions), [ART-RULE-001](decisions.md#art-sourcing-rules), [DEC-008](decisions.md#vision-decisions), [DEC-010](decisions.md#vision-decisions)).

## Core Identity

- **Organization and life management, not an action RPG.** The player founds and grows a sect: building and developing it, managing its people and resources, and running its day-to-day life. *Manor Lords* is the reference for how the game plays and how it is designed, with building up the organization as the focus ([DEC-014](decisions.md#vision-decisions)).
- **Unseen guiding spirit of the sect.** The player steers the sect as an institution across time, not as a single mortal character. Leaders can fall or pass on the mantle while the sect endures ([DEC-003](decisions.md#vision-decisions)).
- **Custom-sect sandbox.** Each playthrough, the player names their sect and shapes its philosophy (for example righteous, pragmatic or unorthodox, scholarly, reclusive) and its martial focus, then raises it from a handful of founders in the wilderness to a great sect. Starting scenarios set the kind of game: peaceful growth, survival, or competition with rivals ([DEC-006](decisions.md#vision-decisions)).

## Setting

- **An original, fictional martial world.** The Murim is our own invention. It takes the look and atmosphere of the historical-China martial world that *Where Winds Meet* shows, but it has no real dynasties, historical figures, places, or events, and it uses none of that game's names, characters, factions, or story ([DEC-017](decisions.md#vision-decisions), [ART-RULE-001](decisions.md#art-sourcing-rules)).
- **High cultivation is part of the world.** Spiritual veins, spirit stones, supernatural realm tiers, alchemy and talismans, and overt mystical phenomena sit alongside sect building ([DEC-001](decisions.md#vision-decisions)).
- **Grounded start, celestial heights.** Early village and outer-sect life is grounded *wuxia*. High cultivation realms deliberately break into overt *xianxia* spectacle: floating pavilions, radiant spirit formations, sky-splitting phenomena ([DEC-010](decisions.md#vision-decisions)).

## Art Target

- **Very similar to *Where Winds Meet*.** The art and design style should be very similar to *Where Winds Meet*: the look of its world, environments, architecture, characters, and overall atmosphere. It is the style target we are aiming for ([ART-RULE-001](decisions.md#art-sourcing-rules)).
- **Judged from this game's camera.** The player sees the world from an angled top-down view, so the likeness has to hold in what that view shows: architecture and how settlements sit in the land, terrain and vegetation, color, light, weather, and atmosphere, and, at the closest zoom, costume and silhouette. Detail that only reads at eye level waits for the first-person mode ([ART-RULE-002](decisions.md#art-sourcing-rules)).
- **Our own assets and designs.** Everything that ships is made for this project or properly licensed for it. Nothing is extracted, copied, or traced from *Where Winds Meet* or any other game, and reference material stays reference ([ART-RULE-001](decisions.md#art-sourcing-rules), [ART-RULE-003](decisions.md#art-sourcing-rules)).
- **The high-realm look has no reference yet.** *Where Winds Meet* is grounded, so it cannot be the target for the celestial end of the arc. The Designer proposes that look, with options, in `docs/art-direction.md` for the owner to choose ([ART-RULE-004](decisions.md#art-sourcing-rules)).

## Gameplay Pillars

### 1. Dual-Fabric Domain: Sect Compound + Foot-of-Mountain Village

The player builds and governs two parts of one domain that depend on each other ([DEC-004](decisions.md#vision-decisions)):

- **Foot-of-Mountain Village.** A commoner settlement that supports the sect: farming, market life, crafts, and promising recruits who can enter the sect.
- **Sect Compound.** The martial halls that watch over the village. This is where the cultivation side of the world is built, and where the rise from grounded to celestial shows.

### 2. Two-Tier Sect Hierarchy

The sect's people are managed at two scales ([DEC-002](decisions.md#vision-decisions), [DEC-016](decisions.md#vision-decisions)):

- **Groups.** Layfolk and support households (farming, hauling, crafts) and the sect's rank-and-file disciples are managed as households and cohorts, not as individuals. The player gives a group its work and direction, as *Manor Lords* does with its families.
- **Named Disciples and Elders.** A smaller, personal roster. Each has individual traits, martial growth, a cultivation realm, and needs. Not every disciple is on it.

### 3. Generational Saga with Real Stakes

- **One continuous clock, paced by the player.** Time runs continuously, and the player can pause it or change its speed. At ordinary speed the sect's daily life is there to watch and shape. Seasons are the rhythm the player plans around. Years pass quickly enough that a long playthrough spans generations ([DEC-015](decisions.md#vision-decisions)).
- **Generations.** Disciples age, elders pass down techniques before retiring or dying, and the sect changes from one generation to the next ([DEC-007](decisions.md#vision-decisions)).
- **Realm-extended longevity.** Breaking into higher cultivation realms extends a practitioner's life, so revered elders can span several mortal generations ([DEC-011](decisions.md#vision-decisions)).
- **Material and stability stakes.** Each season brings real pressure on food, fuel, the contentment of villagers and sect members (their approval of how they are led), and the sect's stability. Mismanagement can lead to desertion, famine, unrest, or collapse. Difficulty settings tune how hard this bites ([DEC-011](decisions.md#vision-decisions)).

### 4. Multi-Region *Murim* and On-Map Clashes

- **Multi-region map.** The village and sect start in one home region on a wider map. Neighboring regions hold spirit veins, scarce resources, neutral towns, bandit camps, and rival sects that the player can trade with, contest, or bring under their banner, as *Manor Lords* does with its regions ([DEC-012](decisions.md#vision-decisions)).
- **Clashes on the map, in real time.** Bandits, feuds, and rival sects are met on the same map and the same clock as everything else, not in a separate battle mode. Squads and formations defend the grounds or march out. Peaceful and low-raid difficulty options exist ([DEC-005](decisions.md#vision-decisions), [DEC-015](decisions.md#vision-decisions)).
- **Who fights.** Rank-and-file disciples fight as squads. Named Disciples and Elders take the field as individuals who lead squads or stand apart from them, and a higher realm visibly counts for more ([DEC-016](decisions.md#vision-decisions)).

### 5. Angled Top-Down Camera

The camera works like *Manor Lords*: an angled top-down view over the domain ([DEC-008](decisions.md#vision-decisions)).

## Out of Scope

**Deferred until the game is fully developed**

- **First-person character inhabitation.** In a later update the player will be able to step into any resident and control them in first person with full personal agency, including living in the sect and sparring or fighting. It is low priority: not for the first version, and no development starts until the game is fully developed. It is kept in mind as we plan ([DEC-008](decisions.md#vision-decisions), [DEC-003](decisions.md#vision-decisions)).

**Not planned** (adding any of these takes a new owner decision, [DEC-018](decisions.md#vision-decisions))

- Multiplayer and other online features. The game is single-player.
- An authored story campaign. Starting scenarios and the sandbox are the structure.
- Controller support and platforms other than Windows PC. Neither is part of the initial target, and nothing further is planned yet.

## Open Questions

- No vision questions are open. [DEC-015](decisions.md#vision-decisions) to [DEC-018](decisions.md#vision-decisions), [ART-RULE-002](decisions.md#art-sourcing-rules) to [ART-RULE-004](decisions.md#art-sourcing-rules), and the ownership part of [DEC-000](decisions.md#standing-rules) were delegated by the owner and chosen by the PR #1 reviewer on 2026-12-02. The owner can override any of them before approving this draft.
- Explicit owner approval of this draft is pending. Stage 2 (the Roadmap, `docs/scope.md`) starts after it, and Stage 3 (versioned product specs, `docs/specs/vX.Y.Z.md`) after that ([DEC-000](decisions.md#standing-rules), [DEC-013](decisions.md#vision-decisions)).
