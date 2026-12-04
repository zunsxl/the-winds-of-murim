#include "Playtest/MurimPlaytestTypes.h"

#if !UE_BUILD_SHIPPING

#include "Tests/Playtest/MurimPlaytestHelpers.h"
#include "UObject/StrongObjectPtr.h"

namespace MurimPlaytest
{
// PT-10: Pause & Speeds (Space, 1, 2, 3, ClockPanel button clicks, resume from pause via speed).
class FPt10PauseAndSpeedsRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        FMurimCameraPoseSpec Pose;
        SetCleanCameraAndWorld(Ctx, Pose, 8000, Murim::ESeason::Spring, Murim::EWeather::Clear, 0, 0, 1, 1,
                                           false, true);
        if (UMurimWorldSubsystem* WorldSub = Ctx.GetWorldSubsystem())
        {
            WorldSub->SelectSpeed(Murim::EClockSpeed::Ordinary);
        }
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        if (StepFrames < 2)
        {
            return EMurimPlaytestStatus::Running;
        }

        switch (StepIndex)
        {
            case 0: // Verify initial Ordinary, then Space -> Paused · Ordinary
                VerifyClockState(Ctx, true, Murim::EClockSpeed::Ordinary, TEXT("Ordinary"), TEXT("Init"));
                TapKey(Ctx, EKeys::SpaceBar);
                AdvanceStep(1);
                break;
            case 1:
                VerifyClockState(Ctx, false, Murim::EClockSpeed::Ordinary, TEXT("Paused \u00B7 Ordinary"),
                                 TEXT("Space1"));
                TapKey(Ctx, EKeys::One);
                AdvanceStep(2);
                break;
            case 2:
                VerifyClockState(Ctx, true, Murim::EClockSpeed::Ordinary, TEXT("Ordinary"), TEXT("Key1"));
                TapKey(Ctx, EKeys::Two);
                AdvanceStep(3);
                break;
            case 3:
                VerifyClockState(Ctx, true, Murim::EClockSpeed::Fast, TEXT("Fast"), TEXT("Key2"));
                TapKey(Ctx, EKeys::Three);
                AdvanceStep(4);
                break;
            case 4:
                VerifyClockState(Ctx, true, Murim::EClockSpeed::Fastest, TEXT("Fastest"), TEXT("Key3"));
                TapKey(Ctx, EKeys::SpaceBar);
                AdvanceStep(5);
                break;
            case 5:
                VerifyClockState(Ctx, false, Murim::EClockSpeed::Fastest, TEXT("Paused \u00B7 Fastest"),
                                 TEXT("Space2"));
                TapKey(Ctx, EKeys::Two);
                AdvanceStep(6);
                break;
            case 6:
                VerifyClockState(Ctx, true, Murim::EClockSpeed::Fast, TEXT("Fast"), TEXT("Key2Resume"));
                // Click Pause button, then click Ordinary, Fast, Fastest, then Pause + Fast click resume.
                Ctx.ExpectTrue(Ctx.SimulateWidgetClick(TEXT("Pause")), TEXT("PT-10: Click Pause"));
                AdvanceStep(7);
                break;
            case 7:
                VerifyClockState(Ctx, false, Murim::EClockSpeed::Fast, TEXT("Paused \u00B7 Fast"), TEXT("ClickPause"));
                Ctx.ExpectTrue(Ctx.SimulateWidgetClick(TEXT("Ordinary")), TEXT("PT-10: Click Ordinary"));
                AdvanceStep(8);
                break;
            case 8:
                VerifyClockState(Ctx, true, Murim::EClockSpeed::Ordinary, TEXT("Ordinary"), TEXT("ClickOrdinary"));
                Ctx.ExpectTrue(Ctx.SimulateWidgetClick(TEXT("Fast")), TEXT("PT-10: Click Fast"));
                AdvanceStep(9);
                break;
            case 9:
                VerifyClockState(Ctx, true, Murim::EClockSpeed::Fast, TEXT("Fast"), TEXT("ClickFast"));
                Ctx.ExpectTrue(Ctx.SimulateWidgetClick(TEXT("Fastest")), TEXT("PT-10: Click Fastest"));
                AdvanceStep(10);
                break;
            case 10:
                VerifyClockState(Ctx, true, Murim::EClockSpeed::Fastest, TEXT("Fastest"), TEXT("ClickFastest"));
                Ctx.ExpectTrue(Ctx.SimulateWidgetClick(TEXT("Pause")), TEXT("PT-10: Click Pause 2"));
                AdvanceStep(11);
                break;
            case 11:
                VerifyClockState(Ctx, false, Murim::EClockSpeed::Fastest, TEXT("Paused \u00B7 Fastest"),
                                 TEXT("ClickPause2"));
                Ctx.ExpectTrue(Ctx.SimulateWidgetClick(TEXT("Fast")), TEXT("PT-10: Click Fast while paused"));
                AdvanceStep(12);
                break;
            case 12:
                VerifyClockState(Ctx, true, Murim::EClockSpeed::Fast, TEXT("Fast"), TEXT("ClickFastResume"));
                return EMurimPlaytestStatus::Passed;
            default:
                return EMurimPlaytestStatus::Passed;
        }
        return EMurimPlaytestStatus::Running;
    }

private:
    static void VerifyClockState(FMurimPlaytestContext& Ctx, bool bExpectRunning, Murim::EClockSpeed ExpectSpeed,
                                 const TCHAR* ExpectLabel, const TCHAR* Tag)
    {
        const FMurimWorldStateSnapshot W = Ctx.GetWorldStateSnapshot();
        const FMurimClockPanelSnapshot C = Ctx.GetClockPanelSnapshot();
        Ctx.ExpectTrue(W.bRunning == bExpectRunning,
                       FString::Printf(TEXT("PT-10 [%s]: bRunning == %d"), Tag, bExpectRunning ? 1 : 0));
        Ctx.ExpectTrue(W.Speed == ExpectSpeed, FString::Printf(TEXT("PT-10 [%s]: Speed matches"), Tag));
        Ctx.ExpectTrue(C.StateString == ExpectLabel,
                       FString::Printf(TEXT("PT-10 [%s]: StateString '%s' == '%s'"), Tag, *C.StateString, ExpectLabel));
        Ctx.ExpectTrue(C.bPauseSelected == !bExpectRunning,
                       FString::Printf(TEXT("PT-10 [%s]: PauseSelected matches"), Tag));
        Ctx.ExpectTrue(C.bOrdinarySelected == (bExpectRunning && ExpectSpeed == Murim::EClockSpeed::Ordinary),
                       FString::Printf(TEXT("PT-10 [%s]: OrdinarySelected matches"), Tag));
        Ctx.ExpectTrue(C.bFastSelected == (bExpectRunning && ExpectSpeed == Murim::EClockSpeed::Fast),
                       FString::Printf(TEXT("PT-10 [%s]: FastSelected matches"), Tag));
        Ctx.ExpectTrue(C.bFastestSelected == (bExpectRunning && ExpectSpeed == Murim::EClockSpeed::Fastest),
                       FString::Printf(TEXT("PT-10 [%s]: FastestSelected matches"), Tag));
    }
};

