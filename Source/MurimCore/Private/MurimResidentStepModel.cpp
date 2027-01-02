#include "MurimResidentStepModel.h"
#include "MurimCoreMath.h"

namespace
{
using namespace MurimCoreMath;

constexpr double CatchUpShare = 0.45; // A first stride joins the usual path before this part of the swing
constexpr double MostCatchUpCm = 20.0;
constexpr double FrozenShare = 0.70; // From here the landing stays where it is
constexpr double LatestLift = 0.75;  // A swing that is further gone is left out
constexpr double StepLiftCm = 5.0;
constexpr double HeelUpDeg = 11.0;
constexpr double SameGroundCm = 1.5; // A landing that moves further is measured again
constexpr double ClearanceCm = 2.0;
constexpr double OverSillCm = 12.0;
constexpr double MostClearCm = 16.0;
constexpr double ClearSpeed = 120.0;
constexpr double RiseCmPerStep = 30.0; // A step onto a sill of this height takes twice as long
constexpr double FreeSec = 0.15;
constexpr double ToesInAir01 = 0.6;
constexpr double PitchSpeed = 500.0;
constexpr double LiftSpeed = 300.0;
constexpr double StraightLeg = 0.997;
constexpr double WideLeg = 0.90; // A foot further to the side than this part of the leg pulls the body along
constexpr double ShoeGapCm = 0.8;
constexpr double MovingCm = 1.0; // A second
constexpr double AtRestCm = 0.6;
constexpr double AtRestDeg = 2.5;
constexpr double OnTheMoveCm = 9.0;
constexpr double OnTheMoveDeg = 16.0;
constexpr double CmPerDeg = 0.35;
constexpr double LevelSec = 0.10;
constexpr double BodySpeed = 80.0; // Back over the feet, centimetres a second

FVector Turned(const FVector& V, double YawDeg)
{
	const double C = LutCosDeg(YawDeg);
	const double S = LutSinDeg(YawDeg);
	return FVector(C * V.X - S * V.Y, S * V.X + C * V.Y, V.Z);
}

FMurimResidentPrint InWorld(const FMurimResidentPrint& Local, const FVector& BodyCm, double BodyYawDeg)
{
	FMurimResidentPrint Out;
	Out.PlaceCm = BodyCm + Turned(FVector(Local.PlaceCm.X, Local.PlaceCm.Y, 0.0), BodyYawDeg);
	Out.YawDeg = BodyYawDeg + Local.YawDeg;
	return Out;
}

double Apart(const FMurimResidentPrint& A, const FMurimResidentPrint& B)
{
	return FVector::Dist2D(A.PlaceCm, B.PlaceCm);
}

double Bump(double Share01)
{
	return LutSinNormalized(0.5 * Clamp(Share01, 0.0, 1.0));
}

/** The heel leaves the ground first and the toes are a little up before the sole comes down. */
double StepPitch(double Share01)
{
	const double Wave = LutSinNormalized(Clamp(Share01, 0.0, 1.0));
	return Wave > 0.0 ? HeelUpDeg * Wave : 0.4 * HeelUpDeg * Wave;
}

/** Up early on the way to a higher tread, down late on the way to a lower one. */
double GroundLine(double FromCm, double ToCm, double Share01)
{
	const double Part = ToCm > FromCm ? Share01 / 0.8 : (Share01 - 0.2) / 0.8;
	return Lerp(FromCm, ToCm, Smoothstep01(Part));
}
} // namespace

void FMurimResidentStepModel::Configure(const FMurimResidentShoe& Left, const FMurimResidentShoe& Right)
{
	Shoes[0] = Left;
	Shoes[1] = Right;
	Feet[0] = FFoot{};
	Feet[1] = FFoot{};
}

void FMurimResidentStepModel::Seat(const FMurimResidentStepInput& Input, const IMurimResidentGround& Ground)
{
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimResidentFootAsk& Ask = Input.Feet[Side];
		FFoot& Foot = Feet[Side];
		Foot = FFoot{};
		Foot.Mode = Ask.bFree ? EMode::Free : EMode::Planted;
		Foot.Pose.Print = InWorld(Ask.Now, Input.BodyCm, Input.BodyYawDeg);
		Foot.Pose.Weight = Ask.bFree ? 0.0 : 1.0;
		Foot.Pose.PitchDeg = Ask.bPlanted ? Ask.PitchDeg : 0.0;
		if (!Ask.bFree)
		{
			const FMurimResidentGround Below =
			    Ground.SoleAt(Foot.Pose.Print.PlaceCm, Foot.Pose.Print.YawDeg + Shoes[Side].AheadDeg, Shoes[Side]);
			Foot.Pose.Print.PlaceCm = Below.PlaceCm;
			Foot.Pose.SlopeDeg = Below.SlopeDeg;
		}
	}
	bCourse = false;
	CourseRate = 0.0;
	LastBodyZCm = Input.BodyCm.Z;
	LevelSpeedCmPerSec = 0.0;
	DropCm = 0.0;
	RecoveryCmPerSec = 0.0;
	PullCm = FVector::ZeroVector;
	LevelCm = 0.5 * (Feet[0].Pose.Print.PlaceCm.Z + Feet[1].Pose.Print.PlaceCm.Z) - Input.BodyCm.Z;
	SettleBody(Input); // A stair may already have one foot lower than the other
	bSettled = !Input.bGait;
}

