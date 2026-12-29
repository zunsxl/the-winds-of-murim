#include "Core/MurimConfigFileLoader.h"
#include "Algo/AllOf.h"
#include "Async/ParallelFor.h"
#include "Core/MurimConstants.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/World.h"
#include "HAL/CriticalSection.h"
#include "HAL/FileManager.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Misc/ScopeLock.h"
#include "MurimConfigValidator.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

DEFINE_LOG_CATEGORY(LogMurimGame);

namespace
{
EMurimCityData GActiveCityData = EMurimCityData::Crossings;

bool IsCityDataFile(const FString& Filename)
{
	const TCHAR* const CityFiles[] = {MurimDataFiles::ShuangjinBounds,    MurimDataFiles::ShuangjinDistricts,
	                                  MurimDataFiles::ShuangjinBuildings, MurimDataFiles::ShuangjinDoors,
	                                  MurimDataFiles::GhostCameraConfig,
	                                  MurimDataFiles::Atmosphere};
	for (const TCHAR* CityFile : CityFiles)
	{
		if (Filename == CityFile)
		{
			return true;
		}
	}
	return false;
}

bool ReadJsonInt32(const FJsonObject& Obj, const TCHAR* Key, int32& OutValue)
{
	const TSharedPtr<FJsonValue> Field = Obj.TryGetField(Key);
	if (!Field.IsValid() || Field->Type != EJson::Number)
	{
		return false;
	}
	double Raw = 0.0;
	if (!Field->TryGetNumber(Raw) || !FMath::IsFinite(Raw))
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

bool ReadJsonInt32InRange(const FJsonObject& Obj, const TCHAR* Key, int32 Min, int32 Max, int32& OutValue)
{
	return ReadJsonInt32(Obj, Key, OutValue) && OutValue >= Min && OutValue <= Max;
}

bool JsonInt32Equals(const FJsonObject& Obj, const TCHAR* Key, int32 Expected)
{
	int32 Value = 0;
	return ReadJsonInt32(Obj, Key, Value) && Value == Expected;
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
	if (!(*Arr)[0].IsValid() || !(*Arr)[0]->TryGetNumber(V0) || !FMath::IsFinite(V0) || !(*Arr)[1].IsValid() ||
	    !(*Arr)[1]->TryGetNumber(V1) || !FMath::IsFinite(V1))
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
	OutColor = FMurimLinearColor{static_cast<float>(Vec.X), static_cast<float>(Vec.Y), static_cast<float>(Vec.Z), 1.0f};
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

bool ReadHeroFraming(const FJsonObject& Obj, const TCHAR* Key, FMurimHeroCameraFraming& OutFraming)
{
	const TSharedPtr<FJsonObject>* Row = nullptr;
	if (!Obj.TryGetObjectField(Key, Row) || !Row || !Row->IsValid())
	{
		return false;
	}
	bool bOk = ReadJsonDouble(**Row, TEXT("distanceCm"), OutFraming.DistanceCm);
	bOk &= ReadJsonDouble(**Row, TEXT("sideOffsetCm"), OutFraming.SideOffsetCm);
	bOk &= ReadJsonDouble(**Row, TEXT("followHeightCm"), OutFraming.FollowHeightCm);
	bOk &= ReadJsonDouble(**Row, TEXT("restPitchDeg"), OutFraming.RestPitchDeg);
	return bOk;
}

bool PopulateHeroMovementConfig(const FJsonObject& Obj, FMurimHeroMovementConfig& C)
{
	bool bOk = ReadJsonInt32(Obj, TEXT("schemaVersion"), C.SchemaVersion);
	bOk &= ReadJsonDouble(Obj, TEXT("heroHeightCm"), C.HeroHeightCm);
	bOk &= ReadJsonDouble(Obj, TEXT("capsuleRadiusCm"), C.CapsuleRadiusCm);
	bOk &= ReadJsonDouble(Obj, TEXT("capsuleHalfHeightCm"), C.CapsuleHalfHeightCm);
	bOk &= ReadJsonDouble(Obj, TEXT("walkSpeedCmPerSec"), C.WalkSpeedCmPerSec);
	bOk &= ReadJsonDouble(Obj, TEXT("jogSpeedCmPerSec"), C.JogSpeedCmPerSec);
	bOk &= ReadJsonDouble(Obj, TEXT("sprintSpeedCmPerSec"), C.SprintSpeedCmPerSec);
	bOk &= ReadJsonDouble(Obj, TEXT("walkStepsPerSec"), C.WalkStepsPerSec);
	bOk &= ReadJsonDouble(Obj, TEXT("jogStepsPerSec"), C.JogStepsPerSec);
	bOk &= ReadJsonDouble(Obj, TEXT("sprintStepsPerSec"), C.SprintStepsPerSec);
	bOk &= ReadJsonDouble(Obj, TEXT("walkStartSec"), C.WalkStartSec);
	bOk &= ReadJsonDouble(Obj, TEXT("jogStartSec"), C.JogStartSec);
	bOk &= ReadJsonDouble(Obj, TEXT("sprintStartSec"), C.SprintStartSec);
	bOk &= ReadJsonDouble(Obj, TEXT("walkStopSec"), C.WalkStopSec);
	bOk &= ReadJsonDouble(Obj, TEXT("jogStopSec"), C.JogStopSec);
	bOk &= ReadJsonDouble(Obj, TEXT("sprintStopSec"), C.SprintStopSec);
	bOk &= ReadJsonDouble(Obj, TEXT("gaitChangeSec"), C.GaitChangeSec);
	bOk &= ReadJsonDouble(Obj, TEXT("pivotMinAngleDeg"), C.PivotMinAngleDeg);
	bOk &= ReadJsonDouble(Obj, TEXT("sprintReverseSec"), C.SprintReverseSec);
	bOk &= ReadJsonDouble(Obj, TEXT("walkTurnDegPerSec"), C.WalkTurnDegPerSec);
	bOk &= ReadJsonDouble(Obj, TEXT("jogTurnDegPerSec"), C.JogTurnDegPerSec);
	bOk &= ReadJsonDouble(Obj, TEXT("sprintTurnDegPerSec"), C.SprintTurnDegPerSec);
	bOk &= ReadJsonDouble(Obj, TEXT("torsoLeadSec"), C.TorsoLeadSec);
	bOk &= ReadJsonDouble(Obj, TEXT("torsoLeadMaxDeg"), C.TorsoLeadMaxDeg);
	bOk &= ReadJsonDouble(Obj, TEXT("maxStepHeightCm"), C.MaxStepHeightCm);
	bOk &= ReadJsonDouble(Obj, TEXT("maxWalkableSlopeDeg"), C.MaxWalkableSlopeDeg);
	bOk &= ReadJsonDouble(Obj, TEXT("jumpHeightCm"), C.JumpHeightCm);
	bOk &= ReadJsonDouble(Obj, TEXT("jumpAirTimeSec"), C.JumpAirTimeSec);
	bOk &= ReadJsonDouble(Obj, TEXT("jumpBufferSec"), C.JumpBufferSec);
	bOk &= ReadJsonDouble(Obj, TEXT("jumpCoyoteSec"), C.JumpCoyoteSec);
	bOk &= ReadJsonDouble(Obj, TEXT("airControlCmPerSec2"), C.AirControlCmPerSec2);
	bOk &= ReadJsonDouble(Obj, TEXT("landSec"), C.LandSec);
	bOk &= ReadJsonDouble(Obj, TEXT("stairWalkTreadsPerStep"), C.StairWalkTreadsPerStep);
	bOk &= ReadJsonDouble(Obj, TEXT("stairJogTreadsPerStep"), C.StairJogTreadsPerStep);
	bOk &= ReadJsonDouble(Obj, TEXT("stairSprintTreadsPerStep"), C.StairSprintTreadsPerStep);
	bOk &= ReadJsonDouble(Obj, TEXT("stairWalkStepsPerSec"), C.StairWalkStepsPerSec);
	bOk &= ReadJsonDouble(Obj, TEXT("stairJogStepsPerSec"), C.StairJogStepsPerSec);
	bOk &= ReadJsonDouble(Obj, TEXT("stairSprintStepsPerSec"), C.StairSprintStepsPerSec);
	bOk &= ReadJsonDouble(Obj, TEXT("stairMinRiseCm"), C.StairMinRiseCm);
	bOk &= ReadJsonDouble(Obj, TEXT("stairMaxRiseCm"), C.StairMaxRiseCm);
	bOk &= ReadJsonDouble(Obj, TEXT("stairMinTreadCm"), C.StairMinTreadCm);
	bOk &= ReadJsonDouble(Obj, TEXT("stairMaxTreadCm"), C.StairMaxTreadCm);
	bOk &= ReadJsonDouble(Obj, TEXT("doorReachCm"), C.DoorReachCm);
	bOk &= ReadJsonVec3(Obj, TEXT("startFeetCm"), C.StartFeetCm);
	bOk &= ReadJsonDouble(Obj, TEXT("startYawDeg"), C.StartYawDeg);
	return bOk;
}

bool PopulateHeroCameraConfig(const FJsonObject& Obj, FMurimHeroCameraConfig& C)
{
	bool bOk = ReadJsonInt32(Obj, TEXT("schemaVersion"), C.SchemaVersion);
	bOk &= ReadHeroFraming(Obj, TEXT("explore"), C.Explore);
	bOk &= ReadHeroFraming(Obj, TEXT("sprint"), C.Sprint);
	bOk &= ReadHeroFraming(Obj, TEXT("room"), C.Room);
	bOk &= ReadJsonDouble(Obj, TEXT("fovDeg"), C.FovDeg);
	bOk &= ReadJsonDouble(Obj, TEXT("minFovDeg"), C.MinFovDeg);
	bOk &= ReadJsonDouble(Obj, TEXT("maxFovDeg"), C.MaxFovDeg);
	bOk &= ReadJsonDouble(Obj, TEXT("minPitchDeg"), C.MinPitchDeg);
	bOk &= ReadJsonDouble(Obj, TEXT("maxPitchDeg"), C.MaxPitchDeg);
	bOk &= ReadJsonDouble(Obj, TEXT("mouseDegPerCount"), C.MouseDegPerCount);
	bOk &= ReadJsonDouble(Obj, TEXT("maxTrailCm"), C.MaxTrailCm);
	bOk &= ReadJsonDouble(Obj, TEXT("maxDistanceCm"), C.MaxDistanceCm);
	bOk &= ReadJsonDouble(Obj, TEXT("minDistanceScale"), C.MinDistanceScale);
	bOk &= ReadJsonDouble(Obj, TEXT("maxDistanceScale"), C.MaxDistanceScale);
	bOk &= ReadJsonDouble(Obj, TEXT("distanceChangeSec"), C.DistanceChangeSec);
	bOk &= ReadJsonDouble(Obj, TEXT("distanceReverseWaitSec"), C.DistanceReverseWaitSec);
	bOk &= ReadJsonDouble(Obj, TEXT("probeRadiusCm"), C.ProbeRadiusCm);
	bOk &= ReadJsonDouble(Obj, TEXT("clearWaitSec"), C.ClearWaitSec);
	bOk &= ReadJsonDouble(Obj, TEXT("returnSec"), C.ReturnSec);
	bOk &= ReadJsonDouble(Obj, TEXT("closeDistanceCm"), C.CloseDistanceCm);
	bOk &= ReadJsonDouble(Obj, TEXT("closeFollowHeightCm"), C.CloseFollowHeightCm);
	bOk &= ReadJsonDouble(Obj, TEXT("fadeStartCm"), C.FadeStartCm);
	bOk &= ReadJsonDouble(Obj, TEXT("fadeEndCm"), C.FadeEndCm);
	bOk &= ReadJsonDouble(Obj, TEXT("followLateralLagSec"), C.FollowLateralLagSec);
	bOk &= ReadJsonDouble(Obj, TEXT("followVerticalLagSec"), C.FollowVerticalLagSec);
	bOk &= ReadJsonDouble(Obj, TEXT("recenterWaitSec"), C.RecenterWaitSec);
	bOk &= ReadJsonDouble(Obj, TEXT("recenterDegPerSec"), C.RecenterDegPerSec);
	bOk &= ReadJsonDouble(Obj, TEXT("shoulderSwapSec"), C.ShoulderSwapSec);
	return bOk;
}

/** ReadJsonInt32 rounds away a small fraction, which could bring a number from just outside a range into it. */
bool ReadJsonWholeNumber(const FJsonObject& Obj, const TCHAR* Key, int32& OutValue)
{
	double Raw = 0.0;
	return ReadJsonInt32(Obj, Key, OutValue) && ReadJsonDouble(Obj, Key, Raw) && Raw == OutValue;
}

bool PopulateCultivationMethodConfig(const FJsonObject& Obj, FMurimCultivationMethodConfig& M)
{
	bool bOk = ReadJsonDouble(Obj, TEXT("sectTrainingRate"), M.SectTrainingRate);
	bOk &= ReadJsonDouble(Obj, TEXT("grandTrainingRate"), M.GrandTrainingRate);
	bOk &= ReadJsonDouble(Obj, TEXT("supremeTrainingRate"), M.SupremeTrainingRate);
	bOk &= ReadJsonDouble(Obj, TEXT("sectReserveSaving"), M.SectReserveSaving);
	bOk &= ReadJsonDouble(Obj, TEXT("grandReserveSaving"), M.GrandReserveSaving);
	bOk &= ReadJsonDouble(Obj, TEXT("supremeReserveSaving"), M.SupremeReserveSaving);
	bOk &= ReadJsonDouble(Obj, TEXT("traitReserveSaving"), M.TraitReserveSaving);
	bOk &= ReadJsonDouble(Obj, TEXT("materialsPerStage"), M.MaterialsPerStage);
	bOk &= ReadJsonDouble(Obj, TEXT("selfReliantMaterialRate"), M.SelfReliantMaterialRate);
	bOk &= ReadJsonDouble(Obj, TEXT("selfReliantGroundShare"), M.SelfReliantGroundShare);
	bOk &= ReadJsonDouble(Obj, TEXT("selfReliantTribulationIntensity"), M.SelfReliantTribulationIntensity);
	bOk &= ReadJsonDouble(Obj, TEXT("unorthodoxTribulationIntensity"), M.UnorthodoxTribulationIntensity);
	bOk &= ReadJsonDouble(Obj, TEXT("unorthodoxTrainingRate"), M.UnorthodoxTrainingRate);
	bOk &= ReadJsonDouble(Obj, TEXT("unorthodoxStagnationPerSession"), M.UnorthodoxStagnationPerSession);
	bOk &= ReadJsonDouble(Obj, TEXT("unorthodoxHeartStrainPerSession"), M.UnorthodoxHeartStrainPerSession);
	bOk &= ReadJsonDouble(Obj, TEXT("unorthodoxYamenHeat"), M.UnorthodoxYamenHeat);
	bOk &= ReadJsonDouble(Obj, TEXT("unorthodoxSectHostility"), M.UnorthodoxSectHostility);
	bOk &= ReadJsonDouble(Obj, TEXT("favorableTrainingRate"), M.FavorableTrainingRate);
	bOk &= ReadJsonDouble(Obj, TEXT("thinTrainingRate"), M.ThinTrainingRate);
	bOk &= ReadJsonDouble(Obj, TEXT("cloudedTrainingRate"), M.CloudedTrainingRate);
	bOk &= ReadJsonDouble(Obj, TEXT("stagnantTrainingRate"), M.StagnantTrainingRate);
	bOk &= ReadJsonDouble(Obj, TEXT("stagnationClearedPerDay"), M.StagnationClearedPerDay);
	bOk &= ReadJsonDouble(Obj, TEXT("daoHeartSettledPerDay"), M.DaoHeartSettledPerDay);
	bOk &= ReadJsonWholeNumber(Obj, TEXT("sectEvolutionRealm"), M.SectEvolutionRealm);
	bOk &= ReadJsonWholeNumber(Obj, TEXT("grandEvolutionRealm"), M.GrandEvolutionRealm);
	bOk &= ReadJsonWholeNumber(Obj, TEXT("supremeEvolutionRealm"), M.SupremeEvolutionRealm);
	bOk &= ReadJsonDouble(Obj, TEXT("sectEvolutionHours"), M.SectEvolutionHours);
	bOk &= ReadJsonDouble(Obj, TEXT("grandEvolutionHours"), M.GrandEvolutionHours);
	bOk &= ReadJsonDouble(Obj, TEXT("supremeEvolutionHours"), M.SupremeEvolutionHours);
	bOk &= ReadJsonDouble(Obj, TEXT("lowRealmSwitchHours"), M.LowRealmSwitchHours);
	bOk &= ReadJsonDouble(Obj, TEXT("middleRealmSwitchHours"), M.MiddleRealmSwitchHours);
	bOk &= ReadJsonDouble(Obj, TEXT("highRealmSwitchHours"), M.HighRealmSwitchHours);
	bOk &= ReadJsonWholeNumber(Obj, TEXT("reattunementSessions"), M.ReattunementSessions);
	bOk &= ReadJsonWholeNumber(Obj, TEXT("familiarReattunementSessions"), M.FamiliarReattunementSessions);
	bOk &= ReadJsonDouble(Obj, TEXT("reattunementStart"), M.ReattunementStart);
	bOk &= ReadJsonDouble(Obj, TEXT("reattunementFloor"), M.ReattunementFloor);
	return bOk;
}

bool PopulateCultivationConfig(const FJsonObject& Obj, FMurimCultivationConfig& C)
{
	// ReadJsonDouble alone would also take true and numbers in quotes.
	bool bOk = Algo::AllOf(Obj.Values, [](const auto& Field) { return Field.Value->Type == EJson::Number; });
	bOk &= ReadJsonWholeNumber(Obj, TEXT("schemaVersion"), C.SchemaVersion);
	bOk &= ReadJsonWholeNumber(Obj, TEXT("sessionsPerStage"), C.SessionsPerStage);
	bOk &= ReadJsonDouble(Obj, TEXT("bloodEssenceCapacity"), C.BloodEssenceCapacity);
	bOk &= ReadJsonDouble(Obj, TEXT("bloodEssenceGrowthPerRealm"), C.BloodEssenceGrowthPerRealm);
	bOk &= ReadJsonDouble(Obj, TEXT("essenceCapacity"), C.EssenceCapacity);
	bOk &= ReadJsonDouble(Obj, TEXT("essenceGrowthPerRealm"), C.EssenceGrowthPerRealm);
	bOk &= ReadJsonDouble(Obj, TEXT("soulEssenceCapacity"), C.SoulEssenceCapacity);
	bOk &= ReadJsonDouble(Obj, TEXT("soulEssenceGrowthPerRealm"), C.SoulEssenceGrowthPerRealm);
	bOk &= ReadJsonDouble(Obj, TEXT("strengthGrowthPerRealm"), C.StrengthGrowthPerRealm);
	bOk &= ReadJsonDouble(Obj, TEXT("speedGrowthPerRealm"), C.SpeedGrowthPerRealm);
	bOk &= ReadJsonDouble(Obj, TEXT("durabilityGrowthPerRealm"), C.DurabilityGrowthPerRealm);
	bOk &= ReadJsonDouble(Obj, TEXT("soulStrengthGrowthPerRealm"), C.SoulStrengthGrowthPerRealm);
	bOk &= ReadJsonDouble(Obj, TEXT("bloodEssenceLullHours"), C.BloodEssenceLullHours);
	bOk &= ReadJsonDouble(Obj, TEXT("bloodEssenceRestHours"), C.BloodEssenceRestHours);
	bOk &= ReadJsonDouble(Obj, TEXT("essenceHours"), C.EssenceHours);
	bOk &= ReadJsonDouble(Obj, TEXT("essenceFavorableHours"), C.EssenceFavorableHours);
	bOk &= ReadJsonDouble(Obj, TEXT("essenceThinHours"), C.EssenceThinHours);
	bOk &= ReadJsonDouble(Obj, TEXT("soulEssenceHours"), C.SoulEssenceHours);
	bOk &= ReadJsonDouble(Obj, TEXT("rehabilitationHours"), C.RehabilitationHours);
	bOk &= ReadJsonDouble(Obj, TEXT("injuredBloodEssenceShare"), C.InjuredBloodEssenceShare);
	bOk &= PopulateCultivationMethodConfig(Obj, C.Methods);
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
	const FString DataDir = FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data"));
	if (GActiveCityData == EMurimCityData::Crossings && IsCityDataFile(RelativeFilename))
	{
		return FPaths::Combine(DataDir, MurimDataFiles::CrossingsFolder, RelativeFilename);
	}
	return FPaths::Combine(DataDir, RelativeFilename);
}

EMurimCityData UMurimConfigFileLoader::GetActiveCityData()
{
	return GActiveCityData;
}

void UMurimConfigFileLoader::SetActiveCityData(EMurimCityData CityData)
{
	GActiveCityData = CityData;
}

void UMurimConfigFileLoader::SelectCityDataForWorld(const UWorld* World)
{
	if (!World)
	{
		return;
	}
	const FString MapName = UWorld::RemovePIEPrefix(World->GetMapName());
	if (MapName == FPaths::GetBaseFilename(MurimAssetPaths::CrossingsMap))
	{
		GActiveCityData = EMurimCityData::Crossings;
	}
	else if (MapName == FPaths::GetBaseFilename(MurimAssetPaths::ShuangjinMap) ||
	         MapName == FPaths::GetBaseFilename(MurimAssetPaths::HomeValleyMap))
	{
		GActiveCityData = EMurimCityData::InspectionCity;
	}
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
bool ParseShelterBoxBounds(const FJsonObject& Box, const FString& DisplayName, FMurimBuildingShelterSpec& OutSpec)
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
	    !ParseDistrictIdString(DistrictStr, OutSpec.District) || !Bld.TryGetObjectField(TEXT("shelterBox"), BoxPtr) ||
	    BoxPtr == nullptr)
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
	    !ParseDoorStateString(StateStr, OutSpec.InitialState) || !ReadJsonVec3(DoorObj, TEXT("locationCm"), LocCm) ||
	    !ReadJsonDouble(DoorObj, TEXT("yawDeg"), YawDeg))
	{
		LogConfigFallback(DisplayName, TEXT("door entry failed field validation"));
		return false;
	}

	OutSpec.LocationCm = FVector(LocCm.X, LocCm.Y, LocCm.Z);
	OutSpec.YawDeg = static_cast<float>(YawDeg);
	DoorObj.TryGetStringField(TEXT("from"), OutSpec.FromSpace);
	DoorObj.TryGetStringField(TEXT("to"), OutSpec.ToSpace);
	OutSpec.ClearOpeningCm = Defaults.Variants[static_cast<int32>(OutSpec.Variant)].ClearWidthCm;
	ReadOptionalJsonDouble(DoorObj, TEXT("clearOpeningCm"), OutSpec.ClearOpeningCm);
	ReadOptionalJsonInt32(DoorObj, TEXT("hingeSign"), OutSpec.HingeSign);
	OutSpec.HingeSign = (OutSpec.HingeSign < 0) ? -1 : 1;
	return true;
}
} // namespace

