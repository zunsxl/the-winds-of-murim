#pragma once

#include "CoreMinimal.h"

#if !UE_BUILD_SHIPPING
#include "Automation/MurimPlaytestHookSubsystem.h"

class FJsonObject;
class UMaterialInterface;
class UWorld;

using FMurimWallPerfSummary = UMurimPlaytestHookSubsystem::FMurimWallPerfSummary;

/**
 * Zero-allocation wall-clock frame time, hitch (>33ms), and bounded streaming memory accumulator.
 * Streaming totals are never capped; reservoir sampling keeps P50/P95/P99 unbiased across long soaks.
 */
struct MURIMGAME_API FMurimWallPerfAccum
{
	static constexpr int32 MaxWallSamples = 4096;
	static constexpr int32 MaxMemorySamples = 128;
	static constexpr double HitchThresholdMs = 33.0;
	static constexpr double MemorySampleIntervalSec = 5.0;
	static constexpr uint64 InitialReservoirSeed = 0x9E3779B97F4A7C15ULL;

	int32 WallFrameCount = 0;
	double TotalWallFrameMs = 0.0;
	int32 HitchCount33ms = 0;
	double PeakWallFrameMs = 0.0;
	double LastWallTickSec = -1.0;
	double StartWallSec = -1.0;
	double LastMemorySampleWallSec = -1.0;

	double WallFrameMsSamples[MaxWallSamples] = {};
	int32 StoredWallSampleCount = 0;
	uint64 ReservoirRngState = InitialReservoirSeed;

	UMurimPlaytestHookSubsystem::FMurimMemorySample MemorySamples[MaxMemorySamples] = {};
	int32 MemorySampleCount = 0;
	bool bHasMemoryBaseline = false;
	double MemoryBaselineMiB = 0.0;
	double MemoryEndMiB = 0.0;
	double MemoryPeakMiB = 0.0;
	double VramBaselineMiB = 0.0;
	double VramEndMiB = 0.0;

	void Reset();
	void ResetWallAnchor();
	void RecordWallTick(double NowWallSec);
	bool ShouldSampleMemory(double NowWallSec) const;
	void RecordMemorySample(double NowWallSec, const UMurimPlaytestHookSubsystem::FMurimMemorySample& Sample);
	FMurimWallPerfSummary BuildSummary() const;
};

/**
 * Zero-allocation live hero stuck-player and total-travel watchdog.
 */
struct MURIMGAME_API FMurimHeroWatchdog
{
	static constexpr double StuckWindowSec = 3.0;
	static constexpr double MinProgressCm = 15.0;

	bool bMoveInputHeld = false;
	bool bHasLastFeet = false;
	bool bHasAnchor = false;
	FVector LastFeetCm = FVector::ZeroVector;
	FVector AnchorFeetCm = FVector::ZeroVector;
	double AnchorSec = 0.0;
	double TotalTravelCm = 0.0;
	int32 StuckEventCount = 0;

	void Reset();
	void ResetAnchor();
	void NotifyTeleport();
	void SetMoveInputHeld(bool bHeld);
	/**
	 * Returns true when a new discrete stuck window triggers on this update. Takes the time of the game world: a busy
	 * machine can need seconds for a frame, and she does not move in between.
	 */
	bool Update(double NowSec, bool bHeroLiveInCity, const FVector& HeroFeetCm);
};

struct FMurimMaterialAuditResult
{
	static constexpr int32 MaxStoredEntries = 10;

	int32 AuditedComponentCount = 0;
	int32 AuditedSlotCount = 0;
	int32 MissingCount = 0;
	TArray<FString> MissingEntries;
};

namespace MurimPlaytestTelemetry
{
MURIMGAME_API bool ShouldSuppressCursorWarp(bool bScriptRunning, bool bRenderingOffScreen, bool bNoCursorWarpFlag);

MURIMGAME_API UMurimPlaytestHookSubsystem::FMurimMemorySample SampleCurrentProcessMemory(double AssetVramMiB,
                                                                                         double RenderTargetMiB);

MURIMGAME_API void AppendWallPerfSummaryToJson(FJsonObject& Target, const FMurimWallPerfSummary& Wall);

MURIMGAME_API const TCHAR* SessionStateToString(EMurimGameSessionState State);
MURIMGAME_API bool TryParseSessionStateName(const FString& RawName, EMurimGameSessionState& OutState);
MURIMGAME_API const TCHAR* PlayModeToString(EMurimPlayMode Mode);

MURIMGAME_API bool IsMissingOrDefaultMaterial(const UMaterialInterface* Material,
                                              const UMaterialInterface* DefaultSurfaceMaterial,
                                              FString& OutMaterialName);

MURIMGAME_API FString FormatSanitizedMaterialFinding(const FString& ActorName, const FString& ComponentName,
                                                     int32 SlotIndex, const FString& MaterialName);

MURIMGAME_API FMurimMaterialAuditResult AuditWorldMaterials(UWorld& World);

MURIMGAME_API FString BuildMaterialAuditJson(const FString& RunId, const FString& CheckId,
                                             const FMurimMaterialAuditResult& Result);
} // namespace MurimPlaytestTelemetry
#endif
