#include "Hero/MurimHeroAnimLean.h"
#include "Hero/MurimHeroAnimDirector.h"

namespace
{
// A quarter turn at a jog pulls three times as hard as her weight. Nobody leans that far, so the lean levels off early
// and a gentle curve still shows.
constexpr double GHalfwayCmPerSec2 = 900.0;
constexpr double GMostJogLeanDeg = 5.5;
constexpr double GMostSprintLeanDeg = 7.0;
constexpr double GNoLeanCmPerSec = 200.0; // A walk turns in steps and stays upright
constexpr double GJogCmPerSec = 380.0;
constexpr double GSprintCmPerSec = 590.0;
constexpr double GLeastWayCmPerSec = 60.0; // Slower, the way she goes says nothing yet
// The whole turn takes a fifth of a second at a jog. The trunk is there by the end of it and does not follow the jitter
// of a mouse. The arms balance what the trunk has begun.
constexpr double GSideHalfLifeSec = 0.05;
constexpr double GArmsHalfLifeSec = 0.065;
constexpr double GElbowHalfLifeSec = 0.082;
constexpr double GHandHalfLifeSec = 0.115;
constexpr double GOutsideFoldPerDeg = 1.4;
constexpr double GInsideFoldPerDeg = 0.55;
// By the speed that is still missing, because that is the most on the very first step. The speed itself eases in. From
// a jog to a sprint 210 cm/s are missing. Coming down, the sprint's own lean leaves with the legs and less is needed.
constexpr double GForwardDegPerCmPerSec = 0.024;
constexpr double GBackDegPerCmPerSec = 0.014;
constexpr double GMostForwardDeg = 7.0;
constexpr double GMostBackDeg = 5.0;
constexpr double GForwardHalfLifeSec = 0.035;
constexpr double GPaceChangeSec = 0.35; // Something in her way can keep her from the speed for good. The push ends
constexpr double GPaceFadeSec = 0.15;
constexpr double GMovingCmPerSec = 120.0; // From rest the clip of the start leans for her
// Its lean belongs to a push straight ahead. Setting off the other way she turns first, and a tap ends before she has
// pushed at all. Until she gains speed she takes back most of it.
constexpr double GTurnsUprightDeg = 9.0;
constexpr double GPushesCmPerSec = 160.0;
// Out of a sharp corner at a run she drives on for a moment, although she never lost her speed.
constexpr double GCornerJogDeg = 6.1; // The running clips already carry some of the forward lean
constexpr double GCornerSprintDeg = 3.1;
constexpr double GCornerDeg = 60.0;       // From here on a turn is a corner
constexpr double GCornerDegPerSec = 90.0; // Slower than this it is a bend in the road
constexpr double GCornerSec = 0.23;
constexpr double GCornerFadeSec = 0.2;
constexpr double GCornerCmPerSec = 300.0; // At a run only

void Follow(double& InOutDeg, double& InOutSpeed, double WantedDeg, double HalfLifeSec, double Dt)
{
	double Off = InOutDeg - WantedDeg;
	MurimHeroMath::DecaySpring(Off, InOutSpeed, HalfLifeSec, Dt);
	InOutDeg = WantedDeg + Off;
	if (WantedDeg == 0.0 && FMath::Abs(InOutDeg) < 1.0e-3 && FMath::Abs(InOutSpeed) < 0.1)
	{
		InOutDeg = InOutSpeed = 0.0; // Back in the plain loop, to the last digit
	}
}

double LoopSpeed(const FMurimHeroClipSet& Clips, EMurimHeroGait Gait)
{
	return Gait == EMurimHeroGait::Sprint ? Clips.Fact(EMurimHeroClip::Sprint).SpeedCmPerSec
	       : Gait == EMurimHeroGait::Jog  ? Clips.Fact(EMurimHeroClip::Jog).SpeedCmPerSec
	       : Gait == EMurimHeroGait::Walk ? Clips.Fact(EMurimHeroClip::Walk).SpeedCmPerSec
	                                      : 0.0;
}
} // namespace

/** By the pull to the side: her speed times how fast the way she goes comes round. */
double FMurimHeroLean::WantedSideDeg(const FMurimHeroMotion& Motion, double Dt) const
{
	if (!bKnown || FMath::Min(Motion.SpeedCmPerSec, LastCmPerSec) < GLeastWayCmPerSec)
	{
		return 0.0;
	}
	const double WayDeg = MurimHeroMath::YawOf(FVector(Motion.VelocityCmPerSec.X, Motion.VelocityCmPerSec.Y, 0.0));
	const double Speed = 0.5 * (Motion.SpeedCmPerSec + LastCmPerSec);
	const double Pull = Speed * FMath::DegreesToRadians(FRotator::NormalizeAxis(WayDeg - LastWayDeg)) / Dt;
	const double Most = Speed < GJogCmPerSec
	                        ? FMath::GetMappedRangeValueClamped(FVector2D(GNoLeanCmPerSec, GJogCmPerSec),
	                                                            FVector2D(0.0, GMostJogLeanDeg), Speed)
	                        : FMath::GetMappedRangeValueClamped(FVector2D(GJogCmPerSec, GSprintCmPerSec),
	                                                            FVector2D(GMostJogLeanDeg, GMostSprintLeanDeg), Speed);
	return Most * Pull / FMath::Sqrt(Pull * Pull + GHalfwayCmPerSec2 * GHalfwayCmPerSec2);
}

