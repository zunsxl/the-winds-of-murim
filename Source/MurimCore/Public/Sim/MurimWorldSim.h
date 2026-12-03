#pragma once

#include "CoreMinimal.h"
#include "Containers/ArrayView.h"
#include "Sim/MurimSimConfigs.h"
#include "Sim/MurimSimTypes.h"

namespace Murim
{
/**
 * Deterministic pure-C++ simulation of the game clock, calendar, weather schedule,
 * and valley-wide surface state.
 */
class MURIMCORE_API FWorldSim
{
public:
    explicit FWorldSim(int32 InSeed, const FClockConfig& InClockConfig = FClockConfig(),
                       const FWeatherConfig& InWeatherConfig = FWeatherConfig());

    void Advance(double RealSeconds);
    void AdvanceTicks(int64 DeltaTicks);

    void TogglePause();
    void SelectSpeed(EClockSpeed NewSpeed);
    void SetHold(EHold Hold, bool bOn);

    bool IsRunning() const;
    bool IsUserPaused() const;
    EClockSpeed GetSpeed() const;
    EHold GetHolds() const;
    int64 GetTick() const;
    int32 GetSeed() const;
    const FClockConfig& GetClockConfig() const;
    const FWeatherConfig& GetWeatherConfig() const;

    FCalendarDate GetDate() const;
    FSeasonBlend GetSeasonBlend() const;
    int32 GetLeafFallPermille() const;
    FWeatherSample GetWeather() const;
    FSurfaceState GetSurface() const;

    int32 GetCurrentSpellCount() const;
    int32 GetCurrentSpellIndex() const;
    FWeatherSpell GetSpell(int32 Index) const;

#if !UE_BUILD_SHIPPING
    bool DevSetTime(int64 Year, ESeason Season, int32 Day, int32 TickOfDay);
    bool DevSetWeather(EWeather Weather);
    void DevSetSurface(int32 WetPpm, int32 SnowPpm);
    bool DevSetClockRate(int32 Multiplier);
    bool DevSetSeasonSpells(ESeason Season, TConstArrayView<TPair<EWeather, int32>> InSpells, EWeather PrevWeather);
    int32 GetDevClockRate() const;
#endif

private:
    int64 GetSeasonTicks() const;
    int64 GetSeasonIndexAbs() const;
    const TArray<int32>& GetBagForSeason(ESeason Season) const;
    int32 FindSpellIndexAtTickInSeason(int64 TickInSeason) const;
    FWeatherSample SampleWeatherAtTick(int64 SampleTick) const;
    void ApplySurfaceStep(int64 StepStartTick);
    void GenerateSeasonSchedule(int64 TargetSeasonIndexAbs);
    void BuildSeasonSchedule(int64 TargetSeasonIndexAbs, FWeatherSpell* OutSpells, int32& OutCount) const;
    bool TryComputeTickFromDate(int64 Year, ESeason Season, int32 Day, int32 TickOfDay, int64& OutTick) const;
#if !UE_BUILD_SHIPPING
    void FinalizeExpiredDevOverride();
    void ApplyDevWeatherOverride(int64 SampleTick, int32 SpellIdx, EWeather& Current, EWeather& Previous,
                                 int64& BlendStartTick) const;
#endif

    int32 Seed = 0;
    FClockConfig ClockConfig;
    FWeatherConfig WeatherConfig;

    int64 Tick = 0;
    double Accum = 0.0;
    bool bUserPaused = false;
    EClockSpeed Speed = EClockSpeed::Ordinary;
    EHold Holds = EHold::Loading;

    FSurfaceState Surface;
    EWeather PrevSeasonLastWeather = EWeather::Clear;
    FWeatherSpell Spells[MaxSpellsPerSeason] = {};
    int32 SpellCount = 0;

#if !UE_BUILD_SHIPPING
    struct FDevWeatherOverride
    {
        bool bActive = false;
        int32 SpellIndex = 0;
        int64 StartTickAbs = 0;
        int64 EndTickAbs = 0;
        EWeather Weather = EWeather::Clear;
        EWeather PrevWeather = EWeather::Clear;
    };

    int32 DevClockRate = 1;
    FDevWeatherOverride DevWeatherOverride;
    FDevWeatherOverride PrevStepOverride;
#endif
};
} // namespace Murim
