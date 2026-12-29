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

bool RequireVec3Finite(const FMurimVec3& V, const TCHAR* FieldName, FMurimConfigValidationResult& Out)
{
	if (!MurimCoreMath::IsFiniteDouble(V.X) || !MurimCoreMath::IsFiniteDouble(V.Y) ||
	    !MurimCoreMath::IsFiniteDouble(V.Z))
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

void ValidateWeatherRatesAndCurves(const FMurimWeatherConfig& W, FMurimConfigValidationResult& Out)
{
	constexpr double MinTickRate = 1e-5;
	RequireFiniteRange(W.CloudTargetClear, 0.0, 1.0, TEXT("WeatherConfig.CloudTargetClear"), Out);
	RequireFiniteRange(W.CloudTargetOvercast, 0.0, 1.0, TEXT("WeatherConfig.CloudTargetOvercast"), Out);
	RequireFiniteRange(W.CloudSlewPerTick, MinTickRate, 1.0, TEXT("WeatherConfig.CloudSlewPerTick"), Out);
	RequireFiniteRange(W.WetnessGainRainPerTick, MinTickRate, 1.0, TEXT("WeatherConfig.WetnessGainRainPerTick"), Out);
	RequireFiniteRange(W.WetnessLossClearPerTick, MinTickRate, 1.0, TEXT("WeatherConfig.WetnessLossClearPerTick"), Out);
	RequireFiniteRange(W.WetnessLossMistPerTick, MinTickRate, 1.0, TEXT("WeatherConfig.WetnessLossMistPerTick"), Out);
	RequireFiniteRange(W.WetnessLossWinterPerTick, MinTickRate, 1.0, TEXT("WeatherConfig.WetnessLossWinterPerTick"), Out);
	RequireFiniteRange(W.PuddleGainRainPerTick, MinTickRate, 1.0, TEXT("WeatherConfig.PuddleGainRainPerTick"), Out);
	RequireFiniteRange(W.PuddleLossClearPerTick, MinTickRate, 1.0, TEXT("WeatherConfig.PuddleLossClearPerTick"), Out);
	RequireFiniteRange(W.PuddleLossMistPerTick, MinTickRate, 1.0, TEXT("WeatherConfig.PuddleLossMistPerTick"), Out);
	RequireFiniteRange(W.PuddleLossWinterPerTick, MinTickRate, 1.0, TEXT("WeatherConfig.PuddleLossWinterPerTick"), Out);
	RequireFiniteRange(W.PuddleMinWetness, 0.0, 1.0, TEXT("WeatherConfig.PuddleMinWetness"), Out);
	RequireFiniteRange(W.SnowGainPerTick, MinTickRate, 1.0, TEXT("WeatherConfig.SnowGainPerTick"), Out);
	RequireFiniteRange(W.SnowWinterAmbientFloorMax, 0.0, 1.0, TEXT("WeatherConfig.SnowWinterAmbientFloorMax"), Out);
	RequireFiniteRange(W.SnowWinterAmbientRampDays, 0.1, 6.0, TEXT("WeatherConfig.SnowWinterAmbientRampDays"), Out);
	RequireFiniteRange(W.SnowMeltPerTick, MinTickRate, 1.0, TEXT("WeatherConfig.SnowMeltPerTick"), Out);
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
	constexpr double MinTickRate = 1e-5;
	RequireFiniteRange(W.MistTargetClear, 0.0, 1.0, TEXT("WeatherConfig.MistTargetClear"), Out);
	RequireFiniteRange(W.MistTargetOvercast, 0.0, 1.0, TEXT("WeatherConfig.MistTargetOvercast"), Out);
	RequireFiniteRange(W.MistTargetRain, 0.0, 1.0, TEXT("WeatherConfig.MistTargetRain"), Out);
	RequireFiniteRange(W.MistTargetSnow, 0.0, 1.0, TEXT("WeatherConfig.MistTargetSnow"), Out);
	RequireFiniteRange(W.MistSlewPerTick, MinTickRate, 1.0, TEXT("WeatherConfig.MistSlewPerTick"), Out);
	RequireFiniteRange(W.MorningMistSlewPerTick, MinTickRate, 1.0, TEXT("WeatherConfig.MorningMistSlewPerTick"), Out);
	RequireFiniteRange(W.SunbeamSlewPerTick, MinTickRate, 1.0, TEXT("WeatherConfig.SunbeamSlewPerTick"), Out);
	RequireFiniteRange(W.AmbientSlewPerTick, MinTickRate, 1.0, TEXT("WeatherConfig.AmbientSlewPerTick"), Out);
	RequireFiniteRange(W.WindTargetClear, 0.0, 1.0, TEXT("WeatherConfig.WindTargetClear"), Out);
	RequireFiniteRange(W.WindTargetOvercast, 0.0, 1.0, TEXT("WeatherConfig.WindTargetOvercast"), Out);
	RequireFiniteRange(W.WindTargetRain, 0.0, 1.0, TEXT("WeatherConfig.WindTargetRain"), Out);
	RequireFiniteRange(W.WindTargetSnow, 0.0, 1.0, TEXT("WeatherConfig.WindTargetSnow"), Out);
	RequireFiniteRange(W.WindSlewPerTick, MinTickRate, 1.0, TEXT("WeatherConfig.WindSlewPerTick"), Out);
	RequireFiniteRange(W.WindTimeBaseScale, 0.0, 10.0, TEXT("WeatherConfig.WindTimeBaseScale"), Out);
	RequireFiniteRange(W.WindTimeStrengthScale, 0.0, 10.0, TEXT("WeatherConfig.WindTimeStrengthScale"), Out);
	RequireFiniteRange(W.WindGustBaseScale, 0.0, 10.0, TEXT("WeatherConfig.WindGustBaseScale"), Out);
	RequireFiniteRange(W.WindGustWaveScale, 0.0, 10.0, TEXT("WeatherConfig.WindGustWaveScale"), Out);
	RequireFiniteRange(W.WindPrevailingX, -1.0, 1.0, TEXT("WeatherConfig.WindPrevailingX"), Out);
	RequireFiniteRange(W.WindPrevailingY, -1.0, 1.0, TEXT("WeatherConfig.WindPrevailingY"), Out);
	RequireFiniteRange(W.WindOscillationDeg, 0.0, 180.0, TEXT("WeatherConfig.WindOscillationDeg"), Out);
	RequireFiniteRange(static_cast<double>(W.WindCycleTicks), 100.0, 1000000.0, TEXT("WeatherConfig.WindCycleTicks"),
	                   Out);
	RequireFiniteRange(W.AutumnLeafMaxWetness, 0.0, 1.0, TEXT("WeatherConfig.AutumnLeafMaxWetness"), Out);
	RequireFiniteRange(W.SolarLateralTiltBase, 0.25, 1.25, TEXT("WeatherConfig.SolarLateralTiltBase"), Out);
	RequireFiniteRange(W.SolarLateralTiltSeasonDelta, -0.35, 0.35, TEXT("WeatherConfig.SolarLateralTiltSeasonDelta"),
	                   Out);
	RequireColorFiniteAndUnit(W.SeasonalTintSpring, TEXT("WeatherConfig.SeasonalTintSpring"), Out);
	RequireColorFiniteAndUnit(W.SeasonalTintSummer, TEXT("WeatherConfig.SeasonalTintSummer"), Out);
	RequireColorFiniteAndUnit(W.SeasonalTintAutumn, TEXT("WeatherConfig.SeasonalTintAutumn"), Out);
	RequireColorFiniteAndUnit(W.SeasonalTintWinter, TEXT("WeatherConfig.SeasonalTintWinter"), Out);
}
bool IsValidDistrictRect(const FMurimDistrictRect& R)
{
	return !R.DisplayName.IsEmpty() && MurimCoreMath::IsFiniteDouble(R.MinXCm) &&
	       MurimCoreMath::IsFiniteDouble(R.MaxXCm) && MurimCoreMath::IsFiniteDouble(R.MinYCm) &&
	       MurimCoreMath::IsFiniteDouble(R.MaxYCm) && MurimCoreMath::IsFiniteDouble(R.CentroidXCm) &&
	       MurimCoreMath::IsFiniteDouble(R.CentroidYCm) && R.MaxXCm > R.MinXCm && R.MaxYCm > R.MinYCm;
}
} // namespace

