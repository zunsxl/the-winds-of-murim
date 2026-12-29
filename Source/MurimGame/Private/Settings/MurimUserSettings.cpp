#include "Settings/MurimUserSettings.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/GameUserSettings.h"
#include "GenericPlatform/GenericApplication.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/CoreDelegates.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "RHI.h"
#include "Scalability.h"
#include "UnrealClient.h"
#include "UnrealEngine.h"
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

	void SetTypedFloatCVar(const TCHAR* Name, float Value, bool bForce = false)
	{
		if (IConsoleVariable* CVar = IConsoleManager::Get().FindConsoleVariable(Name))
		{
			if (bForce || !FMath::IsNearlyEqual(CVar->GetFloat(), Value, 1e-4f))
			{
				CVar->Set(Value, ECVF_SetByGameSetting);
			}
		}
	}

	void SetTypedIntCVar(const TCHAR* Name, int32 Value, bool bForce = false)
	{
		if (IConsoleVariable* CVar = IConsoleManager::Get().FindConsoleVariable(Name))
		{
			if (bForce || CVar->GetInt() != Value)
			{
				CVar->Set(Value, ECVF_SetByGameSetting);
			}
		}
	}

	FIntPoint QueryNativeDisplayResolution()
	{
		FDisplayMetrics DisplayMetrics;
		if (FSlateApplication::IsInitialized())
		{
			FSlateApplication::Get().GetInitialDisplayMetrics(DisplayMetrics);
		}
		else
		{
			FDisplayMetrics::RebuildDisplayMetrics(DisplayMetrics);
		}
		if (DisplayMetrics.PrimaryDisplayWidth >= MurimConfigLimits::MinViewportWidth
			&& DisplayMetrics.PrimaryDisplayHeight >= MurimConfigLimits::MinViewportHeight)
		{
			return FIntPoint(DisplayMetrics.PrimaryDisplayWidth, DisplayMetrics.PrimaryDisplayHeight);
		}
		return FIntPoint(1920, 1080);
	}

	void ApplyScalabilityAndGraphicsCVars(int32 QualityLevel, float EffectiveScale, float Sharpness, bool bForceApply)
	{
		Scalability::FQualityLevels Levels = Scalability::GetQualityLevels();
		Levels.SetFromSingleQualityLevel(QualityLevel);
		Levels.ResolutionQuality = EffectiveScale;
		if (bForceApply || Scalability::GetQualityLevels() != Levels)
		{
			Scalability::SetQualityLevels(Levels);
		}
		if (GEngine)
		{
			if (UGameUserSettings* EngineSettings = GEngine->GetGameUserSettings())
			{
				EngineSettings->ScalabilityQuality = Levels;
			}
		}

		// Low, Medium, High, Epic, Cine. UE 5.8 adds a fixed +16 MiB Nanite root-page overhead on top of these
		// pools; sized to eliminate Nanite page eviction and eave collapse across traversal inside the 8 GB VRAM budget.
		static constexpr int32 NanitePoolMiBByQuality[5] = {256, 320, 384, 448, 512};
		SetTypedIntCVar(TEXT("r.Nanite.Streaming.StreamingPoolSize"), NanitePoolMiBByQuality[QualityLevel], bForceApply);
		SetTypedFloatCVar(TEXT("r.ScreenPercentage"), EffectiveScale, bForceApply);
		SetTypedFloatCVar(TEXT("r.Tonemapper.Sharpen"), Sharpness, bForceApply);
		SetTypedIntCVar(TEXT("r.AntiAliasingMethod"), 4, bForceApply);
	}

	struct FEarlyStartupSettings
	{
		EMurimWindowModeOption WindowMode = EMurimWindowModeOption::BorderlessWindowed;
		int32 Width = 1920;
		int32 Height = 1080;
		bool bVSyncEnabled = true;
		int32 QualityLevel = static_cast<int32>(EMurimGraphicsQualityPreset::High);
		float RenderScalePct = 100.0f;
		float Sharpness = 0.35f;
	};

	EMurimWindowModeOption ParseWindowModeConfigValue(const FString& Raw)
	{
		const FString Trimmed = Raw.TrimStartAndEnd();
		if (Trimmed.Equals(TEXT("Fullscreen"), ESearchCase::IgnoreCase) || Trimmed == TEXT("0"))
		{
			return EMurimWindowModeOption::Fullscreen;
		}
		if (Trimmed.Equals(TEXT("Windowed"), ESearchCase::IgnoreCase) || Trimmed == TEXT("2"))
		{
			return EMurimWindowModeOption::Windowed;
		}
		return EMurimWindowModeOption::BorderlessWindowed;
	}

	int32 ParseQualityPresetConfigValue(const FString& Raw)
	{
		const FString Trimmed = Raw.TrimStartAndEnd();
		static const TCHAR* const Names[] = {TEXT("Low"), TEXT("Medium"), TEXT("High"), TEXT("Epic"), TEXT("Cinematic")};
		for (int32 Idx = 0; Idx < UE_ARRAY_COUNT(Names); ++Idx)
		{
			if (Trimmed.Equals(Names[Idx], ESearchCase::IgnoreCase))
			{
				return Idx;
			}
		}
		int32 ParsedInt = -1;
		if (LexTryParseString(ParsedInt, *Trimmed) && ParsedInt >= 0 && ParsedInt <= 4)
		{
			return ParsedInt;
		}
		return static_cast<int32>(EMurimGraphicsQualityPreset::High);
	}

	void ReadEarlyStartupSettingsFromConfig(const FString& IniPath, FEarlyStartupSettings& Out)
	{
		if (!GConfig)
		{
			return;
		}
		const TCHAR* Section = TEXT("/Script/MurimGame.MurimUserSettings");
		FString RawStr;
		if (GConfig->GetString(Section, TEXT("WindowMode"), RawStr, IniPath))
		{
			Out.WindowMode = ParseWindowModeConfigValue(RawStr);
		}
		GConfig->GetInt(Section, TEXT("ResolutionWidth"), Out.Width, IniPath);
		GConfig->GetInt(Section, TEXT("ResolutionHeight"), Out.Height, IniPath);
		GConfig->GetBool(Section, TEXT("bVSyncEnabled"), Out.bVSyncEnabled, IniPath);
		if (GConfig->GetString(Section, TEXT("GraphicsQualityPreset"), RawStr, IniPath))
		{
			Out.QualityLevel = ParseQualityPresetConfigValue(RawStr);
		}
		if (GConfig->GetFloat(Section, TEXT("RenderScalePct"), Out.RenderScalePct, IniPath))
		{
			Out.RenderScalePct = FMath::IsFinite(Out.RenderScalePct)
				? FMath::Clamp(Out.RenderScalePct, 50.0f, 100.0f)
				: 100.0f;
		}
		if (GConfig->GetFloat(Section, TEXT("UpscalerSharpness"), Out.Sharpness, IniPath))
		{
			Out.Sharpness = FMath::IsFinite(Out.Sharpness)
				? FMath::Clamp(Out.Sharpness, 0.0f, 1.0f)
				: 0.35f;
		}
	}

	struct FEnumConfigSpec
	{
		const TCHAR* Key;
		const TCHAR* const* Names;
		int32 Count;
		int32 MinIdx;
		int32 DefaultIdx;
	};

	const TCHAR* const GPresetNames[] = {TEXT("Low"), TEXT("Medium"), TEXT("High"), TEXT("Epic"), TEXT("Cinematic")};
	const TCHAR* const GUpscalerNames[] = {TEXT("TSR"), TEXT("DLSS"), TEXT("DLAA"), TEXT("FSR"), TEXT("XeSS")};

	const TCHAR* GetUpscalerModeDisplayName(EMurimUpscalerMode Mode)
	{
		const int32 Idx = static_cast<int32>(Mode);
		if (Idx >= 0 && Idx < UE_ARRAY_COUNT(GUpscalerNames))
		{
			return GUpscalerNames[Idx];
		}
		return TEXT("Unknown");
	}

