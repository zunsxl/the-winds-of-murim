#include "Automation/MurimPlaytestHookSubsystem.h"
#include "Camera/MurimCameraRig.h"
#include "Camera/MurimPlayerController.h"
#include "Camera/PlayerCameraManager.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "DynamicRHI.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformTime.h"
#include "ImageUtils.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "RHIStats.h"
#include "RenderTimer.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "Settings/MurimUserSettings.h"
#include "UnrealClient.h"

bool UMurimPlaytestHookSubsystem::AreDevHooksEnabledInBuild()
{
#if !UE_BUILD_SHIPPING
	return true;
#else
	return false;
#endif
}

bool UMurimPlaytestHookSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
#if !UE_BUILD_SHIPPING
	return Super::ShouldCreateSubsystem(Outer);
#else
	return false;
#endif
}

void UMurimPlaytestHookSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
#if !UE_BUILD_SHIPPING
	CVarRenderThreadIncludesWaits = IConsoleManager::Get().FindConsoleVariable(TEXT("r.RenderThreadTimeIncludesDependentWaits"));
	ParseCommandLineFlags();
	RegisterConsoleCommands();
#endif
}

void UMurimPlaytestHookSubsystem::Deinitialize()
{
#if !UE_BUILD_SHIPPING
	UnbindScreenshotDelegate();
	if (bWaitingForScreenshot && FScreenshotRequest::IsScreenshotRequested())
	{
		FScreenshotRequest::Reset();
	}
	bWaitingForScreenshot = false;
	bScreenshotCallbackCompleted = false;
	PendingScreenshotPath.Reset();
	WorkingBitmap.Reset();
	WorkingPngBytes.Reset();
	UiHookHandler.Unbind();
	UnregisterConsoleCommands();
	CVarRenderThreadIncludesWaits = nullptr;
	Steps.Reset();
	AssertionLogLines.Reset();
#endif
	Super::Deinitialize();
}

void UMurimPlaytestHookSubsystem::Tick(float DeltaTime)
{
#if !UE_BUILD_SHIPPING
	AdvanceScript(DeltaTime);
#endif
}

TStatId UMurimPlaytestHookSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMurimPlaytestHookSubsystem, STATGROUP_Tickables);
}

bool UMurimPlaytestHookSubsystem::IsTickable() const
{
#if !UE_BUILD_SHIPPING
	return bScriptRunning;
#else
	return false;
#endif
}

#if !UE_BUILD_SHIPPING
namespace
{
	EMurimSeason IntToSeason(int32 Idx)
	{
		return static_cast<EMurimSeason>(FMath::Clamp(Idx, 0, 3));
	}

	EMurimWeatherState IntToWeather(int32 Idx)
	{
		return static_cast<EMurimWeatherState>(FMath::Clamp(Idx, 0, 3));
	}

	EMurimClockSpeed IntToSpeed(int32 Idx)
	{
		return static_cast<EMurimClockSpeed>(FMath::Clamp(Idx, 0, 3));
	}

	double QueryAssetVramMiB()
	{
		if (GDynamicRHI == nullptr)
		{
			return 0.0;
		}
		FTextureMemoryStats TexStats;
		RHIGetTextureMemoryStats(TexStats);
		return static_cast<double>(TexStats.StreamingMemorySize + TexStats.NonStreamingMemorySize) / (1024.0 * 1024.0);
	}

	double CyclesToValidMs(uint32 Cycles)
	{
		// Ignore zeroed counters and uint32 wraparound/underflow artifacts
		// (e.g. SlateRHIRenderer's first PresentWindow_RenderThread timestamp delta).
		if (Cycles == 0u || Cycles >= 0x80000000u)
		{
			return 0.0;
		}
		const float Ms = FPlatformTime::ToMilliseconds(Cycles);
		return (FMath::IsFinite(Ms) && Ms >= 0.0f) ? static_cast<double>(Ms) : 0.0;
	}

