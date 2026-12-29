#include "MurimHeroLocomotionModel.h"
#include "Math/UnrealMathUtility.h"
#include "MurimCoreMath.h"

namespace
{
constexpr double TinySec = 1.0e-9;
constexpr double LongAgoSec = 1.0e3;
constexpr double MaxStepSec = 0.25;
constexpr double DegToRad = 0.017453292519943295;

constexpr double RestTurnDegPerSec = 720.0; // On the spot, before the body has any speed to carry round
constexpr double HipsAsideDeg = 45.0; // Hips turned further than this from the way have to plant before they drive
constexpr double TurnSliceSec = 1.0 / 120.0; // Finest step while heading or stride changes with speed
constexpr int32 MaxSlices = 48;
constexpr double MaxHipsDegPerSec = 1200.0;  // Nothing turns the hips faster than this
constexpr double MaxStridesPerSec = 6.0;     // or moves the feet faster than this
constexpr double SettleStridesPerSec = 3.0;  // Standing already, a lifted foot still has to come down
constexpr double RestPivotSecPerTurn = 0.10; // A half turn from rest plants this long before it drives
constexpr double RestStepLengthCm = 30.0;    // The step length the first and last short steps shrink to
constexpr double BarelyLifted01 = 0.12;
constexpr double PivotCancelDeg = 75.0;     // The player has gone back to the old direction
constexpr double PivotFaceBrakeShare = 0.5; // The hips start round this far into the braking
constexpr double PivotFaceDriveShare = 0.3; // and are round this far into the drive
constexpr double SameSpeedCmPerSec = 2.0;
constexpr double SlowsInTurn = 0.4;  // Share of a walk's pace that a sharp turn costs for a moment
constexpr double EasyTurnDeg = 30.0; // Left to turn. Up to here she keeps her pace
constexpr double SharpTurnDeg = 90.0;
constexpr double SlowsForTurnPerSec = 3.0;
constexpr double LeavesTurnPerSec = 2.0;
constexpr double SameTreadShare = 0.08; // Smaller changes of a measured tread are noise
constexpr double ShortHopSec = 0.08;    // Leaving the ground for less than this needs no landing
constexpr double HeldShare = 0.4;       // Below this share of the wanted speed the way is blocked
constexpr double FreeShare = 0.6;
constexpr double HeldAfterSec = 0.10;
constexpr double WallGapCm = 4.0;       // She pulls up this far short of a wall
constexpr double WallRoomCm = 25.0;     // Nearer than this to a wall no step towards it is worth taking
constexpr double WallLeaveCm = 35.0;    // Once she stands there she wants this much for the next one
constexpr double WallAimDeg = 10.0;     // First she turns to face it
constexpr double WallKeepDeg = 25.0;    // Standing there she lets the key point this far aside before she moves again
constexpr double WallTurnMaxDeg = 80.0; // In the middle of a run she stops before she has come round
constexpr double WallTurnSpeed = 40.0;  // and then turns all but on the spot
constexpr double NoWallCm = 9.0e5;
constexpr double WallBesideMinDeg = 60.0; // Running along a wall she stops as well, and does not turn into it at speed
constexpr double RubsShare = 0.85;        // Above this it is a bump and no wall
constexpr double RubsAfterSec = 0.05;     // So is anything shorter
constexpr double RubPerSec = 5.0;         // Of the whole speed. Her steps grow shorter within one and not at once
constexpr double MostHurry = 1.15; // Where the wall ends she is at full speed at once, and her steps are still short
constexpr double MostShare = 1.05; // Of the wanted ground in one step. More is a push and no step
constexpr double AirTurnDegPerSec = 540.0;
constexpr double AirTurnMinSpeed = 60.0;

/** Values at rest and at the three set speeds, joined by straight lines. */
struct FSpeedCurve
{
	double Speeds[4];
	double Values[4];

	double At(double Speed) const
	{
		for (int32 Idx = 1; Idx < 4; ++Idx)
		{
			if (Speed <= Speeds[Idx])
			{
				const double Span = Speeds[Idx] - Speeds[Idx - 1];
				const double Alpha = Span > 1.0e-6 ? (Speed - Speeds[Idx - 1]) / Span : 1.0;
				return MurimCoreMath::Lerp(Values[Idx - 1], Values[Idx], MurimCoreMath::Clamp(Alpha, 0.0, 1.0));
			}
		}
		return Values[3];
	}
};

double NormalizeYaw(double YawDeg)
{
	return MurimCoreMath::ShortestAngleDeltaDeg(0.0, YawDeg);
}

double Length2D(const FMurimVec2& V)
{
	return FMath::Sqrt(V.X * V.X + V.Y * V.Y);
}

FMurimVec2 DirectionOf(double YawDeg)
{
	return MurimCoreMath::Normalize2D(MurimCoreMath::LutCosDeg(YawDeg), MurimCoreMath::LutSinDeg(YawDeg));
}

/** Straight distance between the ends of an arc, as a share of its length. */
double ChordShare(double TurnDeg)
{
	const double Rad = TurnDeg * DegToRad;
	return 1.0 - Rad * Rad / 24.0;
}

FMurimVec2 MoveTowards2D(const FMurimVec2& From, const FMurimVec2& To, double MaxDelta)
{
	const FMurimVec2 Gap{To.X - From.X, To.Y - From.Y};
	const double Distance = Length2D(Gap);
	if (Distance <= MaxDelta || Distance <= 1.0e-9)
	{
		return To;
	}
	const double Share = MaxDelta / Distance;
	return FMurimVec2{From.X + Gap.X * Share, From.Y + Gap.Y * Share};
}

/** In a run at a set speed, and near enough to facing it, that a wall ahead has to stop her before she is round. */
bool RunsAtWall(bool bSteady, double SpeedCmPerSec, double OffDeg)
{
	return bSteady && SpeedCmPerSec > 2.0 * WallTurnSpeed && OffDeg < WallTurnMaxDeg;
}

double RoomBefore(double WallAheadCm)
{
	return FMath::IsFinite(WallAheadCm) ? FMath::Max(0.0, WallAheadCm - WallGapCm) : NoWallCm;
}

/** Free way to a wall she has yet to come round to. */
struct FTurningRoom
{
	double GoesCm = 0.0; // The way she goes
	double KeyCm = 0.0;  // By the key alone
};

/** TurnDeg: how far she comes round in the step before her. */
FTurningRoom RoomWhileTurning(double RoomCm, double StopRoomCm, double OffDeg, double TurnDeg, bool bTurnsIn)
{
	if (OffDeg >= WallTurnMaxDeg)
	{
		return FTurningRoom{RoomCm, RoomCm};
	}
	// Not yet round, she comes nearer to the wall more slowly. In the step before her she comes round a little more.
	const double ThenDeg = FMath::Max(0.0, OffDeg - TurnDeg);
	const double KeyCm = RoomCm / MurimCoreMath::LutCosDeg(ThenDeg);
	// A key that points at it aslant makes that too much. All but round, the way she goes leads to the same wall.
	const double GoesCm = StopRoomCm * MurimCoreMath::LutCosDeg(OffDeg) / MurimCoreMath::LutCosDeg(ThenDeg);
	if (bTurnsIn && StopRoomCm < NoWallCm - WallGapCm && ThenDeg > 0.0)
	{
		// Two sweeps onto the same wall give its slant. Interpolate inverse
		// distance along the turn, as the dot product with its normal.
		const double Toward = MurimCoreMath::LutSinDeg(ThenDeg) / (StopRoomCm + WallGapCm) +
		                      MurimCoreMath::LutSinDeg(OffDeg - ThenDeg) / (RoomCm + WallGapCm);
		const double Across = MurimCoreMath::LutSinDeg(OffDeg) / FMath::Max(Toward, TinySec);
		return FTurningRoom{FMath::Max(0.0, Across - WallGapCm), KeyCm};
	}
	const bool bSameWall = OffDeg < WallBesideMinDeg || bTurnsIn;
	return FTurningRoom{bSameWall ? FMath::Min(KeyCm, GoesCm) : KeyCm, KeyCm};
}

/** How long the phase now beginning or going on has lasted. Last is the motion published before it. */
double PhaseAgeSec(EMurimHeroPhase Phase, const FMurimHeroMotion& Last, double PivotSec, double DeltaSeconds)
{
	if (Phase == EMurimHeroPhase::Pivot)
	{
		// One pivot can replace another without a change of phase. Keep the
		// published age at zero on the first frame of each, as for other phases.
		return FMath::Max(0.0, PivotSec - DeltaSeconds);
	}
	return Phase == Last.Phase ? Last.PhaseTimeSec + DeltaSeconds : 0.0;
}
} // namespace

