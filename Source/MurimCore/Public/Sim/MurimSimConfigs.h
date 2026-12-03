#pragma once

#include "CoreMinimal.h"
#include "Misc/Optional.h"
#include "Sim/MurimSimTypes.h"

namespace Murim
{
/** Simulation clock and calendar configuration (loaded from Content/Data/clock.json). */
struct MURIMCORE_API FClockConfig
{
    int32 OrdinaryTicksPerSecond = 100;
    TArray<int32> SpeedMultipliers = {1, 3, 8};
    int32 DaysPerSeason = 6;
    int32 StartTickOfDay = 2400;
    int32 SeasonBlendTicks = 36000;
    int32 LeafRampTicks = 12000;
    double MaxRealDeltaSeconds = 0.25;

    /** Returns the first failing JSON field name, or unset if all fields are within range. */
    TOptional<FString> Validate() const;
};

/** Weather schedule and surface-mark configuration (loaded from Content/Data/weather.json). */
struct MURIMCORE_API FWeatherConfig
{
    int32 SpellsPerSeason = 8;
    TArray<int32> BagSpring = {3, 1, 2, 2, 0};
    TArray<int32> BagSummer = {4, 1, 2, 1, 0};
    TArray<int32> BagAutumn = {3, 2, 1, 2, 0};
    TArray<int32> BagWinter = {2, 2, 1, 1, 2};
    int32 MinSpellTicks = 8000;
    int32 SpellUnitTicks = 1000;
    int32 TransitionTicks = 3000;
    int32 WetGainPerStep = 5000;
    int32 WetFromMeltPerStep = 1000;
    int32 DryPerStep = 1667;
    int32 SnowGainPerStep = 2500;
    int32 SnowMeltWinterPerStep = 417;
    int32 SnowMeltOtherPerStep = 3334;
    int32 SnowMeltRainPerStep = 3334;

    /** Returns the first failing JSON field name, or unset if all fields are within range. */
    TOptional<FString> Validate() const;
};

/**
 * Checks cross-file invariants between validated clock and weather configs:
 * - Clock.StartTickOfDay < Weather.MinSpellTicks (failing token: "minSpellTicks")
 * - SeasonTicks - SpellsPerSeason * MinSpellTicks is a non-negative multiple of SpellUnitTicks
 *   (failing token: "minSpellTicks" if negative, "spellUnitTicks" if non-divisible or <= 0).
 */
MURIMCORE_API TOptional<FString> ValidateClockWeatherCrossRules(const FClockConfig& Clock,
                                                                const FWeatherConfig& Weather);
} // namespace Murim
