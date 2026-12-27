#include "MurimHeroCameraModel.h"
#include "Math/UnrealMathUtility.h"
#include "MurimCoreMath.h"

namespace
{
// 1/30, 1/60 and 1/120 s all divide into these steps, so the three give the same path.
constexpr double SubStepsPerSec = 240.0;
constexpr int32 MaxSubSteps = 60;

constexpr double HeroTopCm = 168.0;
constexpr double JerkCmPerSec2 = 4000.0;  // Above anything her legs do. A full sprint in 0.38 s is about 1600
constexpr double MaxVerticalLagCm = 60.0; // Keeps the hero in frame through a long fall
constexpr double BlendSec = 0.10;         // Raising the follow point as a wall closes in
constexpr double StairBlendSec = 0.20;
constexpr double StairRunSec = 0.17; // At a sprint the first treads reach the lens within half a second
constexpr double StairWalkCmPerSec = 200.0;
constexpr double StairRunCmPerSec = 250.0;
constexpr double ShrinkOffsetSec = 0.10;
constexpr double GrowOffsetSec = 0.30;
constexpr double ShrinkOffsetCmPerSec = 400.0;
constexpr double GrowOffsetCmPerSec = 200.0;
constexpr double AsFarCm = 30.0; // Going back to the usual view may cost this much distance
constexpr double BesideCm = 5.0;
constexpr double SameCloseness = 0.001;   // Of the 18 cm that it raises the view
constexpr double CenteredWithinCm = 50.0; // Fully centred this far inside CloseDistanceCm

// More would sink the hero in the picture, by half of it in a run. Less would bring the lens nearer to clear the
// treads.
constexpr double StairRaiseCm = 10.0;
constexpr double StairSlopeSec = 0.20; // Another slope, or the same one seen from another side
constexpr double StairCmPerSec = 250.0;
constexpr double NosingCm = 9.0;              // Above the even line of the flight, on which the feet are carried
constexpr double StairClimbSec = 0.07;        // How soon the follow point has learned a climb on steps
constexpr double StairNearerCmPerSec = 300.0; // How fast the view comes nearer there, and goes back
constexpr double StairLensCmPerSec = 830.0;   // With her own speed, which the lens has too. 15 cm in a frame at 60 fps
constexpr double StairMarginCm = 3.0;         // For worn treads
constexpr double LeastStairCm = 150.0;

// Fast enough for about ReturnSec and slow enough that the lens moves less than 15 cm in a frame at 60 fps.
constexpr double MaxReturnCmPerSec = 700.0;
constexpr double SameReachCm = 0.01;
constexpr double SuddenlyClearCm = 25.0; // A wall that gives way by more than this has ended, so wait again

constexpr double TurnEaseSec = 0.50;
constexpr double TurnGainDegPerSec2 = 90.0;
constexpr double TurnDoneDeg = 0.05;
constexpr double FacingViewerDeg = 120.0; // A hero running at the lens would turn the view for ever

double FiniteOr(double Value, double Fallback)
{
	return MurimCoreMath::IsFiniteDouble(Value) ? Value : Fallback;
}

double LevelLength(double X, double Y)
{
	return FMath::Sqrt(X * X + Y * Y);
}

double FullLength(double X, double Y, double Z)
{
	return FMath::Sqrt(X * X + Y * Y + Z * Z);
}

double Approach(double Current, double Target, double StepSec, double Tau)
{
	return MurimCoreMath::Lerp(Current, Target, MurimCoreMath::RationalDampAlpha(StepSec, Tau));
}
} // namespace

FMurimHeroCameraModel::FMurimHeroCameraModel(const FMurimHeroCameraConfig& InConfig) : Config(InConfig) {}

void FMurimHeroCameraModel::Configure(const FMurimHeroCameraConfig& InConfig)
{
	Config = InConfig;
	SetOptions(Options);
}

