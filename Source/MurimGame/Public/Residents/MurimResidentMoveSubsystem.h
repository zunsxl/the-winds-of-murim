#pragma once

#include "CoreMinimal.h"
#include "MurimResidentMoveTypes.h"
#include "Subsystems/WorldSubsystem.h"
#include "MurimResidentMoveSubsystem.generated.h"

class AMurimDoorActor;
class AMurimResidentActor;
struct FMurimFooting;

/** Which way somebody is thrown or makes room, seen from themselves. */
enum class EMurimResidentSide : uint8
{
	Front,
	Back,
	Left,
	Right
};

namespace MurimResidentErrands
{
struct FHandPlan;
}

/**
 * Everyday movements on request (v0.4.0): turn, make room, stumble, sit, eat, sleep, work, answer. The caller decides
 * when. Routes belong to UMurimResidentNavigationSubsystem, and whoever is on one stays with it. Every call says at
 * once whether it was accepted, and a refusal changes nothing.
 */
UCLASS()
class MURIMGAME_API UMurimResidentMoveSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;
	/** Only passes the time that the world did not already pass before its actors moved. */
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

	/** One frame for bodies, turns and short ways. Navigation runs right after it. Tests call it themselves. */
	void Step(double DeltaSeconds);
	/** Settle one person under the pass-time fade without advancing other people's moves. */
	void StepOne(AMurimResidentActor& Person, double Seconds);
	void Forget(AMurimResidentActor& Person);

	bool SetGait(AMurimResidentActor* Person, EMurimResidentMove Gait) const;
	/** Turns on the spot, on stepping feet. */
	bool FaceYaw(AMurimResidentActor* Person, double WorldYawDeg);
	/** About 65 cm to one side. Loaded, official and frail people hold their line, and so does whoever has no room. */
	bool StepAside(AMurimResidentActor* Person, EMurimResidentSide Side, double Cm = 65.0);
	/** Thrown up to 45 cm that way and caught by the next steps. Never into a wall and never down. */
	bool Stumble(AMurimResidentActor* Person, EMurimResidentSide Side);
	/**
	 * Seat is the floor below the middle of the seat, and its +X is the way the person will face. TopCm is the height
	 * of the seat from 37 to 50. Walk up to the seat first: the last 2 m go straight.
	 */
	bool SitAt(AMurimResidentActor* Person, const FTransform& Seat, double TopCm = 47.0);
	bool Eat(AMurimResidentActor* Person);
	/**
	 * Bed is the floor below the middle of a bed of 200 by 95 cm. +X points out over the long edge where the person
	 * gets in. The head comes to lie to the right of that, so +X is the local -Y of the city's beds with the bolster at
	 * -X. TopCm is the surface under the sleeper. If the quilt rises above the collision hull, specify the
	 * height of that hull separately so only the furniture being used is ignored for the final steps. Move the
	 * sleeper a few cm towards the foot if the head would cross the rail. The support stays where it is.
	 */
	bool LieAt(AMurimResidentActor* Person, const FTransform& Bed, double TopCm = 47.5, double HullCm = 0.0,
	           double FootwardCm = 0.0);
	/** Off a seat or out of bed. */
	bool GetUp(AMurimResidentActor* Person);
	bool Work(AMurimResidentActor* Person);
	bool Sweep(AMurimResidentActor* Person);
	bool PickUp(AMurimResidentActor* Person);
	bool PutDown(AMurimResidentActor* Person);
	bool TakeOff(AMurimResidentActor* Person);
	bool PutOn(AMurimResidentActor* Person);
	/** Turns so that the open hand points there. */
	bool GestureOut(AMurimResidentActor* Person, const FVector& TowardsCm);
	/** In the manner of this person. Householders draw back half a step. */
	bool Salute(AMurimResidentActor* Person);
	/** Ends work, a meal or a gesture and keeps the posture. */
	bool Rest(AMurimResidentActor* Person);

	/**
	 * The hand on a leaf that is about to open. Returns how long the leaf has to wait for it, 0 without a hand.
	 * ThroughCm is where the way through the door leads, for a landing with something else before the leaf.
	 */
	double UseDoor(AMurimResidentActor* Person, AMurimDoorActor* Door, const FVector* ThroughCm = nullptr);
	/** The way through the door is off. The arm comes back, and the body with it. */
	void CancelReach(const AMurimResidentActor* Person);
	/** The hand that UseDoor sent has not arrived. The leaf stays shut. After MostLateSec it is tried once more. */
	bool IsHandShort(const AMurimResidentActor& Person) const;
	static constexpr double MostLateSec = 1.0;
	static constexpr double MostLeanCm = 17.0; // Beyond the step, for what the drawn arm still lacks
	/**
	 * Somebody with the bundle in both arms turns one side to the leaf, holds on with the other arm and reaches past
	 * the bundle. A smaller thing in the other hand is kept off this leaf by a part of that turn, as little as will do.
	 * How far the body is turned to its right, 0 with free hands.
	 */
	double DoorTurnDeg(AMurimResidentActor& Person, const AMurimDoorActor& Door, const FVector* ThroughCm = nullptr);
	/** The eight corners of the bundle where it is now, in the world. Empty without one. */
	static TArray<FVector, TInlineAllocator<8>> BundleCornersCm(const AMurimResidentActor& Person);
	/** The same for what they hold of their own in that hand. */
	static TArray<FVector, TInlineAllocator<8>> OwnCornersCm(const AMurimResidentActor& Person, bool bLeftHand);
	/** Whatever could go through a leaf before the body: the bundle, or what the hand away from the leaf holds. */
	static TArray<FVector, TInlineAllocator<8>> WideCornersCm(const AMurimResidentActor& Person);
	/** They turn one side to a leaf, or what they hold would go through it. */
	static bool StandsSideways(const AMurimResidentActor& Person);
	/** They stand to a leaf as DoorTurnDeg says, because they hold something. */
	static bool TurnsAtDoor(const AMurimResidentActor& Person);
	/** A hand is out, on a leaf or on its way back from it. */
	bool IsAtDoor(const AMurimResidentActor& Person) const;
	/** Still on its way to the leaf or on it. A stumble or CancelReach ends that. */
	bool IsReaching(const AMurimResidentActor& Person) const;
	/** Everybody is back in their stance at their place. For a new session. */
	void ForgetAll();
	/** Turns or walks a short way by itself at the moment. */
	bool IsOnTheMove(const AMurimResidentActor* Person) const;

	/**
	 * Before a walk: somebody who sits or lies gets up, takes up what stands within 2 m and steps clear. True once the
	 * way is free. ClearPlace is where it then begins.
	 */
	bool GetClear(AMurimResidentActor& Person);
	FVector ClearPlace(const AMurimResidentActor& Person) const;

