#include "World/MurimWorldConfigs.h"

#include "Containers/ArrayView.h"
#include "Math/UnrealMathUtility.h"

namespace
{
struct FDoubleFieldRule
{
    double Value = 0.0;
    double Min = 0.0;
    double Max = 0.0;
    const TCHAR* Name = nullptr;
};

struct FFloatFieldRule
{
    float Value = 0.0f;
    float Min = 0.0f;
    float Max = 0.0f;
    const TCHAR* Name = nullptr;
};

TOptional<FString> ValidateDoubleRules(TConstArrayView<FDoubleFieldRule> Rules)
{
    for (const FDoubleFieldRule& Rule : Rules)
    {
        if (!FMath::IsFinite(Rule.Value) || Rule.Value < Rule.Min || Rule.Value > Rule.Max)
        {
            return FString(Rule.Name);
        }
    }
    return {};
}

TOptional<FString> ValidateFloatRules(TConstArrayView<FFloatFieldRule> Rules)
{
    for (const FFloatFieldRule& Rule : Rules)
    {
        if (!FMath::IsFinite(Rule.Value) || Rule.Value < Rule.Min || Rule.Value > Rule.Max)
        {
            return FString(Rule.Name);
        }
    }
    return {};
}

TOptional<FString> ValidateCameraArm(const FMurimCameraConfig& Config)
{
    const FDoubleFieldRule ArmRules[] = {
        {Config.ArmMinCm, 1000.0, 500000.0, TEXT("armMinCm")},
        {Config.ArmHomeCm, 1000.0, 500000.0, TEXT("armHomeCm")},
        {Config.ArmMaxCm, 1000.0, 500000.0, TEXT("armMaxCm")},
    };
    if (const TOptional<FString> Fail = ValidateDoubleRules(ArmRules))
    {
        return Fail;
    }
    if (Config.ArmHomeCm <= Config.ArmMinCm)
    {
        return FString(TEXT("armHomeCm"));
    }
    if (Config.ArmMaxCm <= Config.ArmHomeCm)
    {
        return FString(TEXT("armMaxCm"));
    }
    return {};
}

TOptional<FString> ValidateCameraPitch(const FMurimCameraConfig& Config)
{
    const FDoubleFieldRule BoundsRules[] = {
        {Config.PitchMinDeg, 5.0, 89.0, TEXT("pitchMinDeg")},
        {Config.PitchMaxDeg, 5.0, 89.0, TEXT("pitchMaxDeg")},
    };
    if (const TOptional<FString> Fail = ValidateDoubleRules(BoundsRules))
    {
        return Fail;
    }
    if (Config.PitchMaxDeg <= Config.PitchMinDeg)
    {
        return FString(TEXT("pitchMaxDeg"));
    }
    const FDoubleFieldRule AutoRules[] = {
        {Config.AutoPitchNearDeg, Config.PitchMinDeg, Config.PitchMaxDeg, TEXT("autoPitchNearDeg")},
        {Config.AutoPitchFarDeg, Config.AutoPitchNearDeg, Config.PitchMaxDeg, TEXT("autoPitchFarDeg")},
    };
    return ValidateDoubleRules(AutoRules);
}

TOptional<FString> ValidateCameraBoundsAndFade(const FMurimCameraConfig& Config)
{
    if (!FMath::IsFinite(Config.HomeFocusCm.X) || !FMath::IsFinite(Config.HomeFocusCm.Y))
    {
        return FString(TEXT("homeFocusCm"));
    }
    const double NormX = FMath::Abs(Config.HomeFocusCm.X) / Config.BoundsHalfLengthCm;
    const double NormY = FMath::Abs(Config.HomeFocusCm.Y) / Config.BoundsHalfWidthCm;
    const double CurveValue = (NormX * NormX * NormX * NormX) + (NormY * NormY * NormY * NormY);
    if (!FMath::IsFinite(CurveValue) || CurveValue >= 1.0)
    {
        return FString(TEXT("homeFocusCm"));
    }
    if (!FMath::IsFinite(Config.FadeInnerCm) || Config.FadeInnerCm <= 0.0 || Config.FadeInnerCm >= 5000.0)
    {
        return FString(TEXT("fadeInnerCm"));
    }
    if (!FMath::IsFinite(Config.FadeOuterCm) || Config.FadeOuterCm <= Config.FadeInnerCm || Config.FadeOuterCm > 5000.0)
    {
        return FString(TEXT("fadeOuterCm"));
    }
    if (!FMath::IsFinite(Config.FadeMinOpacity) || Config.FadeMinOpacity < 0.0 || Config.FadeMinOpacity > 1.0)
    {
        return FString(TEXT("fadeMinOpacity"));
    }
    return {};
}
} // namespace

