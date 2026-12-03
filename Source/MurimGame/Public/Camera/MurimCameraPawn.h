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

private:
    void ApplyCameraFovSettings();
    void CacheMpcWorld();
    void UpdateGroundAndFloor(double DeltaSeconds, bool bSnapImmediately);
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
    double CurrentCameraZ = 0.0;
    double LastFloorZ = 0.0;
    FVector LastSightStart = FVector::ZeroVector;
    FVector LastSightEnd = FVector::ZeroVector;
};