double FMurimHeroLocomotionModel::FRamp::SpeedAt(double TimeSec) const
{
	if (TimeSec >= DurationSec || DurationSec <= TinySec)
	{
		return To;
	}
	const double Share = TimeSec / DurationSec;
	return MurimCoreMath::Lerp(From, To, bEased ? MurimCoreMath::Smoothstep01(Share) : Share);
}

double FMurimHeroLocomotionModel::FRamp::DistanceTo(double TimeSec) const
{
	if (DurationSec <= TinySec)
	{
		return To * TimeSec;
	}
	const double Inside = FMath::Min(TimeSec, DurationSec);
	const double Share = Inside / DurationSec;
	const double Gained = bEased ? Share * Share * Share * (1.0 - 0.5 * Share) : 0.5 * Share * Share;
	return From * Inside + (To - From) * DurationSec * Gained + To * (TimeSec - Inside);
}

FMurimHeroLocomotionModel::FMurimHeroLocomotionModel(const FMurimHeroMovementConfig& InConfig) : Config(InConfig) {}

void FMurimHeroLocomotionModel::Configure(const FMurimHeroMovementConfig& InConfig)
{
	Config = InConfig;
}

void FMurimHeroLocomotionModel::Reset(double InFacingYawDeg)
{
	const bool bWalk = Motion.bWalkToggled;
	*this = FMurimHeroLocomotionModel(Config);
	TravelYawDeg = FacingYawDeg = WantedYawDeg = NormalizeYaw(InFacingYawDeg);
	Motion.bWalkToggled = bWalk;
	Motion.FacingYawDeg = Motion.TorsoYawDeg = Motion.PivotFromYawDeg = FacingYawDeg;
}

// --- What the config means -----------------------------------------------------------------------------------------

double FMurimHeroLocomotionModel::GetJumpSpeedCmPerSec() const
{
	return 4.0 * Config.JumpHeightCm / FMath::Max(Config.JumpAirTimeSec, 0.05);
}

double FMurimHeroLocomotionModel::GetGravityCmPerSec2() const
{
	return 2.0 * GetJumpSpeedCmPerSec() / FMath::Max(Config.JumpAirTimeSec, 0.05);
}

double FMurimHeroLocomotionModel::FlatSpeed(EMurimHeroGait Gait) const
{
	switch (Gait)
	{
	case EMurimHeroGait::Walk:
		return Config.WalkSpeedCmPerSec;
	case EMurimHeroGait::Jog:
		return Config.JogSpeedCmPerSec;
	case EMurimHeroGait::Sprint:
		return Config.SprintSpeedCmPerSec;
	default:
		return 0.0;
	}
}

double FMurimHeroLocomotionModel::TreadsPerStep(EMurimHeroGait Gait) const
{
	return Gait == EMurimHeroGait::Walk  ? Config.StairWalkTreadsPerStep
	       : Gait == EMurimHeroGait::Jog ? Config.StairJogTreadsPerStep
	                                     : Config.StairSprintTreadsPerStep;
}

double FMurimHeroLocomotionModel::GetSetSpeedCmPerSec(EMurimHeroGait Gait) const
{
	const double Flat = FlatSpeed(Gait);
	if (!bStairs || Gait == EMurimHeroGait::Idle)
	{
		return Flat;
	}
	const double Steps = Gait == EMurimHeroGait::Walk  ? Config.StairWalkStepsPerSec
	                     : Gait == EMurimHeroGait::Jog ? Config.StairJogStepsPerSec
	                                                   : Config.StairSprintStepsPerSec;
	return FMath::Min(Flat, TreadsPerStep(Gait) * Steps * TreadCm);
}

double FMurimHeroLocomotionModel::StartRate(EMurimHeroGait Gait) const
{
	const double Seconds = Gait == EMurimHeroGait::Walk  ? Config.WalkStartSec
	                       : Gait == EMurimHeroGait::Jog ? Config.JogStartSec
	                                                     : Config.SprintStartSec;
	return FlatSpeed(Gait) / FMath::Max(Seconds, 0.01);
}

double FMurimHeroLocomotionModel::StopSeconds(double Speed) const
{
	const FSpeedCurve Curve{{0.0, Config.WalkSpeedCmPerSec, Config.JogSpeedCmPerSec, Config.SprintSpeedCmPerSec},
	                        {0.0, Config.WalkStopSec, Config.JogStopSec, Config.SprintStopSec}};
	return Curve.At(Speed);
}

double FMurimHeroLocomotionModel::TurnRate(double Speed) const
{
	const double AtRest = FMath::Max(RestTurnDegPerSec, Config.WalkTurnDegPerSec);
	// Only a walk comes round in slow steps. Setting off at a run she passes walking speed and does not wait there.
	const bool bRuns = WantedGait == EMurimHeroGait::Jog || WantedGait == EMurimHeroGait::Sprint;
	const double AtAWalk =
	    bRuns ? MurimCoreMath::Lerp(AtRest, Config.JogTurnDegPerSec, Config.WalkSpeedCmPerSec / Config.JogSpeedCmPerSec)
	          : Config.WalkTurnDegPerSec;
	const FSpeedCurve Curve{{0.0, Config.WalkSpeedCmPerSec, Config.JogSpeedCmPerSec, Config.SprintSpeedCmPerSec},
	                        {AtRest, AtAWalk, Config.JogTurnDegPerSec, Config.SprintTurnDegPerSec}};
	return Curve.At(Speed);
}

