#include "Playtest/MurimPlaytestTypes.h"

#if !UE_BUILD_SHIPPING

#include "Tests/Playtest/MurimPlaytestHelpers.h"

namespace MurimPlaytest
{
// PT-1: Boot -> WBP_Loading -> early input rejection -> HomeValley reveal at Year 1 Spring Day 1 2400.
class FPt01LaunchRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        UMurimShellSubsystem* ShellSub = Ctx.GetShellSubsystem();
        if (!ShellSub)
        {
            Ctx.AddError(TEXT("PT-1: Missing ShellSubsystem"));
            return EMurimPlaytestStatus::Failed;
        }

        switch (StepIndex)
        {
            case 0: // Wait for WBP_Loading
            {
                if (ShellSub->IsValleyRevealed())
                {
                    Ctx.AddError(TEXT("PT-1: Valley was already revealed before loading phase check"));
                    return EMurimPlaytestStatus::Failed;
                }
                if (ShellSub->IsLoadingScreenVisible())
                {
                    InitialWaitElapsed = 0.0;
                    // Inject early W hold, viewport click, and Space during loading (EC-31).
                    Ctx.InjectKeyInput(EKeys::W, true);
                    TapKey(Ctx, EKeys::LeftMouseButton);
                    TapKey(Ctx, EKeys::SpaceBar);
                    AdvanceStep(1);
                }
                else if (StepElapsedS > 10.0)
                {
                    Ctx.AddError(TEXT("PT-1: Timed out waiting for WBP_Loading"));
                    return EMurimPlaytestStatus::Failed;
                }
                break;
            }
            case 1: // Wait 3 frames then capture PT-1_loading
            {
                if (ShellSub->IsValleyRevealed())
                {
                    Ctx.InjectKeyInput(EKeys::W, false);
                    Ctx.AddError(TEXT("PT-1: Valley revealed before PT-1_loading capture completed"));
                    return EMurimPlaytestStatus::Failed;
                }
                if (StepFrames >= 3)
                {
                    if (!BeginCapture(Ctx, TEXT("PT-1_loading")))
                    {
                        return EMurimPlaytestStatus::Failed;
                    }
                }
                break;
            }
            case 2: // Keep holding W + click while loading until revealed (<= 30 s)
            {
                if (StepFrames % 10 == 1 && !ShellSub->IsValleyRevealed())
                {
                    TapKey(Ctx, EKeys::LeftMouseButton);
                }
                if (ShellSub->IsValleyRevealed())
                {
                    Ctx.InjectKeyInput(EKeys::W, false);

                    const FMurimWorldStateSnapshot W = Ctx.GetWorldStateSnapshot();
                    const FMurimCameraRigSnapshot Cam = Ctx.GetCameraRigSnapshot();
                    const FMurimClockPanelSnapshot Clock = Ctx.GetClockPanelSnapshot();

                    Ctx.ExpectTrue(!ShellSub->IsLoadingScreenVisible(), TEXT("PT-1: Loading screen hidden on reveal"));
                    Ctx.ExpectTrue(Clock.bVisible, TEXT("PT-1: ClockPanel visible on reveal"));
                    Ctx.ExpectTrue(W.Date.Year == 1, TEXT("PT-1: Year == 1"));
                    Ctx.ExpectTrue(W.Date.Season == Murim::ESeason::Spring, TEXT("PT-1: Season == Spring"));
                    Ctx.ExpectTrue(W.Date.Day == 1, TEXT("PT-1: Day == 1"));
                    Ctx.ExpectTrue(W.Date.TickOfDay >= 2400 && W.Date.TickOfDay <= 2405,
                                   FString::Printf(TEXT("PT-1: TickOfDay == 2400 (actual=%d)"), W.Date.TickOfDay));
                    Ctx.ExpectTrue(W.Weather.Current == Murim::EWeather::Clear, TEXT("PT-1: Weather == Clear"));
                    Ctx.ExpectTrue(W.Speed == Murim::EClockSpeed::Ordinary, TEXT("PT-1: Speed == Ordinary"));
                    Ctx.ExpectTrue(W.bRunning, TEXT("PT-1: Clock running on reveal"));
                    Ctx.ExpectNear(Cam.Focus.X, -22000.0, 2.0, TEXT("PT-1: Starting Focus.X"));
                    Ctx.ExpectNear(Cam.Focus.Y, 0.0, 2.0, TEXT("PT-1: Starting Focus.Y"));
                    Ctx.ExpectNear(Cam.YawDeg, 0.0, 0.2, TEXT("PT-1: Starting Yaw == 0"));
                    Ctx.ExpectNear(Cam.ArmCm, 30000.0, 5.0, TEXT("PT-1: Starting ArmCm == 30000"));
                    Ctx.ExpectNear(Cam.TiltOffsetDeg, 0.0, 0.1, TEXT("PT-1: Starting TiltOffset == 0"));
                    Ctx.ExpectTrue(Clock.DateString == TEXT("Year 1 \u00B7 Spring \u00B7 Day 1"),
                                   FString::Printf(TEXT("PT-1: DateString (%s)"), *Clock.DateString));
                    AdvanceStep(3);
                }
                else if (StepElapsedS > 30.0)
                {
                    Ctx.InjectKeyInput(EKeys::W, false);
                    Ctx.AddError(TEXT("PT-1: Boot -> HomeValley reveal exceeded 30 s"));
                    return EMurimPlaytestStatus::Failed;
                }
                break;
            }
            case 3: // Wait 2 frames for revealed frame render then capture PT-1_revealed
            {
                if (StepFrames >= 2)
                {
                    if (!BeginCapture(Ctx, TEXT("PT-1_revealed")))
                    {
                        return EMurimPlaytestStatus::Failed;
                    }
                }
                break;
            }
            default:
                return EMurimPlaytestStatus::Passed;
        }
        return EMurimPlaytestStatus::Running;
    }

    virtual bool OnCaptureCompleted(FMurimPlaytestContext& Ctx, const FString& CaptureName) override
    {
        if (CaptureName == TEXT("PT-1_loading"))
        {
            Ctx.ExpectTrue(CheckPaperToneCorners(Ctx.GetLastCapturedPixels()),
                           TEXT("PT-1: Loading screen background matches #F4EDDB"));
        }
        else if (CaptureName == TEXT("PT-1_revealed"))
        {
            Ctx.ExpectTrue(CheckCapturePixelsNonUniformAndNoSkyWarning(Ctx.GetLastCapturedPixels()),
                           TEXT("PT-1: Revealed valley screenshot is non-uniform and clean"));
        }
        return true;
    }

    double InitialWaitElapsed = 0.0;
};

