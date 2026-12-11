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

enum class EMurimClockSpeed : uint8
{
	Paused = 0,
	Normal = 1,
	Fast = 2,
	Fastest = 3
};

enum class EMurimWeatherState : uint8
{
	Clear = 0,
	OvercastMist = 1,
	Rain = 2,
	Snow = 3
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

/** Spatial bounds matching Content/Data/ValleyBounds.json (v0.1.0 DEC-043). */
struct MURIMCORE_API FMurimValleyBoundsConfig
{
	int32 SchemaVersion = 1;
	int32 LandscapeResolution = 2521;
	double VertexSpacingCm = 100.0;
	double LandscapeHalfExtentCm = 126000.0;
	double LandscapeZScale = 100.0;
	double PlayableMinXCm = -70000.0;
	double PlayableMaxXCm = 70000.0;
	double PlayableMinYCm = -70000.0;
	double PlayableMaxYCm = 70000.0;
	double SoftClampMarginCm = 5000.0;
	double HorizonInnerRadiusCm = 124000.0;
	double HorizonOuterRadiusCm = 600000.0;
};

/** Camera tunables matching Content/Data/CameraConfig.json (v0.1.4 DEC-068). */
struct MURIMCORE_API FMurimCameraConfig
{
	int32 SchemaVersion = 1;
	double MinZoomCm = 1000.0;
	double MaxZoomCm = 32000.0;
	double HomeZoomCm = 9500.0;
	double WheelZoomFactor = 0.11;
	double WheelZoomBaseStepCm = 220.0;
	double ZoomSettleTauSec = 0.11;
	double BasePitchShallowDeg = -26.0;
	double BasePitchSteepDeg = -60.0;
	double HardPitchMinDeg = -80.0;
	double HardPitchMaxDeg = -15.0;
	double ManualPitchRateDegPerSec = 45.0;
	double MmbPitchDegPerPx = 0.20;
	double WheelPitchDecayPerNotch = 0.82;
	double PanBaseSpeedCmPerSec = 1500.0;
	double PanZoomSpeedRangeCmPerSec = 13600.0;
	double ShiftBoostMultiplier = 2.25;
	double EdgePanTriggerBandPx = 28.0;
	double RmbDragMaxStepCmPerFrame = 4000.0;
	double YawKeyRateDegPerSec = 90.0;
	double MmbYawDegPerPx = 0.22;
	double TerrainFollowTauSec = 0.12;
	double EyeSafetyProbeOffsetCm = 300.0;
	double MinEyeClearanceCm = 450.0;
	double HomeFocusXCm = -15000.0;
	double HomeFocusYCm = 0.0;
	double HomeYawDeg = 0.0;
	double HomeTransitionDurationSec = 0.65;
	double NorthResetDurationSec = 0.40;
	double DefaultSensitivity = 1.0;
	double MinSensitivity = 0.25;
	double MaxSensitivity = 2.50;
	double MaxFrameDtSec = 0.10;
	double TitleOrbitCenterXCm = -33500.0;
	double TitleOrbitCenterYCm = 20500.0;
	double TitleOrbitRadiusXCm = 14000.0;
	double TitleOrbitRadiusYCm = 14000.0;
	double TitleOrbitInitialAngleDeg = -18.0;
	double TitleOrbitAngularVelDegPerSec = 1.8;
	double TitleOrbitArmLengthCm = 15800.0;
	double TitleOrbitPitchDeg = -24.5;
	double PanAccelTauSec = 0.065;
	double PanDecelTauSec = 0.095;
	double RotateSmoothTauSec = 0.055;
	double DragMomentumTauSec = 0.085;
	double DragReleaseGlideScale = 0.45;
	double EyeLiftRiseTauSec = 0.065;
	double EyeLiftFallTauSec = 0.160;
	double KeyboardZoomNotchesPerSec = 7.5;
	double AltRmbZoomNotchesPerPx = 0.035;
	double CtrlWheelPitchDegPerNotch = 3.0;
	double ZoomToCursorStrength = 0.85;
	double YawSnapStepDeg = 45.0;
	double YawSnapDurationSec = 0.28;
	double FocusGlideDurationSec = 0.42;
	double BookmarkTransitionDurationSec = 0.55;
};

/** Stored camera pose bookmark for F5..F8 recall (CE-23). */
struct MURIMCORE_API FMurimCameraBookmark
{
	double FocusXCm = -15000.0;
	double FocusYCm = 0.0;
	double YawDeg = 0.0;
	double ArmLengthCm = 9500.0;
	double PitchOffsetDeg = 0.0;
	bool bValid = false;
};

/** Simulation clock tunables matching Content/Data/ClockConfig.json. */
struct MURIMCORE_API FMurimClockConfig
{
	int32 SchemaVersion = 1;
	double BaseTickSeconds = 0.05;
	double MaxDeltaSeconds = 0.10;
	int32 TicksPerGameHour = 100;
	int32 TicksPerGameDay = 2400;
	int32 DaysPerSeason = 6;
	int32 SeasonsPerYear = 4;
	int32 NormalMultiplier = 1;
	int32 FastMultiplier = 4;
	int32 FastestMultiplier = 12;
	int32 InitialYear = 1;
	int32 InitialSeasonIndex = 0;
	int32 InitialDayOfSeason = 1;
	int32 InitialTickInDay = 750;
	int32 TitleTickInDay = 950;
	int32 DawnStartTick = 500;
	int32 DayStartTick = 700;
	int32 DuskStartTick = 1800;
	int32 NightStartTick = 2000;
};

/** Weather and seasonal surface tunables matching Content/Data/WeatherConfig.json. */
struct MURIMCORE_API FMurimWeatherConfig
{
	int32 SchemaVersion = 1;
	uint64 DefaultWorldSeed = 20260101ULL;
	int32 InitialClearTicks = 800;
	int32 MinHoldTicks = 600;
	int32 MaxHoldTicks = 1600;
	int32 WeatherBlendTicks = 150;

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
	double CloudSlewPerTick = 0.006;

