#pragma once

#include "CoreMinimal.h"
#include "MurimCoreTypes.h"
#include "MurimGameTypes.generated.h"

UENUM(BlueprintType)
enum class EMurimGameSessionState : uint8
{
	TitleScreen = 0,
	LiveCity = 1,
	PauseMenu = 2,
	SettingsModal = 3,
	PassTimeModal = 4
};

/** Who the player controls in the live city. Inspection is the free camera kept for the older maps and capture scripts. */
UENUM(BlueprintType)
enum class EMurimPlayMode : uint8
{
	Inspection = 0,
	Hero = 1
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
	PauseMenu = 2,
	LiveCity = 3
};

UENUM(BlueprintType)
enum class EMurimGraphicsQualityPreset : uint8
{
	Low = 0,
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

/** Bundled immediate Camera settings for v0.2.0 ghost exploration (CE-13, AC-011). */
struct MURIMGAME_API FMurimCameraUserSettings
{
	float MouseLookSensitivity = 1.0f;
	bool bInvertLookY = false;
	float BaseFlightSpeedCmPerSec = 600.0f;
};

/** Standing building roof shelter footprint loaded from ShuangjinBuildings.json (EC-14, AC-019). */
struct MURIMGAME_API FMurimBuildingShelterSpec
{
	FString Id;
	EMurimDistrictId District = EMurimDistrictId::D1_TwinFordWharves;
	float MinXCm = 0.0f;
	float MinYCm = 0.0f;
	float MaxXCm = 0.0f;
	float MaxYCm = 0.0f;
	float FloorZCm = 0.0f;
	float RoofZCm = 0.0f;
};

/** Baked air return link loaded from v2 SJ_Links_*.json or cooked fallback (§2.3 Home routing). */
struct MURIMGAME_API FMurimAirLinkSpec
{
	FString Id;
	FString FromNode;
	FString ToNode;
	TArray<FVector> PointsCm;
};

/** Working door placement entry loaded from ShuangjinDoors.json (ART-024, AC-006..009). */
struct MURIMGAME_API FMurimDoorInstanceSpec
{
	FString DoorId;
	FString BuildingId;
	FString FromSpace;
	FString ToSpace;
	EMurimDistrictId District = EMurimDistrictId::D1_TwinFordWharves;
	EMurimDoorVariant Variant = EMurimDoorVariant::SingleHinged;
	FVector LocationCm = FVector::ZeroVector;
	float YawDeg = 0.0f;
	double ClearOpeningCm = 170.0;
	int32 HingeSign = 1;
	EMurimDoorTargetState InitialState = EMurimDoorTargetState::Closed;
};

/** Active door trace readout for HUD prompt + reticle targeting (ART-029, AC-007). */
struct MURIMGAME_API FMurimDoorTargetInfo
{
	bool bHasTarget = false;
	FString DoorId;
	EMurimDoorTargetState TargetState = EMurimDoorTargetState::Closed;
	bool bIsAnimating = false;
	FString PromptVerb = TEXT("Open Door");
};

/** Where the player looks from and where they stand. Air, light and rain follow the lens. The district follows the body. */
struct MURIMGAME_API FMurimViewPose
{
	FVector LensCm = FVector::ZeroVector;
	FVector BodyCm = FVector::ZeroVector;
	double YawDeg = 0.0;
	double PitchDeg = 0.0;
};

/** Snapshot of all 26 scalar and 5 vector parameters written to MPC_MurimWorldState. */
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
	float UrbanLightWeight = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	FLinearColor WindDirection = FLinearColor(0.8660254f, 0.5f, 0.0f, 0.0f);

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	FLinearColor SunDirection = FLinearColor(0.0f, 0.5f, 0.8660254f, 0.0f);

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	FLinearColor MoonDirection = FLinearColor(0.0f, -0.5f, -0.8660254f, 0.0f);

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	FLinearColor SeasonalFoliageTint = FLinearColor(0.95f, 1.01f, 0.86f, 1.0f);

	UPROPERTY(BlueprintReadOnly, Category = "Murim|WorldState")
	FLinearColor ShelterBoundsMinMax = FLinearColor(-26400.0f, -28800.0f, 24800.0f, 28800.0f);
};

/** Architectural connective entry loaded from v3 SJ_Connectives_*.json (ART-033, §2.1). */
struct MURIMGAME_API FMurimConnectiveSpec
{
	FString Id;
	EMurimDistrictId District = EMurimDistrictId::D1_TwinFordWharves;
	FString Design;
	FString Subfamily;
	FVector LocationCm = FVector::ZeroVector;
	float YawDeg = 0.0f;
	int32 HeadroomClearCm = 0;
};

/** Market stall / dining cluster entry loaded from v3 SJ_Stalls_*.json (ART-032, §2.1). */
struct MURIMGAME_API FMurimStallSpec
{
	FString Id;
	EMurimDistrictId District = EMurimDistrictId::D1_TwinFordWharves;
	FString HubId;
	FString Design;
	FVector LocationCm = FVector::ZeroVector;
	float YawDeg = 0.0f;
	bool bSteamSource = false;
	int32 WalkLaneClearCm = 200;
};