// PT-2: Untouched valley captures (Home, 120m overview, river/cascade, outer ridge-ring) + terrain N.z > 0.2.
class FPt02UntouchedValleyRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        VerifyFloorNormalsAndDepth(Ctx);
        SetViewPose(Ctx, FVector2D(-22000.0, 0.0), 0.0, 30000.0, false, 0.0);
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        const int32 MinFrames = (StepIndex == 0) ? 30 : 16;
        const double MinElapsedS = (StepIndex == 0) ? 6.0 : 0.8;
        if (StepFrames < MinFrames || StepElapsedS < MinElapsedS)
        {
            return EMurimPlaytestStatus::Running;
        }
        switch (StepIndex)
        {
            case 0:
                if (!BeginCapture(Ctx, TEXT("PT-2_Home")))
                {
                    return EMurimPlaytestStatus::Failed;
                }
                break;
            case 1:
                SetViewPose(Ctx, FVector2D(0.0, 0.0), 0.0, 12000.0, true, 80.0);
                AdvanceStep(2);
                break;
            case 2:
                if (!BeginCapture(Ctx, TEXT("PT-2_Overview120m")))
                {
                    return EMurimPlaytestStatus::Failed;
                }
                break;
            case 3:
                SetViewPose(Ctx, FVector2D(-75000.0, 35000.0), 30.0, 12000.0, true, 35.0);
                AdvanceStep(4);
                break;
            case 4:
                if (!BeginCapture(Ctx, TEXT("PT-2_RiverCascade")))
                {
                    return EMurimPlaytestStatus::Failed;
                }
                break;
            case 5:
                SetViewPose(Ctx, FVector2D(0.0, 58000.0), 90.0, 30000.0, true, 20.0);
                AdvanceStep(6);
                break;
            case 6:
                if (!BeginCapture(Ctx, TEXT("PT-2_OuterRidgeRing")))
                {
                    return EMurimPlaytestStatus::Failed;
                }
                break;
            default:
                return EMurimPlaytestStatus::Passed;
        }
        return EMurimPlaytestStatus::Running;
    }

    virtual bool OnCaptureCompleted(FMurimPlaytestContext& Ctx, const FString& CaptureName) override
    {
        Ctx.ExpectTrue(CheckCapturePixelsNonUniformAndNoSkyWarning(Ctx.GetLastCapturedPixels()),
                       FString::Printf(TEXT("PT-2: Capture %s renders continuous non-uniform scene"), *CaptureName));
        return true;
    }

private:
    static void SetViewPose(FMurimPlaytestContext& Ctx, const FVector2D& Focus, double YawDeg, double ArmCm,
                            bool bUsePitch, double TargetPitchDeg)
    {
        FMurimCameraPoseSpec Pose;
        Pose.Focus = Focus;
        Pose.YawDeg = YawDeg;
        Pose.ArmCm = ArmCm;
        Pose.bUseTargetPitch = bUsePitch;
        Pose.TargetPitchDeg = TargetPitchDeg;
        SetCleanCameraAndWorld(Ctx, Pose, 8000, Murim::ESeason::Spring, Murim::EWeather::Clear, 0, 0, 1, 1,
                                           true, true);
    }

    static void VerifyFloorNormalsAndDepth(FMurimPlaytestContext& Ctx)
    {
        UWorld* World = Ctx.GetWorld();
        if (!World)
        {
            Ctx.AddError(TEXT("PT-2: Missing UWorld"));
            return;
        }
        FCollisionQueryParams Params(SCENE_QUERY_STAT(PT02_FloorNormals), false);
        int32 Samples = 0;
        int32 ValidUpNormals = 0;
        for (double X = -50000.0; X <= 50000.0; X += 10000.0)
        {
            for (double Y = -35000.0; Y <= 35000.0; Y += 10000.0)
            {
                FHitResult Hit;
                if (World->LineTraceSingleByChannel(Hit, FVector(X, Y, 100000.0), FVector(X, Y, -30000.0),
                                                    ECC_MurimGround, Params))
                {
                    ++Samples;
                    if (Hit.ImpactNormal.Z > 0.2)
                    {
                        ++ValidUpNormals;
                    }
                }
            }
        }
        Ctx.ExpectTrue(Samples > 50, FString::Printf(TEXT("PT-2: Ground trace samples > 50 (actual=%d)"), Samples));
        Ctx.ExpectTrue(ValidUpNormals == Samples,
                       FString::Printf(TEXT("PT-2: Valley floor collision normals N.z > 0.2 (%d/%d)"),
                                       ValidUpNormals, Samples));

        TArray<FLinearColor> DepthPx, NormPx;
        const FVector CamPos(-38610.0, 0.0, 26810.0);
        const FRotator CamRot(-56.4, 0.0, 0.0);
        const bool bDepthCaptured = CaptureSmallSceneDepthAndNormal(World, CamPos, CamRot, 64, 70.0f, DepthPx, NormPx);
        Ctx.ExpectTrue(bDepthCaptured, TEXT("PT-2: SceneCapture2D depth/normal capture succeeded"));
        if (bDepthCaptured)
        {
            int32 FiniteCount = 0;
            double SumNz = 0.0;
            for (int32 i = 0; i < DepthPx.Num(); ++i)
            {
                if (FMath::IsFinite(DepthPx[i].R) && DepthPx[i].R > 10.0f && DepthPx[i].R < 500000.0f)
                {
                    ++FiniteCount;
                    SumNz += static_cast<double>(NormPx[i].B);
                }
            }
            const double MeanNz = (FiniteCount > 0) ? (SumNz / static_cast<double>(FiniteCount)) : 0.0;
            Ctx.ExpectTrue(FiniteCount > 2000,
                           FString::Printf(TEXT("PT-2: Rendered finite depth pixels > 2000 (actual=%d)"), FiniteCount));
            Ctx.ExpectTrue(MeanNz > 0.2, FString::Printf(TEXT("PT-2: Rendered mean N.z > 0.2 (actual=%.3f)"), MeanNz));
        }
    }
};

