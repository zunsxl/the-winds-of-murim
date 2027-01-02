#pragma once

#include "CoreMinimal.h"
#include "MurimFootpaths.h"
#include "Subsystems/WorldSubsystem.h"
#include "MurimResidentNavigationSubsystem.generated.h"

class AMurimDoorActor;
class AMurimResidentActor;
struct FMurimFooting;

enum class EMurimWalkState : uint8
{
	Idle,
	Walking,
	Waiting,
	Arrived,
	Blocked
};

/** One request at a time per person. The caller chooses when and where to walk. */
UCLASS()
class MURIMGAME_API UMurimResidentNavigationSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Deinitialize() override;
	/** Only passes the time that did not already pass before the actors moved. */
	virtual void Tick(float DeltaTime) override;
	/** One frame of every walk. */
	void PassTime(float DeltaTime);
	/** The same ahead of all actors, so that poses see where the bodies stand. The next Tick then has nothing to do. */
	void PassAhead(float DeltaTime);
	virtual TStatId GetStatId() const override;

	/** Named rooms, streets, stair landings, bridge decks and door approaches. */
	bool WalkToPlace(AMurimResidentActor* Walker, const FString& Place);
	/** Exact world feet in cm. Reject an unsupported destination or an unsafe join. */
	bool WalkTo(AMurimResidentActor* Walker, const FVector& FeetCm);
	/** Finishes a crossing already under way so nobody is left between the leaves or in a wheel track. */
	void Stop(AMurimResidentActor* Walker);
	EMurimWalkState GetState(AMurimResidentActor* Walker) const;
	/** Loaded on first use. A broken page or missing city returns null. */
	const FMurimFootpaths* GetFootpaths();
	/** The world keeps its people between sessions. Return them to their authored positions. */
	void ResetWalks();
	/** Only for a covered time jump. Release any door held by this walker. */
	void ForgetWalk(AMurimResidentActor& Walker);

