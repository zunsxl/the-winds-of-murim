#pragma once

#include "CoreMinimal.h"
#include "Logging/LogMacros.h"

DECLARE_LOG_CATEGORY_EXTERN(LogMurimGame, Log, All);

namespace MurimConfigLimits
{
	inline constexpr int64 MaxJsonFileBytes = 65536;
	inline constexpr int32 MinViewportWidth = 1280;
	inline constexpr int32 MinViewportHeight = 720;
	inline constexpr double MaxVfxVisualSpeed = 2.5;
	inline constexpr int32 MaxShadowCastingUrbanLights = 32;
	inline constexpr int32 MaxLowTierInteriorFillLights = 24;
	inline constexpr int32 ExpectedStandingBuildingBoxes = 45;
	inline constexpr int32 ShelterRoofBoxFloat4Count = 90;
}

namespace MurimAssetPaths
{
	inline constexpr const TCHAR* MpcWorldState = TEXT("/Game/Core/MPC_MurimWorldState.MPC_MurimWorldState");
	inline constexpr const TCHAR* HomeValleyMap = TEXT("/Game/Maps/L_HomeValley");
	inline constexpr const TCHAR* ShuangjinMap = TEXT("/Game/Maps/L_Shuangjin");
	inline constexpr const TCHAR* ValleyMistVfx = TEXT("/Game/VFX/NS_ValleyMist.NS_ValleyMist");
	inline constexpr const TCHAR* RainVfx = TEXT("/Game/VFX/NS_RainPrecipitation.NS_RainPrecipitation");
	inline constexpr const TCHAR* SnowVfx = TEXT("/Game/VFX/NS_SnowPrecipitation.NS_SnowPrecipitation");
	inline constexpr const TCHAR* AutumnLeavesVfx = TEXT("/Game/VFX/NS_AutumnLeaves.NS_AutumnLeaves");
	inline constexpr const TCHAR* BlossomPetalsVfx = TEXT("/Game/VFX/NS_SpringBlossomPetals.NS_SpringBlossomPetals");
	inline constexpr const TCHAR* SunlitMotesVfx = TEXT("/Game/VFX/NS_SunlitMotes.NS_SunlitMotes");
	inline constexpr const TCHAR* FirefliesVfx = TEXT("/Game/VFX/NS_Fireflies.NS_Fireflies");
	inline constexpr const TCHAR* WindGustVfx = TEXT("/Game/VFX/NS_WindGustStreaks.NS_WindGustStreaks");
	inline constexpr const TCHAR* HearthFlameVfx = TEXT("/Game/VFX/NS_HearthFlame.NS_HearthFlame");
	inline constexpr const TCHAR* BeaconFlameVfx = TEXT("/Game/VFX/NS_BeaconFlame.NS_BeaconFlame");
	inline constexpr const TCHAR* FoliageDeciduousMi =
	    TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Deciduous.MI_Foliage_Deciduous");
	inline constexpr const TCHAR* FoliageWillowMi =
	    TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Willow.MI_Foliage_Willow");
	inline constexpr const TCHAR* FoliageBambooMi =
	    TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Bamboo.MI_Foliage_Bamboo");
}

namespace MurimDataFiles
{
	inline constexpr const TCHAR* ClockConfig = TEXT("ClockConfig.json");
	inline constexpr const TCHAR* WeatherConfig = TEXT("WeatherConfig.json");
	inline constexpr const TCHAR* GhostCameraConfig = TEXT("GhostCameraConfig.json");
	inline constexpr const TCHAR* ShuangjinBounds = TEXT("ShuangjinBounds.json");
	inline constexpr const TCHAR* ShuangjinDistricts = TEXT("ShuangjinDistricts.json");
	inline constexpr const TCHAR* ShuangjinBuildings = TEXT("ShuangjinBuildings.json");
	inline constexpr const TCHAR* ShuangjinDoors = TEXT("ShuangjinDoors.json");
	inline constexpr const TCHAR* UiThemeConfig = TEXT("UIThemeConfig.json");
}

