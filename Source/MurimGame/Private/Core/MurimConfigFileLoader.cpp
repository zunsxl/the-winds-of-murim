#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "HAL/FileManager.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "MurimConfigValidator.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

DEFINE_LOG_CATEGORY(LogMurimGame);

namespace
{
bool ReadJsonInt32(const FJsonObject& Obj, const TCHAR* Key, int32& OutValue)
{
	double Raw = 0.0;
	if (!Obj.TryGetNumberField(Key, Raw) || !FMath::IsFinite(Raw))
	{
		return false;
	}
	const double Rounded = FMath::RoundToDouble(Raw);
	if (FMath::Abs(Raw - Rounded) > 1e-6 || Rounded < -2147483648.0 || Rounded > 2147483647.0)
	{
		return false;
	}
	OutValue = static_cast<int32>(Rounded);
	return true;
}

bool ReadJsonUInt64(const FJsonObject& Obj, const TCHAR* Key, uint64& OutValue)
{
	double Raw = 0.0;
	if (!Obj.TryGetNumberField(Key, Raw) || !FMath::IsFinite(Raw) || Raw < 0.0 || Raw > 9007199254740991.0)
	{
		return false;
	}
	const double Rounded = FMath::RoundToDouble(Raw);
	if (FMath::Abs(Raw - Rounded) > 1e-6)
	{
		return false;
	}
	OutValue = static_cast<uint64>(Rounded);
	return true;
}

bool ReadJsonDouble(const FJsonObject& Obj, const TCHAR* Key, double& OutValue)
{
	double Raw = 0.0;
	if (!Obj.TryGetNumberField(Key, Raw) || !FMath::IsFinite(Raw))
	{
		return false;
	}
	OutValue = Raw;
	return true;
}

bool ReadOptionalJsonDouble(const FJsonObject& Obj, const TCHAR* Key, double& InOutValue)
{
	if (!Obj.HasField(Key))
	{
		return true;
	}
	return ReadJsonDouble(Obj, Key, InOutValue);
}

bool ReadJsonColor(const FJsonObject& Obj, const TCHAR* Key, FMurimLinearColor& OutColor)
{
	const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
	if (!Obj.TryGetArrayField(Key, Arr) || Arr == nullptr || Arr->Num() != 3)
	{
		return false;
	}
	double Channels[3] = {0.0, 0.0, 0.0};
	for (int32 Idx = 0; Idx < 3; ++Idx)
	{
		if (!(*Arr)[Idx].IsValid() || !(*Arr)[Idx]->TryGetNumber(Channels[Idx]) || !FMath::IsFinite(Channels[Idx]))
		{
			return false;
		}
	}
	OutColor = FMurimLinearColor{static_cast<float>(Channels[0]), static_cast<float>(Channels[1]),
	                             static_cast<float>(Channels[2]), 1.0f};
	return true;
}

bool ReadJsonMarkovRow(const TSharedPtr<FJsonValue>& RowVal, double (&OutRow)[4])
{
	const TArray<TSharedPtr<FJsonValue>>* Cols = nullptr;
	if (!RowVal.IsValid() || !RowVal->TryGetArray(Cols) || !Cols || Cols->Num() != 4)
	{
		return false;
	}
	for (int32 T = 0; T < 4; ++T)
	{
		double Prob = 0.0;
		if (!(*Cols)[T].IsValid() || !(*Cols)[T]->TryGetNumber(Prob) || !FMath::IsFinite(Prob))
		{
			return false;
		}
		OutRow[T] = Prob;
	}
	return true;
}

bool ReadJsonMarkov(const FJsonObject& Obj, FMurimWeatherConfig& OutCfg)
{
	const TArray<TSharedPtr<FJsonValue>>* Seasons = nullptr;
	if (!Obj.TryGetArrayField(TEXT("markovTransitions"), Seasons) || !Seasons || Seasons->Num() != 4)
	{
		return false;
	}
	for (int32 S = 0; S < 4; ++S)
	{
		const TArray<TSharedPtr<FJsonValue>>* Rows = nullptr;
		if (!(*Seasons)[S].IsValid() || !(*Seasons)[S]->TryGetArray(Rows) || !Rows || Rows->Num() != 4)
		{
			return false;
		}
		for (int32 F = 0; F < 4; ++F)
		{
			if (!ReadJsonMarkovRow((*Rows)[F], OutCfg.MarkovTransitions[S][F]))
			{
				return false;
			}
		}
	}
	return true;
}

void LogConfigFallback(const FString& DisplayName, const FString& Reason)
{
	UE_LOG(LogMurimGame, Warning, TEXT("Config '%s' failed validation (%s); falling back to compiled defaults."),
	       *DisplayName, *Reason);
}

bool LoadAndCheckSchema(const FString& DefaultFilename, const FString& OverrideFullPath,
                        TSharedPtr<FJsonObject>& OutObj, FString& OutDisplayName)
{
	OutDisplayName = DefaultFilename;
	const FString TargetPath =
	    OverrideFullPath.IsEmpty() ? UMurimConfigFileLoader::ResolveDataFilePath(DefaultFilename) : OverrideFullPath;
	FString Warning;
	if (!UMurimConfigFileLoader::LoadBoundedJsonFromDisk(TargetPath, OutDisplayName, OutObj, Warning))
	{
		LogConfigFallback(OutDisplayName, Warning);
		return false;
	}
	int32 SchemaVersion = 0;
	if (!ReadJsonInt32(*OutObj, TEXT("schemaVersion"), SchemaVersion) || SchemaVersion != 1)
	{
		LogConfigFallback(OutDisplayName, TEXT("invalid or missing schemaVersion"));
		return false;
	}
	return true;
}

bool PopulateCameraZoomPitch(const FJsonObject& Obj, FMurimCameraConfig& C)
{
	bool bOk = ReadJsonInt32(Obj, TEXT("schemaVersion"), C.SchemaVersion);
	bOk &= ReadJsonDouble(Obj, TEXT("minZoomCm"), C.MinZoomCm);
	bOk &= ReadJsonDouble(Obj, TEXT("maxZoomCm"), C.MaxZoomCm);
	bOk &= ReadJsonDouble(Obj, TEXT("homeZoomCm"), C.HomeZoomCm);
	bOk &= ReadJsonDouble(Obj, TEXT("wheelZoomFactor"), C.WheelZoomFactor);
	bOk &= ReadJsonDouble(Obj, TEXT("wheelZoomBaseStepCm"), C.WheelZoomBaseStepCm);
	bOk &= ReadJsonDouble(Obj, TEXT("zoomSettleTauSec"), C.ZoomSettleTauSec);
	bOk &= ReadJsonDouble(Obj, TEXT("basePitchShallowDeg"), C.BasePitchShallowDeg);
	bOk &= ReadJsonDouble(Obj, TEXT("basePitchSteepDeg"), C.BasePitchSteepDeg);
	bOk &= ReadJsonDouble(Obj, TEXT("hardPitchMinDeg"), C.HardPitchMinDeg);
	bOk &= ReadJsonDouble(Obj, TEXT("hardPitchMaxDeg"), C.HardPitchMaxDeg);
	bOk &= ReadJsonDouble(Obj, TEXT("manualPitchRateDegPerSec"), C.ManualPitchRateDegPerSec);
	bOk &= ReadJsonDouble(Obj, TEXT("mmbPitchDegPerPx"), C.MmbPitchDegPerPx);
	bOk &= ReadJsonDouble(Obj, TEXT("wheelPitchDecayPerNotch"), C.WheelPitchDecayPerNotch);
	return bOk;
}

bool PopulateCameraPanAndOrbit(const FJsonObject& Obj, FMurimCameraConfig& C)
{
	bool bOk = ReadJsonDouble(Obj, TEXT("panBaseSpeedCmPerSec"), C.PanBaseSpeedCmPerSec);
	bOk &= ReadJsonDouble(Obj, TEXT("panZoomSpeedRangeCmPerSec"), C.PanZoomSpeedRangeCmPerSec);
	bOk &= ReadJsonDouble(Obj, TEXT("shiftBoostMultiplier"), C.ShiftBoostMultiplier);
	bOk &= ReadJsonDouble(Obj, TEXT("edgePanTriggerBandPx"), C.EdgePanTriggerBandPx);
	bOk &= ReadJsonDouble(Obj, TEXT("rmbDragMaxStepCmPerFrame"), C.RmbDragMaxStepCmPerFrame);
	bOk &= ReadJsonDouble(Obj, TEXT("yawKeyRateDegPerSec"), C.YawKeyRateDegPerSec);
	bOk &= ReadJsonDouble(Obj, TEXT("mmbYawDegPerPx"), C.MmbYawDegPerPx);
	bOk &= ReadJsonDouble(Obj, TEXT("terrainFollowTauSec"), C.TerrainFollowTauSec);
	bOk &= ReadJsonDouble(Obj, TEXT("eyeSafetyProbeOffsetCm"), C.EyeSafetyProbeOffsetCm);
	bOk &= ReadJsonDouble(Obj, TEXT("minEyeClearanceCm"), C.MinEyeClearanceCm);
	bOk &= ReadJsonDouble(Obj, TEXT("homeFocusXCm"), C.HomeFocusXCm);
	bOk &= ReadJsonDouble(Obj, TEXT("homeFocusYCm"), C.HomeFocusYCm);
	bOk &= ReadJsonDouble(Obj, TEXT("homeYawDeg"), C.HomeYawDeg);
	bOk &= ReadJsonDouble(Obj, TEXT("homeTransitionDurationSec"), C.HomeTransitionDurationSec);
	bOk &= ReadJsonDouble(Obj, TEXT("northResetDurationSec"), C.NorthResetDurationSec);
	bOk &= ReadJsonDouble(Obj, TEXT("defaultSensitivity"), C.DefaultSensitivity);
	bOk &= ReadJsonDouble(Obj, TEXT("minSensitivity"), C.MinSensitivity);
	bOk &= ReadJsonDouble(Obj, TEXT("maxSensitivity"), C.MaxSensitivity);
	bOk &= ReadJsonDouble(Obj, TEXT("maxFrameDtSec"), C.MaxFrameDtSec);
	bOk &= ReadJsonDouble(Obj, TEXT("titleOrbitCenterXCm"), C.TitleOrbitCenterXCm);
	bOk &= ReadJsonDouble(Obj, TEXT("titleOrbitCenterYCm"), C.TitleOrbitCenterYCm);
	bOk &= ReadJsonDouble(Obj, TEXT("titleOrbitRadiusXCm"), C.TitleOrbitRadiusXCm);
	bOk &= ReadJsonDouble(Obj, TEXT("titleOrbitRadiusYCm"), C.TitleOrbitRadiusYCm);
	bOk &= ReadJsonDouble(Obj, TEXT("titleOrbitInitialAngleDeg"), C.TitleOrbitInitialAngleDeg);
	bOk &= ReadJsonDouble(Obj, TEXT("titleOrbitAngularVelDegPerSec"), C.TitleOrbitAngularVelDegPerSec);
	bOk &= ReadJsonDouble(Obj, TEXT("titleOrbitArmLengthCm"), C.TitleOrbitArmLengthCm);
	bOk &= ReadJsonDouble(Obj, TEXT("titleOrbitPitchDeg"), C.TitleOrbitPitchDeg);
	return bOk;
}

bool PopulateCameraV014SmoothingAndControls(const FJsonObject& Obj, FMurimCameraConfig& C)
{
	bool bOk = ReadOptionalJsonDouble(Obj, TEXT("panAccelTauSec"), C.PanAccelTauSec);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("panDecelTauSec"), C.PanDecelTauSec);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("rotateSmoothTauSec"), C.RotateSmoothTauSec);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("dragMomentumTauSec"), C.DragMomentumTauSec);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("dragReleaseGlideScale"), C.DragReleaseGlideScale);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("eyeLiftRiseTauSec"), C.EyeLiftRiseTauSec);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("eyeLiftFallTauSec"), C.EyeLiftFallTauSec);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("keyboardZoomNotchesPerSec"), C.KeyboardZoomNotchesPerSec);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("altRmbZoomNotchesPerPx"), C.AltRmbZoomNotchesPerPx);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("ctrlWheelPitchDegPerNotch"), C.CtrlWheelPitchDegPerNotch);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("zoomToCursorStrength"), C.ZoomToCursorStrength);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("yawSnapStepDeg"), C.YawSnapStepDeg);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("yawSnapDurationSec"), C.YawSnapDurationSec);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("focusGlideDurationSec"), C.FocusGlideDurationSec);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("bookmarkTransitionDurationSec"), C.BookmarkTransitionDurationSec);
	return bOk;
}

