#include "MurimResidentGazeModel.h"
#include "MurimCoreMath.h"

namespace
{
constexpr double MomentsPerSec = 120.0; // 1/30, 1/60 and 1/120 s all share these moments
constexpr double LongestStepSec = 0.25;

constexpr double BlinkGapLeastSec = 3.3; // Average of one person: 11.5 to 18 blinks a minute
constexpr double BlinkGapMostSec = 5.2;
constexpr double BlinkGapSpread = 0.55;
constexpr double ShutSec = 0.05; // More than one frame at 30 fps
constexpr double PastShut = 0.12;
constexpr double PressesFrom = 0.7;

constexpr double JumpBaseSec = 0.021; // A glance lasts this long and 2.6 ms for each degree
constexpr double JumpSecPerDeg = 0.0026;
constexpr double JumpFromDeg = 2.5; // Smaller errors are followed smoothly
// Once on her, the eyes stay on her. A sprint past at 1.5 m is 225 degrees a second, at 1 m it is 340.
constexpr double FollowDegPerSec = 400.0;
constexpr double NewPlaceDegPerSec = 900.0; // Nobody moves like this. She has been put somewhere else
constexpr double NewLookDeg = 4.0; // A jump this large makes the head wait before it comes along
constexpr double HeadWaitLeastSec = 0.10;
constexpr double HeadWaitMostSec = 0.20;

constexpr double EyesAloneDeg = 5.0; // The head does not stir for less
constexpr double EasyShare = 0.70;   // Of the eyes' range. Beyond that the head has to help
constexpr double ReachShare = 0.92; // Of the eyes' range once the head has settled
constexpr double KeepShare = 0.98;

constexpr double WorkFocusCm = 110.0;
constexpr double StreetFocusCm = 400.0;
constexpr double WorkPitchDeg = -12.0; // A head bent further than this looks at its hands
constexpr double EyeAsideCm = 3.2;

FMurimVec3 Minus(const FMurimVec3& A, const FMurimVec3& B)
{
	return FMurimVec3{A.X - B.X, A.Y - B.Y, A.Z - B.Z};
}

double Dot(const FMurimVec3& A, const FMurimVec3& B)
{
	return A.X * B.X + A.Y * B.Y + A.Z * B.Z;
}

FMurimVec3 HeadPoint(const FMurimResidentHeadFrame& Head, double Ahead, double Right, double Up)
{
	return FMurimVec3{Head.Forward.X * Ahead + Head.Right.X * Right + Head.Up.X * Up,
	                  Head.Forward.Y * Ahead + Head.Right.Y * Right + Head.Up.Y * Up,
	                  Head.Forward.Z * Ahead + Head.Right.Z * Right + Head.Up.Z * Up};
}

FMurimVec3 LookVector(double YawDeg, double PitchDeg)
{
	const double Level = MurimCoreMath::LutCosDeg(PitchDeg);
	return FMurimVec3{Level * MurimCoreMath::LutCosDeg(YawDeg), Level * MurimCoreMath::LutSinDeg(YawDeg),
	                  MurimCoreMath::LutSinDeg(PitchDeg)};
}

FMurimResidentEyeAngles AnglesTo(const FMurimResidentHeadFrame& Head, const FMurimVec3& FromCm, const FMurimVec3& ToCm)
{
	const FMurimVec3 Way = Minus(ToCm, FromCm);
	const double Ahead = Dot(Way, Head.Forward);
	const double Right = Dot(Way, Head.Right);
	return FMurimResidentEyeAngles{MurimCoreMath::Atan2Deg(Right, Ahead),
	                               MurimCoreMath::Atan2Deg(Dot(Way, Head.Up), FMath::Sqrt(Ahead * Ahead + Right * Right))};
}

FMurimVec3 MiddleOf(const FMurimResidentHeadFrame& Head)
{
	const FMurimVec3& L = Head.LeftEyeCm;
	const FMurimVec3& R = Head.RightEyeCm;
	return FMurimVec3{0.5 * (L.X + R.X), 0.5 * (L.Y + R.Y), 0.5 * (L.Z + R.Z)};
}

/** The target on its way from one frame to the next, so that a long frame shows her the same path as short ones. */
FMurimResidentGazeInput PartWay(const FMurimResidentGazeInput& From, const FMurimResidentGazeInput& To, double Share)
{
	FMurimResidentGazeInput Out = To;
	Out.TargetYawDeg =
	    From.TargetYawDeg + Share * MurimCoreMath::ShortestAngleDeltaDeg(From.TargetYawDeg, To.TargetYawDeg);
	Out.TargetPitchDeg = MurimCoreMath::Lerp(From.TargetPitchDeg, To.TargetPitchDeg, Share);
	Out.TargetCm = MurimCoreMath::Lerp(From.TargetCm, To.TargetCm, Share);
	return Out;
}

/** 1 at the edge of an oval range, less inside. */
double ShareOfRange(double YawDeg, double PitchDeg, double MostYawDeg, const FMurimResidentLookLimits& Limits)
{
	const double Across = YawDeg / FMath::Max(MostYawDeg, 1.0);
	const double Along = PitchDeg / FMath::Max(PitchDeg > 0.0 ? Limits.UpDeg : Limits.DownDeg, 1.0);
	return FMath::Sqrt(Across * Across + Along * Along);
}

double HalfTan(double Deg)
{
	return MurimCoreMath::LutSinDeg(Deg) / (1.0 + MurimCoreMath::LutCosDeg(Deg));
}

double AwayDeg(double Yaw, double Pitch)
{
	return FMath::Sqrt(Yaw * Yaw + Pitch * Pitch);
}
} // namespace