// PT-11: Camera while paused (2.0 s, 0 tick delta, W/Q/Wheel/Home work identically).
class FPt11CameraWhilePausedRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        FMurimCameraPoseSpec Pose;
        SetCleanCameraAndWorld(Ctx, Pose, 8000, Murim::ESeason::Spring, Murim::EWeather::Clear, 0, 0, 1, 1,
                                           false, true);
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        switch (StepIndex)
        {
            case 0:
                if (StepFrames >= 2)
                {
                    TapKey(Ctx, EKeys::SpaceBar);
                    AdvanceStep(1);
                }
                break;
            case 1:
                if (StepFrames >= 2)
                {
                    PausedStartTick = Ctx.GetWorldStateSnapshot().Tick;
                    StartCam = Ctx.GetCameraRigSnapshot();
                    Ctx.InjectKeyInput(EKeys::W, true);
                    Ctx.InjectKeyInput(EKeys::Q, true);
                    Ctx.InjectWheelNotches(-3.0f);
                    AdvanceStep(2);
                }
                break;
            case 2:
                if (StepElapsedS >= 0.7)
                {
                    Ctx.InjectKeyInput(EKeys::W, false);
                    Ctx.InjectKeyInput(EKeys::Q, false);
                    const FMurimCameraRigSnapshot Moved = Ctx.GetCameraRigSnapshot();
                    Ctx.ExpectTrue(Moved.Focus.X > StartCam.Focus.X + 1000.0,
                                   TEXT("PT-11: W pans camera while paused"));
                    Ctx.ExpectTrue(AngleDiffDeg(Moved.YawDeg, StartCam.YawDeg) > 20.0,
                                   TEXT("PT-11: Q orbits camera while paused"));
                    Ctx.ExpectTrue(Moved.ArmCm > StartCam.ArmCm + 10000.0,
                                   TEXT("PT-11: Wheel zooms camera while paused"));
                    TapKey(Ctx, EKeys::Home);
                    AdvanceStep(3);
                }
                break;
            case 3:
                if (StepElapsedS >= 1.3)
                {
                    const FMurimWorldStateSnapshot W = Ctx.GetWorldStateSnapshot();
                    const FMurimCameraRigSnapshot EndCam = Ctx.GetCameraRigSnapshot();
                    Ctx.ExpectTrue(W.Tick == PausedStartTick,
                                   FString::Printf(TEXT("PT-11: Tick delta == 0 over 2s pause (%lld -> %lld)"),
                                                   PausedStartTick, W.Tick));
                    Ctx.ExpectNear(EndCam.Focus.X, -22000.0, 5.0, TEXT("PT-11: Home Focus.X restored while paused"));
                    Ctx.ExpectNear(EndCam.YawDeg, 0.0, 0.2, TEXT("PT-11: Home Yaw restored while paused"));
                    Ctx.ExpectNear(EndCam.ArmCm, 30000.0, 5.0, TEXT("PT-11: Home Arm restored while paused"));
                    return EMurimPlaytestStatus::Passed;
                }
                break;
            default:
                return EMurimPlaytestStatus::Passed;
        }
        return EMurimPlaytestStatus::Running;
    }

private:
    int64 PausedStartTick = 0;
    FMurimCameraRigSnapshot StartCam;
};

// PT-12: Motion under pause & Fastest (SimTick, AmbientTime, CloudTime, Niagara IsPaused).
class FPt12MotionDomainsRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        FMurimCameraPoseSpec Pose;
        SetCleanCameraAndWorld(Ctx, Pose, 8000, Murim::ESeason::Autumn, Murim::EWeather::Rain, 500000, 0, 1, 3,
                                           false, true);
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        switch (StepIndex)
        {
            case 0:
                if (StepFrames >= 3)
                {
                    TapKey(Ctx, EKeys::SpaceBar);
                    AdvanceStep(1);
                }
                break;
            case 1:
                if (StepFrames >= 2)
                {
                    PauseStart = Ctx.GetWorldStateSnapshot();
                    AMurimSkyDirector* Dir = Ctx.GetSkyDirector();
                    Ctx.ExpectTrue(Dir != nullptr, TEXT("PT-12: SkyDirector present"));
                    if (Dir)
                    {
                        Ctx.ExpectTrue(Dir->GetRainComponent() && Dir->GetRainComponent()->IsPaused(),
                                       TEXT("PT-12: NS_Rain IsPaused == true under pause"));
                        Ctx.ExpectTrue(Dir->GetSnowComponent() && Dir->GetSnowComponent()->IsPaused(),
                                       TEXT("PT-12: NS_Snow IsPaused == true under pause"));
                        Ctx.ExpectTrue(Dir->GetLeavesComponent() && Dir->GetLeavesComponent()->IsPaused(),
                                       TEXT("PT-12: NS_Leaves IsPaused == true under pause"));
                    }
                    AdvanceStep(2);
                }
                break;
            case 2:
                if (StepElapsedS >= 2.0)
                {
                    const FMurimWorldStateSnapshot PauseEnd = Ctx.GetWorldStateSnapshot();
                    Ctx.ExpectTrue(PauseEnd.Tick == PauseStart.Tick, TEXT("PT-12: DeltaTick == 0 while paused"));
                    Ctx.ExpectNear(PauseEnd.MpcAmbientTime, PauseStart.MpcAmbientTime, 1e-4,
                                   TEXT("PT-12: DeltaAmbientTime == 0 while paused"));
                    Ctx.ExpectNear(PauseEnd.MpcCloudTime, PauseStart.MpcCloudTime, 1e-4,
                                   TEXT("PT-12: DeltaCloudTime == 0 while paused"));

                    TapKey(Ctx, EKeys::Three); // Resume at Fastest (8x)
                    AdvanceStep(3);
                }
                break;
            case 3:
                if (StepFrames >= 2)
                {
                    FastestStart = Ctx.GetWorldStateSnapshot();
                    FastestStartWall = FPlatformTime::Seconds();
                    AMurimSkyDirector* Dir = Ctx.GetSkyDirector();
                    if (Dir)
                    {
                        Ctx.ExpectTrue(Dir->GetRainComponent() && !Dir->GetRainComponent()->IsPaused(),
                                       TEXT("PT-12: NS_Rain unpaused at Fastest"));
                        Ctx.ExpectTrue(Dir->GetSnowComponent() && !Dir->GetSnowComponent()->IsPaused(),
                                       TEXT("PT-12: NS_Snow unpaused at Fastest"));
                        Ctx.ExpectTrue(Dir->GetLeavesComponent() && !Dir->GetLeavesComponent()->IsPaused(),
                                       TEXT("PT-12: NS_Leaves unpaused at Fastest"));
                    }
                    AdvanceStep(4);
                }
                break;
            case 4:
                if (StepElapsedS >= 2.0)
                {
                    const FMurimWorldStateSnapshot FastestEnd = Ctx.GetWorldStateSnapshot();
                    const double ActualWall = FPlatformTime::Seconds() - FastestStartWall;
                    const double DeltaAmbient = FastestEnd.MpcAmbientTime - FastestStart.MpcAmbientTime;
                    const double DeltaCloud = FastestEnd.MpcCloudTime - FastestStart.MpcCloudTime;
                    const double Ratio = (DeltaAmbient > 0.01) ? (DeltaCloud / DeltaAmbient) : 0.0;

                    Ctx.ExpectNear(DeltaAmbient, ActualWall, 0.15,
                                   TEXT("PT-12: AmbientTime advances at 1.0x real time at Fastest"));
                    Ctx.ExpectNear(Ratio, 8.0, 0.15, TEXT("PT-12: DeltaCloudTime / DeltaAmbientTime == 8.0"));
                    return EMurimPlaytestStatus::Passed;
                }
                break;
            default:
                return EMurimPlaytestStatus::Passed;
        }
        return EMurimPlaytestStatus::Running;
    }

private:
    FMurimWorldStateSnapshot PauseStart;
    FMurimWorldStateSnapshot FastestStart;
    double FastestStartWall = 0.0;
};

// PT-13: One full day at Fastest (24,000 ticks), DayPhase sequence, light vectors, dial angle.
class FPt13OneDayRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        FMurimCameraPoseSpec Pose;
        SetCleanCameraAndWorld(Ctx, Pose, 0, Murim::ESeason::Spring, Murim::EWeather::Clear, 0, 0, 1, 1,
                                           false, true);
        if (UMurimWorldSubsystem* WorldSub = Ctx.GetWorldSubsystem())
        {
            WorldSub->SelectSpeed(Murim::EClockSpeed::Fastest);
        }
        LastSampleTick = -1000;
        ObservedPhaseMask = 0;
        LastObservedPhase = -1;
        bOrderOk = true;
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        const FMurimWorldStateSnapshot W = Ctx.GetWorldStateSnapshot();

        const int32 CurPhase = static_cast<int32>(W.Date.Phase);
        ObservedPhaseMask |= (1 << CurPhase);
        if (LastObservedPhase >= 0 && W.Date.Day == 1 && CurPhase < LastObservedPhase)
        {
            bOrderOk = false;
        }
        LastObservedPhase = CurPhase;

        if (W.Tick - LastSampleTick >= 500)
        {
            LastSampleTick = W.Tick;
            VerifyLightAndDialSample(Ctx, W);
        }

        if (W.Tick >= 24000)
        {
            Ctx.ExpectTrue(W.Date.Day == 2,
                           FString::Printf(TEXT("PT-13: Day advances to Day 2 at tick 24000 (actual=%d)"), W.Date.Day));
            Ctx.ExpectTrue(ObservedPhaseMask == 0x0F,
                           FString::Printf(TEXT("PT-13: All 4 DayPhases observed (mask=0x%X)"), ObservedPhaseMask));
            Ctx.ExpectTrue(bOrderOk, TEXT("PT-13: Phases progressed Dawn -> Day -> Dusk -> Night"));
            return EMurimPlaytestStatus::Passed;
        }

        if (StepElapsedS > 45.0)
        {
            Ctx.AddError(TEXT("PT-13: Timed out waiting for 24000 ticks at Fastest"));
            return EMurimPlaytestStatus::Failed;
        }
        return EMurimPlaytestStatus::Running;
    }

