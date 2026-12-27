#include "Hero/MurimHeroAnimCore.h"

namespace
{
constexpr double GTeleportSlackCm = 60.0;
constexpr double GLongestStepSec = 0.1;
constexpr double GMaxLeadDeg = 50.0;
constexpr double GReportFloorCm = 40.0;
constexpr double GRiseHalfLifeSec = 0.06;
constexpr double GFastestTurnDegPerSec = 1300.0; // Nothing in the movement model turns her faster on purpose
} // namespace

void FMurimHeroAnimCore::Prepare(const FMurimHeroRig& InRig, FMurimHeroClipSet::FSampler Sampler)
{
	Director.Reset();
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

void FMurimHeroAnimCore::Update(const FMurimHeroFrame& Frame, const IMurimHeroFloor& Floor)
{
	FMurimHeroMotion Motion = Frame.Motion;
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
	if (Input.Dt <= 0.0 && !Input.bSnap)
	{
		return; // Paused
	}
	if (Input.bSnap)
	{
		Director.Reset();
		Feet.Reset();
	}
	const double LeadDeg = FRotator::NormalizeAxis(Motion.TorsoYawDeg - Motion.FacingYawDeg);
	Motion.FacingYawDeg = SteadyFacing(Motion.FacingYawDeg, Input.Dt);
	Motion.TorsoYawDeg = Motion.FacingYawDeg + LeadDeg;
	Input.Score = Director.Step(Clips, Motion, Input.Dt, Frame.bHop);
	Input.FacingYawDeg = Motion.FacingYawDeg;
	Input.TorsoLeadDeg = FMath::Clamp(LeadDeg, -GMaxLeadDeg, GMaxLeadDeg);
	Input.SpeedCmPerSec = Motion.SpeedCmPerSec;
	Input.VelocityCmPerSec = FVector(Motion.VelocityCmPerSec.X, Motion.VelocityCmPerSec.Y, RiseCmPerSec);
	Input.WindCmPerSec2 = Frame.WindCmPerSec2;
	Input.bUseFeet = Poser.GetRig().IsUsable();
	if (!Input.bUseFeet)
	{
		return;
	}
	FMurimHeroFeetInput Ground;
	Ground.Dt = Input.Dt;
	Ground.RootCm = Root;
	Ground.FacingYawDeg = Motion.FacingYawDeg;
	Ground.VelocityCmPerSec = FVector2D(Motion.VelocityCmPerSec.X, Motion.VelocityCmPerSec.Y);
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
	Feet.Step(Ground, Input.Score, Floor);
	Input.Goals[0] = Feet.Goal(0);
	Input.Goals[1] = Feet.Goal(1);
}