	double WetnessGainRainPerTick = 0.005;
	double WetnessLossClearPerTick = 0.0035;
	double WetnessLossMistPerTick = 0.0015;
	double WetnessLossWinterPerTick = 0.004;

	double PuddleGainRainPerTick = 0.0035;
	double PuddleLossClearPerTick = 0.0020;
	double PuddleLossMistPerTick = 0.0010;
	double PuddleLossWinterPerTick = 0.0080;
	double PuddleMinWetness = 0.25;

	double SnowGainPerTick = 0.0025;
	double SnowWinterAmbientFloorMax = 0.25;
	double SnowWinterAmbientRampDays = 2.0;
	double SnowMeltPerTick = 0.002;

	double FrostWinterRampDays = 1.5;
	double FrostSpringMeltDays = 1.0;

	double MistTargetClear = 0.05;
	double MistTargetOvercast = 0.85;
	double MistTargetRain = 0.35;
	double MistTargetSnow = 0.45;
	double MistSlewPerTick = 0.006;
	double MorningMistSlewPerTick = 0.020;
	double SunbeamSlewPerTick = 0.030;
	double AmbientSlewPerTick = 0.025;

	double WindTargetClear = 0.25;
	double WindTargetOvercast = 0.40;
	double WindTargetRain = 0.85;
	double WindTargetSnow = 0.60;
	double WindSlewPerTick = 0.008;
	double WindTimeBaseScale = 0.6;
	double WindTimeStrengthScale = 1.4;
	double WindGustBaseScale = 0.65;
	double WindGustWaveScale = 0.70;
	double WindPrevailingX = 0.8660254;
	double WindPrevailingY = 0.500;
	double WindOscillationDeg = 25.0;
	int32 WindCycleTicks = 7200;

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
