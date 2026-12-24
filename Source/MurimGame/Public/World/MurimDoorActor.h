#pragma once

#include "Core/MurimGameTypes.h"
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MurimDoorStateModel.h"
#include "MurimDoorActor.generated.h"

class AMurimGhostCamera;
class UBoxComponent;
class USceneComponent;
class UStaticMesh;
class UStaticMeshComponent;

/**
 * Working hinged / sliding door actor for Shuangjin (ART-024, AC-006..009, EC-6..7).
 * Paired variants (DoubleHinged, CourtyardGate) instance two positive-scale (1,1,1) leaves
 * with the secondary leaf rotated 180 deg yaw at the opposite jamb (never negative scale).
 */
UCLASS()
class MURIMGAME_API AMurimDoorActor : public AActor
{
	GENERATED_BODY()

public:
	AMurimDoorActor();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	void InitializeFromSpec(const FMurimDoorInstanceSpec& Spec,
	                        const FMurimDoorConfig& InDoorConfig = FMurimDoorConfig{});
	void AssignLeafStaticMesh(UStaticMesh* LeafMesh);

	void ToggleDoor(AMurimGhostCamera* RequestingCamera = nullptr);
	void ResetDoorToClosed();
	void StepDoor(float DeltaSeconds, bool bPaused, AMurimGhostCamera* ActiveCamera = nullptr,
	              double DoorNudgeMarginCm = 18.0);

	const FString& GetDoorId() const { return DoorId; }
	const FString& GetBuildingId() const { return BuildingId; }
	EMurimDoorVariant GetDoorVariant() const { return DoorVariant; }
	double GetClearOpeningCm() const { return ClearOpeningCm; }
	int32 GetHingeSign() const { return HingeSign; }
	const FMurimDoorStateModel& GetDoorModel() const { return DoorModel; }
	FString GetPromptVerb() const { return FString(DoorModel.GetPromptVerb()); }
	UBoxComponent* GetInteractHitBox() const { return InteractHitBox; }
	UBoxComponent* GetClearanceZone() const { return ClearanceZone; }
	USceneComponent* GetPrimaryLeafPivot() const { return PrimaryLeafPivot; }
	USceneComponent* GetSecondaryLeafPivot() const { return SecondaryLeafPivot; }
	UStaticMeshComponent* GetPrimaryLeafMesh() const { return PrimaryLeafMesh; }
	UStaticMeshComponent* GetSecondaryLeafMesh() const { return SecondaryLeafMesh; }

private:
	void ResolveVariantFromMetadata();
	void ConfigureGeometryLayout();
	void ApplyLeafTransforms();
	bool TryNudgeCameraClearOnClose(AMurimGhostCamera* ActiveCamera, double DoorNudgeMarginCm);

	UPROPERTY(VisibleAnywhere, Category = "Murim|Door")
	TObjectPtr<USceneComponent> DoorRoot = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Door")
	TObjectPtr<USceneComponent> PrimaryLeafPivot = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Door")
	TObjectPtr<UStaticMeshComponent> PrimaryLeafMesh = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Door")
	TObjectPtr<UBoxComponent> PrimaryLeafCollisionBox = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Door")
	TObjectPtr<USceneComponent> SecondaryLeafPivot = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Door")
	TObjectPtr<UStaticMeshComponent> SecondaryLeafMesh = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Door")
	TObjectPtr<UBoxComponent> SecondaryLeafCollisionBox = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Door")
	TObjectPtr<UBoxComponent> InteractHitBox = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Door")
	TObjectPtr<UBoxComponent> ClearanceZone = nullptr;

	UPROPERTY(EditAnywhere, Category = "Murim|Door")
	FString DoorId;

	UPROPERTY(EditAnywhere, Category = "Murim|Door")
	FString BuildingId;

	EMurimDoorVariant DoorVariant = EMurimDoorVariant::SingleHinged;

	UPROPERTY(EditAnywhere, Category = "Murim|Door")
	double ClearOpeningCm = 170.0;

	UPROPERTY(EditAnywhere, Category = "Murim|Door")
	int32 HingeSign = 1;

	FMurimDoorConfig DoorConfig;
	FMurimDoorStateModel DoorModel;
	bool bNudgeAttemptedThisClose = false;
};
