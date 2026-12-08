#include "Camera/MurimCameraRig.h"
#include "Camera/CameraComponent.h"
#include "CollisionQueryParams.h"
#include "Core/MurimCollisionChannels.h"
#include "Core/MurimConfigFileLoader.h"
#include "Engine/World.h"
#include "GameFramework/SpringArmComponent.h"

AMurimCameraRig::AMurimCameraRig()
{
	PrimaryActorTick.bCanEverTick = true;

	FocusRoot = CreateDefaultSubobject<USceneComponent>(TEXT("FocusRoot"));
	SetRootComponent(FocusRoot);

	SpringArm = CreateDefaultSubobject<USpringArmComponent>(TEXT("SpringArm"));
	SpringArm->SetupAttachment(FocusRoot);
	SpringArm->bDoCollisionTest = false;
	SpringArm->bInheritPitch = false;
	SpringArm->bInheritYaw = false;
	SpringArm->bInheritRoll = false;
	SpringArm->bUsePawnControlRotation = false;
	SpringArm->bEnableCameraLag = false;
	SpringArm->bEnableCameraRotationLag = false;

	CameraComponent = CreateDefaultSubobject<UCameraComponent>(TEXT("CameraComponent"));
	CameraComponent->SetupAttachment(SpringArm, USpringArmComponent::SocketName);
	CameraComponent->bUsePawnControlRotation = false;
	CameraComponent->SetActive(true);

	TitleOrbitPose = CameraModel.EvaluateTitleOrbit(0.0, 0.0);
}

void AMurimCameraRig::BeginPlay()
{
	Super::BeginPlay();

	if (CameraComponent)
	{
		CameraComponent->bUsePawnControlRotation = false;
		CameraComponent->SetActive(true);
	}

	UMurimConfigFileLoader::LoadCameraConfig(CameraConfig);
	UMurimConfigFileLoader::LoadValleyBoundsConfig(BoundsConfig);
	CameraModel.Configure(CameraConfig, BoundsConfig);

	if (bTitleOrbitMode)
	{
		StepTitleOrbit(0.0f);
	}
	else
	{
		SnapToHome();
	}
}

void AMurimCameraRig::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (bTitleOrbitMode)
	{
		StepTitleOrbit(DeltaSeconds);
	}
}

void AMurimCameraRig::SetTitleOrbitMode(bool bEnable, double InitialElapsedSec)
{
	bTitleOrbitMode = bEnable;
	TitleElapsedSec = FMath::Max(0.0, InitialElapsedSec);
	if (bTitleOrbitMode)
	{
		StepTitleOrbit(0.0f);
	}
}

void AMurimCameraRig::SnapToHome()
{
	bTitleOrbitMode = false;
	double TerrainZ = 0.0;
	TraceTerrainZ(CameraConfig.HomeFocusXCm, CameraConfig.HomeFocusYCm, TerrainZ);
	CameraModel.SnapToHome(TerrainZ);
	ApplyPoseAndSafetyProbe(CameraModel.GetPose());
}

void AMurimCameraRig::RequestHomeTransition()
{
	if (!bTitleOrbitMode)
	{
		CameraModel.RequestHomeTransition();
	}
}

void AMurimCameraRig::RequestNorthReset()
{
	if (!bTitleOrbitMode)
	{
		CameraModel.RequestNorthReset();
	}
}

void AMurimCameraRig::StepCamera(float DeltaSeconds, const FMurimCameraInput& Input)
{
	if (bTitleOrbitMode)
	{
		StepTitleOrbit(DeltaSeconds);
		return;
	}

	FMurimCameraInput EffectiveInput = Input;
	const FMurimCameraPose& CurrentPose = CameraModel.GetPose();
	double TerrainZ = CurrentPose.FocusZCm;
	if (TraceTerrainZ(CurrentPose.FocusXCm, CurrentPose.FocusYCm, TerrainZ))
	{
		EffectiveInput.bHasTerrainHit = true;
		EffectiveInput.TargetTerrainZCm = TerrainZ;
	}

	CameraModel.Step(static_cast<double>(DeltaSeconds), EffectiveInput);
	ApplyPoseAndSafetyProbe(CameraModel.GetPose());
}

