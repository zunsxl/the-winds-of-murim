# Lotus Guard

The lotus in the lower left shows Hua Yan’s health. Each ivory petal represents one eighth of her HP. The rim shows the exact fraction clockwise from the top. At 75 HP, six petals and three quarters of the rim are lit.

The tracks beside the lotus show independent reserves. Each appears when its path reaches Early 1. A depleted reserve leaves an empty track.

| Mark | Reserve | Path |
|---|---|---|
| Red drop | Blood Essence | Body |
| Blue spark | Essence | Essence |
| Purple eye | Soul Essence | Soul |

## Try the study

Open [the gallery](index.html) in a browser from a checkout with Git LFS assets. It opens on Lotus Guard, the design implemented in PR #129. The other nine designs are studies. The [Shuangjin painting](../../atlas/cities/shuangjin/images/shuangjin-rain.png) supplies the backdrop.

- Drag **HP** to see the lotus change independently of all three reserves.
- Select **Start** for a new session or **One path** to see Essence alone.
- Compare **Fatigue** and **Trial ready**. In the game, fatigue takes priority.
- In **Travel**, set HP to 100. The lotus and trained reserves stay visible even at full health. In the game, press **F10** to hide or restore the HUD.

The gallery uses fixed examples. Its controls, labels and numbers appear only in the study.

## Unreal renders

The [1080p](LotusGuard-1920.png) and [1440p](LotusGuard-2560.png) images show the Unreal widget at 75 HP with 76% Blood Essence, 62% Essence and 42% Soul Essence. They come from the editor render test on commit `53dc2b2b1`. Packaged gameplay and visual acceptance remain open.

To reproduce the images, run `MurimGame.UI.LotusGuard.Render` in a graphics-enabled Unreal Editor. It writes both PNGs to `Saved/Previews/UI/`. Use `Murim.Hero.Health 75` in a development session to check the lotus before training any path.

See the [HUD requirements](../../specs/p2-2-cultivation-paths.md#art-requirements), [runtime behavior](../../specs/p2-2-cultivation-paths-technical-spec.md#lotus-guard) and [verification results](../../specs/p2-2-cultivation-paths-technical-spec.md#lotus-guard-verification).
