#pragma once

#include "Core/MurimGameTypes.h"
#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Tickable.h"
#include "MurimPlaytestHookSubsystem.generated.h"

class AActor;
class AMurimGhostCamera;
class AMurimGameMode;
class AMurimPlayerController;
class FJsonObject;
class IConsoleObject;
class UMurimTimeWeatherSubsystem;
class USceneCaptureComponent2D;
class UTextureRenderTarget2D;
struct FMinimalViewInfo;

namespace Scalability
{
struct FQualityLevels;
}

#if !UE_BUILD_SHIPPING
struct FMurimPlaytestStep
{
	FString Op;
	FString Target;
	FString OutputName;
	int32 ResidentId = 0; // Optional subject of capture_screenshot
	int32 LookId = INDEX_NONE; // Required by resident_look
	double DurationSec = 0.0;
	int32 WaitFrames = 0;
	int32 Ticks = 0;
	int32 Year = 1;
	int32 Season = 0;
	int32 Day = 1;
	int32 TickInDay = 14400;
	int32 Speed = 1;
	bool bHasSpeed = false;
	int32 MaxRescues = 0;
	bool bHasMaxRescues = false;
	bool bFlag = false;
	bool bRequireGrounded = true;
	bool bHasMinValue = false;
	double X = -17200.0;
	double Y = -1800.0;
	double Z = 390.0;
	double YawDeg = 12.0;
	double PitchDeg = -4.0;
	int32 Forward = 0;
	int32 Right = 0;
	int32 Up = 0;
	float WheelNotches = 0.0f;
	float Sensitivity = 1.0f;
	float FlightSpeedCmPerSec = 600.0f;
	float RenderScalePct = 100.0f;
	float Sharpness = 0.35f;
	bool bHasFlightSpeed = false;
	bool bHasRenderScale = false;
	bool bHasSharpness = false;
	bool bInvertLookY = false;
	bool bHasInvertLookY = false;
	bool bAlt = false;
	bool bCtrl = false;
	int32 CustomHours = 1;
	int32 Width = 1920;
	int32 Height = 1080;
	double MinDelta = -1e12;
	double MaxDelta = 1e12;
	double ExpectedBlossomPetal = -1.0;
	double ExpectedSunlitMote = -1.0;
	double ExpectedFirefly = -1.0;
	double ExpectedWindGust = -1.0;
	double ExpectedValleyMist = -1.0;
	double ExpectedRain = -1.0;
	double ExpectedSnow = -1.0;
	double ExpectedAutumnLeaves = -1.0;
	double Tolerance = 0.05;
	FString TabName;
	FString Upscaler;
	FString ControlType;
	FString StateName;
	FString CursorState;
	FString RouteId;
	FString SubjectId;
	FString RequestedPreset;
	FString ExpectedEffectivePreset;
	FString ClipStem;
	FString ParityBoard;
	FString ParityBoardFile;
	int32 RecordFps = 60;
	int32 MaxFrames = 1800;
	double StepSpeedCmPerSec = 600.0;
	TArray<FVector> WaypointsCm;
};

DECLARE_DELEGATE_RetVal_OneParam(bool, FMurimPlaytestUiHook, const FMurimPlaytestStep&);
#endif

/**
 * Automated playtest driver and dev-override subsystem.
 * All hooks, console commands, CLI overrides, and script execution compile out in Shipping builds.
 */
UCLASS()
class MURIMGAME_API UMurimPlaytestHookSubsystem : public UGameInstanceSubsystem, public FTickableGameObject
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool IsTickable() const override;
	virtual bool IsTickableWhenPaused() const override
	{
		return true;
	}
	virtual bool IsTickableInEditor() const override
	{
		return false;
	}

	static bool AreDevHooksEnabledInBuild();

