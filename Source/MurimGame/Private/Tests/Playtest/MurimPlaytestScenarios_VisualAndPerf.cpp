#include "Playtest/MurimPlaytestTypes.h"

#if !UE_BUILD_SHIPPING

#include "Tests/Playtest/MurimPlaytestHelpers.h"

namespace MurimPlaytest
{
// PT-27: All 24 ART-009 light scenes + Closest & Farthest distance captures.
class FPt27ArtReview24ScenesRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        SceneIndex = 0;
        ApplyScene(Ctx, SceneIndex);
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        const int32 TotalScenes = GetSceneCount();
        if (SceneIndex >= TotalScenes)
        {
            return EMurimPlaytestStatus::Passed;
        }

        const FArtSceneSpec& S = GetScenes()[SceneIndex];
        const double MinWaitS = (S.Weather == Murim::EWeather::Rain || S.Weather == Murim::EWeather::Snow) ? 0.5 : 0.05;
        if (StepElapsedS < MinWaitS || StepFrames < 4)
        {
            return EMurimPlaytestStatus::Running;
        }

        if (UMurimWorldSubsystem* WorldSub = Ctx.GetWorldSubsystem())
        {
            WorldSub->SetUserPausedForTest(true);
        }

        if (!BeginCapture(Ctx, S.CaptureName))
        {
            return EMurimPlaytestStatus::Failed;
        }
        return EMurimPlaytestStatus::Running;
    }

    virtual bool OnCaptureCompleted(FMurimPlaytestContext& Ctx, const FString& CaptureName) override
    {
        Ctx.ExpectTrue(CheckCapturePixelsNonUniformAndNoSkyWarning(Ctx.GetLastCapturedPixels()),
                       FString::Printf(TEXT("PT-27: %s renders cleanly without SkyDome warning glyphs"),
                                       *CaptureName));
        ++SceneIndex;
        if (SceneIndex < GetSceneCount())
        {
            ApplyScene(Ctx, SceneIndex);
        }
        return true;
    }

