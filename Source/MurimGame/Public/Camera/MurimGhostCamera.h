#pragma once

#include "Core/MurimGameTypes.h"
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MurimGhostCameraModel.h"
#include "MurimGhostCamera.generated.h"

class AMurimDoorActor;
class UCameraComponent;
class USphereComponent;

/**
 * Runtime bounded 6-DOF ghost inspection camera driven by FMurimGhostCameraModel (v0.2.1 §2.3, F-03).
 * Uses 28 cm sphere sweep-and-slide collision (<= 900 cm chunks, <= 3 slides, post-resolve penetration
 * and bounds recheck), baked air-link Home return routing with line-of-sight pruning and arclength
 * interpolation, two-step wall-occluded ECC_MurimInteractable trace for working doors, and
 * deterministic Title drift mode.
 */
UCLASS()
class MURIMGAME_API AMurimGhostCamera : public AActor
{
	GENERATED_BODY()

public:
	AMurimGhostCamera();

	virtual void BeginPlay() override;

	void SetTitleDriftMode(bool bEnable, double InitialElapsedSec = 0.0);
	bool IsTitleDriftMode() const { return bTitleDriftMode; }

	void SnapToHome(double SavedBaseFlightSpeedCmPerSec = 600.0);
	void SetActiveSessionSpeed(double SpeedCmPerSec);
	void ResetCameraMotion();
	void RequestHomeTransition();
	void StepCamera(float DeltaSeconds, const FMurimGhostCameraInput& Input);

	/** Gently nudges the camera clear of a closing door leaf with lateral wall fallback (EC-6, AC-008). */
	bool NudgeClearOfClosingDoor(const FVector& PreferredNormalCm, const FVector& LateralTangentCm,
	                             double DistanceCm);

	const FMurimGhostCameraModel& GetCameraModel() const { return CameraModel; }
	const FMurimGhostCameraConfig& GetCameraConfig() const { return CameraModel.GetCameraConfig(); }
	const FMurimShuangjinBoundsConfig& GetBoundsConfig() const { return CameraModel.GetBoundsConfig(); }
	const FMurimGhostCameraPose& GetPose() const { return bTitleDriftMode ? TitleDriftPose : CameraModel.GetPose(); }
	const FMurimDoorTargetInfo& GetDoorTargetInfo() const { return ActiveDoorTarget; }
	AMurimDoorActor* GetTargetDoorActor() const { return ActiveDoorActor.Get(); }
	const TArray<FVector>& GetPlannedHomePathCm() const { return HomePathPointsCm; }

#if !UE_BUILD_SHIPPING
	void SetCameraPoseForPlaytest(double XCm, double YCm, double ZCm, double YawDeg, double PitchDeg);
	void SetAirLinksForTest(const TArray<FMurimAirLinkSpec>& InLinks);
	bool StepPlaytestRouteTowards(const FVector& TargetPosCm, double SpeedCmPerSec, double DeltaSeconds,
	                              bool& OutHadBlockingHit, bool bKeepFacing = false);
#endif

private:
	void ApplyTitleDriftPose();
	void StepTitleDrift(float DeltaSeconds);
	void LoadBakedAirLinks();
	bool IsSegmentClear(const FVector& StartCm, const FVector& EndCm) const;
	bool IsPointValidAndUnblocked(const FVector& PointCm) const;
	FVector ClampPointToBounds(const FVector& PointCm) const;
	void ResolveSweepChunk(const FVector& StartPosCm, const FVector& DesiredPosCm, FVector& OutResolvedCm) const;
	void ResolveSweepAndSlide(const FVector& StartPosCm, const FVector& DesiredPosCm, FVector& OutResolvedCm) const;
	void PlanHomeRoute(const FVector& StartPosCm, const FVector& HomePosCm);
	bool BuildAirLinkChain(const FVector& StartPosCm, const FVector& HomePosCm, TArray<FVector>& OutChain) const;
	void PrunePathByLineOfSight(const TArray<FVector>& InChain, TArray<FVector>& OutPruned) const;
	FVector SampleHomePathAtArcLength(double ArcDistCm) const;
	void StepHomeRoute(float DeltaSeconds, const FMurimGhostCameraInput& Input);
	void RefreshDoorInteractTarget();

	UPROPERTY(VisibleAnywhere, Category = "Murim|Camera")
	TObjectPtr<USphereComponent> CollisionSphere = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Camera")
	TObjectPtr<UCameraComponent> CameraComponent = nullptr;

	FMurimGhostCameraConfig LoadedCamConfig;
	FMurimShuangjinBoundsConfig LoadedBoundsConfig;
	FMurimGhostCameraModel CameraModel;
	FMurimGhostCameraPose TitleDriftPose;
	FMurimDoorTargetInfo ActiveDoorTarget;
	TWeakObjectPtr<AMurimDoorActor> ActiveDoorActor;

	TArray<FMurimAirLinkSpec> BakedAirLinks;
	bool bAirLinksLoaded = false;
	TArray<FVector> HomePathPointsCm;
	TArray<double> HomePathCumDistCm;
	double HomeTotalLengthCm = 0.0;
	double HomeElapsedSec = 0.0;
	double HomeLastArcDistCm = 0.0;
	double HomeStartYawDeg = 0.0;
	double HomeStartPitchDeg = 0.0;
	bool bHomeRouteActive = false;

	FVector LastSafePosCm = FVector(-17200.0, -1800.0, 390.0);
	bool bTitleDriftMode = true;
	double TitleElapsedSec = 0.0;
};
