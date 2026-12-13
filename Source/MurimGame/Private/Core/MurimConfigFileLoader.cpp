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

bool ReadOptionalJsonInt32(const FJsonObject& Obj, const TCHAR* Key, int32& InOutValue)
{
	if (!Obj.HasField(Key))
	{
		return true;
	}
	return ReadJsonInt32(Obj, Key, InOutValue);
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

bool ReadJsonVec2(const FJsonObject& Obj, const TCHAR* Key, double& OutX, double& OutY)
{
	const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
	if (!Obj.TryGetArrayField(Key, Arr) || Arr == nullptr || Arr->Num() != 2)
	{
		return false;
	}
	double V0 = 0.0;
	double V1 = 0.0;
	if (!(*Arr)[0].IsValid() || !(*Arr)[0]->TryGetNumber(V0) || !FMath::IsFinite(V0) ||
	    !(*Arr)[1].IsValid() || !(*Arr)[1]->TryGetNumber(V1) || !FMath::IsFinite(V1))
	{
		return false;
	}
	OutX = V0;
	OutY = V1;
	return true;
}

bool ReadJsonVec3(const FJsonObject& Obj, const TCHAR* Key, FMurimVec3& OutVec)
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
	OutVec = FMurimVec3{Channels[0], Channels[1], Channels[2]};
	return true;
}

