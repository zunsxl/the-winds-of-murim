#include "MurimConfigValidator.h"
#include "MurimCoreMath.h"

namespace
{
void FailWithWarning(FMurimConfigValidationResult& Out, const TCHAR* Message)
{
	Out.bValid = false;
	Out.Warnings.Add(FString(Message));
}

bool RequireSchemaV1(int32 SchemaVersion, const TCHAR* Name, FMurimConfigValidationResult& Out)
{
	if (SchemaVersion != 1)
	{
		FailWithWarning(Out, Name);
		return false;
	}
	return true;
}

bool RequireFiniteRange(double Value, double MinVal, double MaxVal, const TCHAR* FieldName,
                        FMurimConfigValidationResult& Out)
{
	if (!MurimCoreMath::IsFiniteDouble(Value) || Value < MinVal || Value > MaxVal)
	{
		FailWithWarning(Out, FieldName);
		return false;
	}
	return true;
}

bool RequireColorFiniteAndUnit(const FMurimLinearColor& Color, const TCHAR* Name, FMurimConfigValidationResult& Out)
{
	if (!MurimCoreMath::IsFiniteColor(Color))
	{
		FailWithWarning(Out, Name);
		return false;
	}
	if (Color.R < 0.0f || Color.R > 2.0f || Color.G < 0.0f || Color.G > 2.0f || Color.B < 0.0f || Color.B > 2.0f)
	{
		FailWithWarning(Out, Name);
		return false;
	}
	return true;
}

void ValidateCameraZoomAndPitch(const FMurimCameraConfig& C, FMurimConfigValidationResult& Out)
{
	RequireFiniteRange(C.MinZoomCm, 100.0, 50000.0, TEXT("CameraConfig.MinZoomCm"), Out);
	RequireFiniteRange(C.MaxZoomCm, C.MinZoomCm + 100.0, 200000.0, TEXT("CameraConfig.MaxZoomCm"), Out);
	RequireFiniteRange(C.HomeZoomCm, C.MinZoomCm, C.MaxZoomCm, TEXT("CameraConfig.HomeZoomCm"), Out);
	RequireFiniteRange(C.WheelZoomFactor, 0.01, 0.80, TEXT("CameraConfig.WheelZoomFactor"), Out);
	RequireFiniteRange(C.WheelZoomBaseStepCm, 1.0, 10000.0, TEXT("CameraConfig.WheelZoomBaseStepCm"), Out);
	RequireFiniteRange(C.ZoomSettleTauSec, 0.005, 5.0, TEXT("CameraConfig.ZoomSettleTauSec"), Out);
	RequireFiniteRange(C.HardPitchMinDeg, -89.0, -10.0, TEXT("CameraConfig.HardPitchMinDeg"), Out);
	RequireFiniteRange(C.HardPitchMaxDeg, C.HardPitchMinDeg + 5.0, -5.0, TEXT("CameraConfig.HardPitchMaxDeg"), Out);
	RequireFiniteRange(C.BasePitchSteepDeg, C.HardPitchMinDeg, C.HardPitchMaxDeg,
	                   TEXT("CameraConfig.BasePitchSteepDeg"), Out);
	RequireFiniteRange(C.BasePitchShallowDeg, C.BasePitchSteepDeg, C.HardPitchMaxDeg,
	                   TEXT("CameraConfig.BasePitchShallowDeg"), Out);
}

void ValidateCameraControls(const FMurimCameraConfig& C, FMurimConfigValidationResult& Out)
{
	RequireFiniteRange(C.ManualPitchRateDegPerSec, 1.0, 360.0, TEXT("CameraConfig.ManualPitchRateDegPerSec"), Out);
	RequireFiniteRange(C.MmbPitchDegPerPx, 0.01, 5.0, TEXT("CameraConfig.MmbPitchDegPerPx"), Out);
	RequireFiniteRange(C.WheelPitchDecayPerNotch, 0.05, 0.99, TEXT("CameraConfig.WheelPitchDecayPerNotch"), Out);
	RequireFiniteRange(C.PanBaseSpeedCmPerSec, 50.0, 50000.0, TEXT("CameraConfig.PanBaseSpeedCmPerSec"), Out);
	RequireFiniteRange(C.PanZoomSpeedRangeCmPerSec, 0.0, 100000.0, TEXT("CameraConfig.PanZoomSpeedRangeCmPerSec"), Out);
	RequireFiniteRange(C.ShiftBoostMultiplier, 1.0, 10.0, TEXT("CameraConfig.ShiftBoostMultiplier"), Out);
	RequireFiniteRange(C.EdgePanTriggerBandPx, 1.0, 200.0, TEXT("CameraConfig.EdgePanTriggerBandPx"), Out);
	RequireFiniteRange(C.RmbDragMaxStepCmPerFrame, 100.0, 50000.0, TEXT("CameraConfig.RmbDragMaxStepCmPerFrame"), Out);
	RequireFiniteRange(C.YawKeyRateDegPerSec, 1.0, 360.0, TEXT("CameraConfig.YawKeyRateDegPerSec"), Out);
	RequireFiniteRange(C.MmbYawDegPerPx, 0.01, 5.0, TEXT("CameraConfig.MmbYawDegPerPx"), Out);
}

void ValidateCameraFollowAndOrbit(const FMurimCameraConfig& C, FMurimConfigValidationResult& Out)
{
	RequireFiniteRange(C.TerrainFollowTauSec, 0.005, 5.0, TEXT("CameraConfig.TerrainFollowTauSec"), Out);
	RequireFiniteRange(C.EyeSafetyProbeOffsetCm, 10.0, 5000.0, TEXT("CameraConfig.EyeSafetyProbeOffsetCm"), Out);
	RequireFiniteRange(C.MinEyeClearanceCm, 50.0, 5000.0, TEXT("CameraConfig.MinEyeClearanceCm"), Out);
	RequireFiniteRange(C.HomeFocusXCm, -1000000.0, 1000000.0, TEXT("CameraConfig.HomeFocusXCm"), Out);
	RequireFiniteRange(C.HomeFocusYCm, -1000000.0, 1000000.0, TEXT("CameraConfig.HomeFocusYCm"), Out);
	RequireFiniteRange(C.HomeYawDeg, -360.0, 360.0, TEXT("CameraConfig.HomeYawDeg"), Out);
	RequireFiniteRange(C.HomeTransitionDurationSec, 0.05, 10.0, TEXT("CameraConfig.HomeTransitionDurationSec"), Out);
	RequireFiniteRange(C.NorthResetDurationSec, 0.05, 10.0, TEXT("CameraConfig.NorthResetDurationSec"), Out);
	RequireFiniteRange(C.MinSensitivity, 0.05, 5.0, TEXT("CameraConfig.MinSensitivity"), Out);
	RequireFiniteRange(C.MaxSensitivity, C.MinSensitivity, 10.0, TEXT("CameraConfig.MaxSensitivity"), Out);
	RequireFiniteRange(C.DefaultSensitivity, C.MinSensitivity, C.MaxSensitivity,
	                   TEXT("CameraConfig.DefaultSensitivity"), Out);
	RequireFiniteRange(C.MaxFrameDtSec, 0.01, 1.0, TEXT("CameraConfig.MaxFrameDtSec"), Out);
	RequireFiniteRange(C.TitleOrbitCenterXCm, -1000000.0, 1000000.0, TEXT("CameraConfig.TitleOrbitCenterXCm"), Out);
	RequireFiniteRange(C.TitleOrbitCenterYCm, -1000000.0, 1000000.0, TEXT("CameraConfig.TitleOrbitCenterYCm"), Out);
	RequireFiniteRange(C.TitleOrbitRadiusXCm, 100.0, 500000.0, TEXT("CameraConfig.TitleOrbitRadiusXCm"), Out);
	RequireFiniteRange(C.TitleOrbitRadiusYCm, 100.0, 500000.0, TEXT("CameraConfig.TitleOrbitRadiusYCm"), Out);
	RequireFiniteRange(C.TitleOrbitInitialAngleDeg, -360.0, 360.0, TEXT("CameraConfig.TitleOrbitInitialAngleDeg"), Out);
	RequireFiniteRange(C.TitleOrbitAngularVelDegPerSec, 0.0, 90.0, TEXT("CameraConfig.TitleOrbitAngularVelDegPerSec"),
	                   Out);
	RequireFiniteRange(C.TitleOrbitArmLengthCm, C.MinZoomCm, C.MaxZoomCm, TEXT("CameraConfig.TitleOrbitArmLengthCm"),
	                   Out);
	RequireFiniteRange(C.TitleOrbitPitchDeg, C.HardPitchMinDeg, C.HardPitchMaxDeg,
	                   TEXT("CameraConfig.TitleOrbitPitchDeg"), Out);
}

void ValidateCameraV014SmoothingAndControls(const FMurimCameraConfig& C, FMurimConfigValidationResult& Out)
{
	RequireFiniteRange(C.PanAccelTauSec, 0.0, 2.0, TEXT("CameraConfig.PanAccelTauSec"), Out);
	RequireFiniteRange(C.PanDecelTauSec, 0.0, 2.0, TEXT("CameraConfig.PanDecelTauSec"), Out);
	RequireFiniteRange(C.RotateSmoothTauSec, 0.0, 2.0, TEXT("CameraConfig.RotateSmoothTauSec"), Out);
	RequireFiniteRange(C.DragMomentumTauSec, 0.0, 2.0, TEXT("CameraConfig.DragMomentumTauSec"), Out);
	RequireFiniteRange(C.DragReleaseGlideScale, 0.0, 2.0, TEXT("CameraConfig.DragReleaseGlideScale"), Out);
	RequireFiniteRange(C.EyeLiftRiseTauSec, 0.0, 2.0, TEXT("CameraConfig.EyeLiftRiseTauSec"), Out);
	RequireFiniteRange(C.EyeLiftFallTauSec, 0.0, 2.0, TEXT("CameraConfig.EyeLiftFallTauSec"), Out);
	RequireFiniteRange(C.KeyboardZoomNotchesPerSec, 0.5, 60.0, TEXT("CameraConfig.KeyboardZoomNotchesPerSec"), Out);
	RequireFiniteRange(C.AltRmbZoomNotchesPerPx, 0.001, 1.0, TEXT("CameraConfig.AltRmbZoomNotchesPerPx"), Out);
	RequireFiniteRange(C.CtrlWheelPitchDegPerNotch, 0.1, 30.0, TEXT("CameraConfig.CtrlWheelPitchDegPerNotch"), Out);
	RequireFiniteRange(C.ZoomToCursorStrength, 0.0, 1.0, TEXT("CameraConfig.ZoomToCursorStrength"), Out);
	RequireFiniteRange(C.YawSnapStepDeg, 5.0, 180.0, TEXT("CameraConfig.YawSnapStepDeg"), Out);
	RequireFiniteRange(C.YawSnapDurationSec, 0.05, 5.0, TEXT("CameraConfig.YawSnapDurationSec"), Out);
	RequireFiniteRange(C.FocusGlideDurationSec, 0.05, 5.0, TEXT("CameraConfig.FocusGlideDurationSec"), Out);
	RequireFiniteRange(C.BookmarkTransitionDurationSec, 0.05, 5.0,
	                   TEXT("CameraConfig.BookmarkTransitionDurationSec"), Out);
}

void ValidateMarkovMatrix(const FMurimWeatherConfig& W, FMurimConfigValidationResult& Out)
{
	for (int32 Season = 0; Season < 4; ++Season)
	{
		for (int32 From = 0; From < 4; ++From)
		{
			double RowSum = 0.0;
			for (int32 To = 0; To < 4; ++To)
			{
				const double Prob = W.MarkovTransitions[Season][From][To];
				if (!MurimCoreMath::IsFiniteDouble(Prob) || Prob < 0.0 || Prob > 1.0)
				{
					FailWithWarning(Out, TEXT("WeatherConfig.MarkovTransitions invalid entry"));
					return;
				}
				RowSum += Prob;
			}
			if (RowSum < 0.9999 || RowSum > 1.0001)
			{
				FailWithWarning(Out, TEXT("WeatherConfig.MarkovTransitions row sum != 1.0"));
				return;
			}
			if (Season < 3 && W.MarkovTransitions[Season][From][3] > 0.0)
			{
				FailWithWarning(Out, TEXT("WeatherConfig non-winter Snow probability > 0"));
				return;
			}
			if (Season == 3 && W.MarkovTransitions[Season][From][2] > 0.0)
			{
				FailWithWarning(Out, TEXT("WeatherConfig winter Rain probability > 0"));
				return;
			}
		}
	}
}

void ValidateWeatherCurves(const FMurimWeatherConfig& W, FMurimConfigValidationResult& Out)
{
	RequireFiniteRange(W.CloudTargetClear, 0.0, 1.0, TEXT("WeatherConfig.CloudTargetClear"), Out);
	RequireFiniteRange(W.CloudTargetOvercast, 0.0, 1.0, TEXT("WeatherConfig.CloudTargetOvercast"), Out);
	RequireFiniteRange(W.CloudSlewPerTick, 0.0001, 1.0, TEXT("WeatherConfig.CloudSlewPerTick"), Out);
	RequireFiniteRange(W.WetnessGainRainPerTick, 0.0001, 1.0, TEXT("WeatherConfig.WetnessGainRainPerTick"), Out);
	RequireFiniteRange(W.WetnessLossClearPerTick, 0.0001, 1.0, TEXT("WeatherConfig.WetnessLossClearPerTick"), Out);
	RequireFiniteRange(W.WetnessLossMistPerTick, 0.0001, 1.0, TEXT("WeatherConfig.WetnessLossMistPerTick"), Out);
	RequireFiniteRange(W.WetnessLossWinterPerTick, 0.0001, 1.0, TEXT("WeatherConfig.WetnessLossWinterPerTick"), Out);
	RequireFiniteRange(W.SnowGainPerTick, 0.0001, 1.0, TEXT("WeatherConfig.SnowGainPerTick"), Out);
	RequireFiniteRange(W.SnowWinterAmbientFloorMax, 0.0, 1.0, TEXT("WeatherConfig.SnowWinterAmbientFloorMax"), Out);
	RequireFiniteRange(W.SnowWinterAmbientRampDays, 0.1, 6.0, TEXT("WeatherConfig.SnowWinterAmbientRampDays"), Out);
	RequireFiniteRange(W.SnowMeltPerTick, 0.0001, 1.0, TEXT("WeatherConfig.SnowMeltPerTick"), Out);
	RequireFiniteRange(W.FrostWinterRampDays, 0.1, 6.0, TEXT("WeatherConfig.FrostWinterRampDays"), Out);
	RequireFiniteRange(W.FrostSpringMeltDays, 0.1, 6.0, TEXT("WeatherConfig.FrostSpringMeltDays"), Out);
	RequireFiniteRange(W.BarenessAutumnStartDay, 0.0, 6.0, TEXT("WeatherConfig.BarenessAutumnStartDay"), Out);
	RequireFiniteRange(W.BarenessWinterEndDay, 0.1, 6.0, TEXT("WeatherConfig.BarenessWinterEndDay"), Out);
	RequireFiniteRange(W.BarenessSpringRecoverDays, 0.1, 6.0, TEXT("WeatherConfig.BarenessSpringRecoverDays"), Out);
	RequireFiniteRange(W.BlossomSpringRampStartDay, 0.0, 6.0, TEXT("WeatherConfig.BlossomSpringRampStartDay"), Out);
	RequireFiniteRange(W.BlossomSpringFullStartDay, W.BlossomSpringRampStartDay, 6.0,
	                   TEXT("WeatherConfig.BlossomSpringFullStartDay"), Out);
	RequireFiniteRange(W.BlossomSpringFadeStartDay, W.BlossomSpringFullStartDay, 6.0,
	                   TEXT("WeatherConfig.BlossomSpringFadeStartDay"), Out);
	RequireFiniteRange(W.BlossomSpringFadeEndDay, W.BlossomSpringFadeStartDay, 6.0,
	                   TEXT("WeatherConfig.BlossomSpringFadeEndDay"), Out);
}

void ValidateWeatherMistWindSeason(const FMurimWeatherConfig& W, FMurimConfigValidationResult& Out)
{
	RequireFiniteRange(W.MistTargetClear, 0.0, 1.0, TEXT("WeatherConfig.MistTargetClear"), Out);
	RequireFiniteRange(W.MistTargetOvercast, 0.0, 1.0, TEXT("WeatherConfig.MistTargetOvercast"), Out);
	RequireFiniteRange(W.MistTargetRain, 0.0, 1.0, TEXT("WeatherConfig.MistTargetRain"), Out);
	RequireFiniteRange(W.MistTargetSnow, 0.0, 1.0, TEXT("WeatherConfig.MistTargetSnow"), Out);
	RequireFiniteRange(W.MistSlewPerTick, 0.0001, 1.0, TEXT("WeatherConfig.MistSlewPerTick"), Out);
	RequireFiniteRange(W.WindTargetClear, 0.0, 1.0, TEXT("WeatherConfig.WindTargetClear"), Out);
	RequireFiniteRange(W.WindTargetOvercast, 0.0, 1.0, TEXT("WeatherConfig.WindTargetOvercast"), Out);
	RequireFiniteRange(W.WindTargetRain, 0.0, 1.0, TEXT("WeatherConfig.WindTargetRain"), Out);
	RequireFiniteRange(W.WindTargetSnow, 0.0, 1.0, TEXT("WeatherConfig.WindTargetSnow"), Out);
	RequireFiniteRange(W.WindSlewPerTick, 0.0001, 1.0, TEXT("WeatherConfig.WindSlewPerTick"), Out);
	RequireFiniteRange(W.WindTimeBaseScale, 0.0, 10.0, TEXT("WeatherConfig.WindTimeBaseScale"), Out);
	RequireFiniteRange(W.WindTimeStrengthScale, 0.0, 10.0, TEXT("WeatherConfig.WindTimeStrengthScale"), Out);
	RequireFiniteRange(W.WindPrevailingX, -1.0, 1.0, TEXT("WeatherConfig.WindPrevailingX"), Out);
	RequireFiniteRange(W.WindPrevailingY, -1.0, 1.0, TEXT("WeatherConfig.WindPrevailingY"), Out);
	RequireFiniteRange(W.WindOscillationDeg, 0.0, 180.0, TEXT("WeatherConfig.WindOscillationDeg"), Out);
	RequireFiniteRange(static_cast<double>(W.WindCycleTicks), 100.0, 1000000.0, TEXT("WeatherConfig.WindCycleTicks"),
	                   Out);
	RequireFiniteRange(W.AutumnLeafMaxWetness, 0.0, 1.0, TEXT("WeatherConfig.AutumnLeafMaxWetness"), Out);
	RequireColorFiniteAndUnit(W.SeasonalTintSpring, TEXT("WeatherConfig.SeasonalTintSpring"), Out);
	RequireColorFiniteAndUnit(W.SeasonalTintSummer, TEXT("WeatherConfig.SeasonalTintSummer"), Out);
	RequireColorFiniteAndUnit(W.SeasonalTintAutumn, TEXT("WeatherConfig.SeasonalTintAutumn"), Out);
	RequireColorFiniteAndUnit(W.SeasonalTintWinter, TEXT("WeatherConfig.SeasonalTintWinter"), Out);
}

void ValidateWeatherV011Curves(const FMurimWeatherConfig& W, FMurimConfigValidationResult& Out)
{
	RequireFiniteRange(W.PuddleGainRainPerTick, 0.0001, 1.0, TEXT("WeatherConfig.PuddleGainRainPerTick"), Out);
	RequireFiniteRange(W.PuddleLossClearPerTick, 0.0001, 1.0, TEXT("WeatherConfig.PuddleLossClearPerTick"), Out);
	RequireFiniteRange(W.PuddleLossMistPerTick, 0.0001, 1.0, TEXT("WeatherConfig.PuddleLossMistPerTick"), Out);
	RequireFiniteRange(W.PuddleLossWinterPerTick, 0.0001, 1.0, TEXT("WeatherConfig.PuddleLossWinterPerTick"), Out);
	RequireFiniteRange(W.PuddleMinWetness, 0.0, 1.0, TEXT("WeatherConfig.PuddleMinWetness"), Out);
	RequireFiniteRange(W.MorningMistSlewPerTick, 0.0001, 1.0, TEXT("WeatherConfig.MorningMistSlewPerTick"), Out);
	RequireFiniteRange(W.SunbeamSlewPerTick, 0.0001, 1.0, TEXT("WeatherConfig.SunbeamSlewPerTick"), Out);
	RequireFiniteRange(W.AmbientSlewPerTick, 0.0001, 1.0, TEXT("WeatherConfig.AmbientSlewPerTick"), Out);
	RequireFiniteRange(W.WindGustBaseScale, 0.0, 10.0, TEXT("WeatherConfig.WindGustBaseScale"), Out);
	RequireFiniteRange(W.WindGustWaveScale, 0.0, 10.0, TEXT("WeatherConfig.WindGustWaveScale"), Out);
	RequireFiniteRange(W.SolarLateralTiltBase, 0.25, 1.25, TEXT("WeatherConfig.SolarLateralTiltBase"), Out);
	RequireFiniteRange(W.SolarLateralTiltSeasonDelta, -0.35, 0.35, TEXT("WeatherConfig.SolarLateralTiltSeasonDelta"),
	                   Out);
}
} // namespace