void FMurimResidentStepModel::ReadCourse(const FMurimResidentStepInput& Input)
{
	const FVector& V = Input.VelocityCmPerSec;
	if (V.X * V.X + V.Y * V.Y < MovingCm * MovingCm)
	{
		CourseRate = 0.0;
		CourseDeg = bCourse ? CourseDeg : Input.BodyYawDeg;
		return;
	}
	const double Now = Atan2Deg(V.Y, V.X);
	const double Change = bCourse ? ShortestAngleDeltaDeg(CourseDeg, Now) : 0.0;
	// A corner of the route is no curve
	const double Rate = FMath::Abs(Change) < 6.0 && Input.DeltaSec > 0.0 ? Change / Input.DeltaSec : 0.0;
	CourseRate = Rate == 0.0 ? 0.0 : Lerp(CourseRate, Rate, RationalDampAlpha(Input.DeltaSec, 0.06));
	CourseDeg = Now;
	bCourse = true;
}

/** Where a place of the body will be once the body has gone on by this much. */
FMurimResidentPrint FMurimResidentStepModel::PlaceAhead(const FMurimResidentStepInput& Input,
                                                        const FMurimResidentPrint& Local, double Cm, double Sec) const
{
	const double Left = Input.YawLeftDeg;
	const double Turn =
	    Left >= 0.0 ? Clamp(Input.YawRateDegPerSec * Sec, 0.0, Left) : Clamp(Input.YawRateDegPerSec * Sec, Left, 0.0);
	const double Bend = Clamp(0.5 * CourseRate * Sec, -25.0, 25.0);
	const FVector Body = Input.BodyCm + Turned(FVector(Cm, 0.0, 0.0), CourseDeg + Bend);
	return InWorld(Local, Body, Input.BodyYawDeg + Turn);
}

FMurimResidentPrint FMurimResidentStepModel::RestingPlace(const FMurimResidentStepInput& Input, int32 Side,
                                                          double Sec) const
{
	const double Cm = Input.VelocityCmPerSec.Size2D() * Sec;
	auto Out =
	    PlaceAhead(Input, Input.Feet[Side].Now, Input.StopInCm >= 0.0 ? FMath::Min(Cm, Input.StopInCm) : Cm, Sec);
	if (Sec > 0.0)
	{
		Out.PlaceCm += Input.SwayStepCm;
	}
	return Out;
}

FMurimResidentPrint FMurimResidentStepModel::LandingOf(const FMurimResidentStepInput& Input, int32 Side) const
{
	const FMurimResidentFootAsk& Ask = Input.Feet[Side];
	const FFoot& Foot = Feet[Side];
	if (Foot.Mode == EMode::Step)
	{
		// Half a step further than needed, so that the foot is still in place while the other one follows.
		return RestingPlace(Input, Side, (1.0 - Foot.Share01) * Foot.Seconds + 0.5 * Input.StepSec);
	}
	const bool bStops = Input.StopInCm >= 0.0 && Ask.LeftCm > Input.StopInCm;
	FMurimResidentPrint Out =
	    PlaceAhead(Input, bStops ? Ask.Rest : Ask.Landing, bStops ? Input.StopInCm : Ask.LeftCm, Ask.LeftSec);
	Out.PlaceCm += Ask.DriftCm;
	return Out;
}

/** Lets no shoe pass through the other. The foot gives way to its own side. */
FVector FMurimResidentStepModel::KeepApart(const FMurimResidentStepInput& Input, int32 Side,
                                           const FMurimResidentPrint& Print) const
{
	const FFoot& Other = Feet[1 - Side];
	if (Other.Mode == EMode::Free)
	{
		return FVector::ZeroVector;
	}
	const auto Sole = [this](const FMurimResidentPrint& At, int32 Which, FVector& Heel, FVector& Toe)
	{
		const FMurimResidentShoe& Shoe = Shoes[Which];
		const FVector Ahead = Turned(FVector::ForwardVector, At.YawDeg + Shoe.AheadDeg);
		const FVector Flat(At.PlaceCm.X, At.PlaceCm.Y, 0.0);
		Heel = Flat - Ahead * (Shoe.HeelBackCm - Shoe.RadiusCm);
		Toe = Flat + Ahead * (Shoe.ToeAheadCm - Shoe.RadiusCm);
	};
	FVector Heel, Toe, OtherHeel, OtherToe, Here, There;
	Sole(Print, Side, Heel, Toe);
	Sole(Other.Pose.Print, 1 - Side, OtherHeel, OtherToe);
	FMath::SegmentDistToSegmentSafe(Heel, Toe, OtherHeel, OtherToe, Here, There);
	const double Short = Shoes[0].RadiusCm + Shoes[1].RadiusCm + ShoeGapCm - FVector::Dist(Here, There);
	const FVector Aside = Turned(FVector(0.0, Side == 0 ? -1.0 : 1.0, 0.0), Input.BodyYawDeg);
	return Short > 0.0 ? Aside * Short : FVector::ZeroVector;
}

