#include "Hero/MurimHeroFeet.h"

namespace
{
constexpr double GFindUpCm = 50.0;
constexpr double GFindDownCm = 55.0;
constexpr double GBrokenCm = 2.5; // Heel or toe this far off the ball's plane means a step or an edge
constexpr double GRiserCm = 4.0;  // A rise the toes would run into
constexpr double GMaxShiftCm =
    17.0;                         // The furthest a foothold moves to fit a tread: a whole heel off the riser behind it
constexpr double GReaimCm = 14.0; // Choose a new tread when the hero has moved the aim this far
constexpr double GPivotOnBallDeg = 38.0; // The hips may turn this far over a planted foot before the ball pivots
constexpr double GMostTwistDeg = 95.0;   // No hip turns a leg further than this against the way she faces
constexpr double GRestErrorCm = 13.0;    // A standing foot this far out of place takes a step
constexpr double GRestErrorDeg = 28.0;
constexpr double GLowEnoughCm = 5.0; // A foot this near the ground can stand on the next frame
constexpr double GLiftOffHalfLifeSec = 0.05;
constexpr double GReachGraceSec = 0.08;
constexpr double GTrailSpeed = 60.0;
constexpr double GTrailLiftCm = 6.0;
constexpr double GUphillReachCm = 38.0; // Further ahead for each unit of rise
constexpr double GMostUphillCm = 12.0;
constexpr double GTrailLiftHalfLifeSec = 0.014;
constexpr double GStepLeadSec = 0.06; // A foot takes this long to be clear of the ground
constexpr double GOutBeforeSec =
    0.02; // A leg that runs out this long before its lift-off lifts now, not a frame too late
constexpr double GLeastStepArcCm = 5.0;
constexpr double GCatchLands = 0.75; // From here a quick step only comes down, so it does not skid as it lands
constexpr double GSettledSec = 0.06; // This long before a strike the landing spot is fixed
constexpr double GStrikeCm = 2.5;
constexpr double GClearPerCm = 0.55;
constexpr double GMostClearCm = 7.0;
constexpr double GLandingClearCm = 2.6; // A step that comes in flat would skim the last of its way
constexpr double GClearOfStepCm = 3.2;
constexpr double GSeeStepSec = 0.06; // How far ahead a moving foot sees a step
constexpr double GSeeStepCm = 35.0;
constexpr double GHurryUpCmPerSec = 300.0;
constexpr double GCommitCm = 45.0; // A foot this far from where it should land still lands
constexpr double GAirReleaseSec = 0.07;
constexpr double GAirCatchSec = 0.05;
constexpr double GLandsAnywaySec = 0.09;

double TurnTo(double FromDeg, double ToDeg, double Share)
{
	return FRotator::NormalizeAxis(FromDeg + FRotator::NormalizeAxis(ToDeg - FromDeg) * Share);
}

/** Feet go up early on the way to a higher tread and come down late to a lower one, so they pass over the edge. */
double RiseCurve(double Alpha, bool bUp)
{
	const double A = FMath::Clamp(Alpha, 0.0, 1.0);
	return bUp ? 1.0 - FMath::Pow(1.0 - A, 1.5) : FMath::Pow(A, 1.4);
}
} // namespace

FVector FMurimHeroFeet::AimFor(const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan,
                               const FVector& Normal) const
{
	const double Ahead = FMath::Clamp(Plan.SecToStrike, 0.0, 0.6);
	double Travel = Ahead;
	if (Input.StopLeftSec >= 0.0) // Slowing evenly to rest
	{
		const double Left = FMath::Max(Input.StopLeftSec, 1.0e-3);
		const double Used = FMath::Min(Ahead, Left);
		Travel = Used * (1.0 - Used / (2.0 * Left));
	}
	const double Turned = FMath::Clamp(YawRate * Ahead, -40.0, 40.0);
	FVector Moved = FVector(Input.VelocityCmPerSec * Travel, 0.0).RotateAngleAxis(Turned * 0.5, FVector::UpVector);
	const FVector Local(Plan.PrintCm.X, Plan.PrintCm.Y, 0.0);
	const double Speed = Input.VelocityCmPerSec.Size();
	if (Speed > GTrailSpeed && Normal.Z > 0.5)
	{
		const double Rise =
		    -(Normal.X * Input.VelocityCmPerSec.X + Normal.Y * Input.VelocityCmPerSec.Y) / (Normal.Z * Speed);
		const double Further = FMath::Clamp(Rise * GUphillReachCm, 0.0, GMostUphillCm);
		Moved += FVector(Input.VelocityCmPerSec * (Further / Speed), 0.0);
	}
	return Input.RootCm + Moved + MurimHeroMath::YawQuat(Input.FacingYawDeg + Turned).RotateVector(Local);
}