FMurimConfigValidationResult MurimConfigValidator::ValidateValleyBounds(FMurimValleyBoundsConfig& InOutConfig)
{
	FMurimConfigValidationResult Result;
	RequireSchemaV1(InOutConfig.SchemaVersion, TEXT("ValleyBounds.SchemaVersion"), Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.LandscapeResolution), 257.0, 16385.0,
	                   TEXT("ValleyBounds.LandscapeResolution"), Result);
	RequireFiniteRange(InOutConfig.VertexSpacingCm, 10.0, 1000.0, TEXT("ValleyBounds.VertexSpacingCm"), Result);
	RequireFiniteRange(InOutConfig.LandscapeHalfExtentCm, 1000.0, 2000000.0, TEXT("ValleyBounds.LandscapeHalfExtentCm"),
	                   Result);
	RequireFiniteRange(InOutConfig.LandscapeZScale, 1.0, 10000.0, TEXT("ValleyBounds.LandscapeZScale"), Result);
	RequireFiniteRange(InOutConfig.PlayableMinXCm, -InOutConfig.LandscapeHalfExtentCm, 0.0,
	                   TEXT("ValleyBounds.PlayableMinXCm"), Result);
	RequireFiniteRange(InOutConfig.PlayableMaxXCm, InOutConfig.PlayableMinXCm + 1000.0,
	                   InOutConfig.LandscapeHalfExtentCm, TEXT("ValleyBounds.PlayableMaxXCm"), Result);
	RequireFiniteRange(InOutConfig.PlayableMinYCm, -InOutConfig.LandscapeHalfExtentCm, 0.0,
	                   TEXT("ValleyBounds.PlayableMinYCm"), Result);
	RequireFiniteRange(InOutConfig.PlayableMaxYCm, InOutConfig.PlayableMinYCm + 1000.0,
	                   InOutConfig.LandscapeHalfExtentCm, TEXT("ValleyBounds.PlayableMaxYCm"), Result);
	const double HalfSpanX = 0.5 * (InOutConfig.PlayableMaxXCm - InOutConfig.PlayableMinXCm);
	const double HalfSpanY = 0.5 * (InOutConfig.PlayableMaxYCm - InOutConfig.PlayableMinYCm);
	const double MaxMargin = HalfSpanX < HalfSpanY ? HalfSpanX : HalfSpanY;
	RequireFiniteRange(InOutConfig.SoftClampMarginCm, 0.0, MaxMargin - 1.0, TEXT("ValleyBounds.SoftClampMarginCm"),
	                   Result);
	RequireFiniteRange(InOutConfig.HorizonInnerRadiusCm, 1000.0, 2000000.0, TEXT("ValleyBounds.HorizonInnerRadiusCm"),
	                   Result);
	RequireFiniteRange(InOutConfig.HorizonOuterRadiusCm, InOutConfig.HorizonInnerRadiusCm + 1000.0, 10000000.0,
	                   TEXT("ValleyBounds.HorizonOuterRadiusCm"), Result);

	if (!Result.bValid)
	{
		InOutConfig = FMurimValleyBoundsConfig{};
	}
	return Result;
}

