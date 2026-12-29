#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MurimMotionModel.h"
#include "MurimBerthActor.generated.h"

class UBoxComponent;
class UInstancedStaticMeshComponent;
class USceneComponent;
class UStaticMesh;
class UStaticMeshComponent;

/**
 * Moored Shuangjin vessel berth assembly (ART-027, ART-031, §2.4, T-ENG-28).
 * - Fixed XY/yaw BerthRoot at design waterline.
 * - Moving HullPivot + HullMesh + RigRoot are strictly NoCollision.
 * - Separate stationary StationaryEnvelopeCollision on BerthRoot uses BlockAll
 *   covering the conservative swept extrema over all permitted heave/pitch/roll.
 * - Two shore anchors (ShoreAnchorA/B) and hull mooring sockets (LineA/LineB)
 *   compute continuous sagged line points (-4*s*(1-s)*18 cm) without drift.
 */
UCLASS()
class MURIMGAME_API AMurimBerthActor : public AActor
{
	GENERATED_BODY()

public:
	AMurimBerthActor();

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	UFUNCTION(BlueprintCallable, Category = "Murim|Berth")
	void ConfigureBerth(
		const FString& InBerthId,
		int32 InWaterSettingIndex,
		float InHalfLengthCm,
		float InHalfBeamCm,
		float InHullHeightCm,
		const FVector& InShoreAnchorAWorldCm,
		const FVector& InShoreAnchorBWorldCm);

	UFUNCTION(BlueprintCallable, Category = "Murim|Berth")
	void AssignHullMesh(UStaticMesh* InHullMesh);

	UFUNCTION(BlueprintCallable, Category = "Murim|Berth")
	void SetExplicitSocketOverrides(
		const FVector& InLineALocalCm,
		const FVector& InLineBLocalCm,
		const FVector& InRigRootLocalCm);

	UFUNCTION(BlueprintCallable, Category = "Murim|Berth")
	void ClearExplicitSocketOverrides();

	UFUNCTION(BlueprintCallable, Category = "Murim|Berth")
	void SyncSocketsFromMeshOrOverrides();

	/** Updates moving hull heave/pitch/roll from deterministic MurimCore motion model (zero scene queries). */
	void ApplyMotionPose(const FMurimMotionModel& MotionModel, double PhaseSec, double DistanceToCameraCm = 0.0);

	/** Evaluates current world-space sagged mooring line point for s in [0, 1]. */
	FVector EvaluateMooringLinePoint(bool bLineB, double S01, const FMurimMotionModel& MotionModel) const;

	UFUNCTION(BlueprintCallable, Category = "Murim|Berth")
	FVector GetLineASocketWorldLocation() const;

	UFUNCTION(BlueprintCallable, Category = "Murim|Berth")
	FVector GetLineBSocketWorldLocation() const;

	UFUNCTION(BlueprintCallable, Category = "Murim|Berth")
	FVector GetRigRootWorldLocation() const;

	UFUNCTION(BlueprintCallable, Category = "Murim|Berth")
	FVector GetLineASocketLocalLocation() const;

	UFUNCTION(BlueprintCallable, Category = "Murim|Berth")
	FVector GetLineBSocketLocalLocation() const;

	UFUNCTION(BlueprintCallable, Category = "Murim|Berth")
	FVector GetRigRootLocalLocation() const;

	const FString& GetBerthId() const { return BerthId; }
	int32 GetWaterSettingIndex() const { return WaterSettingIndex; }
	double GetLastHeaveCm() const { return LastHeaveCm; }
	double GetLastPitchDeg() const { return LastPitchDeg; }
	double GetLastRollDeg() const { return LastRollDeg; }
	UBoxComponent* GetStationaryEnvelopeCollision() const { return StationaryEnvelopeCollision; }
	UStaticMeshComponent* GetHullMeshComponent() const { return HullMeshComponent; }
	USceneComponent* GetHullPivot() const { return HullPivot; }
	USceneComponent* GetRigRoot() const { return RigRoot; }
	UInstancedStaticMeshComponent* GetMooringLineAMesh() const { return MooringLineAMesh; }
	UInstancedStaticMeshComponent* GetMooringLineBMesh() const { return MooringLineBMesh; }
	UStaticMeshComponent* GetWaterDisturbanceCollar() const { return WaterDisturbanceCollar; }
	float GetLastWaterDisturbanceIntensity() const { return LastWaterDisturbanceIntensity; }
	bool GetMooringLineRenderedEndpoints(bool bLineB, FVector& OutStartWorldCm, FVector& OutEndWorldCm) const;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Berth")
	bool bUseExplicitSocketOverrides = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Berth", meta = (EditCondition = "bUseExplicitSocketOverrides"))
	FVector LineALocalCm = FVector(-294.0, 0.0, 112.0);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Berth", meta = (EditCondition = "bUseExplicitSocketOverrides"))
	FVector LineBLocalCm = FVector(294.0, 0.0, 112.0);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Berth", meta = (EditCondition = "bUseExplicitSocketOverrides"))
	FVector RigRootLocalCm = FVector(0.0, 0.0, 112.0);

private:
	struct FMooringLineVisualCache
	{
		bool bValid = false;
		bool bUsedMotionModel = false;
		FVector LastStartWorldCm = FVector::ZeroVector;
		FVector LastEndWorldCm = FVector::ZeroVector;
	};

