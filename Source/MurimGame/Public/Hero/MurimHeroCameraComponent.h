#pragma once

#include "Camera/CameraComponent.h"
#include "CoreMinimal.h"
#include "Engine/HitResult.h"
#include "Engine/OverlapResult.h"
#include "MurimHeroCameraModel.h"
#include "MurimHeroCameraComponent.generated.h"

class AMurimHeroCharacter;
class UMaterialInstanceDynamic;
class UMeshComponent;
class USkeletalMesh;

/** Shoulder camera of the hero. Measures the room, sweeps the lens and fades what hides the hero (v0.3.0). */
UCLASS()
class MURIMGAME_API UMurimHeroCameraComponent : public UCameraComponent
{
	GENERATED_BODY()

public:
	UMurimHeroCameraComponent();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void GetCameraView(float DeltaTime, FMinimalViewInfo& DesiredView) override;

	void Configure(const FMurimHeroCameraConfig& InConfig);
	/** The player's saved settings arrive here by themselves in play. A script or test may set its own. */
	void SetOptions(const FMurimHeroCameraOptions& InOptions);
	void SnapBehindHero(double YawDeg);

	/** Look input for the coming frame, in raw mouse counts with screen down positive. Adds up until used. */
	void AddLookCounts(double XCounts, double YCounts);
	/** Moves the lens to the other shoulder and saves the choice. */
	void RequestShoulderSwap();
	/** Called by the hero once the body has moved, every frame that is not paused. */
	void StepCamera(double DeltaSeconds);

	/** Yaw that movement input is relative to, with this frame's pending look input included. */
	double GetInputYawDeg() const;
	const FMurimHeroCameraPose& GetPose() const { return Model.GetPose(); }

private:
	AMurimHeroCharacter* GetHero() const;
	void ApplySavedOptions();

	void LookOnce(double DeltaSeconds, FMurimHeroCameraInput& Input);
	FMurimHeroCameraSpace MeasureSpace(const FMurimHeroCameraInput& Input);
	bool IsInsideBuilding(const FVector& PointCm);
	double MeasureSideRoom(const FVector& ChestCm, const FVector& Back, const FVector& Side);
	double MeasureStairDescent(const FVector& FeetCm, const FVector& Forward, const FMurimHeroMotion& Motion);
	double GroundHeightAt(const FVector& PointCm, double FeetZCm, double TopCm);
	/** How far the probe's centre can go from Start toward End before a wall, floor, roof or door stops it. */
	double SweepClear(const FVector& StartCm, const FVector& EndCm);
	double StopBeforeClutter(double LensCm, double ClearCm) const;
	double LeaveRoomForLens(const FVector& StartCm, const FVector& EndCm, double ClearCm);

	void RefreshFadeTargets(const AMurimHeroCharacter& Hero);
	void ApplyHeroOpacity(double Opacity);
	void SetBodyDrawn(bool bDraw);

	FMurimHeroCameraModel Model;
	double PendingXCounts = 0.0;
	double PendingYCounts = 0.0;
	bool bPendingSwap = false;
	TOptional<FVector> LastFeetCm; // Where the last frame left the hero
	FDelegateHandle SettingsChangedHandle;

	// Kept between frames so that a query does not allocate
	TArray<FHitResult> Hits;
	TArray<FOverlapResult> Overlaps;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> FadeMaterials;

	TArray<TWeakObjectPtr<UMeshComponent>> FadeMeshes;
	TWeakObjectPtr<USkeletalMesh> FadeSource;
	double ShownOpacity = 1.0;
	bool bBodyDrawn = true;
};