FMurimResidentPrint FMurimResidentStepModel::PathAt(const FFoot& Foot, double Share01) const
{
	const double Way = Smoothstep01(Share01);
	const FVector Start = Foot.From.PlaceCm + Foot.CatchUpCm * Smoothstep01(Share01 / CatchUpShare);
	FMurimResidentPrint Out;
	Out.PlaceCm = Start + (Foot.To.PlaceCm - Start) * Way;
	double Turn = Way;
	if (!Foot.AroundCm.IsZero())
	{
		const double Arc = 4.0 * Way * (1.0 - Way);
		Out.PlaceCm += Foot.AroundCm * Arc;
		// Let the toe lead the ankle round a turn, before it passes the other shoe.
		Turn += 0.16 * Arc;
	}
	Out.PlaceCm.Z = GroundLine(Foot.From.PlaceCm.Z, Foot.To.PlaceCm.Z, Share01);
	Out.YawDeg = Foot.From.YawDeg + ShortestAngleDeltaDeg(Foot.From.YawDeg, Foot.To.YawDeg) * Turn;
	return Out;
}

/** The tread or sill that stands highest over the line of the swing decides how much more the foot has to lift. */
void FMurimResidentStepModel::MeasureWay(const IMurimResidentGround& Ground, FFoot& Foot, bool bLane) const
{
	double Most = 0.0;
	const double Top = FMath::Max(Foot.From.PlaceCm.Z, Foot.To.PlaceCm.Z) + OverSillCm;
	const FVector Way = (Foot.To.PlaceCm - Foot.From.PlaceCm).GetSafeNormal2D();
	for (const double Share : {0.25, 0.45, 0.65, 0.82})
	{
		const FVector At = PathAt(Foot, Share).PlaceCm;
		for (const double Ahead : {0.0, 12.0})
		{
			const double Height = Ground.HeightAt(At + Way * Ahead);
			// Nobody steps over what is higher than the tread they are going to. That is a wall beside the way.
			const double Over = Height < Top ? Height + ClearanceCm - At.Z : 0.0;
			Most = FMath::Max(Most, Over / Bump(Share) - StepLiftCm);
		}
	}
	// A shoe starting against a riser needs room early. On the way down the heel
	// must stay clear of the old tread until it has passed the edge.
	const double Rise = Foot.To.PlaceCm.Z - Foot.From.PlaceCm.Z;
	if (bLane && FMath::Abs(Rise) > ClearanceCm)
	{
		for (const double Part : {0.15, 0.28, 0.40})
		{
			const double Share = Rise > 0.0 ? Part : 1.0 - Part;
			const FVector At = PathAt(Foot, Share).PlaceCm;
			const double Edge = Ground.HeightAt(At + Way * (Rise > 0.0 ? 4.0 : -5.0));
			if (Edge < Top)
			{
				const double Need = Edge - At.Z + ClearanceCm;
				Most = FMath::Max(Most, Need / Bump(Share) - StepLiftCm);
			}
		}
	}
	Foot.ClearGoalCm = Clamp(Most, 0.0, MostClearCm);
}

void FMurimResidentStepModel::Aim(const FMurimResidentStepInput& Input, const IMurimResidentGround& Ground, int32 Side,
                                  bool bFirst)
{
	FFoot& Foot = Feet[Side];
	if (!bFirst && Foot.Share01 >= FrozenShare)
	{
		return;
	}
	const FMurimResidentPrint Old = PathAt(Foot, Foot.Share01);
	FMurimResidentPrint Goal = LandingOf(Input, Side);
	Goal.PlaceCm += KeepApart(Input, Side, Goal);
	if (bFirst || FVector::Dist2D(Goal.PlaceCm, Foot.AskedCm) > SameGroundCm)
	{
		const FMurimResidentGround Below = LandingOnGround(Input, Ground, Side, Goal);
		Foot.AskedCm = Goal.PlaceCm;
		Foot.GroundShiftCm = Below.PlaceCm - Goal.PlaceCm;
		Foot.GroundShiftCm.Z = 0.0;
		Foot.To = {Below.PlaceCm, Goal.YawDeg};
		if (Input.bLane && !bFirst)
		{
			// A new tread can have a very different slope. Keep the current angle and
			// absorb the difference through the rest of the swing, just as with yaw.
			Foot.CarrySlopeDeg += (Foot.ToSlopeDeg - Below.SlopeDeg) * Smoothstep01(Foot.Share01);
		}
		Foot.ToSlopeDeg = Below.SlopeDeg;
		if (!Input.bLane || !bFirst)
		{
			MeasureWay(Ground, Foot, Input.bLane);
		}
	}
	else
	{
		const double Height = Foot.To.PlaceCm.Z;
		Foot.To = {Goal.PlaceCm + Foot.GroundShiftCm, Goal.YawDeg};
		Foot.To.PlaceCm.Z = Height;
	}
	if (!bFirst)
	{
		const FMurimResidentPrint Now = PathAt(Foot, Foot.Share01);
		Foot.CarryCm += Old.PlaceCm - Now.PlaceCm;
		Foot.CarryYawDeg += ShortestAngleDeltaDeg(Now.YawDeg, Old.YawDeg);
	}
}