private:
    struct FArtSceneSpec
    {
        const TCHAR* CaptureName;
        Murim::ESeason Season;
        int32 TickOfDay;
        Murim::EWeather Weather;
        int32 WetPpm;
        int32 SnowPpm;
        FVector2D Focus;
        double ArmCm;
        bool bUseTargetPitch;
        double TargetPitchDeg;
    };

    static const TArray<FArtSceneSpec>& GetScenes()
    {
        static const TArray<FArtSceneSpec> Scenes = {
            // 16 Clear moods: 4 seasons x {Dawn 1000, Day 8000, Dusk 15000, Night 20000}
            {TEXT("PT-27_Spring_Dawn"), Murim::ESeason::Spring, 1000, Murim::EWeather::Clear, 0, 0,
             FVector2D(-22000.0, 0.0), 30000.0, false, 0.0},
            {TEXT("PT-27_Spring_Day"), Murim::ESeason::Spring, 8000, Murim::EWeather::Clear, 0, 0,
             FVector2D(-22000.0, 0.0), 30000.0, false, 0.0},
            {TEXT("PT-27_Spring_Dusk"), Murim::ESeason::Spring, 15000, Murim::EWeather::Clear, 0, 0,
             FVector2D(-22000.0, 0.0), 30000.0, false, 0.0},
            {TEXT("PT-27_Spring_Night"), Murim::ESeason::Spring, 20000, Murim::EWeather::Clear, 0, 0,
             FVector2D(-22000.0, 0.0), 30000.0, false, 0.0},

            {TEXT("PT-27_Summer_Dawn"), Murim::ESeason::Summer, 1000, Murim::EWeather::Clear, 0, 0,
             FVector2D(-22000.0, 0.0), 30000.0, false, 0.0},
            {TEXT("PT-27_Summer_Day"), Murim::ESeason::Summer, 8000, Murim::EWeather::Clear, 0, 0,
             FVector2D(-22000.0, 0.0), 30000.0, false, 0.0},
            {TEXT("PT-27_Summer_Dusk"), Murim::ESeason::Summer, 15000, Murim::EWeather::Clear, 0, 0,
             FVector2D(-22000.0, 0.0), 30000.0, false, 0.0},
            {TEXT("PT-27_Summer_Night"), Murim::ESeason::Summer, 20000, Murim::EWeather::Clear, 0, 0,
             FVector2D(-22000.0, 0.0), 30000.0, false, 0.0},

            {TEXT("PT-27_Autumn_Dawn"), Murim::ESeason::Autumn, 1000, Murim::EWeather::Clear, 0, 0,
             FVector2D(-22000.0, 0.0), 30000.0, false, 0.0},
            {TEXT("PT-27_Autumn_Day"), Murim::ESeason::Autumn, 8000, Murim::EWeather::Clear, 0, 0,
             FVector2D(-22000.0, 0.0), 30000.0, false, 0.0},
            {TEXT("PT-27_Autumn_Dusk"), Murim::ESeason::Autumn, 15000, Murim::EWeather::Clear, 0, 0,
             FVector2D(-22000.0, 0.0), 30000.0, false, 0.0},
            {TEXT("PT-27_Autumn_Night"), Murim::ESeason::Autumn, 20000, Murim::EWeather::Clear, 0, 0,
             FVector2D(-22000.0, 0.0), 30000.0, false, 0.0},

            {TEXT("PT-27_Winter_Dawn"), Murim::ESeason::Winter, 1000, Murim::EWeather::Clear, 0, 0,
             FVector2D(-22000.0, 0.0), 30000.0, false, 0.0},
            {TEXT("PT-27_Winter_Day"), Murim::ESeason::Winter, 8000, Murim::EWeather::Clear, 0, 0,
             FVector2D(-22000.0, 0.0), 30000.0, false, 0.0},
            {TEXT("PT-27_Winter_Dusk"), Murim::ESeason::Winter, 15000, Murim::EWeather::Clear, 0, 0,
             FVector2D(-22000.0, 0.0), 30000.0, false, 0.0},
            {TEXT("PT-27_Winter_Night"), Murim::ESeason::Winter, 20000, Murim::EWeather::Clear, 0, 0,
             FVector2D(-22000.0, 0.0), 30000.0, false, 0.0},

            // 8 Weather scenes: {Overcast, Rain, Mist, Snow} x {Day 8000, Night 20000}
            {TEXT("PT-27_Overcast_Day"), Murim::ESeason::Spring, 8000, Murim::EWeather::Overcast, 0, 0,
             FVector2D(-22000.0, 0.0), 30000.0, false, 0.0},
            {TEXT("PT-27_Overcast_Night"), Murim::ESeason::Spring, 20000, Murim::EWeather::Overcast, 0, 0,
             FVector2D(-22000.0, 0.0), 30000.0, false, 0.0},
            {TEXT("PT-27_Rain_Day"), Murim::ESeason::Spring, 8000, Murim::EWeather::Rain, 1000000, 0,
             FVector2D(-22000.0, 0.0), 30000.0, false, 0.0},
            {TEXT("PT-27_Rain_Night"), Murim::ESeason::Spring, 20000, Murim::EWeather::Rain, 1000000, 0,
             FVector2D(-22000.0, 0.0), 30000.0, false, 0.0},
            {TEXT("PT-27_Mist_Day"), Murim::ESeason::Spring, 8000, Murim::EWeather::Mist, 0, 0,
             FVector2D(-22000.0, 0.0), 30000.0, false, 0.0},
            {TEXT("PT-27_Mist_Night"), Murim::ESeason::Spring, 20000, Murim::EWeather::Mist, 0, 0,
             FVector2D(-22000.0, 0.0), 30000.0, false, 0.0},
            {TEXT("PT-27_Snow_Day"), Murim::ESeason::Winter, 8000, Murim::EWeather::Snow, 0, 1000000,
             FVector2D(-22000.0, 0.0), 30000.0, false, 0.0},
            {TEXT("PT-27_Snow_Night"), Murim::ESeason::Winter, 20000, Murim::EWeather::Snow, 0, 1000000,
             FVector2D(-22000.0, 0.0), 30000.0, false, 0.0},

            // Closest (4,000 cm, 12 deg) and Farthest (235,000 cm) distance captures
            {TEXT("PT-27_Closest"), Murim::ESeason::Spring, 8000, Murim::EWeather::Clear, 0, 0,
             FVector2D(-22000.0, 0.0), 4000.0, true, 12.0},
            {TEXT("PT-27_Farthest"), Murim::ESeason::Spring, 8000, Murim::EWeather::Clear, 0, 0,
             FVector2D(0.0, 0.0), 235000.0, false, 0.0},
        };
        return Scenes;
    }

    static int32 GetSceneCount()
    {
        return GetScenes().Num();
    }

    static void ApplyScene(FMurimPlaytestContext& Ctx, int32 Idx)
    {
        const FArtSceneSpec& S = GetScenes()[Idx];
        FMurimCameraPoseSpec Pose;
        Pose.Focus = S.Focus;
        Pose.YawDeg = 0.0;
        Pose.ArmCm = S.ArmCm;
        Pose.bUseTargetPitch = S.bUseTargetPitch;
        Pose.TargetPitchDeg = S.TargetPitchDeg;
        const bool bNeedParticles = (S.Weather == Murim::EWeather::Rain || S.Weather == Murim::EWeather::Snow);
        SetCleanCameraAndWorld(Ctx, Pose, S.TickOfDay, S.Season, S.Weather, S.WetPpm, S.SnowPpm, 1, 3,
                                           !bNeedParticles, true);
        if (bNeedParticles)
        {
            if (UMurimWorldSubsystem* WorldSub = Ctx.GetWorldSubsystem())
            {
                WorldSub->SelectSpeed(Murim::EClockSpeed::Ordinary);
            }
        }
    }

    int32 SceneIndex = 0;
};

