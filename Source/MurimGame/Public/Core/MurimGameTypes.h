#pragma once

#include "CoreMinimal.h"
#include "MurimCoreTypes.h"
#include "MurimGameTypes.generated.h"

UENUM(BlueprintType)
enum class EMurimGameSessionState : uint8
{
	TitleScreen = 0,
	LiveValley = 1,
	PauseMenu = 2,
	SettingsModal = 3
};

UENUM(BlueprintType)
enum class EMurimWindowModeOption : uint8
{
	Fullscreen = 0,
	BorderlessWindowed = 1,
	Windowed = 2
};

UENUM(BlueprintType)
enum class EMurimModalCaller : uint8
{
	None = 0,
	TitleScreen = 1,
	PauseMenu = 2
};

UENUM(BlueprintType)
enum class EMurimGraphicsQualityPreset : uint8
{
	Low = 0 UMETA(Hidden),
	Medium = 1,
	High = 2,
	Epic = 3,
	Cinematic = 4
};

UENUM(BlueprintType)
enum class EMurimUpscalerMode : uint8
{
	TSR = 0,
	DLSS = 1,
	DLAA = 2,
	FSR = 3,
	XeSS = 4
};

/** Bundled Display & Graphics staged settings (<= 5 function params for CQ-5). */
struct MURIMGAME_API FMurimDisplayGraphicsSettings
{
	EMurimWindowModeOption WindowMode = EMurimWindowModeOption::BorderlessWindowed;
	int32 Width = 1920;
	int32 Height = 1080;
	bool bVSyncEnabled = true;
	EMurimGraphicsQualityPreset GraphicsQualityPreset = EMurimGraphicsQualityPreset::High;
	EMurimUpscalerMode UpscalerMode = EMurimUpscalerMode::TSR;
	float RenderScalePct = 100.0f;
	float UpscalerSharpness = 0.35f;
};

/** Bundled immediate Camera settings (CE-24, <= 5 function params for CQ-5). */
struct MURIMGAME_API FMurimCameraUserSettings
{
	bool bScreenEdgePanning = true;
	bool bZoomToCursor = true;
	bool bAutoPitchOnZoom = true;
	bool bInvertOrbitYaw = false;
	bool bInvertPitchTilt = false;
	float CameraSensitivity = 1.0f;
	float CameraSmoothing = 0.65f;
};

/** Snapshot of all 25 scalar and 4 vector parameters written to MPC_MurimWorldState. */
USTRUCT(BlueprintType)
struct MURIMGAME_API FMurimMpcParameterSnapshot
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float TimeOfDay01 = 0.3125f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float SeasonIndex = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float SeasonProgress = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float Wetness = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float SnowCover = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float FrostLevel = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float MistDensity = 0.05f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float CloudCoverage = 0.15f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float WindStrength = 0.25f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float WindTime = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float DeciduousBareness = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float SpringBlossomWeight = 1.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float RainIntensity = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float SnowIntensity = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float AutumnLeafFallActive = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float SimulationPaused = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float PuddleFill = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float MorningMistWeight = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float SunbeamIntensity = 0.55f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float WarmFloraActivity = 1.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float WarmFloraYellowing = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float BlossomPetalWeight = 1.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float SunlitMoteWeight = 1.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float FireflyWeight = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	float WindGustStrength = 0.279f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	FLinearColor WindDirection = FLinearColor(0.8660254f, 0.5f, 0.0f, 0.0f);

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	FLinearColor SunDirection = FLinearColor(0.0f, 0.5f, 0.8660254f, 0.0f);

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	FLinearColor MoonDirection = FLinearColor(0.0f, -0.5f, -0.8660254f, 0.0f);

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	FLinearColor SeasonalFoliageTint = FLinearColor(1.12f, 1.18f, 0.68f, 1.0f);
};