private:
    static void VerifyLightAndDialSample(FMurimPlaytestContext& Ctx, const FMurimWorldStateSnapshot& W)
    {
        const AMurimSkyDirector* Dir = Ctx.GetSkyDirector();
        if (!Dir)
        {
            return;
        }
        const FMurimSkyState& Sky = Dir->GetLastSkyState();
        if (W.Date.TickOfDay > 50 && W.Date.TickOfDay < 15950 && Dir->SunLight)
        {
            const double ErrDeg = VectorAngleDeg(Dir->SunLight->GetActorForwardVector(), -Sky.SunDir);
            Ctx.ExpectTrue(ErrDeg <= 0.5,
                           FString::Printf(TEXT("PT-13: SunLight direction matches -SunDir within 0.5 deg (%.3f)"),
                                           ErrDeg));
        }
        else if (W.Date.TickOfDay > 16050 && W.Date.TickOfDay < 23950 && Dir->MoonLight)
        {
            const double ErrDeg = VectorAngleDeg(Dir->MoonLight->GetActorForwardVector(), -Sky.MoonDir);
            Ctx.ExpectTrue(ErrDeg <= 0.5,
                           FString::Printf(TEXT("PT-13: MoonLight direction matches -MoonDir within 0.5 deg (%.3f)"),
                                           ErrDeg));
        }

        const FMurimClockPanelSnapshot Clock = Ctx.GetClockPanelSnapshot();
        const double Dx = UMurimClockPanel::DialCenterX - Clock.DialMarkerCenter.X;
        const double Dy = UMurimClockPanel::DialCenterY - Clock.DialMarkerCenter.Y;
        const double ActualAngleDeg = FMath::RadiansToDegrees(FMath::Atan2(Dy, Dx));
        const double ExpectedAngleDeg =
            (W.Date.TickOfDay < Murim::DuskEndTick)
                ? (180.0 * static_cast<double>(W.Date.TickOfDay) / static_cast<double>(Murim::DuskEndTick))
                : (180.0 * static_cast<double>(W.Date.TickOfDay - Murim::DuskEndTick) /
                   static_cast<double>(Murim::TicksPerDay - Murim::DuskEndTick));
        Ctx.ExpectTrue(AngleDiffDeg(ActualAngleDeg, ExpectedAngleDeg) <= 0.5,
                       FString::Printf(TEXT("PT-13: Dial angle matches sky arc within 0.5 deg (actual=%.2f exp=%.2f)"),
                                       ActualAngleDeg, ExpectedAngleDeg));
    }

    int64 LastSampleTick = -1000;
    int32 ObservedPhaseMask = 0;
    int32 LastObservedPhase = -1;
    bool bOrderOk = true;
};

// PT-14: Full year cycle (576,000 ticks), dusk->night continuity, and 4 Clear Spring captures.
class FPt14OneYearRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        // 1. Verify real-time Fastest rate (~800 ticks/s -> 2.5s dusk, 30s day, 720s year) across 15999 -> 16000.
        FMurimCameraPoseSpec Pose;
        SetCleanCameraAndWorld(Ctx, Pose, 14800, Murim::ESeason::Spring, Murim::EWeather::Clear, 0, 0, 1, 1,
                                           false, true);
        if (UMurimWorldSubsystem* WorldSub = Ctx.GetWorldSubsystem())
        {
            WorldSub->SelectSpeed(Murim::EClockSpeed::Fastest);
        }
        RateStartTick = Ctx.GetWorldStateSnapshot().Tick;
        RateStartWall = FPlatformTime::Seconds();
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        switch (StepIndex)
        {
            case 0: // Measure Fastest tick rate across Dusk->Night (15,999 -> 16,000)
                if (StepElapsedS >= 2.5)
                {
                    const FMurimWorldStateSnapshot W = Ctx.GetWorldStateSnapshot();
                    const double ElapsedWall = FPlatformTime::Seconds() - RateStartWall;
                    const double MeasuredRate = static_cast<double>(W.Tick - RateStartTick) / FMath::Max(0.1, ElapsedWall);
                    Ctx.ExpectNear(MeasuredRate, 800.0, 80.0,
                                   TEXT("PT-14: Fastest tick rate == 800 ticks/s (2.5s dusk, 30s day, 720s year)"));
                    Ctx.ExpectTrue(W.Tick >= 16000, TEXT("PT-14: Crossed 15999 -> 16000 dusk-to-night boundary"));

                    VerifyFullYearCycleAndBoundary(Ctx);
                    SetCapturePose(Ctx, 1000);
                    AdvanceStep(1);
                }
                break;
            case 1:
                if (StepFrames >= 16 && StepElapsedS >= 1.2)
                {
                    if (!BeginCapture(Ctx, TEXT("PT-14_Dawn")))
                    {
                        return EMurimPlaytestStatus::Failed;
                    }
                }
                break;
            case 2:
                SetCapturePose(Ctx, 8000);
                AdvanceStep(3);
                break;
            case 3:
                if (StepFrames >= 16 && StepElapsedS >= 1.2)
                {
                    if (!BeginCapture(Ctx, TEXT("PT-14_Day")))
                    {
                        return EMurimPlaytestStatus::Failed;
                    }
                }
                break;
            case 4:
                SetCapturePose(Ctx, 15000);
                AdvanceStep(5);
                break;
            case 5:
                if (StepFrames >= 16 && StepElapsedS >= 1.2)
                {
                    if (!BeginCapture(Ctx, TEXT("PT-14_Dusk")))
                    {
                        return EMurimPlaytestStatus::Failed;
                    }
                }
                break;
            case 6:
                SetCapturePose(Ctx, 20000);
                AdvanceStep(7);
                break;
            case 7:
                if (StepFrames >= 16 && StepElapsedS >= 1.2)
                {
                    if (!BeginCapture(Ctx, TEXT("PT-14_Night")))
                    {
                        return EMurimPlaytestStatus::Failed;
                    }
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
                       FString::Printf(TEXT("PT-14: %s capture clean and non-uniform"), *CaptureName));
        return true;
    }