// --- Geometry ------------------------------------------------------------------------------------------------------

double MurimResidentEyes::ShareOfReach(const FMurimResidentHeadFrame& Head, const FMurimResidentLookLimits& Limits,
                                       const FMurimVec3& PlaceCm)
{
	const FMurimVec3 Middle = MiddleOf(Head);
	const FMurimVec3 Way = Minus(PlaceCm, Middle);
	const double Focus = FMath::Max(NearestFocusCm, FMath::Sqrt(Dot(Way, Way)));
	const FMurimResidentEyeAngles Look = AnglesTo(Head, Middle, PlaceCm);
	// Looking aside, one eye turns in by a little more and the other out by a little less.
	const FMurimVec3 Apart = Minus(Head.RightEyeCm, Head.LeftEyeCm);
	const double Lean = MurimCoreMath::Atan2Deg(0.5 * FMath::Sqrt(Dot(Apart, Apart)), Focus);
	const double Most = FMath::Max(1.0, FMath::Min(Limits.OutDeg, Limits.InDeg - Lean));
	return ShareOfRange(Look.YawDeg, Look.PitchDeg, Most, Limits);
}

FMurimResidentEyePair MurimResidentEyes::Aim(const FMurimResidentHeadFrame& Head,
                                             const FMurimResidentLookLimits& Limits, const FMurimVec3& PlaceCm)
{
	const FMurimVec3 Middle = MiddleOf(Head);
	const FMurimVec3 Way = Minus(PlaceCm, Middle);
	const double Focus = FMath::Max(NearestFocusCm, FMath::Sqrt(Dot(Way, Way)));
	FMurimResidentEyeAngles Look = AnglesTo(Head, Middle, PlaceCm);
	const double Share = ShareOfReach(Head, Limits, PlaceCm);
	if (Share > 1.0)
	{
		Look.YawDeg /= Share;
		Look.PitchDeg /= Share;
	}
	const FMurimVec3 To = LookVector(Look.YawDeg, Look.PitchDeg);
	const FMurimVec3 Ahead = HeadPoint(Head, To.X * Focus, To.Y * Focus, To.Z * Focus);
	const FMurimVec3 Meet{Middle.X + Ahead.X, Middle.Y + Ahead.Y, Middle.Z + Ahead.Z};

	FMurimResidentEyePair Out{AnglesTo(Head, Head.LeftEyeCm, Meet), AnglesTo(Head, Head.RightEyeCm, Meet)};
	Out.Left.YawDeg = MurimCoreMath::Clamp(Out.Left.YawDeg, -Limits.OutDeg, Limits.InDeg);
	Out.Right.YawDeg = MurimCoreMath::Clamp(Out.Right.YawDeg, -Limits.InDeg, Limits.OutDeg);
	Out.Left.PitchDeg = MurimCoreMath::Clamp(Out.Left.PitchDeg, -Limits.DownDeg, Limits.UpDeg);
	Out.Right.PitchDeg = MurimCoreMath::Clamp(Out.Right.PitchDeg, -Limits.DownDeg, Limits.UpDeg);
	return Out;
}