FMurimConfigValidationResult MurimConfigValidator::ValidateCameraConfig(FMurimCameraConfig& InOutConfig)
{
	FMurimConfigValidationResult Result;
	RequireSchemaV1(InOutConfig.SchemaVersion, TEXT("CameraConfig.SchemaVersion"), Result);
	ValidateCameraZoomAndPitch(InOutConfig, Result);
	ValidateCameraControls(InOutConfig, Result);
	ValidateCameraFollowAndOrbit(InOutConfig, Result);
	ValidateCameraV014SmoothingAndControls(InOutConfig, Result);

	if (!Result.bValid)
	{
		InOutConfig = FMurimCameraConfig{};
	}
	return Result;
}

FMurimConfigValidationResult MurimConfigValidator::ValidateClockConfig(FMurimClockConfig& InOutConfig)
{
	FMurimConfigValidationResult Result;
	RequireSchemaV1(InOutConfig.SchemaVersion, TEXT("ClockConfig.SchemaVersion"), Result);
	RequireFiniteRange(InOutConfig.BaseTickSeconds, 0.005, 1.0, TEXT("ClockConfig.BaseTickSeconds"), Result);
	RequireFiniteRange(InOutConfig.MaxDeltaSeconds, InOutConfig.BaseTickSeconds, 1.0,
	                   TEXT("ClockConfig.MaxDeltaSeconds"), Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.TicksPerGameHour), 1.0, 10000.0,
	                   TEXT("ClockConfig.TicksPerGameHour"), Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.TicksPerGameDay), 24.0, 240000.0,
	                   TEXT("ClockConfig.TicksPerGameDay"), Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.DaysPerSeason), 1.0, 365.0, TEXT("ClockConfig.DaysPerSeason"),
	                   Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.SeasonsPerYear), 4.0, 4.0, TEXT("ClockConfig.SeasonsPerYear"),
	                   Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.NormalMultiplier), 1.0, 100.0,
	                   TEXT("ClockConfig.NormalMultiplier"), Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.FastMultiplier),
	                   static_cast<double>(InOutConfig.NormalMultiplier + 1), 100.0, TEXT("ClockConfig.FastMultiplier"),
	                   Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.FastestMultiplier),
	                   static_cast<double>(InOutConfig.FastMultiplier + 1), 200.0,
	                   TEXT("ClockConfig.FastestMultiplier"), Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.InitialYear), 1.0, 9999.0, TEXT("ClockConfig.InitialYear"),
	                   Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.InitialSeasonIndex), 0.0, 3.0,
	                   TEXT("ClockConfig.InitialSeasonIndex"), Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.InitialDayOfSeason), 1.0,
	                   static_cast<double>(InOutConfig.DaysPerSeason), TEXT("ClockConfig.InitialDayOfSeason"), Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.InitialTickInDay), 0.0,
	                   static_cast<double>(InOutConfig.TicksPerGameDay - 1), TEXT("ClockConfig.InitialTickInDay"),
	                   Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.TitleTickInDay), 0.0,
	                   static_cast<double>(InOutConfig.TicksPerGameDay - 1), TEXT("ClockConfig.TitleTickInDay"),
	                   Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.DawnStartTick), 0.0,
	                   static_cast<double>(InOutConfig.TicksPerGameDay - 4), TEXT("ClockConfig.DawnStartTick"), Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.DayStartTick),
	                   static_cast<double>(InOutConfig.DawnStartTick + 1),
	                   static_cast<double>(InOutConfig.TicksPerGameDay - 3), TEXT("ClockConfig.DayStartTick"), Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.DuskStartTick),
	                   static_cast<double>(InOutConfig.DayStartTick + 1),
	                   static_cast<double>(InOutConfig.TicksPerGameDay - 2), TEXT("ClockConfig.DuskStartTick"), Result);
	RequireFiniteRange(
	    static_cast<double>(InOutConfig.NightStartTick), static_cast<double>(InOutConfig.DuskStartTick + 1),
	    static_cast<double>(InOutConfig.TicksPerGameDay - 1), TEXT("ClockConfig.NightStartTick"), Result);

	if (!Result.bValid)
	{
		InOutConfig = FMurimClockConfig{};
	}
	return Result;
}

FMurimConfigValidationResult MurimConfigValidator::ValidateWeatherConfig(FMurimWeatherConfig& InOutConfig)
{
	FMurimConfigValidationResult Result;
	RequireSchemaV1(InOutConfig.SchemaVersion, TEXT("WeatherConfig.SchemaVersion"), Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.InitialClearTicks), 0.0, 100000.0,
	                   TEXT("WeatherConfig.InitialClearTicks"), Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.MinHoldTicks), 1.0, 100000.0, TEXT("WeatherConfig.MinHoldTicks"),
	                   Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.MaxHoldTicks), static_cast<double>(InOutConfig.MinHoldTicks),
	                   200000.0, TEXT("WeatherConfig.MaxHoldTicks"), Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.WeatherBlendTicks), 1.0, 10000.0,
	                   TEXT("WeatherConfig.WeatherBlendTicks"), Result);
	ValidateMarkovMatrix(InOutConfig, Result);
	ValidateWeatherCurves(InOutConfig, Result);
	ValidateWeatherMistWindSeason(InOutConfig, Result);
	ValidateWeatherV011Curves(InOutConfig, Result);

	if (!Result.bValid)
	{
		InOutConfig = FMurimWeatherConfig{};
	}
	return Result;
}