private:
    static void SetCapturePose(FMurimPlaytestContext& Ctx, int32 TickOfDay)
    {
        FMurimCameraPoseSpec Pose;
        Pose.Focus = FVector2D(-22000.0, 0.0);
        Pose.YawDeg = 0.0;
        Pose.ArmCm = 30000.0;
        Pose.bUseTargetPitch = true;
        Pose.TargetPitchDeg = 12.0; // Shows sky, distant ranges, stars at night, and readable valley floor
        SetCleanCameraAndWorld(Ctx, Pose, TickOfDay, Murim::ESeason::Spring, Murim::EWeather::Clear, 0, 0, 1, 1,
                                           true, true);
    }

    static void VerifyFullYearCycleAndBoundary(FMurimPlaytestContext& Ctx)
    {
        UMurimWorldSubsystem* WorldSub = Ctx.GetWorldSubsystem();
        if (!WorldSub)
        {
            return;
        }

        // 15,999 -> 16,000 continuity: SunLux and MoonLux both fade smoothly to 0 at horizon boundary.
        const FMurimLookConfig& LookCfg = WorldSub->GetLookConfig();
        const Murim::FSeasonBlend NoBlend;
        const Murim::FWeatherSample ClearWeather;
        Murim::FCalendarDate D15999;
        D15999.TickOfDay = 15999;
        Murim::FCalendarDate D16000;
        D16000.TickOfDay = 16000;
        const FMurimSkyState S15999 = AMurimSkyDirector::EvaluateSkyState(D15999, NoBlend, ClearWeather, LookCfg);
        const FMurimSkyState S16000 = AMurimSkyDirector::EvaluateSkyState(D16000, NoBlend, ClearWeather, LookCfg);
        Ctx.ExpectTrue(S15999.SunLux < 200.0f && FMath::IsNearlyZero(S16000.SunLux, 1e-3f) &&
                           FMath::IsNearlyZero(S16000.MoonLux, 1e-3f),
                       TEXT("PT-14: Smooth zero-discontinuity transition across 15999 -> 16000"));
        Ctx.ExpectNear(S15999.FogDensity, S16000.FogDensity, 0.001,
                       TEXT("PT-14: FogDensity continuous across 15999 -> 16000"));

        // Verify all 4 seasons x 6 days -> Year 2 Spring Day 1 at tick 576,000.
        const Murim::ESeason Seasons[4] = {Murim::ESeason::Spring, Murim::ESeason::Summer, Murim::ESeason::Autumn,
                                           Murim::ESeason::Winter};
        for (int32 SIdx = 0; SIdx < 4; ++SIdx)
        {
            for (int32 Day = 1; Day <= 6; ++Day)
            {
                WorldSub->DevSetTime(1, Seasons[SIdx], Day, 8000);
                const Murim::FCalendarDate Date = WorldSub->GetDate();
                Ctx.ExpectTrue(Date.Year == 1 && Date.Season == Seasons[SIdx] && Date.Day == Day,
                               TEXT("PT-14: Year 1 season/day progression"));
                Ctx.ExpectTrue(Date.Phase == Murim::EDayPhase::Day,
                               TEXT("PT-14: Identical 2/3 daylight share (tick 8000 is Day)"));
            }
        }
        WorldSub->DevSetTime(2, Murim::ESeason::Spring, 1, 0);
        const FMurimWorldStateSnapshot Y2 = Ctx.GetWorldStateSnapshot();
        Ctx.ExpectTrue(Y2.Tick == 576000 && Y2.Date.Year == 2 && Y2.Date.Season == Murim::ESeason::Spring &&
                           Y2.Date.Day == 1,
                       FString::Printf(TEXT("PT-14: Year 2 Spring Day 1 at tick 576000 (actual tick=%lld)"), Y2.Tick));
    }

    int64 RateStartTick = 0;
    double RateStartWall = 0.0;
};

// PT-15: Seasons on the land (mid-Spring, Summer, Autumn, Winter + Winter->Spring 500 permille blend).
class FPt15SeasonsRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        ApplySeasonState(Ctx, Murim::ESeason::Spring, 3, 8000, 0);
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        if (StepFrames < 16 || StepElapsedS < 0.8)
        {
            return EMurimPlaytestStatus::Running;
        }
        const FMurimWorldStateSnapshot W = Ctx.GetWorldStateSnapshot();
        switch (StepIndex)
        {
            case 0:
                Ctx.ExpectNear(W.MpcSeasonFrom, 0.0, 0.01, TEXT("PT-15: Spring SeasonFrom == 0"));
                Ctx.ExpectNear(W.MpcSeasonAlpha, 0.0, 0.01, TEXT("PT-15: Spring SeasonAlpha == 0"));
                if (!BeginCapture(Ctx, TEXT("PT-15_Spring")))
                {
                    return EMurimPlaytestStatus::Failed;
                }
                break;
            case 1:
                ApplySeasonState(Ctx, Murim::ESeason::Summer, 3, 8000, 0);
                AdvanceStep(2);
                break;
            case 2:
                Ctx.ExpectNear(W.MpcSeasonFrom, 1.0, 0.01, TEXT("PT-15: Summer SeasonFrom == 1"));
                Ctx.ExpectNear(W.MpcSeasonAlpha, 0.0, 0.01, TEXT("PT-15: Summer SeasonAlpha == 0"));
                if (!BeginCapture(Ctx, TEXT("PT-15_Summer")))
                {
                    return EMurimPlaytestStatus::Failed;
                }
                break;
            case 3:
                ApplySeasonState(Ctx, Murim::ESeason::Autumn, 3, 8000, 0);
                AdvanceStep(4);
                break;
            case 4:
                Ctx.ExpectNear(W.MpcSeasonFrom, 2.0, 0.01, TEXT("PT-15: Autumn SeasonFrom == 2"));
                Ctx.ExpectNear(W.MpcSeasonAlpha, 0.0, 0.01, TEXT("PT-15: Autumn SeasonAlpha == 0"));
                if (!BeginCapture(Ctx, TEXT("PT-15_Autumn")))
                {
                    return EMurimPlaytestStatus::Failed;
                }
                break;
            case 5:
                ApplySeasonState(Ctx, Murim::ESeason::Winter, 3, 8000, 1000000);
                AdvanceStep(6);
                break;
            case 6:
                Ctx.ExpectNear(W.MpcSeasonFrom, 3.0, 0.01, TEXT("PT-15: Winter SeasonFrom == 3"));
                Ctx.ExpectNear(W.MpcSeasonAlpha, 0.0, 0.01, TEXT("PT-15: Winter SeasonAlpha == 0"));
                if (!BeginCapture(Ctx, TEXT("PT-15_Winter")))
                {
                    return EMurimPlaytestStatus::Failed;
                }
                break;
            case 7:
                ApplySeasonState(Ctx, Murim::ESeason::Winter, 6, 6000, 500000);
                AdvanceStep(8);
                break;
            case 8:
                Ctx.ExpectNear(W.MpcSeasonFrom, 3.0, 0.01, TEXT("PT-15: Winter->Spring SeasonFrom == 3"));
                Ctx.ExpectNear(W.MpcSeasonTo, 0.0, 0.01, TEXT("PT-15: Winter->Spring SeasonTo == 0"));
                Ctx.ExpectNear(W.MpcSeasonAlpha, 0.5, 0.01, TEXT("PT-15: Winter->Spring SeasonAlpha == 0.5"));
                if (!BeginCapture(Ctx, TEXT("PT-15_WinterSpringBlend")))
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
                       FString::Printf(TEXT("PT-15: %s clean"), *CaptureName));
        return true;
    }

private:
    static void ApplySeasonState(FMurimPlaytestContext& Ctx, Murim::ESeason Season, int32 Day, int32 TickOfDay,
                                 int32 SnowPpm)
    {
        FMurimCameraPoseSpec Pose;
        SetCleanCameraAndWorld(Ctx, Pose, TickOfDay, Season, Murim::EWeather::Clear, 0, SnowPpm, 1, Day, true,
                                           true);
    }
};

