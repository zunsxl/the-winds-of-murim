#pragma once

#include "Containers/Array.h"
#include "Containers/UnrealString.h"
#include "CoreTypes.h"

enum class EMurimSeason : uint8
{
	Spring = 0,
	Summer = 1,
	Autumn = 2,
	Winter = 3
};

enum class EMurimDayPhase : uint8
{
	Dawn = 0,
	Day = 1,
	Dusk = 2,
	Night = 3
};

enum class EMurimPassTimePreset : uint8
{
	CustomHours = 0,
	NextDawn = 1,
	NextDay = 2,
	NextDusk = 3,
	NextNight = 4,
	PlusOneDay = 5,
	NextSeason = 6
};

enum class EMurimWeatherState : uint8
{
	Clear = 0,
	OvercastMist = 1,
	Rain = 2,
	Snow = 3
};

enum class EMurimDistrictId : uint8
{
	D1_TwinFordWharves = 0,
	D2_CanalMarket = 1,
	D3_GuildCustoms = 2,
	D4_LanternTeahouse = 3,
	D5_TerracedResidential = 4,
	D6_HarborShrine = 5,
	Count = 6
};

enum class EMurimDoorVariant : uint8
{
	SingleHinged = 0,
	DoubleHinged = 1,
	SlidingLattice = 2,
	CourtyardGate = 3
};

enum class EMurimDoorTargetState : uint8
{
	Closed = 0,
	Open = 1
};

struct MURIMCORE_API FMurimVec2
{
	double X = 0.0;
	double Y = 0.0;
};

struct MURIMCORE_API FMurimVec3
{
	double X = 0.0;
	double Y = 0.0;
	double Z = 0.0;
};

struct MURIMCORE_API FMurimLinearColor
{
	float R = 0.0f;
	float G = 0.0f;
	float B = 0.0f;
	float A = 1.0f;
};

struct MURIMCORE_API FMurimConfigValidationResult
{
	bool bValid = true;
	TArray<FString> Warnings;
};

/** Spatial bounds matching Content/Data/ShuangjinBounds.json (v0.2.0 DEC-103, DEC-104). */
struct MURIMCORE_API FMurimShuangjinBoundsConfig
{
	int32 SchemaVersion = 1;
	int32 LandscapeResolution = 1009;
	double VertexSpacingCm = 100.0;
	double LandscapeHalfExtentCm = 50400.0;
	double LandscapeZScale = 100.0;
	double WaterSurfaceZCm = 0.0;
	double PlayableMinXCm = -25500.0;
	double PlayableMaxXCm = 23500.0;
	double PlayableMinYCm = -28000.0;
	double PlayableMaxYCm = 28000.0;
	double SoftClampMarginCm = 800.0;
	double MinWaterClearanceCm = 95.0;
	double SkyCeilingZCm = 16000.0;
	double ShelterBoundsMinXCm = -26400.0;
	double ShelterBoundsMaxXCm = 24800.0;
	double ShelterBoundsMinYCm = -28800.0;
	double ShelterBoundsMaxYCm = 28800.0;
	double HorizonInnerHalfExtentCm = 50400.0;
	double HorizonOuterRadiusCm = 650000.0;
	FMurimVec3 LanternWardCenterCm{-120000.0, 0.0, 0.0};
};

