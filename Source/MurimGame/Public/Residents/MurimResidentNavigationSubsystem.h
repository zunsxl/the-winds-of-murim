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
	virtual void Tick(float DeltaTime) override;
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
		double SinceShelterCm = 0.0;
		EMurimWalkState State = EMurimWalkState::Walking;
		bool bCrossing = false;
		bool bStopWhenClear = false;
		bool bRetreat = false;

		const FVector& Target() const
		{
			return Passing.IsSet() ? Passing.GetValue() : Legs[Next].To;
		}
	};

	bool CanStart(const AMurimResidentActor* Walker) const;
	int32 FindJoin(const FMurimFooting& Footing, const FVector& Feet, bool bDeparting) const;
	bool Request(AMurimResidentActor& Walker, int32 Goal, const FVector& Destination);
	bool Plan(const FMurimFooting& Footing, const FVector& Start, FWalk& Walk) const;
	bool PrepareRun(AMurimResidentActor& Walker, FWalk& Walk, const FMurimFooting& Footing) const;
	static bool SweepStep(const FMurimFooting& Footing, const FWalk& Walk, double End, bool bLastStep, FVector& Feet);
	bool ClearPassage(AMurimResidentActor& Walker, FWalk& Walk, const FMurimFooting& Footing) const;
	const FLeg* UpcomingDoor(const FWalk& Walk) const;
	bool MakeRoom(AMurimResidentActor& Walker, const FLeg& Passage, AMurimResidentActor& Other, FWalk& Return) const;
	bool TryPass(AMurimResidentActor& Walker, FWalk& Walk);
	bool ClearOpenLeaf(AMurimResidentActor& Walker, FWalk& Walk, const FMurimFooting& Footing) const;
	void Advance(AMurimResidentActor& Walker, FWalk& Walk, double Seconds);
	void ReachWaypoint(AMurimResidentActor& Walker, FWalk& Walk);
	void Wait(AMurimResidentActor& Walker, FWalk& Walk, const FMurimFooting& Footing, double Seconds);
	void Finish(AMurimResidentActor& Walker, FWalk& Walk, EMurimWalkState State);
	void ReleaseDoor(AMurimResidentActor& Walker, FWalk& Walk);

	TMap<TWeakObjectPtr<AMurimResidentActor>, FWalk> Walks;
	FMurimFootpaths Footpaths;
	bool bTriedLoading = false;
};