	bool ParseStepObject(const FJsonObject& Obj, FMurimPlaytestStep& OutStep)
	{
		if (!Obj.TryGetStringField(TEXT("op"), OutStep.Op) || OutStep.Op.IsEmpty())
		{
			return false;
		}
		Obj.TryGetStringField(TEXT("target"), OutStep.Target);
		Obj.TryGetStringField(TEXT("output"), OutStep.OutputName);
		Obj.TryGetNumberField(TEXT("durationSec"), OutStep.DurationSec);
		Obj.TryGetNumberField(TEXT("frames"), OutStep.WaitFrames);
		Obj.TryGetNumberField(TEXT("year"), OutStep.Year);
		Obj.TryGetNumberField(TEXT("season"), OutStep.Season);
		Obj.TryGetNumberField(TEXT("day"), OutStep.Day);
		Obj.TryGetNumberField(TEXT("tickInDay"), OutStep.TickInDay);
		Obj.TryGetNumberField(TEXT("speed"), OutStep.Speed);
		Obj.TryGetBoolField(TEXT("flag"), OutStep.bFlag);
		Obj.TryGetNumberField(TEXT("x"), OutStep.X);
		Obj.TryGetNumberField(TEXT("y"), OutStep.Y);
		Obj.TryGetNumberField(TEXT("yaw"), OutStep.YawDeg);
		Obj.TryGetNumberField(TEXT("armLength"), OutStep.ArmLengthCm);
		Obj.TryGetNumberField(TEXT("pitchOffset"), OutStep.PitchOffsetDeg);
		Obj.TryGetNumberField(TEXT("forward"), OutStep.Forward);
		Obj.TryGetNumberField(TEXT("right"), OutStep.Right);
		Obj.TryGetNumberField(TEXT("yawAxis"), OutStep.YawAxis);
		Obj.TryGetNumberField(TEXT("pitchAxis"), OutStep.PitchAxis);
		double TmpNum = 0.0;
		if (Obj.TryGetNumberField(TEXT("wheel"), TmpNum))
		{
			OutStep.WheelNotches = static_cast<float>(TmpNum);
		}
		if (Obj.TryGetNumberField(TEXT("sensitivity"), TmpNum))
		{
			OutStep.Sensitivity = static_cast<float>(TmpNum);
		}
		Obj.TryGetNumberField(TEXT("width"), OutStep.Width);
		Obj.TryGetNumberField(TEXT("height"), OutStep.Height);
		Obj.TryGetNumberField(TEXT("minValue"), OutStep.MinDelta);
		Obj.TryGetNumberField(TEXT("maxValue"), OutStep.MaxDelta);
		Obj.TryGetStringField(TEXT("tab"), OutStep.TabName);
		Obj.TryGetStringField(TEXT("controlType"), OutStep.ControlType);
		Obj.TryGetStringField(TEXT("state"), OutStep.StateName);
		Obj.TryGetStringField(TEXT("cursor"), OutStep.CursorState);
		return true;
	}
}

void UMurimPlaytestHookSubsystem::ParseCommandLineFlags()
{
	const TCHAR* CmdLine = FCommandLine::Get();
	bDevLogEnabled = FParse::Param(CmdLine, TEXT("devlog"));

	FString SeedStr;
	if (FParse::Value(CmdLine, TEXT("ForceSeed="), SeedStr))
	{
		uint64 ParsedSeed = 0;
		if (LexTryParseString(ParsedSeed, *SeedStr) && ParsedSeed > 0)
		{
			bHasForcedSeed = true;
			ForcedSeed = ParsedSeed;
			if (UMurimTimeWeatherSubsystem* TW = ResolveTimeWeather())
			{
				TW->SetForcedSeed(ForcedSeed);
			}
		}
	}

	FString ScriptRel;
	if (FParse::Value(CmdLine, TEXT("PlaytestScript="), ScriptRel))
	{
		LoadPlaytestScriptFromFile(ScriptRel);
	}
}

void UMurimPlaytestHookSubsystem::RegisterConsoleCommands()
{
	IConsoleManager& CM = IConsoleManager::Get();
	ConsoleCommands.Add(CM.RegisterConsoleCommand(
		TEXT("Murim.ForceSeed"),
		TEXT("Overrides deterministic world seed (non-Shipping only)."),
		FConsoleCommandWithArgsDelegate::CreateLambda([this](const TArray<FString>& Args)
		{
			uint64 Seed = 0;
			if (Args.Num() >= 1 && LexTryParseString(Seed, *Args[0]) && Seed > 0)
			{
				bHasForcedSeed = true;
				ForcedSeed = Seed;
				if (UMurimTimeWeatherSubsystem* TW = ResolveTimeWeather())
				{
					TW->SetForcedSeed(Seed);
				}
			}
		}),
		ECVF_Cheat));

	ConsoleCommands.Add(CM.RegisterConsoleCommand(
		TEXT("Murim.SetWeather"),
		TEXT("Forces weather state 0..3 (non-Shipping only)."),
		FConsoleCommandWithArgsDelegate::CreateLambda([this](const TArray<FString>& Args)
		{
			int32 WIdx = 0;
			if (Args.Num() >= 1 && LexTryParseString(WIdx, *Args[0]))
			{
				if (UMurimTimeWeatherSubsystem* TW = ResolveTimeWeather())
				{
					TW->ForceWeather(IntToWeather(WIdx), true);
				}
			}
		}),
		ECVF_Cheat));
}

