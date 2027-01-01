#pragma once

#include "CollisionQueryParams.h"
#include "Math/Vector.h"

class AActor;
class AMurimDoorActor;
class FMurimFootpaths;
class UWorld;
class UInstancedStaticMeshComponent;
class UMurimDoorRegistrySubsystem;
struct FBodyInstance;

/** Measured in world centimetres at the feet. Both the editor survey and live walks use these floor rules. */
struct MURIMGAME_API FMurimFooting
{
	static constexpr float RadiusCm = 30.0f;
	static constexpr float HalfHeightCm = 86.0f;
	static constexpr double StepCm = 19.0; // 18 cm riser and 1 cm of surface wear

	/** The editor fits guarded links through the openings. In play the real leaves always count. */
	explicit FMurimFooting(const UWorld& InWorld, const AActor* Walker = nullptr, bool bSurvey = false);
	/** In the live city the route data also supplies clearances for props without collision. */
	FMurimFooting(const AActor& Walker, const FMurimFootpaths& InPaths);
	bool FloorAt(const FVector& At, double& FloorCm) const;
	bool CanStand(const FVector& Feet, float MarginCm = 0.0f) const;
	/** What one point of a sole meets between UpCm above and DownCm below. Feet reach further than the body steps. */
	bool SoleMeets(const FVector& At, double UpCm, double DownCm, double& FloorCm) const;
	/** Check the full body between two supported positions, including moving obstacles. */
	bool Clear(const FVector& From, const FVector& To) const;
	/** Nothing is in the way of a hand, or of something else that small. */
	bool HandClear(const FVector& From, const FVector& To, double HalfCm) const;
	/** The first solid obstruction along an approach, if it is an open leaf. */
	AMurimDoorActor* OpenLeafInWay(const FVector& From, const FVector& To, double& Distance) const;
	/** Sample at equal distances, independent of frame time. A failed run leaves no partial walk. */
	bool Measure(const FVector& From, const FVector& To, TArray<FVector>* Out = nullptr) const;
	/** The seat or bed somebody is on the way to: what has its top at this height within the box, and nothing beside
	 * it.
	 */
	void IgnoreFurniture(const FVector& TopMiddle, const FVector2D& HalfCm, double YawDeg, double OverFloorCm);
	/** Test a proposed pair of paths before either person moves. Actual steps always see both bodies. */
	FMurimFooting ForPassingPlan(const AActor& Companion) const;
	/** For a covered change of places, leave out the old bodies of the people moving together. */
	void IgnoreVacating(const AActor& Person);

private:
	bool Contact(const FVector& At, double& Height) const;
	void IgnoreInstances(const UInstancedStaticMeshComponent& Batch, const TSet<int32>& Seats, const FVector& Place);
	bool MeetsParkedHero(const FVector& From, const FVector& To, double MarginCm = 0.0) const;
	const UWorld& World;
	// The query can only leave out a whole batch. These are the others of it nearby, and they still count. A footing
	// lives for one frame at most, and no batch changes in that time.
	TArray<const FBodyInstance*> StillThere;
	const FMurimFootpaths* Paths = nullptr;
	const UMurimDoorRegistrySubsystem* Doors = nullptr;
	FVector ParkedFeet = FVector::ZeroVector;
	double ParkedRadius = 0.0;
	double ParkedHeight = 0.0;
	FCollisionQueryParams Query;
	FCollisionResponseParams Response;
};