double FMurimHeroLocomotionModel::StepLengthCm(double Speed) const
{
	const FSpeedCurve Flat{{0.0, Config.WalkSpeedCmPerSec, Config.JogSpeedCmPerSec, Config.SprintSpeedCmPerSec},
	                       {RestStepLengthCm, Config.WalkSpeedCmPerSec / Config.WalkStepsPerSec,
	                        Config.JogSpeedCmPerSec / Config.JogStepsPerSec,
	                        Config.SprintSpeedCmPerSec / Config.SprintStepsPerSec}};
	const double FlatLength = Flat.At(Speed);
	if (StairBlend01 <= 0.0 || TreadCm <= 0.0)
	{
		return FlatLength;
	}
	const FSpeedCurve Stairs{{0.0, TreadCm * Config.StairWalkTreadsPerStep * Config.StairWalkStepsPerSec,
	                          TreadCm * Config.StairJogTreadsPerStep * Config.StairJogStepsPerSec,
	                          TreadCm * Config.StairSprintTreadsPerStep * Config.StairSprintStepsPerSec},
	                         {TreadCm, TreadCm * Config.StairWalkTreadsPerStep, TreadCm * Config.StairJogTreadsPerStep,
	                          TreadCm * Config.StairSprintTreadsPerStep}};
	return MurimCoreMath::Lerp(FlatLength, Stairs.At(Speed), MurimCoreMath::Smoothstep01(StairBlend01));
}

double FMurimHeroLocomotionModel::StrideForDistance(double DistanceCm, double Speed) const
{
	return DistanceCm / (2.0 * StepLengthCm(Speed));
}

// --- One step ------------------------------------------------------------------------------------------------------

const FMurimHeroMotion& FMurimHeroLocomotionModel::Step(double DeltaSeconds, const FMurimHeroIntent& Intent,
                                                        const FMurimHeroGround& Ground, double GoesOnCm)
{
	StepVelocity = StepTravelCm = FMurimVec2{};
	StepStride = 0.0;
	bJumpStarted = Motion.bJumpStarted = false;
	if (!FMath::IsFinite(DeltaSeconds) || DeltaSeconds <= TinySec)
	{
		return Motion;
	}
	const double StepSec = FMath::Min(DeltaSeconds, MaxStepSec);
	ReadIntent(Intent);
	ReadContact(Ground.bGrounded);
	const bool bKnown = GoesOnCm >= 0.0;
	StopRoomCm = bKnown ? FMath::Max(0.0, GoesOnCm - WallGapCm) : NoWallCm;
	ReadWall(Ground.WallAheadCm, StepSec);
	StopRoomCm = bKnown ? StopRoomCm : RoomCm;
	ReadStairs(Ground, StepSec);
	TryJump(StepSec);
	if (Drive == EDrive::Air)
	{
		StepAir(StepSec);
	}
	else
	{
		StepGround(StepSec);
	}
	StepTorso(StepSec);
	StepVelocity = FMurimVec2{StepTravelCm.X / DeltaSeconds, StepTravelCm.Y / DeltaSeconds};
	Publish(StepSec);
	JumpPressAgeSec += StepSec;
	return Motion;
}

void FMurimHeroLocomotionModel::ReadIntent(const FMurimHeroIntent& Intent)
{
	const bool bFinite = FMath::IsFinite(Intent.MoveDir.X) && FMath::IsFinite(Intent.MoveDir.Y);
	bWantsMove = bFinite && Length2D(Intent.MoveDir) > 0.1;
	if (bWantsMove)
	{
		WantedYawDeg = MurimCoreMath::Atan2Deg(Intent.MoveDir.Y, Intent.MoveDir.X);
	}
	WantedGait = !bWantsMove      ? EMurimHeroGait::Idle
	             : Intent.bSprint ? EMurimHeroGait::Sprint
	             : Intent.bWalk   ? EMurimHeroGait::Walk
	                              : EMurimHeroGait::Jog;
	Motion.bWalkToggled = Intent.bWalk;
	if (Intent.bJumpPressed)
	{
		JumpPressAgeSec = 0.0;
	}
}

void FMurimHeroLocomotionModel::ReadStairs(const FMurimHeroGround& Ground, double DeltaSeconds)
{
	const bool bUsable = FMath::IsFinite(Ground.TreadDepthCm) && Ground.TreadDepthCm >= Config.StairMinTreadCm * 0.5;
	bStairs = Ground.bGrounded && Ground.bStairs && bUsable;
	if (bStairs && FMath::Abs(Ground.TreadDepthCm - TreadCm) > SameTreadShare * FMath::Max(TreadCm, 1.0))
	{
		TreadCm = Ground.TreadDepthCm;
	}
	const double Change = DeltaSeconds / FMath::Max(Config.GaitChangeSec, 0.01);
	StairBlend01 = MurimCoreMath::MoveTowards(StairBlend01, bStairs ? 1.0 : 0.0, Change);
	Motion.RiseCm = bStairs ? Ground.RiseCm : 0.0;
}

void FMurimHeroLocomotionModel::ReadContact(bool bGrounded)
{
	const bool bLanded = bLandedInCommit;
	bLandedInCommit = false;
	if (bGrounded && Drive == EDrive::Air)
	{
		Land();
	}
	else if (bGrounded && bLanded)
	{
		ChooseDriveAfterLanding(); // Again, with the keys of this step
	}
	else if (!bGrounded && Drive != EDrive::Air)
	{
		LeaveGround(false);
	}
}

/** The way an ordinary stop takes, begun one step from now. */
double FMurimHeroLocomotionModel::StoppingCm(double DeltaSeconds) const
{
	const double Next = FMath::Max(SpeedCmPerSec, Ramp.SpeedAt(Ramp.ElapsedSec + DeltaSeconds));
	return Next * (0.5 * StopSeconds(Next) + DeltaSeconds);
}

/**
 * Too near to come round to it at speed. The room counts straight to the wall, however little she nears it so far. A
 * stop that has begun for it goes on to its end. So does a turn: she decides once, or the length of a step would.
 */
bool FMurimHeroLocomotionModel::StopsBesideWall(double OffDeg)
{
	const bool bBeside =
	    bWantsMove && OffDeg > WallBesideMinDeg && OffDeg < Config.PivotMinAngleDeg && RoomCm < NoWallCm;
	bTurnsIn &= bBeside && Drive == EDrive::Steady;
	if (Drive == EDrive::Stop)
	{
		return bBeside && bAtWall && RoomCm < BesideCm;
	}
	const bool bRuns = SpeedCmPerSec > 2.0 * WallTurnSpeed && (Drive == EDrive::Start || Drive == EDrive::Steady);
	if (!bBeside || !bRuns || bTurnsIn)
	{
		return false;
	}
	BesideCm = FMath::Max(WallRoomCm, 0.5 * SpeedCmPerSec * StopSeconds(SpeedCmPerSec));
	bTurnsIn = Drive == EDrive::Steady && RoomCm >= BesideCm;
	return RoomCm < BesideCm;
}

/** How far from the key she still faces or goes, whichever is more. */
double FMurimHeroLocomotionModel::OffKeyDeg() const
{
	return FMath::Max(FMath::Abs(MurimCoreMath::ShortestAngleDeltaDeg(FacingYawDeg, WantedYawDeg)),
	                  FMath::Abs(MurimCoreMath::ShortestAngleDeltaDeg(TravelYawDeg, WantedYawDeg)));
}