void UMurimPlaytestHookSubsystem::UnregisterConsoleCommands()
{
	IConsoleManager& CM = IConsoleManager::Get();
	for (IConsoleObject* Cmd : ConsoleCommands)
	{
		if (Cmd)
		{
			CM.UnregisterConsoleObject(Cmd, false);
		}
	}
	ConsoleCommands.Reset();
}

bool UMurimPlaytestHookSubsystem::LoadPlaytestScriptFromFile(const FString& RelativeOrTestPath)
{
	UnbindScreenshotDelegate();
	Steps.Reset();
	AssertionLogLines.Reset();
	CurrentStepIndex = 0;
	RemainingWaitFrames = 0;
	RemainingWaitSec = 0.0;
	PerfAccum = FMurimPerfAccum{};
	bScriptRunning = false;
	bScriptPassed = true;
	bWaitingForScreenshot = false;
	bScreenshotCallbackCompleted = false;
	ScreenshotTimeoutFrames = 0;
	FramesSinceVisualOverride = 0;
	PendingScreenshotPath.Reset();

	const FString SafeRel = RelativeOrTestPath.Replace(TEXT(".."), TEXT(""));
	const FString FullPath = FPaths::IsRelative(SafeRel)
		? FPaths::Combine(FPaths::ProjectDir(), SafeRel)
		: SafeRel;

	TSharedPtr<FJsonObject> Root;
	FString Warning;
	if (!UMurimConfigFileLoader::LoadBoundedJsonFromDisk(FullPath, FPaths::GetCleanFilename(SafeRel), Root, Warning))
	{
		UE_LOG(LogMurimGame, Warning, TEXT("Playtest script failed to load (%s)."), *Warning);
		return false;
	}

	const TArray<TSharedPtr<FJsonValue>>* StepsArr = nullptr;
	if (!Root->TryGetArrayField(TEXT("steps"), StepsArr) || !StepsArr)
	{
		return false;
	}
	for (const TSharedPtr<FJsonValue>& Val : *StepsArr)
	{
		const TSharedPtr<FJsonObject>* StepObj = nullptr;
		if (Val.IsValid() && Val->TryGetObject(StepObj) && StepObj && StepObj->IsValid())
		{
			FMurimPlaytestStep Parsed;
			if (ParseStepObject(**StepObj, Parsed))
			{
				Steps.Add(Parsed);
			}
		}
	}

	bScriptRunning = Steps.Num() > 0;
	if (bScriptRunning)
	{
		RemainingWaitFrames = InitialWarmupFrames;
	}
	return bScriptRunning;
}

void UMurimPlaytestHookSubsystem::SetUiHookHandler(FMurimPlaytestUiHook InHandler)
{
	UiHookHandler = MoveTemp(InHandler);
}

void UMurimPlaytestHookSubsystem::ClearUiHookHandler()
{
	UiHookHandler.Unbind();
}