// PT-3: Pan (WASD, arrows, diagonals, opposing cancel, Shift, screen edges, key+edge, decay).
class FPt03PanRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        ResetHomePose(Ctx, 0.0);
        BaselineSteadySpeed = 0.0;
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        switch (StepIndex)
        {
            case 0: // W at Yaw 0 for 0.6s
                BeginHoldKeys(Ctx, {EKeys::W});
                AdvanceStep(1);
                break;
            case 1:
                if (StepElapsedS >= 0.6)
                {
                    const FMurimCameraRigSnapshot Snap = Ctx.GetCameraRigSnapshot();
                    const FVector2D Delta = Snap.Focus - LegStartFocus;
                    Ctx.ExpectTrue(Delta.X > 1000.0 && Vector2DAngleDeg(Delta, FVector2D(1.0, 0.0)) <= 5.0,
                                   FString::Printf(TEXT("PT-3: W moves +X at Yaw 0 (dx=%.1f dy=%.1f)"), Delta.X,
                                                   Delta.Y));
                    BaselineSteadySpeed = Snap.PanVelocity.Size();
                    ReleaseAllMovementKeys(Ctx);
                    AdvanceStep(2);
                }
                break;
            case 2: // Wait 0.65s for release decay (< 1%)
                if (StepElapsedS >= 0.65)
                {
                    const FMurimCameraRigSnapshot Snap = Ctx.GetCameraRigSnapshot();
                    Ctx.ExpectTrue(Snap.PanVelocity.Size() < 0.01 * FMath::Max(1.0, BaselineSteadySpeed),
                                   FString::Printf(TEXT("PT-3: Pan velocity decayed < 1%% in 0.65s (vel=%.2f)"),
                                                   Snap.PanVelocity.Size()));
                    ResetHomePose(Ctx, 90.0);
                    AdvanceStep(3);
                }
                break;
            case 3: // W at Yaw 90 -> moves +Y (east)
                BeginHoldKeys(Ctx, {EKeys::W});
                AdvanceStep(4);
                break;
            case 4:
                if (StepElapsedS >= 0.5)
                {
                    const FVector2D Delta = Ctx.GetCameraRigSnapshot().Focus - LegStartFocus;
                    Ctx.ExpectTrue(Delta.Y > 1000.0 && Vector2DAngleDeg(Delta, FVector2D(0.0, 1.0)) <= 5.0,
                                   FString::Printf(TEXT("PT-3: W at Yaw 90 moves +Y (dx=%.1f dy=%.1f)"), Delta.X,
                                                   Delta.Y));
                    ReleaseAllMovementKeys(Ctx);
                    ResetHomePose(Ctx, 0.0);
                    AdvanceStep(5);
                }
                break;
            case 5: // A, S, D, Up, Left, Down, Right, W+A, W+S
            {
                struct FDirLeg
                {
                    TArray<FKey> Keys;
                    FVector2D ExpectedDir;
                    bool bExpectCancel;
                    const TCHAR* Label;
                };
                static const FDirLeg Legs[] = {
                    {{EKeys::A}, FVector2D(0.0, -1.0), false, TEXT("A")},
                    {{EKeys::S}, FVector2D(-1.0, 0.0), false, TEXT("S")},
                    {{EKeys::D}, FVector2D(0.0, 1.0), false, TEXT("D")},
                    {{EKeys::W, EKeys::A}, FVector2D(1.0, -1.0), false, TEXT("W+A")},
                    {{EKeys::W, EKeys::S}, FVector2D::ZeroVector, true, TEXT("W+S")},
                    {{EKeys::Up}, FVector2D(1.0, 0.0), false, TEXT("ArrowUp")},
                    {{EKeys::Down}, FVector2D(-1.0, 0.0), false, TEXT("ArrowDown")},
                    {{EKeys::Left}, FVector2D(0.0, -1.0), false, TEXT("ArrowLeft")},
                    {{EKeys::Right}, FVector2D(0.0, 1.0), false, TEXT("ArrowRight")},
                };
                if (SubLegIndex >= UE_ARRAY_COUNT(Legs))
                {
                    AdvanceStep(7);
                    break;
                }
                BeginHoldKeys(Ctx, Legs[SubLegIndex].Keys);
                AdvanceStep(6);
                break;
            }
            case 6:
            {
                struct FDirLegRef
                {
                    FVector2D ExpectedDir;
                    bool bExpectCancel;
                    const TCHAR* Label;
                };
                static const FDirLegRef Refs[] = {
                    {FVector2D(0.0, -1.0), false, TEXT("A")},
                    {FVector2D(-1.0, 0.0), false, TEXT("S")},
                    {FVector2D(0.0, 1.0), false, TEXT("D")},
                    {FVector2D(1.0, -1.0), false, TEXT("W+A")},
                    {FVector2D::ZeroVector, true, TEXT("W+S")},
                    {FVector2D(1.0, 0.0), false, TEXT("ArrowUp")},
                    {FVector2D(-1.0, 0.0), false, TEXT("ArrowDown")},
                    {FVector2D(0.0, -1.0), false, TEXT("ArrowLeft")},
                    {FVector2D(0.0, 1.0), false, TEXT("ArrowRight")},
                };
                if (StepElapsedS >= 0.45)
                {
                    const FVector2D Delta = Ctx.GetCameraRigSnapshot().Focus - LegStartFocus;
                    const FDirLegRef& R = Refs[SubLegIndex];
                    if (R.bExpectCancel)
                    {
                        Ctx.ExpectTrue(Delta.Size() < 5.0,
                                       FString::Printf(TEXT("PT-3: %s cancels < 5 cm (actual=%.2f)"), R.Label,
                                                       Delta.Size()));
                    }
                    else
                    {
                        Ctx.ExpectTrue(Delta.Size() > 500.0 && Vector2DAngleDeg(Delta, R.ExpectedDir) <= 5.0,
                                       FString::Printf(TEXT("PT-3: %s direction within 5 deg (dx=%.1f dy=%.1f)"),
                                                       R.Label, Delta.X, Delta.Y));
                    }
                    ReleaseAllMovementKeys(Ctx);
                    ResetHomePose(Ctx, 0.0);
                    ++SubLegIndex;
                    AdvanceStep(5);
                }
                break;
            }
            case 7: // Shift+W (2.5x steady speed)
                BeginHoldKeys(Ctx, {EKeys::W, EKeys::LeftShift});
                AdvanceStep(8);
                break;
            case 8:
                if (StepElapsedS >= 0.6)
                {
                    const double ShiftSpeed = Ctx.GetCameraRigSnapshot().PanVelocity.Size();
                    const double Ratio = ShiftSpeed / FMath::Max(1.0, BaselineSteadySpeed);
                    Ctx.ExpectNear(Ratio, 2.5, 0.25, TEXT("PT-3: Shift+W steady speed 2.5x +/- 10%"));
                    ReleaseAllMovementKeys(Ctx);
                    ResetHomePose(Ctx, 0.0);
                    AdvanceStep(9);
                }
                break;
            case 9: // Edge top (outside ClockPanel!), right, bottom-right corner
            {
                const FIntPoint View = GetLiveViewportSize(Ctx);
                const double W = static_cast<double>(View.X);
                const double H = static_cast<double>(View.Y);
                const FVector2D EdgeCursors[3] = {
                    FVector2D(40.0, 2.0),        // Top edge well left of top-center ClockPanel and > 6 px from left
                    FVector2D(W - 2.0, H * 0.6), // Right edge below ClockPanel
                    FVector2D(W - 2.0, H - 2.0), // Bottom-right corner (not occluded by ClockPanel)
                };
                if (EdgeSubIndex >= 3)
                {
                    AdvanceStep(11);
                    break;
                }
                Ctx.SetSimulatedCursorPosition(EdgeCursors[EdgeSubIndex]);
                LegStartFocus = Ctx.GetCameraRigSnapshot().Focus;
                AdvanceStep(10);
                break;
            }
            case 10:
            {
                const FVector2D ExpectedDirs[3] = {
                    FVector2D(1.0, 0.0),
                    FVector2D(0.0, 1.0),
                    FVector2D(-1.0, 1.0),
                };
                if (StepElapsedS >= 0.5)
                {
                    const FVector2D Delta = Ctx.GetCameraRigSnapshot().Focus - LegStartFocus;
                    Ctx.ExpectTrue(Delta.Size() > 500.0 &&
                                       Vector2DAngleDeg(Delta, ExpectedDirs[EdgeSubIndex]) <= 5.0,
                                   FString::Printf(TEXT("PT-3: Edge pan leg %d direction (dx=%.1f dy=%.1f)"),
                                                   EdgeSubIndex, Delta.X, Delta.Y));
                    ReleaseAllMovementKeys(Ctx);
                    ResetHomePose(Ctx, 0.0);
                    ++EdgeSubIndex;
                    AdvanceStep(9);
                }
                break;
            }
            case 11: // W + top edge (2.0x steady speed)
            {
                Ctx.SetSimulatedCursorPosition(FVector2D(40.0, 2.0));
                BeginHoldKeys(Ctx, {EKeys::W});
                AdvanceStep(12);
                break;
            }
            case 12:
                if (StepElapsedS >= 0.6)
                {
                    const double SumSpeed = Ctx.GetCameraRigSnapshot().PanVelocity.Size();
                    const double Ratio = SumSpeed / FMath::Max(1.0, BaselineSteadySpeed);
                    Ctx.ExpectNear(Ratio, 2.0, 0.2, TEXT("PT-3: Key+Edge steady speed 2.0x +/- 10%"));
                    ReleaseAllMovementKeys(Ctx);
                    return EMurimPlaytestStatus::Passed;
                }
                break;
            default:
                return EMurimPlaytestStatus::Passed;
        }
        return EMurimPlaytestStatus::Running;
    }

