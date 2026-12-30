#pragma once

#include "CoreMinimal.h"
#include "Logging/LogMacros.h"

MURIMGAME_API DECLARE_LOG_CATEGORY_EXTERN(LogMurimGame, Log, All);

namespace MurimConfigLimits
{
inline constexpr int64 MaxJsonFileBytes = 65536;
inline constexpr int32 MinViewportWidth = 1280;
inline constexpr int32 MinViewportHeight = 720;
inline constexpr double MaxVfxVisualSpeed = 2.5;
inline constexpr int32 MaxShadowCastingUrbanLights = 32;
inline constexpr int32 MaxLowTierInteriorFillLights = 24;
inline constexpr int32 ExpectedStandingBuildings = 463;
inline constexpr int32 ExpectedOpenStorefronts = 186;
inline constexpr int32 ExpectedWorkingDoors = 441;
inline constexpr int32 ExpectedConnectives = 131;
inline constexpr int32 ExpectedUniqueConnectiveDesigns = 68;
inline constexpr int32 ExpectedStalls = 290;
inline constexpr int32 ExpectedBerths = 84;
inline constexpr int32 ExpectedScenes = 250;
inline constexpr int32 ExpectedCoverBoxes = 511;
inline constexpr int32 ExpectedMotionCategories = 16;
inline constexpr int32 MaxBatchedDistrictLocalVfx = 48;
inline constexpr int32 MaxCoverBoxes = 4096;
inline constexpr int32 ShelterGridCols = 64;
inline constexpr int32 ShelterGridRows = 72;
inline constexpr int32 ShelterGridPrefixCount = 4609;
inline constexpr int32 ShelterGridMaxCandidatesPerCell = 32;
} // namespace MurimConfigLimits

namespace MurimAssetPaths
{
inline constexpr const TCHAR* MpcWorldState = TEXT("/Game/Core/MPC_MurimWorldState.MPC_MurimWorldState");
inline constexpr const TCHAR* MpcSJMotion = TEXT("/Game/Core/MPC_SJMotion.MPC_SJMotion");
inline constexpr const TCHAR* HomeValleyMap = TEXT("/Game/Maps/L_HomeValley");
inline constexpr const TCHAR* ShuangjinMap = TEXT("/Game/Maps/L_Shuangjin");
inline constexpr const TCHAR* CrossingsMap = TEXT("/Game/Maps/L_ShuangjinCrossings");
inline constexpr const TCHAR* CrossingsDetailSublevel = TEXT("/Game/Maps/L_ShuangjinCrossings_Detail");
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
inline constexpr const TCHAR* SJFloatersVfx = TEXT("/Game/Environment/Shuangjin/Motion/NS_SJ_Floaters.NS_SJ_Floaters");
inline constexpr const TCHAR* SJChimneyVfx = TEXT("/Game/Environment/Shuangjin/Motion/NS_SJ_Chimney.NS_SJ_Chimney");
inline constexpr const TCHAR* SJCookingVfx = TEXT("/Game/Environment/Shuangjin/Motion/NS_SJ_Cooking.NS_SJ_Cooking");
inline constexpr const TCHAR* SJIncenseVfx = TEXT("/Game/Environment/Shuangjin/Motion/NS_SJ_Incense.NS_SJ_Incense");
inline constexpr const TCHAR* SJDustVfx = TEXT("/Game/Environment/Shuangjin/Motion/NS_SJ_Dust.NS_SJ_Dust");
inline constexpr const TCHAR* SJDripVfx = TEXT("/Game/Environment/Shuangjin/Motion/NS_SJ_Drip.NS_SJ_Drip");
inline constexpr const TCHAR* SJDrainVfx = TEXT("/Game/Environment/Shuangjin/Motion/NS_SJ_Drain.NS_SJ_Drain");
inline constexpr const TCHAR* CrossingsBankRunoff =
    TEXT("/Game/VFX/Crossings/NS_CrossingsBankRunoff.NS_CrossingsBankRunoff");
inline constexpr const TCHAR* SJSplashVfx = TEXT("/Game/Environment/Shuangjin/Motion/NS_SJ_Splash.NS_SJ_Splash");
inline constexpr const TCHAR* FoliageDeciduousMi =
    TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Deciduous.MI_Foliage_Deciduous");
inline constexpr const TCHAR* FoliageWillowMi =
    TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Willow.MI_Foliage_Willow");
inline constexpr const TCHAR* FoliageBambooMi =
    TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Bamboo.MI_Foliage_Bamboo");
} // namespace MurimAssetPaths