FMurimHeroFeet::FHold FMurimHeroFeet::FindHold(const FVector& AimCm, double YawDeg, const IMurimHeroFloor& Floor) const
{
	FHold Hold;
	Hold.AtCm = AimCm;
	FVector Normal;
	if (!Floor.FindTop(AimCm, GFindUpCm, GFindDownCm, Hold.AtCm, Normal))
	{
		return Hold; // Past an edge. Keep the hero's own level
	}
	const FVector Along = MurimHeroMath::YawQuat(YawDeg).GetForwardVector();
	const double HeelBack = FMurimHeroRig::HeelToBallCm;
	const auto OffPlane = [&](const FVector& Offset, double& OutHigher)
	{
		FVector Top;
		FVector Ignored;
		const double Expected = Hold.AtCm.Z - (Offset.X * Normal.X + Offset.Y * Normal.Y) / FMath::Max(Normal.Z, 0.3);
		if (!Floor.FindTop(Hold.AtCm + Offset, GFindUpCm, GFindDownCm, Top, Ignored))
		{
			OutHigher = 0.0;
			return true;
		}
		OutHigher = Top.Z - Hold.AtCm.Z;
		return FMath::Abs(Top.Z - Expected) > GBrokenCm;
	};
	double ToeHigher = 0.0;
	double HeelHigher = 0.0;
	const double Toe = FMurimHeroRig::ToeAheadCm;
	const bool bToeOff = OffPlane(Along * Toe, ToeHigher);
	const bool bHeelOff = OffPlane(-Along * HeelBack, HeelHigher);
	Hold.bBroken = bToeOff || bHeelOff;
	Hold.Normal = Hold.bBroken || Normal.Z < 0.7 ? FVector::UpVector : Normal;
	if (!Hold.bBroken)
	{
		return Hold;
	}
	const FVector Shin = Hold.AtCm + FVector(0.0, 0.0, GRiserCm);
	double Shift = 0.0;
	if (ToeHigher > GRiserCm)
	{
		const double Want = Toe + 2.0;
		Shift = -(Want - Floor.ClearLength(Shin, Shin + Along * Want));
	}
	else if (HeelHigher > GRiserCm)
	{
		const double Want = HeelBack + 1.0;
		Shift = Want - Floor.ClearLength(Shin, Shin - Along * Want);
	}
	if (FMath::Abs(Shift) > 0.1)
	{
		FVector Moved;
		FVector Ignored;
		const FVector To = Hold.AtCm + Along * FMath::Clamp(Shift, -GMaxShiftCm, GMaxShiftCm);
		if (Floor.FindTop(To, GRiserCm, GRiserCm, Moved, Ignored))
		{
			Hold.AtCm = Moved;
		}
	}
	return Hold;
}

FMurimHeroFeet::FHold FMurimHeroFeet::KeepHold(FFoot& Foot, const FVector& AimCm, double YawDeg,
                                               const FMurimHeroFootPlan& Plan, const IMurimHeroFloor& Floor) const
{
	if (Foot.bHeld && FVector::Dist2D(AimCm, Foot.HeldAimCm) < GReaimCm)
	{
		return FHold{Foot.HeldCm, FVector::UpVector, true};
	}
	const FHold Hold = FindHold(AimCm, YawDeg, Floor);
	// On broken ground commit to one tread for the last part of the swing, so the foot does not hunt between two.
	Foot.bHeld = Hold.bBroken && (Plan.Swing > 0.45 || Plan.bPlant);
	Foot.HeldCm = Hold.AtCm;
	Foot.HeldAimCm = AimCm;
	return Hold;
}

void FMurimHeroFeet::MoveFoot(FFoot& Foot, const FHold& Hold, double YawDeg, double Earlier, double Now) const
{
	FMurimHeroFootGoal& Goal = Foot.Goal;
	const double Share = MurimHeroMath::StepShare(Earlier, Now);
	const bool bUp = Hold.AtCm.Z > Goal.Print.BallCm.Z;
	const double RiseShare = MurimHeroMath::StepShare(RiseCurve(Earlier, bUp), RiseCurve(Now, bUp));
	Goal.Print.BallCm.X += (Hold.AtCm.X - Goal.Print.BallCm.X) * Share;
	Goal.Print.BallCm.Y += (Hold.AtCm.Y - Goal.Print.BallCm.Y) * Share;
	Goal.Print.BallCm.Z += (Hold.AtCm.Z - Goal.Print.BallCm.Z) * RiseShare;
	Goal.Print.YawDeg = TurnTo(Goal.Print.YawDeg, YawDeg, Share);
	Goal.Normal = FMath::Lerp(Goal.Normal, Hold.Normal, Share).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
}