private:
    void ResetHomePose(FMurimPlaytestContext& Ctx, double YawDeg)
    {
        ReleaseAllMovementKeys(Ctx);
        FMurimCameraPoseSpec Pose;
        Pose.Focus = FVector2D(-22000.0, 0.0);
        Pose.YawDeg = YawDeg;
        Pose.ArmCm = 30000.0;
        SetCleanCameraAndWorld(Ctx, Pose, 8000, Murim::ESeason::Spring, Murim::EWeather::Clear, 0, 0, 1, 1, true,
                               true);
        LegStartFocus = Ctx.GetCameraRigSnapshot().Focus;
    }

    void BeginHoldKeys(FMurimPlaytestContext& Ctx, const TArray<FKey>& Keys)
    {
        LegStartFocus = Ctx.GetCameraRigSnapshot().Focus;
        for (const FKey& K : Keys)
        {
            Ctx.InjectKeyInput(K, true);
        }
    }

    FVector2D LegStartFocus = FVector2D::ZeroVector;
    double BaselineSteadySpeed = 0.0;
    int32 SubLegIndex = 0;
    int32 EdgeSubIndex = 0;
};

// PT-4: Rotate (Q, E, Q+E, raw middle drag +200/-200, edge suppression during orbit).
class FPt04RotateRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        FMurimCameraPoseSpec Pose;
        SetCleanCameraAndWorld(Ctx, Pose, 8000, Murim::ESeason::Spring, Murim::EWeather::Clear, 0, 0, 1, 1,
                                           true, true);
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        switch (StepIndex)
        {
            case 0: // Hold Q for 0.65s -> -100 deg/s
                StartFocus = Ctx.GetCameraRigSnapshot().Focus;
                Ctx.InjectKeyInput(EKeys::Q, true);
                AdvanceStep(1);
                break;
            case 1:
                if (StepElapsedS >= 0.65)
                {
                    const FMurimCameraRigSnapshot Snap = Ctx.GetCameraRigSnapshot();
                    Ctx.ExpectNear(Snap.YawVelocity, -100.0, 2.0, TEXT("PT-4: Q YawVelocity == -100 deg/s"));
                    Ctx.ExpectTrue((Snap.Focus - StartFocus).Size() < 1.0, TEXT("PT-4: Q keeps FocusXY fixed"));
                    Ctx.InjectKeyInput(EKeys::Q, false);
                    AdvanceStep(2);
                }
                break;
            case 2: // Wait 0.65s to settle, then hold E
                if (StepElapsedS >= 0.65)
                {
                    Ctx.InjectKeyInput(EKeys::E, true);
                    AdvanceStep(3);
                }
                break;
            case 3:
                if (StepElapsedS >= 0.65)
                {
                    const FMurimCameraRigSnapshot Snap = Ctx.GetCameraRigSnapshot();
                    Ctx.ExpectNear(Snap.YawVelocity, 100.0, 2.0, TEXT("PT-4: E YawVelocity == +100 deg/s"));
                    Ctx.InjectKeyInput(EKeys::E, false);
                    AdvanceStep(4);
                }
                break;
            case 4: // Settle then hold Q+E
                if (StepElapsedS >= 0.65)
                {
                    YawBeforeQE = Ctx.GetCameraRigSnapshot().YawDeg;
                    Ctx.InjectKeyInput(EKeys::Q, true);
                    Ctx.InjectKeyInput(EKeys::E, true);
                    AdvanceStep(5);
                }
                break;
            case 5:
                if (StepElapsedS >= 0.5)
                {
                    const FMurimCameraRigSnapshot Snap = Ctx.GetCameraRigSnapshot();
                    Ctx.ExpectNear(Snap.YawVelocity, 0.0, 0.5, TEXT("PT-4: Q+E YawVelocity == 0"));
                    Ctx.ExpectTrue(AngleDiffDeg(Snap.YawDeg, YawBeforeQE) <= 0.5, TEXT("PT-4: Q+E Yaw unchanged"));
                    Ctx.InjectKeyInput(EKeys::Q, false);
                    Ctx.InjectKeyInput(EKeys::E, false);
                    AdvanceStep(6);
                }
                break;
            case 6: // Orbit drag +200 counts
                YawBeforeDrag = Ctx.GetCameraRigSnapshot().YawDeg;
                StartFocus = Ctx.GetCameraRigSnapshot().Focus;
                Ctx.SetOrbitHeld(true);
                Ctx.InjectOrbitRawMouseDelta(FVector2D(200.0, 0.0));
                AdvanceStep(7);
                break;
            case 7:
                if (StepFrames >= 2)
                {
                    const FMurimCameraRigSnapshot Snap = Ctx.GetCameraRigSnapshot();
                    const double Expected = FMurimCameraRig::WrapYawDeg(YawBeforeDrag + 50.0);
                    Ctx.ExpectTrue(AngleDiffDeg(Snap.YawDeg, Expected) <= 1.0,
                                   FString::Printf(TEXT("PT-4: +200 counts yaw +50 deg (actual=%.2f expected=%.2f)"),
                                                   Snap.YawDeg, Expected));
                    Ctx.ExpectTrue((Snap.Focus - StartFocus).Size() < 1.0, TEXT("PT-4: Drag orbits around FocusXY"));
                    Ctx.InjectOrbitRawMouseDelta(FVector2D(-200.0, 0.0));
                    AdvanceStep(8);
                }
                break;
            case 8:
                if (StepFrames >= 2)
                {
                    const FMurimCameraRigSnapshot Snap = Ctx.GetCameraRigSnapshot();
                    Ctx.ExpectTrue(AngleDiffDeg(Snap.YawDeg, YawBeforeDrag) <= 1.0,
                                   FString::Printf(TEXT("PT-4: -200 counts yaw -50 deg (actual=%.2f expected=%.2f)"),
                                                   Snap.YawDeg, YawBeforeDrag));
                    // Move cursor to top edge (left of top-center ClockPanel) during active orbit -> edge pan suppressed.
                    Ctx.SetSimulatedCursorPosition(FVector2D(40.0, 1.0));
                    AdvanceStep(9);
                }
                break;
            case 9:
                if (StepElapsedS >= 0.5)
                {
                    const FMurimCameraRigSnapshot Snap = Ctx.GetCameraRigSnapshot();
                    Ctx.ExpectTrue((Snap.Focus - StartFocus).Size() < 0.5,
                                   FString::Printf(TEXT("PT-4: Edge-pan suppressed during orbit drag (drift=%.3f)"),
                                                   (Snap.Focus - StartFocus).Size()));
                    ReleaseAllMovementKeys(Ctx);
                    return EMurimPlaytestStatus::Passed;
                }
                break;
            default:
                return EMurimPlaytestStatus::Passed;
        }
        return EMurimPlaytestStatus::Running;
    }

