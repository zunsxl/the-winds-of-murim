#pragma once

#include "Core/MurimGameTypes.h"
#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "UObject/ObjectKey.h"
#include "MurimDoorRegistrySubsystem.generated.h"

class AMurimDoorActor;
class AMurimGhostCamera;
class UCapsuleComponent;
struct FMurimDoorBody;

/**
 * World subsystem tracking all AMurimDoorActor instances in the active level (ART-024, AC-006..009).
 * Steps active doors in sync with the simulation pause state (freezes on Pause, preserves state across Pass Time),
 * and resets all doors to Closed on Return to Title / StartNewSession.
 */
UCLASS()
class MURIMGAME_API UMurimDoorRegistrySubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	void RegisterDoor(AMurimDoorActor* Door);
	void UnregisterDoor(AMurimDoorActor* Door);
	void MarkDoorActive(AMurimDoorActor* Door);
	bool EntersClosingSweep(const FVector& From, const FMurimDoorBody& Next) const;
	/** Includes bystanders and the hero parked for inspection, even while their collision is disabled. */
	TConstArrayView<TWeakObjectPtr<UCapsuleComponent>> GetWalkingBodies() const
	{
		return WalkingBodies;
	}

	bool IsOpenStorefrontId(const FString& BuildingOrDoorId) const;
	bool IsOpenStorefrontAperture(const AMurimDoorActor* Door) const;
#if !UE_BUILD_SHIPPING
	void SetOpenStorefrontBuildingIdsForTest(const TSet<FString>& InBuildingIds);
#endif

	void StepAllDoors(float DeltaSeconds, bool bPaused, AMurimGhostCamera* ActiveCamera = nullptr,
	                  double DoorNudgeMarginCm = 18.0);
	/** Steps every door around a walking hero instead of the inspection camera. See AMurimDoorActor::StepDoor. */
	void StepAllDoors(float DeltaSeconds, bool bPaused, const FMurimDoorBody& Body);
	void ResetAllDoorsToClosed();

	AMurimDoorActor* FindDoorById(const FString& DoorId) const;
	TArray<AMurimDoorActor*> GetRegisteredDoors() const;
	int32 GetDoorCount() const
	{
		return RegisteredDoors.Num();
	}

private:
	void OnActorSpawned(AActor* Actor);
	void EnsureOpenStorefrontsLoaded() const;
	void StepActiveDoors(TFunctionRef<void(AMurimDoorActor&)> Visit);

	FDelegateHandle SpawnHandle;
	TArray<TWeakObjectPtr<UCapsuleComponent>> WalkingBodies;

	UPROPERTY(Transient)
	TArray<TWeakObjectPtr<AMurimDoorActor>> RegisteredDoors;

	UPROPERTY(Transient)
	TArray<TWeakObjectPtr<AMurimDoorActor>> ActiveDoors;

	TSet<FObjectKey> RegisteredDoorKeys;
	TMap<FString, TWeakObjectPtr<AMurimDoorActor>> DoorsById;

	mutable TSet<FString> OpenStorefrontBuildingIds;
	mutable bool bOpenStorefrontsLoaded = false;
};