void FMurimHeroFeet::ClearGround(FFoot& Foot, const FVector& ToCm, const FMurimHeroFeetInput& Input,
                                 const IMurimHeroFloor& Floor) const
{
	FMurimHeroFootGoal& Goal = Foot.Goal;
	const FVector& At = Goal.Print.BallCm;
	const FVector Along = MurimHeroMath::YawQuat(Goal.Print.YawDeg).GetForwardVector();
	const auto TopAt = [&](const FVector& Probe)
	{
		FVector Top;
		FVector Ignored;
		const bool bFound = Floor.FindTop(FVector(Probe.X, Probe.Y, At.Z), GFindUpCm, 10.0, Top, Ignored);
		return bFound ? Top.Z : FMurimHeroFootGoal::NoGround;
	};
	const FVector Toes = Along * FMurimHeroRig::ToeAheadCm;
	const FVector Going = Input.Dt > 0.0 ? (At - Foot.BeforeCm) * (GSeeStepSec / Input.Dt) : FVector::ZeroVector;
	const FVector Soon = Going.GetClampedToMaxSize2D(GSeeStepCm);
	Goal.UnderToesCm = FMath::Max(TopAt(At), TopAt(At + Toes));
	Goal.UnderHeelCm = TopAt(At - Along * FMurimHeroRig::HeelToBallCm);
	// On the way down the foot is over the upper step for a while. That one counts too, not only what comes next.
	double Top = Goal.UnderToesCm;
	for (const FVector& Probe :
	     {At + Along * (FMurimHeroRig::ToeAheadCm + 3.0), FMath::Lerp(At, ToCm, 0.12), At + Soon, At + Soon + Toes})
	{
		Top = FMath::Max(Top, TopAt(Probe));
	}
	const double Need = Top > At.Z + 1.0 ? FMath::Max(0.0, Top + GClearOfStepCm - At.Z - Goal.LiftCm) : 0.0;
	double Off = Foot.ExtraLiftCm - Need;
	MurimHeroMath::DecaySpring(Off, Foot.ExtraLiftSpeed, Need > Foot.ExtraLiftCm ? 0.014 : 0.05, Input.Dt);
	Foot.ExtraLiftCm = FMath::Max(0.0, Need + Off);
}

/** Adds what the ground asks for. Whatever is still being eased in, the goal itself is never inside a step. */
void FMurimHeroFeet::RaiseOverGround(FFoot& Foot, double Share) const
{
	Foot.Goal.LiftCm =
	    FMath::Max(Foot.Goal.LiftCm + Foot.ExtraLiftCm * Share, Foot.Goal.UnderToesCm - Foot.Goal.Print.BallCm.Z);
}

void FMurimHeroFeet::StepSwing(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan,
                               const IMurimHeroFloor& Floor) const
{
	const bool bLeaves = Foot.Mode != EMode::Swing;
	Foot.bHurried = bNewSource || (Foot.bHurried && !bLeaves);
	Foot.bCommitted &= !bLeaves && !bNewSource;
	FHold Hold{Foot.Goal.LandCm, Foot.Goal.Normal, false};
	if (!Foot.bCommitted)
	{
		Foot.LandYawDeg = Input.FacingYawDeg + FMath::Clamp(YawRate * Plan.SecToStrike, -40.0, 40.0) + Plan.YawDeg;
		Hold = KeepHold(Foot, AimFor(Input, Plan, Foot.Goal.Normal), Foot.LandYawDeg, Plan, Floor);
		// By the time that is left, or by the height: a stride that stalls just before its strike has all but landed.
		Foot.bCommitted = Plan.SecToStrike < GSettledSec || (Plan.Swing > 0.95 && Plan.ArcCm < GStrikeCm);
	}
	const double BeforeCm = Foot.Goal.LiftCm;
	MoveFoot(Foot, Hold, Foot.LandYawDeg, Plan.EarlierSwing, Plan.Swing);
	LiftTo(Foot, Plan.ArcCm, Foot.Mode != EMode::Swing || bNewSource, Input.Dt);
	Foot.Mode = EMode::Swing;
	Foot.Goal.bPlanted = false;
	Foot.Goal.LandCm = Hold.AtCm;
	Foot.Goal.LandSec = Plan.SecToStrike;
	KeepClear(Foot, Plan.Swing, BeforeCm, Input.Dt);
	ClearGround(Foot, Hold.AtCm, Input, Floor);
	RaiseOverGround(Foot, FMath::Min(1.0, (1.0 - Plan.Swing) * 6.0));
	Foot.Goal.Load = MurimHeroMath::Ease((Plan.Swing - 0.35) / 0.5);
}