namespace
{
FCriticalSection& GetBoundsCacheMutex()
{
	static FCriticalSection Mutex;
	return Mutex;
}

TMap<FString, FMurimShuangjinBoundsConfig>& GetBoundsConfigCache()
{
	static TMap<FString, FMurimShuangjinBoundsConfig> Cache;
	return Cache;
}
} // namespace

bool UMurimConfigFileLoader::LoadShuangjinBoundsConfig(FMurimShuangjinBoundsConfig& OutConfig,
                                                       const FString& OverrideFullPath)
{
	if (OverrideFullPath.IsEmpty())
	{
		const FString ResolvedPath = ResolveDataFilePath(MurimDataFiles::ShuangjinBounds);
		{
			FScopeLock Lock(&GetBoundsCacheMutex());
			if (const FMurimShuangjinBoundsConfig* Cached = GetBoundsConfigCache().Find(ResolvedPath))
			{
				OutConfig = *Cached;
				return true;
			}
		}
		if (LoadValidatedConfig(MurimDataFiles::ShuangjinBounds, OverrideFullPath, OutConfig, PopulateShuangjinBounds,
		                        MurimConfigValidator::ValidateShuangjinBounds))
		{
			FScopeLock Lock(&GetBoundsCacheMutex());
			GetBoundsConfigCache().Add(ResolvedPath, OutConfig);
			return true;
		}
		return false;
	}
	return LoadValidatedConfig(MurimDataFiles::ShuangjinBounds, OverrideFullPath, OutConfig, PopulateShuangjinBounds,
	                           MurimConfigValidator::ValidateShuangjinBounds);
}