private:
    FVector2D StartFocus = FVector2D::ZeroVector;
    double YawBeforeQE = 0.0;
    double YawBeforeDrag = 0.0;
};

// PT-5: Zoom & tilt limits + persistent tilt offset across zoom.
class FPt05ZoomAndTiltRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        FMurimCameraPoseSpec Pose;
        SetCleanCameraAndWorld(Ctx, Pose, 8000, Murim::ESeason::Spring, Murim::EWeather::Clear, 0, 0, 1, 1,
                                           true, true);
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        switch (StepIndex)
        {
            case 0: // Zoom out to far limit (235,000)
                Ctx.InjectWheelNotches(-30.0f);
                AdvanceStep(1);
                break;
            case 1:
                if (StepElapsedS >= 1.2)
                {
                    const FMurimCameraRigSnapshot Snap = Ctx.GetCameraRigSnapshot();
                    Ctx.ExpectNear(Snap.ArmCm, 235000.0, 5.0, TEXT("PT-5: Far limit ArmCm == 235000"));
                    Ctx.ExpectNear(Snap.AutoPitchDeg, 68.0, 0.1, TEXT("PT-5: Far AutoPitch == 68.0"));
                    LastAutoPitch = Snap.AutoPitchDeg;
                    ZoomStepCount = 0;
                    AdvanceStep(2);
                }
                break;
            case 2: // Step zoom in notch-by-notch verifying monotonic AutoPitch down to 45.0
                if (ZoomStepCount < 22)
                {
                    Ctx.InjectWheelNotches(1.0f);
                    ++ZoomStepCount;
                    AdvanceStep(3);
                }
                else
                {
                    AdvanceStep(4);
                }
                break;
            case 3:
                if (StepElapsedS >= 0.08)
                {
                    const FMurimCameraRigSnapshot Snap = Ctx.GetCameraRigSnapshot();
                    Ctx.ExpectTrue(Snap.AutoPitchDeg <= LastAutoPitch + 1e-4,
                                   TEXT("PT-5: AutoPitch decreases monotonically zooming in"));
                    LastAutoPitch = Snap.AutoPitchDeg;
                    AdvanceStep(2);
                }
                break;
            case 4: // Wait settle at Closest (4000)
                if (StepElapsedS >= 0.8)
                {
                    const FMurimCameraRigSnapshot Snap = Ctx.GetCameraRigSnapshot();
                    Ctx.ExpectNear(Snap.ArmCm, 4000.0, 2.0, TEXT("PT-5: Near limit ArmCm == 4000"));
                    Ctx.ExpectNear(Snap.AutoPitchDeg, 45.0, 0.1, TEXT("PT-5: Near AutoPitch == 45.0"));
                    // Drag down past 12 deg clamp
                    Ctx.SetOrbitHeld(true);
                    Ctx.InjectOrbitRawMouseDelta(FVector2D(0.0, -300.0));
                    AdvanceStep(5);
                }
                break;
            case 5:
                if (StepFrames >= 2)
                {
                    const FMurimCameraRigSnapshot Snap = Ctx.GetCameraRigSnapshot();
                    Ctx.ExpectNear(Snap.PitchDeg, 12.0, 0.05, TEXT("PT-5: Pitch clamps strictly to 12 deg"));
                    SavedTiltOffset = Snap.TiltOffsetDeg;
                    // Zoom out 5 notches -> TiltOffsetDeg must persist
                    Ctx.SetOrbitHeld(false);
                    Ctx.InjectWheelNotches(-5.0f);
                    AdvanceStep(6);
                }
                break;
            case 6:
                if (StepElapsedS >= 0.7)
                {
                    const FMurimCameraRigSnapshot Snap = Ctx.GetCameraRigSnapshot();
                    Ctx.ExpectNear(Snap.TiltOffsetDeg, SavedTiltOffset, 0.05,
                                   TEXT("PT-5: TiltOffsetDeg persists across zoom"));
                    Ctx.ExpectTrue(Snap.PitchDeg >= 12.0 - 1e-3 && Snap.PitchDeg <= 80.0 + 1e-3,
                                   TEXT("PT-5: Pitch within [12, 80] after zoom"));
                    // Drag up past 80 deg clamp
                    Ctx.SetOrbitHeld(true);
                    Ctx.InjectOrbitRawMouseDelta(FVector2D(0.0, 500.0));
                    AdvanceStep(7);
                }
                break;
            case 7:
                if (StepFrames >= 2)
                {
                    const FMurimCameraRigSnapshot Snap = Ctx.GetCameraRigSnapshot();
                    Ctx.ExpectNear(Snap.PitchDeg, 80.0, 0.05, TEXT("PT-5: Pitch clamps strictly to 80 deg"));
                    ReleaseAllMovementKeys(Ctx);
                    return EMurimPlaytestStatus::Passed;
                }
                break;
            default:
                return EMurimPlaytestStatus::Passed;
        }
        return EMurimPlaytestStatus::Running;
    }

private:
    double LastAutoPitch = 68.0;
    double SavedTiltOffset = 0.0;
    int32 ZoomStepCount = 0;
};

