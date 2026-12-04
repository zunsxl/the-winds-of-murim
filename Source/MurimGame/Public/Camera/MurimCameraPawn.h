#pragma once

#include "Camera/MurimCameraRig.h"
#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "MurimCameraPawn.generated.h"

class AController;
class UCameraComponent;
class UMaterialParameterCollection;
class UMaterialParameterCollectionInstance;
class USceneComponent;

#if !UE_BUILD_SHIPPING
/** Deterministic camera pose specification for automated playtests (§3.4.3). */
struct MURIMGAME_API FMurimCameraPoseSpec
{
    FVector2D Focus = FVector2D(-22000.0, 0.0);
    double YawDeg = 0.0;
    double ArmCm = 30000.0;
    double TiltOffsetDeg = 0.0;
    bool bUseTargetPitch = false;
    double TargetPitchDeg = 56.4;
};

/** Read-only snapshot of camera rig, floor/ground traces, and sight-fade MPC state (§3.4.3). */
struct MURIMGAME_API FMurimCameraRigSnapshot
{
    FVector2D Focus = FVector2D::ZeroVector;
    double FocusZ = 0.0;
    FVector FocusPoint = FVector::ZeroVector;
    double YawDeg = 0.0;
    double ArmCm = 0.0;
    double ArmTargetCm = 0.0;
    double EffectiveArmCm = 0.0;
    double PitchDeg = 0.0;
    double AutoPitchDeg = 0.0;
    double TiltOffsetDeg = 0.0;
    FVector2D PanVelocity = FVector2D::ZeroVector;
    double YawVelocity = 0.0;
    double CurrentCameraZ = 0.0;
    double LastFloorZ = 0.0;
    double GroundZ = 0.0;
    bool bHasGroundHit = false;
    FVector CameraLocation = FVector::ZeroVector;
    FRotator CameraRotation = FRotator::ZeroRotator;
    FVector SightStart = FVector::ZeroVector;
    FVector SightEnd = FVector::ZeroVector;
    double BoundsValue = 0.0;
    bool bHomeGliding = false;
    bool bPanKeysLatched = false;
    bool bEdgePanLatched = false;
    bool bTurnKeysLatched = false;
    bool bOrbitHeld = false;
    FVector MpcSightStart = FVector::ZeroVector;
    FVector MpcSightEnd = FVector::ZeroVector;
    float MpcFadeInner = 0.0f;
    float MpcFadeOuter = 0.0f;
    float MpcFadeMinOpacity = 0.0f;
};
#endif

/**
 * Orbit camera pawn owning FMurimCameraRig, executing ground and floor traces (§3.5.5),
 * and publishing SightStart/SightEnd and tree-fade tunables to MPC_World (§2.8, §3.5.6).
 */
UCLASS()
class MURIMGAME_API AMurimCameraPawn : public APawn
{
    GENERATED_BODY()

public:
    AMurimCameraPawn();

    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void Tick(float DeltaTime) override;
    virtual void PossessedBy(AController* NewController) override;
    virtual void UnPossessed() override;

    /** Initializes rig configuration explicitly (called in BeginPlay from UMurimWorldSubsystem if not set). */
    void InitializeRigConfig(const FMurimCameraConfig& InConfig);

    /** Synchronously snaps FocusZ and camera Z to the ground/floor under the current rig pose (§3.9.1). */
    void InitializeFocusZFromGround();

    /** Sets the rig pose directly and invalidates cached ground/floor traces (§3.3.3). */
    void SetPose(const FVector2D& InFocus, double InYawDeg, double InArmCm, double InTiltOffsetDeg);

    /** Copies continuous pan/turn/hold flags from controller input without overwriting frame-accumulated deltas. */
    void SetContinuousInput(const FMurimCameraRigInput& Continuous);
    void AddOrbitDeltaCounts(const FVector2D& DeltaCounts);
    void AddWheelNotches(double Notches);
    void TriggerHome();
    void ClearPendingInput();

    FMurimCameraRig& GetRig()
    {
        return Rig;
    }
    const FMurimCameraRig& GetRig() const
    {
        return Rig;
    }
    UCameraComponent* GetCameraComponent() const
    {
        return CameraComponent;
    }
    double GetLastFloorZ() const
    {
        return LastFloorZ;
    }
    double GetCurrentCameraZ() const
    {
        return CurrentCameraZ;
    }
    FVector GetSightStart() const
    {
        return LastSightStart;
    }
    FVector GetSightEnd() const
    {
        return LastSightEnd;
    }

#if !UE_BUILD_SHIPPING
    /** Applies a pose with an explicit target pitch (computing TiltOffsetDeg from AutoPitch) and snaps Z. */
    void SetPoseWithPitch(const FVector2D& InFocus, double InYawDeg, double InArmCm, double TargetPitchDeg);
    void ApplyPoseSpec(const FMurimCameraPoseSpec& PoseSpec);
    FMurimCameraRigSnapshot GetCameraRigSnapshot() const;
#endif

private:
    void ApplyCameraFovSettings();
    void CacheMpcWorld();
    void InvalidateGroundAndFloorCaches();
    void WriteMpcFadeParameters();
    void UpdateGroundAndFloor(double DeltaSeconds, bool bSnapImmediately);
    void UpdateFocusGroundHeight(double DeltaSeconds, bool bSnapImmediately);
    void UpdateFloorQueryCache(const FVector2D& RigCameraXY, bool bSnapImmediately);
    void UpdateCameraElevation(double TargetCameraZ, double DeltaSeconds, bool bSnapImmediately);
    bool TraceGroundZ(const FVector2D& XY, double& OutGroundZ) const;
    double QueryFloorZ(const FVector2D& CameraXY, double FallbackFocusZ) const;
    void ApplyCameraTransformAndSight(const FVector& CameraPos, const FVector& FocusPoint);
    void WriteMpcCameraParameters(const FVector& SightStart, const FVector& SightEnd);

#if !UE_BUILD_SHIPPING
    void RegisterDebugLineProvider();
    void UnregisterDebugLineProvider();
    FString BuildDebugLine() const;
#endif

    UPROPERTY(VisibleAnywhere, Category = "Camera")
    TObjectPtr<USceneComponent> SceneRoot;

    UPROPERTY(VisibleAnywhere, Category = "Camera")
    TObjectPtr<UCameraComponent> CameraComponent;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialParameterCollection> MpcWorld;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialParameterCollectionInstance> MpcInstance;

    FMurimCameraRig Rig;
    FMurimCameraRigInput PendingInput;
    bool bRigConfigInitialized = false;
    bool bHasCameraZ = false;
    bool bHasGroundTraceCache = false;
    bool bHasFloorQueryCache = false;
    bool bHasPublishedSight = false;
    double CurrentCameraZ = 0.0;
    double LastFloorZ = 0.0;
    double LastHitGroundZ = 0.0;
    double LastTargetCameraZ = 0.0;
    FVector2D LastGroundTraceXY = FVector2D::ZeroVector;
    FVector2D LastFloorQueryCameraXY = FVector2D::ZeroVector;
    FVector LastSightStart = FVector::ZeroVector;
    FVector LastSightEnd = FVector::ZeroVector;
    FVector LastPublishedSightStart = FVector::ZeroVector;
    FVector LastPublishedSightEnd = FVector::ZeroVector;
    uint32 LastObservedPoseRevision = 0;
};