bool PopulateWeatherRates(const FJsonObject& Obj, FMurimWeatherConfig& W)
{
	bool bOk = ReadJsonInt32(Obj, TEXT("schemaVersion"), W.SchemaVersion);
	bOk &= ReadJsonUInt64(Obj, TEXT("defaultWorldSeed"), W.DefaultWorldSeed);
	bOk &= ReadJsonInt32(Obj, TEXT("initialClearTicks"), W.InitialClearTicks);
	bOk &= ReadJsonInt32(Obj, TEXT("minHoldTicks"), W.MinHoldTicks);
	bOk &= ReadJsonInt32(Obj, TEXT("maxHoldTicks"), W.MaxHoldTicks);
	bOk &= ReadJsonInt32(Obj, TEXT("weatherBlendTicks"), W.WeatherBlendTicks);
	bOk &= ReadJsonMarkov(Obj, W);
	bOk &= ReadJsonDouble(Obj, TEXT("cloudTargetClear"), W.CloudTargetClear);
	bOk &= ReadJsonDouble(Obj, TEXT("cloudTargetOvercast"), W.CloudTargetOvercast);
	bOk &= ReadJsonDouble(Obj, TEXT("cloudSlewPerTick"), W.CloudSlewPerTick);
	bOk &= ReadJsonDouble(Obj, TEXT("wetnessGainRainPerTick"), W.WetnessGainRainPerTick);
	bOk &= ReadJsonDouble(Obj, TEXT("wetnessLossClearPerTick"), W.WetnessLossClearPerTick);
	bOk &= ReadJsonDouble(Obj, TEXT("wetnessLossMistPerTick"), W.WetnessLossMistPerTick);
	bOk &= ReadJsonDouble(Obj, TEXT("wetnessLossWinterPerTick"), W.WetnessLossWinterPerTick);
	bOk &= ReadJsonDouble(Obj, TEXT("snowGainPerTick"), W.SnowGainPerTick);
	bOk &= ReadJsonDouble(Obj, TEXT("snowWinterAmbientFloorMax"), W.SnowWinterAmbientFloorMax);
	bOk &= ReadJsonDouble(Obj, TEXT("snowWinterAmbientRampDays"), W.SnowWinterAmbientRampDays);
	bOk &= ReadJsonDouble(Obj, TEXT("snowMeltPerTick"), W.SnowMeltPerTick);
	bOk &= ReadJsonDouble(Obj, TEXT("frostWinterRampDays"), W.FrostWinterRampDays);
	bOk &= ReadJsonDouble(Obj, TEXT("frostSpringMeltDays"), W.FrostSpringMeltDays);
	return bOk;
}

