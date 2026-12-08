#include "Settings/MurimUserSettings.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/GameUserSettings.h"
#include "GenericPlatform/GenericApplication.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/CoreDelegates.h"
#include "RHI.h"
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

	bool Is16x9Resolution(const FIntPoint& Res)
	{
		return Res.X >= MurimConfigLimits::MinViewportWidth
			&& Res.Y >= MurimConfigLimits::MinViewportHeight
			&& (Res.X * 9 == Res.Y * 16);
	}
}

UMurimUserSettings* UMurimUserSettings::Get()
{
	return GetMutableDefault<UMurimUserSettings>();
}

void UMurimUserSettings::LoadFromConfig(const FString& ConfigIniOverride)
{
	const FString IniPath = ResolveConfigIniPath(ConfigIniOverride);
	if (GConfig)
	{
		GConfig->LoadFile(IniPath);
	}
	LoadConfig(nullptr, *IniPath);
	CameraSensitivity = FMath::Clamp(CameraSensitivity, 0.25f, 2.50f);
}

void UMurimUserSettings::SaveToConfig(const FString& ConfigIniOverride)
{
	const FString IniPath = ResolveConfigIniPath(ConfigIniOverride);
	CameraSensitivity = FMath::Clamp(CameraSensitivity, 0.25f, 2.50f);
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
	const bool bValidSize = Requested.X >= MurimConfigLimits::MinViewportWidth
		&& Requested.Y >= MurimConfigLimits::MinViewportHeight;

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
	TArray<FIntPoint> Available;
	FIntPoint Native;
	QueryDisplayCapabilities(Available, Native);

	WindowMode = InWindowMode;
	bVSyncEnabled = bInVSyncEnabled;
	bDidFallbackToNativeBorderless = false;

	if (WindowMode == EMurimWindowModeOption::BorderlessWindowed)
	{
		ResolutionWidth = Native.X;
		ResolutionHeight = Native.Y;
	}
	else
	{
		const FIntPoint Clamped = ClampWindowResolution(FIntPoint(InWidth, InHeight));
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
	SettingsChangedDelegate.Broadcast();
	return !bDidFallbackToNativeBorderless;
}

void UMurimUserSettings::SetCameraSettingsImmediate(
	bool bInScreenEdgePanning,
	float InCameraSensitivity,
	const FString& ConfigIniOverride)
{
	bScreenEdgePanning = bInScreenEdgePanning;
	CameraSensitivity = FMath::Clamp(InCameraSensitivity, 0.25f, 2.50f);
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

bool UMurimUserSettings::IsResolutionDropdownEnabled(EMurimWindowModeOption InWindowMode)
{
	return InWindowMode != EMurimWindowModeOption::BorderlessWindowed;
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
			if (W >= MurimConfigLimits::MinViewportWidth && H >= MurimConfigLimits::MinViewportHeight)
			{
				OutAvailableResolutions.AddUnique(FIntPoint(W, H));
			}
		}
	}

	if (OutAvailableResolutions.Num() == 0)
	{
		OutAvailableResolutions.Add(FIntPoint(1280, 720));
		OutAvailableResolutions.Add(FIntPoint(1600, 900));
		OutAvailableResolutions.AddUnique(OutNativeResolution);
	}
}

TArray<FIntPoint> UMurimUserSettings::BuildSupported16x9Resolutions(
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
		if (Is16x9Resolution(Candidate) && Candidate.X <= Native.X && Candidate.Y <= Native.Y)
		{
			Filtered.AddUnique(Candidate);
		}
	}
	Filtered.Sort([](const FIntPoint& A, const FIntPoint& B)
	{
		return A.X < B.X;
	});
	return Filtered;
}

bool UMurimUserSettings::IsResolutionSupported(
	const FIntPoint& Target,
	const TArray<FIntPoint>& Available,
	const FIntPoint& Native)
{
	if (Target.X < MurimConfigLimits::MinViewportWidth || Target.Y < MurimConfigLimits::MinViewportHeight)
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

FString UMurimUserSettings::ResolveConfigIniPath(const FString& ConfigIniOverride) const
{
	return ConfigIniOverride.IsEmpty() ? GGameUserSettingsIni : ConfigIniOverride;
}