FMurimConfigValidationResult MurimConfigValidator::ValidateShuangjinBounds(FMurimShuangjinBoundsConfig& InOutConfig)
{
	FMurimConfigValidationResult Result;
	RequireSchemaV1(InOutConfig.SchemaVersion, TEXT("ShuangjinBounds.SchemaVersion"), Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.LandscapeResolution), 257.0, 16385.0,
	                   TEXT("ShuangjinBounds.LandscapeResolution"), Result);
	RequireFiniteRange(InOutConfig.VertexSpacingCm, 10.0, 1000.0, TEXT("ShuangjinBounds.VertexSpacingCm"), Result);
	RequireFiniteRange(InOutConfig.LandscapeHalfExtentCm, 1000.0, 2000000.0,
	                   TEXT("ShuangjinBounds.LandscapeHalfExtentCm"), Result);
	RequireFiniteRange(InOutConfig.LandscapeZScale, 1.0, 10000.0, TEXT("ShuangjinBounds.LandscapeZScale"), Result);
	RequireFiniteRange(InOutConfig.WaterSurfaceZCm, -10000.0, 10000.0, TEXT("ShuangjinBounds.WaterSurfaceZCm"),
	                   Result);
	RequireFiniteRange(InOutConfig.PlayableMinXCm, -InOutConfig.LandscapeHalfExtentCm, 0.0,
	                   TEXT("ShuangjinBounds.PlayableMinXCm"), Result);
	RequireFiniteRange(InOutConfig.PlayableMaxXCm, InOutConfig.PlayableMinXCm + 1000.0,
	                   InOutConfig.LandscapeHalfExtentCm, TEXT("ShuangjinBounds.PlayableMaxXCm"), Result);
	RequireFiniteRange(InOutConfig.PlayableMinYCm, -InOutConfig.LandscapeHalfExtentCm, 0.0,
	                   TEXT("ShuangjinBounds.PlayableMinYCm"), Result);
	RequireFiniteRange(InOutConfig.PlayableMaxYCm, InOutConfig.PlayableMinYCm + 1000.0,
	                   InOutConfig.LandscapeHalfExtentCm, TEXT("ShuangjinBounds.PlayableMaxYCm"), Result);
	const double HalfSpanX = 0.5 * (InOutConfig.PlayableMaxXCm - InOutConfig.PlayableMinXCm);
	const double HalfSpanY = 0.5 * (InOutConfig.PlayableMaxYCm - InOutConfig.PlayableMinYCm);
	const double MaxMargin = HalfSpanX < HalfSpanY ? HalfSpanX : HalfSpanY;
	RequireFiniteRange(InOutConfig.SoftClampMarginCm, 0.0, MaxMargin - 1.0, TEXT("ShuangjinBounds.SoftClampMarginCm"),
	                   Result);
	RequireFiniteRange(InOutConfig.MinWaterClearanceCm, InOutConfig.WaterSurfaceZCm + 28.0, 5000.0,
	                   TEXT("ShuangjinBounds.MinWaterClearanceCm"), Result);
	RequireFiniteRange(InOutConfig.SkyCeilingZCm, InOutConfig.MinWaterClearanceCm + 1000.0, 500000.0,
	                   TEXT("ShuangjinBounds.SkyCeilingZCm"), Result);
	RequireFiniteRange(InOutConfig.ShelterBoundsMinXCm, -100000.0, InOutConfig.PlayableMinXCm,
	                   TEXT("ShuangjinBounds.ShelterBoundsMinXCm"), Result);
	RequireFiniteRange(InOutConfig.ShelterBoundsMaxXCm, InOutConfig.PlayableMaxXCm, 100000.0,
	                   TEXT("ShuangjinBounds.ShelterBoundsMaxXCm"), Result);
	RequireFiniteRange(InOutConfig.ShelterBoundsMinYCm, -100000.0, InOutConfig.PlayableMinYCm,
	                   TEXT("ShuangjinBounds.ShelterBoundsMinYCm"), Result);
	RequireFiniteRange(InOutConfig.ShelterBoundsMaxYCm, InOutConfig.PlayableMaxYCm, 100000.0,
	                   TEXT("ShuangjinBounds.ShelterBoundsMaxYCm"), Result);
	RequireFiniteRange(InOutConfig.HorizonInnerHalfExtentCm, 1000.0, 2000000.0,
	                   TEXT("ShuangjinBounds.HorizonInnerHalfExtentCm"), Result);
	RequireFiniteRange(InOutConfig.HorizonOuterRadiusCm, InOutConfig.HorizonInnerHalfExtentCm + 1000.0, 10000000.0,
	                   TEXT("ShuangjinBounds.HorizonOuterRadiusCm"), Result);
	RequireVec3Finite(InOutConfig.LanternWardCenterCm, TEXT("ShuangjinBounds.LanternWardCenterCm"), Result);

	if (!Result.bValid)
	{
		InOutConfig = FMurimShuangjinBoundsConfig{};
	}
	return Result;
}