void FMurimHeroCameraModel::SetOptions(const FMurimHeroCameraOptions& InOptions)
{
	Options = InOptions;
	Options.FovDeg =
	    MurimCoreMath::Clamp(FiniteOr(InOptions.FovDeg, Config.FovDeg), Config.MinFovDeg, Config.MaxFovDeg);
	Options.DistanceScale =
	    MurimCoreMath::Clamp(FiniteOr(InOptions.DistanceScale, 1.0), Config.MinDistanceScale, Config.MaxDistanceScale);
	Options.Sensitivity = MurimCoreMath::Clamp(FiniteOr(InOptions.Sensitivity, 1.0), 0.01, 10.0);
	Pose.FovDeg = Options.FovDeg;
}

void FMurimHeroCameraModel::Snap(const FMurimVec3& InFeetCm, double YawDeg)
{
	FeetCm = InFeetCm;
	LagCm = FMurimVec3{};
	SteadyVelCmPerSec = FMurimVec2{};
	SteadyClimbCmPerSec = 0.0;
	bPlaced = bSettle = true;
	LastDeltaSec = 0.0;
	Pose = FMurimHeroCameraPose{};
	Pose.YawDeg = MurimCoreMath::WrapAngle360(YawDeg);
	Pose.PitchDeg = Config.Explore.RestPitchDeg;
	SettleAt(FMurimHeroCameraSpace{});
	ProposePose();
}

/** Takes the framing of this place at once, for a hero at rest. */
void FMurimHeroCameraModel::SettleAt(const FMurimHeroCameraSpace& Space)
{
	bSprinting = false;
	DistanceNowCm = DistanceFromCm = DistanceToCm = PendingDistanceCm = WantedDistance(Space);
	DistanceElapsedSec = ShoulderElapsedSec = 1e6;
	PendingSec = SinceLookSec = AutoTurnDegPerSec = 0.0;
	bWentOut = bHoldDistance = false;
	bShoulderLeft = Options.bLeftShoulder;
	ShoulderNow = ShoulderFrom = bShoulderLeft ? -1.0 : 1.0;
	OffsetNowCm = FittingOffset(Space);
	Closeness = Raise = UsualCloseness = KeptCloseness = UsualFreeSec = 0.0;
	NudgeNowCm = NudgeFromCm = NudgeToCm = NudgeWantedCm = NudgeWaitSec = 0.0;
	NudgeElapsedSec = 1e6;
	StairBlend = StairClose = MurimCoreMath::Clamp(Space.StairDescent, 0.0, 1.0);
	StairCm = StairDistance(Space);
	StairTakenCm = StairClose * FMath::Max(0.0, DistanceNowCm - StairCm);
	bHeld = bUsualSeesAsFar = false;
}

const FMurimHeroCameraPose& FMurimHeroCameraModel::Step(double DeltaSeconds, const FMurimHeroCameraInput& Input)
{
	if (!bPlaced)
	{
		Snap(Input.FeetCm, Pose.YawDeg);
	}
	const double Delta = MurimCoreMath::Clamp(FiniteOr(DeltaSeconds, 0.0), 0.0, MaxSubSteps / SubStepsPerSec);
	if (bSettle)
	{
		SettleAt(Input.Space);
		FeetCm = Input.FeetCm;
		Before = Input;
		bSettle = Delta <= 0.0;
	}
	LastDeltaSec = Delta;
	Pose.bAutoTurning = false;
	if (Delta > 0.0)
	{
		const FMurimVec3 Velocity{(Input.FeetCm.X - FeetCm.X) / Delta, (Input.FeetCm.Y - FeetCm.Y) / Delta,
		                          (Input.FeetCm.Z - FeetCm.Z) / Delta};
		// Braking still counts as the sprint's gait, but the player has let go
		bSprinting = Input.Motion.Gait == EMurimHeroGait::Sprint && Input.Motion.Phase != EMurimHeroPhase::Stop;
		MatchVelocity(Delta, Velocity);
		const int32 Count = FMath::Clamp(FMath::CeilToInt32(Delta * SubStepsPerSec - 1e-3), 1, MaxSubSteps);
		for (int32 Index = 0; Index < Count; ++Index)
		{
			SubStep(Delta / Count, Velocity);
			StepRecenter(Delta / Count, Input);
		}
	}
	ApplyLook(Input);
	if (Input.bSwapShoulder)
	{
		Options.bLeftShoulder = !Options.bLeftShoulder;
	}
	FeetCm = Input.FeetCm;
	Before = Input;
	ProposePose();
	return Pose;
}

