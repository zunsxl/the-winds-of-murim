#pragma once

#include "CoreMinimal.h"
#include "Misc/Optional.h"
#include "Sim/MurimSimTypes.h"

/** Camera rig and view-fade configuration (loaded from Content/Data/camera.json). */
struct MURIMGAME_API FMurimCameraConfig
{
    double BoundsHalfLengthCm = 80000.0;
    double BoundsHalfWidthCm = 60000.0;
    double EdgeEaseStart = 0.75;
    double ArmMinCm = 4000.0;
    double ArmHomeCm = 30000.0;
    double ArmMaxCm = 235000.0;
    double ZoomStepFactor = 0.8;
    double ZoomTimeConstantS = 0.08;
    double AutoPitchNearDeg = 45.0;
    double AutoPitchFarDeg = 68.0;
    double PitchMinDeg = 12.0;
    double PitchMaxDeg = 80.0;
    double TiltDegPerCount = 0.20;
    double YawDegPerCount = 0.25;
    int32 TiltDragSign = 1;
    double YawKeyDegPerS = 100.0;
    double PanSpeedPerArm = 0.45;
    double PanFastMultiplier = 2.5;
    double MoveTimeConstantS = 0.12;
    int32 EdgePanZonePx = 6;
    FVector2D HomeFocusCm = FVector2D(-22000.0, 0.0);
    double HomeGlideS = 0.6;
    double HorizontalFovDeg = 70.0;
    double TreetopClearanceCm = 2600.0;
    double FloorSweepRadiusCm = 1000.0;
    double FadeInnerCm = 600.0;
    double FadeOuterCm = 1400.0;
    double FadeMinOpacity = 0.2;

    /** Returns the first failing JSON field name, or unset if all fields are within range. */
    TOptional<FString> Validate() const;
};

/** Lighting and atmosphere mood for one season and day phase (ART-009). */
struct MURIMGAME_API FMurimMoodEntry
{
    float KeyLux = 0.0f;
    float KeyTempK = 5600.0f;
    float FogDensity = 0.008f;
    float Saturation = 1.0f;
    float ExposureBias = 0.0f;

    /** Returns the first failing JSON sub-field name, or unset if valid. */
    TOptional<FString> Validate() const;
};

/** Weather lighting and atmosphere modifier applied on top of the active mood (ART-009). */
struct MURIMGAME_API FMurimWeatherModifier
{
    float KeyLuxScale = 1.0f;
    float FogDensityAdd = 0.0f;
    float SaturationScale = 1.0f;
    float ExposureBiasAdd = 0.0f;

    /** Returns the first failing JSON sub-field name, or unset if valid. */
    TOptional<FString> Validate() const;
};

/** Ambient motion and cloud drift parameters published to MPC_World (§3.6.5). */
struct MURIMGAME_API FMurimLookMotionConfig
{
    float CloudDriftCmPerS = 1000.0f;
    float RiverFlowCmPerS = 120.0f;
    float StreamFlowCmPerS = 220.0f;
    float TreeSwayMaxCm = 45.0f;
    float TreeSwayPeriodS = 4.5f;
    float GrassSwayMaxCm = 12.0f;
    float GustWavelengthCm = 4000.0f;
    float GustSpeedCmPerS = 500.0f;
    float GustBrightness = 0.08f;

    /** Returns the first failing JSON sub-field name, or unset if valid. */
    TOptional<FString> Validate() const;
};

/** Sky, lighting mood, weather modifier, and ambient motion configuration (loaded from Content/Data/look.json). */
struct MURIMGAME_API FMurimLookConfig
{
    static constexpr int32 NumDayPhases = 4;
    static constexpr int32 NumWeatherModifiers = 4;

    float SunPeakElevationDeg = 58.0f;
    float MoonPeakElevationDeg = 50.0f;
    float AutoExposureMinEv = -4.0f;
    float AutoExposureMaxEv = 15.0f;
    FMurimMoodEntry Moods[Murim::NumSeasons][NumDayPhases];
    FMurimWeatherModifier WeatherModifiers[NumWeatherModifiers];
    FMurimLookMotionConfig Motion;

    FMurimLookConfig();

    const FMurimMoodEntry& GetMood(Murim::ESeason Season, Murim::EDayPhase Phase) const;
    const FMurimWeatherModifier& GetWeatherModifier(Murim::EWeather Weather) const;

    /** Returns the first failing JSON field or sub-field name, or unset if all fields are within range. */
    TOptional<FString> Validate() const;
};
