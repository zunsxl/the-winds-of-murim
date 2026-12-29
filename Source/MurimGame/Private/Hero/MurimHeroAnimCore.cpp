#include "Hero/MurimHeroAnimCore.h"

namespace
{
constexpr double GTeleportSlackCm = 60.0;
constexpr double GLongestStepSec = 0.1;
constexpr double GTurnsAtOnceSpeed =
    480.0; // Faster, she leans into a turn and it does not end from one step to the next
constexpr double GMaxTurnAheadDeg = 60.0;
constexpr double GMaxLeadDeg = 50.0;
constexpr double GReportFloorCm = 40.0;
constexpr double GRiseHalfLifeSec = 0.06;
constexpr double GSlowCmPerSec = 60.0;
constexpr double GFastestTurnDegPerSec = 1300.0; // Nothing in the movement model turns her faster on purpose

bool IsRunningStride(const FMurimHeroScore& Score, const FMurimHeroMotion& Motion)
{
	const bool bDrivingOut = Score.bTurnsOnBall && Motion.BrakeLeftSec <= 0.0 && Motion.SpeedCmPerSec > GSlowCmPerSec;
	return (Score.bPaces || bDrivingOut || (Score.bTurning && Score.bStarts)) && !Score.bWalks && !Score.bOnTreads;
}
} // namespace

void FMurimHeroAnimCore::Prepare(const FMurimHeroRig& InRig, FMurimHeroClipSet::FSampler Sampler)
{
	Director.Reset();
	Lean.Reset();
	GiveWay.Reset();
	Feet.Reset();
	Poser.Init(InRig);
	Clips.Measure(InRig, Sampler);
	Input = FMurimHeroPoseInput{};
	bFresh = true;
}

FMurimHeroFootReport FMurimHeroAnimCore::ReportFoot(int32 Side) const
{
	const FMurimHeroPoseResult& Result = Poser.GetResult();
	FMurimHeroFootReport Report;
	Report.SoleCm = Result.Prints[Side].BallCm;
	Report.bScorePlanted = Result.bValid && Result.bScorePlanted[Side];
	Report.bHeld = Result.bValid && Result.bPlanted[Side];
	Report.bOutOfReach = Result.bValid && Result.bOutOfReach[Side];
	return Report;
}

void FMurimHeroAnimCore::FindFloor(const IMurimHeroFloor& Floor, FMurimHeroFootReport& InOutReport)
{
	FVector Top;
	FVector Normal;
	const bool bFound = Floor.FindSurface(InOutReport.SoleCm, GReportFloorCm, GReportFloorCm, Top, Normal);
	InOutReport.FloorZCm = bFound ? Top.Z : std::numeric_limits<double>::quiet_NaN();
}

double FMurimHeroAnimCore::SteadyFacing(double FacingYawDeg, double Dt)
{
	const double Turned = FRotator::NormalizeAxis(FacingYawDeg - LastFacingDeg);
	LastFacingDeg = FacingYawDeg;
	if (Input.bSnap)
	{
		FacingCarryDeg = FacingCarrySpeed = 0.0;
	}
	else if (FMath::Abs(Turned) > GFastestTurnDegPerSec * Dt)
	{
		FacingCarryDeg -= Turned;
	}
	MurimHeroMath::DecaySpring(FacingCarryDeg, FacingCarrySpeed, 0.05, Dt);
	return FRotator::NormalizeAxis(FacingYawDeg + FacingCarryDeg);
}