void FMurimHeroFeet::KeepClear(FFoot& Foot, double Swing, double BeforeCm, double Dt) const
{
	if (!Foot.bHurried && Swing < 0.5)
	{
		return;
	}
	const double MostCm = Foot.bHurried ? GMostClearCm : GLandingClearCm;
	const double ToGo = FVector::Dist2D(Foot.Goal.LandCm, Foot.Goal.Print.BallCm);
	const double Clear = FMath::Min3(ToGo * GClearPerCm, MostCm, BeforeCm + GHurryUpCmPerSec * Dt);
	Foot.Goal.LiftCm = Foot.ArcCm = FMath::Max(Foot.ArcCm, Clear);
}

void FMurimHeroFeet::LiftTo(FFoot& Foot, double ArcCm, bool bChanged, double Dt) const
{
	if (bChanged)
	{
		Foot.ArcOffsetCm = Foot.ArcCm - ArcCm;
		Foot.ArcOffsetSpeed = 0.0;
	}
	MurimHeroMath::DecaySpring(Foot.ArcOffsetCm, Foot.ArcOffsetSpeed, GLiftOffHalfLifeSec, Dt);
	Foot.ArcCm = FMath::Max(0.0, ArcCm + Foot.ArcOffsetCm);
	Foot.Goal.LiftCm = Foot.ArcCm;
}

void FMurimHeroFeet::BeginCatch(FFoot& Foot, const FVector& ToCm) const
{
	const double Far = FVector::Dist2D(Foot.Goal.Print.BallCm, ToCm);
	Foot.Mode = EMode::Catch;
	Foot.CatchSec = 0.0;
	Foot.CatchLength = FMath::Clamp(0.11 + Far / 450.0 + Foot.ArcCm / 200.0, 0.12, 0.26);
	Foot.CatchArcCm = FMath::Clamp(2.5 + Far * 0.12, 2.5, 9.0);
	if (Foot.ArcCm <= 0.0 && Far > GRestErrorCm)
	{
		Foot.CatchArcCm = FMath::Max(Foot.CatchArcCm, GLeastStepArcCm);
	}
	Foot.CatchFromCm = Foot.Goal.LiftCm;
	Foot.ExtraLiftCm = Foot.ExtraLiftSpeed = 0.0;
	Foot.Goal.bPlanted = false;
	Foot.bHeld = Foot.bCommitted = false;
}

void FMurimHeroFeet::StepCatch(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan,
                               const IMurimHeroFloor& Floor) const
{
	const double Earlier = Foot.CatchSec / Foot.CatchLength;
	Foot.CatchSec += Input.Dt;
	const double Now = FMath::Min(1.0, Foot.CatchSec / Foot.CatchLength);
	const double Yaw = Input.FacingYawDeg + Plan.YawDeg;
	Foot.Goal.Load = Now;
	if (Earlier < GCatchLands)
	{
		// Where the foot will belong when it lands. By then the body has moved on over it.
		FMurimHeroFootPlan Landing = Plan;
		Landing.SecToStrike = FMath::Max(Plan.SecToStrike, Foot.CatchLength * GCatchLands - Foot.CatchSec);
		Landing.PrintCm.X -=
		    Plan.bPlant ? Input.VelocityCmPerSec.Size() * (Landing.SecToStrike - Plan.SecToStrike) : 0.0;
		const FHold Hold = KeepHold(Foot, AimFor(Input, Landing, Foot.Goal.Normal), Yaw, Plan, Floor);
		MoveFoot(Foot, Hold, Yaw, MurimHeroMath::Ease(Earlier / GCatchLands), MurimHeroMath::Ease(Now / GCatchLands));
	}
	Foot.ArcCm = Foot.CatchArcCm * FMath::Sin(UE_DOUBLE_PI * Now) + Foot.CatchFromCm * (1.0 - MurimHeroMath::Ease(Now));
	Foot.Goal.LiftCm = Foot.ArcCm;
	ClearGround(Foot, Foot.Goal.Print.BallCm, Input, Floor);
	RaiseOverGround(Foot, FMath::Min(1.0, (1.0 - Now) * 6.0));
	if (Now >= 1.0)
	{
		Stand(Foot);
	}
}

