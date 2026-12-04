#include "Camera/MurimCameraRig.h"

namespace
{
double ComputeExpAlpha(double DeltaSeconds, double TimeConstantS)
{
    return (TimeConstantS > 0.0) ? (1.0 - FMath::Exp(-DeltaSeconds / TimeConstantS)) : 1.0;
}

double SafeSign(double Value)
{
    if (Value > 0.0)
    {
        return 1.0;
    }
    return (Value < 0.0) ? -1.0 : 0.0;
}
} // namespace

FMurimCameraRig::FMurimCameraRig()
{
    Initialize(FMurimCameraConfig());
}

FMurimCameraRig::FMurimCameraRig(const FMurimCameraConfig& InConfig)
{
    Initialize(InConfig);
}

void FMurimCameraRig::Initialize(const FMurimCameraConfig& InConfig)
{
    Config = InConfig;
    Focus = Config.HomeFocusCm;
    FocusZ = 0.0;
    YawDeg = 0.0;
    ArmCm = Config.ArmHomeCm;
    ArmTargetCm = Config.ArmHomeCm;
    TiltOffsetDeg = 0.0;
    PanVelocity = FVector2D::ZeroVector;
    YawVelocity = 0.0;

    bHomeGliding = false;
    HomeGlideElapsedS = 0.0;
    HomeStartFocus = Focus;
    HomeStartYawDeg = 0.0;
    HomeStartArmCm = ArmCm;
    HomeStartTiltOffsetDeg = 0.0;

    bPendingHomeLatches = false;
    bPanKeysLatched = false;
    bEdgePanLatched = false;
    bTurnKeysLatched = false;
    ++PoseRevision;
}

void FMurimCameraRig::Step(double DeltaSeconds, const FMurimCameraRigInput& Input)
{
    if (!FMath::IsFinite(DeltaSeconds) || DeltaSeconds <= 0.0)
    {
        return;
    }

    if (Input.bHomePressed)
    {
        StartHomeGlide();
    }

    UpdateInputLatches(Input);

    if (bHomeGliding)
    {
        StepHomeGlide(DeltaSeconds);
        return;
    }

    StepZoom(DeltaSeconds, Input.WheelNotches);
    StepOrbitDrag(Input);
    StepTurnKeys(DeltaSeconds, Input.TurnAxis);
    StepPanAndBounds(DeltaSeconds, Input);
}

void FMurimCameraRig::StartHomeGlide()
{
    HomeStartFocus = Focus;
    HomeStartYawDeg = YawDeg;
    HomeStartArmCm = ArmCm;
    HomeStartTiltOffsetDeg = TiltOffsetDeg;
    HomeGlideElapsedS = 0.0;
    bHomeGliding = true;
    bPendingHomeLatches = true;

    PanVelocity = FVector2D::ZeroVector;
    YawVelocity = 0.0;
    ArmTargetCm = Config.ArmHomeCm;
}

void FMurimCameraRig::CancelMotionForFocusLoss()
{
    PanVelocity = FVector2D::ZeroVector;
    YawVelocity = 0.0;
    ArmTargetCm = ArmCm;
    bHomeGliding = false;
    bPendingHomeLatches = false;
}

void FMurimCameraRig::SetFocusZ(double InFocusZ)
{
    if (FMath::IsFinite(InFocusZ))
    {
        FocusZ = InFocusZ;
    }
}

void FMurimCameraRig::SetPose(const FVector2D& InFocus, double InYawDeg, double InArmCm, double InTiltOffsetDeg)
{
    Focus = InFocus;
    const double F = GetBoundsValue(Focus);
    if (F > 1.0)
    {
        Focus *= FMath::Pow(F, -0.25);
    }

    YawDeg = WrapYawDeg(InYawDeg);
    ArmCm = FMath::Clamp(InArmCm, Config.ArmMinCm, Config.ArmMaxCm);
    ArmTargetCm = ArmCm;

    const double AutoPitch = GetAutoPitchDeg();
    TiltOffsetDeg = FMath::Clamp(InTiltOffsetDeg, Config.PitchMinDeg - AutoPitch, Config.PitchMaxDeg - AutoPitch);
    ++PoseRevision;
}

