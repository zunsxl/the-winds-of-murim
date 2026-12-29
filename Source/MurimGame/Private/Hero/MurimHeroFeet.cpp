#include "Hero/MurimHeroFeet.h"

namespace
{
constexpr double GFindUpCm = 50.0;
constexpr double GFindDownCm = 55.0;
constexpr int32 GFollowSteps = 4;
constexpr double GSteepZ = 0.95;     // Ground flatter than this and still out of reach is a flight
constexpr double GFarAheadCm = 40.0; // From here on the ground half-way tells how high to look
constexpr double GClimbCm = 10.0;
constexpr double GPatchCm = 3.5;    // Half the width of the patch under the ball, to either side
constexpr double GSlopeZ = 0.9;     // Ground flatter than this is a slope, anything steeper the worn edge of a step
constexpr double GSameSlabCm = 1.5; // Lines this close in height stand on the same surface
constexpr double GCutCm = 2.0;
constexpr int32 GFootholdTurns = 5;
constexpr double GHangCostCm = 6.0; // A foot goes this far to have ground under all of its toes
constexpr double GToeRoomCm = 1.5;  // The front edge of the sandal has less room than the heel to roll over a lip
constexpr double GTrailingReachCm = 65.0;
constexpr double GBrokenCm = 2.5; // Heel or toe this far off the ball's plane means a step or an edge
constexpr double GRiserCm = 4.0;  // A rise the toes would run into
constexpr double GMaxShiftCm =
    17.0; // The furthest a foothold moves to fit a tread: a whole heel off the riser behind it
constexpr double GMostSunkCm = 34.0; // The radius of her capsule
constexpr double GRimLookCm = 8.0;
constexpr double GHoversCm = 4.0;
constexpr double GTreadLookCm = 14.0; // Half a tread
constexpr double GSameAimCm = 1.5;    // The ground is not searched again for less than this
constexpr double GSameAimDeg = 3.0;
constexpr double GLookOnCm = 8.0;        // A search that has begun goes on for this long while the body is moved
constexpr double GReaimCm = 14.0;        // Choose a new tread when the hero has moved the aim this far
constexpr double GPivotOnBallDeg = 38.0; // The hips may turn this far over a planted foot before the ball pivots
constexpr double GWithClipDeg = 5.0;
constexpr double GWalkPivotsDeg = 20.0; // Sooner at a walk, whose turn goes on over that foot for long
constexpr double GMostTwistDeg = 95.0;  // No hip turns a leg further than this against the way she faces
constexpr double GDeepestRestCm = 20.0; // Lower than this and she stays on the ledge
constexpr double GOwnLevelCm = 12.0;
constexpr double GLedgeStepCm = 4.0;
constexpr double GLedgeSearchCm = 52.0;
constexpr int32 GLedgeLooks = 78; // In one frame. With TestedBits (<= 156 unique spots) a search ends within 2 frames
constexpr int32 GLedgeWays = 12;
constexpr double GShortenCm = 160.0; // More than the longest stride reaches past her, and a rim may lie at a slant
constexpr double GHeelRestCm = 9.0;
constexpr double GSideBySideFeetCm = 10.0;
constexpr double GOnOneLineCm = 2.0; // Or one behind the other, as on a narrow edge. Never crosswise
constexpr double GBesideEachOtherCm = 11.0;
constexpr double GBehindEachOtherCm = 25.0;
constexpr double GWideStanceCm =
    27.0; // At a ledge the second foot may have found a place that leaves the first too far out
constexpr double GStillCmPerSec = 0.5; // Coming to rest beside a drop, the body is eased back over the ledge first
constexpr double GStoodSec = 0.15;
constexpr double GFreeFirst = 100.0;
constexpr double GRestErrorCm = 13.0; // A standing foot this far out of place takes a step
constexpr double GLeastStepCm = 4.0; // For less than this no foot leaves the ground at rest. A player sees a tap from 3
constexpr double GLeastStepDeg = 5.0;
constexpr double GRestErrorDeg = 28.0;
constexpr double GLowEnoughCm = 5.0; // A foot this near the ground can stand on the next frame
constexpr double GLiftOffHalfLifeSec = 0.05;
constexpr double GLeastLiftHalfLifeSec = 0.012;
constexpr double GLiftGoneShare = 0.3; // Of the time to the strike
constexpr double GMostLiftCarryCmPerSec = 700.0;
constexpr double GSameArcCm = 1.0;           // Two plans that agree this well about the last step are one
constexpr double GLeastArcShare = 0.5;       // Of a stride's height, for a foot that leaves the ground ahead of her
constexpr double GSwingsCmPerSec2 = 18000.0; // No stride of hers changes the speed of a foot faster than this
constexpr double GOffPlanHalfLifeSec = 0.045;
constexpr double GMostOffPlanCm = 30.0;
constexpr double GLowersByShare = 0.8; // Of its height. So much longer a leg behind her has to be to put its foot down
constexpr double GTouchesCm = 2.5;     // At the end of a fall the ground is this near in the next moment
constexpr double GLandsAsideCm = 12.0; // From where a foot belongs under her
constexpr double GAllButLandedCm = 7.0;
constexpr double GFallsCmPerSec = 330.0; // Out of a jump on level ground
constexpr double GReachGraceSec = 0.08;
constexpr double GRestGraceSec = 0.4;      // At rest the hips come down to a foot on a lower step. It waits for them
constexpr double GCarriedBehindCm = 28.0;  // A straight stride can roll over a whole tread before the foot has to leave
constexpr double GFeetLeftBehindCm = 12.0; // Nearer than this the hips only rise over the foot, and they can wait
constexpr double GTrailSpeed = 40.0;       // Below her slowest walk, which is 59 cm/s up a flight
constexpr double GWorthLandingSec = 0.12;
constexpr double GTrailLiftCm = 6.0;
constexpr double GUphillReachCm = 60.0; // Further ahead for each unit of rise
constexpr double GMostUphillCm = 18.0;
constexpr double GDownhillReachCm = 60.0;
constexpr double GMostDownhillCm = 18.0;
constexpr double GTrailLiftHalfLifeSec = 0.014;
constexpr double GStepLeadSec = 0.06; // A foot takes this long to be clear of the ground
constexpr double GLastPushCm = 54.0;  // About a 45 degree push on her 76 cm leg
constexpr double GClosingHalfLifeSec = 0.015;
constexpr double GOutBeforeSec =
    0.02; // A leg that runs out this long before its lift-off lifts now, not a frame too late
constexpr double GLeastStepArcCm = 5.0;
constexpr double GLeastCatchSec = 0.12;
constexpr double GClipStepsSec = 0.3;
constexpr double GTipsFromCm = 5.0;
constexpr double GTipDegPerCm = 2.0;
constexpr double GMostTipDeg = 24.0;
constexpr double GTipsSec = 0.33;
constexpr double GPeelsShare = 0.22; // Of such a step, while the heel comes up over the toes
constexpr double GClosingSec = 0.30; // Most a step at rest takes
constexpr double GClosingCmPerSec = 240.0;
constexpr double GCatchShare = 0.65;          // Of the time the clip gives the foot on the ground
constexpr double GCarriesHerCmPerSec = 150.0; // Slower than this no stride of hers has both feet in the air
constexpr double GDropsCmPerSec = 100.0;
constexpr double GLeastDropSec = 0.05;
constexpr double GCatchLead = 0.12;  // Of the step, while a foot only goes up
constexpr double GCatchRises = 0.75; // Below one the height comes sooner than it goes
constexpr double GCatchLands = 0.75; // From here a quick step only comes down, so it does not skid as it lands
constexpr double GSettledSec = 0.06; // This long before a strike the landing spot is fixed
constexpr double GStrikeCm = 2.5;
constexpr double GClearPerCm = 0.7;
constexpr double GLeavingPerCm = 1.5;
constexpr double GSettlesCm = 3.2;
constexpr double GSettlesBy = 1.7;
constexpr double GMostClearCm = 7.0;
constexpr double GClearDownCmPerSec = 200.0;
constexpr double GHardlyCm = 0.05;
constexpr double GLandingClearCm = 2.6; // A step that comes in flat would skim the last of its way
constexpr double GClearOfStepCm = 3.2;
constexpr double GPastEdgeCm = 3.5;  // The leg may draw a foot this far behind its goal, so an edge counts this long
constexpr double GSeeStepSec = 0.06; // How far ahead a moving foot sees a step
constexpr double GSeeStepCm = 35.0;
constexpr double GApproachCmPerSec = 290.0; // Vertical room left for a running strike on stairs
constexpr double GHurryUpCmPerSec = 300.0;
constexpr double GWalkUpCmPerSec = 90.0;     // A first step from rest is no start of a run
constexpr double GFirstRiseCmPerSec = 180.0; // Taking the first stair from rest
constexpr double GRisePerCm = 3.0;           // After that, the faster the step the sooner it clears the next tread
constexpr double GJustLeft = 0.25;           // Of a swing
constexpr double GAllButThere = 0.7;
constexpr double GCoastShare = 0.5;
constexpr double GCommitCm = 45.0; // A foot this far from where it should land still lands
constexpr double GAirReleaseSec = 0.07;
constexpr double GAirCatchSec = 0.05;
constexpr double GLandsAnywaySec = 0.09;
constexpr double GSameSpotCm = 6.0;
constexpr double GPlacedCm = 12.0; // The last bit of a swing
constexpr double GPlacedDownCm = 8.0;
constexpr double GAllButDownSec = 0.11;
constexpr double GStepWayCm = 8.0;  // In one frame of any length, and on top of it by her pace
constexpr double GWalkFoot = 650.0; // cm/s
constexpr double GJogFoot = 950.0;
constexpr double GSprintFoot = 1600.0;
constexpr double GJogPace = 200.0;
constexpr double GSprintPace = 480.0;
constexpr double GSlowsCmPerSec2 = 600.0; // Slowing down, a foot still finishes the stride it was in
constexpr double GLiftOnTopCm = 4.0;
constexpr double GLeanStepDeg = 8.0;
constexpr double GSlowsDownSec = 0.3;  // As long as the movement model takes over a change of gait
constexpr double GMidStanceSec = 0.27; // From the strike of a walk until she is over that foot
constexpr double GMostAcrossCm = 3.0;
constexpr double GRunsRoundCmPerSec = 240.0;
constexpr double GSpinsDegPerSec = 600.0;
constexpr double GSwingsWideCm = 20.0; // A little wider than in any clip of hers
constexpr double GRoundFromCm = 3.0;
constexpr double GPassesNearCm = 40.0;
constexpr double GPassesBesideCm = 10.0;
constexpr double GPassesCmPerSec = 400.0;
constexpr double GRollCmPerSec = 60.0;
constexpr double GToesAheadCm = 9.0;  // Of the ball, with the sandal
constexpr double GHalfLegCm = 6.0;    // Of its width, at the calf
constexpr double GWallsAtCm = 52.0;   // Over the ground, as high as her knees. She steps up on anything lower
constexpr double GBesideHerCm = 26.0; // Further out the look ahead would start in a wall beside her
constexpr double GHoldsCmPerSec = 1400.0;
constexpr double GKeptOutCm = 28.0; // Her body is 34 round. No wall comes nearer than this in front of a foot
constexpr double GOffWallCm = 5.0;  // From here on a foot comes nearer to a wall ever more slowly
constexpr double GLetGoHalfLifeSec = 0.02;
constexpr double GNearClipCm = 6.0;  // A foot placed this near to where the clip has it keeps the clip's knee
constexpr double GFollowsFoot = 0.9; // The knee of a leg that goes a way of its own. With the clip it is 0.35
constexpr double GFarFromClipCm = 18.0;
constexpr double GKneePlaneSoftness = 0.004; // The square of the bend, as a sine, below which the rest pose decides

double TurnTo(double FromDeg, double ToDeg, double Share)
{
	return FRotator::NormalizeAxis(FromDeg + FRotator::NormalizeAxis(ToDeg - FromDeg) * Share);
}

void KeepWithin(double& InOutYawDeg, double AboutDeg, double MostDeg)
{
	const double Off = FRotator::NormalizeAxis(AboutDeg - InOutYawDeg);
	if (FMath::Abs(Off) > MostDeg)
	{
		InOutYawDeg = FRotator::NormalizeAxis(AboutDeg - FMath::Sign(Off) * MostDeg);
	}
}

/** Feet go up early on the way to a higher tread and come down late to a lower one, so they pass over the edge. */
double RiseCurve(double Alpha, bool bUp)
{
	const double A = FMath::Clamp(Alpha, 0.0, 1.0);
	return bUp ? 1.0 - FMath::Pow(1.0 - A, 1.5) : FMath::Pow(A, 1.4);
}

/** How high a sole goes this far from where it lands. It sinks early enough that no knee has to bend for it. */
double ClearFor(double ToGoCm)
{
	return ToGoCm < GSettlesCm ? GLandingClearCm * FMath::Pow(ToGoCm / GSettlesCm, GSettlesBy)
	                           : GLandingClearCm + (ToGoCm - GSettlesCm) * GClearPerCm;
}

/** Goes evenly over the time it has where the clip would take it further at once. */
FVector2D EvenPace(const FVector2D& ByClip, double EvenSec, double LeftSec, double Dt)
{
	const double Now = FMath::Clamp(1.0 - LeftSec / EvenSec, 0.0, 1.0);
	const FVector2D Evenly(FMath::Max(0.0, Now - Dt / EvenSec), Now);
	const bool bClipIsFaster =
	    MurimHeroMath::StepShare(ByClip.X, ByClip.Y) > MurimHeroMath::StepShare(Evenly.X, Evenly.Y);
	return bClipIsFaster ? Evenly : ByClip;
}

/** The part of a sudden change of speed that is more than a stride of hers could make in this time. */
FVector2D TooSudden(const FVector2D& Change, double Dt)
{
	const double Most = GSwingsCmPerSec2 * Dt;
	return Change.SizeSquared() > Most * Most ? Change * (1.0 - Most / Change.Size()) : FVector2D::ZeroVector;
}

/** How soon the way a foot was going before is gone. By its strike hardly any of it may be left. */
double OffPlanHalfLife(bool bTrailing, double LeftSec)
{
	return bTrailing || LeftSec < 0.0
	           ? GOffPlanHalfLifeSec
	           : FMath::Clamp(LeftSec * GLiftGoneShare, GLeastLiftHalfLifeSec, GOffPlanHalfLifeSec);
}

/** Already behind her, and the leg too short to put it down there. */
bool IsPastReach(const FMurimHeroFootGoal& Goal, const FMurimHeroFeetInput& Input, int32 Side)
{
	const FVector Off = Goal.Print.BallCm - Input.RootCm;
	return Input.VelocityCmPerSec.Size() > GTrailSpeed &&
	       Off.X * Input.VelocityCmPerSec.X + Off.Y * Input.VelocityCmPerSec.Y < 0.0 &&
	       Input.SlackCm[Side] < Goal.LiftCm * GLowersByShare;
}

// When a turn ends while the support is still across the hips, keep
// the arriving heel on its own side of the other sandal's toes.
FVector HeelRoom(const FVector& At, const FMurimHeroFootGoal& Other, const FMurimHeroFeetInput& Input, int32 Side)
{
	const FVector Out = MurimHeroMath::YawQuat(Input.FacingYawDeg).GetRightVector() * (Side ? 1.0 : -1.0);
	const FVector Gap = At - Other.Print.BallCm;
	if (Other.LiftCm > 3.0 || FVector::DotProduct(Other.Print.BallCm - Input.RootCm, Out) < 2.0 ||
	    FMath::Abs(Gap.Z) > GSameSlabCm || Gap.Size2D() > 24.0)
	{
		return At;
	}
	const double Width = FVector::DotProduct(Gap, Out);
	const double Room = FMath::Clamp(15.0 - Width, 0.0, 12.0);
	return At + Out * Room;
}

// The worker can move a free sandal sideways. Sweep its heel and forefoot
// here, on the game thread, after the forward wall correction.
double OutwardRoom(const FMurimHeroFootGoal& Goal, const FMurimHeroFeetInput& Input, const IMurimHeroFloor& Floor,
                   int32 Side)
{
	const double Most = FMurimHeroFootGoal::MaxPassCm;
	if (Goal.bPlanted || Goal.PushesOff())
	{
		return Most; // No wall restriction carries into the next swing. The poser keeps a low foot down.
	}
	const FVector Out = MurimHeroMath::YawQuat(Input.FacingYawDeg).GetRightVector() * (Side ? Most : -Most);
	const FVector Forward = MurimHeroMath::YawQuat(Goal.Print.YawDeg).GetForwardVector();
	double Room = Most;
	// As the heel lifts, the footprint shortens towards the ball.
	const double Flat = 1.0 - MurimHeroMath::Ease(Goal.LiftCm / 9.0);
	for (const double Along : {-GHeelRestCm * Flat, GToesAheadCm * Flat})
	{
		FVector From = Goal.Print.BallCm + Forward * Along;
		From.Z = FMath::Max(From.Z, Input.RootCm.Z + GWallsAtCm);
		Room = FMath::Min(Room, Floor.ClearLength(From, From + Out, GHalfLegCm));
	}
	// A turn past a post can clear the probe for just one frame. Respect a nearer wall at once,
	// but let the free ankle take the new space only as fast as it can pass the supporting leg.
	return FMath::Clamp(Room, 0.0, Goal.OutwardRoomCm + GPassesCmPerSec * Input.Dt);
}

// A last-moment reversal can carry a foot across the angle wrap.
// Unwind through centre in hip space, even when the clip strikes.
void LimitTwist(double& InOutYawDeg, double FacingYawDeg, double EarlierDeg, double Dt)
{
	constexpr double MaxTwistDegPerSec = 650.0;
	KeepWithin(InOutYawDeg, FacingYawDeg, GMostTwistDeg);
	const double Wanted = FRotator::NormalizeAxis(InOutYawDeg - FacingYawDeg);
	// On a long frame the hips may already have travelled forty degrees.
	// Leave some of the ankle turn for the next frame, including at contact.
	const double Step = FMath::Min(16.0, MaxTwistDegPerSec * Dt);
	InOutYawDeg = FRotator::NormalizeAxis(FacingYawDeg + FMath::Clamp(Wanted, EarlierDeg - Step, EarlierDeg + Step));
}

// Where a foot at the end of its swing comes down, no further from where it is than it can go in this frame.
FVector StrikeSpot(const FVector& At, const FVector& Aim, double Near, double Swung, bool bComesToRest)
{
	// She may have turned under the foot since it set off. It lands where it is instead of chasing the new place.
	// One that had only just left stands again where it is. Any way it still went now, it would go along the ground.
	// As she stops, one that was all but down lands where it is, and the one behind her comes up beside it.
	if (Swung < GJustLeft || (bComesToRest && Swung > GAllButThere))
	{
		return At;
	}
	const double Far = FVector::Dist2D(Aim, At);
	return Far > Near ? FMath::Lerp(At, Aim, Near / Far) : Aim;
}

// Whether a foothold is on another tread or too far off for a foot to be there at once.
bool IsAStepAway(const FVector& HoldCm, const FVector& At, double Near)
{
	return FMath::Abs(HoldCm.Z - At.Z) > GPlacedDownCm ||
	       FVector::Dist2D(HoldCm, At) > FMath::Max(Near, GPlacedCm) + 1.0;
}
} // namespace