/** The player's own input reaches the lens in full, on this frame. */
void FMurimHeroCameraModel::ApplyLook(const FMurimHeroCameraInput& Input)
{
	const double XCounts = FiniteOr(Input.MouseDeltaXCounts, 0.0);
	const double YCounts = FiniteOr(Input.MouseDeltaYCounts, 0.0);
	const double DegPerCount = Config.MouseDegPerCount * Options.Sensitivity;
	Pose.YawDeg = MurimCoreMath::WrapAngle360(Pose.YawDeg + XCounts * DegPerCount);
	const double Sign = Options.bInvertLookY ? 1.0 : -1.0;
	Pose.PitchDeg =
	    MurimCoreMath::Clamp(Pose.PitchDeg + Sign * YCounts * DegPerCount, Config.MinPitchDeg, Config.MaxPitchDeg);
}

/** The gait drove this frame. The room is measured where it ended, so until then the last one holds. */
void FMurimHeroCameraModel::SubStep(double StepSec, const FMurimVec3& VelocityCmPerSec)
{
	StepClimb(StepSec, VelocityCmPerSec.Z);
	StepFollow(StepSec, VelocityCmPerSec);
	StepShoulder(StepSec);
	StepNudge(StepSec, FiniteOr(Before.Space.ClutterNudgeCm, 0.0));
	StepStairs(StepSec);
	StepCloseness(StepSec);
	StepSideOffset(StepSec, FittingOffset(Before.Space));
	StepRaise(StepSec);
	StepDistance(StepSec, WantedDistance(Before.Space));
}

/**
 * Splits off what the hero's own legs can explain. The follow point matches that part exactly, so she never trails or
 * swings through a start, a stop or a turn. Only a jerk, such as a body pushed out of a corner, is left to smooth.
 */
void FMurimHeroCameraModel::MatchVelocity(double DeltaSec, const FMurimVec3& VelocityCmPerSec)
{
	const double GapX = VelocityCmPerSec.X - SteadyVelCmPerSec.X;
	const double GapY = VelocityCmPerSec.Y - SteadyVelCmPerSec.Y;
	const double Gap = LevelLength(GapX, GapY);
	const double Share = Gap > 0.0 ? FMath::Min(1.0, JerkCmPerSec2 * DeltaSec / Gap) : 0.0;
	SteadyVelCmPerSec.X += GapX * Share;
	SteadyVelCmPerSec.Y += GapY * Share;
	const double Speed = LevelLength(VelocityCmPerSec.X, VelocityCmPerSec.Y);
	const double Steady = LevelLength(SteadyVelCmPerSec.X, SteadyVelCmPerSec.Y);
	if (Steady > Speed)
	{
		SteadyVelCmPerSec.X *= Speed / Steady;
		SteadyVelCmPerSec.Y *= Speed / Steady;
	}
}

/**
 * On her feet she can climb or descend for a whole flight. A plain lag would trail behind that all the way and sink her
 * in the picture, so the follow point learns the steady part. It never outruns her: where the flight ends, so does
 * this. A jump and its landing stay smoothed.
 */
void FMurimHeroCameraModel::StepClimb(double StepSec, double VerticalCmPerSec)
{
	const double Climb = Before.Motion.bGrounded ? VerticalCmPerSec : 0.0;
	const double Tau = Before.Motion.bStairs ? StairClimbSec : Config.FollowVerticalLagSec;
	const double Learned = Approach(SteadyClimbCmPerSec, Climb, StepSec, Tau);
	SteadyClimbCmPerSec = MurimCoreMath::Clamp(Learned, FMath::Min(Climb, 0.0), FMath::Max(Climb, 0.0));
}