void FMurimHeroFeet::Stand(FFoot& Foot) const
{
	Foot.Mode = EMode::Planted;
	Foot.bTrailing = false;
	Foot.Goal.bPlanted = true;
	Foot.Goal.LiftCm = Foot.ArcCm = 0.0;
	Foot.Goal.UnderToesCm = Foot.Goal.UnderHeelCm = FMurimHeroFootGoal::NoGround;
	Foot.Goal.Load = 1.0;
	Foot.ExtraLiftCm = Foot.ExtraLiftSpeed = 0.0;
	Foot.bHeld = false;
}

void FMurimHeroFeet::StepPlanted(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan) const
{
	const auto KeepWithin = [&Foot](double AboutDeg, double MostDeg)
	{
		const double Off = FRotator::NormalizeAxis(AboutDeg - Foot.Goal.Print.YawDeg);
		if (FMath::Abs(Off) > MostDeg)
		{
			Foot.Goal.Print.YawDeg = FRotator::NormalizeAxis(AboutDeg - FMath::Sign(Off) * MostDeg);
		}
	};
	KeepWithin(Input.FacingYawDeg + Plan.YawDeg, GPivotOnBallDeg);
	KeepWithin(Input.FacingYawDeg, GMostTwistDeg);
	Foot.Goal.StaySec = Plan.SecToLift;
}

void FMurimHeroFeet::StepAir(FFoot& Foot, const FMurimHeroFeetInput& Input, int32 Side) const
{
	Foot.Mode = EMode::Air;
	Foot.bTrailing = false;
	Foot.bHeld = false;
	Foot.Goal.bPlanted = false;
	Foot.Goal.Hold = FMath::Max(0.0, Foot.Goal.Hold - Input.Dt / GAirReleaseSec);
	Foot.Goal.Print.YawDeg += YawRate * Input.Dt;
	// Let go smoothly: travel with the body while the clip takes the leg back.
	Foot.Goal.Print.BallCm += FVector(Input.VelocityCmPerSec * Input.Dt, 0.0);
	if (Foot.Goal.Hold <= 0.0)
	{
		Foot.Goal.LiftCm = Foot.ArcCm = Foot.ExtraLiftCm = 0.0;
		Foot.Goal.Print = Input.PosedPrint[Side];
	}
}

void FMurimHeroFeet::Place(const FMurimHeroFeetInput& Input, const FMurimHeroScore& Score, const IMurimHeroFloor& Floor)
{
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimHeroFootPlan& Plan = Score.Feet[Side];
		const double Yaw = Input.FacingYawDeg + Plan.YawDeg;
		const FHold Hold = FindHold(AimFor(Input, Plan), Yaw, Floor);
		Feet[Side] = FFoot{};
		Feet[Side].Goal.Print.BallCm = Hold.AtCm;
		Feet[Side].Goal.Print.YawDeg = FRotator::NormalizeAxis(Yaw);
		Feet[Side].Goal.Normal = Hold.Normal;
		Feet[Side].Goal.Hold = Plan.bAir ? 0.0 : 1.0;
		Feet[Side].Goal.bPlanted = Plan.bPlant && !Plan.bAir;
		Feet[Side].Mode = Plan.bAir ? EMode::Air : EMode::Planted;
	}
	LastFacingDeg = Input.FacingYawDeg;
	YawRate = 0.0;
	bReady = true;
}

void FMurimHeroFeet::Correct(const FMurimHeroFeetInput& Input, const FMurimHeroScore& Score)
{
	if (!Score.bStanding || !Feet[0].Goal.bPlanted || !Feet[1].Goal.bPlanted)
	{
		return;
	}
	double Worst = 1.0;
	int32 Mover = INDEX_NONE;
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimHeroPrint& Print = Feet[Side].Goal.Print;
		const double Far = FVector::Dist2D(Print.BallCm, AimFor(Input, Score.Feet[Side])) / GRestErrorCm;
		const double Turned =
		    FMath::Abs(FRotator::NormalizeAxis(Input.FacingYawDeg + Score.Feet[Side].YawDeg - Print.YawDeg)) /
		    GRestErrorDeg;
		const double Error = FMath::Max(Far, Turned);
		if (Score.Feet[Side].bPlant && Error > Worst)
		{
			Worst = Error;
			Mover = Side;
		}
	}
	if (Mover != INDEX_NONE)
	{
		BeginCatch(Feet[Mover], AimFor(Input, Score.Feet[Mover]));
	}
}