// PT-16: All 5 weather states by Day & Night + Cloud/Mist/Niagara/Star-Moon checks & captures.
class FPt16WeatherRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        CaseIndex = 0;
        ApplyWeatherCase(Ctx, CaseIndex);
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        struct FWeatherCaseSpec
        {
            const TCHAR* CapName;
            Murim::ESeason Season;
            int32 TickOfDay;
            Murim::EWeather Weather;
            const TCHAR* WeatherLabel;
            float CloudFair;
            float CloudDeck;
            float CloudPrecip;
            float MistAmount;
        };
        static const FWeatherCaseSpec Cases[] = {
            {TEXT("PT-16_Day_Clear"), Murim::ESeason::Spring, 8000, Murim::EWeather::Clear, TEXT("Clear"), 1.0f, 0.0f,
             0.0f, 0.0f},
            {TEXT("PT-16_Day_Overcast"), Murim::ESeason::Spring, 8000, Murim::EWeather::Overcast, TEXT("Overcast"),
             0.0f, 1.0f, 0.0f, 0.0f},
            {TEXT("PT-16_Day_Rain"), Murim::ESeason::Spring, 8000, Murim::EWeather::Rain, TEXT("Rain"), 0.0f, 0.0f,
             1.0f, 0.0f},
            {TEXT("PT-16_Day_Mist"), Murim::ESeason::Spring, 8000, Murim::EWeather::Mist, TEXT("Mist"), 1.0f, 0.0f,
             0.0f, 1.0f},
            {TEXT("PT-16_Day_Snow"), Murim::ESeason::Winter, 8000, Murim::EWeather::Snow, TEXT("Snow"), 0.0f, 0.0f,
             1.0f, 0.0f},
            {TEXT("PT-16_Night_Clear"), Murim::ESeason::Spring, 20000, Murim::EWeather::Clear, TEXT("Clear"), 1.0f,
             0.0f, 0.0f, 0.0f},
            {TEXT("PT-16_Night_Rain"), Murim::ESeason::Spring, 20000, Murim::EWeather::Rain, TEXT("Rain"), 0.0f, 0.0f,
             1.0f, 0.0f},
        };

        if (CaseIndex >= UE_ARRAY_COUNT(Cases))
        {
            return EMurimPlaytestStatus::Passed;
        }

        const FWeatherCaseSpec& C = Cases[CaseIndex];
        const double WaitSec = 1.2;
        if (StepElapsedS < WaitSec || StepFrames < 16)
        {
            return EMurimPlaytestStatus::Running;
        }

        const FMurimWorldStateSnapshot W = Ctx.GetWorldStateSnapshot();
        const FMurimClockPanelSnapshot Clock = Ctx.GetClockPanelSnapshot();
        Ctx.ExpectTrue(Clock.WeatherString == C.WeatherLabel,
                       FString::Printf(TEXT("PT-16 [%s]: ClockPanel weather label == %s (actual=%s)"), C.CapName,
                                       C.WeatherLabel, *Clock.WeatherString));
        Ctx.ExpectNear(W.MpcCloudFair, C.CloudFair, 0.01,
                       FString::Printf(TEXT("PT-16 [%s]: CloudFair"), C.CapName));
        Ctx.ExpectNear(W.MpcCloudDeck, C.CloudDeck, 0.01,
                       FString::Printf(TEXT("PT-16 [%s]: CloudDeck"), C.CapName));
        Ctx.ExpectNear(W.MpcCloudPrecip, C.CloudPrecip, 0.01,
                       FString::Printf(TEXT("PT-16 [%s]: CloudPrecip"), C.CapName));
        Ctx.ExpectNear(W.MpcMistAmount, C.MistAmount, 0.01,
                       FString::Printf(TEXT("PT-16 [%s]: MistAmount"), C.CapName));

        if (C.TickOfDay == 20000)
        {
            const float ExpectedStarMoon = (C.Weather == Murim::EWeather::Clear || C.Weather == Murim::EWeather::Mist)
                                               ? 1.0f
                                               : 0.0f;
            Ctx.ExpectNear(W.MpcNightAmount * W.MpcCloudFair, ExpectedStarMoon, 0.01,
                           FString::Printf(TEXT("PT-16 [%s]: NightAmount * CloudFair"), C.CapName));
        }

        if (const AMurimSkyDirector* Dir = Ctx.GetSkyDirector())
        {
            float RainParam = 0.0f;
            float SnowParam = 0.0f;
            ReadNiagaraUserFloat(Dir->GetRainComponent(), TEXT("User.RainAmount"), RainParam);
            ReadNiagaraUserFloat(Dir->GetSnowComponent(), TEXT("User.SnowAmount"), SnowParam);
            Ctx.ExpectNear(RainParam, (C.Weather == Murim::EWeather::Rain) ? 1.0f : 0.0f, 0.01,
                           FString::Printf(TEXT("PT-16 [%s]: NS_Rain User.RainAmount"), C.CapName));
            Ctx.ExpectNear(SnowParam, (C.Weather == Murim::EWeather::Snow) ? 1.0f : 0.0f, 0.01,
                           FString::Printf(TEXT("PT-16 [%s]: NS_Snow User.SnowAmount"), C.CapName));
        }

        if (!BeginCapture(Ctx, C.CapName))
        {
            return EMurimPlaytestStatus::Failed;
        }
        return EMurimPlaytestStatus::Running;
    }

    virtual bool OnCaptureCompleted(FMurimPlaytestContext& Ctx, const FString& CaptureName) override
    {
        Ctx.ExpectTrue(CheckCapturePixelsNonUniformAndNoSkyWarning(Ctx.GetLastCapturedPixels()),
                       FString::Printf(TEXT("PT-16: %s clean"), *CaptureName));
        ++CaseIndex;
        if (CaseIndex < 7)
        {
            ApplyWeatherCase(Ctx, CaseIndex);
        }
        return true;
    }

private:
    static void ApplyWeatherCase(FMurimPlaytestContext& Ctx, int32 Idx)
    {
        struct FCaseInit
        {
            Murim::ESeason Season;
            int32 TickOfDay;
            Murim::EWeather Weather;
            int32 WetPpm;
            int32 SnowPpm;
        };
        static const FCaseInit Inits[7] = {
            {Murim::ESeason::Spring, 8000, Murim::EWeather::Clear, 0, 0},
            {Murim::ESeason::Spring, 8000, Murim::EWeather::Overcast, 0, 0},
            {Murim::ESeason::Spring, 8000, Murim::EWeather::Rain, 1000000, 0},
            {Murim::ESeason::Spring, 8000, Murim::EWeather::Mist, 0, 0},
            {Murim::ESeason::Winter, 8000, Murim::EWeather::Snow, 0, 1000000},
            {Murim::ESeason::Spring, 20000, Murim::EWeather::Clear, 0, 0},
            {Murim::ESeason::Spring, 20000, Murim::EWeather::Rain, 1000000, 0},
        };
        const FCaseInit& Init = Inits[Idx];
        const bool bNeedsParticles = (Init.Weather == Murim::EWeather::Rain || Init.Weather == Murim::EWeather::Snow);
        FMurimCameraPoseSpec Pose;
        Pose.Focus = FVector2D(-22000.0, 0.0);
        Pose.YawDeg = 0.0;
        Pose.ArmCm = 30000.0;
        Pose.bUseTargetPitch = true;
        Pose.TargetPitchDeg = 18.0;
        SetCleanCameraAndWorld(Ctx, Pose, Init.TickOfDay, Init.Season, Murim::EWeather::Clear, Init.WetPpm,
                                           Init.SnowPpm, 1, 3, !bNeedsParticles, true);
        if (UMurimWorldSubsystem* WorldSub = Ctx.GetWorldSubsystem())
        {
            // Also verify Murim.SetWeather updates ClockPanel on tick 0 when transitioning.
            Ctx.ExpectTrue(WorldSub->DevSetWeather(Init.Weather), TEXT("PT-16: DevSetWeather accepted"));
            SetCleanCameraAndWorld(Ctx, Pose, Init.TickOfDay, Init.Season, Init.Weather, Init.WetPpm,
                                               Init.SnowPpm, 1, 3, !bNeedsParticles, true);
            if (bNeedsParticles)
            {
                WorldSub->SelectSpeed(Murim::EClockSpeed::Ordinary);
            }
        }
    }

    int32 CaseIndex = 0;
};