void AMurimCameraRig::StepTitleOrbit(float DeltaSeconds)
{
	const double ClampedDt = FMath::Clamp(static_cast<double>(DeltaSeconds), 0.0, CameraConfig.MaxFrameDtSec);
	TitleElapsedSec += ClampedDt;

	const FMurimCameraPose Preview = CameraModel.EvaluateTitleOrbit(TitleElapsedSec, 0.0);
	double TerrainZ = 0.0;
	TraceTerrainZ(Preview.FocusXCm, Preview.FocusYCm, TerrainZ);
	TitleOrbitPose = CameraModel.EvaluateTitleOrbit(TitleElapsedSec, TerrainZ);
	ApplyPoseAndSafetyProbe(TitleOrbitPose);
}

void AMurimCameraRig::ApplyPoseAndSafetyProbe(const FMurimCameraPose& Pose)
{
	const FVector FocusLoc(Pose.FocusXCm, Pose.FocusYCm, Pose.FocusZCm);
	SetActorLocation(FocusLoc);

	const FRotator ArmRot(Pose.EffectivePitchDeg, Pose.YawDeg, 0.0);
	SpringArm->SetRelativeRotation(ArmRot);
	SpringArm->TargetArmLength = static_cast<float>(Pose.ArmLengthCm);
	SpringArm->TargetOffset = FVector::ZeroVector;

	const FVector ExpectedEye = FocusLoc - ArmRot.Vector() * Pose.ArmLengthCm;
	double MaxTerrainZ = -100000.0;
	const double LiftZ = EvaluateFourPointSafetyProbe(ExpectedEye, MaxTerrainZ);

	SpringArm->TargetOffset = FVector(0.0, 0.0, LiftZ);
	const FVector SafeEye(ExpectedEye.X, ExpectedEye.Y, ExpectedEye.Z + LiftZ);
	// Keep CameraComponent zero-offset from SpringEndpoint so SpringArm::UpdateDesiredArmLocation matches SafeEye/ArmRot.
	CameraComponent->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator::ZeroRotator);
	if (SpringArm->IsRegistered())
	{
		SpringArm->TickComponent(0.0f, LEVELTICK_All, nullptr);
	}
	else
	{
		CameraComponent->SetWorldLocationAndRotation(SafeEye, ArmRot);
	}

	LastMeasuredEyeClearanceCm = (MaxTerrainZ > -99999.0)
		? (SafeEye.Z - MaxTerrainZ)
		: CameraConfig.MinEyeClearanceCm;
}

double AMurimCameraRig::EvaluateFourPointSafetyProbe(const FVector& ExpectedEye, double& OutMaxTerrainZ) const
{
	const double Offset = CameraConfig.EyeSafetyProbeOffsetCm;
	const double ProbeOffsets[4][2] = {
		{Offset, 0.0},
		{-Offset, 0.0},
		{0.0, Offset},
		{0.0, -Offset}
	};

	bool bAnyHit = false;
	double MaxHitZ = -100000.0;
	for (int32 Idx = 0; Idx < 4; ++Idx)
	{
		double HitZ = 0.0;
		if (TraceTerrainZ(ExpectedEye.X + ProbeOffsets[Idx][0], ExpectedEye.Y + ProbeOffsets[Idx][1], HitZ))
		{
			bAnyHit = true;
			MaxHitZ = FMath::Max(MaxHitZ, HitZ);
		}
	}

	OutMaxTerrainZ = bAnyHit ? MaxHitZ : -100000.0;
	if (!bAnyHit)
	{
		return 0.0;
	}
	const double RequiredZ = MaxHitZ + CameraConfig.MinEyeClearanceCm;
	return FMath::Max(0.0, RequiredZ - ExpectedEye.Z);
}