bool PopulateWeatherMistWindSeasons(const FJsonObject& Obj, FMurimWeatherConfig& W)
{
	bool bOk = ReadJsonDouble(Obj, TEXT("mistTargetClear"), W.MistTargetClear);
	bOk &= ReadJsonDouble(Obj, TEXT("mistTargetOvercast"), W.MistTargetOvercast);
	bOk &= ReadJsonDouble(Obj, TEXT("mistTargetRain"), W.MistTargetRain);
	bOk &= ReadJsonDouble(Obj, TEXT("mistTargetSnow"), W.MistTargetSnow);
	bOk &= ReadJsonDouble(Obj, TEXT("mistSlewPerTick"), W.MistSlewPerTick);
	bOk &= ReadJsonDouble(Obj, TEXT("windTargetClear"), W.WindTargetClear);
	bOk &= ReadJsonDouble(Obj, TEXT("windTargetOvercast"), W.WindTargetOvercast);
	bOk &= ReadJsonDouble(Obj, TEXT("windTargetRain"), W.WindTargetRain);
	bOk &= ReadJsonDouble(Obj, TEXT("windTargetSnow"), W.WindTargetSnow);
	bOk &= ReadJsonDouble(Obj, TEXT("windSlewPerTick"), W.WindSlewPerTick);
	bOk &= ReadJsonDouble(Obj, TEXT("windTimeBaseScale"), W.WindTimeBaseScale);
	bOk &= ReadJsonDouble(Obj, TEXT("windTimeStrengthScale"), W.WindTimeStrengthScale);
	bOk &= ReadJsonDouble(Obj, TEXT("windPrevailingX"), W.WindPrevailingX);
	bOk &= ReadJsonDouble(Obj, TEXT("windPrevailingY"), W.WindPrevailingY);
	bOk &= ReadJsonDouble(Obj, TEXT("windOscillationDeg"), W.WindOscillationDeg);
	bOk &= ReadJsonInt32(Obj, TEXT("windCycleTicks"), W.WindCycleTicks);
	bOk &= ReadJsonDouble(Obj, TEXT("barenessAutumnStartDay"), W.BarenessAutumnStartDay);
	bOk &= ReadJsonDouble(Obj, TEXT("barenessWinterEndDay"), W.BarenessWinterEndDay);
	bOk &= ReadJsonDouble(Obj, TEXT("barenessSpringRecoverDays"), W.BarenessSpringRecoverDays);
	bOk &= ReadJsonDouble(Obj, TEXT("blossomSpringRampStartDay"), W.BlossomSpringRampStartDay);
	bOk &= ReadJsonDouble(Obj, TEXT("blossomSpringFullStartDay"), W.BlossomSpringFullStartDay);
	bOk &= ReadJsonDouble(Obj, TEXT("blossomSpringFadeStartDay"), W.BlossomSpringFadeStartDay);
	bOk &= ReadJsonDouble(Obj, TEXT("blossomSpringFadeEndDay"), W.BlossomSpringFadeEndDay);
	bOk &= ReadJsonDouble(Obj, TEXT("autumnLeafMaxWetness"), W.AutumnLeafMaxWetness);
	bOk &= ReadJsonColor(Obj, TEXT("seasonalTintSpring"), W.SeasonalTintSpring);
	bOk &= ReadJsonColor(Obj, TEXT("seasonalTintSummer"), W.SeasonalTintSummer);
	bOk &= ReadJsonColor(Obj, TEXT("seasonalTintAutumn"), W.SeasonalTintAutumn);
	bOk &= ReadJsonColor(Obj, TEXT("seasonalTintWinter"), W.SeasonalTintWinter);
	return bOk;
}

