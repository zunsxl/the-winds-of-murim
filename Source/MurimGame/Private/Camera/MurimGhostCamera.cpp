#include "Camera/MurimGhostCamera.h"
#include "Camera/CameraComponent.h"
#include "Components/SphereComponent.h"
#include "Core/MurimCollisionChannels.h"
#include "Core/MurimConfigFileLoader.h"
#include "Engine/HitResult.h"
#include "Engine/World.h"
#include "MurimGhostCameraModel.h"
#include "World/MurimDoorActor.h"

AMurimGhostCamera::AMurimGhostCamera()
{
	PrimaryActorTick.bCanEverTick = false;

	CollisionSphere = CreateDefaultSubobject<USphereComponent>(TEXT("CollisionSphere"));
	RootComponent = CollisionSphere;
	CollisionSphere->InitSphereRadius(28.0f);
	CollisionSphere->SetCollisionProfileName(MurimCollisionProfiles::GetGhostCameraProfileName());
	CollisionSphere->SetGenerateOverlapEvents(false);
	CollisionSphere->SetHiddenInGame(true);

	CameraComponent = CreateDefaultSubobject<UCameraComponent>(TEXT("CameraComponent"));
	CameraComponent->SetupAttachment(CollisionSphere);
	CameraComponent->SetRelativeLocation(FVector::ZeroVector);
	CameraComponent->SetRelativeRotation(FRotator::ZeroRotator);
	CameraComponent->SetFieldOfView(75.0f);
	CameraComponent->bUsePawnControlRotation = false;
}

void AMurimGhostCamera::BeginPlay()
{
	Super::BeginPlay();

	UMurimConfigFileLoader::LoadGhostCameraConfig(LoadedCamConfig);
	UMurimConfigFileLoader::LoadShuangjinBoundsConfig(LoadedBoundsConfig);
	CameraModel.Configure(LoadedCamConfig, LoadedBoundsConfig);

	if (CollisionSphere)
	{
		CollisionSphere->SetSphereRadius(static_cast<float>(LoadedCamConfig.CollisionSphereRadiusCm));
	}
	if (CameraComponent)
	{
		CameraComponent->SetFieldOfView(static_cast<float>(LoadedCamConfig.FovDeg));
	}

	SetTitleDriftMode(bTitleDriftMode, TitleElapsedSec);
}

void AMurimGhostCamera::ApplyTitleDriftPose()
{
	FMurimVec3 DriftPos;
	double DriftYaw = 0.0;
	double DriftPitch = 0.0;
	CameraModel.EvaluateTitleDrift(TitleElapsedSec, DriftPos, DriftYaw, DriftPitch);
	TitleDriftPose.PositionCm = DriftPos;
	TitleDriftPose.YawDeg = DriftYaw;
	TitleDriftPose.PitchDeg = DriftPitch;
	TitleDriftPose.bInHomeTransition = false;
	SetActorLocationAndRotation(FVector(DriftPos.X, DriftPos.Y, DriftPos.Z),
	                            FRotator(DriftPitch, DriftYaw, 0.0));
}

void AMurimGhostCamera::SetTitleDriftMode(bool bEnable, double InitialElapsedSec)
{
	bTitleDriftMode = bEnable;
	TitleElapsedSec = FMath::Max(0.0, InitialElapsedSec);
	ActiveDoorTarget = FMurimDoorTargetInfo{};
	ActiveDoorActor.Reset();

	if (bTitleDriftMode)
	{
		ApplyTitleDriftPose();
	}
	else
	{
		const FMurimGhostCameraPose& Pose = CameraModel.GetPose();
		SetActorLocationAndRotation(FVector(Pose.PositionCm.X, Pose.PositionCm.Y, Pose.PositionCm.Z),
		                            FRotator(Pose.PitchDeg, Pose.YawDeg, 0.0));
	}
}

void AMurimGhostCamera::SnapToHome(double SavedBaseFlightSpeedCmPerSec)
{
	bTitleDriftMode = false;
	CameraModel.SnapToHome(SavedBaseFlightSpeedCmPerSec);
	ActiveDoorTarget = FMurimDoorTargetInfo{};
	ActiveDoorActor.Reset();
	const FMurimGhostCameraPose& Pose = CameraModel.GetPose();
	SetActorLocationAndRotation(FVector(Pose.PositionCm.X, Pose.PositionCm.Y, Pose.PositionCm.Z),
	                            FRotator(Pose.PitchDeg, Pose.YawDeg, 0.0));
	RefreshDoorInteractTarget();
}