/** With less room than this she stops for the wall, or stays there. */
double FMurimHeroLocomotionModel::NeedsCm(double NearCm, bool bCameRound, double DeltaSeconds) const
{
	if (bAtWall)
	{
		// The stop itself goes on to its end unless the wall gets further away, which only another key can do.
		const double Leaves = WallLeaveCm + Ramp.DistanceTo(Ramp.DurationSec) - Ramp.DistanceTo(Ramp.ElapsedSec);
		return Drive == EDrive::Stop ? FMath::Max(Leaves, StoppedAtCm + 1.0) : Leaves;
	}
	return SpeedCmPerSec > 0.0 && !bCameRound ? StoppingCm(DeltaSeconds) : NearCm; // Too late one step from now?
}

/** Pivoting on a foot, or in the air, she cannot stop for it. */
bool FMurimHeroLocomotionModel::MayStopForWall() const
{
	return bWantsMove && Drive != EDrive::Air && (Drive != EDrive::Pivot || Pivot.bDriving);
}

void FMurimHeroLocomotionModel::ReadWall(double WallAheadCm, double DeltaSeconds)
{
	RoomCm = RoomBefore(WallAheadCm);
	const double OffDeg = OffKeyDeg();
	const bool bAimed = OffDeg <= (bFacesWall ? WallKeepDeg : WallAimDeg);
	const bool bBeside = StopsBesideWall(OffDeg);
	const bool bRuns = bBeside || RunsAtWall(Drive == EDrive::Steady, SpeedCmPerSec, OffDeg);
	const bool bStops = Drive == EDrive::Stop && bAtWall;
	const bool bCameRound = bTurnsAtWall; // On the spot, so she does not set off now that she faces it
	bStoodBeside &= bWantsMove && RoomCm < WallLeaveCm;
	bStoodBeside |= bBeside;
	const double NearCm = bStoodBeside ? WallLeaveCm : WallRoomCm;
	bTurnsAtWall = !bAimed && RoomCm < NearCm;
	if (!MayStopForWall() || !(bAimed || bRuns || bStops))
	{
		bAtWall = bFacesWall = false;
		return;
	}
	const double TurnDeg = TurnRate(SpeedCmPerSec) * DeltaSeconds;
	const FTurningRoom Room = RoomWhileTurning(RoomCm, StopRoomCm, OffDeg, TurnDeg, bTurnsIn);
	RoomCm = Room.GoesCm;
	const bool bWasAtWall = bAtWall;
	bAtWall = bBeside || RoomCm < NeedsCm(NearCm, bCameRound, DeltaSeconds);
	StoppedAtCm = bWasAtWall ? StoppedAtCm : Room.KeyCm;
	bFacesWall = bAtWall && bAimed;
	if (bAtWall)
	{
		bWantsMove = false;
		WantedGait = EMurimHeroGait::Idle;
	}
}

void FMurimHeroLocomotionModel::LeaveGround(bool bJumped)
{
	if (Drive != EDrive::Air)
	{
		const FMurimVec2 Direction = DirectionOf(TravelYawDeg);
		EndWalkTurn();
		AirVelocity = FMurimVec2{Direction.X * SpeedCmPerSec, Direction.Y * SpeedCmPerSec};
		TakeOffSpeed = SpeedCmPerSec;
		if (!bJumped)
		{
			VerticalCmPerSec = FMath::Min(Motion.VerticalCmPerSec, 0.0);
		}
	}
	Drive = EDrive::Air;
	AirTimeSec = 0.0;
	bJumpUsed = bJumped;
	bSettling = bHeld = false;
	HeldSec = 0.0;
}

void FMurimHeroLocomotionModel::Land()
{
	LandSpeedCmPerSec = FMath::Max(0.0, -VerticalCmPerSec);
	LandTimeSec = (bJumpUsed || AirTimeSec > ShortHopSec) ? 0.0 : LongAgoSec;
	LastAirTimeSec = AirTimeSec;
	VerticalCmPerSec = 0.0;
	bJumpUsed = false;
	SpeedCmPerSec = Length2D(AirVelocity);
	if (SpeedCmPerSec > 20.0)
	{
		TravelYawDeg = MurimCoreMath::Atan2Deg(AirVelocity.Y, AirVelocity.X);
	}
	else
	{
		SpeedCmPerSec = 0.0;
		TravelYawDeg = FacingYawDeg;
	}
	// The feet come down on the next strike of the stride they left with.
	bPlantLeft = Stride01 <= 0.0 || Stride01 > 0.5;
	Stride01 = bPlantLeft ? 0.0 : 0.5;
	SetRamp(SpeedCmPerSec, SpeedCmPerSec, 0.0, false);
	ChooseDriveAfterLanding();
}

void FMurimHeroLocomotionModel::ChooseDriveAfterLanding()
{
	// A slow landing starts again from the speed it has. A fast one eases into the set speed.
	Drive = SpeedCmPerSec > 0.5 * GetSetSpeedCmPerSec(WantedGait) ? EDrive::Steady : EDrive::Rest;
}

void FMurimHeroLocomotionModel::TryJump(double DeltaSeconds)
{
	const bool bInAir = Drive == EDrive::Air;
	// A landing or an edge is noticed up to one step late, so the windows grow by that step and never shrink.
	const bool bPressed = JumpPressAgeSec <= Config.JumpBufferSec + DeltaSeconds + TinySec;
	const bool bCoyote = !bJumpUsed && AirTimeSec <= Config.JumpCoyoteSec + DeltaSeconds + TinySec;
	if (!bPressed || (bInAir && !bCoyote))
	{
		return;
	}
	LeaveGround(true);
	VerticalCmPerSec = GetJumpSpeedCmPerSec();
	JumpPressAgeSec = LongAgoSec;
	LandTimeSec = LongAgoSec;
	bJumpStarted = true;
}

// --- Choosing what the legs do -------------------------------------------------------------------------------------

void FMurimHeroLocomotionModel::SetRamp(double From, double To, double DurationSec, bool bEased)
{
	Ramp = FRamp{From, To, FMath::Max(DurationSec, 0.0), 0.0, bEased};
}

bool FMurimHeroLocomotionModel::AreHipsAside() const
{
	return FMath::Abs(MurimCoreMath::ShortestAngleDeltaDeg(TravelYawDeg, FacingYawDeg)) > HipsAsideDeg;
}

bool FMurimHeroLocomotionModel::NeedsPivot() const
{
	if (Drive == EDrive::Stop && AreHipsAside())
	{
		return true; // Stopped in the middle of a pivot
	}
	return WantedGait >= EMurimHeroGait::Jog &&
	       FMath::Abs(MurimCoreMath::ShortestAngleDeltaDeg(TravelYawDeg, WantedYawDeg)) >= Config.PivotMinAngleDeg;
}