private:
	struct FSeat
	{
		FVector MiddleCm = FVector::ZeroVector; // Of the top
		FVector2D HalfCm = FVector2D::ZeroVector;
		double YawDeg = 0.0;
		double TopCm = 47.0; // Over the floor
		FVector CameFromCm = FVector::ZeroVector;
		double HullCm = 47.0;

		void IgnoreSupport(FMurimFooting& Footing) const;
	};

	/** How somebody with a thing in the other hand stands to one leaf from one place. */
	struct FStand
	{
		TWeakObjectPtr<const AMurimDoorActor> Door;
		FVector FeetCm = FVector::ZeroVector;
		double TurnDeg = 0.0;
	};

	struct FErrand
	{
		TOptional<FStand> Stand;
		TOptional<double> FaceYawDeg;
		TOptional<FVector> GoCm;
		TOptional<EMurimResidentMove> Then; // Once there and turned
		TOptional<FSeat> Seat;
		FVector SwayCm = FVector::ZeroVector;
		FVector PullBackCm = FVector::ZeroVector;
		TWeakObjectPtr<AMurimDoorActor> Door;
		double PaceCmPerSec = 70.0;
		double SpeedCmPerSec = 0.0;
		double YawSpeed = 0.0;
		double StuckSec = 0.0;
		double SettleSec = 0.0;
		TOptional<FVector> BackCm; // Once their things are taken up, for a walk that begins there
		double SeatLiftCm = 0.0;
		double SwaySec = 0.0; // Until the body comes back over its feet
		double DoorSec = 0.0;
		double HandWeight = 0.0;
		double ReachSec = 0.0;
		double HandUpCm = 105.0;
		double LeanCm = 0.0;
		double RoomCm = 0.0;                            // For that lean
		double TurnDeg = 0.0;                           // At the door
		TWeakObjectPtr<const AMurimDoorActor> TurnedTo; // That door, also once the hand has let go
		bool bLeftHand = false;
		bool bShort = false;
		bool bPulls = false;
		bool bLaneReach = false;
		bool bOnSeat = false;
		bool bSeatShown = false;     // To the surfaces
		bool bAtDoor = false;        // Until the arm is back, whatever has become of the door
		bool bFetchesThings = false; // After getting up
		bool bTriedToFetch = false;
		bool bOtherExit = false; // Off the seat by another way, as the first was blocked

		double StepInSec() const
		{
			return (bLaneReach ? 0.49 : 0.33) * ReachSec;
		}

		bool ClearOfSwing(double Turned, bool bMoves) const
		{
			return PullBackCm.IsZero() || Turned >= 0.72 || !bMoves;
		}
	};

	bool CanAct(const AMurimResidentActor* Person) const;
	bool IsWalking(AMurimResidentActor* Person) const;
	bool DoStanding(AMurimResidentActor* Person, EMurimResidentMove Move);
	struct FSettle
	{
		FTransform Place;
		FVector MiddleInBody;
		FVector2D HalfCm;
		double TopCm = 47.0;
		EMurimResidentMove Then;
		double HullCm = 0.0;
	};
	bool SettleAt(AMurimResidentActor& Person, const FSettle& Settle);
	/** How far the body can go that way over clear floor, and where that is. */
	static double RoomTowards(const AMurimResidentActor& Person, const FVector& Way, double Cm, FVector& OutFeet);
	/**
	 * Cuts the step to a leaf to the room there is, and measures the room to lean on from there. False when more than
	 * ShortCm of the step is missing, more than a lean makes up for, or something is between the hand and the leaf.
	 */
	static bool FitStep(const AMurimResidentActor& Person, const AMurimDoorActor& Door, const FVector& Ahead,
	                    double ShortCm, MurimResidentErrands::FHandPlan& Plan);
	/** The least turn that keeps the thing in the other hand off this leaf and still brings the hand to it. */
	double ThingTurnDeg(AMurimResidentActor& Person, const AMurimDoorActor& Door, const FVector* ThroughCm);
	bool CheckDoorTurn(AMurimResidentActor& Person, const AMurimDoorActor& Door, const FVector* ThroughCm,
	                   MurimResidentErrands::FHandPlan& Plan);
	static bool PlanStep(const AMurimResidentActor& Person, const AMurimDoorActor& Door, const FVector& ThroughCm,
	                     MurimResidentErrands::FHandPlan& Plan);
	double StartReach(AMurimResidentActor* Person, AMurimDoorActor* Door, const MurimResidentErrands::FHandPlan& Plan,
	                  bool bSideways);
	void OnPreActorTick(UWorld* InWorld, ELevelTick Type, float DeltaSeconds);
	void StepPerson(AMurimResidentActor& Person, FErrand& Errand, double DeltaSeconds) const;
	/** Straight to load and tools that stand further off than a hand reaches. */
	static void FetchThings(AMurimResidentActor& Person, FErrand& Errand);
	static bool CanFetch(const AMurimResidentActor& Person);
	static void GiveUp(FErrand& Errand);
	/** On the way to a seat or their things, or back from there. Its place and facing are settled. */
	static bool IsBooked(const FErrand& Errand);
	static void StepStuck(const AMurimResidentActor& Person, FErrand& Errand, double DeltaSeconds);
	/** Clear ground around a seat, reached from it in a straight line. */
	static bool FindExit(const AMurimResidentActor& Person, const FSeat& Seat, FVector& OutFeet);
	static void StepArrival(AMurimResidentActor& Person, FErrand& Errand, double DeltaSeconds);
	static bool StepTurn(AMurimResidentActor& Person, FErrand& Errand, double DeltaSeconds);
	static bool StepWay(AMurimResidentActor& Person, FErrand& Errand, double DeltaSeconds);
	static void StepSway(AMurimResidentActor& Person, FErrand& Errand, double DeltaSeconds);
	static bool IsShort(const AMurimResidentActor& Person, const FErrand& Errand, const AMurimDoorActor& Door);
	static void FadeHand(AMurimResidentActor& Person, FErrand& Errand, double DeltaSeconds);
	static void LeaveDoor(AMurimResidentActor& Person, FErrand& Errand);
	static void LeanIn(const AMurimResidentActor& Person, FErrand& Errand, const FVector& Palm, const FVector& Ahead);
	static void DrawBack(AMurimResidentActor& Person, FErrand& Errand);
	static bool Holds(const AMurimResidentActor& Person, const FErrand& Errand, const FVector& Palm, double Turned,
	                  bool bMoves);
	static void StepHand(AMurimResidentActor& Person, FErrand& Errand, double DeltaSeconds);
	static void SetPalm(AMurimResidentActor& Person, const FErrand& Errand, const FVector& Palm, const FVector& Away,
	                    bool bHolds);
	static void LeaveSeat(AMurimResidentActor& Person, FErrand& Errand);
	static void StepSeat(AMurimResidentActor& Person, FErrand& Errand, double DeltaSeconds);

	TMap<TWeakObjectPtr<AMurimResidentActor>, FErrand> Errands;
	FDelegateHandle PreTick;
	bool bSteppedAhead = false; // This frame's time is already spent
};