FMurimConfigValidationResult MurimConfigValidator::ValidateGhostCameraConfig(FMurimGhostCameraConfig& InOutConfig)
{
	FMurimConfigValidationResult Result;
	RequireSchemaV1(InOutConfig.SchemaVersion, TEXT("GhostCameraConfig.SchemaVersion"), Result);
	RequireFiniteRange(InOutConfig.FovDeg, 30.0, 120.0, TEXT("GhostCameraConfig.FovDeg"), Result);
	RequireFiniteRange(InOutConfig.CollisionSphereRadiusCm, 5.0, 200.0,
	                   TEXT("GhostCameraConfig.CollisionSphereRadiusCm"), Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.MaxSlideIterations), 1.0, 8.0,
	                   TEXT("GhostCameraConfig.MaxSlideIterations"), Result);
	RequireFiniteRange(InOutConfig.MinPitchDeg, -89.0, -10.0, TEXT("GhostCameraConfig.MinPitchDeg"), Result);
	RequireFiniteRange(InOutConfig.MaxPitchDeg, 10.0, 89.0, TEXT("GhostCameraConfig.MaxPitchDeg"), Result);
	RequireFiniteRange(InOutConfig.MouseDegPerCount, 0.01, 5.0, TEXT("GhostCameraConfig.MouseDegPerCount"), Result);
	RequireFiniteRange(InOutConfig.MinSensitivity, 0.05, 5.0, TEXT("GhostCameraConfig.MinSensitivity"), Result);
	RequireFiniteRange(InOutConfig.MaxSensitivity, InOutConfig.MinSensitivity, 10.0,
	                   TEXT("GhostCameraConfig.MaxSensitivity"), Result);
	RequireFiniteRange(InOutConfig.DefaultSensitivity, InOutConfig.MinSensitivity, InOutConfig.MaxSensitivity,
	                   TEXT("GhostCameraConfig.DefaultSensitivity"), Result);
	RequireFiniteRange(InOutConfig.MinUserBaseSpeedCmPerSec, 50.0, 5000.0,
	                   TEXT("GhostCameraConfig.MinUserBaseSpeedCmPerSec"), Result);
	RequireFiniteRange(InOutConfig.MaxUserBaseSpeedCmPerSec, InOutConfig.MinUserBaseSpeedCmPerSec, 20000.0,
	                   TEXT("GhostCameraConfig.MaxUserBaseSpeedCmPerSec"), Result);
	RequireFiniteRange(InOutConfig.DefaultBaseFlightSpeedCmPerSec, InOutConfig.MinUserBaseSpeedCmPerSec,
	                   InOutConfig.MaxUserBaseSpeedCmPerSec, TEXT("GhostCameraConfig.DefaultBaseFlightSpeedCmPerSec"),
	                   Result);
	RequireFiniteRange(InOutConfig.MinSessionSpeedCmPerSec, 10.0, InOutConfig.MinUserBaseSpeedCmPerSec,
	                   TEXT("GhostCameraConfig.MinSessionSpeedCmPerSec"), Result);
	RequireFiniteRange(InOutConfig.MaxSessionSpeedCmPerSec, InOutConfig.MaxUserBaseSpeedCmPerSec, 50000.0,
	                   TEXT("GhostCameraConfig.MaxSessionSpeedCmPerSec"), Result);
	RequireFiniteRange(InOutConfig.WheelStepFactor, 1.01, 3.0, TEXT("GhostCameraConfig.WheelStepFactor"), Result);
	RequireFiniteRange(InOutConfig.ShiftMultiplier, 1.0, 10.0, TEXT("GhostCameraConfig.ShiftMultiplier"), Result);
	RequireFiniteRange(InOutConfig.AltMultiplier, 0.05, 1.0, TEXT("GhostCameraConfig.AltMultiplier"), Result);
	RequireFiniteRange(InOutConfig.AccelTauSec, 0.0, 2.0, TEXT("GhostCameraConfig.AccelTauSec"), Result);
	RequireFiniteRange(InOutConfig.DecelTauSec, 0.0, 2.0, TEXT("GhostCameraConfig.DecelTauSec"), Result);
	RequireFiniteRange(InOutConfig.MaxFrameDtSec, 0.01, 1.0, TEXT("GhostCameraConfig.MaxFrameDtSec"), Result);
	RequireFiniteRange(InOutConfig.DoorInteractReachCm, 50.0, 2000.0, TEXT("GhostCameraConfig.DoorInteractReachCm"),
	                   Result);
	RequireFiniteRange(InOutConfig.DoorNudgeMarginCm, 1.0, 200.0, TEXT("GhostCameraConfig.DoorNudgeMarginCm"), Result);
	RequireVec3Finite(InOutConfig.HomePosCm, TEXT("GhostCameraConfig.HomePosCm"), Result);
	RequireFiniteRange(InOutConfig.HomeYawDeg, -360.0, 360.0, TEXT("GhostCameraConfig.HomeYawDeg"), Result);
	RequireFiniteRange(InOutConfig.HomePitchDeg, InOutConfig.MinPitchDeg, InOutConfig.MaxPitchDeg,
	                   TEXT("GhostCameraConfig.HomePitchDeg"), Result);
	RequireFiniteRange(InOutConfig.HomeTransitionDurationSec, 0.05, 10.0,
	                   TEXT("GhostCameraConfig.HomeTransitionDurationSec"), Result);
	RequireVec3Finite(InOutConfig.TitleDriftStartPosCm, TEXT("GhostCameraConfig.TitleDriftStartPosCm"), Result);
	RequireVec3Finite(InOutConfig.TitleDriftEndPosCm, TEXT("GhostCameraConfig.TitleDriftEndPosCm"), Result);
	RequireVec3Finite(InOutConfig.TitleDriftLookTargetCm, TEXT("GhostCameraConfig.TitleDriftLookTargetCm"), Result);
	RequireFiniteRange(InOutConfig.TitleDriftPeriodSec, 1.0, 600.0, TEXT("GhostCameraConfig.TitleDriftPeriodSec"),
	                   Result);

	if (!Result.bValid)
	{
		InOutConfig = FMurimGhostCameraConfig{};
	}
	return Result;
}