void UMurimPlaytestHookSubsystem::AdvanceScript(float DeltaTime)
{
	if (!bScriptRunning)
	{
		return;
	}
	++FramesSinceVisualOverride;

	if (RemainingWaitFrames > 0)
	{
		--RemainingWaitFrames;
		return;
	}
	if (UpdateScreenshotWait())
	{
		return;
	}

	// Sample active playtest frames only (excluding initial/wait_frames warmup and screenshot stalls).
	if (CurrentStepIndex > 0)
	{
		const double FrameMs = static_cast<double>(DeltaTime) * 1000.0;
		const double GameThreadMs = CyclesToValidMs(GGameThreadTime);
		uint32 RenderCycles = GRenderThreadTime;
		if (CVarRenderThreadIncludesWaits && CVarRenderThreadIncludesWaits->GetInt() != 0 && RenderCycles > GSwapBufferTime)
		{
			RenderCycles -= GSwapBufferTime;
		}
		const double RenderThreadMs = CyclesToValidMs(RenderCycles);
		const double GpuMs = CyclesToValidMs(RHIGetGPUFrameCycles());
		PerfAccum.TotalElapsedSec += static_cast<double>(DeltaTime);
		PerfAccum.TotalGameThreadMs += GameThreadMs;
		PerfAccum.TotalRenderThreadMs += RenderThreadMs;
		PerfAccum.TotalGpuMs += GpuMs;
		PerfAccum.PeakFrameMs = FMath::Max(PerfAccum.PeakFrameMs, FrameMs);
		PerfAccum.PeakDrawCalls = FMath::Max(PerfAccum.PeakDrawCalls, GNumDrawCallsRHI[0]);
		++PerfAccum.FrameCount;
	}

	if (RemainingWaitSec > 0.0)
	{
		RemainingWaitSec -= static_cast<double>(DeltaTime);
		return;
	}

	ExecuteCurrentStep();
}

void UMurimPlaytestHookSubsystem::ExecuteCurrentStep()
{
	while (bScriptRunning && CurrentStepIndex < Steps.Num())
	{
		const FMurimPlaytestStep& Step = Steps[CurrentStepIndex];
		if (Step.Op == TEXT("capture_screenshot") && FramesSinceVisualOverride < MinPostOverrideCaptureFrames)
		{
			RemainingWaitFrames = MinPostOverrideCaptureFrames - FramesSinceVisualOverride;
			return;
		}
		++CurrentStepIndex;

		if (Step.Op == TEXT("wait_frames"))
		{
			RemainingWaitFrames = FMath::Max(0, Step.WaitFrames);
			return;
		}
		if (Step.Op == TEXT("wait_seconds"))
		{
			RemainingWaitSec = FMath::Max(0.0, Step.DurationSec);
			return;
		}
		DispatchStep(Step);
		if (RemainingWaitFrames > 0 || RemainingWaitSec > 0.0 || bWaitingForScreenshot)
		{
			return;
		}
	}

	if (bScriptRunning && CurrentStepIndex >= Steps.Num())
	{
		FinalizeScriptRun(bScriptPassed);
	}
}

bool UMurimPlaytestHookSubsystem::DispatchStep(const FMurimPlaytestStep& Step)
{
	AMurimGameMode* GM = ResolveGameMode();
	AMurimPlayerController* PC = ResolvePlayerController();
	AMurimCameraRig* Rig = ResolveCameraRig();
	UMurimTimeWeatherSubsystem* TW = ResolveTimeWeather();

	if (UiHookHandler.IsBound() && UiHookHandler.Execute(Step))
	{
		return true;
	}
	if (DispatchSessionStep(Step, GM) || DispatchClockStep(Step, TW))
	{
		return true;
	}
	if (DispatchCameraStep(Step, Rig) || DispatchInputStep(Step, PC))
	{
		return true;
	}
	if (DispatchAssertStep(Step, GM, Rig, TW))
	{
		return true;
	}
	return DispatchArtifactStep(Step);
}

bool UMurimPlaytestHookSubsystem::DispatchSessionStep(const FMurimPlaytestStep& Step, AMurimGameMode* GM)
{
	if (!GM)
	{
		return false;
	}
	if (Step.Op == TEXT("start_session"))
	{
		GM->StartNewSession();
		FramesSinceVisualOverride = 0;
		return true;
	}
	if (Step.Op == TEXT("return_to_title"))
	{
		GM->ReturnToTitle();
		FramesSinceVisualOverride = 0;
		return true;
	}
	if (Step.Op == TEXT("open_pause_menu"))
	{
		GM->OpenPauseMenu();
		FramesSinceVisualOverride = 0;
		return true;
	}
	if (Step.Op == TEXT("close_pause_menu"))
	{
		GM->ClosePauseMenu();
		FramesSinceVisualOverride = 0;
		return true;
	}
	if (Step.Op == TEXT("open_settings_modal"))
	{
		const EMurimModalCaller Caller = (GM->GetSessionState() == EMurimGameSessionState::TitleScreen)
			? EMurimModalCaller::TitleScreen
			: EMurimModalCaller::PauseMenu;
		GM->OpenSettingsModal(Caller);
		FramesSinceVisualOverride = 0;
		return true;
	}
	if (Step.Op == TEXT("toggle_hud"))
	{
		GM->ToggleHudVisibility();
		FramesSinceVisualOverride = 0;
		return true;
	}
	if (Step.Op == TEXT("quit_app"))
	{
		GM->RequestQuit();
		return true;
	}
	return false;
}