private:
	struct FLeg
	{
		FVector To;
		int32 Link = INDEX_NONE; // A free join at the very start or end
	};

	struct FWalk
	{
		TArray<FLeg> Legs;
		// A step aside at the landing or a pause within reach of an open leaf. The original goal stays put.
		TOptional<FVector> Passing;
		TArray<FVector> Surface;
		double DistanceCm = 0.0;
		TSet<int32> Blocked;
		TWeakObjectPtr<AMurimDoorActor> Door;
		FVector Destination = FVector::ZeroVector;
		int32 GoalPoint = INDEX_NONE;
		int32 Next = 0;
		double WaitSec = 0.0;
		double LastOpenAmount = 0.0;
		double TurnBackSec = 0.0;
		double SinceShelterCm = 0.0;
		double SpeedCmPerSec = 0.0;
		double YawSpeed = 0.0;
		double HandSec = 0.0;                  // Until the hand lies on the leaf
		FVector StartCm = FVector::ZeroVector; // Where the plan begins
		bool bSetOff = false;
		bool bHandReaches = false;
		EMurimWalkState State = EMurimWalkState::Walking;
		bool bCrossing = false;
		bool bStopWhenClear = false;
		bool bRetreat = false;
		bool bLane = false;

		const FVector& Target() const
		{
			return Passing.IsSet() ? Passing.GetValue() : Legs[Next].To;
		}
	};

	bool CanStart(const AMurimResidentActor* Walker) const;
	int32 FindJoin(const FMurimFooting& Footing, const FVector& Feet, bool bDeparting) const;
	bool CanFinishDirectly(const FMurimFooting& Footing, const FVector& Start, const FWalk& Walk) const;
	bool Request(AMurimResidentActor& Walker, int32 Goal, const FVector& Destination);
	void RecheckBlocked(const FMurimFooting& Footing, const FWalk* Current, FWalk& NewWalk) const;
	bool Plan(const FMurimFooting& Footing, const FVector& Start, FWalk& Walk) const;
	/** The hand comes to a closed leaf before it moves. False as soon as the door may open. */
	bool ReachesForDoor(AMurimResidentActor& Walker, FWalk& Walk, double Seconds) const;
	bool SendHand(AMurimResidentActor& Walker, FWalk& Walk, double Seconds) const;
	FVector HeadingAtDoor(AMurimResidentActor& Walker, const FWalk& Walk, bool bDoorAhead, bool& bSideways) const;
	static bool TurnsBack(const AMurimResidentActor& Walker, FWalk& Walk, double TurnLeftDeg, double Seconds);
	bool IsOpenedByOther(const AMurimResidentActor& Walker, int32 Link) const;
	FVector HeadingOf(const FVector& Feet, const FWalk& Walk) const;
	double LeadDoorTurn(FVector From, const FWalk& Walk) const;
	bool OpensLater(const FLeg& Leg) const;
	AMurimDoorActor* DoorOf(const FLeg& Leg) const;
	/** The speed that still allows for the corners and stops ahead. OutStopCm is where they stand, below 0 if far off.
	 */
	double SpeedAhead(const FWalk& Walk, double LeftCm, double PaceCmPerSec, double& OutStopCm) const;
	bool PrepareRun(AMurimResidentActor& Walker, FWalk& Walk, const FMurimFooting& Footing) const;
	static bool SweepStep(const FMurimFooting& Footing, const FWalk& Walk, double End, bool bLastStep, FVector& Feet);
	bool ClearPassage(AMurimResidentActor& Walker, FWalk& Walk, const FMurimFooting& Footing) const;
	const FLeg* UpcomingDoor(const FWalk& Walk) const;
	bool MakeRoom(AMurimResidentActor& Walker, const FLeg& Passage, AMurimResidentActor& Other, FWalk& Return) const;
	bool TryPass(AMurimResidentActor& Walker, FWalk& Walk);
	bool ClearOpenLeaf(AMurimResidentActor& Walker, FWalk& Walk, const FMurimFooting& Footing) const;
	/** Checks that the way begins where the walker stands by now, and plans again if not. False when that ends it. */
	bool SetsOff(AMurimResidentActor& Walker, FWalk& Walk);
	bool IsReady(AMurimResidentActor& Walker) const;
	void Advance(AMurimResidentActor& Walker, FWalk& Walk, double Seconds);
	struct FPace
	{
		FRotator Facing;
		double TurnLeftDeg = 0.0;
		double Share = 1.0; // Of the full pace, as far as the turn allows
		double Seconds = 0.0;
	};
	static bool IsOnStairs(const FWalk& Walk);
	bool JoinsNext(const FWalk& Walk) const;
	bool FollowSurface(AMurimResidentActor& Walker, FWalk& Walk, const FMurimFooting& Footing, const FRotator& Facing,
	                   double& Distance);
	void TakeStep(AMurimResidentActor& Walker, FWalk& Walk, const FMurimFooting& Footing, const FPace& Frame);
	void ReachWaypoint(AMurimResidentActor& Walker, FWalk& Walk);
	void Wait(AMurimResidentActor& Walker, FWalk& Walk, const FMurimFooting& Footing, double Seconds);
	bool AnotherWalkerIsLeaving(const AMurimResidentActor& Walker, const FMurimFooting& Footing,
	                            const FVector& Landing) const;
	bool ContinueAfterWait(AMurimResidentActor& Walker, FWalk& Walk, const FMurimFooting& Footing);
	void Finish(AMurimResidentActor& Walker, FWalk& Walk, EMurimWalkState State);
	void ReleaseDoor(AMurimResidentActor& Walker, FWalk& Walk);

	TMap<TWeakObjectPtr<AMurimResidentActor>, FWalk> Walks;
	FMurimFootpaths Footpaths;
	bool bTriedLoading = false;
	bool bPassedAhead = false; // This frame's time is already spent
};