void FMurimResidentStepModel::Lift(const FMurimResidentStepInput& Input, const IMurimResidentGround& Ground, int32 Side,
                                   EMode Mode)
{
	FFoot& Foot = Feet[Side];
	const FMurimResidentFootAsk& Ask = Input.Feet[Side];
	Foot.Mode = Mode;
	Foot.bOfGait = Input.bGait;
	Foot.From = Foot.Pose.Print;
	Foot.FromSlopeDeg = Foot.Pose.SlopeDeg;
	Foot.CarryCm = FVector::ZeroVector;
	Foot.CarryYawDeg = 0.0;
	Foot.CarrySlopeDeg = 0.0;
	Foot.CatchUpCm = FVector::ZeroVector;
	Foot.AroundCm = FVector::ZeroVector;
	Foot.StepSize = 1.0;
	Foot.Share01 = 0.0;
	Foot.Pose.bPlanted = false;
	// A swing met at its beginning started with the plant's end. The frame only noticed a little later.
	const double Start = Input.bLane ? FMath::Min(0.12, Input.DeltaSec / 0.21) : 0.12;
	Foot.LiftedAt01 = Ask.Swing01 < Start ? 0.0 : Ask.Swing01;
	const double Far = Mode == EMode::Step ? Apart(RestingPlace(Input, Side, Input.StepSec), Foot.Pose.Print) : 0.0;
	Foot.Seconds = Input.StepSec * Clamp(0.8 + Far / 100.0, 0.8, 1.25);
	Aim(Input, Ground, Side, true);
	if (Input.bLane && Mode == EMode::Step)
	{
		// A small adjustment on arrival needs only a little clearance.
		const double Turn = FMath::Abs(ShortestAngleDeltaDeg(Foot.From.YawDeg, Foot.To.YawDeg));
		Foot.StepSize = Clamp((Far + CmPerDeg * Turn) / 22.0, 0.25, 1.0);
	}
	Foot.Seconds *= 1.0 + FMath::Abs(Foot.To.PlaceCm.Z - Foot.From.PlaceCm.Z) / RiseCmPerStep;
	if (Mode == EMode::Swing && Foot.LiftedAt01 == 0.0 && Ask.StrideCm > 0.0 && Input.StopInCm < 0.0)
	{
		// The usual lift lies one stride behind the landing.
		FVector Behind = Foot.To.PlaceCm - Turned(FVector(Ask.StrideCm, 0.0, 0.0), CourseDeg) - Foot.From.PlaceCm;
		Behind.Z = 0.0;
		Foot.CatchUpCm = Behind.GetClampedToMaxSize(Input.bLane ? 6.0 : MostCatchUpCm);
	}
	if (Input.bLane)
	{
		RoundShoe(Input, Side);
		MeasureWay(Ground, Foot, true);
	}
	Foot.ClearCm = Foot.ClearGoalCm;
	LastSide = Side;
	++Steps;
}

/** Give the swing an arc around the planted shoe. Recheck after bringing the toe round
 * so the clearance builds before the shoes pass one another, not all at once. */
void FMurimResidentStepModel::RoundShoe(const FMurimResidentStepInput& Input, int32 Side)
{
	FFoot& Foot = Feet[Side];
	const double Width = Shoes[0].RadiusCm + Shoes[1].RadiusCm;
	for (int32 Pass = 0; Pass < 3; ++Pass)
	{
		FVector Around = FVector::ZeroVector;
		for (const double T : {0.25, 0.35, 0.45, 0.55, 0.65, 0.75})
		{
			const FVector Clear = KeepApart(Input, Side, PathAt(Foot, T));
			if (Clear.SizeSquared() > Around.SizeSquared())
			{
				Around = Clear;
			}
		}
		if (Around.IsNearlyZero(0.25))
		{
			break;
		}
		Foot.AroundCm = (Foot.AroundCm + Around).GetClampedToMaxSize(1.4 * Width);
	}
}

void FMurimResidentStepModel::Land(FFoot& Foot)
{
	Foot.Mode = EMode::Planted;
	Foot.Pose.Print = Foot.To;
	Foot.Pose.SlopeDeg = Foot.ToSlopeDeg;
	Foot.Pose.bPlanted = true;
}