FMurimConfigValidationResult MurimConfigValidator::ValidateHeroMovementConfig(FMurimHeroMovementConfig& InOutConfig)
{
	FMurimHeroMovementConfig& C = InOutConfig;
	FMurimConfigValidationResult Result;
	RequireSchemaV1(C.SchemaVersion, TEXT("HeroMovement.SchemaVersion"), Result);
	RequireFiniteRange(C.HeroHeightCm, 140.0, 210.0, TEXT("HeroMovement.HeroHeightCm"), Result);
	RequireFiniteRange(C.CapsuleRadiusCm, 20.0, 40.0, TEXT("HeroMovement.CapsuleRadiusCm"), Result);
	RequireFiniteRange(C.CapsuleHalfHeightCm, 80.0, 100.0, TEXT("HeroMovement.CapsuleHalfHeightCm"), Result);
	RequireFiniteRange(C.WalkSpeedCmPerSec, 80.0, 220.0, TEXT("HeroMovement.WalkSpeedCmPerSec"), Result);
	RequireFiniteRange(C.JogSpeedCmPerSec, 220.0, 500.0, TEXT("HeroMovement.JogSpeedCmPerSec"), Result);
	RequireFiniteRange(C.SprintSpeedCmPerSec, 500.0, 670.0, TEXT("HeroMovement.SprintSpeedCmPerSec"), Result);
	RequireFiniteRange(C.WalkStepsPerSec, 1.2, 2.6, TEXT("HeroMovement.WalkStepsPerSec"), Result);
	RequireFiniteRange(C.JogStepsPerSec, 2.2, 3.6, TEXT("HeroMovement.JogStepsPerSec"), Result);
	RequireFiniteRange(C.SprintStepsPerSec, 3.0, 4.6, TEXT("HeroMovement.SprintStepsPerSec"), Result);
	RequireFiniteRange(C.WalkStartSec, 0.05, 0.6, TEXT("HeroMovement.WalkStartSec"), Result);
	RequireFiniteRange(C.JogStartSec, 0.05, 0.6, TEXT("HeroMovement.JogStartSec"), Result);
	RequireFiniteRange(C.SprintStartSec, 0.1, 0.8, TEXT("HeroMovement.SprintStartSec"), Result);
	RequireFiniteRange(C.WalkStopSec, 0.05, 0.6, TEXT("HeroMovement.WalkStopSec"), Result);
	RequireFiniteRange(C.JogStopSec, 0.05, 0.6, TEXT("HeroMovement.JogStopSec"), Result);
	RequireFiniteRange(C.SprintStopSec, 0.05, 0.6, TEXT("HeroMovement.SprintStopSec"), Result);
	RequireFiniteRange(C.GaitChangeSec, 0.2, 0.4, TEXT("HeroMovement.GaitChangeSec"), Result);
	RequireFiniteRange(C.PivotMinAngleDeg, 90.0, 170.0, TEXT("HeroMovement.PivotMinAngleDeg"), Result);
	RequireFiniteRange(C.SprintReverseSec, 0.4, 1.0, TEXT("HeroMovement.SprintReverseSec"), Result);
	RequireFiniteRange(C.WalkTurnDegPerSec, 90.0, 1440.0, TEXT("HeroMovement.WalkTurnDegPerSec"), Result);
	RequireFiniteRange(C.JogTurnDegPerSec, 90.0, 1440.0, TEXT("HeroMovement.JogTurnDegPerSec"), Result);
	RequireFiniteRange(C.SprintTurnDegPerSec, 90.0, 1440.0, TEXT("HeroMovement.SprintTurnDegPerSec"), Result);
	RequireFiniteRange(C.TorsoLeadSec, 0.0, 0.4, TEXT("HeroMovement.TorsoLeadSec"), Result);
	RequireFiniteRange(C.TorsoLeadMaxDeg, 0.0, 60.0, TEXT("HeroMovement.TorsoLeadMaxDeg"), Result);
	RequireFiniteRange(C.MaxStepHeightCm, 20.0, 45.0, TEXT("HeroMovement.MaxStepHeightCm"), Result);
	RequireFiniteRange(C.MaxWalkableSlopeDeg, 30.0, 60.0, TEXT("HeroMovement.MaxWalkableSlopeDeg"), Result);
	RequireFiniteRange(C.JumpHeightCm, 20.0, 100.0, TEXT("HeroMovement.JumpHeightCm"), Result);
	RequireFiniteRange(C.JumpAirTimeSec, 0.3, 1.2, TEXT("HeroMovement.JumpAirTimeSec"), Result);
	RequireFiniteRange(C.JumpBufferSec, 0.0, 0.3, TEXT("HeroMovement.JumpBufferSec"), Result);
	RequireFiniteRange(C.JumpCoyoteSec, 0.0, 0.3, TEXT("HeroMovement.JumpCoyoteSec"), Result);
	RequireFiniteRange(C.AirControlCmPerSec2, 0.0, 2000.0, TEXT("HeroMovement.AirControlCmPerSec2"), Result);
	RequireFiniteRange(C.LandSec, 0.05, 0.4, TEXT("HeroMovement.LandSec"), Result);
	RequireFiniteRange(C.StairWalkTreadsPerStep, 1.0, 3.0, TEXT("HeroMovement.StairWalkTreadsPerStep"), Result);
	RequireFiniteRange(C.StairJogTreadsPerStep, 1.0, 3.0, TEXT("HeroMovement.StairJogTreadsPerStep"), Result);
	RequireFiniteRange(C.StairSprintTreadsPerStep, 1.0, 4.0, TEXT("HeroMovement.StairSprintTreadsPerStep"), Result);
	RequireFiniteRange(C.StairWalkStepsPerSec, 1.0, 3.0, TEXT("HeroMovement.StairWalkStepsPerSec"), Result);
	RequireFiniteRange(C.StairJogStepsPerSec, 2.0, 4.0, TEXT("HeroMovement.StairJogStepsPerSec"), Result);
	RequireFiniteRange(C.StairSprintStepsPerSec, 2.5, 5.0, TEXT("HeroMovement.StairSprintStepsPerSec"), Result);
	RequireFiniteRange(C.StairMinRiseCm, 4.0, 15.0, TEXT("HeroMovement.StairMinRiseCm"), Result);
	RequireFiniteRange(C.StairMaxRiseCm, 15.0, 30.0, TEXT("HeroMovement.StairMaxRiseCm"), Result);
	RequireFiniteRange(C.StairMinTreadCm, 10.0, 30.0, TEXT("HeroMovement.StairMinTreadCm"), Result);
	RequireFiniteRange(C.StairMaxTreadCm, 30.0, 120.0, TEXT("HeroMovement.StairMaxTreadCm"), Result);
	RequireFiniteRange(C.DoorReachCm, 100.0, 600.0, TEXT("HeroMovement.DoorReachCm"), Result);
	RequireVec3Finite(C.StartFeetCm, TEXT("HeroMovement.StartFeetCm"), Result);
	RequireFiniteRange(C.StartYawDeg, -360.0, 360.0, TEXT("HeroMovement.StartYawDeg"), Result);
	if (!Result.bValid)
	{
		C = FMurimHeroMovementConfig{};
	}
	return Result;
}