bool UMurimPlaytestHookSubsystem::DispatchClockStep(const FMurimPlaytestStep& Step, UMurimTimeWeatherSubsystem* TW)
{
	if (!TW)
	{
		return false;
	}
	if (Step.Op == TEXT("force_clock"))
	{
		TW->ForceClockState(Step.Year, IntToSeason(Step.Season), Step.Day, Step.TickInDay);
		TW->SetSpeed(IntToSpeed(Step.Speed));
		TW->SetPaused(Step.bFlag);
		FramesSinceVisualOverride = 0;
		return true;
	}
	if (Step.Op == TEXT("force_weather"))
	{
		TW->ForceWeather(IntToWeather(Step.Speed), Step.bFlag);
		FramesSinceVisualOverride = 0;
		return true;
	}
	if (Step.Op == TEXT("toggle_pause"))
	{
		TW->TogglePause();
		return true;
	}
	if (Step.Op == TEXT("set_speed"))
	{
		TW->SetSpeed(IntToSpeed(Step.Speed));
		return true;
	}
	return false;
}

bool UMurimPlaytestHookSubsystem::DispatchCameraStep(const FMurimPlaytestStep& Step, AMurimCameraRig* Rig)
{
	if (!Rig)
	{
		return false;
	}
	if (Step.Op == TEXT("set_camera_pose"))
	{
		Rig->SetCameraPoseForPlaytest(Step.X, Step.Y, Step.YawDeg, Step.ArmLengthCm, Step.PitchOffsetDeg);
		FramesSinceVisualOverride = 0;
		return true;
	}
	if (Step.Op == TEXT("home_reset"))
	{
		Rig->RequestHomeTransition();
		FramesSinceVisualOverride = 0;
		return true;
	}
	if (Step.Op == TEXT("compass_north"))
	{
		Rig->RequestNorthReset();
		FramesSinceVisualOverride = 0;
		return true;
	}
	return false;
}

bool UMurimPlaytestHookSubsystem::DispatchInputStep(const FMurimPlaytestStep& Step, AMurimPlayerController* PC)
{
	if (Step.Op == TEXT("set_camera_settings"))
	{
		if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
		{
			Settings->SetCameraSettingsImmediate(Step.bFlag, Step.Sensitivity);
		}
		return true;
	}
	if (Step.Op == TEXT("set_resolution"))
	{
		const int32 TargetW = FMath::Max(1280, Step.Width);
		const int32 TargetH = FMath::Max(720, Step.Height);
		if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
		{
			Settings->ApplyDisplaySettings(
				EMurimWindowModeOption::Windowed,
				TargetW,
				TargetH,
				Settings->IsVSyncEnabled());
		}
		FramesSinceVisualOverride = 0;
		return true;
	}
	if (!PC)
	{
		return false;
	}
	if (Step.Op == TEXT("inject_key"))
	{
		PC->InjectSyntheticKeyAxis(Step.Forward, Step.Right, Step.YawAxis, Step.PitchAxis, Step.bFlag);
		return true;
	}
	if (Step.Op == TEXT("inject_wheel"))
	{
		PC->InjectSyntheticWheelNotches(Step.WheelNotches);
		return true;
	}
	if (Step.Op == TEXT("inject_mouse_drag"))
	{
		PC->InjectSyntheticMouseDrag(Step.Speed == 1, Step.Speed == 2, FVector2D(Step.X, Step.Y));
		return true;
	}
	if (Step.Op == TEXT("set_pointer_over_hud"))
	{
		PC->SetPointerOverHud(Step.bFlag);
		return true;
	}
	if (Step.Op == TEXT("simulate_focus"))
	{
		PC->SimulateApplicationFocusChanged(Step.bFlag);
		return true;
	}
	return false;
}

