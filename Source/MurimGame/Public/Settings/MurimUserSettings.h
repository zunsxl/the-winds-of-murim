#pragma once

#include "Core/MurimGameTypes.h"
#include "CoreMinimal.h"
#include "GenericPlatform/GenericWindowDefinition.h"
#include "UObject/Object.h"
#include "MurimUserSettings.generated.h"

DECLARE_MULTICAST_DELEGATE(FOnMurimUserSettingsChanged);

/**
 * Persistent Display and Camera preferences stored in GameUserSettings.ini.
 * Enforces 1280x720 minimum resize limits and falls back to native Borderless Windowed
 * when a saved resolution is unavailable on the active monitor.
 */
UCLASS(Config = GameUserSettings)
class MURIMGAME_API UMurimUserSettings : public UObject
{
	GENERATED_BODY()

public:
	static UMurimUserSettings* Get();

	void LoadFromConfig(const FString& ConfigIniOverride = FString());
	void SaveToConfig(const FString& ConfigIniOverride = FString());

	bool ValidateAndApplyOnLaunch(
		const TArray<FIntPoint>& AvailableResolutionsOverride = TArray<FIntPoint>(),
		const FIntPoint& NativeResolutionOverride = FIntPoint::ZeroValue,
		const FString& ConfigIniOverride = FString());

	bool ApplyDisplaySettings(
		EMurimWindowModeOption InWindowMode,
		int32 InWidth,
		int32 InHeight,
		bool bInVSyncEnabled,
		const FString& ConfigIniOverride = FString());

	void SetCameraSettingsImmediate(
		bool bInScreenEdgePanning,
		float InCameraSensitivity,
		const FString& ConfigIniOverride = FString());

	bool HasPendingDisplayChanges(
		EMurimWindowModeOption PendingMode,
		int32 PendingWidth,
		int32 PendingHeight,
		bool bPendingVSync) const;

	static bool IsResolutionDropdownEnabled(EMurimWindowModeOption InWindowMode);
	static FIntPoint ClampWindowResolution(const FIntPoint& RequestedSize);
	static FWindowSizeLimits BuildMinWindowSizeLimits();

	static void QueryDisplayCapabilities(
		TArray<FIntPoint>& OutAvailableResolutions,
		FIntPoint& OutNativeResolution);

	static TArray<FIntPoint> BuildSupported16x9Resolutions(
		const TArray<FIntPoint>& AvailableResolutionsOverride = TArray<FIntPoint>(),
		const FIntPoint& NativeResolutionOverride = FIntPoint::ZeroValue);

	EMurimWindowModeOption GetWindowMode() const { return WindowMode; }
	int32 GetResolutionWidth() const { return ResolutionWidth; }
	int32 GetResolutionHeight() const { return ResolutionHeight; }
	bool IsVSyncEnabled() const { return bVSyncEnabled; }
	bool IsScreenEdgePanningEnabled() const { return bScreenEdgePanning; }
	float GetCameraSensitivity() const { return CameraSensitivity; }
	bool DidLastLaunchFallback() const { return bDidFallbackToNativeBorderless; }

	FOnMurimUserSettingsChanged& OnSettingsChanged() { return SettingsChangedDelegate; }

private:
	static bool IsResolutionSupported(
		const FIntPoint& Target,
		const TArray<FIntPoint>& Available,
		const FIntPoint& Native);

	void ApplyToEngineViewport();
	FString ResolveConfigIniPath(const FString& ConfigIniOverride) const;

	UPROPERTY(Config)
	EMurimWindowModeOption WindowMode = EMurimWindowModeOption::BorderlessWindowed;

	UPROPERTY(Config)
	int32 ResolutionWidth = 1920;

	UPROPERTY(Config)
	int32 ResolutionHeight = 1080;

	UPROPERTY(Config)
	bool bVSyncEnabled = true;

	UPROPERTY(Config)
	bool bScreenEdgePanning = true;

	UPROPERTY(Config)
	float CameraSensitivity = 1.0f;

	bool bDidFallbackToNativeBorderless = false;
	FOnMurimUserSettingsChanged SettingsChangedDelegate;
};