/** Bounded 6-DOF ghost inspection camera tunables matching Content/Data/GhostCameraConfig.json (v0.2.0 DEC-097). */
struct MURIMCORE_API FMurimGhostCameraConfig
{
	int32 SchemaVersion = 1;
	double FovDeg = 75.0;
	double CollisionSphereRadiusCm = 28.0;
	int32 MaxSlideIterations = 3;
	double MinPitchDeg = -85.0;
	double MaxPitchDeg = 85.0;
	double MouseDegPerCount = 0.14;
	double DefaultSensitivity = 1.00;
	double MinSensitivity = 0.25;
	double MaxSensitivity = 2.50;
	double DefaultBaseFlightSpeedCmPerSec = 600.0;
	double MinUserBaseSpeedCmPerSec = 300.0;
	double MaxUserBaseSpeedCmPerSec = 1800.0;
	double MinSessionSpeedCmPerSec = 150.0;
	double MaxSessionSpeedCmPerSec = 3600.0;
	double WheelStepFactor = 1.20;
	double ShiftMultiplier = 2.50;
	double AltMultiplier = 0.35;
	double AccelTauSec = 0.055;
	double DecelTauSec = 0.075;
	double MaxFrameDtSec = 0.10;
	double DoorInteractReachCm = 350.0;
	double DoorNudgeMarginCm = 18.0;
	FMurimVec3 HomePosCm{-17200.0, -1800.0, 390.0};
	double HomeYawDeg = 12.0;
	double HomePitchDeg = -4.0;
	double HomeTransitionDurationSec = 0.85;
	FMurimVec3 TitleDriftStartPosCm{-24500.0, -11000.0, 2600.0};
	FMurimVec3 TitleDriftEndPosCm{-23500.0, 9500.0, 2800.0};
	FMurimVec3 TitleDriftLookTargetCm{-4000.0, 1500.0, 950.0};
	double TitleDriftPeriodSec = 48.0;
};

/** Simulation clock tunables matching Content/Data/ClockConfig.json (43,200 ticks/day = 36 min/day). */
struct MURIMCORE_API FMurimClockConfig
{
	int32 SchemaVersion = 1;
	double BaseTickSeconds = 0.05;
	double MaxDeltaSeconds = 0.10;
	int32 TicksPerGameHour = 1800;
	int32 TicksPerGameDay = 43200;
	int32 DaysPerSeason = 6;
	int32 SeasonsPerYear = 4;
	int32 InitialYear = 1;
	int32 InitialSeasonIndex = 0;
	int32 InitialDayOfSeason = 1;
	int32 InitialTickInDay = 14400;
	int32 TitleTickInDay = 16200;
	int32 DawnStartTick = 9000;
	int32 DayStartTick = 12600;
	int32 DuskStartTick = 32400;
	int32 NightStartTick = 36000;
};

/** Weather and seasonal surface tunables matching Content/Data/WeatherConfig.json (1/18-rescaled slews). */
struct MURIMCORE_API FMurimWeatherConfig
{
	int32 SchemaVersion = 1;
	uint64 DefaultWorldSeed = 20260101ULL;
	int32 InitialClearTicks = 7200;
	int32 MinHoldTicks = 7200;
	int32 MaxHoldTicks = 18000;
	int32 WeatherBlendTicks = 1800;
	int32 PassTimeQuantumTicks = 100;

	/** MarkovTransition[Season][FromState][ToState] rows sum to 1.00. */
	double MarkovTransitions[4][4][4] = {
		// Spring
		{
			{0.40, 0.30, 0.30, 0.00},
			{0.35, 0.25, 0.40, 0.00},
			{0.45, 0.35, 0.20, 0.00},
			{0.30, 0.50, 0.20, 0.00}
		},
		// Summer
		{
			{0.55, 0.25, 0.20, 0.00},
			{0.50, 0.20, 0.30, 0.00},
			{0.60, 0.25, 0.15, 0.00},
			{0.30, 0.50, 0.20, 0.00}
		},
		// Autumn
		{
			{0.35, 0.40, 0.25, 0.00},
			{0.30, 0.35, 0.35, 0.00},
			{0.40, 0.40, 0.20, 0.00},
			{0.30, 0.50, 0.20, 0.00}
		},
		// Winter
		{
			{0.30, 0.35, 0.00, 0.35},
			{0.25, 0.25, 0.00, 0.50},
			{0.00, 0.50, 0.00, 0.50},
			{0.30, 0.35, 0.00, 0.35}
		}
	};

	double CloudTargetClear = 0.15;
	double CloudTargetOvercast = 1.00;
	double CloudSlewPerTick = 0.006 / 18.0;

	double WetnessGainRainPerTick = 0.005 / 18.0;
	double WetnessLossClearPerTick = 0.0035 / 18.0;
	double WetnessLossMistPerTick = 0.0015 / 18.0;
	double WetnessLossWinterPerTick = 0.004 / 18.0;

	double PuddleGainRainPerTick = 0.0035 / 18.0;
	double PuddleLossClearPerTick = 0.0020 / 18.0;
	double PuddleLossMistPerTick = 0.0010 / 18.0;
	double PuddleLossWinterPerTick = 0.0080 / 18.0;
	double PuddleMinWetness = 0.25;

