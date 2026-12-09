#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MurimCameraModel.h"
#include "MurimCameraRig.generated.h"

class UCameraComponent;
class USceneComponent;
class USpringArmComponent;

/**
 * Runtime Manor Lords-style angled top-down camera actor driven by FMurimCameraModel.
 * Handles ECC_MurimTerrain ground following, 4-point eye safety probe, and Title orbit mode.
 */
UCLASS()
class MURIMGAME_API AMurimCameraRig : public AActor
{
	GENERATED_BODY()

public:
	AMurimCameraRig();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	void SetTitleOrbitMode(bool bEnable, double InitialElapsedSec = 0.0);
	bool IsTitleOrbitMode() const { return bTitleOrbitMode; }

	void SnapToHome();
	void RequestHomeTransition();
	void RequestNorthReset();

	void StepCamera(float DeltaSeconds, const FMurimCameraInput& Input);

	bool RaycastGroundPlane(const FVector& RayOrigin, const FVector& RayDir, FVector& OutHitPoint) const;
	bool TraceTerrainZ(double XCm, double YCm, double& OutZCm) const;

	const FMurimCameraModel& GetCameraModel() const { return CameraModel; }
	const FMurimCameraPose& GetPose() const { return bTitleOrbitMode ? TitleOrbitPose : CameraModel.GetPose(); }
	double GetLastMeasuredEyeClearanceCm() const { return LastMeasuredEyeClearanceCm; }
	FVector GetEyeWorldLocation() const;

#if !UE_BUILD_SHIPPING
	void SetCameraPoseForPlaytest(
		double FocusXCm,
		double FocusYCm,
		double YawDeg,
		double ArmLengthCm,
		double PitchOffsetDeg);
#endif

private:
	void StepTitleOrbit(float DeltaSeconds);
	void ApplyPoseAndSafetyProbe(const FMurimCameraPose& Pose);
	double EvaluateFourPointSafetyProbe(const FVector& ExpectedEye, double& OutMaxTerrainZ) const;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Camera")
	TObjectPtr<USceneComponent> FocusRoot = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Camera")
	TObjectPtr<USpringArmComponent> SpringArm = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Camera")
	TObjectPtr<UCameraComponent> CameraComponent = nullptr;

	FMurimCameraConfig CameraConfig;
	FMurimValleyBoundsConfig BoundsConfig;
	FMurimCameraModel CameraModel;
	FMurimCameraPose TitleOrbitPose;

	bool bTitleOrbitMode = true;
	double TitleElapsedSec = 0.0;
	double LastMeasuredEyeClearanceCm = 0.0;
};