void FMurimHeroFeet::Step(const FMurimHeroFeetInput& Input, const FMurimHeroScore& Score, const IMurimHeroFloor& Floor)
{
	if (Input.Dt <= 0.0 && bReady)
	{
		return;
	}
	if (!bReady)
	{
		Place(Input, Score, Floor);
		return;
	}
	YawRate = FRotator::NormalizeAxis(Input.FacingYawDeg - LastFacingDeg) / Input.Dt;
	LastFacingDeg = Input.FacingYawDeg;
	bNewSource = Score.bNewSource;
	Plans[0] = Score.Feet[0];
	Plans[1] = Score.Feet[1];
	StepFoot(Input, Score.Feet[0], 0, Floor);
	StepFoot(Input, Score.Feet[1], 1, Floor);
	Correct(Input, Score);
}

void FMurimHeroFeet::StepFoot(const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan, int32 Side,
                              const IMurimHeroFloor& Floor)
{
	FFoot& Foot = Feet[Side];
	Foot.BeforeCm = Foot.Goal.Print.BallCm;
	Foot.Goal.LandSec = -1.0;
	Foot.Goal.UnderToesCm = Foot.Goal.UnderHeelCm = FMurimHeroFootGoal::NoGround;
	if (Plan.bAir)
	{
		StepAir(Foot, Input, Side);
		return;
	}
	if (Foot.Mode == EMode::Air)
	{
		TouchDown(Foot, Input, Side, Floor);
	}
	Foot.Goal.Hold = FMath::Min(1.0, Foot.Goal.Hold + Input.Dt / GAirCatchSec);
	if (Foot.Mode == EMode::Catch && !Plan.bPlant && Plan.SecToStrike < GLandsAnywaySec)
	{
		StepCatch(Foot, Input, Plan, Floor); // Out of the air and all but down. No new swing for the last few frames
		return;
	}
	if (!Plan.bPlant)
	{
		Foot.bTrailing = false;
		StepSwing(Foot, Input, Plan, Floor);
		return;
	}
	const bool bLetGo = ShouldLetGo(Foot, Input, Side);
	if (Foot.bTrailing)
	{
		Trail(Foot, Input, Floor);
		return;
	}
	if (bLetGo || (Foot.Mode == EMode::Swing && !FinishStrike(Foot, Input, Side, Floor)))
	{
		const FVector Aim = AimFor(Input, Plan);
		const FVector Off = Aim - Input.RootCm;
		const FVector2D& Way = Input.VelocityCmPerSec;
		if (Way.Size() > GTrailSpeed && Off.X * Way.X + Off.Y * Way.Y < 0.0)
		{
			Trail(Foot, Input, Floor); // Its place is already behind her. Lift off early instead of reaching back
			return;
		}
		BeginCatch(Foot, Aim);
	}
	if (Foot.Mode == EMode::Planted)
	{
		StepPlanted(Foot, Input, Plan);
		return;
	}
	StepCatch(Foot, Input, Plan, Floor);
}

void FMurimHeroFeet::Trail(FFoot& Foot, const FMurimHeroFeetInput& Input, const IMurimHeroFloor& Floor) const
{
	// Up first, then along. A foot that is pulled forward before it is clear of the ground skids.
	Foot.TrailSec = Foot.bTrailing ? Foot.TrailSec + Input.Dt : Input.Dt;
	const double Along = 0.85 * MurimHeroMath::Ease(Foot.TrailSec / GStepLeadSec);
	Foot.Goal.Print.BallCm += FVector(Input.VelocityCmPerSec * (Input.Dt * Along), 0.0);
	Foot.ArcCm = GTrailLiftCm + (Foot.ArcCm - GTrailLiftCm) * FMath::Pow(0.5, Input.Dt / GTrailLiftHalfLifeSec);
	Foot.Goal.LiftCm = Foot.ArcCm;
	Foot.ArcOffsetCm = Foot.ArcOffsetSpeed = 0.0;
	Foot.Mode = EMode::Swing;
	Foot.Goal.bPlanted = false;
	Foot.Goal.Load = 0.0;
	Foot.bHeld = Foot.bCommitted = false;
	Foot.bTrailing = true;
	ClearGround(Foot, Foot.Goal.Print.BallCm, Input, Floor); // It goes on with the body, up to and over the next step
	RaiseOverGround(Foot, 1.0);
}

bool FMurimHeroFeet::WillRunOut(FFoot& Foot, const FMurimHeroFeetInput& Input, int32 Side) const
{
	const double Slack = Input.SlackCm[Side];
	const double Closing = (Foot.SlackCm - Slack) / Input.Dt;
	const bool bKnown = Foot.SlackCm > 0.0;
	Foot.SlackCm = Slack;
	if (!bKnown || Closing <= 0.0)
	{
		return false;
	}
	const double LeftSec = FMath::Max(0.0, Slack) / Closing;
	return LeftSec < GStepLeadSec && Foot.Goal.StaySec > LeftSec + GOutBeforeSec;
}