FMurimConfigValidationResult MurimConfigValidator::ValidateHeroCameraConfig(FMurimHeroCameraConfig& InOutConfig)
{
	FMurimHeroCameraConfig& C = InOutConfig;
	FMurimConfigValidationResult Result;
	RequireSchemaV1(C.SchemaVersion, TEXT("HeroCamera.SchemaVersion"), Result);
	for (const FMurimHeroCameraFraming* Framing : {&C.Explore, &C.Sprint, &C.Room})
	{
		// Trailing comes on top of the resting distance and the total may not pass the limit.
		RequireFiniteRange(Framing->DistanceCm, 150.0, C.MaxDistanceCm - C.MaxTrailCm, TEXT("HeroCamera.DistanceCm"),
		                   Result);
		RequireFiniteRange(Framing->SideOffsetCm, 0.0, 120.0, TEXT("HeroCamera.SideOffsetCm"), Result);
		RequireFiniteRange(Framing->FollowHeightCm, 100.0, 170.0, TEXT("HeroCamera.FollowHeightCm"), Result);
		RequireFiniteRange(Framing->RestPitchDeg, -20.0, 10.0, TEXT("HeroCamera.RestPitchDeg"), Result);
	}
	RequireFiniteRange(C.FovDeg, C.MinFovDeg, C.MaxFovDeg, TEXT("HeroCamera.FovDeg"), Result);
	RequireFiniteRange(C.MinFovDeg, 50.0, 75.0, TEXT("HeroCamera.MinFovDeg"), Result);
	RequireFiniteRange(C.MaxFovDeg, 75.0, 110.0, TEXT("HeroCamera.MaxFovDeg"), Result);
	RequireFiniteRange(C.MinPitchDeg, -89.0, -30.0, TEXT("HeroCamera.MinPitchDeg"), Result);
	RequireFiniteRange(C.MaxPitchDeg, 20.0, 89.0, TEXT("HeroCamera.MaxPitchDeg"), Result);
	RequireFiniteRange(C.MouseDegPerCount, 0.01, 5.0, TEXT("HeroCamera.MouseDegPerCount"), Result);
	RequireFiniteRange(C.MaxTrailCm, 0.0, 100.0, TEXT("HeroCamera.MaxTrailCm"), Result);
	RequireFiniteRange(C.MaxDistanceCm, 300.0, 600.0, TEXT("HeroCamera.MaxDistanceCm"), Result);
	RequireFiniteRange(C.MinDistanceScale, 0.5, 1.0, TEXT("HeroCamera.MinDistanceScale"), Result);
	RequireFiniteRange(C.MaxDistanceScale, 1.0, 1.5, TEXT("HeroCamera.MaxDistanceScale"), Result);
	RequireFiniteRange(C.DistanceChangeSec, 0.6, 0.8, TEXT("HeroCamera.DistanceChangeSec"), Result);
	RequireFiniteRange(C.DistanceReverseWaitSec, 0.0, 2.0, TEXT("HeroCamera.DistanceReverseWaitSec"), Result);
	RequireFiniteRange(C.ProbeRadiusCm, 17.0, 20.0, TEXT("HeroCamera.ProbeRadiusCm"), Result);
	RequireFiniteRange(C.ClearWaitSec, 0.0, 1.0, TEXT("HeroCamera.ClearWaitSec"), Result);
	RequireFiniteRange(C.ReturnSec, 0.1, 2.0, TEXT("HeroCamera.ReturnSec"), Result);
	RequireFiniteRange(C.CloseDistanceCm, 80.0, 250.0, TEXT("HeroCamera.CloseDistanceCm"), Result);
	RequireFiniteRange(C.CloseFollowHeightCm, 120.0, 170.0, TEXT("HeroCamera.CloseFollowHeightCm"), Result);
	RequireFiniteRange(C.FadeStartCm, 50.0, 150.0, TEXT("HeroCamera.FadeStartCm"), Result);
	RequireFiniteRange(C.FadeEndCm, 20.0, 90.0, TEXT("HeroCamera.FadeEndCm"), Result);
	if (C.FadeEndCm >= C.FadeStartCm)
	{
		FailWithWarning(Result, TEXT("HeroCamera.FadeEndCm"));
	}
	RequireFiniteRange(C.FollowLateralLagSec, 0.0, 0.2, TEXT("HeroCamera.FollowLateralLagSec"), Result);
	RequireFiniteRange(C.FollowVerticalLagSec, 0.0, 0.4, TEXT("HeroCamera.FollowVerticalLagSec"), Result);
	RequireFiniteRange(C.RecenterWaitSec, 1.5, 5.0, TEXT("HeroCamera.RecenterWaitSec"), Result);
	RequireFiniteRange(C.RecenterDegPerSec, 5.0, 90.0, TEXT("HeroCamera.RecenterDegPerSec"), Result);
	RequireFiniteRange(C.ShoulderSwapSec, 0.1, 1.5, TEXT("HeroCamera.ShoulderSwapSec"), Result);
	if (!Result.bValid)
	{
		C = FMurimHeroCameraConfig{};
	}
	return Result;
}

