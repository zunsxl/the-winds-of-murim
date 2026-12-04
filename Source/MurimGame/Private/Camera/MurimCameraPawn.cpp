#include "Camera/MurimCameraPawn.h"

#include "Camera/CameraComponent.h"
#include "CollisionQueryParams.h"
#include "CollisionShape.h"
#include "Components/SceneComponent.h"
#include "Engine/HitResult.h"
#include "Engine/World.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/PackageName.h"
#include "MurimCollisionChannels.h"
#include "World/MurimWorldSubsystem.h"

namespace
{
constexpr double TraceTopZCm = 100000.0;
constexpr double TraceBottomZCm = -30000.0;
constexpr double GroundFollowTimeConstantS = 0.1;
constexpr double CameraDescendTimeConstantS = 0.2;
} // namespace

AMurimCameraPawn::AMurimCameraPawn()
{
    PrimaryActorTick.bCanEverTick = true;
    bUseControllerRotationPitch = false;
    bUseControllerRotationYaw = false;
    bUseControllerRotationRoll = false;
    SetActorEnableCollision(false);

    SceneRoot = CreateDefaultSubobject<USceneComponent>(TEXT("SceneRoot"));
    RootComponent = SceneRoot;

    CameraComponent = CreateDefaultSubobject<UCameraComponent>(TEXT("CameraComponent"));
    CameraComponent->SetupAttachment(SceneRoot);
    CameraComponent->bUsePawnControlRotation = false;
    CameraComponent->AspectRatio = 16.0f / 9.0f;
    CameraComponent->bOverrideAspectRatioAxisConstraint = true;
    CameraComponent->AspectRatioAxisConstraint = EAspectRatioAxisConstraint::AspectRatio_MaintainYFOV;

    ApplyCameraFovSettings();
}

void AMurimCameraPawn::BeginPlay()
{
    Super::BeginPlay();

    if (!bRigConfigInitialized)
    {
        if (const UWorld* World = GetWorld())
        {
            if (const UMurimWorldSubsystem* WorldSubsystem = World->GetSubsystem<UMurimWorldSubsystem>())
            {
                InitializeRigConfig(WorldSubsystem->GetCameraConfig());
            }
        }
    }

    CacheMpcWorld();
    WriteMpcFadeParameters();
    InitializeFocusZFromGround();

#if !UE_BUILD_SHIPPING
    RegisterDebugLineProvider();
#endif
}

void AMurimCameraPawn::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
#if !UE_BUILD_SHIPPING
    UnregisterDebugLineProvider();
#endif

    MpcInstance = nullptr;
    MpcWorld = nullptr;

    Super::EndPlay(EndPlayReason);
}

void AMurimCameraPawn::Tick(float DeltaTime)
{
    Super::Tick(DeltaTime);

    const double Dt = static_cast<double>(DeltaTime);
    Rig.Step(Dt, PendingInput);
    PendingInput.OrbitDeltaCounts = FVector2D::ZeroVector;
    PendingInput.WheelNotches = 0.0;
    PendingInput.bHomePressed = false;

    UpdateGroundAndFloor(Dt, false);
}

void AMurimCameraPawn::PossessedBy(AController* NewController)
{
    Super::PossessedBy(NewController);
    if (NewController)
    {
        AddTickPrerequisiteActor(NewController);
    }
}

void AMurimCameraPawn::UnPossessed()
{
    if (AController* PrevController = GetController())
    {
        RemoveTickPrerequisiteActor(PrevController);
    }
    Super::UnPossessed();
}

void AMurimCameraPawn::InitializeRigConfig(const FMurimCameraConfig& InConfig)
{
    Rig.Initialize(InConfig);
    bRigConfigInitialized = true;
    bHasCameraZ = false;
    InvalidateGroundAndFloorCaches();
    LastObservedPoseRevision = Rig.GetPoseRevision();
    ApplyCameraFovSettings();
    WriteMpcFadeParameters();
}

void AMurimCameraPawn::InitializeFocusZFromGround()
{
    bHasCameraZ = false;
    InvalidateGroundAndFloorCaches();
    LastObservedPoseRevision = Rig.GetPoseRevision();
    UpdateGroundAndFloor(0.0, true);
}