// PT-28: Starting view Clear daylight (60 s) performance budget (§3.3.4).
class FPt28HomePerfRunner final : public FMurimStepPlaytestRunner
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
        switch (StepIndex)
        {
            case 0: // 3 s settle before 60 s telemetry recording
                if (StepElapsedS >= 3.0)
                {
                    Ctx.StartTelemetry(TEXT("PT-28"), 0.0);
                    AdvanceStep(1);
                }
                break;
            case 1:
                if (StepElapsedS >= 60.0)
                {
                    FMurimPerfSummary Summary;
                    Ctx.ExpectTrue(Ctx.StopTelemetryAndWrite(Summary), TEXT("PT-28: Wrote telemetry CSV and JSON"));
                    Ctx.AddInfo(FString::Printf(
                        TEXT("PT-28 telemetry: samples=%d avg_ms=%.3f p99_ms=%.3f avg_gpu_ms=%.3f avg_game_ms=%.3f"),
                        Summary.SampleCount, Summary.AvgMs, Summary.P99Ms, Summary.AvgGpuMs, Summary.AvgGameMs));

                    Ctx.ExpectTrue(Summary.SampleCount > 100, TEXT("PT-28: Sufficient telemetry samples recorded"));
                    Ctx.ExpectTrue(Summary.AvgMs <= 16.7,
                                   FString::Printf(TEXT("PT-28: AvgFrameMs <= 16.7 (actual=%.3f)"), Summary.AvgMs));
                    Ctx.ExpectTrue(Summary.P99Ms <= 22.0,
                                   FString::Printf(TEXT("PT-28: P99FrameMs <= 22.0 (actual=%.3f)"), Summary.P99Ms));
                    Ctx.ExpectTrue(Summary.AvgGpuMs <= 15.5,
                                   FString::Printf(TEXT("PT-28: AvgGpuMs <= 15.5 (actual=%.3f)"), Summary.AvgGpuMs));
                    Ctx.ExpectTrue(Summary.AvgGameMs <= 8.0,
                                   FString::Printf(TEXT("PT-28: AvgGameMs <= 8.0 (actual=%.3f)"), Summary.AvgGameMs));
                    return EMurimPlaytestStatus::Passed;
                }
                break;
            default:
                return EMurimPlaytestStatus::Passed;
        }
        return EMurimPlaytestStatus::Running;
    }
};