namespace
{
void ValidateMethodStrengths(const FMurimCultivationMethodConfig& M, FMurimConfigValidationResult& Out)
{
	// A better grade is never worse than the one below it.
	RequireFiniteRange(M.SectTrainingRate, 1.0, 3.0, TEXT("Cultivation.SectTrainingRate"), Out);
	RequireFiniteRange(M.GrandTrainingRate, M.SectTrainingRate, 3.0, TEXT("Cultivation.GrandTrainingRate"), Out);
	RequireFiniteRange(M.SupremeTrainingRate, M.GrandTrainingRate, 3.0, TEXT("Cultivation.SupremeTrainingRate"), Out);
	RequireFiniteRange(M.SectReserveSaving, 0.0, 0.25, TEXT("Cultivation.SectReserveSaving"), Out);
	RequireFiniteRange(M.GrandReserveSaving, M.SectReserveSaving, 0.25, TEXT("Cultivation.GrandReserveSaving"), Out);
	RequireFiniteRange(M.SupremeReserveSaving, M.GrandReserveSaving, 0.25, TEXT("Cultivation.SupremeReserveSaving"),
	                   Out);
	RequireFiniteRange(M.TraitReserveSaving, 0.0, 0.1, TEXT("Cultivation.TraitReserveSaving"), Out);
	RequireFiniteRange(M.MaterialsPerStage, 1.0, 1000.0, TEXT("Cultivation.MaterialsPerStage"), Out);
	RequireFiniteRange(M.SelfReliantMaterialRate, 1.0, 3.0, TEXT("Cultivation.SelfReliantMaterialRate"), Out);
	RequireFiniteRange(M.SelfReliantGroundShare, 0.0, 1.0, TEXT("Cultivation.SelfReliantGroundShare"), Out);
	RequireFiniteRange(M.SelfReliantTribulationIntensity, 1.0, 3.0, TEXT("Cultivation.SelfReliantTribulationIntensity"),
	                   Out);
	RequireFiniteRange(M.UnorthodoxTribulationIntensity, 1.0, 3.0, TEXT("Cultivation.UnorthodoxTribulationIntensity"),
	                   Out);
	RequireFiniteRange(M.UnorthodoxTrainingRate, 1.0, 3.0, TEXT("Cultivation.UnorthodoxTrainingRate"), Out);
	RequireFiniteRange(M.UnorthodoxStagnationPerSession, 0.0, 100.0, TEXT("Cultivation.UnorthodoxStagnationPerSession"),
	                   Out);
	RequireFiniteRange(M.UnorthodoxHeartStrainPerSession, 0.0, 100.0,
	                   TEXT("Cultivation.UnorthodoxHeartStrainPerSession"), Out);
	RequireFiniteRange(M.UnorthodoxYamenHeat, 0.0, 100.0, TEXT("Cultivation.UnorthodoxYamenHeat"), Out);
	RequireFiniteRange(M.UnorthodoxSectHostility, 0.0, 100.0, TEXT("Cultivation.UnorthodoxSectHostility"), Out);
}

void ValidateMethodChanges(const FMurimCultivationMethodConfig& M, FMurimConfigValidationResult& Out)
{
	RequireFiniteRange(M.FavorableTrainingRate, 1.0, 3.0, TEXT("Cultivation.FavorableTrainingRate"), Out);
	RequireFiniteRange(M.ThinTrainingRate, 0.1, 1.0, TEXT("Cultivation.ThinTrainingRate"), Out);
	RequireFiniteRange(M.CloudedTrainingRate, M.StagnantTrainingRate, 1.0, TEXT("Cultivation.CloudedTrainingRate"),
	                   Out);
	RequireFiniteRange(M.StagnantTrainingRate, 0.1, 1.0, TEXT("Cultivation.StagnantTrainingRate"), Out);
	RequireFiniteRange(M.StagnationClearedPerDay, 0.1, 100.0, TEXT("Cultivation.StagnationClearedPerDay"), Out);
	RequireFiniteRange(M.DaoHeartSettledPerDay, 0.1, 100.0, TEXT("Cultivation.DaoHeartSettledPerDay"), Out);
	RequireFiniteRange(static_cast<double>(M.SectEvolutionRealm), 1.0, 9.0, TEXT("Cultivation.SectEvolutionRealm"),
	                   Out);
	RequireFiniteRange(static_cast<double>(M.GrandEvolutionRealm), M.SectEvolutionRealm, 9.0,
	                   TEXT("Cultivation.GrandEvolutionRealm"), Out);
	RequireFiniteRange(static_cast<double>(M.SupremeEvolutionRealm), M.GrandEvolutionRealm, 9.0,
	                   TEXT("Cultivation.SupremeEvolutionRealm"), Out);
	RequireFiniteRange(M.SectEvolutionHours, 1.0, 720.0, TEXT("Cultivation.SectEvolutionHours"), Out);
	RequireFiniteRange(M.GrandEvolutionHours, 1.0, 720.0, TEXT("Cultivation.GrandEvolutionHours"), Out);
	RequireFiniteRange(M.SupremeEvolutionHours, 1.0, 720.0, TEXT("Cultivation.SupremeEvolutionHours"), Out);
	RequireFiniteRange(M.LowRealmSwitchHours, 1.0, 720.0, TEXT("Cultivation.LowRealmSwitchHours"), Out);
	RequireFiniteRange(M.MiddleRealmSwitchHours, 1.0, 720.0, TEXT("Cultivation.MiddleRealmSwitchHours"), Out);
	RequireFiniteRange(M.HighRealmSwitchHours, 1.0, 720.0, TEXT("Cultivation.HighRealmSwitchHours"), Out);
	RequireFiniteRange(static_cast<double>(M.ReattunementSessions), 1.0, 100.0,
	                   TEXT("Cultivation.ReattunementSessions"), Out);
	RequireFiniteRange(static_cast<double>(M.FamiliarReattunementSessions), 1.0, M.ReattunementSessions,
	                   TEXT("Cultivation.FamiliarReattunementSessions"), Out);
	RequireFiniteRange(M.ReattunementStart, 0.1, 1.0, TEXT("Cultivation.ReattunementStart"), Out);
	RequireFiniteRange(M.ReattunementFloor, 0.1, 1.0, TEXT("Cultivation.ReattunementFloor"), Out);
}
} // namespace