	double SnowGainPerTick = 0.0025 / 18.0;
	double SnowWinterAmbientFloorMax = 0.25;
	double SnowWinterAmbientRampDays = 2.0;
	double SnowMeltPerTick = 0.002 / 18.0;

	double FrostWinterRampDays = 1.5;
	double FrostSpringMeltDays = 1.0;

	double MistTargetClear = 0.05;
	double MistTargetOvercast = 0.85;
	double MistTargetRain = 0.35;
	double MistTargetSnow = 0.45;
	double MistSlewPerTick = 0.006 / 18.0;
	double MorningMistSlewPerTick = 0.020 / 18.0;
	double SunbeamSlewPerTick = 0.030 / 18.0;
	double AmbientSlewPerTick = 0.025 / 18.0;

	double WindTargetClear = 0.25;
	double WindTargetOvercast = 0.40;
	double WindTargetRain = 0.85;
	double WindTargetSnow = 0.60;
	double WindSlewPerTick = 0.008 / 18.0;
	double WindTimeBaseScale = 0.6;
	double WindTimeStrengthScale = 1.4;
	double WindGustBaseScale = 0.65;
	double WindGustWaveScale = 0.70;
	double WindPrevailingX = 0.8660254;
	double WindPrevailingY = 0.500;
	double WindOscillationDeg = 25.0;
	int32 WindCycleTicks = 129600;

	double BarenessAutumnStartDay = 4.0;
	double BarenessWinterEndDay = 1.5;
	double BarenessSpringRecoverDays = 1.0;
	double BlossomSpringRampStartDay = 0.5;
	double BlossomSpringFullStartDay = 1.5;
	double BlossomSpringFadeStartDay = 4.5;
	double BlossomSpringFadeEndDay = 5.5;
	double AutumnLeafMaxWetness = 0.35;

	double SolarLateralTiltBase = 0.72;
	double SolarLateralTiltSeasonDelta = -0.10;

	FMurimLinearColor SeasonalTintSpring{0.95f, 1.01f, 0.86f, 1.0f};
	FMurimLinearColor SeasonalTintSummer{0.82f, 0.94f, 0.76f, 1.0f};
	FMurimLinearColor SeasonalTintAutumn{1.68f, 0.52f, 0.18f, 1.0f};
	FMurimLinearColor SeasonalTintWinter{0.78f, 0.74f, 0.68f, 1.0f};
};

/** Single Shuangjin district bounding rect and display metadata (Content/Data/ShuangjinDistricts.json). */
struct MURIMCORE_API FMurimDistrictRect
{
	EMurimDistrictId Id = EMurimDistrictId::D1_TwinFordWharves;
	FString DisplayName;
	double MinXCm = 0.0;
	double MaxXCm = 0.0;
	double MinYCm = 0.0;
	double MaxYCm = 0.0;
	double CentroidXCm = 0.0;
	double CentroidYCm = 0.0;
};

/** Partitioned 6-district layout config matching Content/Data/ShuangjinDistricts.json. */
struct MURIMCORE_API FMurimDistrictsConfig
{
	int32 SchemaVersion = 1;
	double DistrictHysteresisCm = 150.0;
	TArray<FMurimDistrictRect> Districts;

	static FMurimDistrictsConfig MakeCompiledDefaults();
};

/** Working door kinematics per variant matching Content/Data/ShuangjinDoors.json. */
struct MURIMCORE_API FMurimDoorVariantConfig
{
	double DurationSec = 0.55;
	double OpenAngleDeg = 105.0;
	double SlideDistanceCm = 0.0;
	double ClearWidthCm = 170.0;
	double ClearHeightCm = 255.0;
};

struct MURIMCORE_API FMurimDoorConfig
{
	int32 SchemaVersion = 1;
	FMurimDoorVariantConfig Variants[4] = {
		// SingleHinged
		{0.55, 105.0, 0.0, 170.0, 255.0},
		// DoubleHinged
		{0.55, 105.0, 0.0, 240.0, 290.0},
		// SlidingLattice
		{0.45, 0.0, 165.0, 175.0, 250.0},
		// CourtyardGate
		{0.75, 100.0, 0.0, 280.0, 310.0}
	};
};
