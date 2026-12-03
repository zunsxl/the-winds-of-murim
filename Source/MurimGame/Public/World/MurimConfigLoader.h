#pragma once

#include "CoreMinimal.h"
#include "Misc/Paths.h"
#include "Sim/MurimSimConfigs.h"
#include "World/MurimWorldConfigs.h"

/** Result of loading all four JSON configuration files under Content/Data/. */
struct MURIMGAME_API FMurimLoadedConfigs
{
    Murim::FClockConfig Clock;
    Murim::FWeatherConfig Weather;
    FMurimCameraConfig Camera;
    FMurimLookConfig Look;
    int32 WarningCount = 0;
};

/**
 * Validated, bounded loader for Content/Data/*.json (§2.5).
 * Paths are constructed strictly from ContentDir / Data / compile-time filenames.
 */
class MURIMGAME_API FMurimConfigLoader
{
public:
    static constexpr int64 MaxConfigFileBytes = 65536;
    static constexpr int32 MaxJsonDepth = 4;
    static constexpr int32 MaxJsonArrayLength = 64;

    static FMurimLoadedConfigs LoadAll(const FString& ContentDir = FPaths::ProjectContentDir());
    static FMurimLookConfig LoadLookConfig(const FString& ContentDir = FPaths::ProjectContentDir(),
                                           int32* OutWarningCount = nullptr);
};