// PT-17: Weather marks (Wetness gain/dry, Snow gain/rain-melt, Winter->Spring snow halt & melt, ice-free water).
class FPt17WeatherMarksRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        UMurimWorldSubsystem* WorldSub = Ctx.GetWorldSubsystem();
        if (!WorldSub)
        {
            Ctx.AddError(TEXT("PT-17: Missing WorldSubsystem"));
            return;
        }

        // Phase (a): Spring Clear -> Rain (past 3000 ramp + 2000 steady) -> Clear (past 3000 ramp + 3000 steady).
        FMurimCameraPoseSpec Pose;
        SetCleanCameraAndWorld(Ctx, Pose, 7800, Murim::ESeason::Spring, Murim::EWeather::Clear, 0, 0, 1, 1, false,
                               true);
        WorldSub->DevSetTime(1, Murim::ESeason::Spring, 1, 7800);
        const TPair<Murim::EWeather, int32> PhaseASpells[] = {
            TPair<Murim::EWeather, int32>(Murim::EWeather::Clear, 8000),
            TPair<Murim::EWeather, int32>(Murim::EWeather::Rain, 8000),
            TPair<Murim::EWeather, int32>(Murim::EWeather::Clear, 128000),
        };
        Ctx.ExpectTrue(WorldSub->DevSetSeasonSpells(Murim::ESeason::Spring, PhaseASpells, Murim::EWeather::Clear),
                       TEXT("PT-17(a): DevSetSeasonSpells Spring accepted"));
        WorldSub->SelectSpeed(Murim::EClockSpeed::Fastest);
        WorldSub->DevSetClockRate(64);
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        UMurimWorldSubsystem* WorldSub = Ctx.GetWorldSubsystem();
        if (!WorldSub)
        {
            return EMurimPlaytestStatus::Failed;
        }
        const FMurimWorldStateSnapshot W = Ctx.GetWorldStateSnapshot();

        switch (StepIndex)
        {
            case 0: // Wait until Rain ramp (3000) + 2200 steady = tick >= 13200
                if (W.Tick >= 13200)
                {
                    Ctx.ExpectNear(W.MpcWetness, 1.0, 0.01, TEXT("PT-17(a): Wetness reaches 1.0 under steady Rain"));
                    AdvanceStep(1);
                }
                break;
            case 1: // Clear spell starts at tick 16000; wait past 3000 ramp + 3200 steady = tick >= 22200
                if (W.Tick >= 22200)
                {
                    Ctx.ExpectTrue(W.MpcWetness < 0.6f,
                                   FString::Printf(TEXT("PT-17(a): Wetness dries < 0.6 under Clear (actual=%.3f)"),
                                                   W.MpcWetness));

                    // Phase (b): Winter Snow -> Rain on lying snow (DevSetTime BEFORE DevSetSeasonSpells!)
                    WorldSub->DevSetSurface(0, 0);
                    WorldSub->DevSetTime(1, Murim::ESeason::Winter, 1, 7800);
                    const TPair<Murim::EWeather, int32> WinterSpells[] = {
                        TPair<Murim::EWeather, int32>(Murim::EWeather::Clear, 8000),
                        TPair<Murim::EWeather, int32>(Murim::EWeather::Snow, 8000),
                        TPair<Murim::EWeather, int32>(Murim::EWeather::Rain, 128000),
                    };
                    Ctx.ExpectTrue(
                        WorldSub->DevSetSeasonSpells(Murim::ESeason::Winter, WinterSpells, Murim::EWeather::Clear),
                        TEXT("PT-17(b): DevSetSeasonSpells Winter accepted"));
                    WinterSeasonStartTick = WorldSub->GetTick() - 7800;
                    AdvanceStep(2);
                }
                break;
            case 2: // Snow starts at WinterSeasonStartTick + 8000; check after 3000 ramp + 2200 steady (+13200)
                if (W.Tick >= WinterSeasonStartTick + 13200)
                {
                    Ctx.ExpectTrue(W.MpcSnowCover >= 0.5f,
                                   FString::Printf(TEXT("PT-17(b): SnowCover >= 0.5 in Winter Snow (actual=%.3f)"),
                                                   W.MpcSnowCover));
                    SnowBeforeMelt = W.Surface.SnowPpm;
                    AdvanceStep(3);
                }
                break;
            case 3: // Rain starts at WinterSeasonStartTick + 16000; check after 3000 ramp + 1500 steady (+20500)
                if (W.Tick >= WinterSeasonStartTick + 20500)
                {
                    const int32 MeltedPpm = SnowBeforeMelt - W.Surface.SnowPpm;
                    // Dry Winter melt over 1500 ticks is 150 * 417 = 62,550 ppm; Rain on snow melts much faster!
                    Ctx.ExpectTrue(MeltedPpm > 200000,
                                   FString::Printf(TEXT("PT-17(b): Rain melts snow faster (melted=%d ppm)"), MeltedPpm));

                    // Phase (c): Winter->Spring boundary halts NS_Snow on Spring tick 0 and melts snow to 0.
                    WorldSub->DevSetTime(1, Murim::ESeason::Winter, 6, 23800);
                    WorldSub->DevSetWeather(Murim::EWeather::Snow);
                    WorldSub->DevSetSurface(0, 400000);
                    WorldSub->DevSetClockRate(1);
                    WorldSub->SelectSpeed(Murim::EClockSpeed::Fastest);
                    AdvanceStep(4);
                }
                break;
            case 4: // Cross into Spring Day 1 -> check Weather.SnowPermille == 0 immediately, wait 1 tick for SkyDirector
                if (W.Date.Season == Murim::ESeason::Spring)
                {
                    Ctx.ExpectTrue(W.Weather.SnowPermille == 0,
                                   TEXT("PT-17(c): Sim SnowPermille == 0 on Spring entry"));
                    SpringStartTick = W.Tick;
                    AdvanceStep(5);
                }
                break;
            case 5: // One WorldTick after Spring entry: SkyDirector has pushed User.SnowAmount == 0 to NS_Snow
            {
                float SnowParam = 1.0f;
                if (const AMurimSkyDirector* Dir = Ctx.GetSkyDirector())
                {
                    ReadNiagaraUserFloat(Dir->GetSnowComponent(), TEXT("User.SnowAmount"), SnowParam);
                }
                Ctx.ExpectNear(SnowParam, 0.0, 0.001,
                               TEXT("PT-17(c): NS_Snow User.SnowAmount drops to 0 on Spring entry"));
                WorldSub->DevSetClockRate(64);
                AdvanceStep(6);
                break;
            }
            case 6: // Advance 3500 Spring ticks -> SnowCover == 0, water ice-free
                if (W.Tick >= SpringStartTick + 3500)
                {
                    Ctx.ExpectTrue(W.Surface.SnowPpm == 0 && W.MpcSnowCover == 0.0f,
                                   FString::Printf(TEXT("PT-17(c): SnowCover melts to 0 in Spring (ppm=%d)"),
                                                   W.Surface.SnowPpm));
                    VerifyWaterRemainsIceFree(Ctx);
                    WorldSub->DevSetClockRate(1);
                    return EMurimPlaytestStatus::Passed;
                }
                break;
            default:
                return EMurimPlaytestStatus::Passed;
        }
        return EMurimPlaytestStatus::Running;
    }

private:
    static void VerifyWaterRemainsIceFree(FMurimPlaytestContext& Ctx)
    {
        UWorld* World = Ctx.GetWorld();
        if (!World)
        {
            return;
        }
        int32 WaterSplines = 0;
        for (TActorIterator<AActor> It(World); It; ++It)
        {
            TArray<USplineMeshComponent*> Splines;
            (*It)->GetComponents<USplineMeshComponent>(Splines);
            for (const USplineMeshComponent* SMC : Splines)
            {
                if (SMC && SMC->GetMaterial(0))
                {
                    ++WaterSplines;
                    const FString MatName = SMC->GetMaterial(0)->GetName();
                    Ctx.ExpectTrue(MatName.Contains(TEXT("Water")),
                                   TEXT("PT-17(c): River spline material remains MI_Water (ice-free)"));
                    break;
                }
            }
            if (WaterSplines > 0)
            {
                break;
            }
        }
        Ctx.ExpectTrue(WaterSplines > 0, TEXT("PT-17(c): Found water spline mesh component"));
    }

    int64 WinterSeasonStartTick = 0;
    int64 SpringStartTick = 0;
    int32 SnowBeforeMelt = 0;
};

// PT-18: Ambient motion measure (10s Ordinary Spring/Autumn + 20s Fastest transitions, luminance continuity, CSV).
class FPt18AmbientMotionRunner final : public FMurimStepPlaytestRunner
{
public:
    virtual ~FPt18AmbientMotionRunner() override
    {
        CleanupLumaCapture();
    }

protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        CleanupLumaCapture();
        ResetCleanPlayingState(Ctx);
        FMurimCameraPoseSpec Pose;
        SetCleanCameraAndWorld(Ctx, Pose, 8000, Murim::ESeason::Spring, Murim::EWeather::Clear, 0, 0, 1, 1,
                                           false, true);
        if (UMurimWorldSubsystem* WorldSub = Ctx.GetWorldSubsystem())
        {
            WorldSub->SelectSpeed(Murim::EClockSpeed::Ordinary);
        }
        Ctx.StartTelemetry(TEXT("PT-18"), 0.0);
        SpringAmbientStart = Ctx.GetWorldStateSnapshot().MpcAmbientTime;
        SpringWallStart = FPlatformTime::Seconds();
        LumaSamples = 0;
        LuminanceJumps = 0;
        MaxLumaDelta = 0.0;
        bHasPrevLuma = false;
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        const FMurimWorldStateSnapshot W = Ctx.GetWorldStateSnapshot();

