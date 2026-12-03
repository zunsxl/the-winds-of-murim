#pragma once

#include "CoreMinimal.h"
#include "Misc/EnumClassFlags.h"

namespace Murim
{
inline constexpr int32 TicksPerDay = 24000;
inline constexpr int32 DawnEndTick = 2000;
inline constexpr int32 DayEndTick = 14000;
inline constexpr int32 DuskEndTick = 16000;
inline constexpr int32 SurfaceStepTicks = 10;
inline constexpr int32 MaxSpellsPerSeason = 32;
inline constexpr int32 MaxSurfacePpm = 1000000;
inline constexpr int32 NumSeasons = 4;
inline constexpr int32 NumWeatherTypes = 5;

/** Fixed four seasons in calendar order. */
enum class ESeason : uint8
{
    Spring = 0,
    Summer = 1,
    Autumn = 2,
    Winter = 3
};

/** Four daily light phases. */
enum class EDayPhase : uint8
{
    Dawn = 0,
    Day = 1,
    Dusk = 2,
    Night = 3
};

/** Simulation clock speed presets. */
enum class EClockSpeed : uint8
{
    Ordinary = 0,
    Fast = 1,
    Fastest = 2
};

/** Five weather states. */
enum class EWeather : uint8
{
    Clear = 0,
    Overcast = 1,
    Rain = 2,
    Mist = 3,
    Snow = 4
};

/** Non-user hold bit flags that freeze simulation time without changing user pause or speed. */
enum class EHold : uint8
{
    None = 0,
    Loading = 1,
    Menu = 2,
    Unfocused = 4
};
ENUM_CLASS_FLAGS(EHold)

/** Calendar breakdown derived from the simulation tick counter. */
struct FCalendarDate
{
    int64 Year = 1;
    ESeason Season = ESeason::Spring;
    int32 Day = 1;
    int32 TickOfDay = 0;
    EDayPhase Phase = EDayPhase::Dawn;
};

/** Seasonal visual transition blend state in permille (0 = wholly From). */
struct FSeasonBlend
{
    ESeason From = ESeason::Spring;
    ESeason To = ESeason::Spring;
    int32 Permille = 0;
};

/** Weather state and transition intensities in permille (BlendPermille 1000 = wholly Current). */
struct FWeatherSample
{
    EWeather Current = EWeather::Clear;
    EWeather Previous = EWeather::Clear;
    int32 BlendPermille = 1000;
    int32 RainPermille = 0;
    int32 SnowPermille = 0;
};

/** Valley-wide ground wetness and snow cover in parts per million (0 to 1,000,000). */
struct FSurfaceState
{
    int32 WetnessPpm = 0;
    int32 SnowPpm = 0;
};

/** Single scheduled weather spell within a season. */
struct FWeatherSpell
{
    EWeather Weather = EWeather::Clear;
    int64 StartTickInSeason = 0;
    int32 LengthTicks = 0;
};
} // namespace Murim
