#pragma once

#include "CoreMinimal.h"
#include "Hero/MurimHeroAnimDirector.h"
#include "Hero/MurimHeroAnimRig.h"

/** Where a foot has to be this frame, in the world. Written on the game thread, solved on the worker. */
struct FMurimHeroFootGoal
{
	FMurimHeroPrint Print; // Only the ball and the yaw are used. The clip supplies the lean
	FVector Normal = FVector::UpVector;
	static constexpr double MaxPassCm = 28.0;
	double OutwardRoomCm = MaxPassCm; // Limit for the free leg as it swings past the support.
	double LiftCm = 0.0;
	FVector RollCm =
	    FVector::ZeroVector; // Of a sole that rolls over its heel or its toes, on top of that. The place stays the same
	FVector HeldBackCm = FVector::ZeroVector; // Of a swinging foot in front of a wall
	double TipDeg = 0.0;  // Of a step that no clip has: the heel comes up first and the toes come down last
	double Load = 1.0;    // How far the hips must come down for this foot. A foot in mid swing asks for nothing
	double Hold = 0.0;    // 0 leaves the foot to the clip, as in the air. 1 is fully placed
	double StaySec = 0.0; // How much longer a planted foot means to stand
	FVector LandCm = FVector::ZeroVector; // Where a swinging foot comes down, and how soon
	double LandSec = -1.0;                // Negative when it is not on its way down
	// World height under the swinging ball and toes, and under the heel during swing and support.
	double UnderToesCm = NoGround;
	double UnderHeelCm = NoGround;
	static constexpr double NoGround = -1.0e9;
	bool bPlanted = false;
	bool bAtRim = false;     // The foothold search has already made room at a drop
	bool bComesBack = false; // From past a rim, in its own time and not in the clip's

	/** A foot that pushed off stays over its print at first. A foot already swinging travels with the body. */
	bool PushesOff() const
	{
		return LiftCm <= 0.5;
	}
	double PushOffTravel() const
	{
		return FMath::Square(1.0 - Hold);
	}
};

/** The ground the player can see. Tests supply their own. */
class MURIMGAME_API IMurimHeroFloor
{
public:
	virtual ~IMurimHeroFloor() = default;
	/** The top surface under a point, searched up and down from its height. */
	virtual bool FindTop(const FVector& AtCm, double UpCm, double DownCm, FVector& OutCm, FVector& OutNormal) const = 0;
	/** Distance to the first thing that stops her body and that a ball of this size meets, or the whole length. */
	virtual double ClearLength(const FVector& FromCm, const FVector& ToCm, double RadiusCm) const = 0;

	/**
	 * What a sandal finds there. One line can fall into a joint between two slabs that no foot would notice, so this
	 * takes the height that most of the patch under the ball agrees on.
	 */
	bool FindSurface(const FVector& AtCm, double UpCm, double DownCm, FVector& OutCm, FVector& OutNormal) const;
};

struct FMurimHeroFeetInput
{
	double Dt = 0.0;
	FVector RootCm = FVector::ZeroVector; // The hero's feet
	double FacingYawDeg = 0.0;
	double LeadDeg = 40.0;   // How much further she is known to turn. Her torso shows it
	bool bGoesRound = false; // A walk, whose turns take more than one step
	bool bRunningStride = false;
	bool bRoundingPlant = false; // The hips have started to turn around the braking foot
	bool bPivoting = false;
	double TurnLeftDeg = 0.0;
	FVector2D VelocityCmPerSec = FVector2D::ZeroVector;
	double SlowsFromCmPerSec = 0.0; // She slows down to a walk: from this, to that, for so long by now
	double SlowsToCmPerSec = 0.0;
	double SlowsSec = -1.0;
	double StopLeftSec = -1.0;     // Time until a stop is complete, or negative when not stopping
	FMurimHeroPrint PosedPrint[2]; // Where the last pose left each foot
	bool bOutOfReach[2] = {false, false};
	double SlackCm[2] = {0.0, 0.0}; // Reach the last pose had left in each planted leg
};

/** Decides where each foot stands. A planted foot does not move until its window ends or the leg cannot reach it. */
class MURIMGAME_API FMurimHeroFeet
{
public:
	void Reset()
	{
		bReady = false;
	}
	void Step(const FMurimHeroFeetInput& Input, const FMurimHeroScore& Score, const IMurimHeroFloor& Floor);
	const FMurimHeroFootGoal& Goal(int32 Side) const
	{
		return Feet[Side].Goal;
	}

private:
	enum class EMode : uint8
	{
		Planted,
		Swing,
		Catch,
		Air
	};

