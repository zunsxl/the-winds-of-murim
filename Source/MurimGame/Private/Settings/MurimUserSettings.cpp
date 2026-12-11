#include "Settings/MurimUserSettings.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/GameUserSettings.h"
#include "GenericPlatform/GenericApplication.h"
#include "HAL/IConsoleManager.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/CoreDelegates.h"
#include "Modules/ModuleManager.h"
#include "RHI.h"
#include "Scalability.h"
#include "Widgets/SWindow.h"

namespace
{
	EWindowMode::Type ToEngineWindowMode(EMurimWindowModeOption Mode)
	{
		switch (Mode)
		{
			case EMurimWindowModeOption::Fullscreen:
				return EWindowMode::Fullscreen;
			case EMurimWindowModeOption::Windowed:
				return EWindowMode::Windowed;
			case EMurimWindowModeOption::BorderlessWindowed:
			default:
				return EWindowMode::WindowedFullscreen;
		}
	}

	bool IsSupportedDesktopAspect(const FIntPoint& Res)
	{
		if (Res.X < MurimConfigLimits::MinViewportWidth || Res.Y < MurimConfigLimits::MinViewportHeight)
		{
			return false;
		}
		const double Aspect = static_cast<double>(Res.X) / static_cast<double>(Res.Y);
		return Aspect >= 1.55 && Aspect <= 2.45;
	}

	void SetTypedFloatCVar(const TCHAR* Name, float Value)
	{
		if (IConsoleVariable* CVar = IConsoleManager::Get().FindConsoleVariable(Name))
		{
			CVar->Set(Value, ECVF_SetByGameSetting);
		}
	}

	void SetTypedIntCVar(const TCHAR* Name, int32 Value)
	{
		if (IConsoleVariable* CVar = IConsoleManager::Get().FindConsoleVariable(Name))
		{
			CVar->Set(Value, ECVF_SetByGameSetting);
		}
	}

	bool ProbeUpscalerModule(const TCHAR* ModuleName)
	{
		FModuleManager& ModMgr = FModuleManager::Get();
		return ModMgr.IsModuleLoaded(ModuleName) || ModMgr.ModuleExists(ModuleName);
	}

	const TCHAR* PresetToIniName(int32 Idx)
	{
		switch (Idx)
		{
			case 1: return TEXT("Medium");
			case 3: return TEXT("Epic");
			case 4: return TEXT("Cinematic");
			case 2:
			default: return TEXT("High");
		}
	}

	const TCHAR* UpscalerToIniName(int32 Idx)
	{
		switch (Idx)
		{
			case 1: return TEXT("DLSS");
			case 2: return TEXT("DLAA");
			case 3: return TEXT("FSR");
			case 4: return TEXT("XeSS");
			case 0:
			default: return TEXT("TSR");
		}
	}

	void NormalizeEnumConfigValue(const FString& IniPath, const TCHAR* Key, bool bIsPreset)
	{
		if (!GConfig) { return; }
		const TCHAR* Section = TEXT("/Script/MurimGame.MurimUserSettings");
		FString Raw;
		if (!GConfig->GetString(Section, Key, Raw, IniPath))
		{
			return;
		}
		Raw = Raw.TrimStartAndEnd();
		int32 ParsedInt = -1;
		if (bIsPreset)
		{
			if (Raw == TEXT("Medium") || Raw == TEXT("High") || Raw == TEXT("Epic") || Raw == TEXT("Cinematic"))
			{
				return;
			}
			const bool bOk = LexTryParseString(ParsedInt, *Raw) && ParsedInt >= 1 && ParsedInt <= 4;
			GConfig->SetString(Section, Key, PresetToIniName(bOk ? ParsedInt : 2), IniPath);
			return;
		}
		if (Raw == TEXT("TSR") || Raw == TEXT("DLSS") || Raw == TEXT("DLAA") || Raw == TEXT("FSR") || Raw == TEXT("XeSS"))
		{
			return;
		}
		const bool bOk = LexTryParseString(ParsedInt, *Raw) && ParsedInt >= 0 && ParsedInt <= 4;
		GConfig->SetString(Section, Key, UpscalerToIniName(bOk ? ParsedInt : 0), IniPath);
	}
}