bool IMurimHeroFloor::FindSurface(const FVector& AtCm, double UpCm, double DownCm, FVector& OutCm,
                                  FVector& OutNormal) const
{
	constexpr int32 Most = 5;
	const FVector2D Around[Most] = {{0.0, 0.0}, {1.0, 1.0}, {-1.0, -1.0}, {1.0, -1.0}, {-1.0, 1.0}};
	FVector Tops[Most];
	FVector Normals[Most];
	int32 Found = 0;
	const auto Spread = [&]()
	{
		double Low = Tops[0].Z;
		double High = Tops[0].Z;
		for (int32 Index = 1; Index < Found; ++Index)
		{
			Low = FMath::Min(Low, Tops[Index].Z);
			High = FMath::Max(High, Tops[Index].Z);
		}
		return High - Low;
	};
	for (int32 Index = 0; Index < Most; ++Index)
	{
		if (Index == 3 && Found == 3 && Spread() < GSameSlabCm)
		{
			break; // Three lines agree. The other two would only cost time
		}
		const FVector Probe = AtCm + FVector(Around[Index] * GPatchCm, 0.0);
		if (FindTop(Probe, UpCm, DownCm, Tops[Found], Normals[Found]))
		{
			const FVector& Lean = Normals[Found];
			const FVector2D Aside = Around[Index] * GPatchCm;
			// On a slope each line meets the ground a little higher or lower than the middle of the foot does.
			Tops[Found].Z += Lean.Z > GSlopeZ ? (Aside.X * Lean.X + Aside.Y * Lean.Y) / Lean.Z : 0.0;
			++Found;
		}
	}
	if (Found == 0)
	{
		return false;
	}
	for (int32 Index = 1; Index < Found; ++Index) // By height, few enough to sort by hand
	{
		for (int32 At = Index; At > 0 && Tops[At].Z > Tops[At - 1].Z; --At)
		{
			Swap(Tops[At], Tops[At - 1]);
			Swap(Normals[At], Normals[At - 1]);
		}
	}
	// A sole rests on the highest thing that carries a real part of it, and bridges the joint or the broken corner
	// beside that. One line alone may be a pebble. Slabs that stand a little proud of each other count as one.
	int32 Pick = FMath::Min(1, Found - 1);
	while (Pick > 0 && Tops[Pick - 1].Z - Tops[Pick].Z < GSameSlabCm)
	{
		--Pick;
	}
	OutCm = FVector(AtCm.X, AtCm.Y, Tops[Pick].Z);
	OutNormal = Normals[Pick];
	return true;
}

/** How far she still turns from the strike of a swinging foot to the middle of its contact. */
double FMurimHeroFeet::BendDeg(const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan) const
{
	if (!Input.bGoesRound || Plan.bPlant)
	{
		return 0.0;
	}
	const double Before = FMath::Min(FMath::Abs(YawRate) * Plan.SecToStrike, Input.LeadDeg);
	return FMath::Sign(YawRate) * FMath::Min(FMath::Abs(YawRate) * GMidStanceSec, Input.LeadDeg - Before);
}

double FMurimHeroFeet::TurnToStrike(const FMurimHeroFeetInput& Input, double Ahead) const
{
	if (!Input.bRunningStride)
	{
		return FMath::Clamp(YawRate * Ahead, -Input.LeadDeg, Input.LeadDeg);
	}
	// The far end of a run's swing can be two metres away. Let the foot follow her hips
	// while it passes the other leg, then look into the turn as it comes down.
	constexpr double HorizonSec = 0.055;
	const double Look = Ahead / (1.0 + FMath::Square(Ahead / HorizonSec));
	const double Left = Input.TurnLeftDeg;
	return FMath::Clamp(YawRate * Look, FMath::Min(0.0, Left), FMath::Max(0.0, Left));
}

FVector FMurimHeroFeet::AimFor(const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan,
                               const FVector& Normal) const
{
	const double Ahead = FMath::Clamp(Plan.SecToStrike, 0.0, 0.6);
	double Travel = Ahead;
	if (Input.StopLeftSec >= 0.0) // Slowing evenly to rest
	{
		const double Left = FMath::Max(Input.StopLeftSec, 1.0e-3);
		const double Used = Plan.bForRest ? Left : FMath::Min(Ahead, Left);
		Travel = Used * (1.0 - Used / (2.0 * Left));
	}
	else if (Input.SlowsSec >= 0.0) // The body falls back into a walk, and so does this step
	{
		const auto WayAt = [&Input](double Sec) // Along the ease the movement model slows down by
		{
			const double Share = FMath::Min(1.0, Sec / GSlowsDownSec);
			const double Eased = Share - FMath::Cube(Share) + 0.5 * FMath::Square(FMath::Square(Share));
			return Input.SlowsToCmPerSec * Sec +
			       (Input.SlowsFromCmPerSec - Input.SlowsToCmPerSec) * GSlowsDownSec * Eased;
		};
		Travel =
		    (WayAt(Input.SlowsSec + Ahead) - WayAt(Input.SlowsSec)) / FMath::Max(Input.VelocityCmPerSec.Size(), 1.0);
	}
	const double Turned = TurnToStrike(Input, Ahead);
	FVector Moved = FVector(Input.VelocityCmPerSec * Travel, 0.0).RotateAngleAxis(Turned * 0.5, FVector::UpVector);
	FVector Local(Plan.PrintCm.X, Plan.PrintCm.Y, 0.0);
	if (const double Bend = BendDeg(Input, Plan); FMath::Abs(Bend) > 0.1)
	{
		// While this foot stands she goes on round the curve. It lands where that takes her, and not straight ahead.
		const double Arc = FMath::DegreesToRadians(Bend);
		const double Straight = Input.VelocityCmPerSec.Size() * GMidStanceSec;
		Local.X += Straight * (FMath::Sin(Arc) / Arc - 1.0);
		const double Inward = Straight * (1.0 - FMath::Cos(Arc)) / Arc;
		// The outer foot comes round in front of the inner one, but not across it.
		const double Side = FMath::Sign(Plan.PrintCm.Y);
		Local.Y += Side * FMath::Clamp(Side * Inward, -Side * Local.Y - GMostAcrossCm, 0.0);
	}
	const double Speed = Input.VelocityCmPerSec.Size();
	if (Speed > GTrailSpeed && Normal.Z > 0.5)
	{
		const double Rise =
		    -(Normal.X * Input.VelocityCmPerSec.X + Normal.Y * Input.VelocityCmPerSec.Y) / (Normal.Z * Speed);
		const double Further =
		    FMath::Clamp(Rise * (Rise > 0.0 ? GUphillReachCm : GDownhillReachCm), -GMostDownhillCm, GMostUphillCm);
		Moved += FVector(Input.VelocityCmPerSec * (Further / Speed), 0.0);
	}
	return Input.RootCm + Moved + MurimHeroMath::YawQuat(Input.FacingYawDeg + Turned).RotateVector(Local);
}

/** A long stride on a steep flight lands further up or down than a search from her own level reaches. */
FVector FMurimHeroFeet::OnTheWay(const FVector& AimCm, const IMurimHeroFloor& Floor) const
{
	FVector Middle;
	FVector Ignored;
	if (FVector::Dist2D(AimCm, HeroCm) > GFarAheadCm &&
	    Floor.FindSurface(FMath::Lerp(HeroCm, FVector(AimCm.X, AimCm.Y, HeroCm.Z), 0.5), GFindUpCm, GFindDownCm, Middle,
	                      Ignored))
	{
		const double Climb = Middle.Z - HeroCm.Z;
		return FMath::Abs(Climb) > GClimbCm ? FVector(AimCm.X, AimCm.Y, Middle.Z + Climb) : AimCm;
	}
	return AimCm;
}

/** Ground that rises steeply ahead is out of reach from her own level, so it is followed up there in short steps. */
bool FMurimHeroFeet::FollowUp(const FVector& AimCm, const IMurimHeroFloor& Floor, FVector& OutCm,
                              FVector& OutNormal) const
{
	double LevelCm = HeroCm.Z;
	double ClimbCm = 0.0;
	for (int32 Step = 1; Step <= GFollowSteps; ++Step)
	{
		FVector At = FMath::Lerp(HeroCm, AimCm, static_cast<double>(Step) / GFollowSteps);
		At.Z = LevelCm + ClimbCm;
		if (!Floor.FindSurface(At, GFindUpCm, GFindDownCm, OutCm, OutNormal))
		{
			return false;
		}
		ClimbCm = FMath::Max(0.0, OutCm.Z - LevelCm);
		LevelCm = OutCm.Z;
	}
	return LevelCm > HeroCm.Z + GFindUpCm;
}

FMurimHeroFeet::FHold FMurimHeroFeet::FindHold(const FVector& AimCm, double YawDeg, const IMurimHeroFloor& Floor) const
{
	FHold Hold;
	Hold.AtCm = AimCm;
	FVector Normal;
	if (!Floor.FindSurface(OnTheWay(AimCm, Floor), GFindUpCm, GFindDownCm, Hold.AtCm, Normal) &&
	    !Floor.FindSurface(AimCm, GFindUpCm, GFindDownCm, Hold.AtCm, Normal))
	{
		Hold.bClimbs = FollowUp(AimCm, Floor, Hold.AtCm, Normal);
		if (!Hold.bClimbs || Normal.Z > GSteepZ)
		{
			Hold.AtCm = AimCm;
			return Hold; // Past an edge, or up a flight, where the score has yet to say how far she steps. Her own
			             // level
		}
	}
	Hold.bFound = true;
	const FVector Along = MurimHeroMath::YawQuat(YawDeg).GetForwardVector();
	const auto OffPlane = [&](const FVector& Offset, double AboveCm)
	{
		FVector Top;
		FVector Ignored;
		const double Expected = Hold.AtCm.Z - (Offset.X * Normal.X + Offset.Y * Normal.Y) / FMath::Max(Normal.Z, 0.3);
		return !Floor.FindSurface(Hold.AtCm + Offset, GFindUpCm, GFindDownCm, Top, Ignored) ||
		       Top.Z - Expected > AboveCm || Expected - Top.Z > GBrokenCm;
	};
	Hold.bBroken = OffPlane(Along * FMurimHeroRig::ToeAheadCm, GToeRoomCm) ||
	               OffPlane(-Along * FMurimHeroRig::HeelToBallCm, GBrokenCm);
	Hold.Normal = Hold.bBroken || Normal.Z < 0.7 ? FVector::UpVector : Normal;
	if (Hold.bBroken)
	{
		FitToTread(Hold, Along, Floor);
	}
	return Hold;
}

/** The height a sole on this cut would have, and what is wrong with standing there. */
double FMurimHeroFeet::FCut::CostAt(int32 Shift, double& OutGround) const
{
	const auto Highest = [this](int32 From, int32 To)
	{
		double Top = FMurimHeroFootGoal::NoGround;
		for (int32 Index = FMath::Max(0, From); Index <= FMath::Min(To, Num - 1); ++Index)
		{
			Top = FMath::Max(Top, TopCm[Index]);
		}
		return Top;
	};
	const int32 Heel = FMath::CeilToInt32((FMurimHeroRig::HeelToBallCm + 0.5) / GCutCm);
	const int32 Toes = FMath::CeilToInt32((FMurimHeroRig::ToeAheadCm + 1.0) / GCutCm);
	const int32 At = Behind + Shift;
	OutGround = Highest(At - 1, At + 1);
	if (OutGround <= FMurimHeroFootGoal::NoGround)
	{
		return UE_BIG_NUMBER;
	}
	// Something in the way of the toes or the heel counts most, then a foot that hangs over an edge, then the way.
	const double InToes = FMath::Max(0.0, Highest(At, At + Toes) - OutGround - GToeRoomCm);
	const double InHeel = FMath::Max(0.0, Highest(At - Heel, At) - OutGround - GBrokenCm);
	const bool bToesHang = TopCm[At + Toes] < OutGround - GRiserCm;
	const bool bBallHangs = FMath::Min(TopCm[At - 1], TopCm[At + 1]) < OutGround - GRiserCm;
	return 10.0 * (InToes + InHeel) + (bToesHang ? GHangCostCm : 0.0) + (bBallHangs ? GHangCostCm : 0.0) +
	       FMath::Abs(Shift) * GCutCm;
}

/** Cuts the ground along the foot once and moves the foothold to the nearest place where the whole sandal fits. */
void FMurimHeroFeet::FitToTread(FHold& Hold, const FVector& Along, const IMurimHeroFloor& Floor) const
{
	static_assert(FCut::Behind * GCutCm >= GMaxShiftCm + FMurimHeroRig::HeelToBallCm + 0.5 &&
	              FCut::Ahead * GCutCm >= GMaxShiftCm + FMurimHeroRig::ToeAheadCm + 1.0);
	const FVector Across(-Along.Y, Along.X, 0.0);
	FCut Cut;
	for (int32 Index = 0; Index < FCut::Num; ++Index)
	{
		// Two lines side by side, because one alone can run along a joint between the slabs.
		Cut.TopCm[Index] = FMurimHeroFootGoal::NoGround;
		for (const double Beside : {-GPatchCm, GPatchCm})
		{
			FVector Top;
			FVector Ignored;
			const FVector Probe = Hold.AtCm + Along * ((Index - FCut::Behind) * GCutCm) + Across * Beside;
			if (Floor.FindTop(Probe, GFindUpCm, GFindDownCm, Top, Ignored))
			{
				Cut.TopCm[Index] = FMath::Max(Cut.TopCm[Index], Top.Z);
			}
		}
	}
	// The reading that later says what is under this foot has the last word, so hold and landing never disagree. A
	// scrap of stone under one edge of the sole is no foothold. Then the next best place gets its turn.
	const FVector From = Hold.AtCm;
	uint32 Refused = 0;
	for (int32 Turn = 0; Turn < GFootholdTurns; ++Turn)
	{
		constexpr int32 Most = static_cast<int32>(GMaxShiftCm / GCutCm);
		double Best = UE_BIG_NUMBER;
		double GroundCm = From.Z;
		int32 Shift = 0;
		for (int32 Try = -Most; Try <= Most; ++Try)
		{
			double Ground = 0.0;
			const double Cost = Cut.CostAt(Try, Ground);
			if (Cost < Best && (Refused & (1u << (Try + Most))) == 0)
			{
				Best = Cost;
				GroundCm = Ground;
				Shift = Try;
			}
		}
		FVector At = From + FVector(Along.X, Along.Y, 0.0) * (Shift * GCutCm);
		At.Z = GroundCm;
		FVector Ignored;
		const bool bFound = Floor.FindSurface(At, GFindUpCm, GFindDownCm, At, Ignored);
		const bool bAgreed = bFound && FMath::Abs(At.Z - GroundCm) < GSameSlabCm;
		if (Turn == 0 || bAgreed)
		{
			Hold.AtCm = At;
		}
		if (bAgreed)
		{
			return;
		}
		Refused |= 1u << (Shift + Most);
	}
}