void AMurimCameraPawn::SetPose(const FVector2D& InFocus, double InYawDeg, double InArmCm, double InTiltOffsetDeg)
{
    Rig.SetPose(InFocus, InYawDeg, InArmCm, InTiltOffsetDeg);
    bHasCameraZ = false;
    InvalidateGroundAndFloorCaches();
    LastObservedPoseRevision = Rig.GetPoseRevision();
}

void AMurimCameraPawn::SetContinuousInput(const FMurimCameraRigInput& Continuous)
{
    PendingInput.KeyDir = Continuous.KeyDir;
    PendingInput.EdgeDir = Continuous.EdgeDir;
    PendingInput.TurnAxis = Continuous.TurnAxis;
    PendingInput.bFastPanHeld = Continuous.bFastPanHeld;
    PendingInput.bOrbitHeld = Continuous.bOrbitHeld;
    PendingInput.bPointerOverPanel = Continuous.bPointerOverPanel;
}

void AMurimCameraPawn::AddOrbitDeltaCounts(const FVector2D& DeltaCounts)
{
    PendingInput.OrbitDeltaCounts += DeltaCounts;
}

void AMurimCameraPawn::AddWheelNotches(double Notches)
{
    PendingInput.WheelNotches += Notches;
}

void AMurimCameraPawn::TriggerHome()
{
    PendingInput.bHomePressed = true;
}

void AMurimCameraPawn::ClearPendingInput()
{
    PendingInput = FMurimCameraRigInput();
}

void AMurimCameraPawn::ApplyCameraFovSettings()
{
    if (!CameraComponent)
    {
        return;
    }

    CameraComponent->SetFieldOfView(static_cast<float>(Rig.GetConfig().HorizontalFovDeg));
}

void AMurimCameraPawn::CacheMpcWorld()
{
    static const TCHAR* const MpcAssetPath = TEXT("/Game/World/MPC_World.MPC_World");
    static const TCHAR* const MpcPackagePath = TEXT("/Game/World/MPC_World");

    UMaterialParameterCollection* FoundMpc = FindObject<UMaterialParameterCollection>(nullptr, MpcAssetPath);
    if (!FoundMpc && FPackageName::DoesPackageExist(MpcPackagePath))
    {
        FoundMpc = LoadObject<UMaterialParameterCollection>(nullptr, MpcAssetPath);
    }

    MpcWorld = FoundMpc;
    if (MpcWorld && GetWorld())
    {
        MpcInstance = GetWorld()->GetParameterCollectionInstance(MpcWorld);
    }
    bHasPublishedSight = false;
}

void AMurimCameraPawn::InvalidateGroundAndFloorCaches()
{
    bHasGroundTraceCache = false;
    bHasFloorQueryCache = false;
    bHasPublishedSight = false;
}

void AMurimCameraPawn::WriteMpcFadeParameters()
{
    if (!MpcInstance)
    {
        return;
    }

    static const FName FadeInnerName(TEXT("FadeInner"));
    static const FName FadeOuterName(TEXT("FadeOuter"));
    static const FName FadeMinOpacityName(TEXT("FadeMinOpacity"));

    const FMurimCameraConfig& Config = Rig.GetConfig();
    MpcInstance->SetScalarParameterValue(FadeInnerName, static_cast<float>(Config.FadeInnerCm));
    MpcInstance->SetScalarParameterValue(FadeOuterName, static_cast<float>(Config.FadeOuterCm));
    MpcInstance->SetScalarParameterValue(FadeMinOpacityName, static_cast<float>(Config.FadeMinOpacity));
}

void AMurimCameraPawn::UpdateGroundAndFloor(double DeltaSeconds, bool bSnapImmediately)
{
    if (Rig.GetPoseRevision() != LastObservedPoseRevision)
    {
        InvalidateGroundAndFloorCaches();
        LastObservedPoseRevision = Rig.GetPoseRevision();
    }

    UpdateFocusGroundHeight(DeltaSeconds, bSnapImmediately);

    const FVector RigCameraPos = Rig.GetRigCameraPosition();
    const FVector2D RigCameraXY(RigCameraPos.X, RigCameraPos.Y);
    UpdateFloorQueryCache(RigCameraXY, bSnapImmediately);

    const double TargetCameraZ = FMath::Max(RigCameraPos.Z, LastFloorZ);
    LastTargetCameraZ = TargetCameraZ;
    UpdateCameraElevation(TargetCameraZ, DeltaSeconds, bSnapImmediately);

    const FVector FinalCameraPos(RigCameraPos.X, RigCameraPos.Y, CurrentCameraZ);
    ApplyCameraTransformAndSight(FinalCameraPos, Rig.GetFocusPoint());
}