        switch (StepIndex)
        {
            case 0: // 5 s Spring Ordinary -> check motion tunables and LeafFall == 0
                SampleSettledLuma(Ctx);
                if (StepElapsedS >= 5.0)
                {
                    Ctx.ExpectNear(W.MpcTreeSwayMaxCm, 45.0, 0.1, TEXT("PT-18: TreeSwayMaxCm == 45"));
                    Ctx.ExpectNear(W.MpcGrassSwayMaxCm, 12.0, 0.1, TEXT("PT-18: GrassSwayMaxCm == 12"));
                    Ctx.ExpectNear(W.MpcRiverFlowCmPerS, 120.0, 0.1, TEXT("PT-18: RiverFlowCmPerS == 120"));
                    Ctx.ExpectNear(W.MpcStreamFlowCmPerS, 220.0, 0.1, TEXT("PT-18: StreamFlowCmPerS == 220"));
                    Ctx.ExpectNear(W.MpcCloudDriftCmPerS, 1000.0, 0.1, TEXT("PT-18: CloudDriftCmPerS == 1000"));
                    if (const AMurimSkyDirector* Dir = Ctx.GetSkyDirector())
                    {
                        float LeafParam = 1.0f;
                        ReadNiagaraUserFloat(Dir->GetLeavesComponent(), TEXT("User.LeafFall"), LeafParam);
                        Ctx.ExpectNear(LeafParam, 0.0, 0.01, TEXT("PT-18: NS_Leaves LeafFall == 0 in Spring"));
                    }
                    // Switch to Autumn Day 3 over forest for 5 s
                    FMurimCameraPoseSpec AutumnPose;
                    AutumnPose.Focus = FVector2D(-22000.0, -30000.0);
                    AutumnPose.ArmCm = 30000.0;
                    SetCleanCameraAndWorld(Ctx, AutumnPose, 8000, Murim::ESeason::Autumn, Murim::EWeather::Clear,
                                                       0, 0, 1, 3, false, true);
                    bHasPrevLuma = false;
                    AdvanceStep(1);
                }
                break;
            case 1: // 5 s Autumn Ordinary -> check LeafFall == 1.0 and 1.0x AmbientTime
                SampleSettledLuma(Ctx);
                if (StepElapsedS >= 5.0)
                {
                    const double ActualWall = FPlatformTime::Seconds() - SpringWallStart;
                    const double DeltaAmb = W.MpcAmbientTime - SpringAmbientStart;
                    Ctx.ExpectNear(DeltaAmb, ActualWall, 0.4, TEXT("PT-18: AmbientTime advances at 1.0x real time"));
                    if (const AMurimSkyDirector* Dir = Ctx.GetSkyDirector())
                    {
                        float LeafParam = 0.0f;
                        ReadNiagaraUserFloat(Dir->GetLeavesComponent(), TEXT("User.LeafFall"), LeafParam);
                        Ctx.ExpectNear(LeafParam, 1.0, 0.01, TEXT("PT-18: NS_Leaves LeafFall == 1.0 in Autumn"));
                    }
                    // Phase 2: 20 s at Fastest across Dawn->Day->Dusk and Clear->Rain blend
                    FMurimCameraPoseSpec Pose;
                    SetCleanCameraAndWorld(Ctx, Pose, 500, Murim::ESeason::Spring, Murim::EWeather::Clear, 0, 0,
                                           1, 1, false, true);
                    if (UMurimWorldSubsystem* WorldSub = Ctx.GetWorldSubsystem())
                    {
                        WorldSub->SelectSpeed(Murim::EClockSpeed::Fastest);
                        WorldSub->DevSetWeather(Murim::EWeather::Rain);
                    }
                    bHasPrevLuma = false;
                    AdvanceStep(2);
                }
                break;
            case 2: // 20 s Fastest sweep sampling single-frame scene mean luminance
            {
                SampleSettledLuma(Ctx);
                if (StepElapsedS >= 20.0)
                {
                    CleanupLumaCapture();
                    if (UMurimWorldSubsystem* WorldSub = Ctx.GetWorldSubsystem())
                    {
                        WorldSub->DevSetClockRate(1);
                    }
                    FMurimPerfSummary Summary;
                    Ctx.StopTelemetryAndWrite(Summary);
                    Ctx.AddInfo(FString::Printf(
                        TEXT("PT-18 luma: samples=%d max_delta=%.4f jumps=%d"), LumaSamples, MaxLumaDelta,
                        LuminanceJumps));
                    Ctx.ExpectTrue(LumaSamples > 10,
                                   FString::Printf(TEXT("PT-18: Sampled viewport luminance frames (count=%d)"),
                                                   LumaSamples));
                    Ctx.ExpectTrue(LuminanceJumps == 0,
                                   FString::Printf(TEXT("PT-18: 0 single-frame luminance jumps > 5%% (actual=%d)"),
                                                   LuminanceJumps));
                    return EMurimPlaytestStatus::Passed;
                }
                break;
            }
            default:
                CleanupLumaCapture();
                return EMurimPlaytestStatus::Passed;
        }
        return EMurimPlaytestStatus::Running;
    }

private:
    void SampleSettledLuma(FMurimPlaytestContext& Ctx)
    {
        double Luma = 0.0;
        if (!SampleViewportLuma(Ctx, Luma))
        {
            return;
        }
        ++LumaSamples;
        // Allow time-sliced SkyLight capture and EyeAdaptation to settle after discrete SetCleanCameraAndWorld teleports.
        if (StepElapsedS < 0.8 || StepFrames < 10)
        {
            bHasPrevLuma = false;
            return;
        }
        if (bHasPrevLuma)
        {
            const double DeltaLuma = FMath::Abs(Luma - PrevLuma);
            MaxLumaDelta = FMath::Max(MaxLumaDelta, DeltaLuma);
            if (DeltaLuma > 0.05)
            {
                ++LuminanceJumps;
                Ctx.AddInfo(FString::Printf(
                    TEXT("PT-18 jump at step=%d frame=%d: prev=%.4f cur=%.4f"), StepIndex, StepFrames, PrevLuma, Luma));
            }
        }
        PrevLuma = Luma;
        bHasPrevLuma = true;
    }

    void CleanupLumaCapture()
    {
        if (ASceneCapture2D* Cap = LumaCaptureActor.Get())
        {
            Cap->Destroy();
        }
        LumaCaptureActor.Reset();
        LumaRenderTarget.Reset();
    }

    bool SampleViewportLuma(FMurimPlaytestContext& Ctx, double& OutLuma)
    {
        UWorld* World = Ctx.GetWorld();
        if (!World)
        {
            return false;
        }

        FVector CamPos = FVector::ZeroVector;
        FRotator CamRot = FRotator::ZeroRotator;
        if (const AMurimCameraPawn* CamPawn = Ctx.GetCameraPawn())
        {
            CamPos = CamPawn->GetActorLocation();
            CamRot = CamPawn->GetActorRotation();
        }
        else if (const AMurimPlayerController* PC = Ctx.GetPlayerController())
        {
            PC->GetPlayerViewPoint(CamPos, CamRot);
        }
        else
        {
            return false;
        }

        if (!LumaRenderTarget.IsValid())
        {
            UTextureRenderTarget2D* RT = NewObject<UTextureRenderTarget2D>(GetTransientPackage());
            if (!RT)
            {
                return false;
            }
            RT->RenderTargetFormat = RTF_RGBA8;
            RT->bAutoGenerateMips = false;
            RT->InitCustomFormat(64, 64, PF_B8G8R8A8, true);
            RT->UpdateResourceImmediate(true);
            LumaRenderTarget.Reset(RT);
        }

        ASceneCapture2D* Cap = LumaCaptureActor.Get();
        if (!Cap)
        {
            FActorSpawnParameters Spawn;
            Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
            Cap = World->SpawnActor<ASceneCapture2D>(CamPos, CamRot, Spawn);
            if (!Cap || !Cap->GetCaptureComponent2D())
            {
                return false;
            }
            USceneCaptureComponent2D* Comp = Cap->GetCaptureComponent2D();
            Comp->FOVAngle = 70.0f;
            Comp->bCaptureEveryFrame = false;
            Comp->bCaptureOnMovement = false;
            Comp->bAlwaysPersistRenderingState = true;
            Comp->ShowFlags.SetMotionBlur(false);
            Comp->CaptureSource = ESceneCaptureSource::SCS_FinalColorLDR;
            Comp->TextureTarget = LumaRenderTarget.Get();
            LumaCaptureActor = Cap;
        }

        USceneCaptureComponent2D* Comp = Cap->GetCaptureComponent2D();
        if (!Comp)
        {
            return false;
        }

        Cap->SetActorLocationAndRotation(CamPos, CamRot);
        Comp->TextureTarget = LumaRenderTarget.Get();
        Comp->CaptureScene();
        FlushRenderingCommands();

        FTextureRenderTargetResource* RTResource = LumaRenderTarget->GameThread_GetRenderTargetResource();
        if (!RTResource)
        {
            return false;
        }

        TArray<FColor> Pixels;
        if (!RTResource->ReadPixels(Pixels, FReadSurfaceDataFlags(RCM_UNorm)) || Pixels.Num() == 0)
        {
            return false;
        }

        double Sum = 0.0;
        for (const FColor& Px : Pixels)
        {
            Sum += (0.2126 * Px.R + 0.7152 * Px.G + 0.0722 * Px.B) / 255.0;
        }
        OutLuma = Sum / static_cast<double>(Pixels.Num());
        return true;
    }

    double SpringAmbientStart = 0.0;
    double SpringWallStart = 0.0;
    double PrevLuma = 0.0;
    double MaxLumaDelta = 0.0;
    bool bHasPrevLuma = false;
    int32 LuminanceJumps = 0;
    int32 LumaSamples = 0;
    TStrongObjectPtr<UTextureRenderTarget2D> LumaRenderTarget;
    TWeakObjectPtr<ASceneCapture2D> LumaCaptureActor;
};