FMurimConfigValidationResult MurimConfigValidator::ValidateCultivationConfig(FMurimCultivationConfig& InOutConfig)
{
	FMurimCultivationConfig& C = InOutConfig;
	FMurimConfigValidationResult Result;
	RequireSchemaV1(C.SchemaVersion, TEXT("Cultivation.SchemaVersion"), Result);
	RequireFiniteRange(static_cast<double>(C.SessionsPerStage), 1.0, 1000.0, TEXT("Cultivation.SessionsPerStage"),
	                   Result);
	RequireFiniteRange(C.BloodEssenceCapacity, 1.0, 10000.0, TEXT("Cultivation.BloodEssenceCapacity"), Result);
	RequireFiniteRange(C.BloodEssenceGrowthPerRealm, 1.0, 4.0, TEXT("Cultivation.BloodEssenceGrowthPerRealm"), Result);
	RequireFiniteRange(C.EssenceCapacity, 1.0, 10000.0, TEXT("Cultivation.EssenceCapacity"), Result);
	RequireFiniteRange(C.EssenceGrowthPerRealm, 1.01, 4.0, TEXT("Cultivation.EssenceGrowthPerRealm"), Result);
	RequireFiniteRange(C.SoulEssenceCapacity, 1.0, 10000.0, TEXT("Cultivation.SoulEssenceCapacity"), Result);
	RequireFiniteRange(C.SoulEssenceGrowthPerRealm, 1.0, 4.0, TEXT("Cultivation.SoulEssenceGrowthPerRealm"), Result);
	RequireFiniteRange(C.StrengthGrowthPerRealm, 1.01, 3.0, TEXT("Cultivation.StrengthGrowthPerRealm"), Result);
	RequireFiniteRange(C.SpeedGrowthPerRealm, 1.001, 1.15, TEXT("Cultivation.SpeedGrowthPerRealm"), Result);
	RequireFiniteRange(C.DurabilityGrowthPerRealm, 1.01, 3.0, TEXT("Cultivation.DurabilityGrowthPerRealm"), Result);
	RequireFiniteRange(C.SoulStrengthGrowthPerRealm, 1.01, 3.0, TEXT("Cultivation.SoulStrengthGrowthPerRealm"), Result);
	// Blood Essence always returns first and Soul Essence last, wherever Essence circulates.
	RequireFiniteRange(C.BloodEssenceRestHours, 0.01, C.BloodEssenceLullHours / 2.0,
	                   TEXT("Cultivation.BloodEssenceRestHours"), Result);
	RequireFiniteRange(C.BloodEssenceLullHours, 0.02, C.EssenceFavorableHours / 2.0,
	                   TEXT("Cultivation.BloodEssenceLullHours"), Result);
	RequireFiniteRange(C.EssenceFavorableHours, 0.04, C.EssenceHours, TEXT("Cultivation.EssenceFavorableHours"),
	                   Result);
	RequireFiniteRange(C.EssenceHours, 0.04, C.SoulEssenceHours / 2.0, TEXT("Cultivation.EssenceHours"), Result);
	RequireFiniteRange(C.EssenceThinHours, C.EssenceHours, C.SoulEssenceHours / 2.0,
	                   TEXT("Cultivation.EssenceThinHours"), Result);
	RequireFiniteRange(C.SoulEssenceHours, 0.08, 2400.0, TEXT("Cultivation.SoulEssenceHours"), Result);
	RequireFiniteRange(C.RehabilitationHours, 1.0, 720.0, TEXT("Cultivation.RehabilitationHours"), Result);
	RequireFiniteRange(C.InjuredBloodEssenceShare, 0.1, 0.95, TEXT("Cultivation.InjuredBloodEssenceShare"), Result);
	ValidateMethodStrengths(C.Methods, Result);
	ValidateMethodChanges(C.Methods, Result);
	if (!Result.bValid)
	{
		C = FMurimCultivationConfig{};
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
	RequireFiniteRange(static_cast<double>(InOutConfig.TicksPerGameHour), 1.0, 20000.0,
	                   TEXT("ClockConfig.TicksPerGameHour"), Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.TicksPerGameDay), 24.0, 480000.0,
	                   TEXT("ClockConfig.TicksPerGameDay"), Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.DaysPerSeason), 1.0, 365.0, TEXT("ClockConfig.DaysPerSeason"),
	                   Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.SeasonsPerYear), 4.0, 4.0, TEXT("ClockConfig.SeasonsPerYear"),
	                   Result);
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
	RequireFiniteRange(static_cast<double>(InOutConfig.InitialClearTicks), 0.0, 200000.0,
	                   TEXT("WeatherConfig.InitialClearTicks"), Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.MinHoldTicks), 1.0, 200000.0, TEXT("WeatherConfig.MinHoldTicks"),
	                   Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.MaxHoldTicks), static_cast<double>(InOutConfig.MinHoldTicks),
	                   400000.0, TEXT("WeatherConfig.MaxHoldTicks"), Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.WeatherBlendTicks), 1.0, 20000.0,
	                   TEXT("WeatherConfig.WeatherBlendTicks"), Result);
	RequireFiniteRange(static_cast<double>(InOutConfig.PassTimeQuantumTicks), 1.0, 2000.0,
	                   TEXT("WeatherConfig.PassTimeQuantumTicks"), Result);
	ValidateMarkovMatrix(InOutConfig, Result);
	ValidateWeatherRatesAndCurves(InOutConfig, Result);
	ValidateWeatherMistWindSeason(InOutConfig, Result);

	if (!Result.bValid)
	{
		InOutConfig = FMurimWeatherConfig{};
	}
	return Result;
}