FMurimResidentGround FMurimResidentStepModel::LandingOnGround(const FMurimResidentStepInput& Input,
                                                              const IMurimResidentGround& Ground, int32 Side,
                                                              const FMurimResidentPrint& Goal) const
{
	const double Ahead = Goal.YawDeg + Shoes[Side].AheadDeg;
	auto Below = Ground.SoleAt(Goal.PlaceCm, Ahead, Shoes[Side]);
	// Clearing the edge of a step can bring the shoes together. Resolve that now,
	// while there's still time to reach a different tread without snapping on contact.
	for (int32 Pass = 0; Input.bLane && Pass < 3; ++Pass)
	{
		const FVector Aside = KeepApart(Input, Side, {Below.PlaceCm, Goal.YawDeg});
		if (Aside.IsNearlyZero(0.05))
		{
			break;
		}
		Below = Ground.SoleAt(Below.PlaceCm + Aside, Ahead, Shoes[Side]);
	}
	return Below;
}

void FMurimResidentStepModel::MoveFoot(const FMurimResidentStepInput& Input, const IMurimResidentGround& Ground,
                                       int32 Side)
{
	FFoot& Foot = Feet[Side];
	const FMurimResidentFootAsk& Ask = Input.Feet[Side];
	const double Before = Foot.Share01;
	const bool bJoining = Input.bLane && Input.bGait && Foot.LiftedAt01 > 0.0;
	if (Foot.Mode == EMode::Swing &&
	    (Foot.bOfGait != Input.bGait || (Ask.bPlanted && Before < LatestLift && !bJoining)))
	{
		Foot.Mode = EMode::Step; // Another clip has taken over with this foot in the air
		Foot.Seconds = Input.StepSec;
	}
	if (Foot.Mode == EMode::Swing)
	{
		const double Now =
		    Ask.bPlanted ? 1.0 : (Ask.Swing01 - Foot.LiftedAt01) / FMath::Max(0.05, 1.0 - Foot.LiftedAt01);
		// Coming out of a turn, the same foot may still have been finishing its adjustment
		// when the gait started. Give its first swing at least a short step's worth of time.
		const double End = bJoining ? FMath::Min(1.0, Before + Input.DeltaSec / 0.21) : 1.0;
		Foot.Share01 = Clamp(Now, Before, End);
	}
	else
	{
		Foot.Share01 = Clamp(Before + Input.DeltaSec / FMath::Max(0.05, Foot.Seconds), 0.0, 1.0);
	}
	if (!(bJoining && Ask.bPlanted && Foot.Mode == EMode::Swing))
	{
		Aim(Input, Ground, Side, false);
	}
	if (Foot.Share01 >= 1.0)
	{
		Land(Foot);
		return;
	}
	Foot.ClearCm = MoveTowards(Foot.ClearCm, Foot.ClearGoalCm, ClearSpeed * Input.DeltaSec);
	const double Fade = (1.0 - Foot.Share01) / FMath::Max(1.0e-6, 1.0 - Before);
	Foot.CarryCm *= Fade;
	Foot.CarryYawDeg *= Fade;
	Foot.CarrySlopeDeg *= Fade;
	FMurimResidentPrint Next = PathAt(Foot, Foot.Share01);
	Next.PlaceCm += Foot.CarryCm;
	Next.YawDeg += Foot.CarryYawDeg;
	Next.PlaceCm += KeepApart(Input, Side, Next);
	Foot.Pose.Print = Next;
	Foot.Pose.SlopeDeg = Lerp(Foot.FromSlopeDeg, Foot.ToSlopeDeg, Smoothstep01(Foot.Share01)) + Foot.CarrySlopeDeg;
}

/** Lift and pitch have the clip's own shape in a gait. Nothing jumps when one kind of step takes over from another. */
void FMurimResidentStepModel::FollowClip(const FMurimResidentStepInput& Input, const IMurimResidentGround& Ground,
                                         int32 Side)
{
	FFoot& Foot = Feet[Side];
	const FMurimResidentFootAsk& Ask = Input.Feet[Side];
	const bool bWasFree = Foot.Mode == EMode::Free;
	Foot.LastPitchDeg = Foot.Pose.PitchDeg;
	Foot.Pose.Unloaded01 = Input.bLane && IsInAir(Side) ? Bump(Foot.Share01) : 0.0;
	if (Ask.bFree || (bWasFree && !Ask.bPlanted && Ask.LeftSec > FreeSec))
	{
		Foot.Mode = EMode::Free;
		Foot.Pose.bPlanted = false;
		Foot.Pose.Weight = MoveTowards(Foot.Pose.Weight, 0.0, Input.DeltaSec / FreeSec);
		return;
	}
	if (bWasFree)
	{
		const FMurimResidentPrint Down = InWorld(Ask.bPlanted ? Ask.Now : Ask.Landing, Input.BodyCm, Input.BodyYawDeg);
		const FMurimResidentGround Below = Ground.SoleAt(Down.PlaceCm, Down.YawDeg + Shoes[Side].AheadDeg, Shoes[Side]);
		Foot.To = {Below.PlaceCm, Down.YawDeg};
		Foot.ToSlopeDeg = Below.SlopeDeg;
		Land(Foot);
	}
	Foot.Pose.Weight = MoveTowards(Foot.Pose.Weight, 1.0, Input.DeltaSec / FreeSec);
	LiftAndPitch(Input, Side);
}