void FMurimHeroCameraModel::StepStairs(double StepSec)
{
	const double Descent = MurimCoreMath::Clamp(Before.Space.StairDescent, 0.0, 1.0);
	const double Allowed = StairDistance(Before.Space);
	const double Next = Approach(StairCm, Allowed, StepSec, StairSlopeSec);
	StairCm = StairClose < 0.01 ? Allowed : MurimCoreMath::MoveTowards(StairCm, Next, StairCmPerSec * StepSec);
	const double Speed = LevelLength(SteadyVelCmPerSec.X, SteadyVelCmPerSec.Y);
	const double Run =
	    MurimCoreMath::Clamp((Speed - StairWalkCmPerSec) / (StairRunCmPerSec - StairWalkCmPerSec), 0.0, 1.0);
	const double Tau = MurimCoreMath::Lerp(StairBlendSec, StairRunSec, Run);
	StairBlend = Approach(StairBlend, Descent, StepSec, Tau);
	StairClose = Approach(StairClose, StairBlend, StepSec, Tau);
	const double Wanted = StairClose * FMath::Max(0.0, DistanceNowCm - StairCm);
	const bool bNearer = Wanted > StairTakenCm;
	const double Rate = bNearer ? FMath::Min(StairNearerCmPerSec, StairLensCmPerSec - Speed) : StairNearerCmPerSec;
	StairTakenCm = MurimCoreMath::MoveTowards(StairTakenCm, Wanted, FMath::Max(0.0, Rate) * StepSec);
}

/** As far back as the probe clears the nosings of the flight behind her. A view from above has more room there. */
double FMurimHeroCameraModel::StairDistance(const FMurimHeroCameraSpace& Space) const
{
	const double Tan = FiniteOr(Space.StairTan, 0.6);
	const double ProbeCm = Config.ProbeRadiusCm * FMath::Sqrt(1.0 + Tan * Tan);
	const double Above = Config.Explore.FollowHeightCm + StairRaiseCm - NosingCm - StairMarginCm - ProbeCm -
	                     FiniteOr(Space.StairLiftCm, 0.0);
	// The boom rises with the tilt and the treads with their slope. What is between them has to last until the lens
	const double Closing = Tan * MurimCoreMath::LutCosDeg(Pose.PitchDeg) + MurimCoreMath::LutSinDeg(Pose.PitchDeg);
	const double Boom = Above / FMath::Max(0.05, Closing);
	return MurimCoreMath::Clamp(Boom * MurimCoreMath::LutCosDeg(Config.Explore.RestPitchDeg), LeastStairCm,
	                            Config.MaxDistanceCm);
}

void FMurimHeroCameraModel::StepFollow(double StepSec, const FMurimVec3& VelocityCmPerSec)
{
	const double Lateral = 1.0 - MurimCoreMath::RationalDampAlpha(StepSec, Config.FollowLateralLagSec);
	LagCm.X = (LagCm.X - (VelocityCmPerSec.X - SteadyVelCmPerSec.X) * StepSec) * Lateral;
	LagCm.Y = (LagCm.Y - (VelocityCmPerSec.Y - SteadyVelCmPerSec.Y) * StepSec) * Lateral;
	const double Trail = LevelLength(LagCm.X, LagCm.Y);
	if (Trail > Config.MaxTrailCm)
	{
		LagCm.X *= Config.MaxTrailCm / Trail;
		LagCm.Y *= Config.MaxTrailCm / Trail;
	}
	const double Vertical = 1.0 - MurimCoreMath::RationalDampAlpha(StepSec, Config.FollowVerticalLagSec);
	LagCm.Z = MurimCoreMath::Clamp((LagCm.Z - (VelocityCmPerSec.Z - SteadyClimbCmPerSec) * StepSec) * Vertical,
	                               -MaxVerticalLagCm, MaxVerticalLagCm);
}