// PT-6: Closest 12 deg flight over slope/cliff/rocks + fixed-focus orbit/zoom near cliff.
class FPt06AboveTreetopsRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        FMurimCameraPoseSpec Pose;
        Pose.Focus = FVector2D(-22000.0, 0.0);
        Pose.YawDeg = 0.0;
        Pose.ArmCm = 4000.0;
        Pose.bUseTargetPitch = true;
        Pose.TargetPitchDeg = 12.0;
        SetCleanCameraAndWorld(Ctx, Pose, 8000, Murim::ESeason::Spring, Murim::EWeather::Clear, 0, 0, 1, 1,
                                           true, true);
        Violations = 0;
        MaxObservedFloorLift = 0.0;
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        const FMurimCameraRigSnapshot Snap = Ctx.GetCameraRigSnapshot();
        CheckFrameFloor(Ctx.GetWorld(), Snap);

        switch (StepIndex)
        {
            case 0: // Fly West up mountain slopes, cliffs, and rocks
                Ctx.InjectKeyInput(EKeys::A, true);
                Ctx.InjectKeyInput(EKeys::LeftShift, true);
                AdvanceStep(1);
                break;
            case 1:
                if (StepElapsedS >= 2.5)
                {
                    Ctx.InjectKeyInput(EKeys::A, false);
                    Ctx.InjectKeyInput(EKeys::LeftShift, false);
                    // Fly back East down onto flat meadow floor to verify CameraZ descends smoothly.
                    Ctx.InjectKeyInput(EKeys::D, true);
                    Ctx.InjectKeyInput(EKeys::LeftShift, true);
                    AdvanceStep(2);
                }
                break;
            case 2:
                if (StepElapsedS >= 2.5)
                {
                    Ctx.InjectKeyInput(EKeys::D, false);
                    Ctx.InjectKeyInput(EKeys::LeftShift, false);
                    ZBeforeDescend = Snap.CurrentCameraZ;
                    AdvanceStep(3);
                }
                break;
            case 3: // Settle 1.0s over flat floor
                if (StepElapsedS >= 1.0)
                {
                    Ctx.ExpectTrue(Snap.CurrentCameraZ <= ZBeforeDescend + 50.0,
                                   TEXT("PT-6: CameraZ descends smoothly after passing high obstacle"));
                    // Leg 2: fixed-focus orbit + zoom beside West cliff/rock slope
                    FMurimCameraPoseSpec CliffPose;
                    CliffPose.Focus = FVector2D(-20000.0, -45000.0);
                    CliffPose.YawDeg = 0.0;
                    CliffPose.ArmCm = 4000.0;
                    CliffPose.bUseTargetPitch = true;
                    CliffPose.TargetPitchDeg = 12.0;
                    SetCleanCameraAndWorld(Ctx, CliffPose, 8000, Murim::ESeason::Spring,
                                                       Murim::EWeather::Clear, 0, 0, 1, 1, true, true);
                    Ctx.SetOrbitHeld(true);
                    AdvanceStep(4);
                }
                break;
            case 4:
                Ctx.InjectOrbitRawMouseDelta(FVector2D(25.0, 0.0));
                if (StepFrames == 15)
                {
                    Ctx.InjectWheelNotches(-3.0f);
                }
                if (StepElapsedS >= 1.5)
                {
                    Ctx.SetOrbitHeld(false);
                    Ctx.ExpectTrue(Violations == 0,
                                   FString::Printf(TEXT("PT-6: Zero floor/treetop clearance violations (actual=%d)"),
                                                   Violations));
                    return EMurimPlaytestStatus::Passed;
                }
                break;
            default:
                return EMurimPlaytestStatus::Passed;
        }
        return EMurimPlaytestStatus::Running;
    }

private:
    void CheckFrameFloor(const UWorld* World, const FMurimCameraRigSnapshot& Snap)
    {
        if (Snap.CurrentCameraZ < Snap.LastFloorZ - 2.0)
        {
            ++Violations;
        }
        if (World)
        {
            FHitResult Hit;
            FCollisionQueryParams Params(SCENE_QUERY_STAT(PT06_CamGroundTrace), false);
            const FVector Start(Snap.CameraLocation.X, Snap.CameraLocation.Y, 100000.0);
            const FVector End(Snap.CameraLocation.X, Snap.CameraLocation.Y, -30000.0);
            if (World->LineTraceSingleByChannel(Hit, Start, End, ECC_MurimGround, Params))
            {
                const double CameraGroundZ = static_cast<double>(Hit.ImpactPoint.Z);
                if (Snap.CurrentCameraZ < CameraGroundZ + 2600.0 - 2.0)
                {
                    ++Violations;
                }
                MaxObservedFloorLift = FMath::Max(MaxObservedFloorLift, Snap.LastFloorZ - CameraGroundZ);
            }
        }
    }

    int32 Violations = 0;
    double MaxObservedFloorLift = 0.0;
    double ZBeforeDescend = 0.0;
};

// PT-7: Sight fade through dense forest grove.
class FPt07SightFadeRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        FVector2D TreeXY(-22000.0, 0.0);
        FVector2D FocusXY(-19500.0, 0.0);
        const bool bFound = FindDenseTreeClusterForSightFade(Ctx.GetWorld(), TreeXY, FocusXY);
        Ctx.ExpectTrue(bFound, TEXT("PT-7: Located dense tree cluster inside valley"));

        FMurimCameraPoseSpec Pose;
        Pose.Focus = FocusXY;
        Pose.YawDeg = 0.0;
        Pose.ArmCm = 5000.0;
        Pose.bUseTargetPitch = true;
        Pose.TargetPitchDeg = 20.0;
        SetCleanCameraAndWorld(Ctx, Pose, 8000, Murim::ESeason::Summer, Murim::EWeather::Clear, 0, 0, 1, 3,
                                           true, true);
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        if (StepFrames < 16 || StepElapsedS < 0.8)
        {
            return EMurimPlaytestStatus::Running;
        }

        const FMurimCameraRigSnapshot Snap = Ctx.GetCameraRigSnapshot();
        Ctx.ExpectTrue(FVector::Distance(Snap.SightStart, Snap.CameraLocation) <= 1.0,
                       TEXT("PT-7: SightStart == CameraLocation"));
        Ctx.ExpectTrue(FVector::Distance(Snap.SightEnd, Snap.FocusPoint) <= 1.0,
                       TEXT("PT-7: SightEnd == FocusPoint within 1 cm"));
        Ctx.ExpectTrue(FVector::Distance(Snap.MpcSightStart, Snap.SightStart) <= 1.0,
                       TEXT("PT-7: MPC SightStart synced"));
        Ctx.ExpectTrue(FVector::Distance(Snap.MpcSightEnd, Snap.SightEnd) <= 1.0,
                       TEXT("PT-7: MPC SightEnd synced"));
        Ctx.ExpectNear(Snap.MpcFadeInner, 600.0, 0.5, TEXT("PT-7: FadeInner == 600"));
        Ctx.ExpectNear(Snap.MpcFadeOuter, 1400.0, 0.5, TEXT("PT-7: FadeOuter == 1400"));
        Ctx.ExpectNear(Snap.MpcFadeMinOpacity, 0.2, 0.01, TEXT("PT-7: FadeMinOpacity == 0.2"));

        // Sample SceneDepth across central viewport band around FocusPoint.
        TArray<FLinearColor> DepthPx, NormPx;
        const double ExpectedDist = FVector::Distance(Snap.CameraLocation, Snap.FocusPoint);
        const bool bDepthCaptured = CaptureSmallSceneDepthAndNormal(
            Ctx.GetWorld(), Snap.CameraLocation, Snap.CameraRotation, 64, 70.0f, DepthPx, NormPx);
        Ctx.ExpectTrue(bDepthCaptured, TEXT("PT-7: SceneCapture2D depth/normal capture succeeded"));
        if (bDepthCaptured)
        {
            int32 UnobstructedCenterPixels = 0;
            int32 TotalCenterPixels = 0;
            for (int32 Y = 28; Y < 36; ++Y)
            {
                for (int32 X = 28; X < 36; ++X)
                {
                    ++TotalCenterPixels;
                    const float D = DepthPx[Y * 64 + X].R;
                    if (FMath::IsFinite(D) && D >= ExpectedDist * 0.75)
                    {
                        ++UnobstructedCenterPixels;
                    }
                }
            }
            Ctx.ExpectTrue(UnobstructedCenterPixels > TotalCenterPixels / 2,
                           FString::Printf(TEXT("PT-7: Center sightline band unobstructed by dithered canopy (%d/%d)"),
                                           UnobstructedCenterPixels, TotalCenterPixels));
        }

        return EMurimPlaytestStatus::Passed;
    }
};