bool PopulateWeatherV011Curves(const FJsonObject& Obj, FMurimWeatherConfig& W)
{
	bool bOk = ReadOptionalJsonDouble(Obj, TEXT("puddleGainRainPerTick"), W.PuddleGainRainPerTick);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("puddleLossClearPerTick"), W.PuddleLossClearPerTick);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("puddleLossMistPerTick"), W.PuddleLossMistPerTick);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("puddleLossWinterPerTick"), W.PuddleLossWinterPerTick);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("puddleMinWetness"), W.PuddleMinWetness);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("morningMistSlewPerTick"), W.MorningMistSlewPerTick);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("sunbeamSlewPerTick"), W.SunbeamSlewPerTick);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("ambientSlewPerTick"), W.AmbientSlewPerTick);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("windGustBaseScale"), W.WindGustBaseScale);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("windGustWaveScale"), W.WindGustWaveScale);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("solarLateralTiltBase"), W.SolarLateralTiltBase);
	bOk &= ReadOptionalJsonDouble(Obj, TEXT("solarLateralTiltSeasonDelta"), W.SolarLateralTiltSeasonDelta);
	return bOk;
}

bool PopulateValleyBounds(const FJsonObject& Obj, FMurimValleyBoundsConfig& B)
{
	bool bOk = ReadJsonInt32(Obj, TEXT("schemaVersion"), B.SchemaVersion);
	bOk &= ReadJsonInt32(Obj, TEXT("landscapeResolution"), B.LandscapeResolution);
	bOk &= ReadJsonDouble(Obj, TEXT("vertexSpacingCm"), B.VertexSpacingCm);
	bOk &= ReadJsonDouble(Obj, TEXT("landscapeHalfExtentCm"), B.LandscapeHalfExtentCm);
	bOk &= ReadJsonDouble(Obj, TEXT("landscapeZScale"), B.LandscapeZScale);
	bOk &= ReadJsonDouble(Obj, TEXT("playableMinXCm"), B.PlayableMinXCm);
	bOk &= ReadJsonDouble(Obj, TEXT("playableMaxXCm"), B.PlayableMaxXCm);
	bOk &= ReadJsonDouble(Obj, TEXT("playableMinYCm"), B.PlayableMinYCm);
	bOk &= ReadJsonDouble(Obj, TEXT("playableMaxYCm"), B.PlayableMaxYCm);
	bOk &= ReadJsonDouble(Obj, TEXT("softClampMarginCm"), B.SoftClampMarginCm);
	bOk &= ReadJsonDouble(Obj, TEXT("horizonInnerRadiusCm"), B.HorizonInnerRadiusCm);
	bOk &= ReadJsonDouble(Obj, TEXT("horizonOuterRadiusCm"), B.HorizonOuterRadiusCm);
	return bOk;
}