void FMurimHeroLocomotionModel::DecideDrive()
{
	if (!bWantsMove)
	{
		if (Drive != EDrive::Stop && Drive != EDrive::Rest)
		{
			BeginStop();
		}
		else if (Drive == EDrive::Rest && SpeedCmPerSec > 0.0)
		{
			BeginStop();
		}
		return;
	}
	LastGait = WantedGait;
	if (Drive == EDrive::Pivot && !Pivot.bDriving)
	{
		AimPivot();
		return;
	}
	const double Target = FMath::Min(GetSetSpeedCmPerSec(WantedGait), bTurnsAtWall ? WallTurnSpeed : 1.0e6);
	if (NeedsPivot())
	{
		BeginPivot();
	}
	else if (Drive == EDrive::Rest || Drive == EDrive::Stop)
	{
		BeginStart(Target);
	}
	else if (FMath::Abs(Target - Ramp.To) > SameSpeedCmPerSec)
	{
		Retarget(Target);
	}
}

void FMurimHeroLocomotionModel::BeginStart(double TargetSpeed)
{
	EndWalkTurn();
	bSettling = false;
	if (SpeedCmPerSec < 1.0)
	{
		TravelYawDeg = FacingYawDeg;
	}
	Drive = EDrive::Start;
	SetRamp(SpeedCmPerSec, TargetSpeed, (TargetSpeed - SpeedCmPerSec) / StartRate(WantedGait), false);
	if (SpeedCmPerSec >= TargetSpeed - SameSpeedCmPerSec)
	{
		Drive = EDrive::Steady;
		SetRamp(SpeedCmPerSec, TargetSpeed, Config.GaitChangeSec, true);
	}
}

void FMurimHeroLocomotionModel::Retarget(double TargetSpeed)
{
	EndWalkTurn();
	const bool bDriving = Drive == EDrive::Start || Drive == EDrive::Pivot;
	if (!bDriving)
	{
		SetRamp(SpeedCmPerSec, TargetSpeed, Config.GaitChangeSec, true);
		return;
	}
	if (TargetSpeed <= SpeedCmPerSec)
	{
		BeginStart(TargetSpeed);
		return;
	}
	SetRamp(SpeedCmPerSec, TargetSpeed, (TargetSpeed - SpeedCmPerSec) / StartRate(WantedGait), false);
	if (Drive == EDrive::Pivot)
	{
		Pivot.DriveSec = Pivot.TimeSec - Pivot.BrakeSec - Pivot.HoldSec + Ramp.DurationSec;
	}
}

void FMurimHeroLocomotionModel::BeginStop()
{
	EndWalkTurn();
	if (SpeedCmPerSec <= 1.0e-6)
	{
		Drive = EDrive::Rest;
		SpeedCmPerSec = 0.0;
		SetRamp(0.0, 0.0, 0.0, false);
		TravelYawDeg = FacingYawDeg;
		return;
	}
	Drive = EDrive::Stop;
	SetRamp(SpeedCmPerSec, 0.0, FMath::Min(StopSeconds(SpeedCmPerSec), 2.0 * StopRoomCm / SpeedCmPerSec), false);
	PlanSettle();
}

void FMurimHeroLocomotionModel::BeginPivot()
{
	EndWalkTurn();
	const double TurnDeg = MurimCoreMath::ShortestAngleDeltaDeg(FacingYawDeg, WantedYawDeg);
	const double FullHold = FMath::Max(0.0, Config.SprintReverseSec - Config.SprintStopSec - Config.SprintStartSec);
	const double RestHold = FMath::Max(FullHold, RestPivotSecPerTurn * FMath::Abs(TurnDeg) / 180.0);
	const double Moving = MurimCoreMath::Clamp(SpeedCmPerSec / Config.JogSpeedCmPerSec, 0.0, 1.0);

	bHeld = false;
	Pivot = FPivot{};
	Pivot.FromYawDeg = FacingYawDeg;
	Pivot.AimYawDeg = WantedYawDeg;
	Pivot.BrakeSec = StopSeconds(SpeedCmPerSec);
	Pivot.HoldSec = MurimCoreMath::Lerp(RestHold, FullHold, Moving);
	Pivot.DriveSec = GetSetSpeedCmPerSec(WantedGait) / StartRate(WantedGait);
	Drive = EDrive::Pivot;
	SetRamp(SpeedCmPerSec, 0.0, Pivot.BrakeSec, false);
	PlanSettle();
	// Keep the short way back if she has not finished the preceding turn.
	// Only a true half-turn needs the planted foot to decide the side.
	Pivot.TurnSign = FMath::Abs(TurnDeg) > 179.0 ? (bPlantLeft ? 1.0 : -1.0) : (TurnDeg < 0.0 ? -1.0 : 1.0);
}

void FMurimHeroLocomotionModel::AimPivot()
{
	const double BackDeg = FMath::Abs(MurimCoreMath::ShortestAngleDeltaDeg(TravelYawDeg, WantedYawDeg));
	if (BackDeg < PivotCancelDeg && !AreHipsAside())
	{
		BeginStart(GetSetSpeedCmPerSec(WantedGait));
		return;
	}
	Pivot.AimYawDeg = WantedYawDeg;
}

void FMurimHeroLocomotionModel::BeginPivotDrive()
{
	Pivot.bDriving = true;
	TravelYawDeg = Pivot.AimYawDeg;
	const double Target = GetSetSpeedCmPerSec(WantedGait);
	SetRamp(0.0, Target, Target / StartRate(WantedGait), false);
	Pivot.DriveSec = Ramp.DurationSec;
	Pivot.TimeSec = Pivot.BrakeSec + Pivot.HoldSec;
	bSettling = false;
}

/** Fits the last short steps to the braking distance, so that a foot comes down exactly as the body stops. */
void FMurimHeroLocomotionModel::PlanSettle()
{
	const double Distance = Ramp.DistanceTo(Ramp.DurationSec);
	const double Natural = StrideForDistance(Distance, 0.5 * SpeedCmPerSec);
	const double SinceStrike = Stride01 < 0.5 ? Stride01 : Stride01 - 0.5;
	// A foot that has hardly left the ground goes back. Otherwise it lands on the strike the distance comes closest to.
	double Advance = SinceStrike < BarelyLifted01 ? -SinceStrike : 0.5 - SinceStrike;
	for (double Next = 0.5 - SinceStrike; FMath::Abs(Next - Natural) < FMath::Abs(Advance - Natural); Next += 0.5)
	{
		Advance = Next;
	}
	const double Strike = Stride01 + Advance;
	SettleStride01 = (Strike > 0.25 && Strike < 0.75) || Strike > 1.25 ? 0.5 : 0.0;
	SettlePerCm = Distance > 1.0e-3 ? Advance / Distance : 0.0;
	bPlantLeft = SettleStride01 < 0.25;
	bSettling = true;
}

// --- Moving over the ground ----------------------------------------------------------------------------------------

void FMurimHeroLocomotionModel::StepGround(double DeltaSeconds)
{
	if (bHeld && !NeedsPivot())
	{
		// Lean on whatever is in the way with one short push a step. It gives, or the hero stands.
		Drive = EDrive::Rest;
		SpeedCmPerSec = 0.0;
	}
	DecideDrive();
	double Remaining = DeltaSeconds;
	for (int32 Slice = 0; Slice < MaxSlices && Remaining > TinySec; ++Slice)
	{
		const double Seconds = SliceSeconds(Remaining);
		Integrate(Seconds);
		FinishSlice();
		Remaining -= Seconds;
	}
	LandTimeSec += DeltaSeconds;
}