void AMurimCameraPawn::UpdateFocusGroundHeight(double DeltaSeconds, bool bSnapImmediately)
{
    const FVector2D FocusXY = Rig.GetFocus();
    const bool bCanSkipGroundTrace = !bSnapImmediately && bHasGroundTraceCache && !Rig.IsHomeGliding() &&
        FVector2D::Distance(FocusXY, LastGroundTraceXY) <= 0.01 &&
        FMath::Abs(Rig.GetFocusZ() - LastHitGroundZ) <= 0.01;
    if (bCanSkipGroundTrace)
    {
        return;
    }

    double HitGroundZ = 0.0;
    if (!TraceGroundZ(FocusXY, HitGroundZ))
    {
        return;
    }

    LastGroundTraceXY = FocusXY;
    LastHitGroundZ = HitGroundZ;
    bHasGroundTraceCache = true;

    if (bSnapImmediately || DeltaSeconds <= 0.0)
    {
        Rig.SetFocusZ(HitGroundZ);
        return;
    }

    const double Alpha = 1.0 - FMath::Exp(-DeltaSeconds / GroundFollowTimeConstantS);
    Rig.SetFocusZ(FMath::Lerp(Rig.GetFocusZ(), HitGroundZ, Alpha));
}

void AMurimCameraPawn::UpdateFloorQueryCache(const FVector2D& RigCameraXY, bool bSnapImmediately)
{
    const bool bCanSkipFloorQuery = !bSnapImmediately && bHasFloorQueryCache && bHasCameraZ && !Rig.IsHomeGliding() &&
        FVector2D::Distance(RigCameraXY, LastFloorQueryCameraXY) <= 0.01 &&
        FMath::Abs(CurrentCameraZ - LastTargetCameraZ) <= 0.01 &&
        FMath::Abs(Rig.GetArmCm() - Rig.GetArmTargetCm()) <= 0.01;
    if (bCanSkipFloorQuery)
    {
        return;
    }

    LastFloorZ = QueryFloorZ(RigCameraXY, Rig.GetFocusZ());
    LastFloorQueryCameraXY = RigCameraXY;
    bHasFloorQueryCache = true;
}

void AMurimCameraPawn::UpdateCameraElevation(double TargetCameraZ, double DeltaSeconds, bool bSnapImmediately)
{
    if (bSnapImmediately || !bHasCameraZ)
    {
        CurrentCameraZ = TargetCameraZ;
        bHasCameraZ = true;
    }
    else if (TargetCameraZ >= CurrentCameraZ || DeltaSeconds <= 0.0)
    {
        CurrentCameraZ = TargetCameraZ;
    }
    else
    {
        const double DescendAlpha = 1.0 - FMath::Exp(-DeltaSeconds / CameraDescendTimeConstantS);
        CurrentCameraZ = FMath::Lerp(CurrentCameraZ, TargetCameraZ, DescendAlpha);
    }
}

bool AMurimCameraPawn::TraceGroundZ(const FVector2D& XY, double& OutGroundZ) const
{
    const UWorld* World = GetWorld();
    if (!World)
    {
        return false;
    }

    const FVector Start(XY.X, XY.Y, TraceTopZCm);
    const FVector End(XY.X, XY.Y, TraceBottomZCm);
    FHitResult Hit;
    FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimCameraGroundTrace), false, this);
    if (World->LineTraceSingleByChannel(Hit, Start, End, ECC_MurimGround, Params))
    {
        OutGroundZ = static_cast<double>(Hit.ImpactPoint.Z);
        return true;
    }
    return false;
}