bool UMurimConfigFileLoader::LoadGhostCameraConfig(FMurimGhostCameraConfig& OutConfig, const FString& OverrideFullPath)
{
	return LoadValidatedConfig(MurimDataFiles::GhostCameraConfig, OverrideFullPath, OutConfig,
	                           PopulateGhostCameraConfig, MurimConfigValidator::ValidateGhostCameraConfig);
}

bool UMurimConfigFileLoader::LoadHeroMovementConfig(FMurimHeroMovementConfig& OutConfig,
                                                    const FString& OverrideFullPath)
{
	return LoadValidatedConfig(MurimDataFiles::HeroMovement, OverrideFullPath, OutConfig, PopulateHeroMovementConfig,
	                           MurimConfigValidator::ValidateHeroMovementConfig);
}

bool UMurimConfigFileLoader::LoadHeroCameraConfig(FMurimHeroCameraConfig& OutConfig, const FString& OverrideFullPath)
{
	return LoadValidatedConfig(MurimDataFiles::HeroCamera, OverrideFullPath, OutConfig, PopulateHeroCameraConfig,
	                           MurimConfigValidator::ValidateHeroCameraConfig);
}

bool UMurimConfigFileLoader::LoadCultivationConfig(FMurimCultivationConfig& OutConfig, const FString& OverrideFullPath)
{
	return LoadValidatedConfig(MurimDataFiles::Cultivation, OverrideFullPath, OutConfig, PopulateCultivationConfig,
	                           MurimConfigValidator::ValidateCultivationConfig);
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

namespace
{
// Compact self-contained SHA-256 (FIPS 180-4) for verifying v2 page digests without external deps.
constexpr uint32 Sha256RoundConstants[64] = {
    0x428a2f98u, 0x71374491u, 0xb5c0fbcfu, 0xe9b5dba5u, 0x3956c25bu, 0x59f111f1u, 0x923f82a4u, 0xab1c5ed5u,
    0xd807aa98u, 0x12835b01u, 0x243185beu, 0x550c7dc3u, 0x72be5d74u, 0x80deb1feu, 0x9bdc06a7u, 0xc19bf174u,
    0xe49b69c1u, 0xefbe4786u, 0x0fc19dc6u, 0x240ca1ccu, 0x2de92c6fu, 0x4a7484aau, 0x5cb0a9dcu, 0x76f988dau,
    0x983e5152u, 0xa831c66du, 0xb00327c8u, 0xbf597fc7u, 0xc6e00bf3u, 0xd5a79147u, 0x06ca6351u, 0x14292967u,
    0x27b70a85u, 0x2e1b2138u, 0x4d2c6dfcu, 0x53380d13u, 0x650a7354u, 0x766a0abbu, 0x81c2c92eu, 0x92722c85u,
    0xa2bfe8a1u, 0xa81a664bu, 0xc24b8b70u, 0xc76c51a3u, 0xd192e819u, 0xd6990624u, 0xf40e3585u, 0x106aa070u,
    0x19a4c116u, 0x1e376c08u, 0x2748774cu, 0x34b0bcb5u, 0x391c0cb3u, 0x4ed8aa4au, 0x5b9cca4fu, 0x682e6ff3u,
    0x748f82eeu, 0x78a5636fu, 0x84c87814u, 0x8cc70208u, 0x90befffau, 0xa4506cebu, 0xbef9a3f7u, 0xc67178f2u};

uint32 Sha256RotateRight(uint32 Value, uint32 Bits)
{
	return (Value >> Bits) | (Value << (32u - Bits));
}

/** Appends the 0x80 marker, the zero fill and the big-endian bit length, giving a multiple of 64 bytes. */
TArray<uint8> PadSha256Message(const uint8* Data, int32 Length)
{
	const uint64 BitLen = static_cast<uint64>(Length) * 8ull;
	TArray<uint8> Padded;
	Padded.Reserve(Length + 72);
	Padded.Append(Data, Length);
	Padded.Add(0x80u);
	while ((Padded.Num() % 64) != 56)
	{
		Padded.Add(0x00u);
	}
	for (int32 Shift = 56; Shift >= 0; Shift -= 8)
	{
		Padded.Add(static_cast<uint8>((BitLen >> Shift) & 0xFFu));
	}
	return Padded;
}

void ExpandSha256Schedule(const uint8* Block, uint32 (&OutW)[64])
{
	for (int32 i = 0; i < 16; ++i)
	{
		const uint8* Word = Block + i * 4;
		OutW[i] = (static_cast<uint32>(Word[0]) << 24) | (static_cast<uint32>(Word[1]) << 16) |
		          (static_cast<uint32>(Word[2]) << 8) | static_cast<uint32>(Word[3]);
	}
	for (int32 i = 16; i < 64; ++i)
	{
		const uint32 S0 =
		    Sha256RotateRight(OutW[i - 15], 7) ^ Sha256RotateRight(OutW[i - 15], 18) ^ (OutW[i - 15] >> 3);
		const uint32 S1 = Sha256RotateRight(OutW[i - 2], 17) ^ Sha256RotateRight(OutW[i - 2], 19) ^ (OutW[i - 2] >> 10);
		OutW[i] = OutW[i - 16] + S0 + OutW[i - 7] + S1;
	}
}

void CompressSha256Block(const uint8* Block, uint32 (&H)[8])
{
	uint32 W[64];
	ExpandSha256Schedule(Block, W);
	uint32 a = H[0], b = H[1], c = H[2], d = H[3], e = H[4], f = H[5], g = H[6], h = H[7];
	for (int32 i = 0; i < 64; ++i)
	{
		const uint32 S1 = Sha256RotateRight(e, 6) ^ Sha256RotateRight(e, 11) ^ Sha256RotateRight(e, 25);
		const uint32 Ch = (e & f) ^ ((~e) & g);
		const uint32 T1 = h + S1 + Ch + Sha256RoundConstants[i] + W[i];
		const uint32 S0 = Sha256RotateRight(a, 2) ^ Sha256RotateRight(a, 13) ^ Sha256RotateRight(a, 22);
		const uint32 Maj = (a & b) ^ (a & c) ^ (b & c);
		const uint32 T2 = S0 + Maj;
		h = g;
		g = f;
		f = e;
		e = d + T1;
		d = c;
		c = b;
		b = a;
		a = T1 + T2;
	}
	H[0] += a;
	H[1] += b;
	H[2] += c;
	H[3] += d;
	H[4] += e;
	H[5] += f;
	H[6] += g;
	H[7] += h;
}

FString ComputeSha256Hex(const uint8* Data, int32 Length)
{
	uint32 H[8] = {0x6a09e667u, 0xbb67ae85u, 0x3c6ef372u, 0xa54ff53au,
	               0x510e527fu, 0x9b05688cu, 0x1f83d9abu, 0x5be0cd19u};
	const TArray<uint8> Padded = PadSha256Message(Data, Length);
	for (int32 Off = 0; Off < Padded.Num(); Off += 64)
	{
		CompressSha256Block(Padded.GetData() + Off, H);
	}

	FString Hex;
	Hex.Reserve(64);
	for (int32 i = 0; i < 8; ++i)
	{
		Hex += FString::Printf(TEXT("%08x"), H[i]);
	}
	return Hex;
}

bool IsAllowedV2PartKind(const FString& Kind, bool bIsDoorsRoot)
{
	if (bIsDoorsRoot)
	{
		return Kind == TEXT("Doors");
	}
	return Kind == TEXT("Lots") || Kind == TEXT("Spaces") || Kind == TEXT("Cover") || Kind == TEXT("Links") ||
	       Kind == TEXT("Berths") || Kind == TEXT("Scenes") || Kind == TEXT("Connectives") || Kind == TEXT("Stalls");
}

struct FV2PartDescriptor
{
	FString Kind;
	int32 District = 0;
	int32 Page = 0;
	int32 ExpectedCount = 0;
	FString ExpectedSha;
};

bool ParseV2PartDescriptor(const TSharedPtr<FJsonValue>& PartVal, bool bIsDoorsRoot, FV2PartDescriptor& OutDesc)
{
	const TSharedPtr<FJsonObject>* PartObjPtr = nullptr;
	if (!PartVal.IsValid() || !PartVal->TryGetObject(PartObjPtr) || PartObjPtr == nullptr || !PartObjPtr->IsValid())
	{
		return false;
	}
	const FJsonObject& P = **PartObjPtr;
	const bool bKindOk =
	    P.TryGetStringField(TEXT("kind"), OutDesc.Kind) && IsAllowedV2PartKind(OutDesc.Kind, bIsDoorsRoot);
	const bool bNumsOk = ReadJsonInt32InRange(P, TEXT("district"), 1, 6, OutDesc.District) &&
	                     ReadJsonInt32InRange(P, TEXT("page"), 1, 32, OutDesc.Page) &&
	                     ReadJsonInt32InRange(P, TEXT("count"), 1, 256, OutDesc.ExpectedCount);
	const bool bShaOk = P.TryGetStringField(TEXT("sha256"), OutDesc.ExpectedSha) && OutDesc.ExpectedSha.Len() == 64;
	return bKindOk && bNumsOk && bShaOk;
}

bool DoesV2PageHeaderMatch(const FJsonObject& PageObj, const FV2PartDescriptor& Desc, int32 ExpectedSchemaVersion,
                           int32 ExpectedRevision)
{
	FString PageKind;
	return JsonInt32Equals(PageObj, TEXT("schemaVersion"), ExpectedSchemaVersion) &&
	       JsonInt32Equals(PageObj, TEXT("revision"), ExpectedRevision) &&
	       PageObj.TryGetStringField(TEXT("kind"), PageKind) && PageKind == Desc.Kind &&
	       JsonInt32Equals(PageObj, TEXT("district"), Desc.District) &&
	       JsonInt32Equals(PageObj, TEXT("page"), Desc.Page);
}

bool LoadAndVerifyV2PageObject(const FString& BaseDir, const FV2PartDescriptor& Desc, int32 ExpectedSchemaVersion,
                               int32 ExpectedRevision, TSharedPtr<FJsonObject>& OutPageObj)
{
	const FString PagePath =
	    FPaths::Combine(BaseDir, FString::Printf(TEXT("SJ_%s_D%d_%02d.json"), *Desc.Kind, Desc.District, Desc.Page));
	const int64 FileBytes = IFileManager::Get().FileSize(*PagePath);
	if (FileBytes <= 0 || FileBytes > MurimConfigLimits::MaxJsonFileBytes)
	{
		return false;
	}
	TArray<uint8> RawBytes;
	if (!FFileHelper::LoadFileToArray(RawBytes, *PagePath) || RawBytes.Num() > MurimConfigLimits::MaxJsonFileBytes)
	{
		return false;
	}
	if (!ComputeSha256Hex(RawBytes.GetData(), RawBytes.Num()).Equals(Desc.ExpectedSha, ESearchCase::IgnoreCase))
	{
		return false;
	}
	FString PageText;
	FFileHelper::BufferToString(PageText, RawBytes.GetData(), RawBytes.Num());
	const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(PageText);
	if (!FJsonSerializer::Deserialize(Reader, OutPageObj) || !OutPageObj.IsValid())
	{
		return false;
	}
	return DoesV2PageHeaderMatch(*OutPageObj, Desc, ExpectedSchemaVersion, ExpectedRevision);
}

struct FCachedV2KindRows
{
	int32 SchemaVersion = 0;
	int32 Revision = 0;
	TArray<TSharedPtr<FJsonObject>> Rows;
};

FCriticalSection& GetV2PartitionCacheMutex()
{
	static FCriticalSection Mutex;
	return Mutex;
}

TMap<FString, FCachedV2KindRows>& GetV2PartitionCache()
{
	static TMap<FString, FCachedV2KindRows> Cache;
	return Cache;
}

FString MakeV2PartitionCacheKey(const FString& RootFullPath, const FString& TargetKind)
{
	return RootFullPath + TEXT("|") + TargetKind;
}

struct FV2PartitionLoadRequest
{
	FString RootFullPath;
	FString DisplayName;
	const FJsonObject* RootObj = nullptr;
	int32 ExpectedSchemaVersion = 0;
	bool bIsDoorsRoot = false;
	bool bAllowCache = false;
	FString TargetKind;
};

bool CollectV2PageRows(const FJsonObject& PageObj, const FV2PartDescriptor& Desc, TSet<FString>& SeenRowIds,
                       TArray<TSharedPtr<FJsonObject>>& OutRows)
{
	const TArray<TSharedPtr<FJsonValue>>* Rows = nullptr;
	if (!PageObj.TryGetArrayField(TEXT("rows"), Rows) || Rows == nullptr || Rows->Num() != Desc.ExpectedCount)
	{
		return false;
	}
	const FString RowIdKey = (Desc.Kind == TEXT("Doors")) ? TEXT("doorId") : TEXT("id");
	OutRows.Reserve(OutRows.Num() + Rows->Num());
	for (const TSharedPtr<FJsonValue>& RowVal : *Rows)
	{
		const TSharedPtr<FJsonObject>* RowObjPtr = nullptr;
		FString RowId;
		if (!RowVal.IsValid() || !RowVal->TryGetObject(RowObjPtr) || RowObjPtr == nullptr || !RowObjPtr->IsValid() ||
		    !(*RowObjPtr)->TryGetStringField(RowIdKey, RowId) || RowId.IsEmpty() || RowId.Len() > 64)
		{
			return false;
		}
		if (SeenRowIds.Contains(RowId))
		{
			return false;
		}
		SeenRowIds.Add(RowId);
		OutRows.Add(*RowObjPtr);
	}
	return true;
}

bool TryReadCachedV2PartitionPages(const FV2PartitionLoadRequest& Req, int32 Revision,
                                   TArray<TSharedPtr<FJsonObject>>& OutRows)
{
	if (!Req.bAllowCache)
	{
		return false;
	}
	const FString CacheKey = MakeV2PartitionCacheKey(Req.RootFullPath, Req.TargetKind);
	FScopeLock Lock(&GetV2PartitionCacheMutex());
	const FCachedV2KindRows* Cached = GetV2PartitionCache().Find(CacheKey);
	if (!Cached || Cached->SchemaVersion != Req.ExpectedSchemaVersion || Cached->Revision != Revision)
	{
		return false;
	}
	OutRows = Cached->Rows;
	return true;
}

bool FilterTargetV2PartDescriptors(const TArray<TSharedPtr<FJsonValue>>& Parts, const FV2PartitionLoadRequest& Req,
                                   TArray<FV2PartDescriptor>& OutTargetParts)
{
	OutTargetParts.Reset();
	for (const TSharedPtr<FJsonValue>& PartVal : Parts)
	{
		FV2PartDescriptor Desc;
		if (!ParseV2PartDescriptor(PartVal, Req.bIsDoorsRoot, Desc))
		{
			return false;
		}
		if (Desc.Kind == Req.TargetKind)
		{
			OutTargetParts.Add(MoveTemp(Desc));
		}
	}
	return true;
}

bool LoadV2TargetPagesParallel(const FString& BaseDir, const TArray<FV2PartDescriptor>& TargetParts,
                               int32 ExpectedSchemaVersion, int32 Revision,
                               TArray<TSharedPtr<FJsonObject>>& OutPageObjects)
{
	const int32 NumPages = TargetParts.Num();
	OutPageObjects.SetNum(NumPages);
	if (NumPages == 0)
	{
		return true;
	}
	if (NumPages == 1)
	{
		return LoadAndVerifyV2PageObject(BaseDir, TargetParts[0], ExpectedSchemaVersion, Revision, OutPageObjects[0]);
	}
	TArray<uint8> PageOk;
	PageOk.Init(0, NumPages);
	ParallelFor(NumPages,
	            [&](int32 Idx)
	            {
		            PageOk[Idx] = LoadAndVerifyV2PageObject(BaseDir, TargetParts[Idx], ExpectedSchemaVersion, Revision,
		                                                    OutPageObjects[Idx])
		                              ? 1
		                              : 0;
	            });
	for (uint8 Ok : PageOk)
	{
		if (Ok == 0)
		{
			return false;
		}
	}
	return true;
}

bool LoadV2PartitionPages(const FV2PartitionLoadRequest& Req, TArray<TSharedPtr<FJsonObject>>& OutRows)
{
	OutRows.Reset();
	int32 Revision = 0;
	const TArray<TSharedPtr<FJsonValue>>* Parts = nullptr;
	const bool bRootValid = Req.RootObj && ReadJsonInt32(*Req.RootObj, TEXT("revision"), Revision) && Revision > 0 &&
	                        Req.RootObj->TryGetArrayField(TEXT("parts"), Parts) && Parts && !Parts->IsEmpty() &&
	                        Parts->Num() <= 384;
	if (!bRootValid)
	{
		LogConfigFallback(Req.DisplayName, TEXT("partition root missing valid revision or parts array"));
		return false;
	}
	if (TryReadCachedV2PartitionPages(Req, Revision, OutRows))
	{
		return true;
	}

	TArray<FV2PartDescriptor> TargetParts;
	TArray<TSharedPtr<FJsonObject>> PageObjects;
	const FString BaseDir = FPaths::GetPath(Req.RootFullPath);
	if (!FilterTargetV2PartDescriptors(*Parts, Req, TargetParts) ||
	    !LoadV2TargetPagesParallel(BaseDir, TargetParts, Req.ExpectedSchemaVersion, Revision, PageObjects))
	{
		LogConfigFallback(Req.DisplayName, TEXT("partition page validation failed"));
		return false;
	}

	TSet<FString> SeenRowIds;
	TArray<TSharedPtr<FJsonObject>> BuiltRows;
	for (int32 Idx = 0; Idx < TargetParts.Num(); ++Idx)
	{
		if (!PageObjects[Idx].IsValid() || !CollectV2PageRows(*PageObjects[Idx], TargetParts[Idx], SeenRowIds, BuiltRows))
		{
			LogConfigFallback(Req.DisplayName, TEXT("partition page validation failed"));
			return false;
		}
	}
	OutRows = BuiltRows;
	if (Req.bAllowCache)
	{
		FCachedV2KindRows Entry;
		Entry.SchemaVersion = Req.ExpectedSchemaVersion;
		Entry.Revision = Revision;
		Entry.Rows = MoveTemp(BuiltRows);
		FScopeLock Lock(&GetV2PartitionCacheMutex());
		GetV2PartitionCache().Add(MakeV2PartitionCacheKey(Req.RootFullPath, Req.TargetKind), MoveTemp(Entry));
	}
	return true;
}

bool ParseV2CoverRow(const FJsonObject& RowObj, FMurimBuildingShelterSpec& OutSpec)
{
	if (!RowObj.TryGetStringField(TEXT("id"), OutSpec.Id) || OutSpec.Id.IsEmpty())
	{
		return false;
	}
	const TArray<TSharedPtr<FJsonValue>>* BoxArr = nullptr;
	if (!RowObj.TryGetArrayField(TEXT("boxCm"), BoxArr) || BoxArr == nullptr || BoxArr->Num() != 6)
	{
		return false;
	}
	double V[6] = {};
	for (int32 i = 0; i < 6; ++i)
	{
		if (!(*BoxArr)[i].IsValid() || (*BoxArr)[i]->Type != EJson::Number || !(*BoxArr)[i]->TryGetNumber(V[i]) ||
		    !FMath::IsFinite(V[i]))
		{
			return false;
		}
	}
	if (V[0] > V[3] || V[1] > V[4] || V[2] > V[5] || V[5] > 6000.0)
	{
		return false;
	}
	OutSpec.MinXCm = static_cast<float>(V[0]);
	OutSpec.MinYCm = static_cast<float>(V[1]);
	OutSpec.FloorZCm = static_cast<float>(V[2]);
	OutSpec.MaxXCm = static_cast<float>(V[3]);
	OutSpec.MaxYCm = static_cast<float>(V[4]);
	OutSpec.RoofZCm = static_cast<float>(V[5]);
	return true;
}

bool LoadPartitionableRoot(const TCHAR* Filename, const FString& OverrideFullPath, FString& OutFullPath,
                           TSharedPtr<FJsonObject>& OutObj, int32& OutSchemaVersion)
{
	OutFullPath = OverrideFullPath.IsEmpty() ? UMurimConfigFileLoader::ResolveDataFilePath(Filename) : OverrideFullPath;
	const FString DisplayName = Filename;
	FString LoadWarn;
	if (!UMurimConfigFileLoader::LoadBoundedJsonFromDisk(OutFullPath, DisplayName, OutObj, LoadWarn) ||
	    !OutObj.IsValid())
	{
		LogConfigFallback(DisplayName, LoadWarn);
		return false;
	}
	OutSchemaVersion = 0;
	if (!ReadJsonInt32(*OutObj, TEXT("schemaVersion"), OutSchemaVersion) ||
	    (OutSchemaVersion != 1 && OutSchemaVersion != 2 && OutSchemaVersion != 3))
	{
		LogConfigFallback(DisplayName, TEXT("invalid or unsupported schemaVersion"));
		return false;
	}
	return true;
}

bool LoadShuangjinKindRows(const FString& OverrideFullPath, int32 MinSchemaVersion, const FString& TargetKind,
                           TArray<TSharedPtr<FJsonObject>>& OutRows)
{
	const FString FullPath = OverrideFullPath.IsEmpty()
	                             ? UMurimConfigFileLoader::ResolveDataFilePath(MurimDataFiles::ShuangjinBuildings)
	                             : OverrideFullPath;
	TSharedPtr<FJsonObject> Obj;
	FString LoadWarn;
	int32 SchemaVersion = 0;
	if (!UMurimConfigFileLoader::LoadBoundedJsonFromDisk(FullPath, MurimDataFiles::ShuangjinBuildings, Obj, LoadWarn) ||
	    !Obj.IsValid() || !ReadJsonInt32(*Obj, TEXT("schemaVersion"), SchemaVersion) ||
	    SchemaVersion < MinSchemaVersion || SchemaVersion > 3)
	{
		return false;
	}
	const FV2PartitionLoadRequest Req{FullPath,      MurimDataFiles::ShuangjinBuildings,
	                                  Obj.Get(),     SchemaVersion,
	                                  false,         OverrideFullPath.IsEmpty(),
	                                  TargetKind};
	return LoadV2PartitionPages(Req, OutRows);
}

bool LoadV2CoverSpecs(const FV2PartitionLoadRequest& Req, TArray<FMurimBuildingShelterSpec>& OutSpecs)
{
	TArray<TSharedPtr<FJsonObject>> CoverRows;
	if (!LoadV2PartitionPages(Req, CoverRows) || CoverRows.IsEmpty() ||
	    CoverRows.Num() > MurimConfigLimits::MaxCoverBoxes)
	{
		return false;
	}
	OutSpecs.Reserve(CoverRows.Num());
	for (const TSharedPtr<FJsonObject>& Row : CoverRows)
	{
		FMurimBuildingShelterSpec Spec;
		if (!Row.IsValid() || !ParseV2CoverRow(*Row, Spec))
		{
			LogConfigFallback(Req.DisplayName, TEXT("malformed v2 Cover row"));
			return false;
		}
		OutSpecs.Add(MoveTemp(Spec));
	}
	return true;
}

bool ParseV1BuildingSpecs(const FJsonObject& RootObj, const FString& DisplayName,
                          TArray<FMurimBuildingShelterSpec>& OutSpecs)
{
	const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
	if (!RootObj.TryGetArrayField(TEXT("buildings"), Arr) || Arr == nullptr || Arr->Num() <= 0)
	{
		LogConfigFallback(DisplayName, TEXT("missing buildings array"));
		return false;
	}
	OutSpecs.Reserve(Arr->Num());
	for (const TSharedPtr<FJsonValue>& Val : *Arr)
	{
		FMurimBuildingShelterSpec Spec;
		if (!ParseBuildingShelterItem(Val, DisplayName, Spec))
		{
			return false;
		}
		OutSpecs.Add(MoveTemp(Spec));
	}
	return true;
}

/** Grows the XY bounds (min X, min Y, max X, max Y) to cover every shelter. Never shrinks them. */
void GrowShelterBounds(const TArray<FMurimBuildingShelterSpec>& Shelters, FVector4f& InOutBoundsCm)
{
	float MinX = FLT_MAX, MinY = FLT_MAX, MaxX = -FLT_MAX, MaxY = -FLT_MAX;
	for (const FMurimBuildingShelterSpec& Spec : Shelters)
	{
		MinX = FMath::Min(MinX, Spec.MinXCm);
		MinY = FMath::Min(MinY, Spec.MinYCm);
		MaxX = FMath::Max(MaxX, Spec.MaxXCm);
		MaxY = FMath::Max(MaxY, Spec.MaxYCm);
	}
	if (MinX < MaxX && MinY < MaxY)
	{
		InOutBoundsCm = FVector4f(FMath::Min(InOutBoundsCm.X, MinX), FMath::Min(InOutBoundsCm.Y, MinY),
		                          FMath::Max(InOutBoundsCm.Z, MaxX), FMath::Max(InOutBoundsCm.W, MaxY));
	}
}
} // namespace

bool UMurimConfigFileLoader::LoadShuangjinBuildingsConfig(TArray<FMurimBuildingShelterSpec>& OutBuildings,
                                                          FVector4f& OutShelterBoundsMinMaxCm,
                                                          const FString& OverrideFullPath)
{
	OutBuildings.Reset();
	OutShelterBoundsMinMaxCm = FVector4f(-26400.0f, -28800.0f, 24800.0f, 28800.0f);

	const FString DisplayName = MurimDataFiles::ShuangjinBuildings;
	FString FullPath;
	TSharedPtr<FJsonObject> Obj;
	int32 SchemaVersion = 0;
	if (!LoadPartitionableRoot(MurimDataFiles::ShuangjinBuildings, OverrideFullPath, FullPath, Obj, SchemaVersion))
	{
		return false;
	}

	const FV2PartitionLoadRequest Req{FullPath,
	                                  DisplayName,
	                                  Obj.Get(),
	                                  SchemaVersion,
	                                  /*bIsDoorsRoot=*/false,
	                                  OverrideFullPath.IsEmpty(),
	                                  TEXT("Cover")};
	TArray<FMurimBuildingShelterSpec> Parsed;
	const bool bParsed =
	    SchemaVersion >= 2 ? LoadV2CoverSpecs(Req, Parsed) : ParseV1BuildingSpecs(*Obj, DisplayName, Parsed);
	if (!bParsed)
	{
		return false;
	}
	OutBuildings = MoveTemp(Parsed);
	GrowShelterBounds(OutBuildings, OutShelterBoundsMinMaxCm);
	return true;
}

namespace
{
bool ParseAirLinkPoint3(const TSharedPtr<FJsonValue>& PtVal, FVector& OutPoint)
{
	const TArray<TSharedPtr<FJsonValue>>* Coords = nullptr;
	if (!PtVal.IsValid() || !PtVal->TryGetArray(Coords) || Coords == nullptr || Coords->Num() != 3)
	{
		return false;
	}
	double V[3] = {};
	for (int32 i = 0; i < 3; ++i)
	{
		if (!(*Coords)[i].IsValid() || (*Coords)[i]->Type != EJson::Number || !(*Coords)[i]->TryGetNumber(V[i]) ||
		    !FMath::IsFinite(V[i]))
		{
			return false;
		}
	}
	OutPoint = FVector(V[0], V[1], V[2]);
	return true;
}

bool ParseV2AirLinkRow(const FJsonObject& Row, FMurimAirLinkSpec& OutSpec)
{
	const TArray<TSharedPtr<FJsonValue>>* PtsArr = nullptr;
	if (!Row.TryGetStringField(TEXT("id"), OutSpec.Id) || OutSpec.Id.IsEmpty() ||
	    !Row.TryGetArrayField(TEXT("pointsCm"), PtsArr) || PtsArr == nullptr || PtsArr->Num() < 2 || PtsArr->Num() > 64)
	{
		return false;
	}
	Row.TryGetStringField(TEXT("from"), OutSpec.FromNode);
	Row.TryGetStringField(TEXT("to"), OutSpec.ToNode);
	OutSpec.PointsCm.Reserve(PtsArr->Num());
	for (const TSharedPtr<FJsonValue>& PtVal : *PtsArr)
	{
		FVector Pt;
		if (!ParseAirLinkPoint3(PtVal, Pt))
		{
			return false;
		}
		OutSpec.PointsCm.Add(Pt);
	}
	return true;
}
} // namespace

bool UMurimConfigFileLoader::LoadShuangjinAirLinks(TArray<FMurimAirLinkSpec>& OutAirLinks,
                                                   const FString& OverrideFullPath)
{
	OutAirLinks.Reset();

	TArray<TSharedPtr<FJsonObject>> LinkRows;
	if (!LoadShuangjinKindRows(OverrideFullPath, 2, TEXT("Links"), LinkRows))
	{
		return false;
	}

	TArray<FMurimAirLinkSpec> Parsed;
	for (const TSharedPtr<FJsonObject>& Row : LinkRows)
	{
		FString Kind;
		if (!Row.IsValid() || !Row->TryGetStringField(TEXT("kind"), Kind) ||
		    !Kind.Equals(TEXT("air"), ESearchCase::IgnoreCase))
		{
			continue;
		}
		FMurimAirLinkSpec Spec;
		if (!ParseV2AirLinkRow(*Row, Spec))
		{
			return false;
		}
		Parsed.Add(MoveTemp(Spec));
	}

	Parsed.Sort([](const FMurimAirLinkSpec& A, const FMurimAirLinkSpec& B) { return A.Id < B.Id; });
	OutAirLinks = MoveTemp(Parsed);
	return !OutAirLinks.IsEmpty();
}

namespace
{
bool ParseV2DoorRow(const TSharedPtr<FJsonObject>& Row, const FString& DisplayName, const FMurimDoorConfig& Defaults,
                    FMurimDoorInstanceSpec& OutSpec)
{
	const TSharedPtr<FJsonValue> AsVal = MakeShared<FJsonValueObject>(Row);
	if (!ParseDoorInstanceItem(AsVal, DisplayName, Defaults, OutSpec))
	{
		return false;
	}
	if (!Row->HasField(TEXT("hingeSign")))
	{
		return true;
	}
	// The shared parser rounds any sign to +1 or -1. A v2 row must state one of the two exactly.
	int32 Hinge = 1;
	if (!ReadJsonInt32(*Row, TEXT("hingeSign"), Hinge) || (Hinge != 1 && Hinge != -1))
	{
		LogConfigFallback(DisplayName, TEXT("v2 door hingeSign must be +1 or -1"));
		return false;
	}
	OutSpec.HingeSign = Hinge;
	return true;
}

bool LoadV2DoorSpecs(const FV2PartitionLoadRequest& Req, TArray<FMurimDoorInstanceSpec>& OutSpecs)
{
	TArray<TSharedPtr<FJsonObject>> DoorRows;
	if (!LoadV2PartitionPages(Req, DoorRows) || DoorRows.Num() < 1 || DoorRows.Num() > 1024)
	{
		return false;
	}
	const FMurimDoorConfig Defaults;
	OutSpecs.Reserve(DoorRows.Num());
	for (const TSharedPtr<FJsonObject>& Row : DoorRows)
	{
		FMurimDoorInstanceSpec Spec;
		if (!ParseV2DoorRow(Row, Req.DisplayName, Defaults, Spec))
		{
			return false;
		}
		OutSpecs.Add(MoveTemp(Spec));
	}
	return true;
}

bool ParseV1DoorSpecs(const FJsonObject& RootObj, const FString& DisplayName, TArray<FMurimDoorInstanceSpec>& OutSpecs)
{
	const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
	if (!RootObj.TryGetArrayField(TEXT("doors"), Arr) || Arr == nullptr || Arr->Num() <= 0)
	{
		LogConfigFallback(DisplayName, TEXT("missing doors array"));
		return false;
	}
	const FMurimDoorConfig Defaults;
	OutSpecs.Reserve(Arr->Num());
	for (const TSharedPtr<FJsonValue>& Val : *Arr)
	{
		FMurimDoorInstanceSpec Spec;
		if (!ParseDoorInstanceItem(Val, DisplayName, Defaults, Spec))
		{
			return false;
		}
		OutSpecs.Add(MoveTemp(Spec));
	}
	return true;
}
} // namespace

bool UMurimConfigFileLoader::LoadShuangjinDoorsConfig(TArray<FMurimDoorInstanceSpec>& OutDoors,
                                                      const FString& OverrideFullPath)
{
	OutDoors.Reset();

	const FString DisplayName = MurimDataFiles::ShuangjinDoors;
	FString FullPath;
	TSharedPtr<FJsonObject> Obj;
	int32 SchemaVersion = 0;
	if (!LoadPartitionableRoot(MurimDataFiles::ShuangjinDoors, OverrideFullPath, FullPath, Obj, SchemaVersion))
	{
		return false;
	}

	const FV2PartitionLoadRequest Req{FullPath,
	                                  DisplayName,
	                                  Obj.Get(),
	                                  SchemaVersion,
	                                  /*bIsDoorsRoot=*/true,
	                                  OverrideFullPath.IsEmpty(),
	                                  TEXT("Doors")};
	TArray<FMurimDoorInstanceSpec> Parsed;
	const bool bParsed =
	    SchemaVersion >= 2 ? LoadV2DoorSpecs(Req, Parsed) : ParseV1DoorSpecs(*Obj, DisplayName, Parsed);
	if (!bParsed)
	{
		return false;
	}
	OutDoors = MoveTemp(Parsed);
	return true;
}

namespace
{
template <int32 Count> bool ReadJsonFixedDoubles(const FJsonObject& Obj, const TCHAR* Key, double (&OutValues)[Count])
{
	const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
	if (!Obj.TryGetArrayField(Key, Arr) || Arr == nullptr || Arr->Num() != Count)
	{
		return false;
	}
	for (int32 i = 0; i < Count; ++i)
	{
		double V = 0.0;
		if (!(*Arr)[i].IsValid() || (*Arr)[i]->Type != EJson::Number || !(*Arr)[i]->TryGetNumber(V) ||
		    !FMath::IsFinite(V))
		{
			return false;
		}
		OutValues[i] = V;
	}
	return true;
}

bool PopulateMotionConfig(const FJsonObject& Obj, FMurimMotionConfig& OutConfig)
{
	return ReadJsonInt32(Obj, TEXT("schemaVersion"), OutConfig.SchemaVersion) &&
	       ReadJsonDouble(Obj, TEXT("cycleSec"), OutConfig.CycleSec) &&
	       ReadJsonFixedDoubles(Obj, TEXT("wavePeriodsSec"), OutConfig.WavePeriodsSec) &&
	       ReadJsonFixedDoubles(Obj, TEXT("waveWeights"), OutConfig.WaveWeights) &&
	       ReadJsonFixedDoubles(Obj, TEXT("speedCmSec"), OutConfig.SpeedCmSec) &&
	       ReadJsonFixedDoubles(Obj, TEXT("amplitudeCm"), OutConfig.AmplitudeCm) &&
	       ReadJsonFixedDoubles(Obj, TEXT("gustLagSec"), OutConfig.GustLagSec) &&
	       ReadJsonDouble(Obj, TEXT("ropeSagCm"), OutConfig.RopeSagCm) &&
	       ReadJsonDouble(Obj, TEXT("runoffDecaySec"), OutConfig.RunoffDecaySec);
}
} // namespace

bool UMurimConfigFileLoader::LoadShuangjinMotionConfig(FMurimMotionConfig& OutConfig, const FString& OverrideFullPath)
{
	OutConfig = FMurimMotionConfig{};
	TSharedPtr<FJsonObject> Obj;
	FString DisplayName;
	if (!LoadAndCheckSchema(MurimDataFiles::ShuangjinMotion, OverrideFullPath, Obj, DisplayName))
	{
		return false;
	}

	FMurimMotionConfig Parsed;
	if (!PopulateMotionConfig(*Obj, Parsed))
	{
		LogConfigFallback(DisplayName, TEXT("missing or non-finite ShuangjinMotion field"));
		return false;
	}

	const FMurimConfigValidationResult ValRes = FMurimMotionModel::ValidateConfig(Parsed);
	if (!ValRes.bValid)
	{
		const FString Reason =
		    ValRes.Warnings.IsEmpty() ? FString(TEXT("invalid ShuangjinMotion")) : ValRes.Warnings[0];
		LogConfigFallback(DisplayName, Reason);
		OutConfig = FMurimMotionConfig{};
		return false;
	}
	OutConfig = Parsed;
	return true;
}

namespace
{
bool ParseNamedJsonPoint3(const FJsonObject& Row, const TCHAR* Key, FVector& OutPt)
{
	FMurimVec3 Vec;
	if (!ReadJsonVec3(Row, Key, Vec))
	{
		return false;
	}
	OutPt = FVector(Vec.X, Vec.Y, Vec.Z);
	return true;
}
} // namespace

bool UMurimConfigFileLoader::LoadShuangjinOpenStorefrontBuildingIds(TSet<FString>& OutBuildingIds,
                                                                    const FString& OverrideFullPath)
{
	OutBuildingIds.Reset();
	TArray<TSharedPtr<FJsonObject>> LotRows;
	if (!LoadShuangjinKindRows(OverrideFullPath, 2, TEXT("Lots"), LotRows))
	{
		return false;
	}
	for (const TSharedPtr<FJsonObject>& Row : LotRows)
	{
		FString LotId, ApertureKind;
		if (Row.IsValid() && Row->TryGetStringField(TEXT("id"), LotId) && !LotId.IsEmpty() &&
		    Row->TryGetStringField(TEXT("apertureKind"), ApertureKind) &&
		    ApertureKind.Equals(TEXT("OpenStorefront"), ESearchCase::IgnoreCase))
		{
			OutBuildingIds.Add(LotId);
		}
	}
	return true;
}

bool UMurimConfigFileLoader::LoadShuangjinConnectivesConfig(TArray<FMurimConnectiveSpec>& OutConnectives,
                                                            const FString& OverrideFullPath)
{
	OutConnectives.Reset();
	TArray<TSharedPtr<FJsonObject>> Rows;
	if (!LoadShuangjinKindRows(OverrideFullPath, 3, TEXT("Connectives"), Rows))
	{
		return false;
	}
	OutConnectives.Reserve(Rows.Num());
	for (const TSharedPtr<FJsonObject>& Row : Rows)
	{
		FMurimConnectiveSpec Spec;
		FString DistrictStr;
		double Yaw = 0.0;
		if (!Row.IsValid() || !Row->TryGetStringField(TEXT("id"), Spec.Id) || Spec.Id.IsEmpty() ||
		    !Row->TryGetStringField(TEXT("districtId"), DistrictStr) ||
		    !ParseDistrictIdString(DistrictStr, Spec.District) ||
		    !Row->TryGetStringField(TEXT("design"), Spec.Design) || Spec.Design.IsEmpty() ||
		    !Row->TryGetStringField(TEXT("subfamily"), Spec.Subfamily) || Spec.Subfamily.IsEmpty() ||
		    !ParseNamedJsonPoint3(*Row, TEXT("centerCm"), Spec.LocationCm) ||
		    !ReadJsonDouble(*Row, TEXT("yawDeg"), Yaw) ||
		    !ReadJsonInt32(*Row, TEXT("headroomClearCm"), Spec.HeadroomClearCm))
		{
			OutConnectives.Reset();
			return false;
		}
		Spec.YawDeg = static_cast<float>(Yaw);
		OutConnectives.Add(MoveTemp(Spec));
	}
	return !OutConnectives.IsEmpty();
}

namespace
{
bool ParseV3StallRow(const FJsonObject& Row, FMurimStallSpec& OutSpec)
{
	FString DistrictStr;
	double Yaw = 0.0;
	if (!Row.TryGetStringField(TEXT("id"), OutSpec.Id) || OutSpec.Id.IsEmpty() ||
	    !Row.TryGetStringField(TEXT("districtId"), DistrictStr) ||
	    !ParseDistrictIdString(DistrictStr, OutSpec.District) || !Row.TryGetStringField(TEXT("hubId"), OutSpec.HubId) ||
	    OutSpec.HubId.IsEmpty() || !Row.TryGetStringField(TEXT("design"), OutSpec.Design) || OutSpec.Design.IsEmpty() ||
	    !ParseNamedJsonPoint3(Row, TEXT("centerCm"), OutSpec.LocationCm) || !ReadJsonDouble(Row, TEXT("yawDeg"), Yaw) ||
	    !Row.TryGetBoolField(TEXT("steamSource"), OutSpec.bSteamSource) ||
	    !ReadJsonInt32(Row, TEXT("walkLaneClearCm"), OutSpec.WalkLaneClearCm))
	{
		return false;
	}
	OutSpec.YawDeg = static_cast<float>(Yaw);
	return true;
}
} // namespace

bool UMurimConfigFileLoader::LoadShuangjinStallsConfig(TArray<FMurimStallSpec>& OutStalls,
                                                       const FString& OverrideFullPath)
{
	OutStalls.Reset();
	TArray<TSharedPtr<FJsonObject>> Rows;
	if (!LoadShuangjinKindRows(OverrideFullPath, 3, TEXT("Stalls"), Rows))
	{
		return false;
	}
	OutStalls.Reserve(Rows.Num());
	for (const TSharedPtr<FJsonObject>& Row : Rows)
	{
		FMurimStallSpec Spec;
		if (!Row.IsValid() || !ParseV3StallRow(*Row, Spec))
		{
			OutStalls.Reset();
			return false;
		}
		OutStalls.Add(MoveTemp(Spec));
	}
	return !OutStalls.IsEmpty();
}

namespace
{
bool ParseCrossingsLot(const FJsonObject& Row, FMurimCrossingsLot& OutLot)
{
	FString DistrictStr, Kind;
	FVector Center = FVector::ZeroVector;
	const TArray<TSharedPtr<FJsonValue>>* Corners = nullptr;
	const TArray<TSharedPtr<FJsonValue>>* Corner = nullptr;
	if (!Row.TryGetStringField(TEXT("id"), OutLot.Id) || OutLot.Id.IsEmpty() ||
	    !Row.TryGetStringField(TEXT("districtId"), DistrictStr) || !ParseDistrictIdString(DistrictStr, OutLot.District) ||
	    !Row.TryGetStringField(TEXT("kind"), Kind) || !ParseNamedJsonPoint3(Row, TEXT("centerCm"), Center) ||
	    !ReadJsonDouble(Row, TEXT("yawDeg"), OutLot.YawDeg) || !ReadJsonInt32(Row, TEXT("storeys"), OutLot.Storeys) ||
	    !Row.TryGetArrayField(TEXT("footprintCm"), Corners) || Corners->Num() != 4 ||
	    !(*Corners)[2]->TryGetArray(Corner) || Corner->Num() != 2)
	{
		return false;
	}
	OutLot.bLandmark = Kind == TEXT("Landmark");
	OutLot.bOpenAir = Kind == TEXT("OpenAir");
	OutLot.CenterXCm = Center.X;
	OutLot.CenterYCm = Center.Y;
	OutLot.FloorZCm = Center.Z;
	return (*Corner)[0]->TryGetNumber(OutLot.HalfWidthCm) && (*Corner)[1]->TryGetNumber(OutLot.HalfDepthCm);
}
} // namespace

bool UMurimConfigFileLoader::LoadCrossingsLots(TArray<FMurimCrossingsLot>& OutLots, const FString& OverrideFullPath)
{
	OutLots.Reset();
	TArray<TSharedPtr<FJsonObject>> Rows;
	if (!LoadShuangjinKindRows(OverrideFullPath, 3, TEXT("Lots"), Rows))
	{
		return false;
	}
	OutLots.Reserve(Rows.Num());
	for (const TSharedPtr<FJsonObject>& Row : Rows)
	{
		FMurimCrossingsLot Lot;
		if (!Row.IsValid() || !ParseCrossingsLot(*Row, Lot))
		{
			OutLots.Reset();
			return false;
		}
		OutLots.Add(MoveTemp(Lot));
	}
	return !OutLots.IsEmpty();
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