	struct FHold
	{
		FVector AtCm = FVector::ZeroVector;
		FVector Normal = FVector::UpVector;
		bool bBroken = false; // A step, sill or edge rather than one plane
		bool bFound = false;
		bool bClimbs = false; // The ground goes up there, further than she looks from her own level
	};
	enum class ELedge : uint8
	{
		Looking,
		Found,
		Crowds, // Found, but the other foot has to make room for it
		None
	};

	struct FLedgeSearch
	{
		FVector AimCm = FVector::ZeroVector;
		double YawDeg = 0.0;
		int32 Next = 0; // Place to look at next
		bool bLooking = false;
		uint64 TestedBits[3] = {}; // Spots already tested and rejected during this search (13 * 12 = 156 <= 192)
	};

	struct FFoot
	{
		FMurimHeroFootGoal Goal;
		EMode Mode = EMode::Planted;
		double CatchSec = 0.0; // Into a quick step outside the clip's own timing
		double CatchLength = 0.2;
		double CatchArcCm = 0.0;
		double CatchFromCm = 0.0;
		double CatchTipDeg = 0.0;
		double Coast = 0.0;                   // Share of the body's speed it keeps as such a step begins
		TOptional<FVector> PlantedHeelCm;     // World probe after the strike, final placement and twist
		double PlantedHeightCm = FMurimHeroFootGoal::NoGround;
		FVector HeldCm = FVector::ZeroVector; // Chosen foothold on broken ground
		FVector HeldAimCm = FVector::ZeroVector;
		bool bHeld = false;
		FHold Known; // The last one looked up, for as long as the aim stays where it was
		FVector KnownAimCm = FVector::ZeroVector;
		double KnownYawDeg = 0.0;
		bool bKnown = false;
		bool bKnownForRest = false;
		bool bKnownAtRest = false;
		double LandYawDeg = 0.0;
		bool bCommitted = false; // About to land: the spot no longer follows the body
		bool bHurried =
		    false; // Taken off the ground by a change of clip, so its height comes from the way it has to go
		bool bHasPlace = false; // To land, from this very swing. A foot that trails has none
		bool bReaimed = false;  // Its place has moved in this swing
		double EvenSec = 0.0;   // Goes evenly over this time, because its clip would have thrown it on to another tread
		FLedgeSearch Search;
		bool bCrowds = false;    // Took a place at a ledge that needs the other foot further in
		bool bOnLedge = false;   // Stands where KeepOnLedge or ShortenToRim put it
		bool bMadeRoom = false;  // Has done so since she stopped. Once is enough
		bool bClosedUp = false;  // The same for a stance that had come out too wide
		bool bMakesRoom = false; // Is that other foot, on its way
		bool bOnGround = true;   // Its last foothold had ground under it at all
		bool bSettled = false;   // Took a step at rest to come as near to SettledAimCm as the ground allows
		FVector SettledAimCm = FVector::ZeroVector;
		FVector LeftCm = FVector::ZeroVector; // Where this swing left the ground
		double Swung = 0.0;                   // How far into its swing it was a step ago
		bool bWasLifted = false;              // The clip had it in the air a step ago
		bool bSkips = false;                  // Sits out a step that would end where it stands
		bool bTrailing = false;               // Lifted before its window ended. Waits for the swing
		double TrailSec = 0.0;
		FVector BeforeCm = FVector::ZeroVector; // Where the goal was a step ago, for the way it is going
		double BeforeZ = 0.0;                   // With its lift
		double OutSec = 0.0;                    // Planted, but out of the leg's reach
		double SlackCm = 0.0;                   // One step ago. Negative before the first
		double ClosingCmPerSec = 0.0;           // How fast that runs out
		double ExtraLiftCm = 0.0;
		double ExtraLiftSpeed = 0.0;
		double ExtraShare = 1.0; // Of that, what the end of the swing leaves
		double LastOverCm = 0.0; // Above the ground under it, one step ago
		double ArcCm = 0.0;      // Height from the clip or the quick step, without what the ground adds
		double ArcShare = 1.0;   // Of the plan's height, for a foot that has less than a whole swing to go
		double ArcOffsetCm = 0.0;
		double ArcOffsetSpeed = 0.0;
		double ArcHalfLifeSec = 0.05;
		double ArcSpeed = 0.0;                       // As it went in the last step
		double PlanArcCm = 0.0;                      // What its plan had said then
		bool bFlew = false;                          // It was in the air in the last step, on its way to a place
		FVector2D PlanSpeed = FVector2D::ZeroVector; // Along the ground then, by its plan
		FVector2D OffPlanCm = FVector2D::ZeroVector; // What is left of the way it was going before the plan changed
		FVector2D OffPlanSpeed = FVector2D::ZeroVector;
	};