bool UMurimPlaytestHookSubsystem::DispatchAssertStep(
	const FMurimPlaytestStep& Step,
	AMurimGameMode* GM,
	AMurimCameraRig* Rig,
	UMurimTimeWeatherSubsystem* TW)
{
	if (Step.Op != TEXT("assert_state"))
	{
		return false;
	}

	bool bPass = true;
	FString Detail = TEXT("ok");
	if (Step.Target == TEXT("paused") && TW)
	{
		bPass = (TW->IsPaused() == Step.bFlag);
	}
	else if (Step.Target == TEXT("hud_hidden") && GM)
	{
		bPass = (GM->IsHudHidden() == Step.bFlag);
	}
	else if (Step.Target == TEXT("eye_clearance") && Rig)
	{
		const double Clearance = Rig->GetLastMeasuredEyeClearanceCm();
		bPass = (Clearance >= Step.MinDelta);
		Detail = FString::Printf(TEXT("clearance=%.2f"), Clearance);
	}
	else if (Step.Target == TEXT("bounds_x") && Rig)
	{
		const double X = Rig->GetPose().FocusXCm;
		bPass = (X >= Step.MinDelta && X <= Step.MaxDelta);
	}

	RecordAssertionResult(Step.Target, bPass, Detail);
	return true;
}

bool UMurimPlaytestHookSubsystem::DispatchArtifactStep(const FMurimPlaytestStep& Step)
{
	if (Step.Op == TEXT("capture_screenshot") && !Step.OutputName.IsEmpty())
	{
		const FString SafeName = FPaths::GetCleanFilename(Step.OutputName);
		const FString OutPath = FPaths::Combine(FPaths::ProjectSavedDir(), PlaytestOutDirRel, SafeName);
		return RequestPlaytestScreenshot(OutPath);
	}
	if (Step.Op == TEXT("sample_telemetry") && !Step.OutputName.IsEmpty())
	{
		const FString Json = BuildSanitizedTelemetryJson(Step.Target);
		WriteSanitizedJsonArtifact(Step.OutputName, Json);
		if (Step.Target == TEXT("PT-15"))
		{
			const FMurimPerfSummary Perf = BuildPerfSummary();
			const FString Csv = FString::Printf(
				TEXT("frames,meanFrameMs,peakFrameMs,meanGameThreadMs,meanRenderThreadMs,meanGpuMs,peakDrawCalls,assetVramMiB\n%d,%.3f,%.3f,%.3f,%.3f,%.3f,%d,%.3f\n"),
				Perf.FrameCount, Perf.MeanFrameMs, Perf.PeakFrameMs, Perf.MeanGameThreadMs, Perf.MeanRenderThreadMs, Perf.MeanGpuMs, Perf.PeakDrawCalls, Perf.AssetVramMiB);
			WriteSanitizedJsonArtifact(TEXT("PT-15-perf.csv"), Csv);
		}
		return true;
	}
	return false;
}

bool UMurimPlaytestHookSubsystem::UpdateScreenshotWait()
{
	if (!bWaitingForScreenshot)
	{
		return false;
	}
	if (ScreenshotTimeoutFrames > 0)
	{
		--ScreenshotTimeoutFrames;
	}
	const bool bHasViewport = (GEngine != nullptr && GEngine->GameViewport != nullptr && GEngine->GameViewport->Viewport != nullptr);
	const bool bStillRequested = FScreenshotRequest::IsScreenshotRequested();
	if (bHasViewport && (bStillRequested || !bScreenshotCallbackCompleted) && ScreenshotTimeoutFrames > 0)
	{
		return true;
	}
	bWaitingForScreenshot = false;
	UnbindScreenshotDelegate();
	PendingScreenshotPath.Reset();
	if (bStillRequested)
	{
		FScreenshotRequest::Reset();
	}
	return false;
}

bool UMurimPlaytestHookSubsystem::RequestPlaytestScreenshot(const FString& OutPath)
{
	UnbindScreenshotDelegate();
	PendingScreenshotPath = OutPath;
	bScreenshotCallbackCompleted = false;
	bWaitingForScreenshot = true;
	ScreenshotTimeoutFrames = MaxScreenshotWaitFrames;
	RemainingWaitFrames = FMath::Max(RemainingWaitFrames, MinPostCaptureWaitFrames);

	const FString OutDir = FPaths::GetPath(OutPath);
	if (!OutDir.IsEmpty())
	{
		IFileManager::Get().MakeDirectory(*OutDir, true);
	}

	if (GEngine && GEngine->GameViewport && GEngine->GameViewport->Viewport)
	{
		ScreenshotCapturedHandle = UGameViewportClient::OnScreenshotCaptured().AddUObject(
			this, &UMurimPlaytestHookSubsystem::HandleScreenshotCaptured);
	}

	// bShowUI=true ensures Title Screen, HUD, and world render together cleanly onto the swapchain.
	FScreenshotRequest::RequestScreenshot(OutPath, true, false);
	return true;
}