// PT-29: Farthest view (ArmCm = 235,000), Rain weather (60 s) performance budget (§3.3.4).
class FPt29FarthestRainPerfRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        FMurimCameraPoseSpec Pose;
        Pose.Focus = FVector2D(0.0, 0.0);
        Pose.YawDeg = 0.0;
        Pose.ArmCm = 235000.0;
        Pose.TiltOffsetDeg = 0.0;
        SetCleanCameraAndWorld(Ctx, Pose, 8000, Murim::ESeason::Spring, Murim::EWeather::Rain, 1000000, 0, 1,
                                           1, false, true);
        if (UMurimWorldSubsystem* WorldSub = Ctx.GetWorldSubsystem())
        {
            WorldSub->SelectSpeed(Murim::EClockSpeed::Ordinary);
        }
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        switch (StepIndex)
        {
            case 0: // 3 s settle for NS_Rain steady state before 60 s telemetry
                if (StepElapsedS >= 3.0)
                {
                    Ctx.StartTelemetry(TEXT("PT-29"), 0.0);
                    AdvanceStep(1);
                }
                break;
            case 1:
                if (StepElapsedS >= 60.0)
                {
                    FMurimPerfSummary Summary;
                    Ctx.ExpectTrue(Ctx.StopTelemetryAndWrite(Summary), TEXT("PT-29: Wrote telemetry CSV and JSON"));
                    Ctx.AddInfo(FString::Printf(
                        TEXT("PT-29 telemetry: samples=%d avg_ms=%.3f p99_ms=%.3f avg_gpu_ms=%.3f"),
                        Summary.SampleCount, Summary.AvgMs, Summary.P99Ms, Summary.AvgGpuMs));

                    Ctx.ExpectTrue(Summary.SampleCount > 100, TEXT("PT-29: Sufficient telemetry samples recorded"));
                    Ctx.ExpectTrue(Summary.AvgMs <= 22.0,
                                   FString::Printf(TEXT("PT-29: AvgFrameMs <= 22.0 (actual=%.3f)"), Summary.AvgMs));
                    Ctx.ExpectTrue(Summary.P99Ms <= 28.0,
                                   FString::Printf(TEXT("PT-29: P99FrameMs <= 28.0 (actual=%.3f)"), Summary.P99Ms));
                    Ctx.ExpectTrue(Summary.AvgGpuMs <= 20.5,
                                   FString::Printf(TEXT("PT-29: AvgGpuMs <= 20.5 (actual=%.3f)"), Summary.AvgGpuMs));
                    return EMurimPlaytestStatus::Passed;
                }
                break;
            default:
                return EMurimPlaytestStatus::Passed;
        }
        return EMurimPlaytestStatus::Running;
    }
};

// PT-30: 120 s dynamic sweep across all 4 quadrants & 4 seasons / 5 weathers (15 s warmup + 105 s measure).
class FPt30DynamicPerfRunner final : public FMurimStepPlaytestRunner
{
protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx) override
    {
        ResetCleanPlayingState(Ctx);
        SegmentIndex = -1;
        bHeldW = false;
        bHeldS = false;
        bHeldA = false;
        bHeldD = false;
        bHeldShift = false;
        bHeldE = false;

        const FDynamicSeg& Seg0 = GetSegments()[0];
        FMurimCameraPoseSpec Pose;
        Pose.Focus = Seg0.Focus;
        Pose.YawDeg = 0.0;
        Pose.ArmCm = Seg0.ArmCm;
        SetCleanCameraAndWorld(Ctx, Pose, 8000, Seg0.Season, Seg0.Weather, 0, 0, 1, 3, false, true);
        if (UMurimWorldSubsystem* WorldSub = Ctx.GetWorldSubsystem())
        {
            WorldSub->SelectSpeed(Murim::EClockSpeed::Fastest);
        }

        Ctx.StartTelemetry(TEXT("PT-30"), 15.0);
        SegmentIndex = 0;
    }

    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        (void)DeltaTime;
        const int32 TargetSeg = FMath::Clamp(FMath::FloorToInt32(StepElapsedS / 15.0), 0, 7);
        if (TargetSeg != SegmentIndex)
        {
            ApplySegment(Ctx, TargetSeg);
        }

        UpdateFlightInputs(Ctx, GetSegments()[SegmentIndex]);

        if (StepElapsedS >= 120.0)
        {
            ReleaseFlightKeys(Ctx);
            ReleaseAllMovementKeys(Ctx);
            FMurimPerfSummary Summary;
            Ctx.ExpectTrue(Ctx.StopTelemetryAndWrite(Summary), TEXT("PT-30: Wrote telemetry CSV and JSON"));
            Ctx.AddInfo(FString::Printf(
                TEXT("PT-30 telemetry: samples=%d hitches=%d peak_draws=%d mem_drift_mib=%.2f peak_vram_mib=%.2f"),
                Summary.SampleCount, Summary.HitchCount, Summary.PeakDraws, Summary.MemDriftMiB,
                Summary.PeakVramMiB));

            Ctx.ExpectTrue(Summary.SampleCount > 100, TEXT("PT-30: Sufficient post-warmup samples recorded"));
            Ctx.ExpectTrue(Summary.HitchCount == 0,
                           FString::Printf(TEXT("PT-30: 0 hitch frames > 50.0 ms after 15 s warmup (actual=%d)"),
                                           Summary.HitchCount));
            Ctx.ExpectTrue(Summary.PeakDraws <= 2500,
                           FString::Printf(TEXT("PT-30: PeakDrawCalls <= 2500 (actual=%d)"), Summary.PeakDraws));
            Ctx.ExpectTrue(Summary.MemDriftMiB <= 50.0,
                           FString::Printf(TEXT("PT-30: MemDriftMiB <= 50.0 (actual=%.2f)"), Summary.MemDriftMiB));
            Ctx.ExpectTrue(Summary.PeakVramMiB <= 5500.0,
                           FString::Printf(TEXT("PT-30: PeakVRAM <= 5500 MiB (actual=%.2f)"), Summary.PeakVramMiB));
            return EMurimPlaytestStatus::Passed;
        }
        return EMurimPlaytestStatus::Running;
    }