TOptional<FString> FMurimCameraConfig::Validate() const
{
    const FDoubleFieldRule ScalarRules[] = {
        {BoundsHalfLengthCm, 10000.0, 200000.0, TEXT("boundsHalfLengthCm")},
        {BoundsHalfWidthCm, 10000.0, 200000.0, TEXT("boundsHalfWidthCm")},
        {EdgeEaseStart, 0.1, 0.99, TEXT("edgeEaseStart")},
        {ZoomStepFactor, 0.5, 0.95, TEXT("zoomStepFactor")},
        {ZoomTimeConstantS, 0.01, 1.0, TEXT("zoomTimeConstantS")},
        {TiltDegPerCount, 0.01, 2.0, TEXT("tiltDegPerCount")},
        {YawDegPerCount, 0.01, 2.0, TEXT("yawDegPerCount")},
        {YawKeyDegPerS, 10.0, 360.0, TEXT("yawKeyDegPerS")},
        {PanSpeedPerArm, 0.05, 3.0, TEXT("panSpeedPerArm")},
        {PanFastMultiplier, 1.1, 10.0, TEXT("panFastMultiplier")},
        {MoveTimeConstantS, 0.01, 1.0, TEXT("moveTimeConstantS")},
        {HomeGlideS, 0.1, 3.0, TEXT("homeGlideS")},
        {HorizontalFovDeg, 40.0, 100.0, TEXT("horizontalFovDeg")},
        {TreetopClearanceCm, 500.0, 10000.0, TEXT("treetopClearanceCm")},
        {FloorSweepRadiusCm, 100.0, 5000.0, TEXT("floorSweepRadiusCm")},
    };
    if (const TOptional<FString> Fail = ValidateDoubleRules(ScalarRules))
    {
        return Fail;
    }
    if (TiltDragSign != -1 && TiltDragSign != 1)
    {
        return FString(TEXT("tiltDragSign"));
    }
    if (EdgePanZonePx < 1 || EdgePanZonePx > 64)
    {
        return FString(TEXT("edgePanZonePx"));
    }
    if (const TOptional<FString> Fail = ValidateCameraArm(*this))
    {
        return Fail;
    }
    if (const TOptional<FString> Fail = ValidateCameraPitch(*this))
    {
        return Fail;
    }
    return ValidateCameraBoundsAndFade(*this);
}

TOptional<FString> FMurimMoodEntry::Validate() const
{
    const FFloatFieldRule Rules[] = {
        {KeyLux, 0.0f, 150000.0f, TEXT("keyLux")},         {KeyTempK, 1500.0f, 15000.0f, TEXT("keyTempK")},
        {FogDensity, 0.0f, 0.1f, TEXT("fogDensity")},      {Saturation, 0.0f, 2.0f, TEXT("saturation")},
        {ExposureBias, -6.0f, 6.0f, TEXT("exposureBias")},
    };
    return ValidateFloatRules(Rules);
}

TOptional<FString> FMurimWeatherModifier::Validate() const
{
    const FFloatFieldRule Rules[] = {
        {KeyLuxScale, 0.0f, 2.0f, TEXT("keyLuxScale")},
        {FogDensityAdd, 0.0f, 0.1f, TEXT("fogDensityAdd")},
        {SaturationScale, 0.0f, 2.0f, TEXT("saturationScale")},
        {ExposureBiasAdd, -3.0f, 3.0f, TEXT("exposureBiasAdd")},
    };
    return ValidateFloatRules(Rules);
}

TOptional<FString> FMurimLookMotionConfig::Validate() const
{
    const FFloatFieldRule Rules[] = {
        {CloudDriftCmPerS, 0.0f, 10000.0f, TEXT("cloudDriftCmPerS")},
        {RiverFlowCmPerS, 0.0f, 1200.0f, TEXT("riverFlowCmPerS")},
        {StreamFlowCmPerS, 0.0f, 2200.0f, TEXT("streamFlowCmPerS")},
        {TreeSwayMaxCm, 0.0f, 450.0f, TEXT("treeSwayMaxCm")},
        {TreeSwayPeriodS, 0.45f, 45.0f, TEXT("treeSwayPeriodS")},
        {GrassSwayMaxCm, 0.0f, 120.0f, TEXT("grassSwayMaxCm")},
        {GustWavelengthCm, 400.0f, 40000.0f, TEXT("gustWavelengthCm")},
        {GustSpeedCmPerS, 0.0f, 5000.0f, TEXT("gustSpeedCmPerS")},
        {GustBrightness, 0.0f, 0.8f, TEXT("gustBrightness")},
    };
    return ValidateFloatRules(Rules);
}

