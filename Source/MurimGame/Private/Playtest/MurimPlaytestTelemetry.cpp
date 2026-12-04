#include "Playtest/MurimPlaytestTelemetry.h"

#if !UE_BUILD_SHIPPING

#include "CoreGlobals.h"
#include "DynamicRHI.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformMemory.h"
#include "HAL/PlatformTime.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "RHI.h"
#include "RHIStats.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"

void FMurimPlaytestTelemetry::BeginRecording(const FString& InScenarioId, double InWarmupSeconds)
{
    ScenarioId = InScenarioId;
    WarmupSeconds = FMath::Max(0.0, InWarmupSeconds);
    ElapsedSeconds = 0.0;
    Samples.Reset();
    bRecording = true;
}

void FMurimPlaytestTelemetry::RecordFrame(double DeltaWallSeconds)
{
    if (!bRecording)
    {
        return;
    }

    const double SafeDelta = (FMath::IsFinite(DeltaWallSeconds) && DeltaWallSeconds > 0.0) ? DeltaWallSeconds : 0.0;
    ElapsedSeconds += SafeDelta;

    FMurimPerfSample Sample;
    Sample.ElapsedSeconds = ElapsedSeconds;
    Sample.FrameMs = SafeDelta * 1000.0;
    Sample.GameMs = static_cast<double>(FPlatformTime::ToMilliseconds(GGameThreadTime));
    Sample.RenderMs = static_cast<double>(FPlatformTime::ToMilliseconds(GRenderThreadTime));
    Sample.GpuMs = static_cast<double>(FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles(0)));
    Sample.DrawCalls = GNumDrawCallsRHI[0];
    Sample.Primitives = GNumPrimitivesDrawnRHI[0];

    const FPlatformMemoryStats MemStats = FPlatformMemory::GetStats();
    Sample.PhysMemMiB = static_cast<double>(MemStats.UsedPhysical) / (1024.0 * 1024.0);

    double VramMiB = 0.0;
    if (GRHISupportsGPUUsage)
    {
        const FRHIGPUUsageFractions Usage = RHIGetGPUUsage(0);
        VramMiB = static_cast<double>(Usage.CurrentProcessMemoryUsage) / (1024.0 * 1024.0);
    }
    if (VramMiB <= 0.0 && GDynamicRHI)
    {
        FTextureMemoryStats TexStats;
        RHIGetTextureMemoryStats(TexStats);
        VramMiB = static_cast<double>(TexStats.StreamingMemorySize + TexStats.NonStreamingMemorySize) / (1024.0 * 1024.0);
    }
    Sample.VramMiB = VramMiB;

    Samples.Add(Sample);
}

void FMurimPlaytestTelemetry::StopRecording()
{
    bRecording = false;
}

namespace
{
TArray<const FMurimPerfSample*> CollectWindowSamples(const TArray<FMurimPerfSample>& Samples, double WarmupSeconds)
{
    TArray<const FMurimPerfSample*> WindowSamples;
    WindowSamples.Reserve(Samples.Num());
    for (const FMurimPerfSample& Sample : Samples)
    {
        if (Sample.ElapsedSeconds >= WarmupSeconds)
        {
            WindowSamples.Add(&Sample);
        }
    }
    if (WindowSamples.Num() == 0)
    {
        for (const FMurimPerfSample& Sample : Samples)
        {
            WindowSamples.Add(&Sample);
        }
    }
    return WindowSamples;
}

double ComputeP99Value(TArray<double>& FrameMsValues)
{
    FrameMsValues.Sort();
    const int32 P99Idx = FMath::Clamp(FMath::CeilToInt32(0.99 * static_cast<double>(FrameMsValues.Num())) - 1, 0,
                                      FrameMsValues.Num() - 1);
    return FrameMsValues[P99Idx];
}
} // namespace