private:
    struct FDynamicSeg
    {
        FVector2D Focus;
        double ArmCm;
        Murim::ESeason Season;
        Murim::EWeather Weather;
    };

    static const TArray<FDynamicSeg>& GetSegments()
    {
        static const TArray<FDynamicSeg> Segs = {
            {FVector2D(25000.0, 20000.0), 4000.0, Murim::ESeason::Spring, Murim::EWeather::Clear},
            {FVector2D(25000.0, -20000.0), 30000.0, Murim::ESeason::Summer, Murim::EWeather::Overcast},
            {FVector2D(-25000.0, -20000.0), 235000.0, Murim::ESeason::Autumn, Murim::EWeather::Rain},
            {FVector2D(-25000.0, 20000.0), 30000.0, Murim::ESeason::Winter, Murim::EWeather::Snow},
            {FVector2D(30000.0, 25000.0), 4000.0, Murim::ESeason::Spring, Murim::EWeather::Mist},
            {FVector2D(30000.0, -25000.0), 235000.0, Murim::ESeason::Summer, Murim::EWeather::Rain},
            {FVector2D(-30000.0, -25000.0), 30000.0, Murim::ESeason::Autumn, Murim::EWeather::Overcast},
            {FVector2D(-30000.0, 25000.0), 4000.0, Murim::ESeason::Winter, Murim::EWeather::Clear},
        };
        return Segs;
    }

    static void SyncKeyHeld(FMurimPlaytestContext& Ctx, const FKey& Key, bool& bState, bool bDesired)
    {
        if (bState != bDesired)
        {
            bState = bDesired;
            Ctx.InjectKeyInput(Key, bDesired);
        }
    }

    void ReleaseFlightKeys(FMurimPlaytestContext& Ctx)
    {
        SyncKeyHeld(Ctx, EKeys::W, bHeldW, false);
        SyncKeyHeld(Ctx, EKeys::S, bHeldS, false);
        SyncKeyHeld(Ctx, EKeys::A, bHeldA, false);
        SyncKeyHeld(Ctx, EKeys::D, bHeldD, false);
        SyncKeyHeld(Ctx, EKeys::LeftShift, bHeldShift, false);
        SyncKeyHeld(Ctx, EKeys::E, bHeldE, false);
    }

    void ApplySegment(FMurimPlaytestContext& Ctx, int32 Seg)
    {
        SegmentIndex = Seg;
        const FDynamicSeg& S = GetSegments()[Seg % 8];
        if (UMurimWorldSubsystem* WorldSub = Ctx.GetWorldSubsystem())
        {
            const Murim::FCalendarDate CurDate = WorldSub->GetDate();
            if (CurDate.Season != S.Season)
            {
                WorldSub->DevSetTime(CurDate.Year, S.Season, 3, CurDate.TickOfDay);
            }
            WorldSub->DevSetWeather(S.Weather);
            WorldSub->SelectSpeed(Murim::EClockSpeed::Fastest);
        }
    }

    void UpdateFlightInputs(FMurimPlaytestContext& Ctx, const FDynamicSeg& Seg)
    {
        const FMurimCameraRigSnapshot Snap = Ctx.GetCameraRigSnapshot();
        const FVector2D DeltaWorld = Seg.Focus - Snap.Focus;
        const double Dist = DeltaWorld.Size();

        const double YawRad = FMath::DegreesToRadians(Snap.YawDeg);
        const FVector2D FwdDir(FMath::Cos(YawRad), FMath::Sin(YawRad));
        const FVector2D RightDir(-FMath::Sin(YawRad), FMath::Cos(YawRad));
        const double FwdComp = FVector2D::DotProduct(DeltaWorld, FwdDir);
        const double RightComp = FVector2D::DotProduct(DeltaWorld, RightDir);

        constexpr double ArriveThresholdCm = 3500.0;
        const bool bNeedW = (Dist > ArriveThresholdCm) && (FwdComp > 1500.0);
        const bool bNeedS = (Dist > ArriveThresholdCm) && (FwdComp < -1500.0);
        const bool bNeedD = (Dist > ArriveThresholdCm) && (RightComp > 1500.0);
        const bool bNeedA = (Dist > ArriveThresholdCm) && (RightComp < -1500.0);
        const bool bNeedShift = (Dist > 12000.0) && (Snap.ArmCm <= 60000.0);
        const bool bNeedOrbit = (Dist <= ArriveThresholdCm);

        SyncKeyHeld(Ctx, EKeys::W, bHeldW, bNeedW);
        SyncKeyHeld(Ctx, EKeys::S, bHeldS, bNeedS);
        SyncKeyHeld(Ctx, EKeys::D, bHeldD, bNeedD);
        SyncKeyHeld(Ctx, EKeys::A, bHeldA, bNeedA);
        SyncKeyHeld(Ctx, EKeys::LeftShift, bHeldShift, bNeedShift);
        SyncKeyHeld(Ctx, EKeys::E, bHeldE, bNeedOrbit);

        if ((StepFrames % 12) == 0)
        {
            if (Snap.ArmCm > Seg.ArmCm * 1.08)
            {
                Ctx.InjectWheelNotches(1.0f);
            }
            else if (Snap.ArmCm < Seg.ArmCm * 0.92)
            {
                Ctx.InjectWheelNotches(-1.0f);
            }
        }
    }

    int32 SegmentIndex = -1;
    bool bHeldW = false;
    bool bHeldS = false;
    bool bHeldA = false;
    bool bHeldD = false;
    bool bHeldShift = false;
    bool bHeldE = false;
};
} // namespace MurimPlaytest

