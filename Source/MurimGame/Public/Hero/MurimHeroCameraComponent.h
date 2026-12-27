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
	bool IsTooNear(const FVector& LensCm, bool bClutterToo);
	double LeaveRoomForLens(const FVector& StartCm, const FVector& EndCm, double ClearCm);
	int32 LastBackSteps = 0;

	void LeaveClutterAtRest(double DeltaSeconds);
	double FindRoomAlongView(const FVector& PlaceCm, const FVector& FollowCm);

#if !UE_BUILD_SHIPPING
	/** What the last look of a frame decided, kept until that frame has been drawn. */
	struct FLensCheck
	{
		FVector FeetCm = FVector::ZeroVector;
		FVector FollowCm = FVector::ZeroVector;
		FVector LensCm = FVector::ZeroVector;
		double WholeCm = 0.0; // Follow point to the wanted lens
		double SweptCm = 0.0; // Clear by the sweep
		double RoomCm = 0.0;  // and with room for the picture
		double ReachCm = 0.0; // In use
		int32 BackSteps = 0;
		int32 SweepHits = 0;
		TWeakObjectPtr<const UPrimitiveComponent> Stopper; // The nearest hit that stops the lens
		FVector StopperNormal = FVector::ZeroVector;
		bool bStartedInside = false;
		uint64 Frame = 0;
	};

	void ReportDrawnLens();
	void WriteLensStretch();
	FString DescribeTouch(const FVector& DrawnCm, const UPrimitiveComponent& Touched, double& OutGapCm) const;
	void NoteStopper();

	FLensCheck LensCheck;
	FString LensStretch; // The worst frame of the stretch that is under way
	double LensStretchGapCm = 0.0;
	double LensStretchSec = 0.0;
	double LastFrameSec = 0.0;
	int32 LensStretchFrames = 0;
#endif

	void RefreshFadeTargets(const AMurimHeroCharacter& Hero);
	void ApplyHeroOpacity(double Opacity);
	void SetBodyDrawn(bool bDraw);

	FMurimHeroCameraModel Model;
	double PendingXCounts = 0.0;
	double PendingYCounts = 0.0;
	bool bPendingSwap = false;
	TOptional<FVector> LastFeetCm; // Where the last frame left the hero
	FVector LastPlaceCm = FVector::ZeroVector;
	TOptional<FVector> SearchedAtCm; // This rest has been looked at from here
	double RestNudgeCm = 0.0;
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