// PT-8: Valley edge clamp across N/S/E/W + river gap + Farthest 12 deg horizon depth finite.
class FPt08ValleyEdgeRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        MaxBoundsObserved = 0.0;
        DirIdx = 0;
        SetupEdgeLeg(Ctx, 0);
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        const FMurimCameraRigSnapshot Snap = Ctx.GetCameraRigSnapshot();
        MaxBoundsObserved = FMath::Max(MaxBoundsObserved, Snap.BoundsValue);

        switch (StepIndex)
        {
            case 0: // Pan outward along each of 4 cardinal borders + river gap
            {
                if (StepElapsedS >= 1.5)
                {
                    ReleaseAllMovementKeys(Ctx);
                    Ctx.ExpectTrue(Snap.BoundsValue <= 1.0005,
                                   FString::Printf(TEXT("PT-8: Leg %d BoundsValue <= 1.0005 (actual=%.6f)"), DirIdx,
                                                   Snap.BoundsValue));
                    ++DirIdx;
                    if (DirIdx < 5)
                    {
                        SetupEdgeLeg(Ctx, DirIdx);
                    }
                    else
                    {
                        FMurimCameraPoseSpec HorizonPose;
                        HorizonPose.Focus = FVector2D(0.0, 0.0);
                        HorizonPose.YawDeg = 160.0;
                        HorizonPose.ArmCm = 235000.0;
                        HorizonPose.bUseTargetPitch = true;
                        HorizonPose.TargetPitchDeg = 12.0;
                        SetCleanCameraAndWorld(Ctx, HorizonPose, 8000, Murim::ESeason::Spring,
                                                           Murim::EWeather::Clear, 0, 0, 1, 1, true, true);
                        AdvanceStep(1);
                    }
                }
                break;
            }
            case 1:
            {
                if (StepFrames < 4)
                {
                    return EMurimPlaytestStatus::Running;
                }
                Ctx.ExpectTrue(MaxBoundsObserved <= 1.0005,
                               FString::Printf(TEXT("PT-8: Max BoundsValue across all boundaries <= 1.0005 (%.6f)"),
                                               MaxBoundsObserved));

                // Verify lower half / horizon rays see distant ranges / outer terrain (finite SceneDepth).
                TArray<FLinearColor> DepthPx, NormPx;
                const bool bDepthCaptured = CaptureSmallSceneDepthAndNormal(
                    Ctx.GetWorld(), Snap.CameraLocation, Snap.CameraRotation, 64, 70.0f, DepthPx, NormPx);
                Ctx.ExpectTrue(bDepthCaptured, TEXT("PT-8: SceneCapture2D depth/normal capture succeeded"));
                if (bDepthCaptured)
                {
                    int32 FiniteLowerHalf = 0;
                    for (int32 Y = 40; Y < 60; ++Y)
                    {
                        for (int32 X = 8; X < 56; ++X)
                        {
                            const float D = DepthPx[Y * 64 + X].R;
                            if (FMath::IsFinite(D) && D > 10.0f)
                            {
                                ++FiniteLowerHalf;
                            }
                        }
                    }
                    Ctx.ExpectTrue(FiniteLowerHalf > 800,
                                   FString::Printf(TEXT("PT-8: Farthest 12-deg horizon ground/ranges continuous (%d)"),
                                                   FiniteLowerHalf));
                }
                return EMurimPlaytestStatus::Passed;
            }
            default:
                return EMurimPlaytestStatus::Passed;
        }
        return EMurimPlaytestStatus::Running;
    }

private:
    static void SetupEdgeLeg(FMurimPlaytestContext& Ctx, int32 Leg)
    {
        FMurimCameraPoseSpec Pose;
        Pose.ArmCm = 120000.0;
        Pose.YawDeg = 0.0;
        FKey Key = EKeys::W;
        switch (Leg)
        {
            case 0: // North ridge
                Pose.Focus = FVector2D(65000.0, 0.0);
                Key = EKeys::W;
                break;
            case 1: // South ridge
                Pose.Focus = FVector2D(-65000.0, 0.0);
                Key = EKeys::S;
                break;
            case 2: // East ridge
                Pose.Focus = FVector2D(0.0, 45000.0);
                Key = EKeys::D;
                break;
            case 3: // West mountain crest
                Pose.Focus = FVector2D(0.0, -45000.0);
                Key = EKeys::A;
                break;
            default: // River gap exit (-77600, 35000)
                Pose.Focus = FVector2D(-72000.0, 32000.0);
                Pose.YawDeg = 155.0;
                Key = EKeys::W;
                break;
        }
        SetCleanCameraAndWorld(Ctx, Pose, 8000, Murim::ESeason::Spring, Murim::EWeather::Clear, 0, 0, 1, 1,
                                           true, true);
        Ctx.InjectKeyInput(EKeys::LeftShift, true);
        Ctx.InjectKeyInput(Key, true);
    }

    int32 DirIdx = 0;
    double MaxBoundsObserved = 0.0;
};

