#pragma once

#include "CoreMinimal.h"

#if !UE_BUILD_SHIPPING

#include "Playtest/MurimPlaytestTypes.h"

struct MURIMGAME_API FMurimPerfSample
{
    double ElapsedSeconds = 0.0;
    double FrameMs = 0.0;
    double GameMs = 0.0;
    double RenderMs = 0.0;
    double GpuMs = 0.0;
    int32 DrawCalls = 0;
    int32 Primitives = 0;
    double PhysMemMiB = 0.0;
    double VramMiB = 0.0;
};

/**
 * Records per-frame CPU/GPU/draw/memory telemetry and exports CSV + summary JSON (§3.4.3).
 */
class MURIMGAME_API FMurimPlaytestTelemetry
{
public:
    void BeginRecording(const FString& InScenarioId, double InWarmupSeconds = 0.0);
    void RecordFrame(double DeltaWallSeconds);
    void StopRecording();

    bool IsRecording() const
    {
        return bRecording;
    }
    const TArray<FMurimPerfSample>& GetSamples() const
    {
        return Samples;
    }

    FMurimPerfSummary ComputeSummary() const;
    bool WriteCsvAndSummaryJson(const FString& MetricsDir, FString& OutCsvPath, FString& OutJsonPath,
                                FMurimPerfSummary& OutSummary) const;

private:
    FString ScenarioId;
    double WarmupSeconds = 0.0;
    double ElapsedSeconds = 0.0;
    bool bRecording = false;
    TArray<FMurimPerfSample> Samples;
};

#endif // !UE_BUILD_SHIPPING