double AMurimCameraPawn::QueryFloorZ(const FVector2D& CameraXY, double FallbackFocusZ) const
{
    const FMurimCameraConfig& Config = Rig.GetConfig();
    const UWorld* World = GetWorld();
    if (!World)
    {
        return FallbackFocusZ + Config.TreetopClearanceCm;
    }

    const FVector Start(CameraXY.X, CameraXY.Y, TraceTopZCm);
    const FVector End(CameraXY.X, CameraXY.Y, TraceBottomZCm);
    FHitResult Hit;
    FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimCameraFloorSweep), false, this);
    const FCollisionShape Sphere = FCollisionShape::MakeSphere(static_cast<float>(Config.FloorSweepRadiusCm));
    if (World->SweepSingleByChannel(Hit, Start, End, FQuat::Identity, ECC_MurimCameraFloor, Sphere, Params))
    {
        return static_cast<double>(Hit.Location.Z) + Config.TreetopClearanceCm - Config.FloorSweepRadiusCm;
    }
    return FallbackFocusZ + Config.TreetopClearanceCm;
}

void AMurimCameraPawn::ApplyCameraTransformAndSight(const FVector& CameraPos, const FVector& FocusPoint)
{
    const FVector LookDelta = FocusPoint - CameraPos;
    const FRotator LookRotation =
        LookDelta.IsNearlyZero() ? FRotator(-Rig.GetPitchDeg(), Rig.GetYawDeg(), 0.0) : LookDelta.Rotation();

    SetActorLocationAndRotation(CameraPos, LookRotation);
    LastSightStart = CameraPos;
    LastSightEnd = FocusPoint;
    WriteMpcCameraParameters(CameraPos, FocusPoint);
}

void AMurimCameraPawn::WriteMpcCameraParameters(const FVector& SightStart, const FVector& SightEnd)
{
    if (!MpcInstance)
    {
        return;
    }

    constexpr double SightDeltaThresholdSq = 0.01 * 0.01;
    if (bHasPublishedSight && FVector::DistSquared(SightStart, LastPublishedSightStart) <= SightDeltaThresholdSq &&
        FVector::DistSquared(SightEnd, LastPublishedSightEnd) <= SightDeltaThresholdSq)
    {
        return;
    }

    static const FName SightStartName(TEXT("SightStart"));
    static const FName SightEndName(TEXT("SightEnd"));

    MpcInstance->SetVectorParameterValue(SightStartName, FLinearColor(SightStart));
    MpcInstance->SetVectorParameterValue(SightEndName, FLinearColor(SightEnd));
    LastPublishedSightStart = SightStart;
    LastPublishedSightEnd = SightEnd;
    bHasPublishedSight = true;
}

#if !UE_BUILD_SHIPPING
void AMurimCameraPawn::SetPoseWithPitch(const FVector2D& InFocus, double InYawDeg, double InArmCm,
                                        double TargetPitchDeg)
{
    FMurimCameraRig TempRig(Rig.GetConfig());
    TempRig.SetPose(InFocus, InYawDeg, InArmCm, 0.0);
    const double AutoPitch = TempRig.GetAutoPitchDeg();
    SetPose(InFocus, InYawDeg, InArmCm, TargetPitchDeg - AutoPitch);
    ClearPendingInput();
    InitializeFocusZFromGround();
}

void AMurimCameraPawn::ApplyPoseSpec(const FMurimCameraPoseSpec& PoseSpec)
{
    if (PoseSpec.bUseTargetPitch)
    {
        SetPoseWithPitch(PoseSpec.Focus, PoseSpec.YawDeg, PoseSpec.ArmCm, PoseSpec.TargetPitchDeg);
    }
    else
    {
        SetPose(PoseSpec.Focus, PoseSpec.YawDeg, PoseSpec.ArmCm, PoseSpec.TiltOffsetDeg);
        ClearPendingInput();
        InitializeFocusZFromGround();
    }
}