/** Forward, once she has come round a sharp corner at a run. Added to what a change of pace asks for. */
double FMurimHeroLean::WantedOutOfCornerDeg(const FMurimHeroMotion& Motion, const FMurimHeroScore& Score, double Dt)
{
	const bool bRuns = bKnown && Score.bPaces && !bOnTreads && Motion.Phase != EMurimHeroPhase::Pivot &&
	                   FMath::Min(Motion.SpeedCmPerSec, LastCmPerSec) >= GCornerCmPerSec;
	const double WayDeg = MurimHeroMath::YawOf(FVector(Motion.VelocityCmPerSec.X, Motion.VelocityCmPerSec.Y, 0.0));
	const double Turned = bRuns ? FRotator::NormalizeAxis(WayDeg - LastWayDeg) : 0.0;
	CornerSec = bRuns ? CornerSec + Dt : 1.0e6;
	if (FMath::Abs(Turned) < GCornerDegPerSec * Dt)
	{
		CornerDeg = 0.0;
	}
	else
	{
		const double Before = CornerDeg * Turned < 0.0 ? 0.0 : CornerDeg;
		CornerDeg = Before + Turned;
		CornerSec = FMath::Abs(Before) < GCornerDeg && FMath::Abs(CornerDeg) >= GCornerDeg ? 0.0 : CornerSec;
	}
	const double Most = FMath::GetMappedRangeValueClamped(
	    FVector2D(GJogCmPerSec, GSprintCmPerSec), FVector2D(GCornerJogDeg, GCornerSprintDeg), Motion.SpeedCmPerSec);
	return Most * (1.0 - MurimHeroMath::Ease((CornerSec - GCornerSec) / GCornerFadeSec));
}

/** For a change of pace within the loops. Starts, stops and pivots have a lean of their own, which can come too early.
 */
double FMurimHeroLean::WantedForwardDeg(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion,
                                        const FMurimHeroScore& Score, double Dt)
{
	const bool bBegins =
	    Score.bPaces && !bOnTreads && LastCmPerSec >= GMovingCmPerSec && (Motion.Gait != LastGait || !bByLoop);
	PaceSec = bBegins ? 0.0 : PaceSec + Dt;
	const double To = LoopSpeed(Clips, Motion.Gait);
	if (Score.bStarts && Motion.Phase == EMurimHeroPhase::Pivot)
	{
		PaceSec = 1.0e6;
		return -GTurnsUprightDeg * (1.0 - MurimHeroMath::Ease(Motion.SpeedCmPerSec / GPushesCmPerSec));
	}
	if (!Score.bPaces || To <= 0.0)
	{
		PaceSec = 1.0e6;
		return 0.0;
	}
	const double Lasts = 1.0 - MurimHeroMath::Ease((PaceSec - GPaceChangeSec) / GPaceFadeSec);
	const double Missing = To - 0.5 * (Motion.SpeedCmPerSec + LastCmPerSec);
	return Lasts * FMath::Clamp(Missing * (Missing > 0.0 ? GForwardDegPerCmPerSec : GBackDegPerCmPerSec), -GMostBackDeg,
	                            GMostForwardDeg);
}

const FMurimHeroLeanNow& FMurimHeroLean::Step(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion,
                                              const FMurimHeroScore& Score, double Dt)
{
	if (Dt > 0.0)
	{
		const double Side = Score.bLeans ? WantedSideDeg(Motion, Dt) : 0.0;
		Follow(Now.SideDeg, SideSpeed, Side, GSideHalfLifeSec, Dt);
		Follow(Now.ArmsDeg, ArmsSpeed, Side, GArmsHalfLifeSec, Dt);
		// A pivot is already in the clip. Let the arms finish turning after the ribs, without adding more lean.
		const double Lead =
		    Score.bTurnsOnBall ? FRotator::NormalizeAxis(Motion.TorsoYawDeg - Motion.FacingYawDeg) : 0.0;
		Follow(Now.PivotLagDeg, PivotLagSpeed, FMath::Clamp(-0.18 * Lead, -4.0, 4.0), GArmsHalfLifeSec, Dt);
		// Each arm keeps its own momentum when the outside of the turn switches sides.
		// Give the palm the same destination as the elbow so the wrist relaxes in a steady curve.
		for (int32 Arm = 0; Arm < 2; ++Arm)
		{
			const bool bOutside = Arm == 0 ? Side > 0.0 : Side < 0.0;
			const double Fold = FMath::Abs(Side) * (bOutside ? GOutsideFoldPerDeg : GInsideFoldPerDeg);
			Follow(Now.ElbowDeg[Arm], ElbowSpeed[Arm], Fold, GElbowHalfLifeSec, Dt);
			Follow(Now.HandDeg[Arm], HandSpeed[Arm], Fold, GHandHalfLifeSec, Dt);
		}
		const double Drives = WantedOutOfCornerDeg(Motion, Score, Dt);
		const double Forward =
		    bKnown ? FMath::Min(WantedForwardDeg(Clips, Motion, Score, Dt) + Drives, GMostForwardDeg) : 0.0;
		Follow(Now.ForwardDeg, ForwardSpeed, Forward, GForwardHalfLifeSec, Dt);
	}
	LastWayDeg = MurimHeroMath::YawOf(FVector(Motion.VelocityCmPerSec.X, Motion.VelocityCmPerSec.Y, 0.0));
	LastCmPerSec = Motion.SpeedCmPerSec;
	LastGait = Motion.Gait;
	bByLoop = Score.bPaces || Score.bOnTreads;
	bOnTreads = Score.bOnTreads;
	bKnown = true;
	return Now;
}