#if !UE_BUILD_SHIPPING
	struct FPlaytestIniState
	{
		bool bActive = false;
		FString RelativePath;
		FString ResolvedPath;
		FString SavedEngineIniPath;
		bool bHasSavedEngineIniPath = false;
	};

	FPlaytestIniState& GetPlaytestIniState()
	{
		static FPlaytestIniState State;
		return State;
	}

	bool ContainsOnlySafeIniPathChars(const FString& InStr)
	{
		for (TCHAR Ch : InStr)
		{
			const bool bAlphaNum = (Ch >= TEXT('a') && Ch <= TEXT('z'))
				|| (Ch >= TEXT('A') && Ch <= TEXT('Z'))
				|| (Ch >= TEXT('0') && Ch <= TEXT('9'));
			if (!bAlphaNum && Ch != TEXT('/') && Ch != TEXT('_') && Ch != TEXT('-') && Ch != TEXT('.'))
			{
				return false;
			}
		}
		return !InStr.IsEmpty();
	}
#endif

	void NormalizeEnumConfigKey(const FString& IniPath, const FEnumConfigSpec& Spec)
	{
		if (!GConfig)
		{
			return;
		}
		const TCHAR* Section = TEXT("/Script/MurimGame.MurimUserSettings");
		FString Raw;
		if (!GConfig->GetString(Section, Spec.Key, Raw, IniPath))
		{
			return;
		}
		Raw = Raw.TrimStartAndEnd();
		for (int32 Idx = 0; Idx < Spec.Count; ++Idx)
		{
			if (Raw == Spec.Names[Idx])
			{
				return;
			}
		}
		int32 ParsedInt = -1;
		const int32 MaxIdx = Spec.MinIdx + Spec.Count - 1;
		const bool bOk = LexTryParseString(ParsedInt, *Raw) && ParsedInt >= Spec.MinIdx && ParsedInt <= MaxIdx;
		if (!bOk)
		{
			UE_LOG(
				LogMurimGame,
				Warning,
				TEXT("Setting '%s' had unsupported config value; falling back to '%s'."),
				Spec.Key,
				Spec.Names[Spec.DefaultIdx - Spec.MinIdx]);
		}
		const int32 ResolvedSlot = bOk ? (ParsedInt - Spec.MinIdx) : (Spec.DefaultIdx - Spec.MinIdx);
		GConfig->SetString(Section, Spec.Key, Spec.Names[ResolvedSlot], IniPath);
	}
}