void FMurimResidentStepModel::LiftAndPitch(const FMurimResidentStepInput& Input, int32 Side)
{
	FFoot& Foot = Feet[Side];
	const FMurimResidentFootAsk& Ask = Input.Feet[Side];
	double LiftCm = 0.0;
	double PitchDeg = Ask.PitchDeg;
	if (Foot.Mode == EMode::Swing)
	{
		// A first stride joins part way through the clip. Raise the sole from where it actually stood.
		const double Join = Input.bLane && Foot.LiftedAt01 > 0.0 ? Smoothstep01(Foot.Share01 / 0.45) : 1.0;
		LiftCm = Ask.LiftCm * Join;
		PitchDeg *= Join;
	}
	else if (Foot.Mode == EMode::Step)
	{
		// Start and finish a correction from a flat, stationary sole.
		const double T = Input.bLane ? Smoothstep01(Foot.Share01) : Foot.Share01;
		LiftCm = StepLiftCm * Foot.StepSize * Bump(T);
		PitchDeg = StepPitch(T) * Foot.StepSize;
	}
	else if (!Ask.bPlanted)
	{
		PitchDeg = 0.0; // The clip swings a foot that has to stay
	}
	if (IsInAir(Side))
	{
		// Broaden the top of the clearance arc without raising its peak.
		const double Height = Bump(Foot.Share01);
		const double Left = 1.0 - Height;
		LiftCm += Foot.ClearCm * (Input.bLane ? 1.0 - Left * Left * Left : Height);
	}
	Foot.Pose.LiftCm = MoveTowards(Foot.Pose.LiftCm, LiftCm, LiftSpeed * Input.DeltaSec);
	Foot.Pose.PitchDeg = MoveTowards(Foot.Pose.PitchDeg, PitchDeg, (Input.bLane ? 260.0 : PitchSpeed) * Input.DeltaSec);
	const double Loose = IsInAir(Side) ? ToesInAir01 * Clamp(4.0 * Foot.Share01, 0.0, 1.0) : 0.0;
	Foot.Pose.ToesFree01 = MoveTowards(Foot.Pose.ToesFree01, Loose, 8.0 * Input.DeltaSec);
}

/** How badly a planted foot wants to be elsewhere, in centimetres. 0 lets it stand. */
double FMurimResidentStepModel::Urge(const FMurimResidentStepInput& Input, int32 Side) const
{
	const FFoot& Foot = Feet[Side];
	const FMurimResidentFootAsk& Ask = Input.Feet[Side];
	if (Foot.Mode != EMode::Planted || Ask.bFree || (!Ask.bPlanted && !Input.bGait))
	{
		return 0.0;
	}
	const bool bMoves = Input.VelocityCmPerSec.Size2D() > MovingCm || FMath::Abs(Input.YawRateDegPerSec) > 1.0;
	const FMurimResidentPrint Goal = RestingPlace(Input, Side, bMoves && !Input.bGait ? 1.2 * Input.StepSec : 0.0);
	// Beside the other shoe or clear of an edge is as near as the foot can come. Another step would not help.
	const FMurimResidentPrint Next{Goal.PlaceCm + KeepApart(Input, Side, Goal) + Foot.GroundShiftCm, Goal.YawDeg};
	const double Cm = FMath::Min(Apart(Goal, Foot.Pose.Print), Apart(Next, Foot.Pose.Print));
	const double Deg = FMath::Abs(ShortestAngleDeltaDeg(Foot.Pose.Print.YawDeg, Goal.YawDeg));
	if (Input.bGait)
	{
		return Cm > 0.62 * Shoes[Side].LegCm ? Cm : 0.0; // Only a foot that the gait has forgotten
	}
	const double LeastCm = bMoves ? OnTheMoveCm : AtRestCm;
	const double LeastDeg = bMoves ? OnTheMoveDeg : AtRestDeg;
	return Cm < LeastCm && Deg < LeastDeg ? 0.0 : FMath::Max(0.01, Cm + CmPerDeg * Deg + Turns(Input, Side));
}

/** The outer foot opens a turn or a step aside. After that they take turns. */
double FMurimResidentStepModel::Turns(const FMurimResidentStepInput& Input, int32 Side) const
{
	const double Own = Side == 0 ? -1.0 : 1.0;
	const double Aside = Turned(Input.VelocityCmPerSec, -Input.BodyYawDeg).Y;
	const double Opens = Own * (Aside * 0.15 + Input.YawRateDegPerSec * 0.06);
	return Clamp(Opens, -8.0, 8.0) - (LastSide == Side ? 5.0 : 0.0);
}