namespace MurimMpcParams
{
	// 26 Scalar parameters (25 from v0.1.6 + UrbanLightWeight #26)
	inline const FName TimeOfDay01(TEXT("TimeOfDay01"));
	inline const FName SeasonIndex(TEXT("SeasonIndex"));
	inline const FName SeasonProgress(TEXT("SeasonProgress"));
	inline const FName Wetness(TEXT("Wetness"));
	inline const FName SnowCover(TEXT("SnowCover"));
	inline const FName FrostLevel(TEXT("FrostLevel"));
	inline const FName MistDensity(TEXT("MistDensity"));
	inline const FName CloudCoverage(TEXT("CloudCoverage"));
	inline const FName WindStrength(TEXT("WindStrength"));
	inline const FName WindTime(TEXT("WindTime"));
	inline const FName DeciduousBareness(TEXT("DeciduousBareness"));
	inline const FName SpringBlossomWeight(TEXT("SpringBlossomWeight"));
	inline const FName RainIntensity(TEXT("RainIntensity"));
	inline const FName SnowIntensity(TEXT("SnowIntensity"));
	inline const FName AutumnLeafFallActive(TEXT("AutumnLeafFallActive"));
	inline const FName SimulationPaused(TEXT("SimulationPaused"));
	inline const FName PuddleFill(TEXT("PuddleFill"));
	inline const FName MorningMistWeight(TEXT("MorningMistWeight"));
	inline const FName SunbeamIntensity(TEXT("SunbeamIntensity"));
	inline const FName WarmFloraActivity(TEXT("WarmFloraActivity"));
	inline const FName WarmFloraYellowing(TEXT("WarmFloraYellowing"));
	inline const FName BlossomPetalWeight(TEXT("BlossomPetalWeight"));
	inline const FName SunlitMoteWeight(TEXT("SunlitMoteWeight"));
	inline const FName FireflyWeight(TEXT("FireflyWeight"));
	inline const FName WindGustStrength(TEXT("WindGustStrength"));
	inline const FName UrbanLightWeight(TEXT("UrbanLightWeight"));

	// 5 Vector parameters (4 from v0.1.6 + ShelterBoundsMinMax #5)
	inline const FName WindDirection(TEXT("WindDirection"));
	inline const FName SunDirection(TEXT("SunDirection"));
	inline const FName MoonDirection(TEXT("MoonDirection"));
	inline const FName SeasonalFoliageTint(TEXT("SeasonalFoliageTint"));
	inline const FName ShelterBoundsMinMax(TEXT("ShelterBoundsMinMax"));
}

namespace MurimNiagaraParams
{
	inline const FName SpawnRateScale(TEXT("User.SpawnRateScale"));
	inline const FName WindVector(TEXT("User.WindVector"));
	inline const FName SimulationSpeed(TEXT("User.SimulationSpeed"));
	inline const FName ShelterRoofBoxes(TEXT("User.ShelterRoofBoxes"));
	inline const FName UrbanLightWeight(TEXT("User.UrbanLightWeight"));
}

namespace MurimSceneTags
{
	inline const FName SunLight(TEXT("MurimSun"));
	inline const FName MoonLight(TEXT("MurimMoon"));
	inline const FName HeightFog(TEXT("MurimHeightFog"));
	inline const FName LocalFog(TEXT("MurimLocalFog"));
	inline const FName ValleyMistVfx(TEXT("MurimValleyMist"));
	inline const FName RainVfx(TEXT("MurimRainVfx"));
	inline const FName SnowVfx(TEXT("MurimSnowVfx"));
	inline const FName AutumnLeavesVfx(TEXT("MurimAutumnLeavesVfx"));
	inline const FName BlossomPetalsVfx(TEXT("MurimBlossomPetalsVfx"));
	inline const FName SunlitMotesVfx(TEXT("MurimSunlitMotesVfx"));
	inline const FName FirefliesVfx(TEXT("MurimFirefliesVfx"));
	inline const FName WindGustVfx(TEXT("MurimWindGustVfx"));
	inline const FName HearthFlameVfx(TEXT("MurimHearthFlameVfx"));
	inline const FName BeaconFlameVfx(TEXT("MurimBeaconFlameVfx"));
	inline const FName CanopyShafts(TEXT("MurimCanopyShafts"));
	inline const FName UrbanLight(TEXT("MurimUrbanLight"));
	inline const FName LowTierInteriorFill(TEXT("MurimLowTierInteriorFill"));
}

namespace MurimInputConstants
{
	inline constexpr int32 LiveCityPriority = 0;
	inline constexpr int32 ModalUiPriority = 10;
}