FMurimPerfSummary FMurimPlaytestTelemetry::ComputeSummary() const
{
    FMurimPerfSummary Summary;
    Summary.ScenarioId = ScenarioId;
    Summary.WarmupSeconds = WarmupSeconds;
    if (Samples.Num() == 0)
    {
        return Summary;
    }

    const TArray<const FMurimPerfSample*> WindowSamples = CollectWindowSamples(Samples, WarmupSeconds);
    Summary.SampleCount = WindowSamples.Num();

    TArray<double> FrameMsValues;
    FrameMsValues.Reserve(WindowSamples.Num());
    double SumFrame = 0.0;
    double SumGame = 0.0;
    double SumRender = 0.0;
    double SumGpu = 0.0;

    for (const FMurimPerfSample* Sample : WindowSamples)
    {
        FrameMsValues.Add(Sample->FrameMs);
        SumFrame += Sample->FrameMs;
        SumGame += Sample->GameMs;
        SumRender += Sample->RenderMs;
        SumGpu += Sample->GpuMs;
        Summary.MaxMs = FMath::Max(Summary.MaxMs, Sample->FrameMs);
        Summary.HitchCount += (Sample->FrameMs > 50.0) ? 1 : 0;
        Summary.PeakDraws = FMath::Max(Summary.PeakDraws, Sample->DrawCalls);
        Summary.PeakVramMiB = FMath::Max(Summary.PeakVramMiB, Sample->VramMiB);
    }

    const double InvCount = 1.0 / static_cast<double>(WindowSamples.Num());
    Summary.AvgMs = SumFrame * InvCount;
    Summary.AvgGameMs = SumGame * InvCount;
    Summary.AvgRenderMs = SumRender * InvCount;
    Summary.AvgGpuMs = SumGpu * InvCount;
    Summary.P99Ms = ComputeP99Value(FrameMsValues);
    Summary.MemDriftMiB = WindowSamples.Last()->PhysMemMiB - WindowSamples[0]->PhysMemMiB;
    return Summary;
}

bool FMurimPlaytestTelemetry::WriteCsvAndSummaryJson(const FString& MetricsDir, FString& OutCsvPath,
                                                     FString& OutJsonPath, FMurimPerfSummary& OutSummary) const
{
    IFileManager::Get().MakeDirectory(*MetricsDir, true);

    const FString SafeId = ScenarioId.IsEmpty() ? TEXT("perf") : ScenarioId;
    OutCsvPath = FPaths::Combine(MetricsDir, FString::Printf(TEXT("%s.csv"), *SafeId));
    OutJsonPath = FPaths::Combine(MetricsDir, FString::Printf(TEXT("%s_summary.json"), *SafeId));
    OutSummary = ComputeSummary();

    FString CsvContent = TEXT("frame_ms,game_ms,render_ms,gpu_ms,draw_calls,primitives,phys_mem_mib,vram_mib\n");
    for (const FMurimPerfSample& Sample : Samples)
    {
        CsvContent += FString::Printf(TEXT("%.3f,%.3f,%.3f,%.3f,%d,%d,%.3f,%.3f\n"), Sample.FrameMs, Sample.GameMs,
                                      Sample.RenderMs, Sample.GpuMs, Sample.DrawCalls, Sample.Primitives,
                                      Sample.PhysMemMiB, Sample.VramMiB);
    }
    const bool bCsvOk = FFileHelper::SaveStringToFile(CsvContent, *OutCsvPath, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);

    TSharedRef<FJsonObject> RootObj = MakeShared<FJsonObject>();
    RootObj->SetStringField(TEXT("scenario_id"), OutSummary.ScenarioId);
    RootObj->SetNumberField(TEXT("sample_count"), OutSummary.SampleCount);
    RootObj->SetNumberField(TEXT("warmup_seconds"), OutSummary.WarmupSeconds);
    RootObj->SetNumberField(TEXT("avg_ms"), OutSummary.AvgMs);
    RootObj->SetNumberField(TEXT("p99_ms"), OutSummary.P99Ms);
    RootObj->SetNumberField(TEXT("max_ms"), OutSummary.MaxMs);
    RootObj->SetNumberField(TEXT("hitch_count"), OutSummary.HitchCount);
    RootObj->SetNumberField(TEXT("peak_draws"), OutSummary.PeakDraws);
    RootObj->SetNumberField(TEXT("mem_drift_mib"), OutSummary.MemDriftMiB);
    RootObj->SetNumberField(TEXT("peak_vram_mib"), OutSummary.PeakVramMiB);
    RootObj->SetNumberField(TEXT("avg_game_ms"), OutSummary.AvgGameMs);
    RootObj->SetNumberField(TEXT("avg_render_ms"), OutSummary.AvgRenderMs);
    RootObj->SetNumberField(TEXT("avg_gpu_ms"), OutSummary.AvgGpuMs);

    FString JsonStr;
    TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&JsonStr);
    const bool bSerialized = FJsonSerializer::Serialize(RootObj, Writer);
    const bool bJsonOk =
        bSerialized && FFileHelper::SaveStringToFile(JsonStr, *OutJsonPath, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);

    return bCsvOk && bJsonOk;
}

#endif // !UE_BUILD_SHIPPING
