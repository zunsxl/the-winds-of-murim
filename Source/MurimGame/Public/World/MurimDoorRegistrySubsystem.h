#pragma once

#include "Core/MurimGameTypes.h"
#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "MurimDoorRegistrySubsystem.generated.h"

class AMurimDoorActor;
class AMurimGhostCamera;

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
	void RegisterDoor(AMurimDoorActor* Door);
	void UnregisterDoor(AMurimDoorActor* Door);

	void StepAllDoors(float DeltaSeconds, bool bPaused, AMurimGhostCamera* ActiveCamera = nullptr,
	                  double DoorNudgeMarginCm = 18.0);
	void ResetAllDoorsToClosed();

	AMurimDoorActor* FindDoorById(const FString& DoorId) const;
	TArray<AMurimDoorActor*> GetRegisteredDoors() const;
	int32 GetDoorCount() const { return RegisteredDoors.Num(); }

private:
	UPROPERTY(Transient)
	TArray<TWeakObjectPtr<AMurimDoorActor>> RegisteredDoors;
};