UMurimUserSettings* UMurimUserSettings::Get()
{
	return GetMutableDefault<UMurimUserSettings>();
}

void UMurimUserSettings::SanitizeSettings()
{
	const int32 RawPreset = static_cast<int32>(GraphicsQualityPreset);
	if (RawPreset < static_cast<int32>(EMurimGraphicsQualityPreset::Medium)
		|| RawPreset > static_cast<int32>(EMurimGraphicsQualityPreset::Cinematic))
	{
		GraphicsQualityPreset = EMurimGraphicsQualityPreset::High;
	}

	const int32 RawUpscaler = static_cast<int32>(UpscalerMode);
	if (RawUpscaler < 0 || RawUpscaler > static_cast<int32>(EMurimUpscalerMode::XeSS)
		|| !IsUpscalerModeSupported(UpscalerMode))
	{
		UpscalerMode = EMurimUpscalerMode::TSR;
	}

	if (!FMath::IsFinite(RenderScalePct))
	{
		RenderScalePct = 100.0f;
	}
	RenderScalePct = (UpscalerMode == EMurimUpscalerMode::DLAA)
		? 100.0f
		: FMath::Clamp(RenderScalePct, 50.0f, 100.0f);

	if (!FMath::IsFinite(UpscalerSharpness))
	{
		UpscalerSharpness = 0.35f;
	}
	UpscalerSharpness = FMath::Clamp(UpscalerSharpness, 0.0f, 1.0f);

	if (!FMath::IsFinite(CameraSensitivity))
	{
		CameraSensitivity = 1.0f;
	}
	CameraSensitivity = FMath::Clamp(CameraSensitivity, 0.25f, 2.50f);

	if (!FMath::IsFinite(CameraSmoothing))
	{
		CameraSmoothing = 0.65f;
	}
	CameraSmoothing = FMath::Clamp(CameraSmoothing, 0.0f, 1.0f);
}

void UMurimUserSettings::LoadFromConfig(const FString& ConfigIniOverride)
{
	const FString IniPath = ResolveConfigIniPath(ConfigIniOverride);
	if (GConfig)
	{
		if (!ConfigIniOverride.IsEmpty())
		{
			GConfig->UnloadFile(IniPath);
		}
		GConfig->LoadFile(IniPath);
		NormalizeEnumConfigValue(IniPath, TEXT("GraphicsQualityPreset"), true);
		NormalizeEnumConfigValue(IniPath, TEXT("UpscalerMode"), false);
	}
	LoadConfig(nullptr, *IniPath);
	SanitizeSettings();
}

void UMurimUserSettings::SaveToConfig(const FString& ConfigIniOverride)
{
	const FString IniPath = ResolveConfigIniPath(ConfigIniOverride);
	SanitizeSettings();
	SaveConfig(CPF_Config, *IniPath);
	if (GConfig)
	{
		GConfig->Flush(false, IniPath);
	}
}