/** Splits a step where the speed or the direction changes its rule, so the result does not depend on the step. */
double FMurimHeroLocomotionModel::SliceSeconds(double RemainingSec) const
{
	// A changing step length and the point at which a pivot can be cancelled both depend on the slice.
	const double RampLeft = Ramp.GetRemainingSec();
	const bool bChangesPace = RampLeft > TinySec || TurnPace < 1.0 || Drive == EDrive::Pivot;
	double Seconds = bChangesPace ? FMath::Min(RemainingSec, TurnSliceSec) : RemainingSec;
	if (RampLeft > TinySec)
	{
		Seconds = FMath::Min(Seconds, RampLeft);
	}
	if (Drive == EDrive::Pivot && !Pivot.bDriving)
	{
		const double ToDrive = Pivot.BrakeSec + Pivot.HoldSec - Pivot.TimeSec;
		return ToDrive > TinySec ? FMath::Min(Seconds, ToDrive) : Seconds;
	}
	if (bWantsMove && Drive != EDrive::Rest && Drive != EDrive::Stop)
	{
		const double TurnSec =
		    FMath::Abs(MurimCoreMath::ShortestAngleDeltaDeg(TravelYawDeg, WantedYawDeg)) / TurnRate(SpeedCmPerSec);
		if (TurnSec > 1.0e-6)
		{
			Seconds = FMath::Min(Seconds, TurnSec);
			Seconds = TurnsAtAWalk() ? FMath::Min(Seconds, TurnSliceSec) : Seconds;
		}
	}
	return Seconds;
}

bool FMurimHeroLocomotionModel::TurnsAtAWalk() const
{
	// Steady also covers the ease from a jog or sprint. Never brake a second time on top of that ramp.
	return bWantsMove && Drive == EDrive::Steady && WantedGait == EMurimHeroGait::Walk && !bStairs &&
	       Ramp.GetRemainingSec() <= TinySec;
}

/** A new drive starts at the speed she actually had. Carrying the multiplier would also scale the new ramp. */
void FMurimHeroLocomotionModel::EndWalkTurn()
{
	SpeedCmPerSec *= TurnPace;
	TurnPace = 1.0;
}

/** Nobody walks round a sharp corner at full pace. The turn itself starts at once, only the way ahead gets shorter. */
void FMurimHeroLocomotionModel::StepTurnPace(double DeltaSeconds)
{
	double Wanted = 1.0;
	if (TurnsAtAWalk())
	{
		const double LeftDeg = FMath::Abs(MurimCoreMath::ShortestAngleDeltaDeg(TravelYawDeg, WantedYawDeg));
		Wanted -= SlowsInTurn * MurimCoreMath::Smoothstep01((LeftDeg - EasyTurnDeg) / (SharpTurnDeg - EasyTurnDeg));
	}
	const double PerSec = Wanted < TurnPace ? SlowsForTurnPerSec : LeavesTurnPerSec;
	TurnPace = MurimCoreMath::MoveTowards(TurnPace, Wanted, PerSec * DeltaSeconds);
}

void FMurimHeroLocomotionModel::Integrate(double DeltaSeconds)
{
	const double ByRamp = Ramp.DistanceTo(Ramp.ElapsedSec + DeltaSeconds) - Ramp.DistanceTo(Ramp.ElapsedSec);
	const double PaceBefore = TurnPace;
	StepTurnPace(DeltaSeconds);
	const double Distance = ByRamp * 0.5 * (PaceBefore + TurnPace);
	const double FromYaw = TravelYawDeg;
	TurnLegs(DeltaSeconds);
	const double Turned = MurimCoreMath::ShortestAngleDeltaDeg(FromYaw, TravelYawDeg);
	const FMurimVec2 Along = DirectionOf(FromYaw + 0.5 * Turned);
	const double Chord = Distance * ChordShare(Turned);
	StepTravelCm.X += Along.X * Chord;
	StepTravelCm.Y += Along.Y * Chord;
	StepStride += bSettling ? ByRamp * SettlePerCm : StrideForDistance(Distance, Distance / DeltaSeconds);

	Ramp.ElapsedSec += DeltaSeconds;
	SpeedCmPerSec = Ramp.GetSpeed();
	if (Drive == EDrive::Pivot)
	{
		Pivot.TimeSec += DeltaSeconds;
	}
}

void FMurimHeroLocomotionModel::FinishSlice()
{
	const bool bRampDone = Ramp.GetRemainingSec() <= TinySec;
	if (Drive == EDrive::Stop && bRampDone)
	{
		Drive = EDrive::Rest;
		SpeedCmPerSec = 0.0;
		TravelYawDeg = FacingYawDeg;
	}
	else if (Drive == EDrive::Pivot && !Pivot.bDriving)
	{
		if (Pivot.TimeSec >= Pivot.BrakeSec + Pivot.HoldSec - TinySec)
		{
			BeginPivotDrive();
		}
		else
		{
			// A player who turned back while the hips were aside can drive again as soon as they are aligned.
			AimPivot();
		}
	}
	else if ((Drive == EDrive::Start || Drive == EDrive::Pivot) && bRampDone && Ramp.To > 0.0)
	{
		Drive = EDrive::Steady;
	}
}

void FMurimHeroLocomotionModel::TurnLegs(double DeltaSeconds)
{
	if (Drive == EDrive::Rest || Drive == EDrive::Stop)
	{
		return;
	}
	const bool bBraking = Drive == EDrive::Pivot && !Pivot.bDriving;
	const double OffsetDeg = MurimCoreMath::ShortestAngleDeltaDeg(TravelYawDeg, FacingYawDeg);
	if (!bBraking)
	{
		const double Gap = MurimCoreMath::ShortestAngleDeltaDeg(TravelYawDeg, WantedYawDeg);
		TravelYawDeg =
		    NormalizeYaw(TravelYawDeg + MurimCoreMath::MoveTowards(0.0, Gap, TurnRate(SpeedCmPerSec) * DeltaSeconds));
	}
	const double HipsYawDeg =
	    Drive == EDrive::Pivot
	        ? PivotHipsYaw(Pivot.TimeSec + DeltaSeconds)
	        : TravelYawDeg + MurimCoreMath::MoveTowards(OffsetDeg, 0.0, RestTurnDegPerSec * DeltaSeconds);
	// A new aim halfway through a pivot changes where the hips go, never where they are.
	const double Turn = MurimCoreMath::ShortestAngleDeltaDeg(FacingYawDeg, HipsYawDeg);
	// The shorter jog stop can leave her facing backwards before the
	// player has finished a cut. Let the fastest part wait for push-off.
	// A longer sprint step needs the full turn to clear the support.
	constexpr double JogBrakeDegPerSec = 900.0;
	double MaxRate = MaxHipsDegPerSec;
	if (bBraking)
	{
		const double Span = FMath::Max(1.0, Config.SprintSpeedCmPerSec - Config.JogSpeedCmPerSec);
		const double Fast = FMath::Clamp((Ramp.From - Config.JogSpeedCmPerSec) / Span, 0.0, 1.0);
		MaxRate = FMath::Lerp(JogBrakeDegPerSec, MaxHipsDegPerSec, Fast);
	}
	double Change = MurimCoreMath::MoveTowards(0.0, Turn, MaxRate * DeltaSeconds);
	if (Drive == EDrive::Pivot && DeltaSeconds > TinySec)
	{
		// A new aim can send the hips straight from full speed one way to
		// full speed the other. Take the turn out of the planted leg first.
		constexpr double MaxAccelDegPerSec2 = 40000.0;
		Pivot.HipRateDegPerSec = MurimCoreMath::MoveTowards(Pivot.HipRateDegPerSec, Change / DeltaSeconds,
		                                                    MaxAccelDegPerSec2 * DeltaSeconds);
		const double Carried = Pivot.HipRateDegPerSec * DeltaSeconds;
		Change = Carried * Turn < 0.0 || FMath::Abs(Carried) < FMath::Abs(Turn) ? Carried : Turn;
		Pivot.TurnedDeg += Change;
	}
	FacingYawDeg = NormalizeYaw(FacingYawDeg + Change);
}

