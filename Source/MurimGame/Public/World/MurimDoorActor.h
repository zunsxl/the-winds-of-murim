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

/** An upright walking body that a closing door waits for and an opening leaf lets through (v0.3.0). */
struct FMurimDoorBody
{
	FVector FeetCm = FVector::ZeroVector;
	double RadiusCm = 34.0;
	double HeightCm = 180.0;
};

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
	/** Hold the door for a crossing. Repeated requests are safe. Wait for IsFullyOpen before entering. */
	void BeginPassage(AActor* Walker);
	/** Somebody draws the leaves towards themselves. They start slowly, until that person has stepped back. */
	void PullGently()
	{
		bPulled = true;
	}
	static constexpr double PalmCm = 2.0;     // From the face of the leaf to the joints of a hand that lies on it
	static constexpr double SlowShare = 0.40; // Of the usual pace, for as long as that takes
	/** Release on exit or cancellation. The last walker shuts even a door the hero left open. */
	void EndPassage(AActor* Walker);
	void ResetDoorToClosed();
	void StepDoor(float DeltaSeconds, bool bPaused, AMurimGhostCamera* ActiveCamera = nullptr,
	              double DoorNudgeMarginCm = 18.0);
	/**
	 * The same step around a walking hero. A closing door waits until the body is out of the way of its leaves and
	 * never moves it. A leaf in motion does not block pawns, and an open one blocks them again once the body is clear
	 * of it.
	 */
	void StepDoor(float DeltaSeconds, bool bPaused, const FMurimDoorBody& Body);

	const FString& GetDoorId() const
	{
		return DoorId;
	}
	const FString& GetBuildingId() const
	{
		return BuildingId;
	}
	EMurimDoorVariant GetDoorVariant() const
	{
		return DoorVariant;
	}
	double GetClearOpeningCm() const
	{
		return ClearOpeningCm;
	}
	int32 GetHingeSign() const
	{
		return HingeSign;
	}
	const FMurimDoorStateModel& GetDoorModel() const
	{
		return DoorModel;
	}
	bool AreLeavesBlockingPawns() const
	{
		return bLeavesBlockPawns;
	}
	/** A bystander already in the swing can step out. Other walkers wait outside until the leaf passes. */
	bool EntersClosingSweep(const FVector& From, const FMurimDoorBody& Next) const;
	/**
	 * Where a palm meets a leaf at this height over Feet, on the face towards Feet, once the leaf has opened for
	 * another AheadSec. bLeftLeaf picks between two leaves as Feet sees them. Turned is how far the leaf has gone, 0
	 * to 1.
	 */
	FVector PalmOnLeaf(const FVector& Feet, bool bLeftLeaf, double HeightCm, double AheadSec, double& Turned) const;
	/** Off the face that PalmOnLeaf speaks of, for a leaf that has gone this far. */
	FVector LeafNormal(const FVector& Feet, bool bLeftLeaf, double Turned) const;
	/** The leaf opens towards this place. A sliding one opens towards nobody. */
	bool OpensTowards(const FVector& Feet) const;
	bool NeedsStep() const
	{
		return DoorModel.IsMoving() || !bLeavesBlockPawns || !PassageWalkers.IsEmpty();
	}
	FString GetPromptVerb() const
	{
		return FString(DoorModel.GetPromptVerb());
	}
	UBoxComponent* GetInteractHitBox() const
	{
		return InteractHitBox;
	}
	UBoxComponent* GetClearanceZone() const
	{
		return ClearanceZone;
	}
	USceneComponent* GetPrimaryLeafPivot() const
	{
		return PrimaryLeafPivot;
	}
	USceneComponent* GetSecondaryLeafPivot() const
	{
		return SecondaryLeafPivot;
	}
	UStaticMeshComponent* GetPrimaryLeafMesh() const
	{
		return PrimaryLeafMesh;
	}
	UStaticMeshComponent* GetSecondaryLeafMesh() const
	{
		return SecondaryLeafMesh;
	}

private:
	void ResolveVariantFromMetadata();
	void ConfigureGeometryLayout();
	void ApplyLeafTransforms();
	void ReleaseWalkers(AActor* Leaving = nullptr);
	void StepPassage(float DeltaSeconds, const FMurimDoorBody* Hero, AMurimGhostCamera* ActiveCamera,
	                 double DoorNudgeMarginCm);
	bool IsAnyoneInLeafPath(const FMurimDoorBody* Hero, bool bOnlyTouching) const;
	bool TryNudgeCameraClearOnClose(AMurimGhostCamera* ActiveCamera, double DoorNudgeMarginCm);
	bool IsPaired() const;
	/** Of the usual speed. */
	double GetPaceShare() const;
	double GetSpanCm() const;
	/** True if the body stands where a leaf still has to pass, or if bOnlyTouching, where a leaf is now. */
	bool IsBodyInLeafPath(const FMurimDoorBody& Body, bool bOnlyTouching) const;
	void SetLeavesBlockPawns(bool bBlock);
	void NotifyRegistryActive();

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
	TArray<TWeakObjectPtr<AActor>> PassageWalkers;
	bool bNudgeAttemptedThisClose = false;
	bool bLeavesBlockPawns = true;
	bool bPulled = false;
	bool bLeafTransformsSynced = false;
};