/** Where she is, whether she was put there, and how fast the ground under her rises. */
void FMurimHeroAnimCore::ReadPlace(const FMurimHeroFrame& Frame)
{
	const FMurimHeroMotion& Motion = Frame.Motion;
	Input.ComponentToWorld = Frame.ComponentToWorld;
	Input.ComponentToWorld.SetScale3D(FVector::OneVector);
	const FVector Root = Input.ComponentToWorld.GetLocation();
	const double Speed = FMath::Max(Motion.SpeedCmPerSec, FMath::Abs(Motion.VerticalCmPerSec));
	const bool bTeleported = FVector::Dist(Root, LastRootCm) > GTeleportSlackCm + Speed * Frame.Dt * 1.5;
	const double Rise = Frame.Dt > 0.0 && Motion.bGrounded ? (Root.Z - LastRootCm.Z) / Frame.Dt : 0.0;
	LastRootCm = Root;
	Input.bSnap = Frame.bSnap || bTeleported || bFresh;
	RiseCmPerSec = Input.bSnap ? 0.0 : FMath::Lerp(Rise, RiseCmPerSec, FMath::Pow(0.5, Frame.Dt / GRiseHalfLifeSec));
	bFresh = false;
	Input.Dt = FMath::Clamp(Frame.Dt, 0.0, GLongestStepSec);
	Input.bStalled = Frame.Dt > GLongestStepSec;
}

/** The feet as they stood after the last frame, seen the way she faces now. Nothing after a teleport. */
FMurimHeroStance FMurimHeroAnimCore::StanceNow(double FacingYawDeg) const
{
	FMurimHeroStance Stance;
	for (int32 Side = 0; Side < 2 && !Input.bSnap; ++Side)
	{
		const FMurimHeroFootGoal& Goal = Feet.Goal(Side);
		// In the air the clip alone has the foot, and the goal only follows it.
		const FVector& Ball = Goal.Hold > 0.0 ? Goal.Print.BallCm : Poser.GetResult().Prints[Side].BallCm;
		const FVector Off = MurimHeroMath::YawQuat(-FacingYawDeg).RotateVector(Ball - LastRootCm);
		Stance.AtCm[Side] = FVector2D(Off.X, Off.Y);
		Stance.bStands[Side] = Goal.bPlanted;
		Stance.LiftCm[Side] = Goal.bPlanted || Goal.Hold < 1.0 ? 0.0 : Goal.LiftCm;
	}
	return Stance;
}

/** Whether she comes down to a walk just now, from which pace and for how long already. */
void FMurimHeroAnimCore::WatchSlowing(const FMurimHeroMotion& Motion, bool bWalksOn, FMurimHeroFeetInput& Ground)
{
	const double WalksAt = Clips.Fact(EMurimHeroClip::Walk).SpeedCmPerSec;
	if (bWalksOn && !Input.bSnap && Motion.SpeedCmPerSec > WalksAt + 5.0)
	{
		SlowsFrom = SlowsSec < 0.0 ? FMath::Max(LastSpeed, Motion.SpeedCmPerSec) : SlowsFrom;
		SlowsSec = SlowsSec < 0.0 ? Input.Dt : SlowsSec + Input.Dt;
		Ground.SlowsFromCmPerSec = SlowsFrom;
		Ground.SlowsToCmPerSec = WalksAt;
		Ground.SlowsSec = SlowsSec;
	}
	else
	{
		SlowsSec = -1.0;
	}
	LastSpeed = Motion.SpeedCmPerSec;
}

FMurimHeroFeetInput FMurimHeroAnimCore::ForFeet(const FMurimHeroMotion& Motion, double LeadDeg)
{
	FMurimHeroFeetInput Ground;
	Ground.Dt = Input.Dt;
	Ground.RootCm = LastRootCm;
	Ground.FacingYawDeg = Motion.FacingYawDeg;
	// The torso leads by no more than its limit. Once the lead gets smaller it is exactly what is left of the turn.
	const bool bKnown =
	    Motion.SpeedCmPerSec < GTurnsAtOnceSpeed && FMath::Abs(LeadDeg) < FMath::Abs(LastLeadDeg) - 0.01;
	Ground.LeadDeg = bKnown || FMath::Abs(LeadDeg) < 0.01 ? FMath::Abs(LeadDeg) : GMaxTurnAheadDeg;
	Ground.bGoesRound =
	    Motion.Gait == EMurimHeroGait::Walk && !Motion.bStairs && Motion.Phase == EMurimHeroPhase::Steady;
	Ground.bPivoting = Motion.Phase == EMurimHeroPhase::Pivot;
	// The hips begin turning halfway through the braking ramp.
	Ground.bRoundingPlant = Ground.bPivoting && Motion.PhaseTimeSec >= Motion.BrakeLeftSec;
	Ground.bRunningStride = IsRunningStride(Input.Score, Motion);
	Ground.TurnLeftDeg = Input.TurnLeftDeg;
	LastLeadDeg = LeadDeg;
	Ground.VelocityCmPerSec = FVector2D(Motion.VelocityCmPerSec.X, Motion.VelocityCmPerSec.Y);
	WatchSlowing(Motion, Ground.bGoesRound, Ground);
	if (Motion.Phase == EMurimHeroPhase::Stop)
	{
		Ground.StopLeftSec = Motion.PhaseAlpha > 0.01 ? Motion.PhaseTimeSec * (1.0 / Motion.PhaseAlpha - 1.0) : 0.2;
	}
	const FMurimHeroPoseResult& Last = Poser.GetResult();
	for (int32 Side = 0; Side < 2; ++Side)
	{
		Ground.PosedPrint[Side] = Last.Prints[Side];
		Ground.bOutOfReach[Side] = Last.bOutOfReach[Side];
		Ground.SlackCm[Side] = Last.SlackCm[Side];
	}
	return Ground;
}