bool PopulateClockConfig(const FJsonObject& Obj, FMurimClockConfig& C)
{
	bool bOk = ReadJsonInt32(Obj, TEXT("schemaVersion"), C.SchemaVersion);
	bOk &= ReadJsonDouble(Obj, TEXT("baseTickSeconds"), C.BaseTickSeconds);
	bOk &= ReadJsonDouble(Obj, TEXT("maxDeltaSeconds"), C.MaxDeltaSeconds);
	bOk &= ReadJsonInt32(Obj, TEXT("ticksPerGameHour"), C.TicksPerGameHour);
	bOk &= ReadJsonInt32(Obj, TEXT("ticksPerGameDay"), C.TicksPerGameDay);
	bOk &= ReadJsonInt32(Obj, TEXT("daysPerSeason"), C.DaysPerSeason);
	bOk &= ReadJsonInt32(Obj, TEXT("seasonsPerYear"), C.SeasonsPerYear);
	bOk &= ReadJsonInt32(Obj, TEXT("normalMultiplier"), C.NormalMultiplier);
	bOk &= ReadJsonInt32(Obj, TEXT("fastMultiplier"), C.FastMultiplier);
	bOk &= ReadJsonInt32(Obj, TEXT("fastestMultiplier"), C.FastestMultiplier);
	bOk &= ReadJsonInt32(Obj, TEXT("initialYear"), C.InitialYear);
	bOk &= ReadJsonInt32(Obj, TEXT("initialSeasonIndex"), C.InitialSeasonIndex);
	bOk &= ReadJsonInt32(Obj, TEXT("initialDayOfSeason"), C.InitialDayOfSeason);
	bOk &= ReadJsonInt32(Obj, TEXT("initialTickInDay"), C.InitialTickInDay);
	bOk &= ReadJsonInt32(Obj, TEXT("titleTickInDay"), C.TitleTickInDay);
	bOk &= ReadJsonInt32(Obj, TEXT("dawnStartTick"), C.DawnStartTick);
	bOk &= ReadJsonInt32(Obj, TEXT("dayStartTick"), C.DayStartTick);
	bOk &= ReadJsonInt32(Obj, TEXT("duskStartTick"), C.DuskStartTick);
	bOk &= ReadJsonInt32(Obj, TEXT("nightStartTick"), C.NightStartTick);
	return bOk;
}