FMurimResidentLookWeights MurimResidentEyes::WeightsFor(const FMurimResidentEyeAngles& Angles, bool bLeft,
                                                        const FMurimResidentLookLimits& Limits)
{
	const double CosYaw = FMath::Max(MurimCoreMath::LutCosDeg(Angles.YawDeg), 0.1);
	const double CosPitch = FMath::Max(MurimCoreMath::LutCosDeg(Angles.PitchDeg), 0.1);
	const double Aside = MurimCoreMath::LutSinDeg(Angles.YawDeg) / CosYaw;
	const double Rise = MurimCoreMath::LutSinDeg(Angles.PitchDeg) / (CosPitch * CosYaw);
	const bool bOut = (Aside < 0.0) == bLeft;
	const double AsideFull = bOut ? Limits.OutDeg : Limits.InDeg;
	const double RiseFull = Rise > 0.0 ? Limits.UpDeg : Limits.DownDeg;
	// A shape carries the iris from (1, 0) towards (cos a, sin a). Both together leave it at 1 - w (1 - cos a) - ...
	// ahead, and the ratios to that length are the tangents wanted.
	const double Ahead = 1.0 / (1.0 + FMath::Abs(Aside) * HalfTan(AsideFull) + FMath::Abs(Rise) * HalfTan(RiseFull));
	const double AsideWeight = FMath::Abs(Aside) * Ahead / FMath::Max(MurimCoreMath::LutSinDeg(AsideFull), 0.01);
	const double RiseWeight = FMath::Abs(Rise) * Ahead / FMath::Max(MurimCoreMath::LutSinDeg(RiseFull), 0.01);
	FMurimResidentLookWeights Out;
	(bOut ? Out.Out : Out.In) = MurimCoreMath::Clamp(AsideWeight, 0.0, 1.0);
	(Rise > 0.0 ? Out.Up : Out.Down) = MurimCoreMath::Clamp(RiseWeight, 0.0, 1.0);
	return Out;
}

double MurimResidentEyes::LidWeight(double Blink)
{
	const double Shut = MurimCoreMath::Clamp(Blink, 0.0, 1.0);
	return Shut + PastShut * MurimCoreMath::Smoothstep01((Shut - PressesFrom) / (1.0 - PressesFrom));
}

FMurimResidentEyeAngles MurimResidentEyes::AnglesOf(const FMurimResidentLookWeights& Weights, bool bLeft,
                                                    const FMurimResidentLookLimits& Limits)
{
	double Ahead = 1.0;
	const auto Push = [&Ahead](double Weight, double FullDeg)
	{
		Ahead -= Weight * (1.0 - MurimCoreMath::LutCosDeg(FullDeg));
		return Weight * MurimCoreMath::LutSinDeg(FullDeg);
	};
	const double Outward = Push(Weights.Out, Limits.OutDeg) - Push(Weights.In, Limits.InDeg);
	const double Up = Push(Weights.Up, Limits.UpDeg) - Push(Weights.Down, Limits.DownDeg);
	const double Right = bLeft ? -Outward : Outward;
	return FMurimResidentEyeAngles{MurimCoreMath::Atan2Deg(Right, Ahead),
	                               MurimCoreMath::Atan2Deg(Up, FMath::Sqrt(Ahead * Ahead + Right * Right))};
}

// --- One person ----------------------------------------------------------------------------------------------------

FMurimResidentGazeModel::FMurimResidentGazeModel(uint64 Seed, const FMurimResidentLookLimits& InLimits)
{
	Reset(Seed, InLimits);
}

double FMurimResidentGazeModel::Between(FMurimRng& Rng, double Least, double Most) const
{
	return Least + (Most - Least) * Rng.NextDouble01();
}