bool FMurimHeroFeet::IsFitForRest(const FVector& AtCm, bool bGround) const
{
	return bGround && HeroCm.Z - AtCm.Z <= GDeepestRestCm;
}

bool FMurimHeroFeet::IsClearOfOther(const FVector& AtCm, const FVector& Along) const
{
	const FVector Off = AtCm - OtherCm;
	const double Outward = (Off.Y * Along.X - Off.X * Along.Y) * OutwardSign;
	return Outward >= GSideBySideFeetCm ||
	       (Outward >= -GOnOneLineCm && FMath::Abs(FVector::DotProduct(Off, Along)) >= GBehindEachOtherCm);
}

bool FMurimHeroFeet::TakeLedge(FHold& Hold, const FVector& SpotCm, const FVector& Along,
                               const IMurimHeroFloor& Floor) const
{
	FVector Top;
	FVector Ignored;
	const FVector Heel = SpotCm - Along * GHeelRestCm;
	if (!Floor.FindTop(SpotCm, GOwnLevelCm, GOwnLevelCm, Top, Ignored) ||
	    !Floor.FindTop(Heel, GOwnLevelCm, GOwnLevelCm, Top, Ignored) ||
	    !Floor.FindSurface(SpotCm, GOwnLevelCm, GOwnLevelCm, Top, Ignored))
	{
		return false;
	}
	Hold.AtCm = Top;
	Hold.Normal = FVector::UpVector;
	Hold.bBroken = Hold.bFound = true;
	return true;
}

namespace
{
bool WasLedgeSpotTested(const uint64 (&TestedBits)[3], int32 SpotIdx)
{
	return SpotIdx >= 0 && SpotIdx < 192 && (TestedBits[SpotIdx >> 6] & (1ull << (SpotIdx & 63))) != 0ull;
}

void MarkLedgeSpotTested(uint64 (&TestedBits)[3], int32 SpotIdx)
{
	if (SpotIdx >= 0 && SpotIdx < 192)
	{
		TestedBits[SpotIdx >> 6] |= (1ull << (SpotIdx & 63));
	}
}
} // namespace

FMurimHeroFeet::ELedge FMurimHeroFeet::KeepOnLedge(FHold& Hold, FLedgeSearch& Search,
                                                   const IMurimHeroFloor& Floor) const
{
	const FVector Along = MurimHeroMath::YawQuat(Search.YawDeg).GetForwardVector();
	const FVector Level(Search.AimCm.X, Search.AimCm.Y, HeroCm.Z);
	const int32 Rings = FMath::FloorToInt32(GLedgeSearchCm / GLedgeStepCm);
	const int32 Half = Rings * GLedgeWays;
	const int32 All = 2 * Half;
	int32 Looks = 0;
	for (; Search.Next < All && Looks < GLedgeLooks; ++Search.Next)
	{
		const bool bCrowds = Search.Next >= Half; // No room beside the other foot. That one can move over
		const int32 SpotIdx = bCrowds ? Search.Next - Half : Search.Next;
		if (bCrowds && WasLedgeSpotTested(Search.TestedBits, SpotIdx))
		{
			continue; // Already traced and rejected on the first pass for this search
		}
		const int32 Turn = SpotIdx % GLedgeWays;
		const double Far = GLedgeStepCm * (SpotIdx / GLedgeWays + 1);
		// Back first, then to the sides, and forward last.
		const double Way = 180.0 + (Turn % 2 == 0 ? -360.0 : 360.0) / GLedgeWays * ((Turn + 1) / 2);
		const FVector Spot = Level + Along.RotateAngleAxis(Way, FVector::UpVector) * Far;
		const bool bFree = bCrowds ? FVector::Dist2D(Spot, OtherCm) >= GBesideEachOtherCm : IsClearOfOther(Spot, Along);
		if (!bFree)
		{
			continue; // Costs no trace
		}
		++Looks;
		if (TakeLedge(Hold, Spot, Along, Floor))
		{
			return bCrowds ? ELedge::Crowds : ELedge::Found;
		}
		if (!bCrowds)
		{
			MarkLedgeSpotTested(Search.TestedBits, SpotIdx);
		}
	}
	return Search.Next < All ? ELedge::Looking : ELedge::None;
}

/** Past a rim her round base sinks, by up to its radius. The ledge she came from is that much above her own feet. */
double FMurimHeroFeet::RimAboveCm(const IMurimHeroFloor& Floor) const
{
	FVector Top;
	FVector Ignored;
	double BelowZ = Floor.FindTop(HeroCm, GMostSunkCm, GFindDownCm, Top, Ignored) ? Top.Z : -UE_BIG_NUMBER;
	if (HeroCm.Z - BelowZ < GHoversCm)
	{
		return 0.0; // She stands on it. What rises behind her is a bench or a wall
	}
	// The rim is no further off than her radius, but twice as far along her way if that crosses it at a slant.
	for (double Back = GRimLookCm; Back <= 2.0 * GMostSunkCm; Back += GRimLookCm)
	{
		if (!Floor.FindTop(HeroCm - HeadingDir * Back, GMostSunkCm, GFindDownCm, Top, Ignored))
		{
			continue;
		}
		if (Top.Z - BelowZ > GDeepestRestCm) // More than any riser of a flight
		{
			return FMath::Max(0.0, Top.Z - HeroCm.Z);
		}
		BelowZ = Top.Z;
	}
	return 0.0;
}

/** Down a flight every tread leads to the next lower one. At a rim it ends, and the level there is the last. */
double FMurimHeroFeet::LevelToward(const FVector& ToCm, const IMurimHeroFloor& Floor) const
{
	const int32 Parts = FMath::Max(1, FMath::CeilToInt32(FVector::Dist2D(HeroCm, ToCm) / GTreadLookCm));
	double LevelZ = HeroCm.Z;
	for (int32 Part = 0; Part <= Parts; ++Part) // From the tread under her, which may be some way below her own line
	{
		const FVector On = FMath::Lerp(HeroCm, ToCm, static_cast<double>(Part) / Parts);
		FVector Top;
		FVector Ignored;
		if (!Floor.FindSurface(FVector(On.X, On.Y, LevelZ), GFindUpCm, GFindDownCm, Top, Ignored) ||
		    LevelZ - Top.Z > GDeepestRestCm)
		{
			break;
		}
		LevelZ = Top.Z;
	}
	return LevelZ;
}

bool FMurimHeroFeet::ShortenToRim(FHold& Hold, const FVector& AimCm, double YawDeg, const IMurimHeroFloor& Floor) const
{
	const double LevelZ = LevelToward(StopCm, Floor);
	if (Hold.bFound && LevelZ - Hold.AtCm.Z <= GDeepestRestCm)
	{
		return false;
	}
	const FVector Along = MurimHeroMath::YawQuat(YawDeg).GetForwardVector();
	for (double Back = GLedgeStepCm; Back <= GShortenCm; Back += GLedgeStepCm)
	{
		const FVector Spot = FVector(AimCm.X, AimCm.Y, LevelZ) - HeadingDir * Back;
		if (FVector::Dist2D(Spot, OtherCm) >= GBesideEachOtherCm && TakeLedge(Hold, Spot, Along, Floor))
		{
			return true;
		}
	}
	return false;
}

void FMurimHeroFeet::LookAnew(FFoot& Foot, const FVector& AimCm, double YawDeg, const IMurimHeroFloor& Floor) const
{
	Foot.Known = FindHold(AimCm, YawDeg, Floor);
	const FVector Ahead = MurimHeroMath::YawQuat(YawDeg).GetForwardVector();
	const bool bUpAFlight = Foot.Known.bClimbs && !Foot.Known.bFound;
	const FVector Out = bUpAFlight ? FVector::ZeroVector : OutOfWall(Foot.Known.AtCm, Ahead, Floor);
	const FVector InFront = AimCm + Out;
	if (!Out.IsZero())
	{
		Foot.Known = FindHold(InFront, YawDeg, Floor); // The ground behind a wall is not where she steps
	}
	// The search needs an aim that stays where it is. While she still moves, the stride is shortened instead.
	Foot.bOnLedge = bSettling && !bAtRest && ShortenToRim(Foot.Known, InFront, YawDeg, Floor);
	Foot.KnownAimCm = AimCm;
	Foot.KnownYawDeg = YawDeg;
	Foot.bKnownForRest = bSettling;
	Foot.bKnownAtRest = bAtRest;
	Foot.bCrowds = false;
	const bool bUnfit = Foot.bMakesRoom || !IsFitForRest(Foot.Known.AtCm, Foot.Known.bFound);
	Foot.Search = FLedgeSearch{AimCm, YawDeg, 0, bAtRest && bUnfit}; // Begins with the next frame
}

void FMurimHeroFeet::LookOn(FFoot& Foot, const IMurimHeroFloor& Floor) const
{
	const ELedge Ledge = KeepOnLedge(Foot.Known, Foot.Search, Floor);
	Foot.Search.bLooking = Ledge == ELedge::Looking;
	Foot.bCrowds = Ledge == ELedge::Crowds && !Foot.bMakesRoom;
	Foot.bOnLedge = !Foot.Search.bLooking;
	if (Ledge == ELedge::None && Foot.bMakesRoom)
	{
		Foot.Known.AtCm = Foot.Goal.Print.BallCm; // There is no better place. It stays
		Foot.Known.bFound = true;
	}
}

/** A search only when the aim has really moved, or when she comes to rest and other places are fit. */
FMurimHeroFeet::FHold FMurimHeroFeet::LookUpHold(FFoot& Foot, const FVector& AimCm, double YawDeg,
                                                 const IMurimHeroFloor& Floor) const
{
	const bool bSame = Foot.bKnown && Foot.bKnownForRest == bSettling &&
	                   FVector::Dist2D(AimCm, Foot.KnownAimCm) < (Foot.Search.bLooking ? GLookOnCm : GSameAimCm) &&
	                   FMath::Abs(FRotator::NormalizeAxis(YawDeg - Foot.KnownYawDeg)) < GSameAimDeg;
	// On the way to a stop only the stride was shortened. Where that found no place, the search round her is still to
	// come.
	const bool bToFind = bAtRest && !Foot.bKnownAtRest && !IsFitForRest(Foot.Known.AtCm, Foot.Known.bFound);
	if (bSame && !Foot.Search.bLooking && !bToFind)
	{
		return Foot.Known;
	}
	if (bSame && !bToFind)
	{
		LookOn(Foot, Floor);
	}
	else
	{
		LookAnew(Foot, AimCm, YawDeg, Floor);
	}
	Foot.bOnGround = Foot.Known.bFound;
	Foot.bKnown = Foot.Known.bFound || Foot.Search.bLooking || Foot.bOnLedge; // That there is no place is an answer too
	return Foot.Known;
}