FMurimLookConfig::FMurimLookConfig()
{
    // Spring (§3.6.2)
    Moods[0][0] = {25000.0f, 4000.0f, 0.015f, 1.00f, 0.0f};
    Moods[0][1] = {90000.0f, 5600.0f, 0.008f, 1.00f, 0.0f};
    Moods[0][2] = {22000.0f, 3400.0f, 0.010f, 1.00f, -0.3f};
    Moods[0][3] = {0.6f, 8000.0f, 0.008f, 0.75f, -2.2f};
    // Summer
    Moods[1][0] = {25000.0f, 4200.0f, 0.012f, 1.00f, 0.0f};
    Moods[1][1] = {100000.0f, 5800.0f, 0.006f, 1.05f, 0.0f};
    Moods[1][2] = {22000.0f, 3600.0f, 0.008f, 1.05f, -0.3f};
    Moods[1][3] = {0.6f, 8000.0f, 0.006f, 0.75f, -2.2f};
    // Autumn
    Moods[2][0] = {23000.0f, 3800.0f, 0.018f, 1.05f, 0.0f};
    Moods[2][1] = {85000.0f, 5400.0f, 0.010f, 1.05f, 0.0f};
    Moods[2][2] = {20000.0f, 3200.0f, 0.012f, 1.05f, -0.3f};
    Moods[2][3] = {0.6f, 8000.0f, 0.010f, 0.75f, -2.2f};
    // Winter
    Moods[3][0] = {20000.0f, 4500.0f, 0.012f, 0.90f, 0.0f};
    Moods[3][1] = {70000.0f, 6200.0f, 0.008f, 0.90f, 0.0f};
    Moods[3][2] = {18000.0f, 3800.0f, 0.010f, 0.90f, -0.3f};
    Moods[3][3] = {0.6f, 8500.0f, 0.008f, 0.70f, -2.2f};

    // Weather modifiers: Overcast, Rain, Mist, Snow
    WeatherModifiers[0] = {0.25f, 0.004f, 0.90f, -0.2f};
    WeatherModifiers[1] = {0.15f, 0.012f, 0.85f, -0.3f};
    WeatherModifiers[2] = {0.70f, 0.0f, 0.95f, 0.0f};
    WeatherModifiers[3] = {0.30f, 0.010f, 0.85f, 0.1f};
}

const FMurimMoodEntry& FMurimLookConfig::GetMood(Murim::ESeason Season, Murim::EDayPhase Phase) const
{
    const int32 SeasonIdx = FMath::Clamp(static_cast<int32>(Season), 0, Murim::NumSeasons - 1);
    const int32 PhaseIdx = FMath::Clamp(static_cast<int32>(Phase), 0, NumDayPhases - 1);
    return Moods[SeasonIdx][PhaseIdx];
}

const FMurimWeatherModifier& FMurimLookConfig::GetWeatherModifier(Murim::EWeather Weather) const
{
    static const FMurimWeatherModifier ClearIdentity{1.0f, 0.0f, 1.0f, 0.0f};
    const int32 ModIdx = static_cast<int32>(Weather) - 1;
    if (ModIdx < 0 || ModIdx >= NumWeatherModifiers)
    {
        return ClearIdentity;
    }
    return WeatherModifiers[ModIdx];
}

TOptional<FString> FMurimLookConfig::Validate() const
{
    const FFloatFieldRule ScalarRules[] = {
        {SunPeakElevationDeg, 10.0f, 85.0f, TEXT("sunPeakElevationDeg")},
        {MoonPeakElevationDeg, 10.0f, 85.0f, TEXT("moonPeakElevationDeg")},
        {AutoExposureMinEv, -10.0f, 20.0f, TEXT("autoExposureMinEv")},
        {AutoExposureMaxEv, -10.0f, 20.0f, TEXT("autoExposureMaxEv")},
    };
    if (const TOptional<FString> Fail = ValidateFloatRules(ScalarRules))
    {
        return Fail;
    }
    if (AutoExposureMinEv >= AutoExposureMaxEv)
    {
        return FString(TEXT("autoExposureMinEv"));
    }
    for (int32 Season = 0; Season < Murim::NumSeasons; ++Season)
    {
        for (int32 Phase = 0; Phase < NumDayPhases; ++Phase)
        {
            if (const TOptional<FString> Fail = Moods[Season][Phase].Validate())
            {
                return Fail;
            }
        }
    }
    for (int32 ModIdx = 0; ModIdx < NumWeatherModifiers; ++ModIdx)
    {
        if (const TOptional<FString> Fail = WeatherModifiers[ModIdx].Validate())
        {
            return Fail;
        }
    }
    return Motion.Validate();
}