void FMurimResidentGazeModel::Reset(uint64 Seed, const FMurimResidentLookLimits& InLimits)
{
	Limits = InLimits;
	BlinkRng.Reset(Seed * 0x9E3779B97F4A7C15ULL + 0x51ULL);
	GlanceRng.Reset(Seed * 0xD1B54A32D192ED03ULL + 0xA7ULL);
	Pose = FMurimResidentGazePose{};
	BlinkEverySec = Between(BlinkRng, BlinkGapLeastSec, BlinkGapMostSec);
	HeadShare = Between(GlanceRng, 0.68, 0.88);
	HeadPerSec = Between(GlanceRng, 6.0, 8.0);
	ToBlinkSec = Between(BlinkRng, 0.2, BlinkEverySec);
	BlinkSec = -1.0;
	bShutShown = false;
	Glance = FDirection{};
	GlanceLeftSec = Between(GlanceRng, 0.4, 2.5);
	bGlancing = false;
	JumpFrom = FDirection{};
	JumpSec = -1.0;
	HeadYaw = FSpring{};
	HeadPitch = FSpring{};
	HeadGoal = FDirection{};
	HeadWaitSec = 0.0;
	bHeadFollows = false;
	LastInput = FMurimResidentGazeInput{};
	bStarted = false;
}

const FMurimResidentGazePose& FMurimResidentGazeModel::Step(double DeltaSeconds, const FMurimResidentGazeInput& Input)
{
	const bool bNumbers = MurimCoreMath::IsFiniteDouble(DeltaSeconds) &&
	                      MurimCoreMath::IsFiniteDouble(Input.StanceYawDeg + Input.StancePitchDeg) &&
	                      MurimCoreMath::IsFiniteDouble(Input.TargetYawDeg + Input.TargetPitchDeg + Input.TargetCm);
	if (!bNumbers)
	{
		return Pose;
	}
	if (!bStarted)
	{
		bStarted = true;
		Pose.LookYawDeg = Input.StanceYawDeg;
		Pose.LookPitchDeg = Input.StancePitchDeg;
		Pose.Eyes = EyesFor(Input, Pose);
	}
	if (DeltaSeconds <= 0.0)
	{
		return Pose;
	}
	const double Whole = FMath::Min(DeltaSeconds, LongestStepSec);
	const int32 Count = FMath::Max(1, FMath::CeilToInt32(Whole * MomentsPerSec - 1e-3));
	const bool bWasShut = bShutShown;
	const bool bBoth = Input.bHasTarget && LastInput.bHasTarget;
	const double MovedDeg =
	    bBoth ? AwayDeg(MurimCoreMath::ShortestAngleDeltaDeg(LastInput.TargetYawDeg, Input.TargetYawDeg),
	                    Input.TargetPitchDeg - LastInput.TargetPitchDeg)
	          : 0.0;
	const bool bNewPlace = MovedDeg > NewPlaceDegPerSec * Whole;
	for (int32 Index = 0; Index < Count; ++Index)
	{
		const bool bOnTheWay = bBoth && !bNewPlace && Index + 1 < Count;
		StepOnce(Whole / Count, bOnTheWay ? PartWay(LastInput, Input, (Index + 1.0) / Count) : Input,
		         bNewPlace && Index == 0);
	}
	LastInput = Input;
	if (bShutShown && !bWasShut)
	{
		Pose.Blink = 1.0; // However long the frame, it shows the lids shut once
	}
	Pose.Eyes = EyesFor(Input, Pose);
	return Pose;
}

FMurimResidentGazePose FMurimResidentGazeModel::Hold(const FMurimResidentGazeInput& Input, double Blink) const
{
	FMurimResidentGazePose Out;
	const FDirection Head = HeadFor(FDirection{MurimCoreMath::ShortestAngleDeltaDeg(Input.StanceYawDeg, Input.TargetYawDeg),
	                                           Input.TargetPitchDeg - Input.StancePitchDeg});
	Out.HeadYawDeg = Head.Yaw;
	Out.HeadPitchDeg = Head.Pitch;
	Out.LookYawDeg = Input.TargetYawDeg;
	Out.LookPitchDeg = Input.TargetPitchDeg;
	Out.FocusCm = FMath::Max(Input.TargetCm, MurimResidentEyes::NearestFocusCm);
	Out.Blink = MurimCoreMath::Clamp(Blink, 0.0, 1.0);
	Out.bFollowsTarget = true;
	Out.Eyes = EyesFor(Input, Out);
	return Out;
}