double FMurimCameraRig::GetNormalizedZoom() const
{
    const double LogRatio = FMath::Loge(Config.ArmMaxCm / Config.ArmMinCm);
    if (LogRatio <= 0.0)
    {
        return 0.0;
    }
    return FMath::Clamp(FMath::Loge(ArmCm / Config.ArmMinCm) / LogRatio, 0.0, 1.0);
}

double FMurimCameraRig::GetAutoPitchDeg() const
{
    return FMath::Lerp(Config.AutoPitchNearDeg, Config.AutoPitchFarDeg, GetNormalizedZoom());
}

double FMurimCameraRig::GetPitchDeg() const
{
    return FMath::Clamp(GetAutoPitchDeg() + TiltOffsetDeg, Config.PitchMinDeg, Config.PitchMaxDeg);
}

double FMurimCameraRig::GetEffectiveArmCm() const
{
    const double SinPitch = FMath::Sin(FMath::DegreesToRadians(GetPitchDeg()));
    const double SafeSin = FMath::Max(SinPitch, 1e-4);
    return FMath::Max(ArmCm, Config.TreetopClearanceCm / SafeSin);
}

FVector2D FMurimCameraRig::GetForward2D() const
{
    const double YawRad = FMath::DegreesToRadians(YawDeg);
    return FVector2D(FMath::Cos(YawRad), FMath::Sin(YawRad));
}

FVector2D FMurimCameraRig::GetRight2D() const
{
    const double YawRad = FMath::DegreesToRadians(YawDeg);
    return FVector2D(-FMath::Sin(YawRad), FMath::Cos(YawRad));
}

FVector FMurimCameraRig::GetViewDirection() const
{
    const FVector2D Forward2D = GetForward2D();
    const double PitchRad = FMath::DegreesToRadians(GetPitchDeg());
    const double CosPitch = FMath::Cos(PitchRad);
    return FVector(Forward2D.X * CosPitch, Forward2D.Y * CosPitch, -FMath::Sin(PitchRad));
}

FVector FMurimCameraRig::GetRigCameraPosition() const
{
    return GetFocusPoint() - GetViewDirection() * GetEffectiveArmCm();
}

double FMurimCameraRig::GetBoundsValue(const FVector2D& Point) const
{
    const double NormX = FMath::Abs(Point.X) / Config.BoundsHalfLengthCm;
    const double NormY = FMath::Abs(Point.Y) / Config.BoundsHalfWidthCm;
    return FMath::Pow(NormX, 4.0) + FMath::Pow(NormY, 4.0);
}

FVector2D FMurimCameraRig::GetBoundsGradient(const FVector2D& Point) const
{
    const double AbsX = FMath::Abs(Point.X);
    const double AbsY = FMath::Abs(Point.Y);
    const double A4 = FMath::Pow(Config.BoundsHalfLengthCm, 4.0);
    const double B4 = FMath::Pow(Config.BoundsHalfWidthCm, 4.0);
    const double GradX = 4.0 * SafeSign(Point.X) * FMath::Pow(AbsX, 3.0) / A4;
    const double GradY = 4.0 * SafeSign(Point.Y) * FMath::Pow(AbsY, 3.0) / B4;
    return FVector2D(GradX, GradY);
}

double FMurimCameraRig::WrapYawDeg(double InYawDeg)
{
    double Wrapped = FMath::Fmod(InYawDeg, 360.0);
    if (Wrapped < 0.0)
    {
        Wrapped += 360.0;
    }
    return (Wrapped >= 360.0) ? 0.0 : Wrapped;
}

double FMurimCameraRig::ComputeVerticalFovDegFromHorizontal16x9(double HorizontalFovDeg)
{
    const double HalfHFovRad = FMath::DegreesToRadians(HorizontalFovDeg * 0.5);
    const double HalfVFovRad = FMath::Atan(FMath::Tan(HalfHFovRad) * (9.0 / 16.0));
    return FMath::RadiansToDegrees(2.0 * HalfVFovRad);
}

void FMurimCameraRig::UpdateInputLatches(const FMurimCameraRigInput& Input)
{
    if (bPendingHomeLatches)
    {
        bPanKeysLatched = !Input.KeyDir.IsNearlyZero();
        bEdgePanLatched = !Input.EdgeDir.IsNearlyZero();
        bTurnKeysLatched = !FMath::IsNearlyZero(Input.TurnAxis);
        bPendingHomeLatches = false;
    }

    if (Input.KeyDir.IsNearlyZero())
    {
        bPanKeysLatched = false;
    }
    if (Input.EdgeDir.IsNearlyZero())
    {
        bEdgePanLatched = false;
    }
    if (FMath::IsNearlyZero(Input.TurnAxis))
    {
        bTurnKeysLatched = false;
    }
}