/** The only automatic turn. Off by default. Any look input ends it on that frame, and it never touches the tilt. */
void FMurimHeroCameraModel::StepRecenter(double StepSec, const FMurimHeroCameraInput& Input)
{
	const bool bLooking = Input.MouseDeltaXCounts != 0.0 || Input.MouseDeltaYCounts != 0.0;
	SinceLookSec = bLooking ? 0.0 : SinceLookSec + StepSec;
	const double Delta = MurimCoreMath::ShortestAngleDeltaDeg(Pose.YawDeg, Before.Motion.FacingYawDeg);
	const bool bFacingViewer = Before.Motion.SpeedCmPerSec > 1.0 && FMath::Abs(Delta) > FacingViewerDeg;
	if (!Options.bRecenter || SinceLookSec <= Config.RecenterWaitSec || bFacingViewer ||
	    FMath::Abs(Delta) < TurnDoneDeg)
	{
		AutoTurnDegPerSec = 0.0;
		return;
	}
	const double Wanted =
	    MurimCoreMath::Clamp(Delta / TurnEaseSec, -Config.RecenterDegPerSec, Config.RecenterDegPerSec);
	AutoTurnDegPerSec = MurimCoreMath::MoveTowards(AutoTurnDegPerSec, Wanted, TurnGainDegPerSec2 * StepSec);
	Pose.YawDeg = MurimCoreMath::WrapAngle360(Pose.YawDeg + AutoTurnDegPerSec * StepSec);
	Pose.bAutoTurning = true;
}

void FMurimHeroCameraModel::StepShoulder(double StepSec)
{
	if (bShoulderLeft != Options.bLeftShoulder)
	{
		bShoulderLeft = Options.bLeftShoulder;
		ShoulderFrom = ShoulderNow;
		ShoulderElapsedSec = 0.0;
	}
	ShoulderElapsedSec += StepSec;
	ShoulderNow = MurimCoreMath::Lerp(ShoulderFrom, bShoulderLeft ? -1.0 : 1.0,
	                                  MurimCoreMath::Smootherstep01(ShoulderElapsedSec / Config.ShoulderSwapSec));
}

/**
 * Close up, the view is raised and centred. That alone may free the way, over a counter or past a shelf. Taking it back
 * for that would block the way again, for ever. So only the usual view decides. The view stays raised until the usual
 * one sees about as far for the usual wait, and then goes back to it.
 */
void FMurimHeroCameraModel::StepCloseness(double StepSec)
{
	const bool bCloser = UsualCloseness >= Closeness;
	UsualFreeSec = bCloser || !bUsualSeesAsFar ? 0.0 : UsualFreeSec + StepSec;
	if (!bCloser && UsualFreeSec < Config.ClearWaitSec)
	{
		return;
	}
	// On the way back out the lens is still near her. The view stays raised until it has left, but never rises for it
	const double Target = bCloser ? UsualCloseness : FMath::Max(UsualCloseness, FMath::Min(Closeness, KeptCloseness));
	Closeness = Approach(Closeness, Target, StepSec, BlendSec);
	Closeness = FMath::Abs(Closeness - Target) < SameCloseness ? Target : Closeness;
}

/** Up together with the centring. Down only once the view is back at its offset, or it would sink into what it passed.
 */
void FMurimHeroCameraModel::StepRaise(double StepSec)
{
	const bool bBeside = OffsetNowCm > FittingOffset(Before.Space) * (1.0 - Closeness) - BesideCm;
	if (Closeness >= Raise || bBeside)
	{
		Raise = Approach(Raise, Closeness, StepSec, BlendSec);
		Raise = Closeness >= Raise || Raise - Closeness < SameCloseness ? Closeness : Raise;
	}
}

/** Notes how close the usual view would have to come here, whatever the view that is shown has found. */
void FMurimHeroCameraModel::JudgeUsualView(double SweptCm, double UsualClearCm)
{
	const auto Distance = [&](double ClearCm, double WholeCm)
	{ return Pose.WantedDistanceCm * FMath::Min(1.0, ClearCm / FMath::Max(WholeCm, SameReachCm)); };
	const double Shown = Distance(SweptCm, FullReachCm);
	const double Usual = UsualClearCm >= 0.0 ? Distance(UsualClearCm, UsualReachCm) : Shown;
	UsualCloseness = ClosenessAt(Usual);
	bUsualSeesAsFar = Usual > Shown - AsFarCm;
	const bool bComingOut = ReachCm < FMath::Min(SweptCm, FullReachCm) - SameReachCm;
	KeptCloseness = bComingOut ? ClosenessAt(Pose.DistanceCm - Pose.NudgeCm) : 0.0;
}