bool UMurimUserSettings::ValidateAndApplyOnLaunch(
	const TArray<FIntPoint>& AvailableResolutionsOverride,
	const FIntPoint& NativeResolutionOverride,
	const FString& ConfigIniOverride)
{
	LoadFromConfig(ConfigIniOverride);
	bDidFallbackToNativeBorderless = false;

	TArray<FIntPoint> Available;
	FIntPoint Native = NativeResolutionOverride;
	if (AvailableResolutionsOverride.Num() > 0)
	{
		Available = AvailableResolutionsOverride;
		if (Native.X <= 0 || Native.Y <= 0)
		{
			Native = Available.Last();
		}
	}
	else
	{
		QueryDisplayCapabilities(Available, Native);
		if (NativeResolutionOverride.X > 0 && NativeResolutionOverride.Y > 0)
		{
			Native = NativeResolutionOverride;
		}
	}

	const FIntPoint Requested(ResolutionWidth, ResolutionHeight);
	const bool bNeedCheck = (WindowMode != EMurimWindowModeOption::BorderlessWindowed);
	const bool bValidSize = IsSupportedDesktopAspect(Requested);

	if (!bValidSize || (bNeedCheck && !IsResolutionSupported(Requested, Available, Native)))
	{
		UE_LOG(
			LogMurimGame,
			Warning,
			TEXT("Saved resolution %dx%d is unavailable; falling back to native Borderless Windowed (%dx%d)."),
			Requested.X,
			Requested.Y,
			Native.X,
			Native.Y);
		WindowMode = EMurimWindowModeOption::BorderlessWindowed;
		ResolutionWidth = Native.X;
		ResolutionHeight = Native.Y;
		bDidFallbackToNativeBorderless = true;
		SaveToConfig(ConfigIniOverride);
	}
	else if (WindowMode == EMurimWindowModeOption::BorderlessWindowed)
	{
		ResolutionWidth = Native.X;
		ResolutionHeight = Native.Y;
	}

	ApplyToEngineViewport();
	ApplyGraphicsToEngine();
	SettingsChangedDelegate.Broadcast();
	return !bDidFallbackToNativeBorderless;
}

bool UMurimUserSettings::ApplyDisplaySettings(
	EMurimWindowModeOption InWindowMode,
	int32 InWidth,
	int32 InHeight,
	bool bInVSyncEnabled,
	const FString& ConfigIniOverride)
{
	FMurimDisplayGraphicsSettings Combined = GetDisplayGraphicsSettings();
	Combined.WindowMode = InWindowMode;
	Combined.Width = InWidth;
	Combined.Height = InHeight;
	Combined.bVSyncEnabled = bInVSyncEnabled;
	return ApplyDisplayAndGraphicsSettings(Combined, ConfigIniOverride);
}

bool UMurimUserSettings::ApplyDisplayAndGraphicsSettings(
	const FMurimDisplayGraphicsSettings& InSettings,
	const FString& ConfigIniOverride)
{
	TArray<FIntPoint> Available;
	FIntPoint Native;
	QueryDisplayCapabilities(Available, Native);

	WindowMode = InSettings.WindowMode;
	bVSyncEnabled = InSettings.bVSyncEnabled;
	GraphicsQualityPreset = InSettings.GraphicsQualityPreset;
	UpscalerMode = InSettings.UpscalerMode;
	RenderScalePct = InSettings.RenderScalePct;
	UpscalerSharpness = InSettings.UpscalerSharpness;
	bDidFallbackToNativeBorderless = false;
	SanitizeSettings();

	if (WindowMode == EMurimWindowModeOption::BorderlessWindowed)
	{
		ResolutionWidth = Native.X;
		ResolutionHeight = Native.Y;
	}
	else
	{
		const FIntPoint Clamped = ClampWindowResolution(FIntPoint(InSettings.Width, InSettings.Height));
		if (WindowMode == EMurimWindowModeOption::Fullscreen && !IsResolutionSupported(Clamped, Available, Native))
		{
			WindowMode = EMurimWindowModeOption::BorderlessWindowed;
			ResolutionWidth = Native.X;
			ResolutionHeight = Native.Y;
			bDidFallbackToNativeBorderless = true;
		}
		else
		{
			ResolutionWidth = Clamped.X;
			ResolutionHeight = Clamped.Y;
		}
	}

	SaveToConfig(ConfigIniOverride);
	ApplyToEngineViewport();
	ApplyGraphicsToEngine();
	SettingsChangedDelegate.Broadcast();
	return !bDidFallbackToNativeBorderless;
}