	void RebuildStationaryEnvelope(double MaxHeaveCm);
	void EnsureMooringLineInstances(UInstancedStaticMeshComponent* LineMesh);
	void RebuildMooringSegmentTransforms(bool bLineB, const FVector& Start, const FVector& End,
	                                     const FMurimMotionModel* MotionModel);
	void UpdateMooringLineVisual(UInstancedStaticMeshComponent* LineMesh, bool bLineB,
	                             const FMurimMotionModel* MotionModel, bool bForceUpdate = false,
	                             double DistanceToCameraCm = 0.0);
	void UpdateWaterDisturbanceVisual(double PhaseSec, bool bForceUpdate = false);

	UPROPERTY(VisibleAnywhere, Category = "Murim|Berth")
	TObjectPtr<USceneComponent> BerthRoot = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Berth")
	TObjectPtr<UBoxComponent> StationaryEnvelopeCollision = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Berth")
	TObjectPtr<USceneComponent> HullPivot = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Berth")
	TObjectPtr<UStaticMeshComponent> HullMeshComponent = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Berth")
	TObjectPtr<USceneComponent> RigRoot = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Berth")
	TObjectPtr<USceneComponent> LineASocket = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Berth")
	TObjectPtr<USceneComponent> LineBSocket = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Berth")
	TObjectPtr<UInstancedStaticMeshComponent> MooringLineAMesh = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Berth")
	TObjectPtr<UInstancedStaticMeshComponent> MooringLineBMesh = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Berth")
	TObjectPtr<UStaticMeshComponent> WaterDisturbanceCollar = nullptr;

	UPROPERTY(EditAnywhere, Category = "Murim|Berth")
	FString BerthId;

	UPROPERTY(EditAnywhere, Category = "Murim|Berth")
	int32 WaterSettingIndex = 1; // ShelteredHarbor default

	UPROPERTY(EditAnywhere, Category = "Murim|Berth")
	float HalfLengthCm = 420.0f;

	UPROPERTY(EditAnywhere, Category = "Murim|Berth")
	float HalfBeamCm = 140.0f;

	UPROPERTY(EditAnywhere, Category = "Murim|Berth")
	float HullHeightCm = 240.0f;

	UPROPERTY(EditAnywhere, Category = "Murim|Berth")
	FVector ShoreAnchorAWorldCm = FVector::ZeroVector;

	UPROPERTY(EditAnywhere, Category = "Murim|Berth")
	FVector ShoreAnchorBWorldCm = FVector::ZeroVector;

	double LastHeaveCm = 0.0;
	double LastPitchDeg = 0.0;
	double LastRollDeg = 0.0;
	double AppliedHullHeaveCm = 0.0;
	double AppliedHullPitchDeg = 0.0;
	double AppliedHullRollDeg = 0.0;
	bool bHasAppliedHullPose = false;
	double LastPhaseSec = 0.0;
	bool bHasLastPhase = false;
	float LastVerticalSpeedCmPerSec = 0.0f;
	float LastWaterDisturbanceIntensity = 0.25f;
	double LastCollarHeaveCm = 0.0;
	double LastCollarPhaseSec = -1.0;
	float LastCollarIntensity = -1.0f;
	bool bHasWaterDisturbanceCache = false;
	FMooringLineVisualCache MooringLineCache[2];
	TArray<FTransform> ScratchSegmentTransforms;
};