FMurimHeroFeet::FHold FMurimHeroFeet::KeepHold(FFoot& Foot, const FVector& AimCm, double YawDeg,
                                               const FMurimHeroFootPlan& Plan, const IMurimHeroFloor& Floor) const
{
	// Changing stride at a stair can put the next strike a tread away. A stop keeps the safe spot at a rim.
	if (Foot.bHeld && (!bNewSource || bSettling) && !Foot.Search.bLooking &&
	    FVector::Dist2D(AimCm, Foot.HeldAimCm) < GReaimCm && (!bSettling || IsFitForRest(Foot.HeldCm, Foot.bOnGround)))
	{
		return FHold{Foot.HeldCm, FVector::UpVector, true, Foot.bOnGround};
	}
	const FHold Hold = LookUpHold(Foot, AimCm, YawDeg, Floor);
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

bool FMurimHeroFeet::IsFlatClearGround(const FFoot& Foot, const FVector& ToCm, double CenterTop) const
{
	const FMurimHeroFootGoal& Goal = Foot.Goal;
	const FVector& At = Goal.Print.BallCm;
	return Foot.bHasPlace && !Foot.bHeld && !Foot.Known.bBroken && !Foot.bTrailing && FMath::Abs(ToCm.Z - At.Z) < 1.0 &&
	       FMath::Abs(Goal.LandCm.Z - At.Z) < 1.0 && Goal.Normal.Z > 0.995 && FMath::Abs(CenterTop - At.Z) < 1.0 &&
	       FMath::Abs(Goal.UnderToesCm - At.Z) < 1.0;
}

double FMurimHeroFeet::UnderSole(const FVector& Probe, const FVector& Across, double AtZ,
                                 const IMurimHeroFloor& Floor) const
{
	// Under both edges of the sole, because one line in the middle can follow a joint between the slabs.
	double Highest = FMurimHeroFootGoal::NoGround;
	for (const double Beside : {-GPatchCm, GPatchCm})
	{
		FVector Top;
		FVector Ignored;
		const FVector From(Probe.X + Across.X * Beside, Probe.Y + Across.Y * Beside, AtZ);
		if (!Floor.FindTop(From, GFindUpCm, 10.0, Top, Ignored) || Top.Z <= Highest)
		{
			continue;
		}
		// The sole is held back from a wall after this pass. A toe probe
		// beyond it can still see a raised floor on the other side.
		if (Top.Z > AtZ + GBrokenCm)
		{
			const FVector Up(0.0, 0.0, GWallsAtCm);
			if (Floor.ClearLength(HeroCm + Up, Top + Up, GHalfLegCm) < FVector::Dist(HeroCm, Top) - 0.1)
			{
				continue;
			}
		}
		Highest = Top.Z;
	}
	return Highest;
}

/** The final strike can change both the spot and yaw. Probe after those changes and reuse only an unmoved heel. */
void FMurimHeroFeet::CheckPlantedHeel(FFoot& Foot, const IMurimHeroFloor& Floor, bool bOnTreads) const
{
	FMurimHeroFootGoal& Goal = Foot.Goal;
	if (!Goal.bPlanted || Goal.bAtRim || bOnTreads)
	{
		Foot.PlantedHeelCm.Reset();
		return;
	}
	const FVector Along = MurimHeroMath::YawQuat(Goal.Print.YawDeg).GetForwardVector();
	const FVector Heel = Goal.Print.BallCm - Along * FMurimHeroRig::HeelToBallCm;
	if (!Foot.PlantedHeelCm.IsSet() || !Foot.PlantedHeelCm.GetValue().Equals(Heel))
	{
		Foot.PlantedHeelCm = Heel;
		Foot.PlantedHeightCm = UnderSole(Heel, FVector(-Along.Y, Along.X, 0.0), Goal.Print.BallCm.Z, Floor);
	}
	Goal.UnderHeelCm = Foot.PlantedHeightCm;
}

void FMurimHeroFeet::ClearGround(FFoot& Foot, const FVector& ToCm, const FMurimHeroFeetInput& Input,
                                 const IMurimHeroFloor& Floor) const
{
	FMurimHeroFootGoal& Goal = Foot.Goal;
	const FVector& At = Goal.Print.BallCm;
	const FVector Along = MurimHeroMath::YawQuat(Goal.Print.YawDeg).GetForwardVector();
	const FVector Across(-Along.Y, Along.X, 0.0);
	const auto TopAt = [&](const FVector& Probe) { return UnderSole(Probe, Across, At.Z, Floor); };
	const double CenterTop = TopAt(At);
	const FVector Toes = Along * FMurimHeroRig::ToeAheadCm;
	Goal.UnderToesCm = FMath::Max3(CenterTop, TopAt(At - Along * GPastEdgeCm), TopAt(At + Toes));
	Goal.UnderHeelCm = TopAt(At - Along * FMurimHeroRig::HeelToBallCm);
	// A fully extended trailing leg can bring the sandal past its target. Probe its path too.
	if (FVector::DotProduct(Input.RootCm - At, Along) > GTrailingReachCm)
	{
		const int32 Side = &Foot == &Feet[0] ? 0 : 1;
		const FVector Onward = Input.PosedPrint[Side].BallCm + FVector(Input.VelocityCmPerSec * Input.Dt, 0.0);
		Goal.UnderToesCm = FMath::Max3(Goal.UnderToesCm, TopAt(Onward), TopAt(Onward + Toes));
	}
	// On flat streets with a level foothold ahead, skip the four lookahead probes (8 complex traces per swinging foot).
	double Top = Goal.UnderToesCm;
	if (!IsFlatClearGround(Foot, ToCm, CenterTop))
	{
		const FVector Going = Input.Dt > 0.0 ? (At - Foot.BeforeCm) * (GSeeStepSec / Input.Dt) : FVector::ZeroVector;
		// Looking past the landing would lift the foot for the following riser just as it should settle.
		const FVector Soon = Going.GetClampedToMaxSize2D(FMath::Min(GSeeStepCm, FVector::Dist2D(At, ToCm)));
		// On the way down the foot is over the upper step for a while. That one counts too, not only what comes next.
		for (const FVector& Probe :
		     {At + Along * (FMurimHeroRig::ToeAheadCm + 3.0), FMath::Lerp(At, ToCm, 0.12), At + Soon, At + Soon + Toes})
		{
			Top = FMath::Max(Top, TopAt(Probe));
		}
	}
	const double Need = Top > At.Z + 1.0 ? FMath::Max(0.0, Top + GClearOfStepCm - At.Z - Goal.LiftCm) : 0.0;
	double Off = Foot.ExtraLiftCm - Need;
	MurimHeroMath::DecaySpring(Off, Foot.ExtraLiftSpeed, Need > Foot.ExtraLiftCm ? 0.014 : 0.05, Input.Dt);
	Foot.ExtraLiftCm = FMath::Max(0.0, Need + Off);
}

/** Adds what the ground asks for. Whatever is still being eased in, the goal itself is never inside a step. */
void FMurimHeroFeet::RaiseOverGround(FFoot& Foot, double Share, double Dt) const
{
	FMurimHeroFootGoal& Goal = Foot.Goal;
	const double Under = Goal.UnderToesCm - Goal.Print.BallCm.Z;
	// Another clip may take the foot back to an earlier part of its swing. What had faded by then does not come back at
	// once.
	Foot.ExtraLiftCm *= Share > Foot.ExtraShare ? Foot.ExtraShare / Share : 1.0;
	Foot.ExtraShare = Share;
	Goal.LiftCm += Foot.ExtraLiftCm * Share;
	// Over ground higher than where it is going, it keeps clear of that ground too, for as long as it has far to go.
	if (Under > GHardlyCm)
	{
		double Way = ClearFor(FVector::Dist2D(Goal.LandCm, Goal.Print.BallCm));
		double UpPerSec = GHurryUpCmPerSec;
		if (Under < GBrokenCm)
		{
			// Slabs and worn edges. A foot that leaves the ground does not hop over them, it goes up as it goes along.
			Way = FMath::Min(Way, FVector::Dist2D(Foot.LeftCm, Goal.Print.BallCm) * GLeavingPerCm);
			UpPerSec = PaceCmPerSec > GJogPace ? GHurryUpCmPerSec : GWalkUpCmPerSec;
		}
		const double Risen = Foot.LastOverCm + UpPerSec * Dt;
		Goal.LiftCm = FMath::Max(Goal.LiftCm, Under + FMath::Min3(Way, GLandingClearCm, Risen));
	}
	Goal.LiftCm = FMath::Max(Goal.LiftCm, Under);
	// Past an edge the step under it is gone at once. The foot comes down from there, and is not put down.
	Goal.LiftCm = FMath::Max(Goal.LiftCm, Foot.BeforeZ - ReachIn(Dt) - Goal.Print.BallCm.Z);
	if (Goal.LandSec > 0.0 && FVector::DotProduct(Goal.LandCm - Foot.LeftCm, Goal.Normal) > GPlacedDownCm)
	{
		// Looking ahead can discover a higher tread all at once. Spread the extra lift over the way to it.
		// The ground already under the toes takes precedence, however fast it rises.
		const double Rise = FMath::Max(GFirstRiseCmPerSec, PaceCmPerSec * GRisePerCm) * Dt;
		const double Most = Foot.BeforeZ + Rise - Goal.Print.BallCm.Z;
		Goal.LiftCm = FMath::Max3(0.0, Under, FMath::Min(Goal.LiftCm, Most));
	}
	if (Goal.LandSec > 0.0 && Foot.bCommitted && FMath::Abs(Goal.LandCm.Z - Foot.LeftCm.Z) > GPlacedDownCm &&
	    PaceCmPerSec > GJogPace)
	{
		// As the strike approaches the swing has to finish coming down. Keep the edge and
		// the same limit on travel as the rest of the step.
		const double Room =
		    FMath::Max3(Under, Foot.BeforeZ - ReachIn(Dt) - Goal.Print.BallCm.Z, Goal.LandSec * GApproachCmPerSec);
		Goal.LiftCm = FMath::Min(Goal.LiftCm, Room);
	}
	Foot.LastOverCm = FMath::Max(0.0, Goal.LiftCm - FMath::Max(0.0, Under));
}

/** How far a foot in the air may go in this time. A little more than it does on level ground at her pace. */
double FMurimHeroFeet::ReachIn(double Sec) const
{
	return GStepWayCm + Sec * (PaceCmPerSec > GSprintPace ? GSprintFoot
	                           : PaceCmPerSec > GJogPace  ? GJogFoot
	                                                      : GWalkFoot);
}

/**
 * Every change of aim in the air comes through here, whether another clip begins, she slows down or stops, a flight
 * ends or a rim is near. A new place that cannot be reached in the time left is refused as long as the old one will do.
 * The next step makes up for it.
 */
FMurimHeroFeet::FHold FMurimHeroFeet::Retarget(FFoot& Foot, const FHold& Found, double LeftSec) const
{
	const FVector& At = Foot.Goal.Print.BallCm;
	const FVector& Old = Foot.Goal.LandCm;
	const double Way = FVector::Dist(Found.AtCm, At);
	// All but down on one tread, it does not turn back to another.
	const bool bOverPlace = Foot.Swung > 0.95 && Foot.Goal.LiftCm < GStrikeCm && FVector::Dist(At, Old) < GStrikeCm;
	const bool bAllButDown = Foot.Mode == EMode::Swing && FMath::Abs(Found.AtCm.Z - Old.Z) > GPlacedDownCm &&
	                         (LeftSec < GAllButDownSec || (bOverPlace && Found.AtCm.Z < Old.Z));
	const bool bRefused = bAllButDown || Way > ReachIn(LeftSec);
	const bool bOldWillDo =
	    Foot.bHasPlace && FVector::Dist(Old, At) < Way && (!bSettling || IsFitForRest(Old, Foot.bOnGround));
	if (!bRefused || !bOldWillDo || FVector::Dist(Found.AtCm, Old) < GSameSpotCm)
	{
		return Found;
	}
	Foot.bCommitted = true;
	return FHold{Old, Foot.Goal.Normal, true, true};
}

/**
 * Moves a foot in the air on toward its place. It travels, and is never put there, wherever that place may be now.
 * Where the clip would throw it on to another tread, it goes evenly over the time it has left instead.
 */
double FMurimHeroFeet::Travel(FFoot& Foot, const FHold& Hold, const FVector2D& ByClip, double LeftSec, double Dt) const
{
	const FVector& From = Foot.Goal.Print.BallCm;
	const double Share = MurimHeroMath::StepShare(ByClip.X, ByClip.Y);
	const bool bTreads =
	    Hold.bBroken || FMath::Abs(Hold.AtCm.Z - From.Z) > GBrokenCm; // On level ground the clip is right
	Foot.EvenSec = LeftSec > Foot.EvenSec ? 0.0 : Foot.EvenSec;       // It was for the step before
	Foot.bReaimed |= bNewSource || !Foot.bHasPlace || FVector::Dist(Hold.AtCm, Foot.Goal.LandCm) > GSameSpotCm;
	const bool bThrows = Share * FVector::Dist(Hold.AtCm, From) > ReachIn(Dt) - GLiftOnTopCm;
	// Where she spins round, its place goes round with her, faster than a foot can follow with the clip.
	const bool bSpins = FMath::Abs(YawRate) > GSpinsDegPerSec;
	if (bThrows && Foot.EvenSec <= 0.0 && (bNewSource || ((bTreads || bSpins) && Foot.bReaimed)))
	{
		Foot.EvenSec = LeftSec + Dt;
	}
	const FVector2D Pace = Foot.EvenSec > 0.0 ? EvenPace(ByClip, Foot.EvenSec, LeftSec, Dt) : ByClip;
	MoveFoot(Foot, Hold, Foot.LandYawDeg, Pace.X, Pace.Y);
	// On a descent the clock can reach the last frame before the swing curve does.
	if (Foot.bCommitted && LeftSec < Dt && Dt > 0.0)
	{
		double& Height = Foot.Goal.Print.BallCm.Z;
		Height = FMath::Min(Height, Hold.AtCm.Z + GPlacedDownCm * FMath::Max(0.0, LeftSec) / Dt);
	}
	return MurimHeroMath::StepShare(Pace.X, Pace.Y);
}

/** The leg hangs from her hips and comes round with them. Left behind, the outer foot would cross to the other side. */
void FMurimHeroFeet::SwingRound(FFoot& Foot, const FMurimHeroFeetInput& Input) const
{
	// At speed a corner turns the hips under her as well. Left behind by them this leg would reach out wide.
	const bool bRunsRound = Input.VelocityCmPerSec.Size() > GRunsRoundCmPerSec &&
	                        (!bTurnsOnBall || Input.bRunningStride) && !Foot.Known.bBroken;
	if (!Input.bGoesRound && !bRunsRound && !(Input.bRoundingPlant && !Foot.Known.bBroken))
	{
		return;
	}
	const double Share =
	    FMath::Min(1.0, Foot.ArcCm / GRoundFromCm) * (1.0 - MurimHeroMath::Ease((Foot.Swung - 0.6) / 0.35));
	const FVector Off = Foot.Goal.Print.BallCm - Input.RootCm;
	const FVector Round = Off.RotateAngleAxis(YawRate * Input.Dt * Share, FVector::UpVector);
	Foot.Goal.Print.BallCm += FVector(Round.X - Off.X, Round.Y - Off.Y, 0.0);
	// The heel may turn over the ball even before the sole is clear.
	const double Heel = Input.bPivoting ? FMath::Max(Share, 1.0 - MurimHeroMath::Ease(Foot.Swung / 0.5)) : Share;
	Foot.Goal.Print.YawDeg = FRotator::NormalizeAxis(Foot.Goal.Print.YawDeg + YawRate * Input.Dt * Heel);
	const bool bLeft = &Foot == &Feet[0];
	if (bRunsRound)
	{
		// She goes off to the side of where it left the ground. It comes in under its own hip on the way past her.
		const FVector Right = MurimHeroMath::YawQuat(Input.FacingYawDeg).GetRightVector() * (bLeft ? -1.0 : 1.0);
		const double Out = FVector::DotProduct(Foot.Goal.Print.BallCm - Input.RootCm, Right);
		const double Most = Input.VelocityCmPerSec.Size() * Input.Dt;
		const double In = FMath::Clamp(FMath::Clamp(Out, 0.0, GSwingsWideCm) - Out, -Most, Most) * Share;
		Foot.Goal.Print.BallCm += FVector(Right.X * In, Right.Y * In, 0.0);
	}
	PassStandingLeg(Foot, Input, bLeft, Share);
}

void FMurimHeroFeet::PassStandingLeg(FFoot& Foot, const FMurimHeroFeetInput& Input, bool bLeft, double Share) const
{
	// It passes the one that stands on its own side and not through that leg.
	const FVector Gap = MurimHeroMath::YawQuat(-Input.FacingYawDeg)
	                        .RotateVector(Foot.Goal.Print.BallCm - Feet[bLeft ? 1 : 0].Goal.Print.BallCm);
	const double Near = 1.0 - MurimHeroMath::Ease((FMath::Abs(Gap.X) - GPassesNearCm) / GPassesNearCm);
	const double Across = (GPassesBesideCm - (bLeft ? -Gap.Y : Gap.Y)) * Near;
	if (Across > 0.0 && FMath::Abs(YawRate) > 1.0)
	{
		const double Push = FMath::Min(Across, GPassesCmPerSec * Input.Dt) * Share;
		Foot.Goal.Print.BallCm +=
		    MurimHeroMath::YawQuat(Input.FacingYawDeg).RotateVector(FVector(0.0, bLeft ? -Push : Push, 0.0));
	}
}

void FMurimHeroFeet::BeginSwing(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan) const
{
	const bool bLeaves = Foot.Mode != EMode::Swing;
	if (bLeaves)
	{
		// She folds the leg to bring it through from behind her. A foot that leaves from ahead of her only steps on.
		const FVector Ahead = MurimHeroMath::YawQuat(Input.FacingYawDeg).GetForwardVector();
		const double ToGo = Plan.PrintCm.X - FVector::DotProduct(Foot.Goal.Print.BallCm - Input.RootCm, Ahead);
		Foot.ArcShare = Plan.ThroughCm > 1.0 ? FMath::Clamp(ToGo / Plan.ThroughCm, GLeastArcShare, 1.0) : 1.0;
	}
	Foot.ArcCm = bLeaves ? FMath::Max(Foot.ArcCm, Foot.Goal.RollCm.Z) : Foot.ArcCm;
	Foot.ExtraShare = bLeaves ? 1.0 : Foot.ExtraShare;
	Foot.Goal.TipDeg = 0.0;
	Foot.bSettled = Foot.bMadeRoom = Foot.bClosedUp = false;
	Foot.LeftCm = bLeaves ? Foot.Goal.Print.BallCm : Foot.LeftCm;
	Foot.bHurried = bNewSource || (Foot.bHurried && !bLeaves);
	Foot.bCommitted &= !bLeaves && !bNewSource;
	Foot.EvenSec = bLeaves ? 0.0 : Foot.EvenSec;
	Foot.bReaimed &= !bLeaves;
}

FVector FMurimHeroFeet::SwingTarget(const FFoot& Foot, const FMurimHeroFeetInput& Input,
                                    const FMurimHeroFootPlan& Plan) const
{
	const FVector Aim = CatchTarget(Foot, Input, Plan);
	const bool bLeft = &Foot == &Feet[0];
	const FMurimHeroFootGoal& Other = Feet[bLeft ? 1 : 0].Goal;
	// The old support starts lifting just before the other sandal lands.
	// Keep its place reserved until the heel has passed it.
	if (!Input.bRoundingPlant || (!Other.bPlanted && Other.LiftCm > 5.0))
	{
		return Aim;
	}
	// Reserve room for the heel to come around after the ball lands.
	// Aim a little into the new heading, then check the floor at that point.
	constexpr double ApartCm = 21.0;
	const FVector Gap = Aim - Other.Print.BallCm;
	const double Lead = FMath::Clamp(Input.TurnLeftDeg, -28.0, 28.0);
	const FQuat Heading = MurimHeroMath::YawQuat(Input.FacingYawDeg + Lead);
	const FVector Out = Heading.GetRightVector() * (bLeft ? -1.0 : 1.0);
	// If the support is already wide, reaching beyond it would leave
	// this foot trailing the instant she drives out of the turn.
	const double Across = FVector::DotProduct(Other.Print.BallCm - Input.RootCm, Out);
	// If the support has crossed the new heading, the arriving heel must clear its toes as they lift.
	const double Ahead = FVector::DotProduct(Gap, Heading.GetForwardVector());
	const double Toes = 4.0 * MurimHeroMath::Ease(Across / 5.0) * MurimHeroMath::Ease((Ahead - 12.0) / 8.0);
	const double Room = FMath::Max(0.0, ApartCm + Toes - Gap.Size2D());
	const double Advance = 2.0 * FMath::Clamp(Across - 4.0, 0.0, Room);
	// Project the other sole and this one onto the direction across the
	// hips. A turn can leave the other ball right in the path of the heel.
	const FVector Side = MurimHeroMath::YawQuat(Input.FacingYawDeg).GetRightVector() * (bLeft ? -1.0 : 1.0);
	const FVector Land = Aim + Out * Room + Heading.GetForwardVector() * Advance;
	const FVector Apart = Land - Other.Print.BallCm;
	const double SideGap = FVector::DotProduct(Apart, Side);
	const double Near = 1.0 - MurimHeroMath::Ease((Apart.Size2D() - 26.0) / 12.0);
	return Land + Side * (Near * FMath::Clamp(16.0 - SideGap, 0.0, 19.0));
}

bool FMurimHeroFeet::CanSteer(const FMurimHeroFeetInput& Input, const FHold& Hold)
{
	return Input.bRunningStride && !Hold.bBroken && Hold.bFound &&
	       FMath::Abs(Hold.AtCm.Z - Input.RootCm.Z) < GSameSlabCm;
}

/** A sprint start can refuse a distant landing that she can reach a little later as she turns and accelerates. */
bool FMurimHeroFeet::CanRetryLanding(const FFoot& Foot, const FMurimHeroFeetInput& Input, const FHold& Hold,
                                     double LeftSec) const
{
	const bool bSteering = FMath::Abs(YawRate) > 1.0 || FMath::Abs(Input.TurnLeftDeg) > 0.01;
	return bSteering && LeftSec > GSettledSec && !Foot.Goal.bAtRim && !Foot.bHeld && CanSteer(Input, Hold) &&
	       CanSteer(Input, Foot.Known);
}

/** Where a swinging foot comes down: looked up anew each frame until it has all but landed. */
FMurimHeroFeet::FHold FMurimHeroFeet::ChooseLanding(FFoot& Foot, const FMurimHeroFeetInput& Input,
                                                    const FMurimHeroFootPlan& Plan, const IMurimHeroFloor& Floor) const
{
	FHold Hold{Foot.Goal.LandCm, Foot.Goal.Normal, false, Foot.bHasPlace};
	if (Foot.bCommitted)
	{
		if (!CanRetryLanding(Foot, Input, Hold, Plan.SecToStrike))
		{
			return Hold;
		}
		Foot.bCommitted = false;
	}
	const bool bLeaves = Foot.Mode != EMode::Swing;
	Foot.LandYawDeg =
	    Input.FacingYawDeg + TurnToStrike(Input, Plan.SecToStrike) + Plan.YawDeg + 0.5 * BendDeg(Input, Plan);
	const FVector Aim = SwingTarget(Foot, Input, Plan);
	const FHold Found = KeepHold(Foot, Aim, Foot.LandYawDeg, Plan, Floor);
	if (!Foot.Search.bLooking)
	{
		// Her foot is still where the previous frame left it. On open
		// ground it has this frame as well to reach the new line of travel.
		const double Left = Plan.SecToStrike + (CanSteer(Input, Found) ? Input.Dt : 0.0);
		Hold = bLeaves ? Found : Retarget(Foot, Found, Left);
	}
	else if (bLeaves)
	{
		Hold.AtCm = Foot.Goal.Print.BallCm; // Until the search is over it stays, or goes on where it was going
	}
	// On uninterrupted paving she can steer until the sole is down.
	// A stair or an edge still needs an early choice of support.
	Foot.bCommitted |=
	    (!CanSteer(Input, Hold) && Plan.SecToStrike < GSettledSec) || (Plan.Swing > 0.95 && Plan.ArcCm < GStrikeCm);
	return Hold;
}

/** No foot swings through in a straight line. What it had of its curve has faded to this share by the last step. */
void FMurimHeroFeet::SwingAside(FFoot& Foot, const FMurimHeroFootPlan& Plan, const FHold& Hold, double FacingYawDeg,
                                double Left) const
{
	const double Step = FVector::DotProduct(Hold.AtCm - Foot.LeftCm, Hold.Normal);
	if (bNewSource || Hold.bBroken || FMath::Abs(Step) >= GBrokenCm)
	{
		return; // Between treads it has enough to do
	}
	const FVector2D Before = Foot.Mode != EMode::Swing ? FVector2D::ZeroVector : Plan.EarlierAsideCm;
	Foot.Goal.Print.BallCm +=
	    MurimHeroMath::YawQuat(FacingYawDeg).RotateVector(FVector(Plan.AsideCm - Before * Left, 0.0));
	Foot.Goal.Print.YawDeg =
	    FRotator::NormalizeAxis(Foot.Goal.Print.YawDeg + Plan.AsideDeg - Plan.EarlierAsideDeg * Left);
}

void FMurimHeroFeet::StepSwing(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan,
                               const IMurimHeroFloor& Floor) const
{
	// A pivot or a change of stride on the last frame of a landing can pull the sole across the stone.
	const bool bOverPlace =
	    Foot.Goal.LiftCm < GStrikeCm && FVector::Dist(Foot.Goal.Print.BallCm, Foot.Goal.LandCm) < GStrikeCm;
	const bool bFinish = bNewSource && Foot.Mode == EMode::Swing && Foot.bCommitted && Foot.bHasPlace &&
	                     Foot.Swung > 0.95 && Plan.SecToStrike < GSettledSec && (bTurnsOnBall || bOverPlace);
	BeginSwing(Foot, Input, Plan);
	Foot.bCommitted |= bFinish;
	const FHold Hold = ChooseLanding(Foot, Input, Plan, Floor);
	const double BeforeCm = Foot.Goal.LiftCm;
	Foot.Swung = Plan.Swing;
	SwingRound(Foot, Input);
	const double Left = 1.0 - Travel(Foot, Hold, FVector2D(Plan.EarlierSwing, Plan.Swing), Plan.SecToStrike, Input.Dt);
	SwingAside(Foot, Plan, Hold, Input.FacingYawDeg, Left);
	LiftTo(Foot, Plan, Foot.Mode != EMode::Swing || bNewSource, Input.Dt);
	Foot.Mode = EMode::Swing;
	Foot.Goal.bPlanted = false;
	Foot.Goal.LandCm = Hold.AtCm;
	Foot.bHasPlace = Hold.bFound; // Past an edge or out of sight there was only a guess
	Foot.Goal.LandSec = Plan.SecToStrike;
	KeepClear(Foot, Plan.Swing, BeforeCm, Input.Dt);
	ClearGround(Foot, Hold.AtCm, Input, Floor);
	RaiseOverGround(Foot, FMath::Min(1.0, (1.0 - Plan.Swing) * 6.0), Input.Dt);
	Foot.Goal.Load = MurimHeroMath::Ease((Plan.Swing - 0.35) / 0.5);
}

void FMurimHeroFeet::KeepClear(FFoot& Foot, double Swing, double BeforeCm, double Dt) const
{
	const double MostCm = Foot.bHurried ? GMostClearCm : GLandingClearCm;
	// Up first and then along: as it leaves by the way it has gone, later by the way it still has to go.
	const bool bLeaving = !Foot.bHurried && Swing < 0.5;
	const FVector& From = bLeaving ? Foot.LeftCm : Foot.Goal.LandCm;
	const double ToGo = FVector::Dist2D(From, Foot.Goal.Print.BallCm);
	const double UpPerSec = PaceCmPerSec > GJogPace ? GHurryUpCmPerSec : GWalkUpCmPerSec;
	const double Clear = FMath::Min(
	    FMath::Min3(bLeaving ? ToGo * GLeavingPerCm : ClearFor(ToGo), MostCm, BeforeCm + UpPerSec * Dt),
	    FMath::Max(FMath::Max(0.0, Foot.Goal.LandSec) * GClearDownCmPerSec, // Gone by the strike, wherever that is
	               BeforeCm - UpPerSec * Dt));
	Foot.Goal.LiftCm = Foot.ArcCm = FMath::Max(Foot.ArcCm, Clear);
}

void FMurimHeroFeet::LiftTo(FFoot& Foot, const FMurimHeroFootPlan& Plan, bool bChanged, double Dt) const
{
	const bool bGoesOn = Foot.Mode != EMode::Planted && Foot.bFlew && Dt > 0.0;
	const double ArcCm = Plan.ArcCm * Foot.ArcShare;
	const double EarlierArcCm = Plan.EarlierArcCm * Foot.ArcShare;
	if (bChanged || (bGoesOn && FMath::Abs(Foot.PlanArcCm - EarlierArcCm) > GSameArcCm))
	{
		// From where it is and as fast as it goes. Only a foot that leaves the ground begins with the plan's own speed.
		const double From = bGoesOn ? EarlierArcCm : ArcCm;
		Foot.ArcOffsetCm = Foot.ArcCm - From;
		Foot.ArcOffsetSpeed = bGoesOn ? FMath::Clamp(Foot.ArcSpeed - (ArcCm - EarlierArcCm) / Dt,
		                                             -GMostLiftCarryCmPerSec, GMostLiftCarryCmPerSec)
		                              : 0.0;
		// With little time left the old height has to be gone by the strike, or the foot is late for the whole contact.
		Foot.ArcHalfLifeSec =
		    FMath::Clamp(Plan.SecToStrike * GLiftGoneShare, GLeastLiftHalfLifeSec, GLiftOffHalfLifeSec);
	}
	MurimHeroMath::DecaySpring(Foot.ArcOffsetCm, Foot.ArcOffsetSpeed, Foot.ArcHalfLifeSec, Dt);
	Foot.PlanArcCm = ArcCm;
	Foot.ArcCm = FMath::Max(0.0, ArcCm + Foot.ArcOffsetCm);
	Foot.Goal.LiftCm = Foot.ArcCm;
}

void FMurimHeroFeet::BeginCatch(FFoot& Foot, const FVector& ToCm, double StaySec) const
{
	const double Far = FVector::Dist2D(Foot.Goal.Print.BallCm, ToCm);
	Foot.Coast = Foot.Mode == EMode::Swing && !Foot.bTrailing && Foot.ArcCm > GLowEnoughCm ? 1.0 : 0.0;
	Foot.Mode = EMode::Catch;
	Foot.CatchSec = 0.0;
	const double MostSec = bComesToRest ? GTipsSec : 0.26; // Nothing hurries the last step of a walk
	Foot.CatchLength =
	    FMath::Clamp((0.11 + Far / 450.0 + Foot.ArcCm / 200.0) * MostSec / 0.26, GLeastCatchSec, MostSec);
	// A foot that has to leave again soon comes down sooner, or it would never have stood.
	Foot.CatchLength = FMath::Clamp(StaySec * GCatchShare, GLeastCatchSec, Foot.CatchLength);
	Foot.CatchArcCm = FMath::Clamp(2.5 + Far * 0.12, 2.5, 9.0);
	if (Foot.ArcCm <= 0.0 && Far > GRestErrorCm)
	{
		Foot.CatchArcCm = FMath::Max(Foot.CatchArcCm, GLeastStepArcCm);
	}
	Foot.CatchFromCm = Foot.Goal.LiftCm;
	Foot.CatchTipDeg = Foot.Goal.TipDeg = 0.0;
	if (bComesToRest && Foot.CatchFromCm > 0.0 && Far > GTipsFromCm)
	{
		// Caught on its way it goes on as it hangs, toes last, and no higher than it is.
		Foot.CatchTipDeg = FMath::Min(Far, GMostTipDeg);
		Foot.CatchArcCm = FMath::Max(2.0, Foot.CatchArcCm - Foot.CatchFromCm);
	}
	Foot.ExtraLiftCm = Foot.ExtraLiftSpeed = 0.0;
	Foot.ExtraShare = 1.0;
	Foot.Goal.bPlanted = false;
	Foot.bHeld = Foot.bCommitted = Foot.bHasPlace = false;
	Foot.EvenSec = 0.0;
	Foot.bReaimed = false;
}

bool FMurimHeroFeet::IsThere(const FMurimHeroPrint& Print, const FHold& Hold, double YawDeg)
{
	return FVector::Dist(Hold.AtCm, Print.BallCm) < GLeastStepCm &&
	       FMath::Abs(FRotator::NormalizeAxis(YawDeg - Print.YawDeg)) < GLeastStepDeg;
}

/** The last step of a stop clip, when the foot stands where the clip would put it. Decided once, as the clip lifts it.
 */
bool FMurimHeroFeet::SkipsStep(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan,
                               const IMurimHeroFloor& Floor) const
{
	const bool bLeaves = !Foot.bWasLifted;
	Foot.bWasLifted = true;
	if (bLeaves && bAtRest && Foot.Mode == EMode::Planted)
	{
		const double Yaw = Input.FacingYawDeg + Plan.YawDeg;
		const FHold Hold = KeepHold(Foot, AimFor(Input, Plan, Foot.Goal.Normal), Yaw, Plan, Floor);
		Foot.bWasLifted = !Foot.Search.bLooking; // Asks again until it knows where it would go
		const bool bWaits = StillSec <= 0.0 && IsFitForRest(Foot.Goal.Print.BallCm, Foot.bOnGround);
		Foot.bSkips = Foot.Search.bLooking || bWaits || IsThere(Foot.Goal.Print, Hold, Yaw);
	}
	Foot.bSkips &= bAtRest && Foot.Mode == EMode::Planted;
	return Foot.bSkips;
}

void FMurimHeroFeet::StepWithClip(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan,
                                  const IMurimHeroFloor& Floor) const
{
	Foot.bTrailing = false;
	if (SkipsStep(Foot, Input, Plan, Floor))
	{
		StepPlanted(Foot, Input, Plan);
		return;
	}
	StepSwing(Foot, Input, Plan, Floor);
}

/** It does not leave before it knows where to go, and not at all for the place where it stands. */
bool FMurimHeroFeet::StaysDown(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan,
                               const IMurimHeroFloor& Floor) const
{
	const double Yaw = Input.FacingYawDeg + Plan.YawDeg;
	const FHold Hold = KeepHold(Foot, CatchTarget(Foot, Input, Plan), Yaw, Plan, Floor);
	const FMurimHeroPrint& Print = Foot.Goal.Print;
	const bool bStands = Foot.CatchFromCm <= 0.0;
	Foot.Goal.bPlanted = bStands;
	if (Foot.Search.bLooking)
	{
		return true;
	}
	if (!bAtRest || !IsThere(Print, Hold, Yaw))
	{
		return false;
	}
	if (bStands)
	{
		Stand(Foot);
		return true;
	}
	Foot.CatchArcCm = 0.0; // Over its place already. It only has to come down
	return false;
}

/** After a stop against an obstacle the supporting foot may already be
 *  where the other one means to land. Leave room to put the heel down. */
FVector FMurimHeroFeet::CatchTarget(const FFoot& Foot, const FMurimHeroFeetInput& Input,
                                    const FMurimHeroFootPlan& Plan) const
{
	const FVector Aim = AimFor(Input, Plan, Foot.Goal.Normal);
	const bool bLeft = &Foot == &Feet[0];
	const FFoot& Other = Feet[bLeft ? 1 : 0];
	if (!bSettling || SunkCm > 0.0 || !Other.Goal.bPlanted || Other.bOnLedge || Foot.bOnLedge ||
	    FMath::Abs(Other.Goal.Print.BallCm.Z - Aim.Z) > GSameSlabCm)
	{
		return Aim;
	}
	const FVector Out = MurimHeroMath::YawQuat(Input.FacingYawDeg).GetRightVector() * (bLeft ? -1.0 : 1.0);
	const auto Heel = [](const FVector& Ball, double YawDeg)
	{ return Ball - MurimHeroMath::YawQuat(YawDeg).GetForwardVector() * GHeelRestCm; };
	const FMurimHeroPrint& Support = Other.Goal.Print;
	const FVector Gap = Heel(Aim, Input.FacingYawDeg + Plan.YawDeg) - Heel(Support.BallCm, Support.YawDeg);
	const double Cross = FMath::Clamp(FVector::DotProduct(Support.BallCm - Input.RootCm, Out), 0.0, 5.0);
	const double Room =
	    FMath::Min(GPassesBesideCm + Cross - FVector::DotProduct(Gap, Out), 18.0 + Cross - Gap.Size2D());
	return Aim + Out * FMath::Clamp(Room, 0.0, 11.0 + Cross);
}

bool FMurimHeroFeet::OverLanding(const FFoot& Foot)
{
	return Foot.bHasPlace && Foot.Goal.LiftCm < GStrikeCm &&
	       FVector::Dist2D(Foot.Goal.Print.BallCm, Foot.Goal.LandCm) < GStrikeCm;
}

/** Takes a quick step across to where it lands. False when that has moved so far that the step had to begin anew. */
bool FMurimHeroFeet::CrossOver(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan,
                               const IMurimHeroFloor& Floor) const
{
	const double Earlier = (Foot.CatchSec - Input.Dt) / Foot.CatchLength;
	const double Now = FMath::Min(1.0, Foot.CatchSec / Foot.CatchLength);
	const double Yaw = Input.FacingYawDeg + Plan.YawDeg;
	// Where the foot will belong when it lands. By then the body has moved on over it.
	FMurimHeroFootPlan Landing = Plan;
	Landing.SecToStrike = FMath::Max(Plan.SecToStrike, Foot.CatchLength * GCatchLands - Foot.CatchSec);
	Landing.PrintCm.X -= Plan.bPlant ? Input.VelocityCmPerSec.Size() * (Landing.SecToStrike - Plan.SecToStrike) : 0.0;
	const double LeftSec = FMath::Max(0.0, Foot.CatchLength * GCatchLands - Foot.CatchSec);
	// At a late pivot catch the toe is already on its way down over a
	// sound foothold. Finish there before following another request.
	Foot.bCommitted |= Input.bPivoting && Earlier >= 0.5 && OverLanding(Foot);
	const FHold Found = Foot.bCommitted ? FHold{Foot.Goal.LandCm, Foot.Goal.Normal, true, Foot.bHasPlace}
	                                    : KeepHold(Foot, CatchTarget(Foot, Input, Landing), Yaw, Plan, Floor);
	const bool bMoved = Foot.bHasPlace && FVector::Dist(Found.AtCm, Foot.Goal.LandCm) > GSameSpotCm;
	if (bMoved && !Foot.Search.bLooking && FVector::Dist(Found.AtCm, Foot.Goal.Print.BallCm) > ReachIn(LeftSec))
	{
		// This step has its own time and not the clip's. So it begins anew, from the height it has.
		const bool bComesBack = Foot.Goal.bComesBack;
		BeginCatch(Foot, Found.AtCm, Plan.bPlant && !bSettling ? Plan.SecToLift : GClosingSec);
		Foot.CatchArcCm = 0.0;
		Foot.Goal.bComesBack = bComesBack;
		return false;
	}
	// From the ground it goes up first and then across. One that is up already need not wait.
	const double Lead =
	    (Foot.CatchTipDeg > 0.0 ? GPeelsShare : GCatchLead) * FMath::Max(0.0, 1.0 - Foot.CatchFromCm / GClearOfStepCm);
	const auto Across = [Lead](double Alpha)
	{ return MurimHeroMath::Ease(FMath::Max(0.0, Alpha - Lead) / (GCatchLands - Lead)); };
	if (!Foot.Search.bLooking) // It waits over the ground for as long as it does not know better
	{
		const FHold Hold = Foot.bCommitted ? Found : Retarget(Foot, Found, LeftSec);
		Foot.LandYawDeg = Yaw;
		Travel(Foot, Hold, FVector2D(Across(Earlier), Across(Now)), LeftSec, Input.Dt);
		Foot.Goal.LandCm = Hold.AtCm;
		Foot.bHasPlace = Hold.bFound; // Past an edge or out of sight there was only a guess
	}
	return true;
}

/** Without a place to land the ground found there counts. The aim is at her own level, and past a rim she sinks. */
FVector FMurimHeroFeet::PlaceFor(const FFoot& Foot, const FMurimHeroFeetInput& Input,
                                 const FMurimHeroFootPlan& Plan) const
{
	if (Foot.bHasPlace)
	{
		return Foot.Goal.LandCm;
	}
	const FVector Aim = AimFor(Input, Plan, Foot.Goal.Normal);
	return Foot.Known.bFound && FVector::Dist2D(Aim, Foot.KnownAimCm) < GReaimCm ? Foot.Known.AtCm : Aim;
}

/** With neither foot on the ground nothing carries her. The lower one then goes straight down from where it is. */
void FMurimHeroFeet::CatchHer(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan) const
{
	const int32 OtherSide = &Foot == &Feet[0] ? 1 : 0;
	const FFoot& Other = Feet[OtherSide];
	const FMurimHeroFootPlan& OtherPlan = Plans[OtherSide];
	// A step that only now begins has the height it was taken up from and no arc of its own.
	const auto HeightOf = [](const FFoot& Of) { return Of.CatchSec > 0.0 ? Of.ArcCm : Of.CatchFromCm; };
	const double Height = HeightOf(Foot);
	const bool bOtherLands = Other.Goal.bPlanted || (!OtherPlan.bPlant && OtherPlan.SecToStrike < GLeastCatchSec) ||
	                         (Other.Mode == EMode::Catch && HeightOf(Other) < Height);
	const bool bFlies = Other.Mode == EMode::Air || Foot.Goal.Hold < 1.0;
	if (bOtherLands || bFlies || Height <= GHardlyCm || Input.VelocityCmPerSec.Size() > GCarriesHerCmPerSec)
	{
		return;
	}
	const FVector Place = PlaceFor(Foot, Input, Plan);
	const double Far = FVector::Dist2D(Foot.Goal.Print.BallCm, Place);
	const double Down = Foot.Goal.Print.BallCm.Z + Height - Place.Z;
	const double DropSec = FMath::Max3(GLeastDropSec, Down / GDropsCmPerSec, Far / GClosingCmPerSec);
	const double Share = Foot.CatchSec / Foot.CatchLength;
	// Far down past a rim there is nothing to stand on. A step from there has to find its way up to the ledge.
	if (Down <= GHardlyCm || !IsFitForRest(Place, Foot.bOnGround) || Foot.CatchLength - Foot.CatchSec <= DropSec)
	{
		return;
	}
	// As far into its step as it was, with less time for the rest of it and no more height to gain.
	Foot.CatchLength = DropSec / (1.0 - Share);
	Foot.CatchSec = Share * Foot.CatchLength;
	Foot.CatchFromCm = Height / (1.0 - MurimHeroMath::Ease(Share));
	Foot.CatchArcCm = 0.0;
}

void FMurimHeroFeet::StepCatch(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan,
                               const IMurimHeroFloor& Floor) const
{
	if (bSettling && Foot.CatchSec <= 0.0 && StaysDown(Foot, Input, Plan, Floor))
	{
		return;
	}
	CatchHer(Foot, Input, Plan);
	const double Earlier = Foot.CatchSec / Foot.CatchLength;
	Foot.Goal.bPlanted = false;
	Foot.CatchSec += Input.Dt;
	const double Now = FMath::Min(1.0, Foot.CatchSec / Foot.CatchLength);
	Foot.Goal.Load = Now;
	// One caught in mid swing goes on with the body for a moment. Stopped dead in the air it would fold the knee.
	Foot.Goal.Print.BallCm +=
	    FVector(Input.VelocityCmPerSec * (Input.Dt * Foot.Coast * (1.0 - MurimHeroMath::Ease(Now / GCoastShare))), 0.0);
	if (Earlier < GCatchLands)
	{
		if (!CrossOver(Foot, Input, Plan, Floor))
		{
			StepCatch(Foot, Input, Plan, Floor);
			return;
		}
	}
	// With a heel that peels off first the toes follow it.
	const double Up =
	    Foot.CatchTipDeg > 0.0 ? FMath::Max(0.0, Now - 0.7 * GPeelsShare) / (1.0 - 0.7 * GPeelsShare) : Now;
	Foot.Goal.TipDeg = -Foot.CatchTipDeg * MurimHeroMath::Ease(Now / (1.5 * GPeelsShare)) *
	                   (1.0 - MurimHeroMath::Ease((Now - 1.5 * GPeelsShare) / 0.4));
	Foot.ArcCm = Foot.CatchArcCm * FMath::Sin(UE_DOUBLE_PI * FMath::Pow(Up, GCatchRises)) +
	             Foot.CatchFromCm * (1.0 - MurimHeroMath::Ease(Now));
	Foot.Goal.LiftCm = Foot.ArcCm;
	ClearGround(Foot, Foot.Goal.Print.BallCm, Input, Floor);
	RaiseOverGround(Foot, FMath::Min(1.0, (1.0 - Now) * 6.0), Input.Dt);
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
	Foot.Goal.LiftCm = Foot.ArcCm = Foot.LastOverCm = Foot.Goal.TipDeg = 0.0;
	Foot.Goal.UnderToesCm = Foot.Goal.UnderHeelCm = FMurimHeroFootGoal::NoGround;
	Foot.Goal.Load = 1.0;
	Foot.ExtraLiftCm = Foot.ExtraLiftSpeed = 0.0;
	// Down before it had found its place, so it steps once more. The same goes for one that came down too deep before
	// she was at rest, because only then does it look for a place on the ledge.
	const bool bKeeps = Foot.bOnLedge || IsFitForRest(Foot.Goal.Print.BallCm, Foot.bOnGround);
	Foot.bSettled &= bKeeps && !Foot.Search.bLooking;
	Foot.bHeld = Foot.bKnown = Foot.bMakesRoom = Foot.Search.bLooking = false;
}

void FMurimHeroFeet::StepPlanted(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan) const
{
	KeepWithin(Foot.Goal.Print.YawDeg, Input.FacingYawDeg + Plan.YawDeg,
	           bTurnsOnBall       ? GWithClipDeg
	           : Input.bGoesRound ? GWalkPivotsDeg
	                              : GPivotOnBallDeg);
	Foot.Goal.StaySec = Plan.SecToLift;
}

void FMurimHeroFeet::StepAir(FFoot& Foot, const FMurimHeroFeetInput& Input, int32 Side) const
{
	Foot.Mode = EMode::Air;
	Foot.Goal.TipDeg = 0.0;
	Foot.bTrailing = false;
	Foot.bHeld = false;
	Foot.Goal.bPlanted = false;
	Foot.Goal.Hold = FMath::Max(0.0, Foot.Goal.Hold - Input.Dt / GAirReleaseSec);
	Foot.Goal.Print.YawDeg += YawRate * Input.Dt;
	// Let go smoothly: travel with the body while the clip takes the leg back. One that stood pushes off from where it
	// stood, and is not dragged along in the first moment.
	const double Along = Foot.Goal.PushesOff() ? Foot.Goal.PushOffTravel() : 1.0;
	Foot.Goal.Print.BallCm += FVector(Input.VelocityCmPerSec * (Input.Dt * Along), 0.0);
	if (Foot.Goal.Hold <= 0.0)
	{
		Foot.Goal.LiftCm = Foot.ArcCm = Foot.ExtraLiftCm = 0.0;
		Foot.Goal.Print = Input.PosedPrint[Side];
		Foot.Goal.Print.BallCm -= Foot.Goal.HeldBackCm; // Where the clip alone would have it
	}
}

void FMurimHeroFeet::Place(const FMurimHeroFeetInput& Input, const FMurimHeroScore& Score, const IMurimHeroFloor& Floor)
{
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimHeroFootPlan& Plan = Score.Feet[Side];
		const double Yaw = Input.FacingYawDeg + Plan.YawDeg;
		const FVector Aim = AimFor(Input, Plan);
		FHold Hold = FindHold(Aim, Yaw, Floor);
		ELedge Ledge = ELedge::None;
		if (!Plan.bAir && !IsFitForRest(Hold.AtCm, Hold.bFound))
		{
			OutwardSign = Side == 0 ? -1.0 : 1.0;
			OtherCm = Side == 0 ? AimFor(Input, Score.Feet[1]) : Feet[0].Goal.Print.BallCm;
			FLedgeSearch Search{Aim, Yaw, 0, true};
			// She appears here, so the search has to finish on this frame.
			do
			{
				Ledge = KeepOnLedge(Hold, Search, Floor);
			} while (Ledge == ELedge::Looking);
		}
		Feet[Side] = FFoot{};
		Feet[Side].Goal.Print.BallCm = Hold.AtCm;
		Feet[Side].Goal.Print.YawDeg = FRotator::NormalizeAxis(Yaw);
		Feet[Side].Goal.Normal = Hold.Normal;
		Feet[Side].Goal.Hold = Plan.bAir ? 0.0 : 1.0;
		Feet[Side].Goal.bPlanted = Plan.bPlant && !Plan.bAir;
		Feet[Side].Mode = Plan.bAir ? EMode::Air : EMode::Planted;
		// The ledge search already placed this sandal. Preserve that decision across the reset and first update.
		Feet[Side].bOnLedge = Ledge == ELedge::Found || Ledge == ELedge::Crowds;
		Feet[Side].Goal.bAtRim = SunkCm > 0.0 || Feet[Side].bOnLedge;
		CheckPlantedHeel(Feet[Side], Floor, Score.bOnTreads);
	}
	LastFacingDeg = Input.FacingYawDeg;
	YawRate = 0.0;
	bReady = true;
}