/** Slides toward the hero as the space beside them runs out, and to the middle when a wall is close behind. */
void FMurimHeroCameraModel::StepSideOffset(double StepSec, double FittingCm)
{
	const double Target = FittingCm * (1.0 - Closeness);
	const bool bShrink = Target < OffsetNowCm;
	const double Next = Approach(OffsetNowCm, Target, StepSec, bShrink ? ShrinkOffsetSec : GrowOffsetSec);
	OffsetNowCm =
	    MurimCoreMath::MoveTowards(OffsetNowCm, Next, (bShrink ? ShrinkOffsetCmPerSec : GrowOffsetCmPerSec) * StepSec);
}

/**
 * One eased move at a time. A move that is asked to turn round stops where it is and has to be asked for the whole wait
 * before it goes back. So does coming in again after going out, or every stop would pump the view.
 */
void FMurimHeroCameraModel::StepDistance(double StepSec, double TargetCm)
{
	PendingSec = TargetCm == PendingDistanceCm ? PendingSec + StepSec : 0.0;
	PendingDistanceCm = TargetCm;
	if (TargetCm != DistanceToCm || bHoldDistance)
	{
		const bool bOut = TargetCm > DistanceNowCm;
		const bool bMoving = bHoldDistance || DistanceElapsedSec < Config.DistanceChangeSec;
		const bool bReverse = bOut != bWentOut && (bMoving || !bOut);
		bHoldDistance = bReverse && PendingSec < Config.DistanceReverseWaitSec && bMoving;
		if (!bReverse || PendingSec >= Config.DistanceReverseWaitSec)
		{
			bWentOut = bOut;
			DistanceFromCm = DistanceNowCm;
			DistanceToCm = TargetCm;
			DistanceElapsedSec = 0.0;
		}
	}
	if (!bHoldDistance)
	{
		DistanceElapsedSec += StepSec;
		DistanceNowCm = MurimCoreMath::Lerp(
		    DistanceFromCm, DistanceToCm, MurimCoreMath::Smootherstep01(DistanceElapsedSec / Config.DistanceChangeSec));
	}
}

/** Leaves clutter as gently as the view returns from a wall: a wait, then an ease. A lens on the move never gets here.
 */
void FMurimHeroCameraModel::StepNudge(double StepSec, double TargetCm)
{
	const double Target = MurimCoreMath::Clamp(TargetCm, -MostNudgeCm, MostNudgeCm);
	NudgeWaitSec = Target == NudgeWantedCm ? NudgeWaitSec + StepSec : 0.0;
	NudgeWantedCm = Target;
	if (Target != NudgeToCm && NudgeWaitSec >= Config.ClearWaitSec)
	{
		NudgeFromCm = NudgeNowCm;
		NudgeToCm = Target;
		NudgeElapsedSec = 0.0;
	}
	NudgeElapsedSec += StepSec;
	NudgeNowCm =
	    MurimCoreMath::Lerp(NudgeFromCm, NudgeToCm, MurimCoreMath::Smoothstep01(NudgeElapsedSec / Config.ReturnSec));
}

/**
 * Keeps the move where the sweep has just been. Toward the hero the way is known to be clear, and it ends at 150 cm or
 * where a wall already holds the lens nearer. Away from her it ends at the first wall, at once, and has to ease out
 * again.
 */
void FMurimHeroCameraModel::LimitNudge(double ClearCm)
{
	const double Outward = FMath::Max(0.0, FMath::Min(ClearCm, MostReachCm) - ReachCm);
	if (NudgeNowCm > Outward)
	{
		NudgeNowCm = NudgeFromCm = Outward;
		NudgeElapsedSec = 0.0;
	}
	const double Distance = FullReachCm > SameReachCm ? Pose.WantedDistanceCm * ReachCm / FullReachCm : 0.0;
	const double Inward = FMath::Max(0.0, Distance - Config.CloseDistanceCm);
	Pose.NudgeCm = FMath::Max(NudgeNowCm, -Inward);
}

const FMurimHeroCameraFraming& FMurimHeroCameraModel::ChooseFraming(const FMurimHeroCameraSpace& Space) const
{
	if (Space.bIndoors)
	{
		return Config.Room;
	}
	return bSprinting ? Config.Sprint : Config.Explore;
}

