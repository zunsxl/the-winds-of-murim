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
}

namespace MurimAssetPaths
{
	inline constexpr const TCHAR* MpcWorldState = TEXT("/Game/Core/MPC_MurimWorldState.MPC_MurimWorldState");
	inline constexpr const TCHAR* HomeValleyMap = TEXT("/Game/Maps/L_HomeValley");
	inline constexpr const TCHAR* ValleyMistVfx = TEXT("/Game/VFX/NS_ValleyMist.NS_ValleyMist");
	inline constexpr const TCHAR* RainVfx = TEXT("/Game/VFX/NS_RainPrecipitation.NS_RainPrecipitation");
	inline constexpr const TCHAR* SnowVfx = TEXT("/Game/VFX/NS_SnowPrecipitation.NS_SnowPrecipitation");
	inline constexpr const TCHAR* AutumnLeavesVfx = TEXT("/Game/VFX/NS_AutumnLeaves.NS_AutumnLeaves");
	inline constexpr const TCHAR* SpringPetalsVfx = TEXT("/Game/VFX/NS_SpringPetals.NS_SpringPetals");
	inline constexpr const TCHAR* WindGustsVfx = TEXT("/Game/VFX/NS_WindGusts.NS_WindGusts");
	inline constexpr const TCHAR* FirefliesVfx = TEXT("/Game/VFX/NS_DuskFireflies.NS_DuskFireflies");
}

namespace MurimDataFiles
{
	inline constexpr const TCHAR* ClockConfig = TEXT("ClockConfig.json");
	inline constexpr const TCHAR* WeatherConfig = TEXT("WeatherConfig.json");
	inline constexpr const TCHAR* CameraConfig = TEXT("CameraConfig.json");
	inline constexpr const TCHAR* ValleyBounds = TEXT("ValleyBounds.json");
	inline constexpr const TCHAR* UiThemeConfig = TEXT("UIThemeConfig.json");
}

namespace MurimMpcParams
{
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

	inline const FName WindDirection(TEXT("WindDirection"));
	inline const FName SunDirection(TEXT("SunDirection"));
	inline const FName MoonDirection(TEXT("MoonDirection"));
	inline const FName SeasonalFoliageTint(TEXT("SeasonalFoliageTint"));
}

namespace MurimNiagaraParams
{
	inline const FName SpawnRateScale(TEXT("User.SpawnRateScale"));
	inline const FName WindVector(TEXT("User.WindVector"));
	inline const FName SimulationSpeed(TEXT("User.SimulationSpeed"));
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
	inline const FName SpringPetalsVfx(TEXT("MurimSpringPetalsVfx"));
	inline const FName WindGustsVfx(TEXT("MurimWindGustsVfx"));
	inline const FName FirefliesVfx(TEXT("MurimFirefliesVfx"));
}

namespace MurimInputConstants
{
	inline constexpr int32 LiveValleyPriority = 0;
	inline constexpr int32 ModalUiPriority = 10;
}