template <typename TConfig, typename TPopulateFn, typename TValidateFn>
bool LoadValidatedConfig(const TCHAR* DefaultFilename, const FString& OverrideFullPath, TConfig& OutConfig,
                         TPopulateFn&& PopulateFn, TValidateFn&& ValidateFn)
{
	OutConfig = TConfig{};
	TSharedPtr<FJsonObject> Obj;
	FString DisplayName;
	if (!LoadAndCheckSchema(DefaultFilename, OverrideFullPath, Obj, DisplayName))
	{
		return false;
	}

	TConfig Parsed;
	const bool bOk = PopulateFn(*Obj, Parsed);
	const FMurimConfigValidationResult Validation = ValidateFn(Parsed);
	if (!bOk || !Validation.bValid)
	{
		LogConfigFallback(DisplayName, TEXT("failed field/range validation"));
		return false;
	}
	OutConfig = Parsed;
	return true;
}
} // namespace

FString UMurimConfigFileLoader::ResolveDataFilePath(const FString& RelativeFilename)
{
	return FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data"), RelativeFilename);
}

bool UMurimConfigFileLoader::LoadBoundedJsonFromDisk(const FString& FullPath, const FString& SafeDisplayName,
                                                     TSharedPtr<FJsonObject>& OutObject, FString& OutWarning)
{
	const int64 FileSize = IFileManager::Get().FileSize(*FullPath);
	if (FileSize < 0)
	{
		OutWarning = TEXT("file missing");
		return false;
	}
	if (FileSize == 0 || FileSize > MurimConfigLimits::MaxJsonFileBytes)
	{
		OutWarning = TEXT("file size exceeds 64 KiB cap or is empty");
		return false;
	}

	FString JsonText;
	if (!FFileHelper::LoadFileToString(JsonText, *FullPath))
	{
		OutWarning = TEXT("unable to read UTF-8 text");
		return false;
	}

	const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(JsonText);
	if (!FJsonSerializer::Deserialize(Reader, OutObject) || !OutObject.IsValid())
	{
		OutWarning = FString::Printf(TEXT("malformed JSON in %s"), *SafeDisplayName);
		return false;
	}
	return true;
}