/** Whether the other foot needs this one somewhere else: it took its room, stands across it or too far from it. */
bool FMurimHeroFeet::IsAskedToMove(int32 Side, double FacingYawDeg) const
{
	const FFoot& Foot = Feet[Side];
	const FFoot& Other = Feet[1 - Side];
	const FVector& At = Foot.Goal.Print.BallCm;
	const FVector Along = MurimHeroMath::YawQuat(FacingYawDeg).GetForwardVector();
	const bool bCrossed = Other.bOnLedge && !Foot.bMadeRoom && !IsClearOfOther(At, Along);
	const bool bWide = StillSec > GStoodSec && (Other.bOnLedge || Foot.bOnLedge) && !Foot.bClosedUp &&
	                   FVector::Dist2D(At, OtherCm) > GWideStanceCm;
	return Other.bCrowds || bCrossed || bWide;
}

/** How far a standing foot is from where it belongs. Above one it takes a step. */
double FMurimHeroFeet::ErrorAtRest(const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan, int32 Side)
{
	const FMurimHeroPrint& Print = Feet[Side].Goal.Print;
	const FVector Aim = AimFor(Input, Plan);
	// On a flight the place she would like is seldom on a tread. Once is enough, or the foot taps for ever.
	const FFoot& Other = Feet[1 - Side];
	OutwardSign = Side == 0 ? -1.0 : 1.0;
	OtherCm = Other.Goal.Print.BallCm;
	const bool bAsked = IsAskedToMove(Side, Input.FacingYawDeg);
	const bool bDone = HasSettled(Feet[Side], Aim) && !bAsked;
	if (StillSec <= 0.0 && bAtRest && !Other.bCrowds && IsFitForRest(Print.BallCm, Feet[Side].bOnGround))
	{
		return 0.0; // The body is still being moved. One step when it has arrived, not three on the way
	}
	const bool bUnfit = bAsked || (!bDone && !IsFitForRest(Print.BallCm, Feet[Side].bOnGround));
	if (!Plan.bOwnSteps && !bUnfit)
	{
		return 0.0; // The body can reach idle before the stop clip releases this foot. Only a bad foothold can hurry
		            // it.
	}
	const double Far = bDone                   ? 0.0
	                   : !Feet[Side].bOnGround ? 3.0
	                   : bUnfit                ? 2.0
	                                           : FVector::Dist2D(Print.BallCm, Aim) / GRestErrorCm;
	const double Turned =
	    FMath::Abs(FRotator::NormalizeAxis(Input.FacingYawDeg + Plan.YawDeg - Print.YawDeg)) / GRestErrorDeg;
	return FMath::Max(Far, Turned);
}