bool AMurimCameraRig::TraceTerrainZ(double XCm, double YCm, double& OutZCm) const
{
	const UWorld* World = GetWorld();
	if (!World)
	{
		return false;
	}

	FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimCameraTerrainTrace), false, this);
	FHitResult Hit;
	const FVector Start(XCm, YCm, 100000.0);
	const FVector End(XCm, YCm, -100000.0);
	if (World->LineTraceSingleByChannel(Hit, Start, End, ECC_MurimTerrain, Params))
	{
		OutZCm = static_cast<double>(Hit.ImpactPoint.Z);
		return true;
	}
	return false;
}

bool AMurimCameraRig::RaycastGroundPlane(
	const FVector& RayOrigin,
	const FVector& RayDir,
	FVector& OutHitPoint) const
{
	if (FMath::Abs(RayDir.Z) <= 1e-6)
	{
		return false;
	}
	const double PlaneZ = GetPose().FocusZCm;
	const double T = (PlaneZ - static_cast<double>(RayOrigin.Z)) / static_cast<double>(RayDir.Z);
	if (T <= 0.0)
	{
		return false;
	}
	OutHitPoint = RayOrigin + RayDir * static_cast<float>(T);
	return true;
}

FVector AMurimCameraRig::GetEyeWorldLocation() const
{
	return CameraComponent ? CameraComponent->GetComponentLocation() : GetActorLocation();
}

#if !UE_BUILD_SHIPPING
void AMurimCameraRig::SetCameraPoseForPlaytest(
	double FocusXCm,
	double FocusYCm,
	double YawDeg,
	double ArmLengthCm,
	double PitchOffsetDeg)
{
	bTitleOrbitMode = false;
	const double ClampedX = FMath::Clamp(FocusXCm, BoundsConfig.PlayableMinXCm, BoundsConfig.PlayableMaxXCm);
	const double ClampedY = FMath::Clamp(FocusYCm, BoundsConfig.PlayableMinYCm, BoundsConfig.PlayableMaxYCm);
	const double ClampedArm = FMath::Clamp(ArmLengthCm, CameraConfig.MinZoomCm, CameraConfig.MaxZoomCm);

	for (int32 Iter = 0; Iter < 80; ++Iter)
	{
		const FMurimCameraPose& Cur = CameraModel.GetPose();
		const double Dx = ClampedX - Cur.FocusXCm;
		const double Dy = ClampedY - Cur.FocusYCm;
		const double DArm = ClampedArm - Cur.TargetArmLengthCm;
		double DYaw = FMath::Fmod(YawDeg - Cur.YawDeg + 540.0, 360.0) - 180.0;
		const double DPitch = PitchOffsetDeg - Cur.PitchOffsetDeg;

		if (FMath::Abs(Dx) < 1.0 && FMath::Abs(Dy) < 1.0 && FMath::Abs(DArm) < 1.0
			&& FMath::Abs(DYaw) < 0.05 && FMath::Abs(DPitch) < 0.05 && FMath::Abs(Cur.ArmLengthCm - ClampedArm) < 1.0)
		{
			break;
		}

		FMurimCameraInput StepIn;
		StepIn.RmbGroundHitDeltaXCm = -Dx;
		StepIn.RmbGroundHitDeltaYCm = -Dy;
		StepIn.MmbDeltaXPx = DYaw / FMath::Max(0.01, CameraConfig.MmbYawDegPerPx);
		StepIn.MmbDeltaYPx = -DPitch / FMath::Max(0.01, CameraConfig.MmbPitchDegPerPx);
		const double StepPerNotch = CameraConfig.WheelZoomFactor * Cur.TargetArmLengthCm + CameraConfig.WheelZoomBaseStepCm;
		if (FMath::Abs(DArm) > 1.0 && StepPerNotch > 1.0)
		{
			StepIn.WheelDeltaNotches = -DArm / StepPerNotch;
		}
		StepCamera(0.10f, StepIn);
	}
}
#endif