void UMurimUserSettings::SetCameraSettingsImmediate(
	bool bInScreenEdgePanning,
	float InCameraSensitivity,
	const FString& ConfigIniOverride)
{
	FMurimCameraUserSettings Cam = GetCameraUserSettings();
	Cam.bScreenEdgePanning = bInScreenEdgePanning;
	Cam.CameraSensitivity = InCameraSensitivity;
	SetCameraUserSettings(Cam, ConfigIniOverride);
}

void UMurimUserSettings::SetCameraUserSettings(
	const FMurimCameraUserSettings& InCameraSettings,
	const FString& ConfigIniOverride)
{
	bScreenEdgePanning = InCameraSettings.bScreenEdgePanning;
	bZoomToCursor = InCameraSettings.bZoomToCursor;
	bAutoPitchOnZoom = InCameraSettings.bAutoPitchOnZoom;
	bInvertOrbitYaw = InCameraSettings.bInvertOrbitYaw;
	bInvertPitchTilt = InCameraSettings.bInvertPitchTilt;
	CameraSensitivity = InCameraSettings.CameraSensitivity;
	CameraSmoothing = InCameraSettings.CameraSmoothing;
	SaveToConfig(ConfigIniOverride);
	SettingsChangedDelegate.Broadcast();
}

bool UMurimUserSettings::HasPendingDisplayChanges(
	EMurimWindowModeOption PendingMode,
	int32 PendingWidth,
	int32 PendingHeight,
	bool bPendingVSync) const
{
	if (PendingMode != WindowMode || bPendingVSync != bVSyncEnabled)
	{
		return true;
	}
	if (PendingMode == EMurimWindowModeOption::BorderlessWindowed)
	{
		return false;
	}
	return PendingWidth != ResolutionWidth || PendingHeight != ResolutionHeight;
}

bool UMurimUserSettings::HasPendingDisplayOrGraphicsChanges(const FMurimDisplayGraphicsSettings& Pending) const
{
	if (HasPendingDisplayChanges(Pending.WindowMode, Pending.Width, Pending.Height, Pending.bVSyncEnabled))
	{
		return true;
	}
	const float EffectivePendingScale = (Pending.UpscalerMode == EMurimUpscalerMode::DLAA)
		? 100.0f
		: FMath::Clamp(Pending.RenderScalePct, 50.0f, 100.0f);
	const float ClampedSharpness = FMath::Clamp(Pending.UpscalerSharpness, 0.0f, 1.0f);
	return Pending.GraphicsQualityPreset != GraphicsQualityPreset
		|| Pending.UpscalerMode != UpscalerMode
		|| !FMath::IsNearlyEqual(EffectivePendingScale, RenderScalePct, 0.1f)
		|| !FMath::IsNearlyEqual(ClampedSharpness, UpscalerSharpness, 0.005f);
}

FMurimDisplayGraphicsSettings UMurimUserSettings::GetDisplayGraphicsSettings() const
{
	FMurimDisplayGraphicsSettings Out;
	Out.WindowMode = WindowMode;
	Out.Width = ResolutionWidth;
	Out.Height = ResolutionHeight;
	Out.bVSyncEnabled = bVSyncEnabled;
	Out.GraphicsQualityPreset = GraphicsQualityPreset;
	Out.UpscalerMode = UpscalerMode;
	Out.RenderScalePct = RenderScalePct;
	Out.UpscalerSharpness = UpscalerSharpness;
	return Out;
}

FMurimCameraUserSettings UMurimUserSettings::GetCameraUserSettings() const
{
	FMurimCameraUserSettings Out;
	Out.bScreenEdgePanning = bScreenEdgePanning;
	Out.bZoomToCursor = bZoomToCursor;
	Out.bAutoPitchOnZoom = bAutoPitchOnZoom;
	Out.bInvertOrbitYaw = bInvertOrbitYaw;
	Out.bInvertPitchTilt = bInvertPitchTilt;
	Out.CameraSensitivity = CameraSensitivity;
	Out.CameraSmoothing = CameraSmoothing;
	return Out;
}