/** The standing foot that is furthest from where it belongs. None when both will do. */
int32 FMurimHeroFeet::FootToMove(const FMurimHeroFeetInput& Input, const FMurimHeroScore& Score,
                                 const IMurimHeroFloor& Floor)
{
	double Errors[2] = {0.0, 0.0};
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimHeroFootPlan& Plan = Score.Feet[Side];
		// Where the clip is about to take the step itself it is not taken twice.
		const bool bStays = Plan.bPlant && Plan.SecToLift > GClipStepsSec;
		Errors[Side] = bStays ? ErrorAtRest(Input, Plan, Side) : 0.0;
	}
	if (Errors[0] > 1.0 && Errors[1] > 1.0)
	{
		// The foot that can stand where it belongs goes first. Then the other sees how much room there is.
		for (int32 Side = 0; Side < 2; ++Side)
		{
			FVector Top;
			FVector Ignored;
			const FVector Aim = AimFor(Input, Score.Feet[Side]);
			Errors[Side] += Floor.FindTop(Aim, GOwnLevelCm, GOwnLevelCm, Top, Ignored) ? GFreeFirst : 0.0;
		}
	}
	const int32 Worse = Errors[1] > Errors[0] ? 1 : 0;
	return Errors[Worse] > 1.0 ? Worse : INDEX_NONE;
}

/** The last step of a walk on paving: heel off, over and softly down. */
void FMurimHeroFeet::TipOver(FFoot& Foot, const FVector& Aim, const IMurimHeroFloor& Floor) const
{
	FVector Top;
	FVector Ignored;
	const bool bOnPaving = !Feet[0].bOnLedge && !Feet[1].bOnLedge && Feet[0].bOnGround && Feet[1].bOnGround &&
	                       Floor.FindTop(Aim, GBrokenCm, GBrokenCm, Top, Ignored);
	const double Far = FVector::Dist2D(Foot.Goal.Print.BallCm, Aim);
	if (bOnPaving && Far > GTipsFromCm)
	{
		Foot.CatchTipDeg = FMath::Min(Far * GTipDegPerCm, GMostTipDeg);
		Foot.CatchLength = GTipsSec;
	}
}