/** Judge a new request from the way she faces now. Close to a half-turn
 *  the planted foot breaks the tie for the torso and the hips together. */
double FMurimHeroLocomotionModel::PivotGapDeg(double AimYawDeg) const
{
	constexpr double ContinueDeg = 150.0;
	const double Gap = MurimCoreMath::ShortestAngleDeltaDeg(FacingYawDeg, AimYawDeg);
	return Gap * Pivot.TurnSign < -ContinueDeg ? Gap + 360.0 * Pivot.TurnSign : Gap;
}

/** Where the hips should be this long into the pivot. */
double FMurimHeroLocomotionModel::PivotHipsYaw(double TimeSec) const
{
	const double From = PivotFaceBrakeShare * Pivot.BrakeSec;
	const double To = Pivot.BrakeSec + Pivot.HoldSec + PivotFaceDriveShare * Pivot.DriveSec;
	const double Share = MurimCoreMath::Smoothstep01((TimeSec - From) / FMath::Max(To - From, 0.01));
	const double AimYawDeg = Pivot.bDriving ? TravelYawDeg : Pivot.AimYawDeg;
	return Pivot.FromYawDeg + (Pivot.TurnedDeg + PivotGapDeg(AimYawDeg)) * Share;
}

void FMurimHeroLocomotionModel::StepTorso(double DeltaSeconds)
{
	const bool bTurning = bWantsMove && !bHeld;
	const double Gap = bTurning ? MurimCoreMath::ShortestAngleDeltaDeg(FacingYawDeg, WantedYawDeg) : 0.0;
	const double Reach = FMath::Min(Config.TorsoLeadMaxDeg, TurnRate(SpeedCmPerSec) * Config.TorsoLeadSec);
	TurnLeftDeg = Drive == EDrive::Pivot && bTurning ? PivotGapDeg(WantedYawDeg) : Gap;
	const double Lead = MurimCoreMath::Clamp(TurnLeftDeg, -Reach, Reach);
	const double Rate = Config.TorsoLeadMaxDeg / FMath::Max(Config.TorsoLeadSec, 0.01);
	TorsoLeadDeg = MurimCoreMath::MoveTowards(TorsoLeadDeg, Lead, Rate * DeltaSeconds);
}

// --- In the air ----------------------------------------------------------------------------------------------------

void FMurimHeroLocomotionModel::StepAir(double DeltaSeconds)
{
	const FMurimVec2 Before = AirVelocity;
	if (bWantsMove)
	{
		const FMurimVec2 Direction = DirectionOf(WantedYawDeg);
		const double Wanted = FMath::Max(TakeOffSpeed, FlatSpeed(WantedGait));
		AirVelocity = MoveTowards2D(AirVelocity, FMurimVec2{Direction.X * Wanted, Direction.Y * Wanted},
		                            Config.AirControlCmPerSec2 * DeltaSeconds);
		LastGait = WantedGait;
	}
	StepTravelCm.X = 0.5 * (Before.X + AirVelocity.X) * DeltaSeconds;
	StepTravelCm.Y = 0.5 * (Before.Y + AirVelocity.Y) * DeltaSeconds;
	VerticalCmPerSec -= GetGravityCmPerSec2() * DeltaSeconds;
	AirTimeSec += DeltaSeconds;
	SpeedCmPerSec = Length2D(AirVelocity);
	if (SpeedCmPerSec > AirTurnMinSpeed)
	{
		TravelYawDeg = MurimCoreMath::Atan2Deg(AirVelocity.Y, AirVelocity.X);
		const double Gap = MurimCoreMath::ShortestAngleDeltaDeg(FacingYawDeg, TravelYawDeg);
		FacingYawDeg =
		    NormalizeYaw(FacingYawDeg + MurimCoreMath::MoveTowards(0.0, Gap, AirTurnDegPerSec * DeltaSeconds));
	}
}

// --- What really happened ------------------------------------------------------------------------------------------

void FMurimHeroLocomotionModel::CommitResolved(const FMurimVec2& ResolvedCmPerSec, double InVerticalCmPerSec,
                                               double DeltaSeconds)
{
	const bool bFinite = FMath::IsFinite(ResolvedCmPerSec.X) && FMath::IsFinite(ResolvedCmPerSec.Y) &&
	                     FMath::IsFinite(InVerticalCmPerSec) && FMath::IsFinite(DeltaSeconds);
	if (!bFinite || DeltaSeconds <= TinySec)
	{
		return;
	}
	const double Wanted = Length2D(StepVelocity);
	const double Resolved = Length2D(ResolvedCmPerSec);
	const double Lost = Length2D(FMurimVec2{ResolvedCmPerSec.X - StepVelocity.X, ResolvedCmPerSec.Y - StepVelocity.Y});
	const bool bDeflected = Lost > FMath::Max(3.0, 0.03 * Wanted);
	Motion.VerticalCmPerSec = InVerticalCmPerSec;
	if (bDeflected)
	{
		Motion.VelocityCmPerSec = ResolvedCmPerSec;
		Motion.SpeedCmPerSec = Resolved;
	}
	if (Drive == EDrive::Air)
	{
		VerticalCmPerSec = InVerticalCmPerSec;
		AirVelocity = bDeflected ? ResolvedCmPerSec : AirVelocity;
		RubbedSec = 0.0;
		RubbedShare = 1.0;
		return;
	}
	CommitGround(Wanted, Resolved, DeltaSeconds);
}

void FMurimHeroLocomotionModel::CommitLanding()
{
	if (Drive != EDrive::Air)
	{
		return;
	}
	Land();
	bLandedInCommit = true;
	Publish(0.0);
}