UMurimUserSettings* UMurimUserSettings::Get()
{
	return GetMutableDefault<UMurimUserSettings>();
}

void UMurimUserSettings::SanitizeSettings()
{
	const int32 RawPreset = static_cast<int32>(GraphicsQualityPreset);
	if (RawPreset < static_cast<int32>(EMurimGraphicsQualityPreset::Low)
		|| RawPreset > static_cast<int32>(EMurimGraphicsQualityPreset::Cinematic))
	{
		GraphicsQualityPreset = EMurimGraphicsQualityPreset::High;
	}

	const int32 RawUpscaler = static_cast<int32>(UpscalerMode);
	if (RawUpscaler < 0 || RawUpscaler > static_cast<int32>(EMurimUpscalerMode::XeSS)
		|| !IsUpscalerModeSupported(UpscalerMode))
	{
		UE_LOG(
			LogMurimGame,
			Warning,
			TEXT("Setting 'UpscalerMode' requested unsupported mode '%s'; falling back to 'TSR'."),
			GetUpscalerModeDisplayName(UpscalerMode));
		UpscalerMode = EMurimUpscalerMode::TSR;
	}

	if (!FMath::IsFinite(RenderScalePct))
	{
		RenderScalePct = 100.0f;
	}
	RenderScalePct = FMath::Clamp(RenderScalePct, 50.0f, 100.0f);

	if (!FMath::IsFinite(UpscalerSharpness))
	{
		UpscalerSharpness = 0.35f;
	}
	UpscalerSharpness = FMath::Clamp(UpscalerSharpness, 0.0f, 1.0f);

	if (!FMath::IsFinite(MouseLookSensitivity))
	{
		MouseLookSensitivity = 1.0f;
	}
	MouseLookSensitivity = FMath::Clamp(MouseLookSensitivity, 0.25f, 2.50f);

	if (!FMath::IsFinite(BaseFlightSpeedCmPerSec))
	{
		BaseFlightSpeedCmPerSec = 600.0f;
	}
	BaseFlightSpeedCmPerSec = FMath::Clamp(BaseFlightSpeedCmPerSec, 300.0f, 1800.0f);
	SanitizeHeroSettings();
}

void UMurimUserSettings::SanitizeHeroSettings()
{
	const FMurimHeroUserSettings Defaults;
	HeroFovDeg = FMath::Clamp(FMath::IsFinite(HeroFovDeg) ? HeroFovDeg : Defaults.FovDeg,
	                          MurimHeroSettingLimits::MinFovDeg, MurimHeroSettingLimits::MaxFovDeg);
	HeroDistanceScale =
	    FMath::Clamp(FMath::IsFinite(HeroDistanceScale) ? HeroDistanceScale : Defaults.DistanceScale,
	                 MurimHeroSettingLimits::MinDistanceScale, MurimHeroSettingLimits::MaxDistanceScale);
}