double FMurimHeroCameraModel::WantedDistance(const FMurimHeroCameraSpace& Space) const
{
	return ChooseFraming(Space).DistanceCm * Options.DistanceScale;
}

double FMurimHeroCameraModel::ClosenessAt(double DistanceCm) const
{
	return MurimCoreMath::Smoothstep01((Config.CloseDistanceCm - DistanceCm) / CenteredWithinCm);
}

/** Judged by the gap from the lens to the nearest point of the hero's upright axis, wherever the view looks from. */
double FMurimHeroCameraModel::OpacityAt(const FMurimVec3& LensCm) const
{
	const double Height = LensCm.Z - FeetCm.Z;
	const double Gap =
	    FullLength(LensCm.X - FeetCm.X, LensCm.Y - FeetCm.Y, Height - MurimCoreMath::Clamp(Height, 0.0, HeroTopCm));
	return MurimCoreMath::Smoothstep01((Gap - Config.FadeEndCm) /
	                                   FMath::Max(1.0, Config.FadeStartCm - Config.FadeEndCm));
}

/** Places the wanted lens on its orbit and shows it as if nothing were in the way. */
void FMurimHeroCameraModel::ProposePose()
{
	const double Raised = MurimCoreMath::Lerp(Config.Explore.FollowHeightCm, Config.CloseFollowHeightCm, Raise);
	const double Height = FMath::Max(Raised, Config.Explore.FollowHeightCm + StairRaiseCm * StairBlend);
	Pose.FollowPointCm = FMurimVec3{FeetCm.X + LagCm.X, FeetCm.Y + LagCm.Y, FeetCm.Z + LagCm.Z + Height};
	Pose.FovDeg = Options.FovDeg;

	MostReachCm = Config.MaxDistanceCm - LevelLength(LagCm.X, LagCm.Y);
	const FMurimVec3 ToUsual = LensFrom(FittingOffset(Before.Space) * ShoulderNow);
	const double UsualHeight = Config.Explore.FollowHeightCm + StairRaiseCm * StairBlend;
	Pose.UsualFollowCm = Pose.FollowPointCm;
	Pose.UsualFollowCm.Z += UsualHeight - Height;
	Pose.UsualLensCm = FMurimVec3{Pose.UsualFollowCm.X + ToUsual.X, Pose.UsualFollowCm.Y + ToUsual.Y,
	                              Pose.UsualFollowCm.Z + ToUsual.Z};
	UsualReachCm = FullLength(ToUsual.X, ToUsual.Y, ToUsual.Z);

	const double Side = OffsetNowCm * ShoulderNow;
	Pose.WantedDistanceCm = BoomFor(Side) * MurimCoreMath::LutCosDeg(Config.Explore.RestPitchDeg);
	ToWantedLensCm = LensFrom(Side);
	FullReachCm = FullLength(ToWantedLensCm.X, ToWantedLensCm.Y, ToWantedLensCm.Z);
	Pose.NudgeCm = 0.0;
	ResolvePose(1.0);
}

/** The whole way from lens to hero stays inside the limit, trailing and offset included. */
double FMurimHeroCameraModel::BoomFor(double SideCm) const
{
	const double Limit = FMath::Sqrt(FMath::Max(0.0, MostReachCm * MostReachCm - SideCm * SideCm));
	return FMath::Min((DistanceNowCm - StairTakenCm) / MurimCoreMath::LutCosDeg(Config.Explore.RestPitchDeg), Limit);
}

/** From the follow point to the lens at this signed offset, as if nothing were in the way. */
FMurimVec3 FMurimHeroCameraModel::LensFrom(double SideCm) const
{
	const double CosYaw = MurimCoreMath::LutCosDeg(Pose.YawDeg);
	const double SinYaw = MurimCoreMath::LutSinDeg(Pose.YawDeg);
	const double Level = BoomFor(SideCm) * MurimCoreMath::LutCosDeg(Pose.PitchDeg);
	const double Drop = BoomFor(SideCm) * MurimCoreMath::LutSinDeg(Pose.PitchDeg);
	return FMurimVec3{-SinYaw * SideCm - CosYaw * Level, CosYaw * SideCm - SinYaw * Level, -Drop};
}