void FMurimHeroLocomotionModel::StepAlongWall(double WantedSpeed, double ResolvedSpeed, double DeltaSeconds)
{
	const bool bGoes = bWantsMove && !bSettling && (Drive == EDrive::Start || Drive == EDrive::Steady);
	const double Went = WantedSpeed > 1.0e-3 ? FMath::Min(MostShare, ResolvedSpeed / WantedSpeed) : 1.0;
	const double Share = FMath::Min(1.0, Went);
	RubbedSec = bGoes && Share < RubsShare ? RubbedSec + DeltaSeconds : 0.0;
	const double Target = RubbedSec >= RubsAfterSec - TinySec ? Share : 1.0;
	RubbedShare = bGoes ? MurimCoreMath::MoveTowards(RubbedShare, Target, RubPerSec * DeltaSeconds) : 1.0;
	if (RubbedShare > 0.999)
	{
		RubbedShare = 1.0;
		return;
	}
	const double Usual = StepLengthCm(WantedSpeed);
	Motion.StepLengthCm = FMath::Max(StepLengthCm(WantedSpeed * RubbedShare), Usual * Went / MostHurry);
	Motion.StepsPerSec = WantedSpeed * Went / Motion.StepLengthCm;
	StepStride *= Usual / Motion.StepLengthCm;
}

void FMurimHeroLocomotionModel::CommitGround(double WantedSpeed, double ResolvedSpeed, double DeltaSeconds)
{
	StepAlongWall(WantedSpeed, ResolvedSpeed, DeltaSeconds);
	const double Share = WantedSpeed > 1.0e-3 ? ResolvedSpeed / WantedSpeed : 1.0;
	const double MostStride = MaxStridesPerSec * DeltaSeconds;
	Stride01 += MurimCoreMath::Clamp(StepStride * MurimCoreMath::Clamp(Share, 0.0, 1.05), -MostStride, MostStride);
	StepStride = 0.0;
	if (Drive == EDrive::Rest && bSettling)
	{
		const double Left = MurimCoreMath::ShortestAngleDeltaDeg(360.0 * Stride01, 360.0 * SettleStride01) / 360.0;
		bSettling = FMath::Abs(Left) > SettleStridesPerSec * DeltaSeconds;
		Stride01 = bSettling ? Stride01 + MurimCoreMath::MoveTowards(0.0, Left, SettleStridesPerSec * DeltaSeconds)
		                     : SettleStride01;
	}
	Stride01 -= FMath::FloorToDouble(Stride01);
	Motion.Stride01 = Stride01;

	if (!bWantsMove || Share > (bHeld ? FreeShare : HeldShare))
	{
		bHeld = false;
		HeldSec = 0.0;
		return;
	}
	HeldSec += DeltaSeconds;
	if (HeldSec >= HeldAfterSec - TinySec && Drive != EDrive::Pivot)
	{
		bHeld = true;
	}
}

/** At rest with speed left is a slow landing, a moment before the next step picks it up. That is not standing. */
bool FMurimHeroLocomotionModel::IsStanding() const
{
	return bHeld || (Drive == EDrive::Rest && SpeedCmPerSec <= 0.0);
}

EMurimHeroPhase FMurimHeroLocomotionModel::CurrentPhase() const
{
	if (Drive == EDrive::Air)
	{
		return VerticalCmPerSec > 0.0 ? EMurimHeroPhase::Rise : EMurimHeroPhase::Fall;
	}
	if (Drive == EDrive::Pivot)
	{
		return EMurimHeroPhase::Pivot;
	}
	if (LandTimeSec < Config.LandSec - TinySec)
	{
		return EMurimHeroPhase::Land;
	}
	if (IsStanding())
	{
		return EMurimHeroPhase::Idle;
	}
	return Drive == EDrive::Start  ? EMurimHeroPhase::Start
	       : Drive == EDrive::Stop ? EMurimHeroPhase::Stop
	                               : EMurimHeroPhase::Steady;
}

double FMurimHeroLocomotionModel::CurrentPhaseAlpha() const
{
	switch (Motion.Phase)
	{
	case EMurimHeroPhase::Start:
	case EMurimHeroPhase::Stop:
		return Motion.PhaseTimeSec / FMath::Max(Motion.PhaseTimeSec + Ramp.GetRemainingSec(), 1.0e-6);
	case EMurimHeroPhase::Pivot:
		return MurimCoreMath::Clamp(Pivot.TimeSec / FMath::Max(Pivot.BrakeSec + Pivot.HoldSec + Pivot.DriveSec, 1.0e-6),
		                            0.0, 1.0);
	case EMurimHeroPhase::Land:
		return MurimCoreMath::Clamp(LandTimeSec / FMath::Max(Config.LandSec, 1.0e-6), 0.0, 1.0);
	default:
		return 0.0;
	}
}

void FMurimHeroLocomotionModel::Publish(double DeltaSeconds)
{
	const bool bAir = Drive == EDrive::Air;
	const bool bStill = !bAir && IsStanding();
	const double Speed = bStill ? 0.0 : bAir ? SpeedCmPerSec : SpeedCmPerSec * TurnPace;
	const FMurimVec2 Direction = DirectionOf(TravelYawDeg);
	const EMurimHeroPhase Phase = CurrentPhase();
	Motion.PhaseTimeSec = PhaseAgeSec(Phase, Motion, Pivot.TimeSec, DeltaSeconds);
	Motion.Phase = Phase;
	Motion.PhaseAlpha = CurrentPhaseAlpha();
	Motion.bRoundingPlant = Drive == EDrive::Pivot && Pivot.TimeSec >= PivotFaceBrakeShare * Pivot.BrakeSec;
	Motion.BrakeLeftSec =
	    Drive == EDrive::Stop || (Drive == EDrive::Pivot && !Pivot.bDriving) ? Ramp.GetRemainingSec() : 0.0;
	Motion.Gait = bStill ? EMurimHeroGait::Idle : LastGait;

	Motion.VelocityCmPerSec = bAir ? AirVelocity : FMurimVec2{Direction.X * Speed, Direction.Y * Speed};
	Motion.SpeedCmPerSec = Speed;
	Motion.VerticalCmPerSec = bAir ? VerticalCmPerSec : 0.0;
	Motion.FacingYawDeg = FacingYawDeg;
	Motion.TorsoYawDeg = NormalizeYaw(FacingYawDeg + TorsoLeadDeg);
	Motion.TurnLeftDeg = TurnLeftDeg;
	Motion.PivotFromYawDeg = Drive == EDrive::Pivot ? Pivot.FromYawDeg : FacingYawDeg;
	Motion.PivotTurnSign = Drive == EDrive::Pivot ? Pivot.TurnSign : 0.0;
	Motion.AirTimeSec = bAir ? AirTimeSec : LastAirTimeSec;
	Motion.LandSpeedCmPerSec = LandSpeedCmPerSec;
	Motion.bJumpStarted = bJumpStarted;
	Motion.bBrakes = Drive == EDrive::Stop;
	PublishFeet(bAir, Speed);
}

void FMurimHeroLocomotionModel::PublishFeet(bool bAir, double Speed)
{
	const bool bStepping = !bAir && Speed > 0.0;
	Motion.Stride01 = Stride01;
	Motion.StepLengthCm = bStepping ? StepLengthCm(Speed) : 0.0;
	Motion.StepsPerSec = bStepping ? Speed / Motion.StepLengthCm : 0.0;
	Motion.bPlantLeft = bPlantLeft;

	Motion.bGrounded = !bAir;
	Motion.bStairs = bStairs && !bAir;
	Motion.TreadDepthCm = Motion.bStairs ? TreadCm : 0.0;
	Motion.TreadsPerStep = Motion.bStairs && bStepping ? TreadsPerStep(LastGait) : 0.0;
}