namespace MurimDataFiles
{
inline constexpr const TCHAR* ClockConfig = TEXT("ClockConfig.json");
inline constexpr const TCHAR* WeatherConfig = TEXT("WeatherConfig.json");
inline constexpr const TCHAR* GhostCameraConfig = TEXT("GhostCameraConfig.json");
inline constexpr const TCHAR* ShuangjinBounds = TEXT("ShuangjinBounds.json");
inline constexpr const TCHAR* ShuangjinDistricts = TEXT("ShuangjinDistricts.json");
inline constexpr const TCHAR* ShuangjinBuildings = TEXT("ShuangjinBuildings.json");
inline constexpr const TCHAR* ShuangjinDoors = TEXT("ShuangjinDoors.json");
inline constexpr const TCHAR* ShuangjinMotion = TEXT("ShuangjinMotion.json");
inline constexpr const TCHAR* UiThemeConfig = TEXT("UIThemeConfig.json");
inline constexpr const TCHAR* Atmosphere = TEXT("Atmosphere.json");
inline constexpr const TCHAR* HeroMovement = TEXT("HeroMovement.json");
inline constexpr const TCHAR* HeroCamera = TEXT("HeroCamera.json");
inline constexpr const TCHAR* HeroAnimation = TEXT("HeroAnimation.json");
inline constexpr const TCHAR* Residents = TEXT("Residents.json");
inline constexpr const TCHAR* ResidentMoves = TEXT("ResidentMoves.json");
inline constexpr const TCHAR* Cultivation = TEXT("Cultivation.json");
inline constexpr const TCHAR* CrossingsFolder = TEXT("Crossings");
inline constexpr const TCHAR* PopulationFolder = TEXT("Population");
} // namespace MurimDataFiles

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
} // namespace MurimMpcParams

namespace MurimSJMotionMpcParams
{
inline const FName PhaseSec(TEXT("PhaseSec"));
inline const FName Runoff01(TEXT("Runoff01"));
inline const FName Gust012(TEXT("Gust012")); // w is 1 on Low in the city, for materials that stand in for Lumen
inline const FName WaveParams(TEXT("WaveParams"));
inline const FName Speed0(TEXT("Speed0"));
inline const FName Speed1(TEXT("Speed1"));
inline const FName Amp0(TEXT("Amp0"));
inline const FName Amp1(TEXT("Amp1"));
} // namespace MurimSJMotionMpcParams

namespace MurimNiagaraParams
{
inline const FName SpawnRateScale(TEXT("User.SpawnRateScale"));
inline const FName WindVector(TEXT("User.WindVector"));
inline const FName SimulationSpeed(TEXT("User.SimulationSpeed"));
inline const FName ShelterRoofBoxes(TEXT("User.ShelterRoofBoxes"));
inline const FName ShelterCells(TEXT("User.ShelterCells"));
inline const FName ShelterIndices(TEXT("User.ShelterIndices"));
inline const FName SourceCenter(TEXT("User.SourceCenter"));
inline const FName SourceExtent(TEXT("User.SourceExtent"));
inline const FName SourceLocations(TEXT("User.SourceLocations"));
inline const FName SourceExtents(TEXT("User.SourceExtents"));
inline const FName UrbanLightWeight(TEXT("User.UrbanLightWeight"));
} // namespace MurimNiagaraParams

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
inline const FName WindowLight(TEXT("MurimWindowLight"));
inline const FName LowTierInteriorFill(TEXT("MurimLowTierInteriorFill"));
inline const FName Berth(TEXT("MurimBerth"));
inline const FName FairWeather(TEXT("MurimFairWeather"));
inline const FName DoorLeaf(TEXT("MurimDoorLeaf"));
inline const FName OpenStorefront(TEXT("OpenStorefront"));
inline const FName ResidentBody(TEXT("MurimResidentBody"));
} // namespace MurimSceneTags

namespace MurimInputConstants
{
inline constexpr int32 LiveCityPriority = 0;
inline constexpr int32 ModalUiPriority = 10;
} // namespace MurimInputConstants