FMurimConfigValidationResult MurimConfigValidator::ValidateDistrictsConfig(FMurimDistrictsConfig& InOutConfig)
{
	FMurimConfigValidationResult Result;
	RequireSchemaV1(InOutConfig.SchemaVersion, TEXT("DistrictsConfig.SchemaVersion"), Result);
	RequireFiniteRange(InOutConfig.DistrictHysteresisCm, 0.0, 1000.0, TEXT("DistrictsConfig.DistrictHysteresisCm"),
	                   Result);
	if (InOutConfig.Districts.Num() != static_cast<int32>(EMurimDistrictId::Count))
	{
		FailWithWarning(Result, TEXT("DistrictsConfig.Districts count != 6"));
	}
	bool SeenIds[static_cast<int32>(EMurimDistrictId::Count)] = {};
	for (int32 Idx = 0; Idx < InOutConfig.Districts.Num(); ++Idx)
	{
		const FMurimDistrictRect& R = InOutConfig.Districts[Idx];
		const int32 IdInt = static_cast<int32>(R.Id);
		if (IdInt < 0 || IdInt >= static_cast<int32>(EMurimDistrictId::Count) || SeenIds[IdInt])
		{
			FailWithWarning(Result, TEXT("DistrictsConfig.Districts duplicate or invalid district id"));
			break;
		}
		SeenIds[IdInt] = true;
		if (!IsValidDistrictRect(R))
		{
			FailWithWarning(Result, TEXT("DistrictsConfig.Districts invalid rect"));
			break;
		}
	}

	if (!Result.bValid)
	{
		InOutConfig = FMurimDistrictsConfig::MakeCompiledDefaults();
	}
	return Result;
}

FMurimConfigValidationResult MurimConfigValidator::ValidateDoorConfig(FMurimDoorConfig& InOutConfig)
{
	FMurimConfigValidationResult Result;
	RequireSchemaV1(InOutConfig.SchemaVersion, TEXT("DoorConfig.SchemaVersion"), Result);
	for (int32 Idx = 0; Idx < 4; ++Idx)
	{
		const FMurimDoorVariantConfig& V = InOutConfig.Variants[Idx];
		RequireFiniteRange(V.DurationSec, 0.05, 10.0, TEXT("DoorConfig.DurationSec"), Result);
		RequireFiniteRange(V.OpenAngleDeg, 0.0, 180.0, TEXT("DoorConfig.OpenAngleDeg"), Result);
		RequireFiniteRange(V.SlideDistanceCm, 0.0, 500.0, TEXT("DoorConfig.SlideDistanceCm"), Result);
		RequireFiniteRange(V.ClearWidthCm, 160.0, 1000.0, TEXT("DoorConfig.ClearWidthCm"), Result);
		RequireFiniteRange(V.ClearHeightCm, 245.0, 1000.0, TEXT("DoorConfig.ClearHeightCm"), Result);
	}

	if (!Result.bValid)
	{
		InOutConfig = FMurimDoorConfig{};
	}
	return Result;
}