	/** The ground along a foot, every two centimetres from well behind the heel to well past the toes. */
	struct FCut
	{
		static constexpr int32 Behind = 17;
		static constexpr int32 Ahead = 13;
		static constexpr int32 Num = Behind + Ahead + 1;
		double TopCm[Num];

		double CostAt(int32 Shift, double& OutGround) const;
	};

	void Place(const FMurimHeroFeetInput& Input, const FMurimHeroScore& Score, const IMurimHeroFloor& Floor);
	void StepFoot(const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan, int32 Side,
	              const IMurimHeroFloor& Floor);
	void MoveOn(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan, int32 Side,
	            const IMurimHeroFloor& Floor);
	/** A new plan changes where a foot in the air is going. How fast it goes changes on the way there, and not at once.
	 */
	void KeepSpeed(FFoot& Foot, const FVector2D& FromCm, double ArcFromCm, double Dt,
	               const IMurimHeroFloor& Floor) const;
	void StepOnGround(FFoot& Foot, const FMurimHeroFeetInput& Input, int32 Side, const IMurimHeroFloor& Floor) const;
	void TouchDown(FFoot& Foot, const FMurimHeroFeetInput& Input, int32 Side, const IMurimHeroFloor& Floor) const;
	bool StaysUp(const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan) const;
	/** Lands it anew where it belongs. False when that place is behind her already. */
	bool StepAgain(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan) const;
	void Trail(FFoot& Foot, const FMurimHeroFeetInput& Input, const IMurimHeroFloor& Floor) const;
	/** Whether the leg runs out before the contact ends, soon enough that the foot has to lift now to lift at all. */
	bool WillRunOut(FFoot& Foot, const FMurimHeroFeetInput& Input, int32 Side, bool bAtFullPush) const;
	/** Took its step at rest already, and she has not moved since. */
	bool HasSettled(const FFoot& Foot, const FVector& AimCm) const;
	bool CarriesAlone(int32 Side, double Speed) const;
	bool ShouldLetGo(FFoot& Foot, const FMurimHeroFeetInput& Input, int32 Side) const;
	FVector StrikesAt(const FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan) const;
	double LowEnoughCm(const FMurimHeroFootPlan& Plan, double WentCm) const;
	bool FinishStrike(FFoot& Foot, const FMurimHeroFeetInput& Input, int32 Side, const IMurimHeroFloor& Floor) const;
	void StepAir(FFoot& Foot, const FMurimHeroFeetInput& Input, int32 Side) const;
	void StepPlanted(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan) const;
	double ReachIn(double Sec) const;
	FHold Retarget(FFoot& Foot, const FHold& Found, double LeftSec) const;
	/** Gives back the share of the way that was left which the foot has gone. */
	double Travel(FFoot& Foot, const FHold& Hold, const FVector2D& ByClip, double LeftSec, double Dt) const;
	void PassStandingLeg(FFoot& Foot, const FMurimHeroFeetInput& Input, bool bLeft, double Share) const;
	void SwingRound(FFoot& Foot, const FMurimHeroFeetInput& Input) const;
	void BeginSwing(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan) const;
	FVector SwingTarget(const FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan) const;
	static bool CanSteer(const FMurimHeroFeetInput& Input, const FHold& Hold);
	bool CanRetryLanding(const FFoot& Foot, const FMurimHeroFeetInput& Input, const FHold& Hold, double LeftSec) const;
	FHold ChooseLanding(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan,
	                    const IMurimHeroFloor& Floor) const;
	void SwingAside(FFoot& Foot, const FMurimHeroFootPlan& Plan, const FHold& Hold, double FacingYawDeg,
	                double Left) const;
	void StepSwing(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan,
	               const IMurimHeroFloor& Floor) const;
	static bool IsThere(const FMurimHeroPrint& Print, const FHold& Hold, double YawDeg);
	bool SkipsStep(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan,
	               const IMurimHeroFloor& Floor) const;
	void StepWithClip(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan,
	                  const IMurimHeroFloor& Floor) const;
	bool StaysDown(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan,
	               const IMurimHeroFloor& Floor) const;
	FVector CatchTarget(const FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan) const;
	static bool OverLanding(const FFoot& Foot);
	bool CrossOver(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan,
	               const IMurimHeroFloor& Floor) const;
	FVector PlaceFor(const FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan) const;
	void CatchHer(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan) const;
	void StepCatch(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan,
	               const IMurimHeroFloor& Floor) const;
	void MoveFoot(FFoot& Foot, const FHold& Hold, double YawDeg, double Earlier, double Now) const;
	bool IsFlatClearGround(const FFoot& Foot, const FVector& ToCm, double CenterTop) const;
	double UnderSole(const FVector& Probe, const FVector& Across, double AtZ, const IMurimHeroFloor& Floor) const;
	void CheckPlantedHeel(FFoot& Foot, const IMurimHeroFloor& Floor, bool bOnTreads) const;
	void ClearGround(FFoot& Foot, const FVector& ToCm, const FMurimHeroFeetInput& Input,
	                 const IMurimHeroFloor& Floor) const;
	void RaiseOverGround(FFoot& Foot, double Share, double Dt) const;
	bool IsAskedToMove(int32 Side, double FacingYawDeg) const;
	double ErrorAtRest(const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan, int32 Side);
	void Roll(FFoot& Foot, const FMurimHeroFootPlan& Plan, const FMurimHeroFeetInput& Input) const;
	/** How much too near a wall ahead a foot is with its ball there. */
	FVector OutOfWall(const FVector& BallCm, const FVector& Ahead, const IMurimHeroFloor& Floor) const;
	void HoldBack(FFoot& Foot, const FMurimHeroFeetInput& Input, int32 Side, const IMurimHeroFloor& Floor,
	              bool bLooks) const;
	int32 FootToMove(const FMurimHeroFeetInput& Input, const FMurimHeroScore& Score, const IMurimHeroFloor& Floor);
	void TipOver(FFoot& Foot, const FVector& Aim, const IMurimHeroFloor& Floor) const;
	void Correct(const FMurimHeroFeetInput& Input, const FMurimHeroScore& Score, const IMurimHeroFloor& Floor);
	void Stand(FFoot& Foot) const;
	void BeginCatch(FFoot& Foot, const FVector& ToCm, double StaySec) const;
	/** Lifts toward a height without a jump, whatever the foot was doing before. */
	/** Keeps a hurried foot, and any foot on its way down, clear of the ground while it still has far to go. */
	void KeepClear(FFoot& Foot, double Swing, double BeforeCm, double Dt) const;
	void LiftTo(FFoot& Foot, const FMurimHeroFootPlan& Plan, bool bChanged, double Dt) const;
	/** Normal is the ground the foot last stood on. Uphill the whole step moves ahead, or the hips would have to dive.
	 */
	double BendDeg(const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan) const;
	double TurnToStrike(const FMurimHeroFeetInput& Input, double Ahead) const;
	FVector AimFor(const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan,
	               const FVector& Normal = FVector::UpVector) const;
	FVector OnTheWay(const FVector& AimCm, const IMurimHeroFloor& Floor) const;
	bool FollowUp(const FVector& AimCm, const IMurimHeroFloor& Floor, FVector& OutCm, FVector& OutNormal) const;
	FHold FindHold(const FVector& AimCm, double YawDeg, const IMurimHeroFloor& Floor) const;
	/** Whether a foot may stay there while she stands: not far below her, and not over nothing. */
	bool IsFitForRest(const FVector& AtCm, bool bGround) const;
	/** Beside the other foot on its own side, or behind it on one line. */
	bool IsClearOfOther(const FVector& AtCm, const FVector& Along) const;
	bool TakeLedge(FHold& Hold, const FVector& SpotCm, const FVector& Along, const IMurimHeroFloor& Floor) const;
	/**
	 * A person at a ledge stands on the ledge. The nearest place on her own level, clear of the other foot. Looks at a
	 * few places a frame, because each costs traces and nobody sees a foot at rest choose its place two frames later.
	 */
	ELedge KeepOnLedge(FHold& Hold, FLedgeSearch& Search, const IMurimHeroFloor& Floor) const;
	double RimAboveCm(const IMurimHeroFloor& Floor) const;
	double LevelToward(const FVector& ToCm, const IMurimHeroFloor& Floor) const;
	bool IsPastRim(const FFoot& Foot, const IMurimHeroFloor& Floor) const;
	bool ComesBack(FFoot& Foot, const FMurimHeroFeetInput& Input, const FMurimHeroFootPlan& Plan,
	               const IMurimHeroFloor& Floor) const;
	/** A stride that would come down beyond a rim while she stops is shortened back to it, all in one frame. */
	bool ShortenToRim(FHold& Hold, const FVector& AimCm, double YawDeg, const IMurimHeroFloor& Floor) const;
	void FitToTread(FHold& Hold, const FVector& Along, const IMurimHeroFloor& Floor) const;
	void LookAnew(FFoot& Foot, const FVector& AimCm, double YawDeg, const IMurimHeroFloor& Floor) const;
	void LookOn(FFoot& Foot, const IMurimHeroFloor& Floor) const;
	FHold LookUpHold(FFoot& Foot, const FVector& AimCm, double YawDeg, const IMurimHeroFloor& Floor) const;
	FHold KeepHold(FFoot& Foot, const FVector& AimCm, double YawDeg, const FMurimHeroFootPlan& Plan,
	               const IMurimHeroFloor& Floor) const;