bool FMurimResidentGazeModel::CanReach(const FMurimResidentGazeInput& Input) const
{
	const FDirection Head = HeadFor(FDirection{MurimCoreMath::ShortestAngleDeltaDeg(Input.StanceYawDeg, Input.TargetYawDeg),
	                                           Input.TargetPitchDeg - Input.StancePitchDeg});
	FMurimResidentGazePose Settled;
	Settled.HeadYawDeg = Head.Yaw;
	Settled.HeadPitchDeg = Head.Pitch;
	const double Cm = FMath::Max(Input.TargetCm, MurimResidentEyes::NearestFocusCm);
	const FMurimVec3 To = LookVector(Input.TargetYawDeg, Input.TargetPitchDeg);
	const double Share = MurimResidentEyes::ShareOfReach(HeadFrameFor(Input, Settled), Limits,
	                                                     FMurimVec3{To.X * Cm, To.Y * Cm, To.Z * Cm});
	return Share < (Pose.bFollowsTarget ? KeepShare : ReachShare);
}

FMurimResidentGazeModel::FDirection FMurimResidentGazeModel::HeadFor(const FDirection& Away) const
{
	const auto Part = [this](double Deg, double EyeMost, double HeadMost)
	{
		const double Size = FMath::Abs(Deg);
		const double Usual = HeadShare * FMath::Max(0.0, Size - EyesAloneDeg);
		const double Needed = Size - EasyShare * EyeMost;
		const double Turn = FMath::Min(HeadMost, FMath::Max(Usual, Needed));
		return Deg < 0.0 ? -Turn : Turn;
	};
	return FDirection{Part(Away.Yaw, FMath::Min(Limits.InDeg, Limits.OutDeg), MostHeadYawDeg),
	                  Part(Away.Pitch, Away.Pitch > 0.0 ? Limits.UpDeg : Limits.DownDeg, MostHeadPitchDeg)};
}

FMurimResidentHeadFrame FMurimResidentGazeModel::HeadFrameFor(const FMurimResidentGazeInput& Input,
                                                              const FMurimResidentGazePose& At) const
{
	const double Yaw = Input.StanceYawDeg + At.HeadYawDeg;
	const double Pitch = Input.StancePitchDeg + At.HeadPitchDeg;
	const double SinYaw = MurimCoreMath::LutSinDeg(Yaw);
	const double CosYaw = MurimCoreMath::LutCosDeg(Yaw);
	const double SinPitch = MurimCoreMath::LutSinDeg(Pitch);
	FMurimResidentHeadFrame Head;
	Head.Forward = LookVector(Yaw, Pitch);
	Head.Right = FMurimVec3{-SinYaw, CosYaw, 0.0};
	Head.Up = FMurimVec3{-SinPitch * CosYaw, -SinPitch * SinYaw, MurimCoreMath::LutCosDeg(Pitch)};
	Head.LeftEyeCm = HeadPoint(Head, 0.0, -EyeAsideCm, 0.0);
	Head.RightEyeCm = HeadPoint(Head, 0.0, EyeAsideCm, 0.0);
	return Head;
}

FMurimResidentEyePair FMurimResidentGazeModel::EyesFor(const FMurimResidentGazeInput& Input,
                                                       const FMurimResidentGazePose& At) const
{
	const FMurimVec3 To = LookVector(At.LookYawDeg, At.LookPitchDeg);
	return MurimResidentEyes::Aim(HeadFrameFor(Input, At), Limits,
	                              FMurimVec3{To.X * At.FocusCm, To.Y * At.FocusCm, To.Z * At.FocusCm});
}