void FMurimResidentStepModel::ChooseStep(const FMurimResidentStepInput& Input, const IMurimResidentGround& Ground)
{
	bSettled = !Input.bGait && !IsInAir(0) && !IsInAir(1);
	if (IsInAir(0) || IsInAir(1))
	{
		return;
	}
	const double Left = Urge(Input, 0);
	const double Right = Urge(Input, 1);
	if (Left > 0.0 || Right > 0.0)
	{
		bSettled = false;
		Lift(Input, Ground, Right > Left ? 1 : 0, EMode::Step);
	}
}

/**
 * How far this foot lets the hip rise from where the clip has it. Below 0 the body has to come down. Pull is what the
 * body lacks to the side.
 */
double FMurimResidentStepModel::RoomFor(const FMurimResidentStepInput& Input, int32 Side, double PitchDeg,
                                        FVector& Pull) const
{
	const FMurimResidentShoe& Shoe = Shoes[Side];
	const FMurimResidentFootPose& Pose = Feet[Side].Pose;
	const FVector Ahead = Turned(FVector::ForwardVector, Pose.Print.YawDeg + Shoe.AheadDeg);
	const double C = LutCosDeg(PitchDeg);
	const double S = LutSinDeg(PitchDeg);
	const double Pivot = PitchDeg > 0.0 ? Shoe.BallAheadCm : -Shoe.HeelBackCm;
	const double Up = Shoe.AnkleUpCm - (PitchDeg > 0.0 ? Shoe.BallUpCm : 0.0);
	// The ankle turns about the ball or the heel.
	const double AnkleAhead = Pivot - Pivot * C + Up * S;
	const double AnkleUp = Up * C + Pivot * S + (PitchDeg > 0.0 ? Shoe.BallUpCm : 0.0);
	const double SlopeC = LutCosDeg(Pose.SlopeDeg);
	const double SlopeS = LutSinDeg(Pose.SlopeDeg);
	const FVector Ankle = Pose.Print.PlaceCm + Ahead * (AnkleAhead * SlopeC - AnkleUp * SlopeS) +
	                      FVector(0.0, 0.0, AnkleAhead * SlopeS + AnkleUp * SlopeC + Pose.LiftCm);
	const FVector Hip =
	    Input.BodyCm + Turned(Input.Feet[Side].HipCm, Input.BodyYawDeg) + PullCm + FVector(0.0, 0.0, LevelCm);
	const FVector Way = Ankle - Hip;
	const double Reach = (Input.bLane && Input.bGait ? 0.991 : StraightLeg) * Shoe.LegCm;
	const double Wide = Way.Size2D();
	const double Most = WideLeg * Reach;
	Pull = Wide > Most ? FVector(Way.X, Way.Y, 0.0) * ((Wide - Most) / Wide) : FVector::ZeroVector;
	const double Across = FMath::Min(Wide, Most);
	return Ankle.Z + FMath::Sqrt(FMath::Max(0.0, Reach * Reach - Across * Across)) - Hip.Z;
}

/** The height that carries the body: between both feet as they change over, and mostly the standing one in between. */
double FMurimResidentStepModel::LevelOf(const FMurimResidentStepInput& Input) const
{
	if (Input.bLane && Feet[0].Mode != EMode::Free && Feet[1].Mode != EMode::Free)
	{
		// Let the stance knee bend before the free leg runs out of reach on a descent.
		// The lower support stays the same across both lift-off and touchdown.
		const int32 Side = IsInAir(0) ? 0 : 1;
		const double Tread = Feet[1 - Side].Pose.Print.PlaceCm.Z;
		const FFoot& Moving = Feet[Side];
		if (IsInAir(Side))
		{
			const double From = FMath::Min(Tread, Moving.From.PlaceCm.Z);
			const double To = FMath::Min(Tread, Moving.To.PlaceCm.Z);
			return Lerp(From, To, Smoothstep01(Moving.Share01 / 0.78));
		}
		return FMath::Min(Tread, Moving.Pose.Print.PlaceCm.Z);
	}
	double Height[2] = {};
	double Share[2] = {0.5, 0.5};
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FFoot& Foot = Feet[Side];
		Height[Side] = Foot.Mode == EMode::Free ? Input.BodyCm.Z : Foot.Pose.Print.PlaceCm.Z;
		if (IsInAir(Side))
		{
			Height[Side] = Lerp(Foot.From.PlaceCm.Z, Foot.To.PlaceCm.Z, Smoothstep01(Foot.Share01));
			Share[Side] = 0.5 - 0.35 * Bump(Foot.Share01);
		}
	}
	return (Height[0] * Share[0] + Height[1] * Share[1]) / (Share[0] + Share[1]);
}

double FMurimResidentStepModel::LiftHeel(const FMurimResidentStepInput& Input, int32 Side)
{
	FFoot& Foot = Feet[Side];
	FVector Lacks;
	double Room = RoomFor(Input, Side, Foot.Pose.PitchDeg, Lacks);
	// A leg that trails behind comes up on its toes before the body has to come down.
	for (int32 Try = 0; Try < 6 && Room < -0.5 && Foot.Mode == EMode::Planted && Input.bGait; ++Try)
	{
		const double Limit = Input.bLane ? FMath::Min(38.0, Foot.LastPitchDeg + 220.0 * Input.DeltaSec) : 42.0;
		if (Foot.Pose.PitchDeg >= Limit)
		{
			break;
		}
		Foot.Pose.PitchDeg = FMath::Min(Limit, FMath::Max(0.0, Foot.Pose.PitchDeg) + 4.0);
		Room = RoomFor(Input, Side, Foot.Pose.PitchDeg, Lacks);
	}
	return Room;
}