void FMurimHeroAnimCore::Update(const FMurimHeroFrame& Frame, const IMurimHeroFloor& Floor)
{
	ReadPlace(Frame);
	if (Input.Dt <= 0.0 && !Input.bSnap)
	{
		return; // Paused
	}
	if (Input.bSnap)
	{
		Director.Reset();
		Lean.Reset();
		GiveWay.Reset();
		Feet.Reset();
	}
	FMurimHeroMotion Motion = Frame.Motion;
	const double LeadDeg = FRotator::NormalizeAxis(Motion.TorsoYawDeg - Motion.FacingYawDeg);
	const double GoalDeg = Motion.FacingYawDeg + Motion.TurnLeftDeg;
	Motion.FacingYawDeg = SteadyFacing(Motion.FacingYawDeg, Input.Dt);
	Motion.TorsoYawDeg = Motion.FacingYawDeg + LeadDeg;
	Input.Score = Director.Step(Clips, Motion, Input.Dt, Frame.bHop, StanceNow(Motion.FacingYawDeg));
	Input.Lean = Lean.Step(Clips, Motion, Input.Score, Input.Dt);
	Input.FacingYawDeg = Motion.FacingYawDeg;
	Input.TorsoLeadDeg = FMath::Clamp(LeadDeg, -GMaxLeadDeg, GMaxLeadDeg);
	Input.TurnLeftDeg =
	    Motion.TurnLeftDeg + FRotator::NormalizeAxis(GoalDeg - Motion.TurnLeftDeg - Motion.FacingYawDeg);
	Input.SpeedCmPerSec = Motion.SpeedCmPerSec;
	Input.BrakeLeftSec = Motion.BrakeLeftSec;
	Input.VelocityCmPerSec = FVector(Motion.VelocityCmPerSec.X, Motion.VelocityCmPerSec.Y, RiseCmPerSec);
	Input.WindCmPerSec2 = Frame.WindCmPerSec2;
	Input.bUseFeet = Poser.GetRig().IsUsable();
	if (!Input.bUseFeet)
	{
		return;
	}
	if (!Input.bSnap)
	{
		const double Rise = FMath::Clamp(RiseCmPerSec / FMath::Max(Motion.SpeedCmPerSec, GSlowCmPerSec), -1.2, 1.2);
		GiveWay.Step(Poser.GetResult().Reach, {LastRootCm, Motion.FacingYawDeg, Rise, Input.Dt}, Floor, Input.Lean);
	}
	Feet.Step(ForFeet(Motion, LeadDeg), Input.Score, Floor);
	Input.Goals[0] = Feet.Goal(0);
	Input.Goals[1] = Feet.Goal(1);
	for (int32 Side = 0; Side < 2; ++Side)
	{
		// A step that no clip has is part of the score as well.
		FMurimHeroFootPlan& Plan = Input.Score.Feet[Side];
		Plan.bPlant &= !Plan.bOwnSteps || Input.Goals[Side].bPlanted;
	}
}