bool FMurimHeroFeet::ShouldLetGo(FFoot& Foot, const FMurimHeroFeetInput& Input, int32 Side) const
{
	if (Foot.Mode != EMode::Planted)
	{
		Foot.OutSec = Foot.SlackCm = 0.0;
		return false;
	}
	// The body is still coming over a leading foot. One it is leaving behind only gets further away.
	const FVector Off = Foot.Goal.Print.BallCm - Input.RootCm;
	const bool bBehind = Off.X * Input.VelocityCmPerSec.X + Off.Y * Input.VelocityCmPerSec.Y <= 0.0;
	const bool bWillRunOut = WillRunOut(Foot, Input, Side) && bBehind;
	if (!Input.bOutOfReach[Side])
	{
		Foot.OutSec = 0.0;
		return bWillRunOut;
	}
	Foot.OutSec += Input.Dt;
	return bBehind || Foot.OutSec > GReachGraceSec;
}

void FMurimHeroFeet::TouchDown(FFoot& Foot, const FMurimHeroFeetInput& Input, int32 Side,
                               const IMurimHeroFloor& Floor) const
{
	// Take the ground from where the leg really is.
	FMurimHeroPrint& Print = Foot.Goal.Print;
	Print = Input.PosedPrint[Side];
	Print.BallCm += FVector(Input.VelocityCmPerSec * Input.Dt, 0.0);
	const double Above = Print.BallCm.Z;
	const FHold Under = FindHold(FVector(Print.BallCm.X, Print.BallCm.Y, Input.RootCm.Z), Print.YawDeg, Floor);
	Print.BallCm.Z = Under.AtCm.Z;
	Foot.Goal.Normal = Under.Normal;
	Stand(Foot);
	Foot.ArcCm = Foot.Goal.LiftCm = FMath::Clamp(Above - Under.AtCm.Z, 0.0, 30.0);
	Foot.Goal.Load = 0.5;
	if (Foot.ArcCm > 0.5)
	{
		BeginCatch(Foot, Print.BallCm);
		Foot.CatchArcCm = 0.0;
		Foot.CatchLength = FMath::Clamp(0.02 + Foot.ArcCm / 350.0, 0.03, 0.09); // The floor arrives at once
	}
}

bool FMurimHeroFeet::FinishStrike(FFoot& Foot, const FMurimHeroFeetInput& Input, int32 Side,
                                  const IMurimHeroFloor& Floor) const
{
	const FMurimHeroFootPlan& Plan = Plans[Side];
	// The strike falls between two frames. Finish the last bit of the swing and stand.
	const FVector Aim = Foot.bCommitted ? Foot.Goal.LandCm
	                    : Foot.bHeld    ? Foot.HeldCm
	                                    : AimFor(Input, Plan, Foot.Goal.Normal);
	const double Yaw = Foot.bCommitted ? Foot.LandYawDeg : Input.FacingYawDeg + Plan.YawDeg;
	const double Speed = Input.VelocityCmPerSec.Size();
	const FVector& At = Foot.Goal.Print.BallCm;
	const double Far = FVector::Dist2D(Aim, At);
	const double Near = 8.0 + Speed * Input.Dt * 1.5;
	const bool bLow = Foot.Goal.LiftCm < GLowEnoughCm + Speed * Input.Dt * 0.6;
	const bool bOpen = Input.PosedPrint[Side].PitchDeg > -80.0; // Not still kicked up behind
	if (Far > GCommitCm || !bLow || !bOpen)
	{
		return false;
	}
	// She may have turned under the foot since it set off. It lands where it is instead of chasing the new place.
	const FVector To = Far > Near ? FMath::Lerp(At, Aim, Near / Far) : Aim;
	const double Turn = FMath::Clamp(FRotator::NormalizeAxis(Yaw - Foot.Goal.Print.YawDeg), -25.0, 25.0);
	const double LandYaw = Foot.Goal.Print.YawDeg + Turn;
	MoveFoot(Foot, KeepHold(Foot, To, LandYaw, Plan, Floor), LandYaw, 0.0, 1.0);
	Stand(Foot);
	return true;
}