bool UMurimUserSettings::IsResolutionDropdownEnabled(EMurimWindowModeOption InWindowMode)
{
	return InWindowMode != EMurimWindowModeOption::BorderlessWindowed;
}

bool UMurimUserSettings::IsRenderScaleSliderEnabled(EMurimUpscalerMode InUpscalerMode)
{
	return InUpscalerMode != EMurimUpscalerMode::DLAA;
}

FIntPoint UMurimUserSettings::ClampWindowResolution(const FIntPoint& RequestedSize)
{
	return FIntPoint(
		FMath::Max(MurimConfigLimits::MinViewportWidth, RequestedSize.X),
		FMath::Max(MurimConfigLimits::MinViewportHeight, RequestedSize.Y));
}

FWindowSizeLimits UMurimUserSettings::BuildMinWindowSizeLimits()
{
	FWindowSizeLimits Limits;
	Limits.SetMinWidth(static_cast<float>(MurimConfigLimits::MinViewportWidth));
	Limits.SetMinHeight(static_cast<float>(MurimConfigLimits::MinViewportHeight));
	return Limits;
}

void UMurimUserSettings::QueryDisplayCapabilities(
	TArray<FIntPoint>& OutAvailableResolutions,
	FIntPoint& OutNativeResolution)
{
	OutAvailableResolutions.Reset();
	OutNativeResolution = FIntPoint(1920, 1080);

	FDisplayMetrics DisplayMetrics;
	if (FSlateApplication::IsInitialized())
	{
		FDisplayMetrics::RebuildDisplayMetrics(DisplayMetrics);
		if (DisplayMetrics.PrimaryDisplayWidth >= MurimConfigLimits::MinViewportWidth
			&& DisplayMetrics.PrimaryDisplayHeight >= MurimConfigLimits::MinViewportHeight)
		{
			OutNativeResolution = FIntPoint(DisplayMetrics.PrimaryDisplayWidth, DisplayMetrics.PrimaryDisplayHeight);
		}
	}

	FScreenResolutionArray RhiResolutions;
	if (RHIGetAvailableResolutions(RhiResolutions, true))
	{
		for (const FScreenResolutionRHI& Res : RhiResolutions)
		{
			const int32 W = static_cast<int32>(Res.Width);
			const int32 H = static_cast<int32>(Res.Height);
			if (IsSupportedDesktopAspect(FIntPoint(W, H)))
			{
				OutAvailableResolutions.AddUnique(FIntPoint(W, H));
			}
		}
	}

	if (OutAvailableResolutions.Num() == 0)
	{
		OutAvailableResolutions.Add(FIntPoint(1280, 720));
		OutAvailableResolutions.Add(FIntPoint(1600, 900));
		OutAvailableResolutions.Add(FIntPoint(1920, 1080));
		OutAvailableResolutions.AddUnique(OutNativeResolution);
	}
}

TArray<FIntPoint> UMurimUserSettings::BuildSupportedDesktopResolutions(
	const TArray<FIntPoint>& AvailableResolutionsOverride,
	const FIntPoint& NativeResolutionOverride)
{
	TArray<FIntPoint> Available;
	FIntPoint Native;
	if (AvailableResolutionsOverride.Num() > 0)
	{
		Available = AvailableResolutionsOverride;
		Native = (NativeResolutionOverride.X > 0 && NativeResolutionOverride.Y > 0)
			? NativeResolutionOverride
			: Available.Last();
	}
	else
	{
		QueryDisplayCapabilities(Available, Native);
		if (NativeResolutionOverride.X > 0 && NativeResolutionOverride.Y > 0)
		{
			Native = NativeResolutionOverride;
		}
	}

	TArray<FIntPoint> Filtered;
	for (const FIntPoint& Candidate : Available)
	{
		if (IsSupportedDesktopAspect(Candidate) && Candidate.X <= Native.X && Candidate.Y <= Native.Y)
		{
			Filtered.AddUnique(Candidate);
		}
	}
	Filtered.Sort([](const FIntPoint& A, const FIntPoint& B)
	{
		return (A.X != B.X) ? (A.X < B.X) : (A.Y < B.Y);
	});
	return Filtered;
}

