#include "Sim/MurimWorldSim.h"

#include "Math/RandomStream.h"
#include "Math/UnrealMathUtility.h"

namespace Murim
{
namespace
{
void ResolveValidatedConfigs(const FClockConfig& InClockConfig, const FWeatherConfig& InWeatherConfig,
                             FClockConfig& OutClockConfig, FWeatherConfig& OutWeatherConfig)
{
    OutClockConfig = InClockConfig.Validate().IsSet() ? FClockConfig() : InClockConfig;
    OutWeatherConfig = InWeatherConfig.Validate().IsSet() ? FWeatherConfig() : InWeatherConfig;
    if (ValidateClockWeatherCrossRules(OutClockConfig, OutWeatherConfig).IsSet())
    {
        OutWeatherConfig = FWeatherConfig();
        if (ValidateClockWeatherCrossRules(OutClockConfig, OutWeatherConfig).IsSet())
        {
            OutClockConfig = FClockConfig();
        }
    }
}

void ExpandBagAndShuffle(const TArray<int32>& BagCounts, int32 SpellsPerSeason, int64 SeasonIndexAbs,
                         FRandomStream& Stream, EWeather* OutBag)
{
    int32 WriteIdx = 0;
    for (int32 WeatherIdx = 0; WeatherIdx < NumWeatherTypes; ++WeatherIdx)
    {
        const EWeather Weather = static_cast<EWeather>(WeatherIdx);
        for (int32 Count = 0; Count < BagCounts[WeatherIdx]; ++Count)
        {
            OutBag[WriteIdx++] = Weather;
        }
    }
    for (int32 Index = SpellsPerSeason - 1; Index >= 1; --Index)
    {
        const int32 SwapIdx = Stream.RandRange(0, Index);
        Swap(OutBag[Index], OutBag[SwapIdx]);
    }
    if (SeasonIndexAbs == 0)
    {
        for (int32 Index = 0; Index < SpellsPerSeason; ++Index)
        {
            if (OutBag[Index] == EWeather::Clear)
            {
                Swap(OutBag[0], OutBag[Index]);
                break;
            }
        }
    }
}
} // namespace

FWorldSim::FWorldSim(int32 InSeed, const FClockConfig& InClockConfig, const FWeatherConfig& InWeatherConfig)
    : Seed(InSeed)
{
    ResolveValidatedConfigs(InClockConfig, InWeatherConfig, ClockConfig, WeatherConfig);
    Tick = int64(ClockConfig.StartTickOfDay);
    GenerateSeasonSchedule(0);
}

void FWorldSim::Advance(double RealSeconds)
{
    if (!IsRunning())
    {
        return;
    }
    const double Clamped = (FMath::IsFinite(RealSeconds) && RealSeconds > 0.0)
                               ? FMath::Min(RealSeconds, ClockConfig.MaxRealDeltaSeconds)
                               : 0.0;
    const int32 SpeedIdx = static_cast<int32>(Speed);
    const int32 Multiplier =
        ClockConfig.SpeedMultipliers.IsValidIndex(SpeedIdx) ? ClockConfig.SpeedMultipliers[SpeedIdx] : 1;
    int64 Rate = int64(ClockConfig.OrdinaryTicksPerSecond) * int64(Multiplier);
#if !UE_BUILD_SHIPPING
    Rate *= int64(DevClockRate);
#endif
    Accum += Clamped * static_cast<double>(Rate);
    const int64 Whole = static_cast<int64>(FMath::FloorToDouble(Accum));
    Accum -= static_cast<double>(Whole);
    AdvanceTicks(Whole);
}

void FWorldSim::AdvanceTicks(int64 DeltaTicks)
{
    if (!IsRunning() || DeltaTicks <= 0)
    {
        return;
    }
    const int64 SeasonTicks = GetSeasonTicks();
    const int64 TargetTick = Tick + DeltaTicks;
    while (Tick < TargetTick)
    {
        const int64 CurrentStepStart = (Tick / SurfaceStepTicks) * SurfaceStepTicks;
        const int64 NextSurfaceTick = CurrentStepStart + SurfaceStepTicks;
        const int64 CurrentSeasonIdx = Tick / SeasonTicks;
        const int64 NextSeasonTick = (CurrentSeasonIdx + 1) * SeasonTicks;
        const int64 NextEvent = FMath::Min(TargetTick, FMath::Min(NextSurfaceTick, NextSeasonTick));
        Tick = NextEvent;
        if (Tick == NextSurfaceTick)
        {
            ApplySurfaceStep(CurrentStepStart);
        }
#if !UE_BUILD_SHIPPING
        FinalizeExpiredDevOverride();
#endif
        if (Tick == NextSeasonTick)
        {
            PrevSeasonLastWeather = (SpellCount > 0) ? Spells[SpellCount - 1].Weather : EWeather::Clear;
#if !UE_BUILD_SHIPPING
            DevWeatherOverride.bActive = false;
            PrevStepOverride.bActive = false;
#endif
            GenerateSeasonSchedule(CurrentSeasonIdx + 1);
        }
    }
}

void FWorldSim::TogglePause()
{
    bUserPaused = !bUserPaused;
}

void FWorldSim::SelectSpeed(EClockSpeed NewSpeed)
{
    Speed = NewSpeed;
    bUserPaused = false;
}

void FWorldSim::SetHold(EHold Hold, bool bOn)
{
    if (bOn)
    {
        Holds |= Hold;
    }
    else
    {
        Holds &= ~Hold;
    }
}

bool FWorldSim::IsRunning() const
{
    return !bUserPaused && Holds == EHold::None;
}

bool FWorldSim::IsUserPaused() const
{
    return bUserPaused;
}

EClockSpeed FWorldSim::GetSpeed() const
{
    return Speed;
}

EHold FWorldSim::GetHolds() const
{
    return Holds;
}

int64 FWorldSim::GetTick() const
{
    return Tick;
}

int32 FWorldSim::GetSeed() const
{
    return Seed;
}

const FClockConfig& FWorldSim::GetClockConfig() const
{
    return ClockConfig;
}

const FWeatherConfig& FWorldSim::GetWeatherConfig() const
{
    return WeatherConfig;
}

FCalendarDate FWorldSim::GetDate() const
{
    const int64 DayIndex = Tick / TicksPerDay;
    const int32 TickOfDay = static_cast<int32>(Tick % TicksPerDay);
    const int64 SeasonIndexAbs = DayIndex / int64(ClockConfig.DaysPerSeason);
    const ESeason Season = static_cast<ESeason>(SeasonIndexAbs % NumSeasons);
    const int64 Year = SeasonIndexAbs / NumSeasons + 1;
    const int32 Day = static_cast<int32>(DayIndex % int64(ClockConfig.DaysPerSeason)) + 1;
    EDayPhase Phase = EDayPhase::Night;
    if (TickOfDay < DawnEndTick)
    {
        Phase = EDayPhase::Dawn;
    }
    else if (TickOfDay < DayEndTick)
    {
        Phase = EDayPhase::Day;
    }
    else if (TickOfDay < DuskEndTick)
    {
        Phase = EDayPhase::Dusk;
    }
    return FCalendarDate{Year, Season, Day, TickOfDay, Phase};
}

FSeasonBlend FWorldSim::GetSeasonBlend() const
{
    const int64 SeasonTicks = GetSeasonTicks();
    const int64 TickInSeason = Tick % SeasonTicks;
    const ESeason From = static_cast<ESeason>((Tick / SeasonTicks) % NumSeasons);
    const int64 BlendStart = SeasonTicks - int64(ClockConfig.SeasonBlendTicks);
    if (TickInSeason < BlendStart)
    {
        return FSeasonBlend{From, From, 0};
    }
    const ESeason To = static_cast<ESeason>((static_cast<int32>(From) + 1) % NumSeasons);
    const int32 Permille =
        static_cast<int32>(((TickInSeason - BlendStart) * 1000) / int64(ClockConfig.SeasonBlendTicks));
    return FSeasonBlend{From, To, Permille};
}

int32 FWorldSim::GetLeafFallPermille() const
{
    const int64 SeasonTicks = GetSeasonTicks();
    if (static_cast<ESeason>((Tick / SeasonTicks) % NumSeasons) != ESeason::Autumn)
    {
        return 0;
    }
    const int64 TickInSeason = Tick % SeasonTicks;
    const int64 Ramp = int64(ClockConfig.LeafRampTicks);
    const int64 Rise = (TickInSeason * 1000) / Ramp;
    const int64 Fall = ((SeasonTicks - TickInSeason) * 1000) / Ramp;
    return static_cast<int32>(FMath::Min(int64(1000), FMath::Min(Rise, Fall)));
}

FWeatherSample FWorldSim::GetWeather() const
{
    return SampleWeatherAtTick(Tick);
}

FSurfaceState FWorldSim::GetSurface() const
{
    return Surface;
}

int32 FWorldSim::GetCurrentSpellCount() const
{
    return SpellCount;
}

int32 FWorldSim::GetCurrentSpellIndex() const
{
    return FindSpellIndexAtTickInSeason(Tick % GetSeasonTicks());
}

FWeatherSpell FWorldSim::GetSpell(int32 Index) const
{
    if (Index >= 0 && Index < SpellCount)
    {
        return Spells[Index];
    }
    return FWeatherSpell{};
}

#if !UE_BUILD_SHIPPING
bool FWorldSim::DevSetTime(int64 Year, ESeason Season, int32 Day, int32 TickOfDay)
{
    int64 NewTick = 0;
    if (!TryComputeTickFromDate(Year, Season, Day, TickOfDay, NewTick))
    {
        return false;
    }
    Tick = NewTick;
    Accum = 0.0;
    DevWeatherOverride.bActive = false;
    PrevStepOverride.bActive = false;
    const int64 TargetSeasonIdx = GetSeasonIndexAbs();
    if (TargetSeasonIdx == 0)
    {
        PrevSeasonLastWeather = EWeather::Clear;
    }
    else
    {
        FWeatherSpell PrevSpells[MaxSpellsPerSeason] = {};
        int32 PrevCount = 0;
        BuildSeasonSchedule(TargetSeasonIdx - 1, PrevSpells, PrevCount);
        PrevSeasonLastWeather = (PrevCount > 0) ? PrevSpells[PrevCount - 1].Weather : EWeather::Clear;
    }
    GenerateSeasonSchedule(TargetSeasonIdx);
    return true;
}

bool FWorldSim::DevSetWeather(EWeather Weather)
{
    const int32 WeatherVal = static_cast<int32>(Weather);
    if (WeatherVal < 0 || WeatherVal >= NumWeatherTypes)
    {
        return false;
    }
    if (Weather == EWeather::Snow && GetDate().Season != ESeason::Winter)
    {
        return false;
    }
    const EWeather Prior = GetWeather().Current;
    const int64 SeasonTicks = GetSeasonTicks();
    const int64 SeasonStartTick = GetSeasonIndexAbs() * SeasonTicks;
    const int32 SpellIdx = FindSpellIndexAtTickInSeason(Tick - SeasonStartTick);
    const int64 EndTickAbs = SeasonStartTick + Spells[SpellIdx].StartTickInSeason + int64(Spells[SpellIdx].LengthTicks);
    FinalizeExpiredDevOverride();
    const int64 CurrentStepStart = (Tick / SurfaceStepTicks) * SurfaceStepTicks;
    if (CurrentStepStart < Tick && DevWeatherOverride.bActive && CurrentStepStart >= DevWeatherOverride.StartTickAbs &&
        CurrentStepStart < DevWeatherOverride.EndTickAbs)
    {
        PrevStepOverride = DevWeatherOverride;
    }
    DevWeatherOverride = FDevWeatherOverride{true, SpellIdx, Tick, EndTickAbs, Weather, Prior};
    return true;
}

void FWorldSim::DevSetSurface(int32 WetPpm, int32 SnowPpm)
{
    Surface.WetnessPpm = FMath::Clamp(WetPpm, 0, MaxSurfacePpm);
    Surface.SnowPpm = FMath::Clamp(SnowPpm, 0, MaxSurfacePpm);
}

bool FWorldSim::DevSetClockRate(int32 Multiplier)
{
    if (Multiplier < 1 || Multiplier > 64)
    {
        return false;
    }
    DevClockRate = Multiplier;
    return true;
}

bool FWorldSim::DevSetSeasonSpells(ESeason Season, TConstArrayView<TPair<EWeather, int32>> InSpells,
                                   EWeather PrevWeather)
{
    if (Season != GetDate().Season || InSpells.Num() < 1 || InSpells.Num() > MaxSpellsPerSeason)
    {
        return false;
    }
    int64 TotalTicks = 0;
    for (const TPair<EWeather, int32>& Entry : InSpells)
    {
        if (Entry.Value <= 0 || (Season != ESeason::Winter && Entry.Key == EWeather::Snow))
        {
            return false;
        }
        TotalTicks += int64(Entry.Value);
    }
    if (TotalTicks != GetSeasonTicks())
    {
        return false;
    }
    int64 Offset = 0;
    for (int32 Index = 0; Index < InSpells.Num(); ++Index)
    {
        Spells[Index] = FWeatherSpell{InSpells[Index].Key, Offset, InSpells[Index].Value};
        Offset += int64(InSpells[Index].Value);
    }
    SpellCount = InSpells.Num();
    PrevSeasonLastWeather = PrevWeather;
    DevWeatherOverride.bActive = false;
    PrevStepOverride.bActive = false;
    return true;
}

int32 FWorldSim::GetDevClockRate() const
{
    return DevClockRate;
}
#endif

int64 FWorldSim::GetSeasonTicks() const
{
    return int64(ClockConfig.DaysPerSeason) * int64(TicksPerDay);
}

int64 FWorldSim::GetSeasonIndexAbs() const
{
    return Tick / GetSeasonTicks();
}

const TArray<int32>& FWorldSim::GetBagForSeason(ESeason Season) const
{
    switch (Season)
    {
        case ESeason::Spring:
            return WeatherConfig.BagSpring;
        case ESeason::Summer:
            return WeatherConfig.BagSummer;
        case ESeason::Autumn:
            return WeatherConfig.BagAutumn;
        case ESeason::Winter:
            return WeatherConfig.BagWinter;
        default:
            return WeatherConfig.BagSpring;
    }
}

int32 FWorldSim::FindSpellIndexAtTickInSeason(int64 TickInSeason) const
{
    for (int32 Index = 0; Index < SpellCount; ++Index)
    {
        const int64 SpellEnd = Spells[Index].StartTickInSeason + int64(Spells[Index].LengthTicks);
        if (TickInSeason < SpellEnd)
        {
            return Index;
        }
    }
    return SpellCount > 0 ? (SpellCount - 1) : 0;
}

FWeatherSample FWorldSim::SampleWeatherAtTick(int64 SampleTick) const
{
    const int64 SeasonTicks = GetSeasonTicks();
    const int64 SeasonIdx = SampleTick / SeasonTicks;
    const ESeason Season = static_cast<ESeason>(SeasonIdx % NumSeasons);
    const int64 SeasonStartTick = SeasonIdx * SeasonTicks;
    const int32 SpellIdx = FindSpellIndexAtTickInSeason(SampleTick - SeasonStartTick);
    EWeather Current = Spells[SpellIdx].Weather;
    EWeather Previous = (SpellIdx > 0) ? Spells[SpellIdx - 1].Weather : PrevSeasonLastWeather;
    int64 BlendStartTick = SeasonStartTick + Spells[SpellIdx].StartTickInSeason;
#if !UE_BUILD_SHIPPING
    ApplyDevWeatherOverride(SampleTick, SpellIdx, Current, Previous, BlendStartTick);
#endif
    int32 BlendPermille = 1000;
    if (Current != Previous)
    {
        const int64 Elapsed = SampleTick - BlendStartTick;
        BlendPermille =
            static_cast<int32>(FMath::Min(int64(1000), (Elapsed * 1000) / int64(WeatherConfig.TransitionTicks)));
    }
    const int32 RainPermille =
        (Current == EWeather::Rain ? BlendPermille : 0) + (Previous == EWeather::Rain ? 1000 - BlendPermille : 0);
    int32 SnowPermille =
        (Current == EWeather::Snow ? BlendPermille : 0) + (Previous == EWeather::Snow ? 1000 - BlendPermille : 0);
    if (Season != ESeason::Winter)
    {
        SnowPermille = 0;
    }
    return FWeatherSample{Current, Previous, BlendPermille, RainPermille, SnowPermille};
}

void FWorldSim::ApplySurfaceStep(int64 StepStartTick)
{
    const ESeason Season = static_cast<ESeason>((StepStartTick / GetSeasonTicks()) % NumSeasons);
    const FWeatherSample Weather = SampleWeatherAtTick(StepStartTick);
    const int64 RainP = Weather.RainPermille;
    const int64 SnowP = Weather.SnowPermille;

    int64 Snow = Surface.SnowPpm;
    Snow += (int64(WeatherConfig.SnowGainPerStep) * SnowP) / 1000;
    if (SnowP == 0)
    {
        Snow -= (Season == ESeason::Winter) ? WeatherConfig.SnowMeltWinterPerStep : WeatherConfig.SnowMeltOtherPerStep;
    }
    Snow -= (int64(WeatherConfig.SnowMeltRainPerStep) * RainP) / 1000;
    Surface.SnowPpm = static_cast<int32>(FMath::Clamp<int64>(Snow, 0, MaxSurfacePpm));

    int64 Wet = Surface.WetnessPpm;
    if (RainP > 0)
    {
        Wet += (int64(WeatherConfig.WetGainPerStep) * RainP) / 1000;
    }
    else if (Surface.SnowPpm > 0 && SnowP == 0)
    {
        Wet += WeatherConfig.WetFromMeltPerStep;
    }
    else if (Surface.SnowPpm == 0)
    {
        Wet -= WeatherConfig.DryPerStep;
    }
    Surface.WetnessPpm = static_cast<int32>(FMath::Clamp<int64>(Wet, 0, MaxSurfacePpm));
}

void FWorldSim::GenerateSeasonSchedule(int64 TargetSeasonIndexAbs)
{
    BuildSeasonSchedule(TargetSeasonIndexAbs, Spells, SpellCount);
}

void FWorldSim::BuildSeasonSchedule(int64 TargetSeasonIndexAbs, FWeatherSpell* OutSpells, int32& OutCount) const
{
    const uint32 Hash = uint32(Seed) * 2654435761u + uint32(TargetSeasonIndexAbs) * 2246822519u + 3266489917u;
    FRandomStream Stream(static_cast<int32>(Hash));

    const ESeason Season = static_cast<ESeason>(TargetSeasonIndexAbs % NumSeasons);
    const int32 NumSpells = WeatherConfig.SpellsPerSeason;
    EWeather Bag[MaxSpellsPerSeason] = {};
    ExpandBagAndShuffle(GetBagForSeason(Season), NumSpells, TargetSeasonIndexAbs, Stream, Bag);

    int32 Lengths[MaxSpellsPerSeason] = {};
    for (int32 Index = 0; Index < NumSpells; ++Index)
    {
        Lengths[Index] = WeatherConfig.MinSpellTicks;
    }
    const int64 Remaining = GetSeasonTicks() - int64(NumSpells) * int64(WeatherConfig.MinSpellTicks);
    const int32 ExtraUnits = static_cast<int32>(Remaining / int64(WeatherConfig.SpellUnitTicks));
    for (int32 Unit = 0; Unit < ExtraUnits; ++Unit)
    {
        const int32 Chosen = Stream.RandRange(0, NumSpells - 1);
        Lengths[Chosen] += WeatherConfig.SpellUnitTicks;
    }

    int64 Offset = 0;
    for (int32 Index = 0; Index < NumSpells; ++Index)
    {
        OutSpells[Index] = FWeatherSpell{Bag[Index], Offset, Lengths[Index]};
        Offset += int64(Lengths[Index]);
    }
    OutCount = NumSpells;
}

bool FWorldSim::TryComputeTickFromDate(int64 Year, ESeason Season, int32 Day, int32 TickOfDay, int64& OutTick) const
{
    const int32 SeasonInt = static_cast<int32>(Season);
    if (Year < 1 || SeasonInt < 0 || SeasonInt >= NumSeasons || Day < 1 || Day > ClockConfig.DaysPerSeason ||
        TickOfDay < 0 || TickOfDay >= TicksPerDay)
    {
        return false;
    }
    if ((Year - 1) > (MAX_int64 - SeasonInt) / NumSeasons)
    {
        return false;
    }
    const int64 SeasonIndexAbs = (Year - 1) * NumSeasons + SeasonInt;
    if (SeasonIndexAbs > (MAX_int64 - (Day - 1)) / int64(ClockConfig.DaysPerSeason))
    {
        return false;
    }
    const int64 DayIndex = SeasonIndexAbs * int64(ClockConfig.DaysPerSeason) + int64(Day - 1);
    if (DayIndex > (MAX_int64 - TickOfDay) / int64(TicksPerDay))
    {
        return false;
    }
    OutTick = DayIndex * int64(TicksPerDay) + int64(TickOfDay);
    return true;
}

#if !UE_BUILD_SHIPPING
void FWorldSim::FinalizeExpiredDevOverride()
{
    const int64 CurrentStepStart = (Tick / SurfaceStepTicks) * SurfaceStepTicks;
    if (PrevStepOverride.bActive &&
        (!DevWeatherOverride.bActive || CurrentStepStart >= DevWeatherOverride.StartTickAbs))
    {
        PrevStepOverride.bActive = false;
    }
    if (DevWeatherOverride.bActive && CurrentStepStart >= DevWeatherOverride.EndTickAbs)
    {
        if (DevWeatherOverride.SpellIndex >= 0 && DevWeatherOverride.SpellIndex < SpellCount)
        {
            Spells[DevWeatherOverride.SpellIndex].Weather = DevWeatherOverride.Weather;
        }
        DevWeatherOverride.bActive = false;
    }
}

void FWorldSim::ApplyDevWeatherOverride(int64 SampleTick, int32 SpellIdx, EWeather& Current, EWeather& Previous,
                                        int64& BlendStartTick) const
{
    auto MatchesSlot = [SampleTick](const FDevWeatherOverride& Slot) -> bool
    { return Slot.bActive && SampleTick >= Slot.StartTickAbs && SampleTick < Slot.EndTickAbs; };
    const FDevWeatherOverride* Active = nullptr;
    if (MatchesSlot(DevWeatherOverride))
    {
        Active = &DevWeatherOverride;
    }
    else if (SampleTick < DevWeatherOverride.StartTickAbs && MatchesSlot(PrevStepOverride))
    {
        Active = &PrevStepOverride;
    }
    if (Active != nullptr)
    {
        Current = Active->Weather;
        Previous = Active->PrevWeather;
        BlendStartTick = Active->StartTickAbs;
        return;
    }
    if (DevWeatherOverride.bActive && SampleTick >= DevWeatherOverride.EndTickAbs &&
        SpellIdx == DevWeatherOverride.SpellIndex + 1)
    {
        Previous = DevWeatherOverride.Weather;
    }
}
#endif
} // namespace Murim
