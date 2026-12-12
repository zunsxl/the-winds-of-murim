#pragma once

#include "Core/MurimGameTypes.h"
#include "CoreMinimal.h"
#include "GenericPlatform/GenericWindowDefinition.h"
#include "UObject/Object.h"
#include "MurimUserSettings.generated.h"

DECLARE_MULTICAST_DELEGATE(FOnMurimUserSettingsChanged);

/**
 * Persistent Display, Graphics Scalability, and Camera preferences stored in GameUserSettings.ini.
 * Enforces 1280x720 minimum resize limits, supports 16:9 / 16:10 / 21:9 desktop resolutions,
 * falls back to native Borderless Windowed on unavailable resolutions, and applies typed CVars.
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

	bool ApplyDisplayAndGraphicsSettings(
		const FMurimDisplayGraphicsSettings& InSettings,
		const FString& ConfigIniOverride = FString());

	void SetCameraSettingsImmediate(
		bool bInScreenEdgePanning,
		float InCameraSensitivity,
		const FString& ConfigIniOverride = FString());

	void SetCameraUserSettings(
		const FMurimCameraUserSettings& InCameraSettings,
		const FString& ConfigIniOverride = FString());

	bool HasPendingDisplayChanges(
		EMurimWindowModeOption PendingMode,
		int32 PendingWidth,
		int32 PendingHeight,
		bool bPendingVSync) const;

	bool HasPendingDisplayOrGraphicsChanges(const FMurimDisplayGraphicsSettings& Pending) const;

	FMurimDisplayGraphicsSettings GetDisplayGraphicsSettings() const;
	FMurimCameraUserSettings GetCameraUserSettings() const;

	static bool IsResolutionDropdownEnabled(EMurimWindowModeOption InWindowMode);
	static bool IsRenderScaleSliderEnabled(EMurimUpscalerMode InUpscalerMode);
	static FIntPoint ClampWindowResolution(const FIntPoint& RequestedSize);
	static FWindowSizeLimits BuildMinWindowSizeLimits();

	static void QueryDisplayCapabilities(
		TArray<FIntPoint>& OutAvailableResolutions,
		FIntPoint& OutNativeResolution);

	static TArray<FIntPoint> BuildSupportedDesktopResolutions(
		const TArray<FIntPoint>& AvailableResolutionsOverride = TArray<FIntPoint>(),
		const FIntPoint& NativeResolutionOverride = FIntPoint::ZeroValue);

	static TArray<FIntPoint> BuildSupported16x9Resolutions(
		const TArray<FIntPoint>& AvailableResolutionsOverride = TArray<FIntPoint>(),
		const FIntPoint& NativeResolutionOverride = FIntPoint::ZeroValue);

	static TArray<EMurimUpscalerMode> QueryAvailableUpscalerModes();
	static bool IsUpscalerModeSupported(EMurimUpscalerMode Mode);
	static FString GetActiveUpscalerRendererName();

#if !UE_BUILD_SHIPPING
	static bool ValidatePlaytestIniRelativePath(const FString& RawRelativePath, FString& OutResolvedPath);
	static bool ConfigurePlaytestIniFromCommandLine(const TCHAR* CmdLine = nullptr);
	static void SetPlaytestIniOverrideForTest(const FString& ResolvedIniPath);
	static void ClearPlaytestIniOverrideForTest();
	static bool IsPlaytestIniIsolated();
	static FString GetPlaytestIniRelativePath();
#endif

	EMurimWindowModeOption GetWindowMode() const { return WindowMode; }
	int32 GetResolutionWidth() const { return ResolutionWidth; }
	int32 GetResolutionHeight() const { return ResolutionHeight; }
	bool IsVSyncEnabled() const { return bVSyncEnabled; }
	EMurimGraphicsQualityPreset GetGraphicsQualityPreset() const { return GraphicsQualityPreset; }
	EMurimUpscalerMode GetUpscalerMode() const { return UpscalerMode; }
	float GetRenderScalePct() const { return RenderScalePct; }
	float GetUpscalerSharpness() const { return UpscalerSharpness; }
	bool IsScreenEdgePanningEnabled() const { return bScreenEdgePanning; }
	bool IsZoomToCursorEnabled() const { return bZoomToCursor; }
	bool IsAutoPitchOnZoomEnabled() const { return bAutoPitchOnZoom; }
	bool IsInvertOrbitYawEnabled() const { return bInvertOrbitYaw; }
	bool IsInvertPitchTiltEnabled() const { return bInvertPitchTilt; }
	float GetCameraSensitivity() const { return CameraSensitivity; }
	float GetCameraSmoothing() const { return CameraSmoothing; }
	bool DidLastLaunchFallback() const { return bDidFallbackToNativeBorderless; }

	FOnMurimUserSettingsChanged& OnSettingsChanged() { return SettingsChangedDelegate; }

private:
	static bool IsResolutionSupported(
		const FIntPoint& Target,
		const TArray<FIntPoint>& Available,
		const FIntPoint& Native);

	void SanitizeSettings();
	void ApplyToEngineViewport();
	void ApplyGraphicsToEngine();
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
	EMurimGraphicsQualityPreset GraphicsQualityPreset = EMurimGraphicsQualityPreset::High;

	UPROPERTY(Config)
	EMurimUpscalerMode UpscalerMode = EMurimUpscalerMode::TSR;

	UPROPERTY(Config)
	float RenderScalePct = 100.0f;

	UPROPERTY(Config)
	float UpscalerSharpness = 0.35f;

	UPROPERTY(Config)
	bool bScreenEdgePanning = true;

	UPROPERTY(Config)
	bool bZoomToCursor = true;

	UPROPERTY(Config)
	bool bAutoPitchOnZoom = true;

	UPROPERTY(Config)
	bool bInvertOrbitYaw = false;

	UPROPERTY(Config)
	bool bInvertPitchTilt = false;

	UPROPERTY(Config)
	float CameraSensitivity = 1.0f;

	UPROPERTY(Config)
	float CameraSmoothing = 0.65f;

	bool bDidFallbackToNativeBorderless = false;
	FOnMurimUserSettingsChanged SettingsChangedDelegate;
};
