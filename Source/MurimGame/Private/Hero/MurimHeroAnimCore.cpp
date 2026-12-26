#include "Hero/MurimHeroAnimCore.h"

namespace
{
constexpr double GTeleportSlackCm = 60.0;
constexpr double GLongestStepSec = 0.1;
constexpr double GMaxLeadDeg = 50.0;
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
	LastRootCm = Root;
	Input.bSnap = Frame.bSnap || bTeleported || bFresh;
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
	}
	Feet.Step(Ground, Input.Score, Floor);
	Input.Goals[0] = Feet.Goal(0);
	Input.Goals[1] = Feet.Goal(1);
}