bool FMurimHeroLegSolve::LeanToReach(const FMurimHeroLeg& Leg, const FVector& HipCm, const FVector& Normal,
                                     double ReachCm, FMurimHeroPrint& InOutPrint)
{
	constexpr double MaxHeelUpDeg = MostHeelUpDeg;
	const auto Within = [&](double PitchDeg)
	{
		FMurimHeroPrint Try = InOutPrint;
		Try.PitchDeg = PitchDeg;
		return FVector::Dist(HipCm, Leg.FootOf(Try, Normal).GetLocation()) <= ReachCm;
	};
	if (Within(InOutPrint.PitchDeg))
	{
		return true;
	}
	if (InOutPrint.PitchDeg <= MaxHeelUpDeg || !Within(MaxHeelUpDeg))
	{
		return false;
	}
	double Flat = InOutPrint.PitchDeg;
	double Up = MaxHeelUpDeg;
	for (int32 Halving = 0; Halving < 9; ++Halving)
	{
		const double Middle = 0.5 * (Flat + Up);
		(Within(Middle) ? Up : Flat) = Middle;
	}
	InOutPrint.PitchDeg = Up;
	return true;
}

void FMurimHeroLegSolve::Apply(const FMurimHeroRig& Rig, const FMurimHeroLeg& Leg, const FTransform& FootTarget,
                               const TArray<FTransform>& Local, TArray<FTransform>& InOutComponent)
{
	FTransform& Thigh = InOutComponent[Leg.Thigh];
	FTransform& Calf = InOutComponent[Leg.Calf];
	FTransform& Foot = InOutComponent[Leg.Foot];
	const FVector Hip = Thigh.GetLocation();
	const FVector OldThigh = (Calf.GetLocation() - Hip).GetSafeNormal();
	const FVector OldCalf = (Foot.GetLocation() - Calf.GetLocation()).GetSafeNormal();
	const FVector ThighHinge = Thigh.GetRotation().RotateVector(Leg.ThighHinge);
	const FVector CalfHinge = Calf.GetRotation().RotateVector(Leg.CalfHinge);

	const FVector ToFoot = FootTarget.GetLocation() - Hip;
	const FVector Along = ToFoot.GetSafeNormal(UE_SMALL_NUMBER, -FVector::UpVector);
	const double Reach =
	    FMath::Clamp(ToFoot.Size(), FMath::Abs(Leg.ThighCm - Leg.CalfCm) + 4.0, Leg.LengthCm() * 0.9995);
	// The knee bends about its hinge, turned a little toward the foot. The hinge lies across the body however the leg
	// swings, so unlike a direction for the knee to point in it never runs along the leg.
	const FQuat Flat = FootTarget.GetRotation() * Leg.FlatFromFoot.Inverse();
	const FVector FootSide = Flat.RotateVector(FVector::RightVector).GetSafeNormal2D();
	// Toes that point straight down say nothing about where the knee belongs. There yaw and roll are the same turn.
	const double Level = 1.0 - FMath::Square(Flat.GetForwardVector().Z);
	FVector Hinge = ThighHinge + FootSide * (0.35 * Level);
	Hinge = (Hinge - Along * FVector::DotProduct(Hinge, Along)).GetSafeNormal(UE_SMALL_NUMBER, ThighHinge);
	const FVector Bend = FVector::CrossProduct(Along, Hinge).GetSafeNormal();
	const double Down = (Leg.ThighCm * Leg.ThighCm - Leg.CalfCm * Leg.CalfCm + Reach * Reach) / (2.0 * Reach);
	const double Out = FMath::Sqrt(FMath::Max(0.0, Leg.ThighCm * Leg.ThighCm - Down * Down));
	const FVector Knee = Hip + Along * Down + Bend * Out;
	const FVector Ankle = Hip + Along * Reach;

	const auto Turn = [&Hinge](const FVector& OldDir, const FVector& OldHinge, const FVector& NewDir)
	{
		const FQuat From = FRotationMatrix::MakeFromXY(OldDir, OldHinge).ToQuat();
		const FQuat To = FRotationMatrix::MakeFromXY(NewDir, Hinge).ToQuat();
		return (To * From.Inverse()).GetNormalized();
	};
	Thigh.SetRotation((Turn(OldThigh, ThighHinge, (Knee - Hip).GetSafeNormal()) * Thigh.GetRotation()).GetNormalized());
	Calf.SetRotation((Turn(OldCalf, CalfHinge, (Ankle - Knee).GetSafeNormal()) * Calf.GetRotation()).GetNormalized());
	Calf.SetLocation(Knee);
	Foot.SetRotation(FootTarget.GetRotation());
	Foot.SetLocation(Ankle);
	for (const int32 Bone : Leg.Followers)
	{
		InOutComponent[Bone] = Local[Bone] * InOutComponent[Rig.Parents[Bone]];
	}
}