void UMurimPlaytestHookSubsystem::HandleScreenshotCaptured(int32 InWidth, int32 InHeight, const TArray<FColor>& InBitmap)
{
	UnbindScreenshotDelegate();
	bScreenshotCallbackCompleted = true;

	if (InWidth <= 0 || InHeight <= 0 || InBitmap.Num() == 0 || PendingScreenshotPath.IsEmpty())
	{
		return;
	}

	WorkingBitmap = InBitmap;
	for (FColor& Pixel : WorkingBitmap)
	{
		Pixel.A = 255;
	}

	WorkingPngBytes.Reset();
	FImageUtils::PNGCompressImageArray(InWidth, InHeight, WorkingBitmap, WorkingPngBytes);
	if (WorkingPngBytes.Num() > 0)
	{
		FFileHelper::SaveArrayToFile(WorkingPngBytes, *PendingScreenshotPath);
	}
}

void UMurimPlaytestHookSubsystem::UnbindScreenshotDelegate()
{
	if (ScreenshotCapturedHandle.IsValid())
	{
		UGameViewportClient::OnScreenshotCaptured().Remove(ScreenshotCapturedHandle);
		ScreenshotCapturedHandle.Reset();
	}
}

void UMurimPlaytestHookSubsystem::RecordAssertionResult(const FString& Name, bool bPassed, const FString& Detail)
{
	if (!bPassed)
	{
		bScriptPassed = false;
	}
	AssertionLogLines.Add(FString::Printf(TEXT("%s: %s (%s)"), *Name, bPassed ? TEXT("PASS") : TEXT("FAIL"), *Detail));
}

void UMurimPlaytestHookSubsystem::FinalizeScriptRun(bool bAllPassed)
{
	UnbindScreenshotDelegate();
	bWaitingForScreenshot = false;
	PendingScreenshotPath.Reset();
	bScriptRunning = false;
	bScriptPassed = bAllPassed;
	if (bDevLogEnabled)
	{
		UE_LOG(LogMurimGame, Display, TEXT("Playtest script finished: %s"), bAllPassed ? TEXT("PASS") : TEXT("FAIL"));
	}
}