void FMurimResidentStepModel::FollowTread(const FMurimResidentStepInput& Input)
{
	const double Ground = LevelOf(Input);
	// The input climbs a riser within a few centimetres. The body follows the feet instead.
	if (Input.bLane)
	{
		// Carry the previous support level into the new root frame before damping it.
		LevelCm += LastBodyZCm - Input.BodyCm.Z;
	}
	LastBodyZCm = Input.BodyCm.Z;
	const double Goal = Ground - Input.BodyCm.Z;
	if (!Input.bLane)
	{
		LevelCm = Goal + (LevelCm - Goal) * (1.0 - RationalDampAlpha(Input.DeltaSec, LevelSec));
		return;
	}
	// A change of landing in mid-swing can move the predicted support to a
	// different stair. Ease into that descent. A planted foot still limits reach.
	const double Lag = Goal < LevelCm ? 0.055 : LevelSec;
	const double Wanted = (Goal - LevelCm) / (Lag + Input.DeltaSec);
	LevelSpeedCmPerSec = MoveTowards(LevelSpeedCmPerSec, Clamp(Wanted, -110.0, 90.0), 1800.0 * Input.DeltaSec);
	LevelCm += LevelSpeedCmPerSec * Input.DeltaSec;
}

void FMurimResidentStepModel::SettleBody(const FMurimResidentStepInput& Input)
{
	FollowTread(Input);
	// Whatever is no longer needed wears off, and whatever a standing leg needs applies at once.
	const double Off = PullCm.Size2D();
	PullCm *= Off > 0.0 ? FMath::Max(0.0, 1.0 - BodySpeed * Input.DeltaSec / Off) : 0.0;
	for (int32 Pass = 0; Pass < 6; ++Pass)
	{
		for (int32 Side = 0; Side < 2; ++Side)
		{
			FVector Lacks;
			RoomFor(Input, Side, Feet[Side].Pose.PitchDeg, Lacks);
			PullCm += Lacks * LoadOn(Side);
		}
	}
	// Let the supporting knee straighten gradually after the trailing toe comes off.
	// Reversing from a full crouch to maximum rise on that frame gives the hips a kick.
	const double Recovery = Input.bLane ? FMath::Min(BodySpeed, RecoveryCmPerSec + 900.0 * Input.DeltaSec) : BodySpeed;
	double Drop = MoveTowards(DropCm, 0.0, Recovery * Input.DeltaSec);
	for (int32 Side = 0; Side < 2; ++Side)
	{
		Drop = FMath::Min(Drop, LiftHeel(Input, Side) * LoadOn(Side));
	}
	RecoveryCmPerSec = Input.DeltaSec > 0.0 ? FMath::Max(0.0, (Drop - DropCm) / Input.DeltaSec) : 0.0;
	DropCm = Drop;
	ShiftCm = PullCm + FVector(0.0, 0.0, LevelCm + DropCm);
}

/** How far the body has to mind this leg: fully while it stands, and more and more as it comes down. */
double FMurimResidentStepModel::LoadOn(int32 Side) const
{
	const FFoot& Foot = Feet[Side];
	const double Down = Foot.Mode == EMode::Planted ? 1.0 : Smoothstep01(2.0 * Foot.Share01 - 1.0);
	return Foot.Mode == EMode::Free ? 0.0 : Down * Foot.Pose.Weight;
}

void FMurimResidentStepModel::Step(const FMurimResidentStepInput& Input, const IMurimResidentGround& Ground)
{
	if (!(Input.DeltaSec > 0.0) || !IsFiniteDouble(Input.DeltaSec) || Input.BodyCm.ContainsNaN())
	{
		return;
	}
	ReadCourse(Input);
	for (int32 Side = 0; Side < 2; ++Side)
	{
		if (IsInAir(Side))
		{
			MoveFoot(Input, Ground, Side);
		}
	}
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimResidentFootAsk& Ask = Input.Feet[Side];
		const bool bOtherDown =
		    Input.bLane ? !IsInAir(1 - Side) : Feet[1 - Side].Mode != EMode::Step || Feet[1 - Side].Share01 > 0.8;
		if (Feet[Side].Mode == EMode::Planted && !Ask.bPlanted && !Ask.bFree && Ask.Swing01 < LatestLift && bOtherDown)
		{
			Lift(Input, Ground, Side, EMode::Swing);
			MoveFoot(Input, Ground, Side);
		}
	}
	ChooseStep(Input, Ground);
	FollowClip(Input, Ground, 0);
	FollowClip(Input, Ground, 1);
	SettleBody(Input);
}