TArray<FIntPoint> UMurimUserSettings::BuildSupported16x9Resolutions(
	const TArray<FIntPoint>& AvailableResolutionsOverride,
	const FIntPoint& NativeResolutionOverride)
{
	return BuildSupportedDesktopResolutions(AvailableResolutionsOverride, NativeResolutionOverride);
}

TArray<EMurimUpscalerMode> UMurimUserSettings::QueryAvailableUpscalerModes()
{
	TArray<EMurimUpscalerMode> Modes;
	Modes.Add(EMurimUpscalerMode::TSR);
	if (ProbeUpscalerModule(TEXT("DLSS")))
	{
		Modes.Add(EMurimUpscalerMode::DLSS);
		Modes.Add(EMurimUpscalerMode::DLAA);
	}
	if (ProbeUpscalerModule(TEXT("FFXFSR3")) || ProbeUpscalerModule(TEXT("FSR2")))
	{
		Modes.Add(EMurimUpscalerMode::FSR);
	}
	if (ProbeUpscalerModule(TEXT("XeSSPlugin")) || ProbeUpscalerModule(TEXT("XeSS")))
	{
		Modes.Add(EMurimUpscalerMode::XeSS);
	}
	return Modes;
}

bool UMurimUserSettings::IsUpscalerModeSupported(EMurimUpscalerMode Mode)
{
	if (Mode == EMurimUpscalerMode::TSR)
	{
		return true;
	}
	return QueryAvailableUpscalerModes().Contains(Mode);
}

bool UMurimUserSettings::IsResolutionSupported(
	const FIntPoint& Target,
	const TArray<FIntPoint>& Available,
	const FIntPoint& Native)
{
	if (!IsSupportedDesktopAspect(Target))
	{
		return false;
	}
	if (Target.X > Native.X || Target.Y > Native.Y)
	{
		return false;
	}
	for (const FIntPoint& Entry : Available)
	{
		if (Entry == Target)
		{
			return true;
		}
	}
	return false;
}

void UMurimUserSettings::ApplyToEngineViewport()
{
	if (!GEngine || !GEngine->GameViewport)
	{
		return;
	}
	if (UGameUserSettings* EngineSettings = GEngine->GetGameUserSettings())
	{
		EngineSettings->SetScreenResolution(FIntPoint(ResolutionWidth, ResolutionHeight));
		EngineSettings->SetFullscreenMode(ToEngineWindowMode(WindowMode));
		EngineSettings->SetVSyncEnabled(bVSyncEnabled);
		EngineSettings->ApplySettings(false);
	}
}

void UMurimUserSettings::ApplyGraphicsToEngine()
{
	SanitizeSettings();
	const int32 QualityLevel = FMath::Clamp(static_cast<int32>(GraphicsQualityPreset), 1, 4);
	const float EffectiveScale = (UpscalerMode == EMurimUpscalerMode::DLAA)
		? 100.0f
		: FMath::Clamp(RenderScalePct, 50.0f, 100.0f);

	Scalability::FQualityLevels Levels = Scalability::GetQualityLevels();
	Levels.SetFromSingleQualityLevel(QualityLevel);
	Levels.ResolutionQuality = EffectiveScale;
	Scalability::SetQualityLevels(Levels);

	SetTypedFloatCVar(TEXT("r.ScreenPercentage"), EffectiveScale);
	SetTypedFloatCVar(TEXT("r.Tonemapper.Sharpen"), UpscalerSharpness);
	if (UpscalerMode == EMurimUpscalerMode::TSR)
	{
		SetTypedIntCVar(TEXT("r.AntiAliasingMethod"), 4);
	}
}

FString UMurimUserSettings::ResolveConfigIniPath(const FString& ConfigIniOverride) const
{
	return ConfigIniOverride.IsEmpty() ? GGameUserSettingsIni : ConfigIniOverride;
}