void FMurimResidentGazeModel::StepOnce(double Dt, const FMurimResidentGazeInput& Input, bool bNewPlace)
{
	StepBlink(Dt);
	const bool bFollowed = Pose.bFollowsTarget;
	Pose.bFollowsTarget = Input.bHasTarget && CanReach(Input);
	bNewPlace |= StepGlances(Dt, Input) || bFollowed != Pose.bFollowsTarget;
	FDirection Goal{Input.StanceYawDeg + Glance.Yaw, Input.StancePitchDeg + Glance.Pitch};
	double Focus = Input.StancePitchDeg < WorkPitchDeg && !bGlancing ? WorkFocusCm : StreetFocusCm;
	if (Pose.bFollowsTarget)
	{
		Goal = FDirection{Input.StanceYawDeg +
		                      MurimCoreMath::ShortestAngleDeltaDeg(Input.StanceYawDeg, Input.TargetYawDeg),
		                  Input.TargetPitchDeg};
		Focus = FMath::Max(Input.TargetCm, MurimResidentEyes::NearestFocusCm);
	}
	StepEyes(Dt, Goal, bNewPlace);
	// The eyes swing together or apart during a jump, and follow the target exactly after it.
	Pose.FocusCm = JumpSec >= 0.0 ? MurimCoreMath::Lerp(Pose.FocusCm, Focus, MurimCoreMath::Clamp(Dt * 25.0, 0.0, 1.0))
	                              : MurimCoreMath::MoveTowards(Pose.FocusCm, Focus, 3000.0 * Dt);
	StepHead(Dt, Input, Goal);
}

void FMurimResidentGazeModel::StepBlink(double Dt)
{
	if (BlinkSec < 0.0)
	{
		ToBlinkSec -= Dt;
		if (ToBlinkSec > 0.0)
		{
			return;
		}
		BlinkSec = 0.0;
		CloseSec = Between(BlinkRng, 0.065, 0.085);
		OpenSec = Between(BlinkRng, 0.13, 0.20);
		const double Uneven = Between(BlinkRng, 1.0 - BlinkGapSpread, 1.0 + BlinkGapSpread);
		ToBlinkSec = BlinkEverySec * Uneven - (CloseSec + ShutSec + OpenSec);
		return;
	}
	BlinkSec += Dt;
	const double OpensAt = CloseSec + ShutSec;
	bShutShown = BlinkSec >= CloseSec;
	if (BlinkSec < CloseSec)
	{
		Pose.Blink = MurimCoreMath::Smoothstep01(BlinkSec / CloseSec);
	}
	else
	{
		Pose.Blink = 1.0 - MurimCoreMath::Smoothstep01((BlinkSec - OpensAt) / OpenSec);
	}
	if (BlinkSec >= OpensAt + OpenSec)
	{
		Pose.Blink = 0.0;
		BlinkSec = -1.0;
		bShutShown = false;
	}
}

/** With nobody to look at, the eyes stay on the work, stir a little and now and then look up at the street. */
bool FMurimResidentGazeModel::StepGlances(double Dt, const FMurimResidentGazeInput& Input)
{
	if (Pose.bFollowsTarget)
	{
		Glance = FDirection{};
		GlanceLeftSec = FMath::Max(GlanceLeftSec, 0.6); // Back to the work first
		bGlancing = false;
		return false;
	}
	GlanceLeftSec -= Dt;
	if (GlanceLeftSec > 0.0)
	{
		return false;
	}
	bGlancing = !bGlancing && GlanceRng.NextDouble01() < 0.28;
	if (bGlancing)
	{
		const double Side = GlanceRng.NextDouble01() < 0.5 ? -1.0 : 1.0;
		Glance.Yaw = Side * Between(GlanceRng, 8.0, 22.0);
		// A head bent over its work looks up from it, a level one looks about.
		const double Lift = MurimCoreMath::Clamp(-0.6 * Input.StancePitchDeg, 0.0, 16.0);
		Glance.Pitch = Lift + Between(GlanceRng, -5.0, 4.0);
		GlanceLeftSec = Between(GlanceRng, 0.5, 1.3);
		return true;
	}
	Glance.Yaw = Between(GlanceRng, -2.6, 2.6);
	Glance.Pitch = Between(GlanceRng, -2.0, 1.2);
	GlanceLeftSec = Between(GlanceRng, 0.7, 3.2);
	return true;
}