bool UMurimConfigFileLoader::LoadValleyBoundsConfig(FMurimValleyBoundsConfig& OutConfig,
                                                    const FString& OverrideFullPath)
{
	return LoadValidatedConfig(MurimDataFiles::ValleyBounds, OverrideFullPath, OutConfig, PopulateValleyBounds,
	                           MurimConfigValidator::ValidateValleyBounds);
}

bool UMurimConfigFileLoader::LoadCameraConfig(FMurimCameraConfig& OutConfig, const FString& OverrideFullPath)
{
	return LoadValidatedConfig(
	    MurimDataFiles::CameraConfig, OverrideFullPath, OutConfig,
	    [](const FJsonObject& Obj, FMurimCameraConfig& Parsed)
	    {
		    return PopulateCameraZoomPitch(Obj, Parsed) && PopulateCameraPanAndOrbit(Obj, Parsed)
		        && PopulateCameraV014SmoothingAndControls(Obj, Parsed);
	    },
	    MurimConfigValidator::ValidateCameraConfig);
}

bool UMurimConfigFileLoader::LoadClockConfig(FMurimClockConfig& OutConfig, const FString& OverrideFullPath)
{
	return LoadValidatedConfig(MurimDataFiles::ClockConfig, OverrideFullPath, OutConfig, PopulateClockConfig,
	                           MurimConfigValidator::ValidateClockConfig);
}

bool UMurimConfigFileLoader::LoadWeatherConfig(FMurimWeatherConfig& OutConfig, const FString& OverrideFullPath)
{
	return LoadValidatedConfig(
	    MurimDataFiles::WeatherConfig, OverrideFullPath, OutConfig,
	    [](const FJsonObject& Obj, FMurimWeatherConfig& Parsed)
	    {
		    return PopulateWeatherRates(Obj, Parsed) && PopulateWeatherMistWindSeasons(Obj, Parsed) &&
		           PopulateWeatherV011Curves(Obj, Parsed);
	    },
	    MurimConfigValidator::ValidateWeatherConfig);
}