FMurimCameraRigSnapshot AMurimCameraPawn::GetCameraRigSnapshot() const
{
    FMurimCameraRigSnapshot Snap;
    Snap.Focus = Rig.GetFocus();
    Snap.FocusZ = Rig.GetFocusZ();
    Snap.FocusPoint = Rig.GetFocusPoint();
    Snap.YawDeg = Rig.GetYawDeg();
    Snap.ArmCm = Rig.GetArmCm();
    Snap.ArmTargetCm = Rig.GetArmTargetCm();
    Snap.EffectiveArmCm = Rig.GetEffectiveArmCm();
    Snap.PitchDeg = Rig.GetPitchDeg();
    Snap.AutoPitchDeg = Rig.GetAutoPitchDeg();
    Snap.TiltOffsetDeg = Rig.GetTiltOffsetDeg();
    Snap.PanVelocity = Rig.GetPanVelocity();
    Snap.YawVelocity = Rig.GetYawVelocity();
    Snap.CurrentCameraZ = CurrentCameraZ;
    Snap.LastFloorZ = LastFloorZ;
    Snap.bHasGroundHit = TraceGroundZ(Snap.Focus, Snap.GroundZ);
    if (!Snap.bHasGroundHit)
    {
        Snap.GroundZ = LastHitGroundZ;
    }
    Snap.CameraLocation = GetActorLocation();
    Snap.CameraRotation = GetActorRotation();
    Snap.SightStart = LastSightStart;
    Snap.SightEnd = LastSightEnd;
    Snap.BoundsValue = Rig.GetBoundsValue();
    Snap.bHomeGliding = Rig.IsHomeGliding();
    Snap.bPanKeysLatched = Rig.ArePanKeysLatched();
    Snap.bEdgePanLatched = Rig.IsEdgePanLatched();
    Snap.bTurnKeysLatched = Rig.AreTurnKeysLatched();
    Snap.bOrbitHeld = PendingInput.bOrbitHeld;

    if (MpcInstance)
    {
        FLinearColor VecVal = FLinearColor::Black;
        if (MpcInstance->GetVectorParameterValue(FName(TEXT("SightStart")), VecVal))
        {
            Snap.MpcSightStart = FVector(VecVal.R, VecVal.G, VecVal.B);
        }
        if (MpcInstance->GetVectorParameterValue(FName(TEXT("SightEnd")), VecVal))
        {
            Snap.MpcSightEnd = FVector(VecVal.R, VecVal.G, VecVal.B);
        }
        MpcInstance->GetScalarParameterValue(FName(TEXT("FadeInner")), Snap.MpcFadeInner);
        MpcInstance->GetScalarParameterValue(FName(TEXT("FadeOuter")), Snap.MpcFadeOuter);
        MpcInstance->GetScalarParameterValue(FName(TEXT("FadeMinOpacity")), Snap.MpcFadeMinOpacity);
    }

    return Snap;
}

void AMurimCameraPawn::RegisterDebugLineProvider()
{
    UWorld* World = GetWorld();
    if (!World)
    {
        return;
    }

    if (UMurimWorldSubsystem* WorldSubsystem = World->GetSubsystem<UMurimWorldSubsystem>())
    {
        TWeakObjectPtr<AMurimCameraPawn> WeakThis(this);
        WorldSubsystem->SetDebugRigLineProvider(
            [WeakThis]() -> FString
            {
                if (const AMurimCameraPawn* Self = WeakThis.Get())
                {
                    return Self->BuildDebugLine();
                }
                return FString();
            });
    }
}

void AMurimCameraPawn::UnregisterDebugLineProvider()
{
    UWorld* World = GetWorld();
    if (!World)
    {
        return;
    }

    if (UMurimWorldSubsystem* WorldSubsystem = World->GetSubsystem<UMurimWorldSubsystem>())
    {
        WorldSubsystem->SetDebugRigLineProvider(nullptr);
    }
}

FString AMurimCameraPawn::BuildDebugLine() const
{
    const FVector2D& Focus = Rig.GetFocus();
    return FString::Printf(
        TEXT("Camera: Focus=(%.0f, %.0f, %.0f) Yaw=%.1f Arm=%.0f (Eff=%.0f) Pitch=%.1f CamZ=%.0f FloorZ=%.0f"), Focus.X,
        Focus.Y, Rig.GetFocusZ(), Rig.GetYawDeg(), Rig.GetArmCm(), Rig.GetEffectiveArmCm(), Rig.GetPitchDeg(),
        CurrentCameraZ, LastFloorZ);
}
#endif