FString UMurimPlaytestHookSubsystem::BuildSanitizedTelemetryJson(const FString& CheckId) const
{
	TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
	Root->SetNumberField(TEXT("schemaVersion"), 1);
	Root->SetStringField(TEXT("checkId"), CheckId);
	Root->SetBoolField(TEXT("passed"), bScriptPassed);

	if (const UMurimTimeWeatherSubsystem* TW = ResolveTimeWeather())
	{
		Root->SetNumberField(TEXT("year"), TW->GetYear());
		Root->SetNumberField(TEXT("season"), static_cast<int32>(TW->GetSeason()));
		Root->SetNumberField(TEXT("day"), TW->GetDayOfSeason());
		Root->SetNumberField(TEXT("tickInDay"), TW->GetTickInDay());
		Root->SetNumberField(TEXT("totalTicks"), static_cast<double>(TW->GetClockModel().GetTotalTicks()));
		Root->SetBoolField(TEXT("paused"), TW->IsPaused());
		Root->SetNumberField(TEXT("weather"), static_cast<int32>(TW->GetDisplayWeather()));
	}
	if (const AMurimCameraRig* Rig = ResolveCameraRig())
	{
		const FMurimCameraPose& Pose = Rig->GetPose();
		Root->SetNumberField(TEXT("focusXCm"), Pose.FocusXCm);
		Root->SetNumberField(TEXT("focusYCm"), Pose.FocusYCm);
		Root->SetNumberField(TEXT("focusZCm"), Pose.FocusZCm);
		Root->SetNumberField(TEXT("yawDeg"), Pose.YawDeg);
		Root->SetNumberField(TEXT("armLengthCm"), Pose.ArmLengthCm);
		Root->SetNumberField(TEXT("effectivePitchDeg"), Pose.EffectivePitchDeg);
		Root->SetNumberField(TEXT("minEyeClearanceCm"), Rig->GetLastMeasuredEyeClearanceCm());
	}
	if (const AMurimPlayerController* PC = ResolvePlayerController())
	{
		const AActor* ViewTarget = PC->GetViewTarget();
		Root->SetStringField(TEXT("viewTarget"), ViewTarget ? ViewTarget->GetName() : TEXT("None"));
		if (const APlayerCameraManager* CamMgr = PC->PlayerCameraManager)
		{
			const FVector CamLoc = CamMgr->GetCameraLocation();
			const FRotator CamRot = CamMgr->GetCameraRotation();
			Root->SetNumberField(TEXT("cameraXCm"), CamLoc.X);
			Root->SetNumberField(TEXT("cameraYCm"), CamLoc.Y);
			Root->SetNumberField(TEXT("cameraZCm"), CamLoc.Z);
			Root->SetNumberField(TEXT("cameraPitchDeg"), CamRot.Pitch);
			Root->SetNumberField(TEXT("cameraYawDeg"), CamRot.Yaw);
		}
	}

	const FMurimPerfSummary Perf = BuildPerfSummary();
	Root->SetNumberField(TEXT("meanFrameMs"), Perf.MeanFrameMs);
	Root->SetNumberField(TEXT("peakFrameMs"), Perf.PeakFrameMs);
	Root->SetNumberField(TEXT("meanGameThreadMs"), Perf.MeanGameThreadMs);
	Root->SetNumberField(TEXT("meanRenderThreadMs"), Perf.MeanRenderThreadMs);
	Root->SetNumberField(TEXT("meanGpuMs"), Perf.MeanGpuMs);
	Root->SetNumberField(TEXT("peakDrawCalls"), Perf.PeakDrawCalls);
	Root->SetNumberField(TEXT("assetVramMiB"), Perf.AssetVramMiB);

	FString OutJson;
	const TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutJson);
	FJsonSerializer::Serialize(Root, Writer);
	return OutJson;
}

UMurimPlaytestHookSubsystem::FMurimPerfSummary UMurimPlaytestHookSubsystem::BuildPerfSummary() const
{
	FMurimPerfSummary Out;
	Out.FrameCount = PerfAccum.FrameCount;
	Out.PeakFrameMs = PerfAccum.PeakFrameMs;
	Out.PeakDrawCalls = PerfAccum.PeakDrawCalls;
	Out.AssetVramMiB = QueryAssetVramMiB();
	if (PerfAccum.FrameCount > 0)
	{
		const double Denom = static_cast<double>(PerfAccum.FrameCount);
		Out.MeanFrameMs = (PerfAccum.TotalElapsedSec * 1000.0) / Denom;
		Out.MeanGameThreadMs = PerfAccum.TotalGameThreadMs / Denom;
		Out.MeanRenderThreadMs = PerfAccum.TotalRenderThreadMs / Denom;
		Out.MeanGpuMs = PerfAccum.TotalGpuMs / Denom;
	}
	return Out;
}

bool UMurimPlaytestHookSubsystem::WriteSanitizedJsonArtifact(const FString& Filename, const FString& JsonContent) const
{
	const FString SafeName = FPaths::GetCleanFilename(Filename);
	const FString FullPath = FPaths::Combine(FPaths::ProjectSavedDir(), PlaytestOutDirRel, SafeName);
	return FFileHelper::SaveStringToFile(JsonContent, *FullPath, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
}

AMurimGameMode* UMurimPlaytestHookSubsystem::ResolveGameMode() const
{
	const UWorld* World = GetWorld();
	return World ? World->GetAuthGameMode<AMurimGameMode>() : nullptr;
}

AMurimPlayerController* UMurimPlaytestHookSubsystem::ResolvePlayerController() const
{
	const UWorld* World = GetWorld();
	return World ? Cast<AMurimPlayerController>(World->GetFirstPlayerController()) : nullptr;
}

AMurimCameraRig* UMurimPlaytestHookSubsystem::ResolveCameraRig() const
{
	const AMurimGameMode* GM = ResolveGameMode();
	return GM ? GM->GetCameraRig() : nullptr;
}

UMurimTimeWeatherSubsystem* UMurimPlaytestHookSubsystem::ResolveTimeWeather() const
{
	const UWorld* World = GetWorld();
	return World ? World->GetSubsystem<UMurimTimeWeatherSubsystem>() : nullptr;
}
#endif