REGISTER_MURIM_PLAYTEST(TEXT("PT-27"), TEXT("Murim.Playtest.PT27_ArtReview24Scenes"), EMurimPlaytestKind::Capture,
                        EMurimPlaytestPass::Pass1_Main, 35, false,
                        []() { return MakeShared<MurimPlaytest::FPt27ArtReview24ScenesRunner>(); });

// Order performance scenarios early in Pass 1 (right after PT-1 & PT-2, before thermal soak and 26 PNG captures).
REGISTER_MURIM_PLAYTEST(TEXT("PT-28"), TEXT("Murim.Playtest.PT28_HomePerf"), EMurimPlaytestKind::Measure,
                        EMurimPlaytestPass::Pass1_Main, 3, false,
                        []() { return MakeShared<MurimPlaytest::FPt28HomePerfRunner>(); });

REGISTER_MURIM_PLAYTEST(TEXT("PT-29"), TEXT("Murim.Playtest.PT29_FarthestRainPerf"), EMurimPlaytestKind::Measure,
                        EMurimPlaytestPass::Pass1_Main, 4, false,
                        []() { return MakeShared<MurimPlaytest::FPt29FarthestRainPerfRunner>(); });

REGISTER_MURIM_PLAYTEST(TEXT("PT-30"), TEXT("Murim.Playtest.PT30_DynamicPerf"), EMurimPlaytestKind::Measure,
                        EMurimPlaytestPass::Pass1_Main, 5, false,
                        []() { return MakeShared<MurimPlaytest::FPt30DynamicPerfRunner>(); });

#endif // !UE_BUILD_SHIPPING