void FMurimHeroFeet::Correct(const FMurimHeroFeetInput& Input, const FMurimHeroScore& Score,
                             const IMurimHeroFloor& Floor)
{
	if ((!Score.bStanding && !Score.bComesToRest) || Feet[0].Mode != EMode::Planted || Feet[1].Mode != EMode::Planted)
	{
		return;
	}
	const int32 Mover = FootToMove(Input, Score, Floor);
	if (Mover == INDEX_NONE)
	{
		return;
	}
	FFoot& Foot = Feet[Mover];
	FFoot& Other = Feet[1 - Mover];
	const FVector Aim = AimFor(Input, Score.Feet[Mover]);
	BeginCatch(Foot, Aim, Score.Feet[Mover].SecToLift);
	Foot.bSettled = true;
	Foot.bMakesRoom = Other.bOnLedge;
	Foot.bMadeRoom |= Foot.bMakesRoom;
	Foot.bClosedUp |= StillSec > GStoodSec;
	Other.bCrowds = false;
	Foot.SettledAimCm = Aim;
	const double Calm = 0.08 + FVector::Dist2D(Foot.Goal.Print.BallCm, Aim) / GClosingCmPerSec;
	Foot.CatchLength = FMath::Clamp(Calm, Foot.CatchLength, GClosingSec);
	TipOver(Foot, Aim, Floor);
}

void FMurimHeroFeet::Step(const FMurimHeroFeetInput& Input, const FMurimHeroScore& Score, const IMurimHeroFloor& Floor)
{
	if (Input.Dt <= 0.0 && bReady)
	{
		return;
	}
	bAtRest = Score.bStanding;
	const bool bStill = bAtRest && FVector::Dist2D(Input.RootCm, HeroCm) < GStillCmPerSec * Input.Dt;
	StillSec = bStill ? StillSec + Input.Dt : 0.0;
	const bool bWasSettling = bSettling;
	bSettling = bAtRest || Input.StopLeftSec >= 0.0;
	bComesToRest = Score.bComesToRest;
	bTurnsOnBall = Score.bTurnsOnBall;
	bStopBegins = bSettling && !bWasSettling;
	const FVector Moves(Input.VelocityCmPerSec, 0.0);
	PaceCmPerSec = FMath::Max(Moves.Size(), PaceCmPerSec - GSlowsCmPerSec2 * Input.Dt);
	HeadingDir = Moves.GetSafeNormal(1.0, MurimHeroMath::YawQuat(Input.FacingYawDeg).GetForwardVector());
	HeroCm = Input.RootCm;
	SunkCm = !bSettling ? 0.0 : StillSec > 0.0 ? SunkCm : RimAboveCm(Floor);
	HeroCm.Z += SunkCm; // At a rim her feet belong on the ledge, however deep her body hangs just now
	StopCm = HeroCm + Moves * (0.5 * FMath::Max(0.0, Input.StopLeftSec));
	if (!bReady)
	{
		Place(Input, Score, Floor);
		return;
	}
	const double EarlierDeg[2] = {FRotator::NormalizeAxis(Feet[0].Goal.Print.YawDeg - LastFacingDeg),
	                              FRotator::NormalizeAxis(Feet[1].Goal.Print.YawDeg - LastFacingDeg)};
	YawRate = FRotator::NormalizeAxis(Input.FacingYawDeg - LastFacingDeg) / Input.Dt;
	LastFacingDeg = Input.FacingYawDeg;
	bNewSource = Score.bNewSource;
	Plans[0] = Score.Feet[0];
	Plans[1] = Score.Feet[1];
	StepFoot(Input, Score.Feet[0], 0, Floor);
	StepFoot(Input, Score.Feet[1], 1, Floor);
	for (int32 Side = 0; Side < 2; ++Side)
	{
		LimitTwist(Feet[Side].Goal.Print.YawDeg, Input.FacingYawDeg, EarlierDeg[Side], Input.Dt);
	}
	Roll(Feet[0], Plans[0], Input);
	Roll(Feet[1], Plans[1], Input);
	HoldBack(Feet[0], Input, 0, Floor, !Score.bOnTreads);
	HoldBack(Feet[1], Input, 1, Floor, !Score.bOnTreads);
	Correct(Input, Score, Floor);
	for (int32 Side = 0; Side < 2; ++Side)
	{
		FFoot& Foot = Feet[Side];
		Foot.Goal.OutwardRoomCm = OutwardRoom(Foot.Goal, Input, Floor, Side);
		Foot.Goal.bAtRim = SunkCm > 0.0 || Foot.bOnLedge || Foot.Goal.bComesBack;
		CheckPlantedHeel(Foot, Floor, Score.bOnTreads);
	}
}

void FMurimHeroFeet::Roll(FFoot& Foot, const FMurimHeroFootPlan& Plan, const FMurimHeroFeetInput& Input) const
{
	// Only while the foot does what its clip does, and never at once when that changes.
	const bool bSwings = Foot.Mode == EMode::Swing;
	const bool bWithClip = Plan.bPlant ? Foot.Mode == EMode::Planted : bSwings && !Foot.bTrailing;
	const FVector Ahead = MurimHeroMath::YawQuat(Input.FacingYawDeg).GetForwardVector();
	const FVector Want = bWithClip ? Ahead * Plan.RollCm.X + FVector(0.0, 0.0, Plan.RollCm.Y) : FVector::ZeroVector;
	// What a rising foot had of it has gone over into its swing.
	FVector& Now = Foot.Goal.RollCm;
	Now = bSwings ? FVector(0.0, 0.0, FMath::Min(Now.Z, 0.0)) : Now;
	Now += (Want - Now).GetClampedToMaxSize(GRollCmPerSec * Input.Dt);
}

/**
 * The way back for a foot that would come too near to a wall, along the ground from beside her middle. As high as her
 * knees only a wall is in the way there, no step and no slope.
 */
FVector FMurimHeroFeet::OutOfWall(const FVector& BallCm, const FVector& Ahead, const IMurimHeroFloor& Floor) const
{
	const FVector Off = BallCm - HeroCm;
	const double AheadCm = FVector::DotProduct(Off, Ahead) + GToesAheadCm + GOffWallCm;
	if (AheadCm <= GKeptOutCm)
	{
		return FVector::ZeroVector;
	}
	const FVector Right(-Ahead.Y, Ahead.X, 0.0);
	const double AsideCm = FVector::DotProduct(Off, Right);
	const FVector From = HeroCm + Right * FMath::Clamp(AsideCm, -GBesideHerCm, GBesideHerCm);
	const FVector To = HeroCm + Right * AsideCm + Ahead * AheadCm;
	const FVector Up(0.0, 0.0, GWallsAtCm);
	const double Clear = Floor.ClearLength(From + Up, FVector(To.X, To.Y, BallCm.Z) + Up, GHalfLegCm) /
	                     FVector::Dist(From, FVector(To.X, To.Y, BallCm.Z));
	return (From - To) * (1.0 - FMath::Min(1.0, Clear));
}

/** Her body stops at a wall or a post, and a foot that swings on ahead of it would go in. It stays in front of it. */
void FMurimHeroFeet::HoldBack(FFoot& Foot, const FMurimHeroFeetInput& Input, int32 Side, const IMurimHeroFloor& Floor,
                              bool bLooks) const
{
	FVector& Now = Foot.Goal.HeldBackCm;
	if (Foot.Goal.bPlanted && Now.IsNearlyZero())
	{
		return;
	}
	const FVector Ahead = MurimHeroMath::YawQuat(Input.FacingYawDeg).GetForwardVector();
	// In the air the clip takes the foot over, so what counts is where the last pose had it and how far she has gone.
	const bool bAir = Foot.Mode == EMode::Air;
	const FVector Ball = bAir ? Input.PosedPrint[Side].BallCm - Now + FVector(Input.VelocityCmPerSec * Input.Dt, 0.0)
	                          : Foot.Goal.Print.BallCm;
	const FVector Out = bLooks ? OutOfWall(Ball, Ahead, Floor) : FVector::ZeroVector;
	const double OverCm = Out.Size();
	const double Want = OverCm < 2.0 * GOffWallCm ? FMath::Square(OverCm) / (4.0 * GOffWallCm) : OverCm - GOffWallCm;
	const double HeldCm = Now.Size();
	const double LeftCm = HeldCm * FMath::Pow(0.5, Input.Dt / GLetGoHalfLifeSec);
	// As fast as a foot swings, and no faster where the edge of a wall comes into its way from the side.
	const double Hold = FMath::Max(FMath::Min(Want, HeldCm + GHoldsCmPerSec * Input.Dt), LeftCm);
	Now = (OverCm > 0.0 ? Out : Now).GetSafeNormal() * Hold;
	if (Foot.Goal.bPlanted)
	{
		Foot.Goal.Print.BallCm += Now;
		Now = FVector::ZeroVector;
	}
}

bool FMurimHeroFeet::StepAgain(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan) const
{
	const FVector Aim = AimFor(Input, Plan);
	const FVector Off = Aim - Input.RootCm;
	const FVector2D& Way = Input.VelocityCmPerSec;
	if (Way.Size() > GTrailSpeed && Off.X * Way.X + Off.Y * Way.Y < 0.0)
	{
		return false;
	}
	BeginCatch(Foot, Aim, Plan.SecToLift);
	Foot.bSettled = bAtRest;
	Foot.SettledAimCm = Aim;
	return true;
}

/** Whether it stands, or is about to land, where no foot belongs once she stops: beyond a rim. */
bool FMurimHeroFeet::IsPastRim(const FFoot& Foot, const IMurimHeroFloor& Floor) const
{
	const bool bSwings = Foot.Mode == EMode::Swing;
	if (Foot.Mode == EMode::Air || (bSwings && Foot.bTrailing))
	{
		return false;
	}
	// A quick step keeps no place to land. There it counts where the foot is by now.
	const FVector& At = bSwings ? Foot.Goal.LandCm : Foot.Goal.Print.BallCm;
	const double DownCm = At.Z + GDeepestRestCm;
	return (Foot.Mode == EMode::Planted && !Foot.bOnGround) || (HeroCm.Z > DownCm && LevelToward(At, Floor) > DownCm);
}

/** The stride of a moment ago went down past the rim. Now it has to come back up, a long way, so it takes its time. */
bool FMurimHeroFeet::ComesBack(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan,
                               const IMurimHeroFloor& Floor) const
{
	const bool bWatch = bStopBegins || (bSettling && !bAtRest && Foot.Mode == EMode::Planted);
	// A swing with no landing beyond the rim needs a catch too, even if its old target is still above the drop.
	const bool bMisses =
	    bStopBegins && Foot.Mode == EMode::Swing && !Foot.bHasPlace && Plan.SecToStrike < GLandsAnywaySec;
	if (bMisses || (bWatch && IsPastRim(Foot, Floor)))
	{
		BeginCatch(Foot, AimFor(Input, Plan), GClosingSec);
		if (!bMisses)
		{
			Foot.CatchLength = GClosingSec;
		}
		Foot.Goal.bComesBack = true;
	}
	// Once the clip lifts this foot for its next step and leaves it more time than this one has, that step takes over.
	const bool bNextStep = !Plan.bPlant && Plan.SecToStrike > Foot.CatchLength - Foot.CatchSec;
	Foot.Goal.bComesBack &= bSettling && Foot.Mode == EMode::Catch && !bNextStep;
	return Foot.Goal.bComesBack;
}

/** While the clip has the foot down: it stands, lets go, or comes down a little later than the clip. */
void FMurimHeroFeet::StepOnGround(FFoot& Foot, const FMurimHeroFeetInput& Input, int32 Side,
                                  const IMurimHeroFloor& Floor) const
{
	const FMurimHeroFootPlan& Plan = Plans[Side];
	Foot.bWasLifted = Foot.bSkips = false;
	const bool bLetGo = ShouldLetGo(Foot, Input, Side);
	Foot.bTrailing &= StaysUp(Input, Plan);
	if (Foot.bTrailing)
	{
		Trail(Foot, Input, Floor);
		return;
	}
	if (bLetGo || (Foot.Mode == EMode::Swing && !FinishStrike(Foot, Input, Side, Floor)))
	{
		if (!StepAgain(Foot, Input, Plan))
		{
			Trail(Foot, Input, Floor); // Its place is already behind her. Lift off early instead of reaching back
			return;
		}
	}
	if (Foot.Mode == EMode::Planted)
	{
		StepPlanted(Foot, Input, Plan);
		return;
	}
	StepCatch(Foot, Input, Plan, Floor);
}

void FMurimHeroFeet::StepFoot(const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan, int32 Side,
                              const IMurimHeroFloor& Floor)
{
	FFoot& Foot = Feet[Side];
	const FFoot& Other = Feet[1 - Side];
	OutwardSign = Side == 0 ? -1.0 : 1.0;
	OtherCm = Other.Goal.bPlanted ? Other.Goal.Print.BallCm : Other.Goal.LandCm;
	const bool bComesDown = Foot.Mode == EMode::Air && !Plan.bAir;
	if (bComesDown)
	{
		TouchDown(Foot, Input, Side, Floor);
	}
	Foot.BeforeCm = Foot.Goal.Print.BallCm;
	Foot.BeforeZ = Foot.BeforeCm.Z + Foot.Goal.LiftCm;
	const double ArcFromCm = Foot.ArcCm;
	Foot.Goal.Print.BallCm -= FVector(Foot.OffPlanCm, 0.0);
	// It has come this far with the body already.
	const FVector2D With = FVector2D(Input.VelocityCmPerSec) * (bComesDown ? Input.Dt : 0.0);
	const FVector2D From = FVector2D(Foot.Goal.Print.BallCm) - With;
	MoveOn(Foot, Input, Plan, Side, Floor);
	KeepSpeed(Foot, From, ArcFromCm, Input.Dt, Floor);
}

void FMurimHeroFeet::KeepSpeed(FFoot& Foot, const FVector2D& FromCm, double ArcFromCm, double Dt,
                               const IMurimHeroFloor& Floor) const
{
	FVector& At = Foot.Goal.Print.BallCm;
	const bool bFlies = Foot.Mode == EMode::Swing || Foot.Mode == EMode::Catch;
	if (!bFlies || Foot.Goal.Hold < 1.0 || Dt <= 0.0)
	{
		if (Foot.Mode == EMode::Planted && Foot.OffPlanCm.SizeSquared() > 0.01)
		{
			// It stands where it came down and not where the plan had it. At an edge the plan knows better.
			const FHold Under = FindHold(At + FVector(Foot.OffPlanCm, 0.0), Foot.Goal.Print.YawDeg, Floor);
			const bool bSame = Under.bFound && !Under.bBroken && FMath::Abs(Under.AtCm.Z - At.Z) < GBrokenCm;
			At = bSame ? Under.AtCm : At;
		}
		Foot.OffPlanCm = Foot.OffPlanSpeed = Foot.PlanSpeed = FVector2D::ZeroVector;
		Foot.ArcSpeed = 0.0;
		Foot.bFlew = false;
		return;
	}
	const FVector2D Speed = (FVector2D(At) - FromCm) / Dt;
	// Between treads the edges say how a foot goes.
	const bool bLevel = !Foot.Known.bBroken && FMath::Abs(Foot.Goal.LandCm.Z - At.Z) < GBrokenCm;
	if (Foot.bFlew && bLevel)
	{
		Foot.OffPlanSpeed += TooSudden(Foot.PlanSpeed - Speed, Dt);
	}
	const double LeftSec =
	    Foot.Mode == EMode::Catch ? Foot.CatchLength * GCatchLands - Foot.CatchSec : Foot.Goal.LandSec;
	FVector Off(Foot.OffPlanCm, 0.0);
	FVector OffSpeed(Foot.OffPlanSpeed, 0.0);
	MurimHeroMath::DecaySpring(Off, OffSpeed, OffPlanHalfLife(Foot.bTrailing, LeftSec), Dt);
	Foot.OffPlanCm = FVector2D(Off).GetClampedToMaxSize(GMostOffPlanCm);
	Foot.OffPlanSpeed = FVector2D(OffSpeed);
	Foot.PlanSpeed = Speed;
	Foot.ArcSpeed = (Foot.ArcCm - ArcFromCm) / Dt;
	Foot.bFlew = true;
	At += FVector(Foot.OffPlanCm, 0.0);
}

