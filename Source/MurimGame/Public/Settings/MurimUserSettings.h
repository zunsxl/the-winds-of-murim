#pragma once

#include "Core/MurimGameTypes.h"
#include "CoreMinimal.h"
#include "GenericPlatform/GenericWindowDefinition.h"
#include "MurimHeroCameraModel.h"
#include "UObject/Object.h"
#include "MurimUserSettings.generated.h"

class UGameUserSettings;

DECLARE_MULTICAST_DELEGATE(FOnMurimUserSettingsChanged);
DECLARE_MULTICAST_DELEGATE(FOnMurimGraphicsSettingsChanged);

/** Choices for the hero on foot (v0.3.0). Look sensitivity and inversion are shared with the inspection camera. */
struct MURIMGAME_API FMurimHeroUserSettings
{
	float FovDeg = 75.0f;       // Horizontal at 16:9
	float DistanceScale = 1.0f; // 1 is 3.5 m at rest
	bool bRecenter = false;
	bool bLeftShoulder = false;
	bool bMotionBlur = true;
	bool bSprintToggle = false; // Hold otherwise
};

namespace MurimHeroSettingLimits
{
inline constexpr float MinFovDeg = 65.0f;
inline constexpr float MaxFovDeg = 95.0f;
inline constexpr float MinDistanceScale = 0.85f;
inline constexpr float MaxDistanceScale = 1.25f;
}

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

	/** Applies saved scalability and display resolution before UGameEngine::Init() creates the window and loads the map. */
	static void PreloadEarlyStartupSettings();

	/** Mirrors the saved Murim preset and display settings into the engine UGameUserSettings before LoadMap. */
	static void SyncToEngineUserSettings(UGameUserSettings* EngineSettings, bool bApplyGraphicsCVars);

	void LoadFromConfig(const FString& ConfigIniOverride = FString());
	void SaveToConfig(const FString& ConfigIniOverride = FString());
	void FlushDeferredConfigSave();
	static void ShutdownDeferredConfigSave();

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
		float InMouseLookSensitivity,
		bool bInInvertLookY,
		float InBaseFlightSpeedCmPerSec,
		const FString& ConfigIniOverride = FString());

	void SetCameraUserSettings(
		const FMurimCameraUserSettings& InCameraSettings,
		const FString& ConfigIniOverride = FString());

	void SetHeroUserSettings(
		const FMurimHeroUserSettings& InHeroSettings,
		const FString& ConfigIniOverride = FString());
	FMurimHeroUserSettings GetHeroUserSettings() const;

	/** The saved choices as the shoulder camera takes them. The hero's camera follows OnSettingsChanged by itself. */
	static FMurimHeroCameraOptions GetHeroCameraOptions();
	/** Saves the side that a shoulder swap in play ended on. */
	static void RememberHeroShoulder(bool bLeft);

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
	float GetMouseLookSensitivity() const { return MouseLookSensitivity; }
	bool IsInvertLookYEnabled() const { return bInvertLookY; }
	float GetBaseFlightSpeedCmPerSec() const { return BaseFlightSpeedCmPerSec; }
	bool IsSprintToggleEnabled() const { return bHeroSprintToggle; }
	bool DidLastLaunchFallback() const { return bDidFallbackToNativeBorderless; }

	FOnMurimUserSettingsChanged& OnSettingsChanged() { return SettingsChangedDelegate; }
	FOnMurimGraphicsSettingsChanged& OnGraphicsSettingsChanged() { return GraphicsSettingsChangedDelegate; }

private:
	static bool IsResolutionSupported(
		const FIntPoint& Target,
		const TArray<FIntPoint>& Available,
		const FIntPoint& Native);

	void SanitizeSettings();
	void SanitizeHeroSettings();
	void MarkDeferredConfigSave(const FString& IniPath);
	void ApplyToEngineViewport(bool bPersistEngineSettings);
	void ApplyGraphicsToEngine(bool bForceApply);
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
	float MouseLookSensitivity = 1.0f;

	UPROPERTY(Config)
	bool bInvertLookY = false;

	UPROPERTY(Config)
	float BaseFlightSpeedCmPerSec = 600.0f;

	UPROPERTY(Config)
	float HeroFovDeg = 75.0f;

	UPROPERTY(Config)
	float HeroDistanceScale = 1.0f;

	UPROPERTY(Config)
	bool bHeroRecenter = false;

	UPROPERTY(Config)
	bool bHeroLeftShoulder = false;

	UPROPERTY(Config)
	bool bHeroMotionBlur = true;

	UPROPERTY(Config)
	bool bHeroSprintToggle = false;

	bool bDidFallbackToNativeBorderless = false;
	bool bHasDeferredConfigSave = false;
	FString DeferredSaveIniPath;
	FOnMurimUserSettingsChanged SettingsChangedDelegate;
	FOnMurimGraphicsSettingsChanged GraphicsSettingsChangedDelegate;
};