/** A jump that has begun lands on its target, however that moves meanwhile. Only another target starts a new one. */
void FMurimResidentGazeModel::StepEyes(double Dt, const FDirection& Goal, bool bNewPlace)
{
	const double Off = AwayDeg(Goal.Yaw - Pose.LookYawDeg, Goal.Pitch - Pose.LookPitchDeg);
	if (JumpSec < 0.0 && Off <= JumpFromDeg + (bNewPlace ? 0.0 : FollowDegPerSec * Dt))
	{
		const double Share = Off > 1e-9 ? FMath::Min(1.0, FollowDegPerSec * Dt / Off) : 1.0;
		Pose.LookYawDeg = MurimCoreMath::Lerp(Pose.LookYawDeg, Goal.Yaw, Share);
		Pose.LookPitchDeg = MurimCoreMath::Lerp(Pose.LookPitchDeg, Goal.Pitch, Share);
		return;
	}
	if (JumpSec < 0.0 || bNewPlace)
	{
		JumpSec = 0.0;
		JumpWholeSec = JumpBaseSec + JumpSecPerDeg * Off;
		JumpFrom = FDirection{Pose.LookYawDeg, Pose.LookPitchDeg};
		if (Off > NewLookDeg && HeadWaitSec <= 0.0)
		{
			HeadWaitSec = Between(GlanceRng, HeadWaitLeastSec, HeadWaitMostSec);
		}
	}
	JumpSec += Dt;
	const double Share = MurimCoreMath::Smoothstep01(JumpSec / JumpWholeSec);
	Pose.LookYawDeg = MurimCoreMath::Lerp(JumpFrom.Yaw, Goal.Yaw, Share);
	Pose.LookPitchDeg = MurimCoreMath::Lerp(JumpFrom.Pitch, Goal.Pitch, Share);
	JumpSec = JumpSec >= JumpWholeSec ? -1.0 : JumpSec;
}

void FMurimResidentGazeModel::StepHead(double Dt, const FMurimResidentGazeInput& Input, const FDirection& Goal)
{
	HeadWaitSec -= Dt;
	FDirection GoalSpeed;
	const bool bReads = HeadWaitSec <= 0.0;
	if (bReads)
	{
		const FDirection Next = HeadFor(FDirection{Goal.Yaw - Input.StanceYawDeg, Goal.Pitch - Input.StancePitchDeg});
		if (bHeadFollows)
		{
			GoalSpeed.Yaw = MurimCoreMath::Clamp((Next.Yaw - HeadGoal.Yaw) / Dt, -MostHeadDegPerSec, MostHeadDegPerSec);
			GoalSpeed.Pitch =
			    MurimCoreMath::Clamp((Next.Pitch - HeadGoal.Pitch) / Dt, -MostHeadDegPerSec, MostHeadDegPerSec);
		}
		HeadGoal = Next;
	}
	bHeadFollows = bReads;
	HeadYaw.Step(HeadGoal.Yaw, GoalSpeed.Yaw, HeadPerSec, Dt);
	HeadPitch.Step(HeadGoal.Pitch, GoalSpeed.Pitch, HeadPerSec, Dt);
	Pose.HeadYawDeg = MurimCoreMath::Clamp(HeadYaw.At, -MostHeadYawDeg, MostHeadYawDeg);
	Pose.HeadPitchDeg = MurimCoreMath::Clamp(HeadPitch.At, -MostHeadPitchDeg, MostHeadPitchDeg);
}

/** Critically damped about a goal on the move, so it arrives without swinging past. The fraction stands for exp(-x). */
void FMurimResidentGazeModel::FSpring::Step(double Goal, double GoalSpeed, double PerSec, double Dt)
{
	const double X = PerSec * Dt;
	const double Fade = 1.0 / (1.0 + X + 0.5 * X * X + X * X * X / 6.0);
	const double Off = At - (Goal - GoalSpeed * Dt);
	const double Apart = Speed - GoalSpeed;
	const double Push = (Apart + PerSec * Off) * Dt;
	const double Most = MostHeadDegPerSec * Dt;
	At = MurimCoreMath::Clamp(Goal + (Off + Push) * Fade, At - Most, At + Most);
	Speed = MurimCoreMath::Clamp(GoalSpeed + (Apart - PerSec * Push) * Fade, -MostHeadDegPerSec, MostHeadDegPerSec);
}