void AMurimGhostCamera::SetActiveSessionSpeed(double SpeedCmPerSec)
{
	CameraModel.SetActiveSessionSpeed(SpeedCmPerSec);
}

void AMurimGhostCamera::ResetCameraMotion()
{
	CameraModel.ResetMotion();
}

void AMurimGhostCamera::RequestHomeTransition()
{
	if (!bTitleDriftMode)
	{
		CameraModel.RequestHomeTransition();
	}
}

void AMurimGhostCamera::StepCamera(float DeltaSeconds, const FMurimGhostCameraInput& Input)
{
	if (bTitleDriftMode)
	{
		StepTitleDrift(DeltaSeconds);
		return;
	}

	const FVector StartPosCm = GetActorLocation();
	const FMurimVec3 DesiredVec = CameraModel.Step(DeltaSeconds, Input);
	const FVector DesiredPosCm(DesiredVec.X, DesiredVec.Y, DesiredVec.Z);

	FVector ResolvedPosCm = DesiredPosCm;
	ResolveSweepAndSlide(StartPosCm, DesiredPosCm, ResolvedPosCm);

	CameraModel.CommitResolvedPosition(FMurimVec3{ResolvedPosCm.X, ResolvedPosCm.Y, ResolvedPosCm.Z});
	const FMurimGhostCameraPose& FinalPose = CameraModel.GetPose();
	SetActorLocationAndRotation(
	    FVector(FinalPose.PositionCm.X, FinalPose.PositionCm.Y, FinalPose.PositionCm.Z),
	    FRotator(FinalPose.PitchDeg, FinalPose.YawDeg, 0.0));

	if (Input.bPaused)
	{
		ActiveDoorTarget = FMurimDoorTargetInfo{};
		ActiveDoorActor.Reset();
	}
	else
	{
		RefreshDoorInteractTarget();
	}
}

void AMurimGhostCamera::StepTitleDrift(float DeltaSeconds)
{
	const double ClampedDt = FMath::Clamp(static_cast<double>(DeltaSeconds), 0.0, CameraModel.GetCameraConfig().MaxFrameDtSec);
	TitleElapsedSec += ClampedDt;
	ApplyTitleDriftPose();
}

void AMurimGhostCamera::ResolveSweepAndSlide(const FVector& StartPosCm, const FVector& DesiredPosCm,
                                             FVector& OutResolvedCm) const
{
	OutResolvedCm = DesiredPosCm;
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	const float RadiusCm = static_cast<float>(CameraModel.GetCameraConfig().CollisionSphereRadiusCm);
	const int32 MaxIterations = FMath::Clamp(CameraModel.GetCameraConfig().MaxSlideIterations, 1, 6);
	const FCollisionShape Sphere = FCollisionShape::MakeSphere(RadiusCm);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimGhostCameraSweep), false);
	Params.AddIgnoredActor(this);

	FVector CurrentPos = StartPosCm;
	FVector RemainingDelta = DesiredPosCm - StartPosCm;

	for (int32 Iter = 0; Iter < MaxIterations; ++Iter)
	{
		if (RemainingDelta.SizeSquared() <= 1e-6)
		{
			break;
		}

		FHitResult Hit;
		if (!World->SweepSingleByChannel(Hit, CurrentPos, CurrentPos + RemainingDelta, FQuat::Identity,
		                                 ECC_MurimGhostCamera, Sphere, Params))
		{
			CurrentPos += RemainingDelta;
			break;
		}

		if (Hit.bStartPenetrating && Hit.PenetrationDepth > 0.0f)
		{
			CurrentPos += Hit.Normal * (Hit.PenetrationDepth + 0.1f);
			RemainingDelta = FVector::VectorPlaneProject(RemainingDelta, Hit.Normal);
			continue;
		}

		const float SafeTime = FMath::Max(0.0f, Hit.Time - 0.005f);
		CurrentPos += RemainingDelta * SafeTime;
		const FVector Leftover = RemainingDelta * (1.0f - SafeTime);
		RemainingDelta = FVector::VectorPlaneProject(Leftover, Hit.Normal);
	}

	OutResolvedCm = CurrentPos;
}