void UMurimUserSettings::LoadFromConfig(const FString& ConfigIniOverride)
{
	const FString IniPath = ResolveConfigIniPath(ConfigIniOverride);
	if (UMurimUserSettings* DefaultSettings = Get())
	{
		if (DefaultSettings == this)
		{
			if (bHasDeferredConfigSave && (DeferredSaveIniPath.IsEmpty() || DeferredSaveIniPath == IniPath))
			{
				FlushDeferredConfigSave();
			}
		}
		else if (DefaultSettings->bHasDeferredConfigSave && DefaultSettings->DeferredSaveIniPath == IniPath)
		{
			DefaultSettings->FlushDeferredConfigSave();
		}
	}
	if (GConfig)
	{
		bool bIsExplicitFile = !ConfigIniOverride.IsEmpty();
#if !UE_BUILD_SHIPPING
		bIsExplicitFile = bIsExplicitFile || IsPlaytestIniIsolated();
#endif
		// GGameUserSettingsIni is a logical config branch name in UE 5.8 (already loaded by GConfig);
		// only explicit filesystem override/playtest paths need UnloadFile + LoadFile.
		if (bIsExplicitFile)
		{
			GConfig->UnloadFile(IniPath);
			GConfig->LoadFile(IniPath);
		}
		NormalizeEnumConfigKey(
			IniPath, FEnumConfigSpec{TEXT("GraphicsQualityPreset"), GPresetNames, UE_ARRAY_COUNT(GPresetNames), 0, 2});
		NormalizeEnumConfigKey(
			IniPath, FEnumConfigSpec{TEXT("UpscalerMode"), GUpscalerNames, UE_ARRAY_COUNT(GUpscalerNames), 0, 0});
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
	if (DeferredSaveIniPath.IsEmpty() || DeferredSaveIniPath == IniPath)
	{
		bHasDeferredConfigSave = false;
		DeferredSaveIniPath.Reset();
	}
}

namespace
{
	FDelegateHandle GPreExitDeferredSaveHandle;
}

void UMurimUserSettings::MarkDeferredConfigSave(const FString& IniPath)
{
	bHasDeferredConfigSave = true;
	DeferredSaveIniPath = IniPath;
	if (!GPreExitDeferredSaveHandle.IsValid())
	{
		GPreExitDeferredSaveHandle = FCoreDelegates::OnPreExit.AddStatic([]()
		{
			if (!UObjectInitialized())
			{
				return;
			}
			if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
			{
				Settings->FlushDeferredConfigSave();
			}
		});
	}
}

void UMurimUserSettings::ShutdownDeferredConfigSave()
{
	if (UObjectInitialized())
	{
		if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
		{
			Settings->FlushDeferredConfigSave();
		}
	}
	if (GPreExitDeferredSaveHandle.IsValid())
	{
		FCoreDelegates::OnPreExit.Remove(GPreExitDeferredSaveHandle);
		GPreExitDeferredSaveHandle.Reset();
	}
}

void UMurimUserSettings::FlushDeferredConfigSave()
{
	if (!bHasDeferredConfigSave)
	{
		return;
	}
	const FString TargetIni = DeferredSaveIniPath;
	bHasDeferredConfigSave = false;
	DeferredSaveIniPath.Reset();
	SaveToConfig(TargetIni);
}

namespace
{
	void ResolveLaunchDisplayCapabilities(
		const TArray<FIntPoint>& AvailableResolutionsOverride,
		const FIntPoint& NativeResolutionOverride,
		bool bNeedAvailableList,
		TArray<FIntPoint>& OutAvailable,
		FIntPoint& OutNative)
	{
		OutNative = NativeResolutionOverride;
		if (AvailableResolutionsOverride.Num() > 0)
		{
			OutAvailable = AvailableResolutionsOverride;
			if (OutNative.X <= 0 || OutNative.Y <= 0)
			{
				OutNative = OutAvailable.Last();
			}
			return;
		}
		if (!bNeedAvailableList)
		{
			if (OutNative.X <= 0 || OutNative.Y <= 0)
			{
				OutNative = QueryNativeDisplayResolution();
			}
			return;
		}
		UMurimUserSettings::QueryDisplayCapabilities(OutAvailable, OutNative);
		if (NativeResolutionOverride.X > 0 && NativeResolutionOverride.Y > 0)
		{
			OutNative = NativeResolutionOverride;
		}
	}

#if !UE_BUILD_SHIPPING
	bool ApplyPlaytestCliResolutionOverride(
		const FString& IniPath,
		EMurimWindowModeOption& InOutWindowMode,
		int32& InOutWidth,
		int32& InOutHeight)
	{
		FString SavedWindowMode;
		const bool bHasSavedWindowMode = GConfig && GConfig->GetString(
			TEXT("/Script/MurimGame.MurimUserSettings"), TEXT("WindowMode"), SavedWindowMode, IniPath);
		const bool bCliWindowed = FParse::Param(FCommandLine::Get(), TEXT("Windowed"));
		int32 CliResX = 0;
		int32 CliResY = 0;
		const bool bHasCliRes = FParse::Value(FCommandLine::Get(), TEXT("ResX="), CliResX)
			&& FParse::Value(FCommandLine::Get(), TEXT("ResY="), CliResY)
			&& CliResX > 0 && CliResY > 0;
		if (bHasSavedWindowMode || (!bCliWindowed && !bHasCliRes))
		{
			return InOutWindowMode == EMurimWindowModeOption::Windowed;
		}
		if (bCliWindowed)
		{
			InOutWindowMode = EMurimWindowModeOption::Windowed;
		}
		if (bHasCliRes)
		{
			const FIntPoint Clamped = UMurimUserSettings::ClampWindowResolution(FIntPoint(CliResX, CliResY));
			InOutWidth = Clamped.X;
			InOutHeight = Clamped.Y;
			return true;
		}
		return false;
	}
#endif
	void ResolveEarlyStartupConfig(
		FEarlyStartupSettings& OutEarly,
		FIntPoint& OutTargetSize,
		EWindowMode::Type& OutEngineMode)
	{
#if !UE_BUILD_SHIPPING
		if (!UMurimUserSettings::IsPlaytestIniIsolated())
		{
			UMurimUserSettings::ConfigurePlaytestIniFromCommandLine();
		}
#endif

		FString IniPath = GGameUserSettingsIni;
#if !UE_BUILD_SHIPPING
		if (UMurimUserSettings::IsPlaytestIniIsolated())
		{
			IniPath = GetPlaytestIniState().ResolvedPath;
		}
#endif

		OutEarly = FEarlyStartupSettings{};
		ReadEarlyStartupSettingsFromConfig(IniPath, OutEarly);
#if !UE_BUILD_SHIPPING
		if (UMurimUserSettings::IsPlaytestIniIsolated())
		{
			ApplyPlaytestCliResolutionOverride(IniPath, OutEarly.WindowMode, OutEarly.Width, OutEarly.Height);
		}
#endif

		OutTargetSize = QueryNativeDisplayResolution();
		OutEngineMode = EWindowMode::WindowedFullscreen;
		if (OutEarly.WindowMode != EMurimWindowModeOption::BorderlessWindowed)
		{
			const FIntPoint Clamped = UMurimUserSettings::ClampWindowResolution(FIntPoint(OutEarly.Width, OutEarly.Height));
			if (IsSupportedDesktopAspect(Clamped))
			{
				OutTargetSize = Clamped;
				OutEngineMode = ToEngineWindowMode(OutEarly.WindowMode);
			}
		}
	}
}

void UMurimUserSettings::PreloadEarlyStartupSettings()
{
	FEarlyStartupSettings Early;
	FIntPoint TargetSize = FIntPoint::ZeroValue;
	EWindowMode::Type TargetEngineMode = EWindowMode::WindowedFullscreen;
	ResolveEarlyStartupConfig(Early, TargetSize, TargetEngineMode);

	if (GSystemResolution.ResX != TargetSize.X
		|| GSystemResolution.ResY != TargetSize.Y
		|| GSystemResolution.WindowMode != TargetEngineMode)
	{
		FSystemResolution::RequestResolutionChange(TargetSize.X, TargetSize.Y, TargetEngineMode);
	}

	ApplyScalabilityAndGraphicsCVars(Early.QualityLevel, Early.RenderScalePct, Early.Sharpness, false);
	SetTypedIntCVar(TEXT("r.VSync"), Early.bVSyncEnabled ? 1 : 0, false);
	IConsoleManager::Get().CallAllConsoleVariableSinks();
}

void UMurimUserSettings::SyncToEngineUserSettings(UGameUserSettings* EngineSettings, bool bApplyGraphicsCVars)
{
	if (!EngineSettings)
	{
		return;
	}

	FEarlyStartupSettings Early;
	FIntPoint TargetSize = FIntPoint::ZeroValue;
	EWindowMode::Type TargetEngineMode = EWindowMode::WindowedFullscreen;
	ResolveEarlyStartupConfig(Early, TargetSize, TargetEngineMode);

	if (EngineSettings->GetScreenResolution() != TargetSize || EngineSettings->GetFullscreenMode() != TargetEngineMode)
	{
		EngineSettings->SetScreenResolution(TargetSize);
		EngineSettings->SetFullscreenMode(TargetEngineMode);
		EngineSettings->ConfirmVideoMode();
	}
	EngineSettings->SetVSyncEnabled(Early.bVSyncEnabled);

	// Assign ScalabilityQuality after SetScreenResolution/SetFullscreenMode so UpdateResolutionQuality()
	// does not overwrite the saved RenderScalePct.
	Scalability::FQualityLevels Levels = Scalability::GetQualityLevels();
	Levels.SetFromSingleQualityLevel(Early.QualityLevel);
	Levels.ResolutionQuality = Early.RenderScalePct;
	EngineSettings->ScalabilityQuality = Levels;

	if (bApplyGraphicsCVars)
	{
		ApplyScalabilityAndGraphicsCVars(Early.QualityLevel, Early.RenderScalePct, Early.Sharpness, false);
		SetTypedIntCVar(TEXT("r.VSync"), Early.bVSyncEnabled ? 1 : 0, false);
		IConsoleManager::Get().CallAllConsoleVariableSinks();
	}
}

bool UMurimUserSettings::ValidateAndApplyOnLaunch(
	const TArray<FIntPoint>& AvailableResolutionsOverride,
	const FIntPoint& NativeResolutionOverride,
	const FString& ConfigIniOverride)
{
#if !UE_BUILD_SHIPPING
	if (ConfigIniOverride.IsEmpty() && !IsPlaytestIniIsolated())
	{
		ConfigurePlaytestIniFromCommandLine();
	}
#endif
	LoadFromConfig(ConfigIniOverride);
	bDidFallbackToNativeBorderless = false;

	bool bBypassDesktopCapForPlaytest = false;
#if !UE_BUILD_SHIPPING
	if (ConfigIniOverride.IsEmpty() && IsPlaytestIniIsolated())
	{
		bBypassDesktopCapForPlaytest = ApplyPlaytestCliResolutionOverride(
			ResolveConfigIniPath(ConfigIniOverride), WindowMode, ResolutionWidth, ResolutionHeight);
	}
#endif

	const bool bNeedCheck = (WindowMode != EMurimWindowModeOption::BorderlessWindowed) && !bBypassDesktopCapForPlaytest;
	TArray<FIntPoint> Available;
	FIntPoint Native;
	ResolveLaunchDisplayCapabilities(
		AvailableResolutionsOverride, NativeResolutionOverride, bNeedCheck, Available, Native);

	const FIntPoint Requested(ResolutionWidth, ResolutionHeight);
	if (!IsSupportedDesktopAspect(Requested) || (bNeedCheck && !IsResolutionSupported(Requested, Available, Native)))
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

	ApplyGraphicsToEngine(false);
	ApplyToEngineViewport(bDidFallbackToNativeBorderless && ConfigIniOverride.IsEmpty());
	GraphicsSettingsChangedDelegate.Broadcast();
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
	ApplyGraphicsToEngine(true);
	ApplyToEngineViewport(ConfigIniOverride.IsEmpty());
	GraphicsSettingsChangedDelegate.Broadcast();
	SettingsChangedDelegate.Broadcast();
	return !bDidFallbackToNativeBorderless;
}

void UMurimUserSettings::SetCameraSettingsImmediate(
	float InMouseLookSensitivity,
	bool bInInvertLookY,
	float InBaseFlightSpeedCmPerSec,
	const FString& ConfigIniOverride)
{
	FMurimCameraUserSettings Cam;
	Cam.MouseLookSensitivity = InMouseLookSensitivity;
	Cam.bInvertLookY = bInInvertLookY;
	Cam.BaseFlightSpeedCmPerSec = InBaseFlightSpeedCmPerSec;
	SetCameraUserSettings(Cam, ConfigIniOverride);
}

void UMurimUserSettings::SetCameraUserSettings(
	const FMurimCameraUserSettings& InCameraSettings,
	const FString& ConfigIniOverride)
{
	MouseLookSensitivity = InCameraSettings.MouseLookSensitivity;
	bInvertLookY = InCameraSettings.bInvertLookY;
	BaseFlightSpeedCmPerSec = InCameraSettings.BaseFlightSpeedCmPerSec;
	SaveToConfig(ConfigIniOverride);
	SettingsChangedDelegate.Broadcast();
}

void UMurimUserSettings::SetHeroUserSettings(
	const FMurimHeroUserSettings& InHeroSettings,
	const FString& ConfigIniOverride)
{
	HeroFovDeg = InHeroSettings.FovDeg;
	HeroDistanceScale = InHeroSettings.DistanceScale;
	bHeroRecenter = InHeroSettings.bRecenter;
	bHeroLeftShoulder = InHeroSettings.bLeftShoulder;
	bHeroMotionBlur = InHeroSettings.bMotionBlur;
	bHeroSprintToggle = InHeroSettings.bSprintToggle;
	SaveToConfig(ConfigIniOverride);
	SettingsChangedDelegate.Broadcast();
}

FMurimHeroUserSettings UMurimUserSettings::GetHeroUserSettings() const
{
	FMurimHeroUserSettings Out;
	Out.FovDeg = HeroFovDeg;
	Out.DistanceScale = HeroDistanceScale;
	Out.bRecenter = bHeroRecenter;
	Out.bLeftShoulder = bHeroLeftShoulder;
	Out.bMotionBlur = bHeroMotionBlur;
	Out.bSprintToggle = bHeroSprintToggle;
	return Out;
}

FMurimHeroCameraOptions UMurimUserSettings::GetHeroCameraOptions()
{
	FMurimHeroCameraOptions Out;
	if (const UMurimUserSettings* Settings = Get())
	{
		Out.FovDeg = Settings->HeroFovDeg;
		Out.DistanceScale = Settings->HeroDistanceScale;
		Out.Sensitivity = Settings->MouseLookSensitivity;
		Out.bInvertLookY = Settings->bInvertLookY;
		Out.bRecenter = Settings->bHeroRecenter;
		Out.bLeftShoulder = Settings->bHeroLeftShoulder;
		Out.bMotionBlur = Settings->bHeroMotionBlur;
	}
	return Out;
}

void UMurimUserSettings::RememberHeroShoulder(bool bLeft)
{
	UMurimUserSettings* Settings = Get();
	if (!Settings || Settings->bHeroLeftShoulder == bLeft)
	{
		return;
	}
	Settings->bHeroLeftShoulder = bLeft;
	const FString IniPath = Settings->ResolveConfigIniPath(FString());
	if (GConfig)
	{
		// Keep in-memory GConfig current without invoking SaveConfig/GConfig->Flush mid-sprint;
		// deferred flush persists on pause, title return, explicit save, reload, or exit.
		GConfig->SetBool(TEXT("/Script/MurimGame.MurimUserSettings"), TEXT("bHeroLeftShoulder"), bLeft, IniPath);
	}
	Settings->MarkDeferredConfigSave(IniPath);
	Settings->SettingsChangedDelegate.Broadcast();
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
	Out.MouseLookSensitivity = MouseLookSensitivity;
	Out.bInvertLookY = bInvertLookY;
	Out.BaseFlightSpeedCmPerSec = BaseFlightSpeedCmPerSec;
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
	// C-P2-1: Advertise only upscaler renderers vetted and wired into ApplyGraphicsToEngine().
	return {EMurimUpscalerMode::TSR};
}

bool UMurimUserSettings::IsUpscalerModeSupported(EMurimUpscalerMode Mode)
{
	return Mode == EMurimUpscalerMode::TSR;
}

FString UMurimUserSettings::GetActiveUpscalerRendererName()
{
	return TEXT("TSR");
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

void UMurimUserSettings::ApplyToEngineViewport(bool bPersistEngineSettings)
{
	if (!GEngine || !GEngine->GameViewport)
	{
		return;
	}
	UGameUserSettings* EngineSettings = GEngine->GetGameUserSettings();
	if (!EngineSettings)
	{
		return;
	}
	const EWindowMode::Type TargetMode = ToEngineWindowMode(WindowMode);
	FIntPoint CurrentSize(GSystemResolution.ResX, GSystemResolution.ResY);
	EWindowMode::Type CurrentMode = GSystemResolution.WindowMode;
	if (const FViewport* Viewport = GEngine->GameViewport->Viewport)
	{
		const FIntPoint LiveSize = Viewport->GetSizeXY();
		if (LiveSize.X > 0 && LiveSize.Y > 0)
		{
			CurrentSize = LiveSize;
		}
		CurrentMode = Viewport->GetWindowMode();
	}
	const bool bNeedResize = (CurrentSize.X != ResolutionWidth)
		|| (CurrentSize.Y != ResolutionHeight)
		|| (CurrentMode != TargetMode);

	EngineSettings->SetScreenResolution(FIntPoint(ResolutionWidth, ResolutionHeight));
	EngineSettings->SetFullscreenMode(TargetMode);
	EngineSettings->SetVSyncEnabled(bVSyncEnabled);
	if (bNeedResize)
	{
		EngineSettings->ApplyResolutionSettings(false);
	}
	else
	{
		EngineSettings->ConfirmVideoMode();
	}
	SetTypedIntCVar(TEXT("r.VSync"), bVSyncEnabled ? 1 : 0, bPersistEngineSettings);

#if !UE_BUILD_SHIPPING
	const bool bCanPersist = bPersistEngineSettings && !IsPlaytestIniIsolated();
#else
	const bool bCanPersist = bPersistEngineSettings;
#endif
	if (bCanPersist)
	{
		EngineSettings->SaveSettings();
	}
}

void UMurimUserSettings::ApplyGraphicsToEngine(bool bForceApply)
{
	SanitizeSettings();
	const int32 QualityLevel = FMath::Clamp(static_cast<int32>(GraphicsQualityPreset), 0, 4);
	const float EffectiveScale = FMath::Clamp(RenderScalePct, 50.0f, 100.0f);
	ApplyScalabilityAndGraphicsCVars(QualityLevel, EffectiveScale, UpscalerSharpness, bForceApply);
}

FString UMurimUserSettings::ResolveConfigIniPath(const FString& ConfigIniOverride) const
{
	if (!ConfigIniOverride.IsEmpty())
	{
		return ConfigIniOverride;
	}
#if !UE_BUILD_SHIPPING
	const FPlaytestIniState& State = GetPlaytestIniState();
	if (State.bActive && !State.ResolvedPath.IsEmpty())
	{
		return State.ResolvedPath;
	}
#endif
	return GGameUserSettingsIni;
}

#if !UE_BUILD_SHIPPING
bool UMurimUserSettings::ValidatePlaytestIniRelativePath(const FString& RawRelativePath, FString& OutResolvedPath)
{
	OutResolvedPath.Reset();
	FString Normalized = RawRelativePath.TrimStartAndEnd();
	Normalized.ReplaceInline(TEXT("\\"), TEXT("/"));
	if (!ContainsOnlySafeIniPathChars(Normalized))
	{
		return false;
	}
	if (Normalized.StartsWith(TEXT("/")) || Normalized.Contains(TEXT(":")))
	{
		return false;
	}
	if (!Normalized.StartsWith(TEXT("Saved/Playtest/"), ESearchCase::CaseSensitive)
		|| !Normalized.EndsWith(TEXT(".ini"), ESearchCase::IgnoreCase))
	{
		return false;
	}
	if (Normalized.Contains(TEXT("..")))
	{
		return false;
	}

	TArray<FString> Segments;
	Normalized.ParseIntoArray(Segments, TEXT("/"), false);
	if (Segments.Num() < 3)
	{
		return false;
	}
	for (const FString& Segment : Segments)
	{
		if (Segment.IsEmpty() || Segment == TEXT(".") || Segment == TEXT(".."))
		{
			return false;
		}
	}

	const FString PlaytestRoot = FPaths::ConvertRelativePathToFull(
		FPaths::Combine(FPaths::ProjectDir(), TEXT("Saved/Playtest")));
	const FString FullTarget = FPaths::ConvertRelativePathToFull(
		FPaths::Combine(FPaths::ProjectDir(), Normalized));
	const FString NormalizedRoot = PlaytestRoot.EndsWith(TEXT("/")) ? PlaytestRoot : (PlaytestRoot + TEXT("/"));
	if (!FullTarget.StartsWith(NormalizedRoot, ESearchCase::CaseSensitive))
	{
		return false;
	}

	OutResolvedPath = FullTarget;
	return true;
}

bool UMurimUserSettings::ConfigurePlaytestIniFromCommandLine(const TCHAR* CmdLine)
{
	const TCHAR* EffectiveCmdLine = CmdLine ? CmdLine : FCommandLine::Get();
	FString RawPlaytestIni;
	if (!FParse::Value(EffectiveCmdLine, TEXT("MurimPlaytestIni="), RawPlaytestIni))
	{
		return false;
	}

	FString ResolvedPath;
	if (!ValidatePlaytestIniRelativePath(RawPlaytestIni, ResolvedPath))
	{
		UE_LOG(
			LogMurimGame,
			Warning,
			TEXT("Rejected invalid -MurimPlaytestIni argument; path must stay inside Saved/Playtest/ and end with .ini."));
		return false;
	}

	FPlaytestIniState& State = GetPlaytestIniState();
	if (!State.bHasSavedEngineIniPath)
	{
		State.SavedEngineIniPath = GGameUserSettingsIni;
		State.bHasSavedEngineIniPath = true;
	}

	FString CleanRelative = RawPlaytestIni.TrimStartAndEnd();
	CleanRelative.ReplaceInline(TEXT("\\"), TEXT("/"));
	State.bActive = true;
	State.RelativePath = CleanRelative;
	State.ResolvedPath = ResolvedPath;

	IFileManager::Get().MakeDirectory(*FPaths::GetPath(ResolvedPath), true);
	GGameUserSettingsIni = ResolvedPath;
	if (GConfig)
	{
		GConfig->UnloadFile(ResolvedPath);
		GConfig->LoadFile(ResolvedPath);
	}
	// Read it now. Until then the game holds the player's own settings, and the first save would put them in this file.
	UMurimUserSettings* Settings = Cast<UMurimUserSettings>(StaticClass()->GetDefaultObject(false));
	if (Settings && IFileManager::Get().FileExists(*ResolvedPath))
	{
		Settings->LoadFromConfig();
	}
	return true;
}

void UMurimUserSettings::SetPlaytestIniOverrideForTest(const FString& ResolvedIniPath)
{
	FPlaytestIniState& State = GetPlaytestIniState();
	if (!State.bHasSavedEngineIniPath)
	{
		State.SavedEngineIniPath = GGameUserSettingsIni;
		State.bHasSavedEngineIniPath = true;
	}
	State.bActive = true;
	State.RelativePath = TEXT("Saved/Playtest/TestOverride.ini");
	State.ResolvedPath = ResolvedIniPath;
	if (!ResolvedIniPath.IsEmpty())
	{
		IFileManager::Get().MakeDirectory(*FPaths::GetPath(ResolvedIniPath), true);
		GGameUserSettingsIni = ResolvedIniPath;
	}
}

void UMurimUserSettings::ClearPlaytestIniOverrideForTest()
{
	FPlaytestIniState& State = GetPlaytestIniState();
	if (UMurimUserSettings* Settings = Get())
	{
		if (Settings->bHasDeferredConfigSave && Settings->DeferredSaveIniPath == State.ResolvedPath)
		{
			Settings->bHasDeferredConfigSave = false;
			Settings->DeferredSaveIniPath.Reset();
		}
	}
	State.bActive = false;
	State.RelativePath.Reset();
	if (!State.ResolvedPath.IsEmpty() && GConfig)
	{
		GConfig->UnloadFile(State.ResolvedPath);
	}
	State.ResolvedPath.Reset();
	if (State.bHasSavedEngineIniPath)
	{
		GGameUserSettingsIni = State.SavedEngineIniPath;
	}
}

bool UMurimUserSettings::IsPlaytestIniIsolated()
{
	const FPlaytestIniState& State = GetPlaytestIniState();
	return State.bActive && !State.ResolvedPath.IsEmpty();
}

FString UMurimUserSettings::GetPlaytestIniRelativePath()
{
	return GetPlaytestIniState().RelativePath;
}
#endif