	FFoot Feet[2];
	FMurimHeroFootPlan Plans[2];
	bool bReady = false;
	bool bNewSource = false;
	double LastFacingDeg = 0.0;
	double YawRate = 0.0;
	FVector HeroCm = FVector::ZeroVector;        // Her own feet this frame
	double PaceCmPerSec = 0.0;                   // Hers, and for a while after she slows down the one she had
	double SunkCm = 0.0;                         // How far her body has sunk past a rim, while she stops there
	FVector StopCm = FVector::ZeroVector;        // Where she comes to rest. The same place once she stands
	FVector HeadingDir = FVector::ForwardVector; // The way she goes, or faces when she stands
	bool bAtRest = false;
	double StillSec = 0.0;  // For how long nothing has moved the body at rest
	bool bSettling = false; // At rest or about to be
	bool bStopBegins = false;
	bool bTurnsOnBall = false;
	bool bComesToRest = false;             // Within her own step, without a clip for it
	FVector OtherCm = FVector::ZeroVector; // Where the foot stands that is not being placed
	double OutwardSign = 1.0;              // To the right for the right foot
};

/** Two bones to a target, bending about the knee's own hinge. Never stretches and never turns the knee round. */
struct MURIMGAME_API FMurimHeroLegSolve
{
	static constexpr double MostHeelUpDeg = -58.0;
	/** The least a leg folds to. A heel comes no nearer the hip than this. */
	static double MinReachCm(const FMurimHeroLeg& Leg)
	{
		return Leg.LengthCm() * 0.44;
	}
	static double SoftReachCm(const FMurimHeroLeg& Leg)
	{
		return Leg.LengthCm() * 0.985;
	}
	static double MaxReachCm(const FMurimHeroLeg& Leg)
	{
		return Leg.LengthCm() * 0.993;
	}
	static double StraightCm(const FMurimHeroLeg& Leg)
	{
		return Leg.LengthCm() * 0.9995;
	}
	/** Leans the heel up until the ankle is this near the hip. False when even that is too far. */
	static bool LeanToReach(const FMurimHeroLeg& Leg, const FVector& HipCm, const FVector& Normal, double ReachCm,
	                        FMurimHeroPrint& InOutPrint);
	/**
	 * The same for a foot out to the side. There a heel that comes up helps only so far, because the ankle goes forward
	 * over the toes too. So it goes up step by step until it reaches, or stays where it comes nearest.
	 */
	static bool LeanBesideHer(const FMurimHeroLeg& Leg, const FVector& HipCm, const FVector& Normal, double ReachCm,
	                          FMurimHeroPrint& InOutPrint);
	/** Moves thigh, calf and foot in component space, then everything that hangs from them. */
	static void Apply(const FMurimHeroRig& Rig, const FMurimHeroLeg& Leg, const FTransform& FootTarget,
	                  const TArray<FTransform>& Local, TArray<FTransform>& InOutComponent);
};