void AMurimGhostCamera::RefreshDoorInteractTarget()
{
	ActiveDoorTarget = FMurimDoorTargetInfo{};
	ActiveDoorActor.Reset();

	UWorld* World = GetWorld();
	if (!World || bTitleDriftMode)
	{
		return;
	}

	const FMurimGhostCameraPose& Pose = CameraModel.GetPose();
	const FVector EyeStart(Pose.PositionCm.X, Pose.PositionCm.Y, Pose.PositionCm.Z);
	const FVector LookDir = FRotator(Pose.PitchDeg, Pose.YawDeg, 0.0).Vector();
	const double ReachCm = CameraModel.GetCameraConfig().DoorInteractReachCm;
	const FVector TraceEnd = EyeStart + LookDir * ReachCm;

	FCollisionQueryParams InteractParams(SCENE_QUERY_STAT(MurimDoorInteractTrace), false);
	InteractParams.AddIgnoredActor(this);

	FHitResult DoorHit;
	if (!World->LineTraceSingleByChannel(DoorHit, EyeStart, TraceEnd, ECC_MurimInteractable, InteractParams))
	{
		return;
	}

	AMurimDoorActor* HitDoor = Cast<AMurimDoorActor>(DoorHit.GetActor());
	if (!HitDoor)
	{
		return;
	}

	// Step 2: Wall-occlusion check along ECC_Visibility to ensure walls conceal prompts on the far side (AC-007).
	FCollisionQueryParams VisParams(SCENE_QUERY_STAT(MurimDoorOcclusionTrace), false);
	VisParams.AddIgnoredActor(this);

	FHitResult VisHit;
	const FVector VisEnd = DoorHit.ImpactPoint + LookDir * 2.0;
	if (World->LineTraceSingleByChannel(VisHit, EyeStart, VisEnd, ECC_Visibility, VisParams))
	{
		if (VisHit.GetActor() != HitDoor && VisHit.Distance + 5.0 < DoorHit.Distance)
		{
			return;
		}
	}

	ActiveDoorActor = HitDoor;
	ActiveDoorTarget.bHasTarget = true;
	ActiveDoorTarget.DoorId = HitDoor->GetDoorId();
	ActiveDoorTarget.TargetState = HitDoor->GetDoorModel().GetTargetState();
	ActiveDoorTarget.bIsAnimating = HitDoor->GetDoorModel().IsMoving();
	ActiveDoorTarget.PromptVerb = HitDoor->GetPromptVerb();
}

bool AMurimGhostCamera::NudgeClearOfClosingDoor(const FVector& PreferredNormalCm, const FVector& LateralTangentCm,
                                                double DistanceCm)
{
	if (bTitleDriftMode || DistanceCm <= 0.0)
	{
		return false;
	}

	const FVector StartPos = GetActorLocation();
	const FVector NormDir = PreferredNormalCm.GetSafeNormal() * DistanceCm;
	const FVector LatDir = LateralTangentCm.GetSafeNormal() * DistanceCm;
	const FVector Candidates[4] = {NormDir, -NormDir, LatDir, -LatDir};

	UWorld* World = GetWorld();
	const float RadiusCm = static_cast<float>(CameraModel.GetCameraConfig().CollisionSphereRadiusCm);
	const FCollisionShape Sphere = FCollisionShape::MakeSphere(RadiusCm);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimDoorNudgeSweep), false);
	Params.AddIgnoredActor(this);

	for (const FVector& Delta : Candidates)
	{
		if (Delta.IsNearlyZero())
		{
			continue;
		}
		FHitResult Hit;
		if (!World || !World->SweepSingleByChannel(Hit, StartPos, StartPos + Delta, FQuat::Identity,
		                                           ECC_MurimGhostCamera, Sphere, Params))
		{
			const FVector Nudged = StartPos + Delta;
			CameraModel.CommitResolvedPosition(FMurimVec3{Nudged.X, Nudged.Y, Nudged.Z});
			const FMurimGhostCameraPose& FinalPose = CameraModel.GetPose();
			SetActorLocation(FVector(FinalPose.PositionCm.X, FinalPose.PositionCm.Y, FinalPose.PositionCm.Z));
			return true;
		}
	}
	return false;
}

#if !UE_BUILD_SHIPPING
void AMurimGhostCamera::SetCameraPoseForPlaytest(double XCm, double YCm, double ZCm, double YawDeg, double PitchDeg)
{
	bTitleDriftMode = false;
	CameraModel.SetPoseForTest(FMurimVec3{XCm, YCm, ZCm}, YawDeg, PitchDeg);
	const FMurimGhostCameraPose& FinalPose = CameraModel.GetPose();
	SetActorLocationAndRotation(
	    FVector(FinalPose.PositionCm.X, FinalPose.PositionCm.Y, FinalPose.PositionCm.Z),
	    FRotator(FinalPose.PitchDeg, FinalPose.YawDeg, 0.0));
	RefreshDoorInteractTarget();
}
#endif