#if !UE_BUILD_SHIPPING
	struct FMurimMemorySample
	{
		double ElapsedWallSec = 0.0;
		double UsedPhysicalMiB = 0.0;
		double PeakUsedPhysicalMiB = 0.0;
		double UsedVirtualMiB = 0.0;
		double AssetVramMiB = 0.0;
		double RenderTargetMiB = 0.0;
	};

	struct FMurimWallPerfSummary
	{
		int32 WallFrameCount = 0;
		double WallDurationSec = 0.0;
		double MeanWallFrameMs = 0.0;
		double P50WallFrameMs = 0.0;
		double P95WallFrameMs = 0.0;
		double P99WallFrameMs = 0.0;
		double PeakWallFrameMs = 0.0;
		int32 HitchCount33ms = 0;
		double HitchesPerMinute = 0.0;
		double MemoryBaselineMiB = 0.0;
		double MemoryEndMiB = 0.0;
		double MemoryPeakMiB = 0.0;
		double MemoryNetGrowthPct = 0.0;
		double VramBaselineMiB = 0.0;
		double VramEndMiB = 0.0;
		double VramNetGrowthPct = 0.0;
		TArray<FMurimMemorySample> MemorySamples;
	};

	bool LoadPlaytestScriptFromFile(const FString& RelativeOrTestPath);
	bool LoadPlaytestBatchFromFile(const FString& BatchManifestPath);
	bool LoadPlaytestBatchList(const TArray<FString>& ScriptPaths);
	void SetUiHookHandler(FMurimPlaytestUiHook InHandler);
	void ClearUiHookHandler();

	struct FMurimPerfSummary
	{
		int32 FrameCount = 0;
		int32 ValidFrameSampleCount = 0;
		int32 ValidGpuSampleCount = 0;
		int32 ViewportWidth = 0;
		int32 ViewportHeight = 0;
		int32 BackbufferWidth = 0;
		int32 BackbufferHeight = 0;
		double ScreenPercentageActual = 100.0;
		FString ActiveUpscalerRenderer;
		double MeanFrameMs = 0.0;
		double P95FrameMs = 0.0;
		double PeakFrameMs = 0.0;
		double MeanGameThreadMs = 0.0;
		double MeanRenderThreadMs = 0.0;
		double MeanGpuMs = 0.0;
		int32 PeakDrawCalls = 0;
		double AssetVramMiB = 0.0;
		double PeakTextureVramMiB = 0.0;
		double PeakRenderTargetMiB = 0.0;
		double NaniteStreamingPoolMiB = 0.0;
		double RvtPoolAllocatedMiB = 0.0;
		double StaticMeshGeometryMiB = 0.0;
		double ResidencyOverlapExcludedMiB = 0.0;
		double TotalReportedAssetResidencyMiB = 0.0;
		FMurimWallPerfSummary Wall;
	};

	bool HasForcedSeed() const
	{
		return bHasForcedSeed;
	}
	uint64 GetForcedSeed() const
	{
		return ForcedSeed;
	}
	bool IsScriptRunning() const
	{
		return bScriptRunning;
	}
	bool DidScriptPass() const
	{
		return bScriptPassed;
	}
	int32 GetStepCount() const
	{
		return Steps.Num();
	}
	int32 GetRemainingBatchCount() const
	{
		return FMath::Max(0, BatchScriptQueue.Num() - BatchScriptIndex);
	}
	int32 GetCompletedBatchCount() const
	{
		return CompletedBatchScripts;
	}
	bool DidAllBatchScriptsPass() const
	{
		return bAllBatchScriptsPassed;
	}
	bool IsDeterministicCaptureEnabled() const
	{
		return bDeterministicCapture;
	}
	bool ShouldEnforceEpicPreset() const
	{
		return bEnforceEpicPreset;
	}
	int32 GetHeroStuckEventCount() const;
	int32 GetLastMissingMaterialCount() const;

	FString BuildSanitizedTelemetryJson(const FString& CheckId) const;
	bool WriteSanitizedJsonArtifact(const FString& Filename, const FString& JsonContent) const;

#if WITH_DEV_AUTOMATION_TESTS
	static int32 MatchGraphicsPresetForTest(const Scalability::FQualityLevels& Actual, float RenderScale,
	                                        float ScreenPercentage);
	static const TCHAR* CaptureMethodForTest(bool bUiOnly, bool bSceneCapture, bool bOffscreen);
	bool BuildCaptureMetaJsonForTest(const FString& PngPath, FIntPoint ExpectedSize, bool bOffscreenUiOnly,
	                                 FString& OutMetaJson) const;
	bool WriteCaptureMetaSidecarForTest(const FString& PngPath, FIntPoint ExpectedSize, bool bOffscreenUiOnly) const;
	FMurimPerfSummary BuildPerfSummaryForTest() const;
	void TriggerScreenshotCallbackForTest(const FString& OutPath, FIntPoint Size, const TArray<FColor>& InBitmap,
	                                      bool bWriteSidecar = false);
	bool SimulateScreenshotTimeoutForTest(const FString& OutPath, int32 TimeoutFrames, bool bHasViewport);
	void SeedDirtyCaptureWaitStateForTest();
	bool IsCaptureWaitStateCleanForTest() const;