void FMurimCameraRig::StepHomeGlide(double DeltaSeconds)
{
    HomeGlideElapsedS += DeltaSeconds;
    if (Config.HomeGlideS <= 0.0 || HomeGlideElapsedS + 1e-9 >= Config.HomeGlideS)
    {
        Focus = Config.HomeFocusCm;
        YawDeg = 0.0;
        ArmCm = Config.ArmHomeCm;
        ArmTargetCm = Config.ArmHomeCm;
        TiltOffsetDeg = 0.0;
        PanVelocity = FVector2D::ZeroVector;
        YawVelocity = 0.0;
        bHomeGliding = false;
        return;
    }

    const double T = FMath::Clamp(HomeGlideElapsedS / Config.HomeGlideS, 0.0, 1.0);
    const double Alpha = T * T * (3.0 - 2.0 * T);
    Focus = FMath::Lerp(HomeStartFocus, Config.HomeFocusCm, Alpha);

    const double DeltaYaw = FMath::UnwindDegrees(0.0 - HomeStartYawDeg);
    YawDeg = WrapYawDeg(HomeStartYawDeg + DeltaYaw * Alpha);

    const double LogStart = FMath::Loge(FMath::Max(HomeStartArmCm, 1.0));
    const double LogEnd = FMath::Loge(FMath::Max(Config.ArmHomeCm, 1.0));
    ArmCm = FMath::Clamp(FMath::Exp(FMath::Lerp(LogStart, LogEnd, Alpha)), Config.ArmMinCm, Config.ArmMaxCm);
    ArmTargetCm = Config.ArmHomeCm;

    TiltOffsetDeg = FMath::Lerp(HomeStartTiltOffsetDeg, 0.0, Alpha);
    PanVelocity = FVector2D::ZeroVector;
    YawVelocity = 0.0;
}

void FMurimCameraRig::StepZoom(double DeltaSeconds, double WheelNotches)
{
    if (!FMath::IsNearlyZero(WheelNotches))
    {
        ArmTargetCm *= FMath::Pow(Config.ZoomStepFactor, WheelNotches);
        ArmTargetCm = FMath::Clamp(ArmTargetCm, Config.ArmMinCm, Config.ArmMaxCm);
    }

    const double Alpha = ComputeExpAlpha(DeltaSeconds, Config.ZoomTimeConstantS);
    const double LogArm = FMath::Loge(ArmCm);
    const double LogTarget = FMath::Loge(ArmTargetCm);
    ArmCm = FMath::Clamp(FMath::Exp(FMath::Lerp(LogArm, LogTarget, Alpha)), Config.ArmMinCm, Config.ArmMaxCm);
}

void FMurimCameraRig::StepOrbitDrag(const FMurimCameraRigInput& Input)
{
    if (!Input.bOrbitHeld)
    {
        return;
    }

    if (!FMath::IsNearlyZero(Input.OrbitDeltaCounts.X))
    {
        YawDeg = WrapYawDeg(YawDeg + Input.OrbitDeltaCounts.X * Config.YawDegPerCount);
    }

    if (!FMath::IsNearlyZero(Input.OrbitDeltaCounts.Y))
    {
        const double AutoPitch = GetAutoPitchDeg();
        const double MinOffset = Config.PitchMinDeg - AutoPitch;
        const double MaxOffset = Config.PitchMaxDeg - AutoPitch;
        const double DeltaTilt =
            static_cast<double>(Config.TiltDragSign) * Config.TiltDegPerCount * Input.OrbitDeltaCounts.Y;
        TiltOffsetDeg = FMath::Clamp(TiltOffsetDeg + DeltaTilt, MinOffset, MaxOffset);
    }
}