bool ReadJsonColor(const FJsonObject& Obj, const TCHAR* Key, FMurimLinearColor& OutColor)
{
	FMurimVec3 Vec;
	if (!ReadJsonVec3(Obj, Key, Vec))
	{
		return false;
	}
	OutColor = FMurimLinearColor{static_cast<float>(Vec.X), static_cast<float>(Vec.Y),
	                             static_cast<float>(Vec.Z), 1.0f};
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

bool ParseDistrictIdString(const FString& IdStr, EMurimDistrictId& OutId)
{
	if (IdStr == TEXT("D1_TwinFordWharves"))
	{
		OutId = EMurimDistrictId::D1_TwinFordWharves;
		return true;
	}
	if (IdStr == TEXT("D2_CanalMarket"))
	{
		OutId = EMurimDistrictId::D2_CanalMarket;
		return true;
	}
	if (IdStr == TEXT("D3_GuildCustoms"))
	{
		OutId = EMurimDistrictId::D3_GuildCustoms;
		return true;
	}
	if (IdStr == TEXT("D4_LanternTeahouse"))
	{
		OutId = EMurimDistrictId::D4_LanternTeahouse;
		return true;
	}
	if (IdStr == TEXT("D5_TerracedResidential"))
	{
		OutId = EMurimDistrictId::D5_TerracedResidential;
		return true;
	}
	if (IdStr == TEXT("D6_HarborShrine"))
	{
		OutId = EMurimDistrictId::D6_HarborShrine;
		return true;
	}
	return false;
}

bool ParseDoorVariantString(const FString& VariantStr, EMurimDoorVariant& OutVariant)
{
	if (VariantStr == TEXT("SingleHinged"))
	{
		OutVariant = EMurimDoorVariant::SingleHinged;
		return true;
	}
	if (VariantStr == TEXT("DoubleHinged"))
	{
		OutVariant = EMurimDoorVariant::DoubleHinged;
		return true;
	}
	if (VariantStr == TEXT("SlidingLattice"))
	{
		OutVariant = EMurimDoorVariant::SlidingLattice;
		return true;
	}
	if (VariantStr == TEXT("CourtyardGate"))
	{
		OutVariant = EMurimDoorVariant::CourtyardGate;
		return true;
	}
	return false;
}

bool ParseDoorStateString(const FString& StateStr, EMurimDoorTargetState& OutState)
{
	if (StateStr == TEXT("Closed"))
	{
		OutState = EMurimDoorTargetState::Closed;
		return true;
	}
	if (StateStr == TEXT("Open"))
	{
		OutState = EMurimDoorTargetState::Open;
		return true;
	}
	return false;
}

bool PopulateShuangjinBounds(const FJsonObject& Obj, FMurimShuangjinBoundsConfig& B)
{
	bool bOk = ReadJsonInt32(Obj, TEXT("schemaVersion"), B.SchemaVersion);
	bOk &= ReadJsonInt32(Obj, TEXT("landscapeResolution"), B.LandscapeResolution);
	bOk &= ReadJsonDouble(Obj, TEXT("vertexSpacingCm"), B.VertexSpacingCm);
	bOk &= ReadJsonDouble(Obj, TEXT("landscapeHalfExtentCm"), B.LandscapeHalfExtentCm);
	bOk &= ReadJsonDouble(Obj, TEXT("landscapeZScale"), B.LandscapeZScale);
	bOk &= ReadJsonDouble(Obj, TEXT("waterSurfaceZCm"), B.WaterSurfaceZCm);
	bOk &= ReadJsonDouble(Obj, TEXT("playableMinXCm"), B.PlayableMinXCm);
	bOk &= ReadJsonDouble(Obj, TEXT("playableMaxXCm"), B.PlayableMaxXCm);
	bOk &= ReadJsonDouble(Obj, TEXT("playableMinYCm"), B.PlayableMinYCm);
	bOk &= ReadJsonDouble(Obj, TEXT("playableMaxYCm"), B.PlayableMaxYCm);
	bOk &= ReadJsonDouble(Obj, TEXT("softClampMarginCm"), B.SoftClampMarginCm);
	bOk &= ReadJsonDouble(Obj, TEXT("minWaterClearanceCm"), B.MinWaterClearanceCm);
	bOk &= ReadJsonDouble(Obj, TEXT("skyCeilingZCm"), B.SkyCeilingZCm);
	bOk &= ReadJsonDouble(Obj, TEXT("shelterBoundsMinXCm"), B.ShelterBoundsMinXCm);
	bOk &= ReadJsonDouble(Obj, TEXT("shelterBoundsMaxXCm"), B.ShelterBoundsMaxXCm);
	bOk &= ReadJsonDouble(Obj, TEXT("shelterBoundsMinYCm"), B.ShelterBoundsMinYCm);
	bOk &= ReadJsonDouble(Obj, TEXT("shelterBoundsMaxYCm"), B.ShelterBoundsMaxYCm);
	bOk &= ReadJsonDouble(Obj, TEXT("horizonInnerHalfExtentCm"), B.HorizonInnerHalfExtentCm);
	bOk &= ReadJsonDouble(Obj, TEXT("horizonOuterRadiusCm"), B.HorizonOuterRadiusCm);
	bOk &= ReadJsonVec3(Obj, TEXT("lanternWardCenterCm"), B.LanternWardCenterCm);
	return bOk;
}

bool PopulateGhostCameraConfig(const FJsonObject& Obj, FMurimGhostCameraConfig& C)
{
	bool bOk = ReadJsonInt32(Obj, TEXT("schemaVersion"), C.SchemaVersion);
	bOk &= ReadJsonDouble(Obj, TEXT("fovDeg"), C.FovDeg);
	bOk &= ReadJsonDouble(Obj, TEXT("collisionSphereRadiusCm"), C.CollisionSphereRadiusCm);
	bOk &= ReadJsonInt32(Obj, TEXT("maxSlideIterations"), C.MaxSlideIterations);
	bOk &= ReadJsonDouble(Obj, TEXT("minPitchDeg"), C.MinPitchDeg);
	bOk &= ReadJsonDouble(Obj, TEXT("maxPitchDeg"), C.MaxPitchDeg);
	bOk &= ReadJsonDouble(Obj, TEXT("mouseDegPerCount"), C.MouseDegPerCount);
	bOk &= ReadJsonDouble(Obj, TEXT("defaultSensitivity"), C.DefaultSensitivity);
	bOk &= ReadJsonDouble(Obj, TEXT("minSensitivity"), C.MinSensitivity);
	bOk &= ReadJsonDouble(Obj, TEXT("maxSensitivity"), C.MaxSensitivity);
	bOk &= ReadJsonDouble(Obj, TEXT("defaultBaseFlightSpeedCmPerSec"), C.DefaultBaseFlightSpeedCmPerSec);
	bOk &= ReadJsonDouble(Obj, TEXT("minUserBaseSpeedCmPerSec"), C.MinUserBaseSpeedCmPerSec);
	bOk &= ReadJsonDouble(Obj, TEXT("maxUserBaseSpeedCmPerSec"), C.MaxUserBaseSpeedCmPerSec);
	bOk &= ReadJsonDouble(Obj, TEXT("minSessionSpeedCmPerSec"), C.MinSessionSpeedCmPerSec);
	bOk &= ReadJsonDouble(Obj, TEXT("maxSessionSpeedCmPerSec"), C.MaxSessionSpeedCmPerSec);
	bOk &= ReadJsonDouble(Obj, TEXT("wheelStepFactor"), C.WheelStepFactor);
	bOk &= ReadJsonDouble(Obj, TEXT("shiftMultiplier"), C.ShiftMultiplier);
	bOk &= ReadJsonDouble(Obj, TEXT("altMultiplier"), C.AltMultiplier);
	bOk &= ReadJsonDouble(Obj, TEXT("accelTauSec"), C.AccelTauSec);
	bOk &= ReadJsonDouble(Obj, TEXT("decelTauSec"), C.DecelTauSec);
	bOk &= ReadJsonDouble(Obj, TEXT("maxFrameDtSec"), C.MaxFrameDtSec);
	bOk &= ReadJsonDouble(Obj, TEXT("doorInteractReachCm"), C.DoorInteractReachCm);
	bOk &= ReadJsonDouble(Obj, TEXT("doorNudgeMarginCm"), C.DoorNudgeMarginCm);
	bOk &= ReadJsonVec3(Obj, TEXT("homePosCm"), C.HomePosCm);
	bOk &= ReadJsonDouble(Obj, TEXT("homeYawDeg"), C.HomeYawDeg);
	bOk &= ReadJsonDouble(Obj, TEXT("homePitchDeg"), C.HomePitchDeg);
	bOk &= ReadJsonDouble(Obj, TEXT("homeTransitionDurationSec"), C.HomeTransitionDurationSec);
	bOk &= ReadJsonVec3(Obj, TEXT("titleDriftStartPosCm"), C.TitleDriftStartPosCm);
	bOk &= ReadJsonVec3(Obj, TEXT("titleDriftEndPosCm"), C.TitleDriftEndPosCm);
	bOk &= ReadJsonVec3(Obj, TEXT("titleDriftLookTargetCm"), C.TitleDriftLookTargetCm);
	bOk &= ReadJsonDouble(Obj, TEXT("titleDriftPeriodSec"), C.TitleDriftPeriodSec);
	return bOk;
}

bool PopulateDistrictsConfig(const FJsonObject& Obj, FMurimDistrictsConfig& D)
{
	bool bOk = ReadJsonInt32(Obj, TEXT("schemaVersion"), D.SchemaVersion);
	bOk &= ReadJsonDouble(Obj, TEXT("districtHysteresisCm"), D.DistrictHysteresisCm);
	const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
	if (!Obj.TryGetArrayField(TEXT("districts"), Arr) || Arr == nullptr || Arr->Num() != 6)
	{
		return false;
	}
	D.Districts.SetNum(6);
	for (int32 Idx = 0; Idx < 6; ++Idx)
	{
		const TSharedPtr<FJsonObject>* EntryPtr = nullptr;
		if (!(*Arr)[Idx].IsValid() || !(*Arr)[Idx]->TryGetObject(EntryPtr) || EntryPtr == nullptr)
		{
			return false;
		}
		const FJsonObject& Entry = *(*EntryPtr);
		FString IdStr;
		FMurimDistrictRect Rect;
		if (!Entry.TryGetStringField(TEXT("id"), IdStr) || !ParseDistrictIdString(IdStr, Rect.Id) ||
		    !Entry.TryGetStringField(TEXT("displayName"), Rect.DisplayName) || Rect.DisplayName.IsEmpty())
		{
			return false;
		}
		bOk &= ReadJsonDouble(Entry, TEXT("minXCm"), Rect.MinXCm);
		bOk &= ReadJsonDouble(Entry, TEXT("maxXCm"), Rect.MaxXCm);
		bOk &= ReadJsonDouble(Entry, TEXT("minYCm"), Rect.MinYCm);
		bOk &= ReadJsonDouble(Entry, TEXT("maxYCm"), Rect.MaxYCm);
		bOk &= ReadJsonVec2(Entry, TEXT("centroidCm"), Rect.CentroidXCm, Rect.CentroidYCm);
		D.Districts[Idx] = Rect;
	}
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

bool PopulateWeatherRates(const FJsonObject& Obj, FMurimWeatherConfig& W)
{
	bool bOk = ReadJsonInt32(Obj, TEXT("schemaVersion"), W.SchemaVersion);
	bOk &= ReadJsonUInt64(Obj, TEXT("defaultWorldSeed"), W.DefaultWorldSeed);
	bOk &= ReadJsonInt32(Obj, TEXT("initialClearTicks"), W.InitialClearTicks);
	bOk &= ReadJsonInt32(Obj, TEXT("minHoldTicks"), W.MinHoldTicks);
	bOk &= ReadJsonInt32(Obj, TEXT("maxHoldTicks"), W.MaxHoldTicks);
	bOk &= ReadJsonInt32(Obj, TEXT("weatherBlendTicks"), W.WeatherBlendTicks);
	bOk &= ReadOptionalJsonInt32(Obj, TEXT("passTimeQuantumTicks"), W.PassTimeQuantumTicks);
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

bool PopulateWeatherOptionalCurves(const FJsonObject& Obj, FMurimWeatherConfig& W)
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

namespace
{
bool ParseShelterBoxBounds(const FJsonObject& Box, const FString& DisplayName,
                           FMurimBuildingShelterSpec& OutSpec)
{
	double BoxMinX = 0.0;
	double BoxMinY = 0.0;
	double BoxMaxX = 0.0;
	double BoxMaxY = 0.0;
	double FloorZ = 0.0;
	double RoofZ = 0.0;
	const bool bParsedAll =
	    ReadJsonDouble(Box, TEXT("minXCm"), BoxMinX) && ReadJsonDouble(Box, TEXT("minYCm"), BoxMinY) &&
	    ReadJsonDouble(Box, TEXT("maxXCm"), BoxMaxX) && ReadJsonDouble(Box, TEXT("maxYCm"), BoxMaxY) &&
	    ReadJsonDouble(Box, TEXT("floorZCm"), FloorZ) && ReadJsonDouble(Box, TEXT("roofZCm"), RoofZ);
	if (!bParsedAll || BoxMaxX <= BoxMinX || BoxMaxY <= BoxMinY || RoofZ <= FloorZ)
	{
		LogConfigFallback(DisplayName, TEXT("invalid shelterBox bounds"));
		return false;
	}

	OutSpec.MinXCm = static_cast<float>(BoxMinX);
	OutSpec.MinYCm = static_cast<float>(BoxMinY);
	OutSpec.MaxXCm = static_cast<float>(BoxMaxX);
	OutSpec.MaxYCm = static_cast<float>(BoxMaxY);
	OutSpec.FloorZCm = static_cast<float>(FloorZ);
	OutSpec.RoofZCm = static_cast<float>(RoofZ);
	return true;
}

bool ParseBuildingShelterItem(const TSharedPtr<FJsonValue>& Val, const FString& DisplayName,
                              FMurimBuildingShelterSpec& OutSpec)
{
	const TSharedPtr<FJsonObject>* BldPtr = nullptr;
	if (!Val.IsValid() || !Val->TryGetObject(BldPtr) || BldPtr == nullptr)
	{
		LogConfigFallback(DisplayName, TEXT("invalid building entry"));
		return false;
	}
	const FJsonObject& Bld = *(*BldPtr);
	FString DistrictStr;
	const TSharedPtr<FJsonObject>* BoxPtr = nullptr;
	if (!Bld.TryGetStringField(TEXT("id"), OutSpec.Id) || OutSpec.Id.IsEmpty() ||
	    !Bld.TryGetStringField(TEXT("districtId"), DistrictStr) ||
	    !ParseDistrictIdString(DistrictStr, OutSpec.District) ||
	    !Bld.TryGetObjectField(TEXT("shelterBox"), BoxPtr) || BoxPtr == nullptr)
	{
		LogConfigFallback(DisplayName, TEXT("building missing id/districtId/shelterBox"));
		return false;
	}
	return ParseShelterBoxBounds(*(*BoxPtr), DisplayName, OutSpec);
}

bool ParseDoorInstanceItem(const TSharedPtr<FJsonValue>& Val, const FString& DisplayName,
                           const FMurimDoorConfig& Defaults, FMurimDoorInstanceSpec& OutSpec)
{
	const TSharedPtr<FJsonObject>* DoorPtr = nullptr;
	if (!Val.IsValid() || !Val->TryGetObject(DoorPtr) || DoorPtr == nullptr)
	{
		LogConfigFallback(DisplayName, TEXT("invalid door entry"));
		return false;
	}
	const FJsonObject& DoorObj = *(*DoorPtr);
	FString VariantStr;
	FString StateStr;
	FMurimVec3 LocCm;
	double YawDeg = 0.0;
	if (!DoorObj.TryGetStringField(TEXT("doorId"), OutSpec.DoorId) || OutSpec.DoorId.IsEmpty() ||
	    !DoorObj.TryGetStringField(TEXT("buildingId"), OutSpec.BuildingId) ||
	    !DoorObj.TryGetStringField(TEXT("variant"), VariantStr) ||
	    !ParseDoorVariantString(VariantStr, OutSpec.Variant) ||
	    !DoorObj.TryGetStringField(TEXT("initialState"), StateStr) ||
	    !ParseDoorStateString(StateStr, OutSpec.InitialState) ||
	    !ReadJsonVec3(DoorObj, TEXT("locationCm"), LocCm) ||
	    !ReadJsonDouble(DoorObj, TEXT("yawDeg"), YawDeg))
	{
		LogConfigFallback(DisplayName, TEXT("door entry failed field validation"));
		return false;
	}

	OutSpec.LocationCm = FVector(LocCm.X, LocCm.Y, LocCm.Z);
	OutSpec.YawDeg = static_cast<float>(YawDeg);
	OutSpec.ClearOpeningCm = Defaults.Variants[static_cast<int32>(OutSpec.Variant)].ClearWidthCm;
	ReadOptionalJsonDouble(DoorObj, TEXT("clearOpeningCm"), OutSpec.ClearOpeningCm);
	ReadOptionalJsonInt32(DoorObj, TEXT("hingeSign"), OutSpec.HingeSign);
	OutSpec.HingeSign = (OutSpec.HingeSign < 0) ? -1 : 1;
	return true;
}
} // namespace

bool UMurimConfigFileLoader::LoadShuangjinBoundsConfig(FMurimShuangjinBoundsConfig& OutConfig,
                                                       const FString& OverrideFullPath)
{
	return LoadValidatedConfig(MurimDataFiles::ShuangjinBounds, OverrideFullPath, OutConfig,
	                           PopulateShuangjinBounds, MurimConfigValidator::ValidateShuangjinBounds);
}

bool UMurimConfigFileLoader::LoadGhostCameraConfig(FMurimGhostCameraConfig& OutConfig,
                                                   const FString& OverrideFullPath)
{
	return LoadValidatedConfig(MurimDataFiles::GhostCameraConfig, OverrideFullPath, OutConfig,
	                           PopulateGhostCameraConfig, MurimConfigValidator::ValidateGhostCameraConfig);
}

bool UMurimConfigFileLoader::LoadShuangjinDistrictsConfig(FMurimDistrictsConfig& OutConfig,
                                                          const FString& OverrideFullPath)
{
	FMurimDistrictsConfig Fallback = FMurimDistrictsConfig::MakeCompiledDefaults();
	TSharedPtr<FJsonObject> Obj;
	FString DisplayName;
	if (!LoadAndCheckSchema(MurimDataFiles::ShuangjinDistricts, OverrideFullPath, Obj, DisplayName))
	{
		OutConfig = MoveTemp(Fallback);
		return false;
	}

	FMurimDistrictsConfig Parsed;
	const bool bOk = PopulateDistrictsConfig(*Obj, Parsed);
	const FMurimConfigValidationResult Validation = MurimConfigValidator::ValidateDistrictsConfig(Parsed);
	if (!bOk || !Validation.bValid)
	{
		LogConfigFallback(DisplayName, TEXT("failed field/range validation"));
		OutConfig = MoveTemp(Fallback);
		return false;
	}
	OutConfig = MoveTemp(Parsed);
	return true;
}

bool UMurimConfigFileLoader::LoadShuangjinBuildingsConfig(TArray<FMurimBuildingShelterSpec>& OutBuildings,
                                                          FVector4f& OutShelterBoundsMinMaxCm,
                                                          const FString& OverrideFullPath)
{
	OutBuildings.Reset();
	OutShelterBoundsMinMaxCm = FVector4f(-26400.0f, -28800.0f, 24800.0f, 28800.0f);

	TSharedPtr<FJsonObject> Obj;
	FString DisplayName;
	if (!LoadAndCheckSchema(MurimDataFiles::ShuangjinBuildings, OverrideFullPath, Obj, DisplayName))
	{
		return false;
	}

	const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
	if (!Obj->TryGetArrayField(TEXT("buildings"), Arr) || Arr == nullptr || Arr->Num() <= 0)
	{
		LogConfigFallback(DisplayName, TEXT("missing buildings array"));
		return false;
	}

	TArray<FMurimBuildingShelterSpec> Parsed;
	Parsed.Reserve(Arr->Num());
	float MinX = FLT_MAX;
	float MinY = FLT_MAX;
	float MaxX = -FLT_MAX;
	float MaxY = -FLT_MAX;

	for (const TSharedPtr<FJsonValue>& Val : *Arr)
	{
		FMurimBuildingShelterSpec Spec;
		if (!ParseBuildingShelterItem(Val, DisplayName, Spec))
		{
			return false;
		}
		MinX = FMath::Min(MinX, Spec.MinXCm);
		MinY = FMath::Min(MinY, Spec.MinYCm);
		MaxX = FMath::Max(MaxX, Spec.MaxXCm);
		MaxY = FMath::Max(MaxY, Spec.MaxYCm);
		Parsed.Add(MoveTemp(Spec));
	}

	OutBuildings = MoveTemp(Parsed);
	if (MinX < MaxX && MinY < MaxY)
	{
		OutShelterBoundsMinMaxCm = FVector4f(
		    FMath::Min(-26400.0f, MinX), FMath::Min(-28800.0f, MinY),
		    FMath::Max(24800.0f, MaxX), FMath::Max(28800.0f, MaxY));
	}
	return true;
}

bool UMurimConfigFileLoader::LoadShuangjinDoorsConfig(TArray<FMurimDoorInstanceSpec>& OutDoors,
                                                      const FString& OverrideFullPath)
{
	OutDoors.Reset();

	TSharedPtr<FJsonObject> Obj;
	FString DisplayName;
	if (!LoadAndCheckSchema(MurimDataFiles::ShuangjinDoors, OverrideFullPath, Obj, DisplayName))
	{
		return false;
	}

	const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
	if (!Obj->TryGetArrayField(TEXT("doors"), Arr) || Arr == nullptr || Arr->Num() <= 0)
	{
		LogConfigFallback(DisplayName, TEXT("missing doors array"));
		return false;
	}

	TArray<FMurimDoorInstanceSpec> Parsed;
	Parsed.Reserve(Arr->Num());
	const FMurimDoorConfig Defaults;
	for (const TSharedPtr<FJsonValue>& Val : *Arr)
	{
		FMurimDoorInstanceSpec Spec;
		if (!ParseDoorInstanceItem(Val, DisplayName, Defaults, Spec))
		{
			return false;
		}
		Parsed.Add(MoveTemp(Spec));
	}

	OutDoors = MoveTemp(Parsed);
	return true;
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
		           PopulateWeatherOptionalCurves(Obj, Parsed);
	    },
	    MurimConfigValidator::ValidateWeatherConfig);
}