#endif
#endif

private:
	// Cached offscreen render targets reused across frames (only allocated/used when !UE_BUILD_SHIPPING).
	// Declared at the top of private: outside #if !UE_BUILD_SHIPPING so UHT reflection stays valid
	// across all build targets and STRUCT_OFFSET remains < 256 bytes (before the 32 KiB perf accumulators).
	UPROPERTY(Transient)
	TObjectPtr<UTextureRenderTarget2D> CachedOffscreenSceneRT = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UTextureRenderTarget2D> CachedOffscreenUiRT = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<AActor> CachedOffscreenCaptureActor = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<USceneCaptureComponent2D> CachedOffscreenCaptureComp = nullptr;

#if !UE_BUILD_SHIPPING
	void ParseCommandLineFlags();
	void RegisterConsoleCommands();
	void UnregisterConsoleCommands();
	void ResetScriptRunState();
	void ResetWallPerfAnchors();
	void UpdateHeroWatchdog();
	bool AdvancePrePerfWaits();
	void AdvanceScript(float DeltaTime);
	bool AdvancePrecipitationSettleOrMotionPair();
	void RecordPerfSample(float DeltaTime);
	void ExecuteCurrentStep();
	bool ShouldWaitBeforeStep(const FMurimPlaytestStep& Step);
	bool ConsumeWaitStep(const FMurimPlaytestStep& Step);
	void UpdateCursorPreviewTracking(const FString& Op);
	bool DispatchStep(const FMurimPlaytestStep& Step);
	bool DispatchSessionStep(const FMurimPlaytestStep& Step, AMurimGameMode* GM);
	bool DispatchModalSessionStep(const FMurimPlaytestStep& Step, AMurimGameMode& GM);
	bool DispatchClockStep(const FMurimPlaytestStep& Step, UMurimTimeWeatherSubsystem* TW);
	void HandleForceWeatherStep(const FMurimPlaytestStep& Step, UMurimTimeWeatherSubsystem* TW);
	bool DispatchCameraStep(const FMurimPlaytestStep& Step, AMurimGhostCamera* GhostCamera);
	bool DispatchInputStep(const FMurimPlaytestStep& Step, AMurimPlayerController* PC);
	bool DispatchGlobalSettingsInputStep(const FMurimPlaytestStep& Step);
	bool DispatchControllerInputStep(const FMurimPlaytestStep& Step, AMurimPlayerController* PC);
	bool DispatchAssertStep(const FMurimPlaytestStep& Step, AMurimGameMode* GM, AMurimGhostCamera* GhostCamera,
	                        UMurimTimeWeatherSubsystem* TW);
	bool HandleAssertSessionStateStep(const FMurimPlaytestStep& Step, const AMurimGameMode* GM);
	bool HandleAssertHeroStep(const FMurimPlaytestStep& Step, const AMurimGameMode* GM);
	bool HandleAuditMaterialsStep(const FMurimPlaytestStep& Step);
	bool DispatchVfxAssertStep(const FMurimPlaytestStep& Step, const UMurimTimeWeatherSubsystem* TW);
	bool DispatchEvidenceStep(const FMurimPlaytestStep& Step, AMurimGhostCamera* GhostCamera,
	                          UMurimTimeWeatherSubsystem* TW);
	bool DispatchPerfControlStep(const FMurimPlaytestStep& Step);
	void HandleResetSoakBaselineStep();
	bool DispatchArtifactStep(const FMurimPlaytestStep& Step);
	bool AdvanceContinuousRecordingAndRoute(float DeltaTime, AMurimGhostCamera* GhostCamera,
	                                        UMurimTimeWeatherSubsystem* TW);
	bool CaptureContinuousRecordingFrame(const UMurimTimeWeatherSubsystem* TW);
	void FlushActiveRouteTraceArtifact(bool bCompleted) const;
	/** Diagnosis for the capture scripts: one named layer of the picture on or off, and a scale figure. */
	bool DispatchDiagnosticStep(const FMurimPlaytestStep& Step);
	bool HandleResidentStep(const FMurimPlaytestStep& Step);
	bool HandleMeasureAirStep(const FMurimPlaytestStep& Step);
	bool ShowDiagnosticLayer(const FString& Layer, bool bShow);
	bool PlaceScaleFigure(const FMurimPlaytestStep& Step);
	bool PlaceShadowStaff(const FMurimPlaytestStep& Step);
	/** Wait for shaders, pipelines and the city lighting data needed for the next frame. */
	bool WaitForRenderAssets();
	bool HandleFollowRouteStep(const FMurimPlaytestStep& Step);
	bool HandleProbeSubjectStep(const FMurimPlaytestStep& Step, const AMurimGhostCamera* GhostCamera,
	                            const UMurimTimeWeatherSubsystem* TW);
	bool HandleRecordBeginStep(const FMurimPlaytestStep& Step);
	bool FinishMotionPngQueue(bool bRecordEnd);
	bool HandleRecordEndStep(const FMurimPlaytestStep& Step, const UMurimTimeWeatherSubsystem* TW);
	bool HandleSampleContactStep(const FMurimPlaytestStep& Step, const UMurimTimeWeatherSubsystem* TW);
	bool HandleAuditCoverageStep(const FMurimPlaytestStep& Step, const UMurimTimeWeatherSubsystem* TW);
	/** Soak diagnostics: runs one exact allow-listed console command (memreport -full, rhi.DumpMemory, stat streaming). */
	bool HandleExecConsoleStep(const FMurimPlaytestStep& Step);
	FString AppendArtifactContextMetadata(FJsonObject& Root, const UMurimTimeWeatherSubsystem* TW) const;
	void TryCaptureCompanionPassTimeState(const FString& OutPath);
	bool TriggerCaptureToPath(const FString& OutPath, const FString& FailureTag);
	bool HandleCaptureMotionPair(const FMurimPlaytestStep& Step, const FString& OutDir, const FString& SafeName);
	void HandleSampleTelemetry(const FMurimPlaytestStep& Step);
	bool UpdateScreenshotWait();
	bool UpdateScreenshotWaitInternal(bool bHasViewport);
	bool RequestPlaytestScreenshot(const FString& OutPath, bool bWaitAfterCapture = true, bool bWriteSidecar = true);
	void HandleScreenshotCaptured(int32 InWidth, int32 InHeight, const TArray<FColor>& InBitmap);
	void SaveCapturedScreenshotPng(int32 InWidth, int32 InHeight, const TArray<FColor>& InBitmap, bool bWriteSidecar);
	void HandleMotionScreenshot(int32 Width, int32 Height, const TArray<FColor>& Pixels, bool bWriteSidecar);
	void RestoreDiagnosticOverrides();
	void FinishBatchOrAdvance(bool bAllPassed);
	void UnbindScreenshotDelegate();
	void ResetCaptureState();
	void ApplyCaptureCursorHidden(bool bHide);
	void RecordAssertionResult(const FString& Name, bool bPassed, const FString& Detail);
	void FinalizeScriptRun(bool bAllPassed);
	bool HasNextBatchScript() const;
	void ResetSessionForNextBatchScript();
	bool AdvanceToNextBatchScript();
	void InitializeDeterministicCaptureState();
	void SeedDeterministicCaptureRng() const;
	void ResetNiagaraDeterminism(bool bReinitializeActive) const;

	AMurimGameMode* ResolveGameMode() const;
	AMurimPlayerController* ResolvePlayerController() const;
	AMurimGhostCamera* ResolveGhostCamera() const;
	UMurimTimeWeatherSubsystem* ResolveTimeWeather() const;

	static constexpr int32 InitialWarmupFrames = 15;
	static constexpr int32 MinPostOverrideCaptureFrames = 6;
	static constexpr int32 MinPostCaptureWaitFrames = 4;
	static constexpr int32 MaxResolutionSettleFrames = 120;
	static constexpr int32 MinConsecutiveSettledFrames = 2;
	static constexpr int32 MaxScreenshotWaitFrames = 180;
	static constexpr int32 DeterministicCaptureSeed = 1337;

	bool bDevLogEnabled = false;
	bool bHasForcedSeed = false;
	bool bCursorHiddenForCapture = false;
	bool bScriptCursorHidden = true;
	bool bIsCaptureScript = false;
	bool bDeterministicCapture = false;
	bool bEnforceEpicPreset = false;
	bool bCaptureDeterminismInitialized = false;
	uint64 ForcedSeed = 20260101ULL;
	FString PlaytestOutDirRel = TEXT("PlaytestCaptures");
	FString PlaytestRunId = TEXT("local_run");
	FString ScriptCheckId;

	int32 ExpectedCaptureWidth = 1920;
	int32 ExpectedCaptureHeight = 1080;
	int32 ResolutionSettleWaitFrames = 0;
	int32 ConsecutiveSettledFrames = 0;
	FIntPoint LastObservedViewportSize = FIntPoint::ZeroValue;
	FIntPoint LastObservedBackbufferSize = FIntPoint::ZeroValue;
	bool bOffscreenSceneFallbackForCapture = false;
	bool bHasLastOffscreenCaptureState = false;
	FVector LastOffscreenCaptureLoc = FVector::ZeroVector;
	FRotator LastOffscreenCaptureRot = FRotator::ZeroRotator;
	bool bLastOffscreenLumenGi = false;
	bool bLastOffscreenLumenRefl = false;
	int32 LastOffscreenTickInDay = -1;
	int32 LastOffscreenWeather = -1;

	bool bScriptRunning = false;
	bool bScriptPassed = true;
	int32 CurrentStepIndex = 0;
	int32 RemainingWaitFrames = 0;
	double RemainingWaitSec = 0.0;
	struct FMurimPerfAccum
	{
		static constexpr int32 MaxPerfSamples = 4096;
		double TotalElapsedSec = 0.0;
		double TotalGameThreadMs = 0.0;
		double TotalRenderThreadMs = 0.0;
		double TotalGpuMs = 0.0;
		double PeakFrameMs = 0.0;
		int32 PeakDrawCalls = 0;
		int32 FrameCount = 0;
		int32 ValidFrameSampleCount = 0;
		int32 ValidGpuSampleCount = 0;
		double PeakTextureVramMiB = 0.0;
		double PeakNonStreamingVramMiB = 0.0;
		double PeakRenderTargetMiB = 0.0;
		double FrameMsSamples[MaxPerfSamples] = {};
		int32 StoredSampleCount = 0;
		int32 SampleWriteIndex = 0;
	};
	struct FMurimPerfWindowRecord
	{
		FString Name;
		int32 Season = 0;
		int32 Weather = 0;
		double FlightSpeedCmPerSec = 600.0;
		FMurimPerfSummary Summary;
	};
	struct FMurimResidencySnapshot
	{
		double RvtPoolAllocatedMiB = 0.0;
		double RenderTargetStatsMiB = 0.0;
		double NaniteStreamingPoolMiB = 0.0;
		double StaticMeshGeometryMiB = 0.0;
		double ResidencyOverlapExcludedMiB = 0.0;
	};
	FMurimResidencySnapshot QueryEngineResidencySnapshot(double PeakNonStreamingMiB, double PeakRtMiB) const;
	FMurimPerfSummary BuildPerfSummaryFromAccum(const FMurimPerfAccum& InAccum, int32 OverrideRtFrames = -1,
	                                            double OverrideRtSec = -1.0, bool bForActiveWindow = false) const;
	void PopulatePerfTimingAverages(const FMurimPerfAccum& InAccum, int32 OverrideRtFrames, double OverrideRtSec,
	                                FMurimPerfSummary& Out) const;
	FMurimPerfSummary BuildPerfSummary() const;
	void AppendSessionHeroAndAuditTelemetry(FJsonObject& Root) const;
	void AppendMaterialAuditFields(FJsonObject& Root) const;
	void BeginPerfWindow(const FString& WindowName);
	void EndPerfWindow();
	void QueryCurrentRenderDimensions(FIntPoint& OutViewport, FIntPoint& OutBackbuffer, double& OutScreenPct) const;
	bool EnsureCaptureResolutionSettled();
	UTextureRenderTarget2D* EnsureCachedOffscreenSceneRT(int32 TargetW, int32 TargetH);
	UTextureRenderTarget2D* EnsureCachedOffscreenUiRT(int32 TargetW, int32 TargetH);
	USceneCaptureComponent2D* EnsureCachedOffscreenCaptureComponent(UWorld* World, UTextureRenderTarget2D* SceneRT);
	void DestroyCachedOffscreenCaptureActor();
	bool RenderSceneViewOffscreen(UWorld* World, UTextureRenderTarget2D* SceneRT, const FMinimalViewInfo& CamView,
	                              int32 TargetW, int32 TargetH, TArray<FColor>& OutBitmap);
	bool CaptureSceneAndUiOffscreenToPng(const FString& OutPath, int32 TargetW, int32 TargetH,
	                                     bool bWriteSidecar = true);
	bool CaptureUiWidgetOffscreenToPng(const FString& OutPath, int32 TargetW, int32 TargetH);
	void AppendCaptureDimensions(FJsonObject& Root, int32 ExpectedW, int32 ExpectedH, bool bAuxiliary) const;
	void AppendCaptureOverridesAndExtras(FJsonObject& Root, const FString& CleanPngName, int32 ExpectedW,
	                                     int32 ExpectedH, bool bOffscreenUiOnly) const;
	bool WriteCaptureMetaSidecar(const FString& PngPath, int32 ExpectedW, int32 ExpectedH, bool bOffscreenUiOnly) const;
	bool BuildCaptureMetaJson(const FString& PngPath, int32 ExpectedW, int32 ExpectedH, bool bOffscreenUiOnly,
	                          FString& MetaJson) const;

	FMurimPerfAccum PerfAccum;
	bool bActivePerfWindow = false;
	FString ActivePerfWindowName;
	int32 ActiveWindowStartRtFrames = 0;
	double ActiveWindowStartRtSec = 0.0;
	FMurimPerfAccum ActiveWindowAccum;
	TArray<FMurimPerfWindowRecord> RecordedPerfWindows;
	mutable double CachedRvtPoolAllocatedMiB = 0.0;

	bool bWaitingForScreenshot = false;
	bool bScreenshotCallbackCompleted = false;
	bool bPendingScreenshotWriteSidecar = true;
	bool bMotionPairPendingWait = false;
	bool bMotionPairPendingSecondCapture = false;
	double PendingMotionPairDurationSec = 1.2;
	FString PendingMotionPairSecondPath;
	int32 ScreenshotTimeoutFrames = 0;
	int32 FramesSinceVisualOverride = 0;
	FString PendingScreenshotPath;
	FDelegateHandle ScreenshotCapturedHandle;
	TArray<FColor> WorkingBitmap;
	TArray64<uint8> WorkingPngBytes;

	TArray<FMurimPlaytestStep> Steps;
	TArray<FString> BatchScriptQueue;
	int32 BatchScriptIndex = 0;
	int32 CompletedBatchScripts = 0;
	bool bBatchModeActive = false;
	bool bAllBatchScriptsPassed = true;
	TArray<FString> AssertionLogLines;
	TArray<IConsoleObject*> ConsoleCommands;
	FMurimPlaytestUiHook UiHookHandler;

	// v0.2.1 continuous recording, route traversal, and coverage audit state (non-Shipping only)
	struct FMurimRouteTraceSample
	{
		int32 FrameIndex = 0;
		FVector PositionCm = FVector::ZeroVector;
		double YawDeg = 0.0;
		double PitchDeg = 0.0;
		bool bHadBlockingHit = false;
	};
	struct FMurimCoverageAuditEntry
	{
		FString Key;
		FString SubjectId;
		FString District;
		FString RequestedPreset;
		FString EffectivePreset;
		double VisibleAnchorFraction = 0.0;
		double DistanceCm = 0.0;
		bool bObstructed = false;
	};
	struct FMurimRecordedClipFrame
	{
		int32 FrameIndex = 0;
		double PtsSec = 0.0;
		int32 TickInDay = 0;
		bool bPaused = false;
	};
	TArray<TWeakObjectPtr<AActor>> ScaleFigureParts;
	TWeakObjectPtr<AActor> ShadowStaff;
	int32 StaffLiftCm = 0;
	int32 RenderWaitPolls = 0;
	int32 RenderWaitPostFlushFrames = 0;
	bool bRenderWaitTextureFlushed = false;
	bool bDiagnosticLayersAltered = false;
	bool bEngineMessagesAltered = false;
	bool bSavedEngineMessagesEnabled = true;
	bool bRouteFollowingActive = false;
	FString ActiveRouteId;
	FString ActiveRouteOutputName;
	TArray<FVector> ActiveRouteWaypointsCm;
	int32 ActiveRouteWaypointIndex = 0;
	int32 ActiveRouteFrameCount = 0;
	int32 ActiveRouteMaxFrames = 3600;
	double ActiveRouteSpeedCmPerSec = 600.0;
	bool bActiveRouteKeepsFacing = false; // A sideways or backward move for judging parallax.
	TArray<FMurimRouteTraceSample> ActiveRouteTrace;

	bool bContinuousRecordingActive = false;
	FString ContinuousRecordStem;
	FString ContinuousRecordDir;
	int32 ContinuousRecordFps = 60;
	int32 ContinuousRecordFrameIndex = 0;
	int32 ContinuousRecordMaxFrames = 1800;
	TArray<FMurimRecordedClipFrame> ContinuousRecordedFrames;
	TArray<FMurimCoverageAuditEntry> RecordedCoverageEntries;
#endif
};