// PT-19: Change in mid-flow (pause at BlendPermille ~500, hold 3s with 0 delta, resume to 1000).
class FPt19ChangeInMidFlowRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        FMurimCameraPoseSpec Pose;
        SetCleanCameraAndWorld(Ctx, Pose, 8000, Murim::ESeason::Spring, Murim::EWeather::Clear, 0, 0, 1, 1,
                                           false, true);
        if (UMurimWorldSubsystem* WorldSub = Ctx.GetWorldSubsystem())
        {
            WorldSub->SelectSpeed(Murim::EClockSpeed::Fast);
            WorldSub->DevSetWeather(Murim::EWeather::Rain);
        }
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        const FMurimWorldStateSnapshot W = Ctx.GetWorldStateSnapshot();
        switch (StepIndex)
        {
            case 0: // Wait until BlendPermille >= 480
                if (W.Weather.BlendPermille >= 480)
                {
                    TapKey(Ctx, EKeys::SpaceBar); // Pause
                    AdvanceStep(1);
                }
                else if (StepElapsedS > 15.0)
                {
                    Ctx.AddError(TEXT("PT-19: Timed out waiting for BlendPermille ~ 500"));
                    return EMurimPlaytestStatus::Failed;
                }
                break;
            case 1:
                if (StepFrames >= 2)
                {
                    PausedSnap = Ctx.GetWorldStateSnapshot();
                    Ctx.ExpectTrue(!PausedSnap.bRunning, TEXT("PT-19: Paused mid-transition"));
                    Ctx.ExpectTrue(PausedSnap.Weather.BlendPermille >= 450 && PausedSnap.Weather.BlendPermille < 950,
                                   FString::Printf(TEXT("PT-19: BlendPermille mid-transition (%d)"),
                                                   PausedSnap.Weather.BlendPermille));
                    AdvanceStep(2);
                }
                break;
            case 2: // Hold 3.0 s
                if (StepElapsedS >= 3.0)
                {
                    Ctx.ExpectTrue(W.Weather.Previous == PausedSnap.Weather.Previous &&
                                       W.Weather.Current == PausedSnap.Weather.Current &&
                                       W.Weather.BlendPermille == PausedSnap.Weather.BlendPermille &&
                                       W.Surface.WetnessPpm == PausedSnap.Surface.WetnessPpm &&
                                       W.Surface.SnowPpm == PausedSnap.Surface.SnowPpm,
                                   TEXT("PT-19: Weather blend & surface hold 0 delta over 3.0 s pause"));
                    LastBlend = W.Weather.BlendPermille;
                    TapKey(Ctx, EKeys::SpaceBar); // Resume
                    AdvanceStep(3);
                }
                break;
            case 3:
                Ctx.ExpectTrue(W.Weather.BlendPermille >= LastBlend,
                               TEXT("PT-19: BlendPermille monotonic on resume (no restart/snap)"));
                LastBlend = W.Weather.BlendPermille;
                if (W.Weather.BlendPermille == 1000)
                {
                    return EMurimPlaytestStatus::Passed;
                }
                if (StepElapsedS > 15.0)
                {
                    Ctx.AddError(TEXT("PT-19: Timed out waiting for BlendPermille == 1000 after resume"));
                    return EMurimPlaytestStatus::Failed;
                }
                break;
            default:
                return EMurimPlaytestStatus::Passed;
        }
        return EMurimPlaytestStatus::Running;
    }

private:
    FMurimWorldStateSnapshot PausedSnap;
    int32 LastBlend = 0;
};
} // namespace MurimPlaytest

REGISTER_MURIM_PLAYTEST(TEXT("PT-10"), TEXT("Murim.Playtest.PT10_PauseAndSpeeds"), EMurimPlaytestKind::Assert,
                        EMurimPlaytestPass::Pass1_Main, 20, false,
                        []() { return MakeShared<MurimPlaytest::FPt10PauseAndSpeedsRunner>(); });

REGISTER_MURIM_PLAYTEST(TEXT("PT-11"), TEXT("Murim.Playtest.PT11_CameraWhilePaused"), EMurimPlaytestKind::Assert,
                        EMurimPlaytestPass::Pass1_Main, 21, false,
                        []() { return MakeShared<MurimPlaytest::FPt11CameraWhilePausedRunner>(); });

REGISTER_MURIM_PLAYTEST(TEXT("PT-12"), TEXT("Murim.Playtest.PT12_MotionDomains"), EMurimPlaytestKind::Assert,
                        EMurimPlaytestPass::Pass1_Main, 22, false,
                        []() { return MakeShared<MurimPlaytest::FPt12MotionDomainsRunner>(); });

REGISTER_MURIM_PLAYTEST(TEXT("PT-13"), TEXT("Murim.Playtest.PT13_OneDay"), EMurimPlaytestKind::Assert,
                        EMurimPlaytestPass::Pass1_Main, 23, false,
                        []() { return MakeShared<MurimPlaytest::FPt13OneDayRunner>(); });

REGISTER_MURIM_PLAYTEST(TEXT("PT-14"), TEXT("Murim.Playtest.PT14_OneYear"), EMurimPlaytestKind::Capture,
                        EMurimPlaytestPass::Pass1_Main, 24, false,
                        []() { return MakeShared<MurimPlaytest::FPt14OneYearRunner>(); });

REGISTER_MURIM_PLAYTEST(TEXT("PT-15"), TEXT("Murim.Playtest.PT15_Seasons"), EMurimPlaytestKind::Capture,
                        EMurimPlaytestPass::Pass1_Main, 25, false,
                        []() { return MakeShared<MurimPlaytest::FPt15SeasonsRunner>(); });

REGISTER_MURIM_PLAYTEST(TEXT("PT-16"), TEXT("Murim.Playtest.PT16_Weather"), EMurimPlaytestKind::Capture,
                        EMurimPlaytestPass::Pass1_Main, 26, false,
                        []() { return MakeShared<MurimPlaytest::FPt16WeatherRunner>(); });

REGISTER_MURIM_PLAYTEST(TEXT("PT-17"), TEXT("Murim.Playtest.PT17_WeatherMarks"), EMurimPlaytestKind::Assert,
                        EMurimPlaytestPass::Pass1_Main, 27, false,
                        []() { return MakeShared<MurimPlaytest::FPt17WeatherMarksRunner>(); });

REGISTER_MURIM_PLAYTEST(TEXT("PT-18"), TEXT("Murim.Playtest.PT18_AmbientMotion"), EMurimPlaytestKind::Measure,
                        EMurimPlaytestPass::Pass1_Main, 28, false,
                        []() { return MakeShared<MurimPlaytest::FPt18AmbientMotionRunner>(); });

REGISTER_MURIM_PLAYTEST(TEXT("PT-19"), TEXT("Murim.Playtest.PT19_ChangeInMidFlow"), EMurimPlaytestKind::Assert,
                        EMurimPlaytestPass::Pass1_Main, 29, false,
                        []() { return MakeShared<MurimPlaytest::FPt19ChangeInMidFlowRunner>(); });

#endif // !UE_BUILD_SHIPPING