void FMurimCameraRig::StepTurnKeys(double DeltaSeconds, double TurnAxis)
{
    const double EffectiveAxis = bTurnKeysLatched ? 0.0 : FMath::Clamp(TurnAxis, -1.0, 1.0);
    const double TargetYawVel = EffectiveAxis * Config.YawKeyDegPerS;
    const double Alpha = ComputeExpAlpha(DeltaSeconds, Config.MoveTimeConstantS);
    YawVelocity = FMath::Lerp(YawVelocity, TargetYawVel, Alpha);
    YawDeg = WrapYawDeg(YawDeg + YawVelocity * DeltaSeconds);
}

void FMurimCameraRig::StepPanAndBounds(double DeltaSeconds, const FMurimCameraRigInput& Input)
{
    FVector2D TargetVelocity = ComputeTargetPanVelocity(Input);
    const double F = GetBoundsValue(Focus);
    const FVector2D Grad = GetBoundsGradient(Focus);
    const double GradLen = Grad.Size();
    const bool bInEaseZone = (F > Config.EdgeEaseStart) && (GradLen > KINDA_SMALL_NUMBER);
    const FVector2D OutwardUnit = bInEaseZone ? (Grad / GradLen) : FVector2D::ZeroVector;

    // Step 1: ease outward component of target velocity inside the edge band (§3.5.4).
    if (bInEaseZone)
    {
        const double EaseFactor = FMath::Clamp((1.0 - F) / (1.0 - Config.EdgeEaseStart), 0.0, 1.0);
        const double TargetOut = FVector2D::DotProduct(TargetVelocity, OutwardUnit);
        if (TargetOut > 0.0)
        {
            TargetVelocity -= OutwardUnit * (TargetOut * (1.0 - EaseFactor));
        }
    }

    const double MoveAlpha = ComputeExpAlpha(DeltaSeconds, Config.MoveTimeConstantS);
    PanVelocity = FMath::Lerp(PanVelocity, TargetVelocity, MoveAlpha);

    // Step 2: monotonic outward velocity bound (§3.5.4).
    if (bInEaseZone)
    {
        const double OutSpeed = FVector2D::DotProduct(PanVelocity, OutwardUnit);
        if (OutSpeed > 0.0)
        {
            const double MaxOutSpeed = (Config.MoveTimeConstantS > 0.0)
                                           ? FMath::Max(0.0, (1.0 - F) / (Config.MoveTimeConstantS * GradLen))
                                           : 0.0;
            if (OutSpeed > MaxOutSpeed)
            {
                PanVelocity -= OutwardUnit * (OutSpeed - MaxOutSpeed);
            }
        }
    }

    // Step 3: integrate and hard-clamp onto f = 1 (§3.5.4).
    Focus += PanVelocity * DeltaSeconds;
    const double PostF = GetBoundsValue(Focus);
    if (PostF > 1.0)
    {
        Focus *= FMath::Pow(PostF, -0.25);
        const FVector2D PostGrad = GetBoundsGradient(Focus);
        const double PostGradLen = PostGrad.Size();
        if (PostGradLen > KINDA_SMALL_NUMBER)
        {
            const FVector2D PostOutUnit = PostGrad / PostGradLen;
            const double PostOut = FVector2D::DotProduct(PanVelocity, PostOutUnit);
            if (PostOut > 0.0)
            {
                PanVelocity -= PostOutUnit * PostOut;
            }
        }
    }
}

FVector2D FMurimCameraRig::ComputeTargetPanVelocity(const FMurimCameraRigInput& Input) const
{
    FVector2D KeyDir = bPanKeysLatched ? FVector2D::ZeroVector : Input.KeyDir;
    if (!KeyDir.IsNearlyZero())
    {
        KeyDir.Normalize();
    }

    const bool bSuppressEdge = bEdgePanLatched || Input.bOrbitHeld || Input.bPointerOverPanel;
    FVector2D EdgeDir = bSuppressEdge ? FVector2D::ZeroVector : Input.EdgeDir;
    if (!EdgeDir.IsNearlyZero())
    {
        EdgeDir.Normalize();
    }

    const FVector2D CombinedDir = KeyDir + EdgeDir;
    const FVector2D WorldDir = GetForward2D() * CombinedDir.X + GetRight2D() * CombinedDir.Y;
    const double SpeedMult = Input.bFastPanHeld ? Config.PanFastMultiplier : 1.0;
    return WorldDir * (Config.PanSpeedPerArm * ArmCm * SpeedMult);
}