// PT-9: Home glide convergence and held-input latch (EC-7).
class FPt09HomeRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        FMurimCameraPoseSpec AwayPose;
        AwayPose.Focus = FVector2D(40000.0, -30000.0);
        AwayPose.YawDeg = 135.0;
        AwayPose.ArmCm = 120000.0;
        AwayPose.TiltOffsetDeg = -15.0;
        SetCleanCameraAndWorld(Ctx, AwayPose, 8000, Murim::ESeason::Spring, Murim::EWeather::Clear, 0, 0, 1, 1,
                                           true, true);
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        switch (StepIndex)
        {
            case 0:
                TapKey(Ctx, EKeys::Home);
                AdvanceStep(1);
                break;
            case 1:
                if (StepElapsedS >= 0.7)
                {
                    const FMurimCameraRigSnapshot Snap = Ctx.GetCameraRigSnapshot();
                    Ctx.ExpectNear(Snap.Focus.X, -22000.0, 5.0, TEXT("PT-9: First Home Focus.X"));
                    Ctx.ExpectNear(Snap.Focus.Y, 0.0, 5.0, TEXT("PT-9: First Home Focus.Y"));
                    Ctx.ExpectNear(Snap.YawDeg, 0.0, 0.1, TEXT("PT-9: First Home Yaw == 0"));
                    Ctx.ExpectNear(Snap.ArmCm, 30000.0, 5.0, TEXT("PT-9: First Home Arm == 30000"));
                    Ctx.ExpectNear(Snap.TiltOffsetDeg, 0.0, 0.1, TEXT("PT-9: First Home TiltOffset == 0"));
                    Ctx.ExpectTrue(Snap.PanVelocity.Size() < 1.0 && FMath::Abs(Snap.YawVelocity) < 0.1,
                                   TEXT("PT-9: First Home velocities zero"));

                    // Move away again, hold W + edge cursor, then press Home.
                    FMurimCameraPoseSpec AwayPose;
                    AwayPose.Focus = FVector2D(30000.0, 25000.0);
                    AwayPose.YawDeg = 210.0;
                    AwayPose.ArmCm = 90000.0;
                    AwayPose.TiltOffsetDeg = 10.0;
                    SetCleanCameraAndWorld(Ctx, AwayPose, 8000, Murim::ESeason::Spring, Murim::EWeather::Clear, 0, 0,
                                           1, 1, true, true);
                    Ctx.InjectKeyInput(EKeys::W, true);
                    Ctx.SetSimulatedCursorPosition(FVector2D(40.0, 2.0));
                    AdvanceStep(2);
                }
                break;
            case 2:
                if (StepFrames >= 3)
                {
                    TapKey(Ctx, EKeys::Home);
                    AdvanceStep(3);
                }
                break;
            case 3: // Wait 0.7s glide + 2.0s extra while W + edge remain held
                if (StepElapsedS >= 2.7)
                {
                    const FMurimCameraRigSnapshot Snap = Ctx.GetCameraRigSnapshot();
                    Ctx.ExpectNear(Snap.Focus.X, -22000.0, 5.0, TEXT("PT-9: Latched Home Focus.X at rest"));
                    Ctx.ExpectNear(Snap.Focus.Y, 0.0, 5.0, TEXT("PT-9: Latched Home Focus.Y at rest"));
                    Ctx.ExpectTrue(Snap.PanVelocity.Size() < 1.0, TEXT("PT-9: Latched Home PanVelocity == 0"));

                    // Release W and move cursor off edge -> wait 3 frames -> re-press W -> pans again.
                    Ctx.InjectKeyInput(EKeys::W, false);
                    CenterSimulatedCursor(Ctx);
                    AdvanceStep(4);
                }
                break;
            case 4:
                if (StepFrames >= 3)
                {
                    Ctx.InjectKeyInput(EKeys::W, true);
                    AdvanceStep(5);
                }
                break;
            case 5:
                if (StepElapsedS >= 0.35)
                {
                    const FMurimCameraRigSnapshot Snap = Ctx.GetCameraRigSnapshot();
                    Ctx.ExpectTrue(Snap.Focus.X > -21800.0,
                                   FString::Printf(TEXT("PT-9: Re-press W pans after release (X=%.1f)"), Snap.Focus.X));
                    ReleaseAllMovementKeys(Ctx);
                    return EMurimPlaytestStatus::Passed;
                }
                break;
            default:
                return EMurimPlaytestStatus::Passed;
        }
        return EMurimPlaytestStatus::Running;
    }
};
} // namespace MurimPlaytest

REGISTER_MURIM_PLAYTEST(TEXT("PT-1"), TEXT("Murim.Playtest.PT01_Launch"), EMurimPlaytestKind::Assert,
                        EMurimPlaytestPass::Pass1_Main, 1, true,
                        []() { return MakeShared<MurimPlaytest::FPt01LaunchRunner>(); });

REGISTER_MURIM_PLAYTEST(TEXT("PT-2"), TEXT("Murim.Playtest.PT02_UntouchedValley"), EMurimPlaytestKind::Capture,
                        EMurimPlaytestPass::Pass1_Main, 2, false,
                        []() { return MakeShared<MurimPlaytest::FPt02UntouchedValleyRunner>(); });

REGISTER_MURIM_PLAYTEST(TEXT("PT-3"), TEXT("Murim.Playtest.PT03_Pan"), EMurimPlaytestKind::Assert,
                        EMurimPlaytestPass::Pass1_Main, 10, false,
                        []() { return MakeShared<MurimPlaytest::FPt03PanRunner>(); });

REGISTER_MURIM_PLAYTEST(TEXT("PT-4"), TEXT("Murim.Playtest.PT04_Rotate"), EMurimPlaytestKind::Assert,
                        EMurimPlaytestPass::Pass1_Main, 11, false,
                        []() { return MakeShared<MurimPlaytest::FPt04RotateRunner>(); });

REGISTER_MURIM_PLAYTEST(TEXT("PT-5"), TEXT("Murim.Playtest.PT05_ZoomAndTilt"), EMurimPlaytestKind::Assert,
                        EMurimPlaytestPass::Pass1_Main, 12, false,
                        []() { return MakeShared<MurimPlaytest::FPt05ZoomAndTiltRunner>(); });

REGISTER_MURIM_PLAYTEST(TEXT("PT-6"), TEXT("Murim.Playtest.PT06_AboveTreetops"), EMurimPlaytestKind::Assert,
                        EMurimPlaytestPass::Pass1_Main, 13, false,
                        []() { return MakeShared<MurimPlaytest::FPt06AboveTreetopsRunner>(); });

REGISTER_MURIM_PLAYTEST(TEXT("PT-7"), TEXT("Murim.Playtest.PT07_SightFade"), EMurimPlaytestKind::Assert,
                        EMurimPlaytestPass::Pass1_Main, 14, false,
                        []() { return MakeShared<MurimPlaytest::FPt07SightFadeRunner>(); });

REGISTER_MURIM_PLAYTEST(TEXT("PT-8"), TEXT("Murim.Playtest.PT08_ValleyEdge"), EMurimPlaytestKind::Assert,
                        EMurimPlaytestPass::Pass1_Main, 15, false,
                        []() { return MakeShared<MurimPlaytest::FPt08ValleyEdgeRunner>(); });

REGISTER_MURIM_PLAYTEST(TEXT("PT-9"), TEXT("Murim.Playtest.PT09_Home"), EMurimPlaytestKind::Assert,
                        EMurimPlaytestPass::Pass1_Main, 16, false,
                        []() { return MakeShared<MurimPlaytest::FPt09HomeRunner>(); });

#endif // !UE_BUILD_SHIPPING