/** As much of the framing's offset as the space beside the hero has room for. */
double FMurimHeroCameraModel::FittingOffset(const FMurimHeroCameraSpace& Space) const
{
	const double Fits = FiniteOr(Space.SideRoomCm, 1000.0) - Config.ProbeRadiusCm;
	return MurimCoreMath::Clamp(Fits, 0.0, ChooseFraming(Space).SideOffsetCm);
}

const FMurimHeroCameraPose& FMurimHeroCameraModel::CommitResolved(double ClearDistanceCm, double UsualClearCm)
{
	const double Swept = FMath::Max(0.0, FiniteOr(ClearDistanceCm, 0.0));
	const double Clear = FMath::Min(Swept, FullReachCm);
	const bool bFree = Clear >= FullReachCm - SameReachCm;
	if (bFree && (!bHeld || ReachCm >= FullReachCm - SameReachCm))
	{
		// Also when the view has come nearer by itself since, or it would wait for a wall that is long gone
		bHeld = false;
		ReachCm = FullReachCm;
	}
	else if (!bHeld || Clear <= ReachCm)
	{
		bHeld = true;
		ReachCm = ReachFromCm = Clear;
		SinceClearSec = -1.0;
	}
	else
	{
		EaseReachOut(Clear);
		bHeld = !(bFree && ReachCm >= FullReachCm - SameReachCm);
	}
	LimitNudge(Swept);
	ResolvePose(FullReachCm > SameReachCm ? MurimCoreMath::Clamp(ReachCm / FullReachCm, 0.0, 1.0) : 1.0);
	JudgeUsualView(Swept, FiniteOr(UsualClearCm, -1.0));
	return Pose;
}

/** Waits, then eases out to what is clear now. Afterwards it follows a wall that keeps giving way. */
void FMurimHeroCameraModel::EaseReachOut(double ClearCm)
{
	SinceClearSec = SinceClearSec < 0.0 ? 0.0 : SinceClearSec + LastDeltaSec;
	const double Elapsed = SinceClearSec - Config.ClearWaitSec;
	const double Seconds = FMath::Max(Config.ReturnSec, 1.5 * (ClearCm - ReachFromCm) / MaxReturnCmPerSec);
	if (Elapsed > Seconds && ClearCm - ReachCm > SuddenlyClearCm)
	{
		ReachFromCm = ReachCm;
		SinceClearSec = 0.0;
	}
	else if (Elapsed > 0.0)
	{
		const double Eased = MurimCoreMath::Lerp(ReachFromCm, ClearCm, MurimCoreMath::Smoothstep01(Elapsed / Seconds));
		ReachCm = MurimCoreMath::Clamp(Eased, ReachCm, ReachCm + MaxReturnCmPerSec * LastDeltaSec);
	}
}

/** Shows the lens this far along the way from the follow point to its wanted place, and moves it out of clutter there.
 */
void FMurimHeroCameraModel::ResolvePose(double Used)
{
	const FMurimVec3& Follow = Pose.FollowPointCm;
	const auto Along = [&](double Share)
	{
		return FMurimVec3{Follow.X + ToWantedLensCm.X * Share, Follow.Y + ToWantedLensCm.Y * Share,
		                  Follow.Z + ToWantedLensCm.Z * Share};
	};
	const double Shown = FullReachCm > SameReachCm ? Used + Pose.NudgeCm / FullReachCm : Used;
	Pose.WallLensCm = Along(Used);
	Pose.LensCm = Along(Shown);
	Pose.DistanceCm = Pose.WantedDistanceCm * Shown;
	Pose.SideOffsetCm = OffsetNowCm * ShoulderNow * Shown;
	Pose.PivotCm = FMurimVec3{Follow.X - MurimCoreMath::LutSinDeg(Pose.YawDeg) * Pose.SideOffsetCm,
	                          Follow.Y + MurimCoreMath::LutCosDeg(Pose.YawDeg) * Pose.SideOffsetCm, Follow.Z};
	Pose.HeroOpacity = OpacityAt(Pose.LensCm);
	Pose.bPulledIn = Used < 1.0;
}
