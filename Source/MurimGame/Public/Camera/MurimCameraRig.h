#pragma once

#include "CoreMinimal.h"
#include "World/MurimWorldConfigs.h"

/** Per-frame input snapshot consumed by FMurimCameraRig::Step. */
struct MURIMGAME_API FMurimCameraRigInput
{
    /** Key pan direction: X = forward (+1 W/Up, -1 S/Down), Y = right (+1 D/Right, -1 A/Left). */
    FVector2D KeyDir = FVector2D::ZeroVector;

    /** Screen-edge pan direction: X = top (+1) / bottom (-1), Y = right (+1) / left (-1). */
    FVector2D EdgeDir = FVector2D::ZeroVector;

    /** Keyboard turn axis: -1 for Q (left), +1 for E (right). */
    double TurnAxis = 0.0;

    /** Unclamped orbit mouse counts while middle button is held: X = right, Y = up. */
    FVector2D OrbitDeltaCounts = FVector2D::ZeroVector;

    /** Mouse wheel notches this frame (+ forward/in, - back/out). */
    double WheelNotches = 0.0;

    bool bFastPanHeld = false;
    bool bOrbitHeld = false;
    bool bPointerOverPanel = false;
    bool bHomePressed = false;
};

/**
 * Pure C++ camera rig state and mathematics (§3.5.1–§3.5.4).
 * Holds no UObject or UWorld references so it is directly unit-testable.
 */
struct MURIMGAME_API FMurimCameraRig
{
public:
    FMurimCameraRig();
    explicit FMurimCameraRig(const FMurimCameraConfig& InConfig);

    /** Resets all state to Home using the supplied configuration. */
    void Initialize(const FMurimCameraConfig& InConfig);

    /** Advances rig state by DeltaSeconds given the frame input snapshot. */
    void Step(double DeltaSeconds, const FMurimCameraRigInput& Input);

    /** Begins (or restarts) a smoothstep Home glide from the current pose. */
    void StartHomeGlide();

    /** Stops all active velocities, zoom lag, and Home glide at the current pose (§3.9.4). */
    void CancelMotionForFocusLoss();

    void SetFocusZ(double InFocusZ);
    void SetPose(const FVector2D& InFocus, double InYawDeg, double InArmCm, double InTiltOffsetDeg);

    const FMurimCameraConfig& GetConfig() const
    {
        return Config;
    }
    const FVector2D& GetFocus() const
    {
        return Focus;
    }
    double GetFocusZ() const
    {
        return FocusZ;
    }
    FVector GetFocusPoint() const
    {
        return FVector(Focus.X, Focus.Y, FocusZ);
    }
    double GetYawDeg() const
    {
        return YawDeg;
    }
    double GetArmCm() const
    {
        return ArmCm;
    }
    double GetArmTargetCm() const
    {
        return ArmTargetCm;
    }
    double GetTiltOffsetDeg() const
    {
        return TiltOffsetDeg;
    }
    const FVector2D& GetPanVelocity() const
    {
        return PanVelocity;
    }
    double GetYawVelocity() const
    {
        return YawVelocity;
    }
    bool IsHomeGliding() const
    {
        return bHomeGliding;
    }
    bool ArePanKeysLatched() const
    {
        return bPanKeysLatched;
    }
    bool IsEdgePanLatched() const
    {
        return bEdgePanLatched;
    }
#if !UE_BUILD_SHIPPING
    bool AreTurnKeysLatched() const
    {
        return bTurnKeysLatched;
    }
#endif
    uint32 GetPoseRevision() const
    {
        return PoseRevision;
    }

    double GetNormalizedZoom() const;
    double GetAutoPitchDeg() const;
    double GetPitchDeg() const;
    double GetEffectiveArmCm() const;
    FVector2D GetForward2D() const;
    FVector2D GetRight2D() const;
    FVector GetViewDirection() const;
    FVector GetRigCameraPosition() const;

    double GetBoundsValue() const
    {
        return GetBoundsValue(Focus);
    }
    double GetBoundsValue(const FVector2D& Point) const;
    FVector2D GetBoundsGradient(const FVector2D& Point) const;

    static double WrapYawDeg(double InYawDeg);
    static double ComputeVerticalFovDegFromHorizontal16x9(double HorizontalFovDeg);

private:
    void UpdateInputLatches(const FMurimCameraRigInput& Input);
    void StepHomeGlide(double DeltaSeconds);
    void StepZoom(double DeltaSeconds, double WheelNotches);
    void StepOrbitDrag(const FMurimCameraRigInput& Input);
    void StepTurnKeys(double DeltaSeconds, double TurnAxis);
    void StepPanAndBounds(double DeltaSeconds, const FMurimCameraRigInput& Input);
    FVector2D ComputeTargetPanVelocity(const FMurimCameraRigInput& Input) const;

    FMurimCameraConfig Config;

    FVector2D Focus = FVector2D(-22000.0, 0.0);
    double FocusZ = 0.0;
    double YawDeg = 0.0;
    double ArmCm = 30000.0;
    double ArmTargetCm = 30000.0;
    double TiltOffsetDeg = 0.0;
    FVector2D PanVelocity = FVector2D::ZeroVector;
    double YawVelocity = 0.0;

    bool bHomeGliding = false;
    double HomeGlideElapsedS = 0.0;
    FVector2D HomeStartFocus = FVector2D::ZeroVector;
    double HomeStartYawDeg = 0.0;
    double HomeStartArmCm = 30000.0;
    double HomeStartTiltOffsetDeg = 0.0;

    bool bPendingHomeLatches = false;
    bool bPanKeysLatched = false;
    bool bEdgePanLatched = false;
    bool bTurnKeysLatched = false;
    uint32 PoseRevision = 0;
};