void FMurimHeroFeet::MoveOn(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan, int32 Side,
                            const IMurimHeroFloor& Floor)
{
	Foot.Goal.LandSec = -1.0;
	Foot.Goal.UnderToesCm = Foot.Goal.UnderHeelCm = FMurimHeroFootGoal::NoGround;
	if (Plan.bAir)
	{
		StepAir(Foot, Input, Side);
		return;
	}
	Foot.Goal.Hold = FMath::Min(1.0, Foot.Goal.Hold + Input.Dt / GAirCatchSec);
	const bool bAllButDown = Foot.Mode == EMode::Catch && !Plan.bPlant && Plan.SecToStrike < GLandsAnywaySec;
	if (ComesBack(Foot, Input, Plan, Floor) || bAllButDown)
	{
		StepCatch(Foot, Input, Plan, Floor); // Out of the air and all but down. No new swing for the last few frames
		return;
	}
	if (!Plan.bPlant)
	{
		StepWithClip(Foot, Input, Plan, Floor);
		return;
	}
	StepOnGround(Foot, Input, Side, Floor);
}

/** A foot let go early waits in the air for its next swing. When she stops, or another clip begins, none may come. */
bool FMurimHeroFeet::StaysUp(const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan) const
{
	// For the last moment of a contact it does not come down any more.
	const bool bWorthLanding = bNewSource && Plan.SecToLift > GWorthLandingSec;
	return !bWorthLanding && Input.StopLeftSec < 0.0 && Input.VelocityCmPerSec.Size() > GTrailSpeed;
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
	Foot.bHasPlace = false;
	ClearGround(Foot, Foot.Goal.Print.BallCm, Input, Floor); // It goes on with the body, up to and over the next step
	RaiseOverGround(Foot, 1.0, Input.Dt);
}

bool FMurimHeroFeet::WillRunOut(FFoot& Foot, const FMurimHeroFeetInput& Input, int32 Side, bool bAtFullPush) const
{
	const double Slack = Input.SlackCm[Side];
	const bool bKnown = Foot.SlackCm > 0.0;
	// Over a few frames. One alone is mostly the body settling on the next step, and says little at a high rate.
	const double Now = bKnown ? (Foot.SlackCm - Slack) / Input.Dt : 0.0;
	Foot.ClosingCmPerSec += (Now - Foot.ClosingCmPerSec) * (1.0 - FMath::Pow(0.5, Input.Dt / GClosingHalfLifeSec));
	const double Closing = Foot.ClosingCmPerSec;
	Foot.SlackCm = Slack;
	// An accelerating pivot can use up the heel roll in one frame. On level ground let the foot
	// leave at full push if it is about to lift anyway, or when the next pose would be out of reach.
	const bool bDrivesOut = bTurnsOnBall && !Foot.Goal.bAtRim && CanSteer(Input, Foot.Known);
	if (bDrivesOut && bAtFullPush && Plans[Side].SecToLift < GStepLeadSec)
	{
		return true;
	}
	if (!bKnown || Closing <= 0.0)
	{
		return false;
	}
	// Slack and StaySec come from the last pose. If the new plan already lifts within the grace time,
	// follow that lift rather than taking an extra step off the last tread.
	const double LeftSec = FMath::Max(0.0, Slack) / Closing;
	return (bDrivesOut && LeftSec < Input.Dt) ||
	       (LeftSec < GStepLeadSec && Foot.Goal.StaySec > LeftSec + GOutBeforeSec &&
	        Plans[Side].SecToLift > GOutBeforeSec);
}

bool FMurimHeroFeet::HasSettled(const FFoot& Foot, const FVector& AimCm) const
{
	return Foot.bSettled && FVector::Dist2D(AimCm, Foot.SettledAimCm) < GRestErrorCm;
}

/** When a wall stops her or a start turns on the spot, the last support waits for the other foot. */
bool FMurimHeroFeet::CarriesAlone(int32 Side, double Speed) const
{
	constexpr double StartsAtCmPerSec = 120.0;
	return (bComesToRest || (!bSettling && Speed < StartsAtCmPerSec)) && !Feet[1 - Side].Goal.bPlanted;
}

bool FMurimHeroFeet::ShouldLetGo(FFoot& Foot, const FMurimHeroFeetInput& Input, int32 Side) const
{
	if (Foot.Mode != EMode::Planted)
	{
		Foot.OutSec = Foot.SlackCm = Foot.ClosingCmPerSec = 0.0;
		return false;
	}
	// The body is still coming over a leading foot. One it is leaving behind only gets further away.
	const FVector Off = Foot.Goal.Print.BallCm - Input.RootCm;
	const double Ahead = Off.X * Input.VelocityCmPerSec.X + Off.Y * Input.VelocityCmPerSec.Y;
	const bool bBehind = Ahead <= 0.0;
	// On a straight climb a rising hip looks like the end of the leg even while the heel can still roll up.
	// At full sprint or in a turn the body can leave the foot behind much faster.
	const double Speed = Input.VelocityCmPerSec.Size();
	// Rolling about the ball makes the leg seem to lengthen just as the hip is about to pass it.
	const bool bQuick = !bTurnsOnBall && (Input.LeadDeg > 0.01 || Speed > GSprintPace);
	const double Behind = bQuick ? GFeetLeftBehindCm : GCarriedBehindCm;
	const bool bWillRunOut = WillRunOut(Foot, Input, Side, Ahead < -GLastPushCm * Speed) && Ahead < -Behind * Speed;
	const bool bLastSupport = CarriesAlone(Side, Speed);
	if (!Input.bOutOfReach[Side])
	{
		Foot.OutSec = 0.0;
		return bWillRunOut && !bAtRest && !bLastSupport;
	}
	Foot.OutSec += Input.Dt;
	if (bAtRest)
	{
		// One step to come nearer. If that did not help, the next would not either.
		return Foot.OutSec > GRestGraceSec && !HasSettled(Foot, AimFor(Input, Plans[Side]));
	}
	if (bLastSupport)
	{
		return false; // The other one is on its way up beside it. This one carries her until then
	}
	return bBehind || Foot.OutSec > GReachGraceSec;
}

void FMurimHeroFeet::TouchDown(FFoot& Foot, const FMurimHeroFeetInput& Input, int32 Side,
                               const IMurimHeroFloor& Floor) const
{
	// Take the ground from where the leg really is.
	FMurimHeroPrint& Print = Foot.Goal.Print;
	Print = Input.PosedPrint[Side];
	Print.BallCm += FVector(Input.VelocityCmPerSec * Input.Dt, 0.0);
	Foot.Goal.HeldBackCm = FVector::ZeroVector; // The print has it
	const double Above = Print.BallCm.Z;
	const FHold Under = FindHold(FVector(Print.BallCm.X, Print.BallCm.Y, Input.RootCm.Z), Print.YawDeg, Floor);
	Print.BallCm.Z = Under.AtCm.Z;
	Foot.Goal.Normal = Under.Normal;
	Stand(Foot);
	Foot.ArcCm = Foot.Goal.LiftCm = FMath::Clamp(Above - Under.AtCm.Z, 0.0, 30.0);
	Foot.Goal.Load = 0.5;
	const bool bRuns = Input.VelocityCmPerSec.Size() > GTrailSpeed;
	// A wall can take her speed in the middle of a leap. She lands with her legs spread and steps together after that.
	const bool bStays =
	    bRuns || FVector::Dist2D(Print.BallCm, AimFor(Input, Plans[Side], Under.Normal)) > GLandsAsideCm;
	if (Foot.ArcCm <= (bStays ? FMath::Max(GTouchesCm, GFallsCmPerSec * Input.Dt) : 0.5))
	{
		Foot.ArcCm = Foot.Goal.LiftCm = 0.0; // Down where it is, while the body goes on over it
	}
	else
	{
		BeginCatch(Foot, Print.BallCm, Foot.Goal.StaySec);
		Foot.CatchArcCm = 0.0;
		Foot.CatchLength = FMath::Clamp(0.02 + Foot.ArcCm / 350.0, 0.03, 0.09); // The floor arrives at once
		if (bStays && Foot.ArcCm < GAllButLandedCm)
		{
			Foot.Goal.LandCm = Print.BallCm; // No room to go anywhere else. It would drag its sole there
			Foot.bCommitted = Foot.bHasPlace = true;
		}
	}
	// It comes on from where it was, so nothing jumps. Taken over bit by bit it would slide there with the clip.
	Foot.Goal.Hold = bStays ? 1.0 : Foot.Goal.Hold;
	// And as fast as it was. In the air a leg hardly moves under her, and the stride is at full speed at once.
	Foot.PlanSpeed = FVector2D(Input.VelocityCmPerSec);
	Foot.ArcSpeed = 0.0;
	Foot.bFlew = bRuns && Foot.Mode == EMode::Catch;
}

FVector FMurimHeroFeet::StrikesAt(const FFoot& Foot, const FMurimHeroFeetInput& Input,
                                  const FMurimHeroFootPlan& Plan) const
{
	// A steering stride can still change its target on the last tick.
	// Land on the checked spot, not the unadjusted print from the clip.
	if (Input.bPivoting && Foot.bHasPlace && Foot.Mode == EMode::Swing && Foot.Swung > 0.75)
	{
		return Foot.Goal.LandCm;
	}
	return Foot.bCommitted ? Foot.Goal.LandCm : Foot.bHeld ? Foot.HeldCm : AimFor(Input, Plan, Foot.Goal.Normal);
}

/** From this height a foot may stand on the next frame. One that comes down in its own time need not be that quick. */
double FMurimHeroFeet::LowEnoughCm(const FMurimHeroFootPlan& Plan, double WentCm) const
{
	return Plan.bOwnSteps && !bComesToRest ? 0.5 * GLowEnoughCm : GLowEnoughCm + WentCm * 0.6;
}

bool FMurimHeroFeet::FinishStrike(FFoot& Foot, const FMurimHeroFeetInput& Input, int32 Side,
                                  const IMurimHeroFloor& Floor) const
{
	const FMurimHeroFootPlan& Plan = Plans[Side];
	// The strike falls between two frames. Finish the last bit of the swing and stand.
	const FVector Aim = StrikesAt(Foot, Input, Plan);
	const double Yaw = Foot.bCommitted ? Foot.LandYawDeg : Input.FacingYawDeg + Plan.YawDeg;
	const double Speed = Input.VelocityCmPerSec.Size();
	const FVector& At = Foot.Goal.Print.BallCm;
	const double Far = FVector::Dist2D(Aim, At);
	const double Near = 8.0 + Speed * Input.Dt * 1.5;
	const bool bLow = Foot.Goal.LiftCm < LowEnoughCm(Plan, Speed * Input.Dt);
	const bool bOpen = Input.PosedPrint[Side].PitchDeg > -80.0; // Not still kicked up behind
	if (Far > GCommitCm || !bLow || !bOpen || IsPastReach(Foot.Goal, Input, Side))
	{
		return false;
	}
	const FVector Target = StrikeSpot(At, Aim, Near, Foot.Swung, bComesToRest);
	const FVector To = (bSettling || Input.bPivoting) && !Foot.bOnLedge && Foot.Goal.LiftCm > 0.5
	                       ? HeelRoom(Target, Feet[1 - Side].Goal, Input, Side)
	                       : Target;
	const double Turn = FMath::Clamp(FRotator::NormalizeAxis(Yaw - Foot.Goal.Print.YawDeg), -25.0, 25.0);
	const double LandYaw = Foot.Goal.Print.YawDeg + Turn;
	// It lands on the place it chose. Another look now could only find it a better one some steps away.
	const bool bThere = Foot.bCommitted && Far <= Near && Foot.Swung >= GJustLeft && To.Equals(Target);
	const FHold Hold =
	    bThere ? FHold{Foot.Goal.LandCm, Foot.Goal.Normal, true} : KeepHold(Foot, To, LandYaw, Plan, Floor);
	if (IsAStepAway(Hold.AtCm, At, Near))
	{
		return false; // On another tread, or back at a rim. It steps there instead of being there at once
	}
	MoveFoot(Foot, Hold, LandYaw, 0.0, 1.0);
	Stand(Foot);
	return true;
}

namespace
{
/** The pitch between a heel too low to reach and one high enough at which the foot just reaches. */
template <class TReaches> double JustReaches(double TooFlatDeg, double UpDeg, const TReaches& Reaches)
{
	for (int32 Halving = 0; Halving < 9; ++Halving)
	{
		const double Middle = 0.5 * (TooFlatDeg + UpDeg);
		(Reaches(Middle) ? UpDeg : TooFlatDeg) = Middle;
	}
	return UpDeg;
}
} // namespace

bool FMurimHeroLegSolve::LeanToReach(const FMurimHeroLeg& Leg, const FVector& HipCm, const FVector& Normal,
                                     double ReachCm, FMurimHeroPrint& InOutPrint)
{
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
	if (InOutPrint.PitchDeg <= MostHeelUpDeg || !Within(MostHeelUpDeg))
	{
		return false;
	}
	InOutPrint.PitchDeg = JustReaches(InOutPrint.PitchDeg, MostHeelUpDeg, Within);
	return true;
}

bool FMurimHeroLegSolve::LeanBesideHer(const FMurimHeroLeg& Leg, const FVector& HipCm, const FVector& Normal,
                                       double ReachCm, FMurimHeroPrint& InOutPrint)
{
	const auto Far = [&](double PitchDeg)
	{
		FMurimHeroPrint Try = InOutPrint;
		Try.PitchDeg = PitchDeg;
		return FVector::Dist(HipCm, Leg.FootOf(Try, Normal).GetLocation());
	};
	double Flat = InOutPrint.PitchDeg;
	double Up = Flat;
	double Best = Flat;
	double BestCm = Far(Flat);
	double UpCm = BestCm;
	while (Up > MostHeelUpDeg && UpCm > ReachCm)
	{
		Flat = Up;
		Up = FMath::Max(Up - GLeanStepDeg, MostHeelUpDeg);
		UpCm = Far(Up);
		Best = UpCm < BestCm ? Up : Best;
		BestCm = FMath::Min(UpCm, BestCm);
	}
	if (UpCm > ReachCm)
	{
		InOutPrint.PitchDeg = Best; // Back on a flat foot from one frame to the next, she would jump
		return false;
	}
	const auto Within = [&](double PitchDeg) { return Far(PitchDeg) <= ReachCm; };
	InOutPrint.PitchDeg = Up < InOutPrint.PitchDeg ? JustReaches(Flat, Up, Within) : Up;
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
	// A foot near where the clip has it leaves the knee in the plane the clip bends it in. A leg that is all but
	// straight has no such plane.
	const FVector RestHinge = Thigh.GetRotation().RotateVector(Leg.ThighHinge);
	const FVector Bent = FVector::CrossProduct(OldThigh, OldCalf);
	const FVector Plane = (RestHinge * GKneePlaneSoftness + Bent * FVector::DotProduct(Bent, RestHinge))
	                          .GetSafeNormal(UE_SMALL_NUMBER, RestHinge);
	const double Own =
	    1.0 - MurimHeroMath::Ease((FVector::Dist(Foot.GetLocation(), FootTarget.GetLocation()) - GNearClipCm) /
	                              (GFarFromClipCm - GNearClipCm));
	const FVector ThighHinge = FMath::Lerp(RestHinge, Plane, Own);
	const FVector CalfHinge = FMath::Lerp(Calf.GetRotation().RotateVector(Leg.CalfHinge), Plane, Own);

	const FVector ToFoot = FootTarget.GetLocation() - Hip;
	const FVector Along = ToFoot.GetSafeNormal(UE_SMALL_NUMBER, -FVector::UpVector);
	const double Reach = FMath::Clamp(ToFoot.Size(), FMath::Abs(Leg.ThighCm - Leg.CalfCm) + 4.0, StraightCm(Leg));
	// The knee bends about its hinge, turned a little toward the foot. The hinge lies across the body however the leg
	// swings, so unlike a direction for the knee to point in it never runs along the leg.
	const FQuat Flat = FootTarget.GetRotation() * Leg.FlatFromFoot.Inverse();
	const FVector FootSide = Flat.RotateVector(FVector::RightVector).GetSafeNormal2D();
	const FVector OldFootSide =
	    (Foot.GetRotation() * Leg.FlatFromFoot.Inverse()).RotateVector(FVector::RightVector).GetSafeNormal2D();
	// Toes that point straight down say nothing about where the knee belongs. There yaw and roll are the same turn.
	const double Level = 1.0 - FMath::Square(Flat.GetForwardVector().Z);
	FVector Hinge = ThighHinge + (FootSide - OldFootSide * Own) * (FMath::Lerp(GFollowsFoot, 0.35, Own) * Level);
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
