#include "Sim/MurimSimConfigs.h"

#include "Containers/ArrayView.h"
#include "Math/UnrealMathUtility.h"

namespace Murim
{
namespace
{
struct FIntFieldRule
{
    int32 Value = 0;
    int32 Min = 0;
    int32 Max = 0;
    const TCHAR* Name = nullptr;
};

struct FBagRule
{
    const TArray<int32>* Bag = nullptr;
    bool bAllowSnow = false;
    const TCHAR* Name = nullptr;
};

TOptional<FString> ValidateIntRules(TConstArrayView<FIntFieldRule> Rules)
{
    for (const FIntFieldRule& Rule : Rules)
    {
        if (Rule.Value < Rule.Min || Rule.Value > Rule.Max)
        {
            return FString(Rule.Name);
        }
    }
    return {};
}

bool IsSpeedMultipliersValid(const TArray<int32>& Multipliers)
{
    if (Multipliers.Num() != 3)
    {
        return false;
    }
    for (int32 Index = 0; Index < Multipliers.Num(); ++Index)
    {
        if (Multipliers[Index] < 1 || Multipliers[Index] > 64)
        {
            return false;
        }
        if (Index > 0 && Multipliers[Index] <= Multipliers[Index - 1])
        {
            return false;
        }
    }
    return true;
}

bool IsWeatherBagValid(const TArray<int32>& Bag, int32 SpellsPerSeason, bool bAllowSnow)
{
    if (Bag.Num() != NumWeatherTypes)
    {
        return false;
    }
    const int32 SnowIndex = static_cast<int32>(EWeather::Snow);
    const bool bSnowOk = bAllowSnow ? (Bag[SnowIndex] >= 1) : (Bag[SnowIndex] == 0);
    if (!bSnowOk)
    {
        return false;
    }
    int64 Sum = 0;
    for (int32 Index = 0; Index < NumWeatherTypes; ++Index)
    {
        if (Bag[Index] < 0 || Bag[Index] > SpellsPerSeason)
        {
            return false;
        }
        if (Index != SnowIndex && Bag[Index] < 1)
        {
            return false;
        }
        Sum += int64(Bag[Index]);
    }
    return Sum == int64(SpellsPerSeason);
}
} // namespace

TOptional<FString> FClockConfig::Validate() const
{
    const FIntFieldRule BaseRules[] = {
        {OrdinaryTicksPerSecond, 10, 1000, TEXT("ordinaryTicksPerSecond")},
        {DaysPerSeason, 2, 30, TEXT("daysPerSeason")},
        {StartTickOfDay, 2000, 5000, TEXT("startTickOfDay")},
    };
    if (const TOptional<FString> Fail = ValidateIntRules(BaseRules))
    {
        return Fail;
    }
    if (!IsSpeedMultipliersValid(SpeedMultipliers))
    {
        return FString(TEXT("speedMultipliers"));
    }
    const int32 MaxBlendTicks = DaysPerSeason * TicksPerDay - StartTickOfDay - 1;
    const FIntFieldRule DependentRules[] = {
        {SeasonBlendTicks, 1000, MaxBlendTicks, TEXT("seasonBlendTicks")},
        {LeafRampTicks, 1000, DaysPerSeason * 12000, TEXT("leafRampTicks")},
    };
    if (const TOptional<FString> Fail = ValidateIntRules(DependentRules))
    {
        return Fail;
    }
    if (!FMath::IsFinite(MaxRealDeltaSeconds) || MaxRealDeltaSeconds < 0.05 || MaxRealDeltaSeconds > 1.0)
    {
        return FString(TEXT("maxRealDeltaSeconds"));
    }
    return {};
}

TOptional<FString> FWeatherConfig::Validate() const
{
    if (SpellsPerSeason < 5 || SpellsPerSeason > MaxSpellsPerSeason)
    {
        return FString(TEXT("spellsPerSeason"));
    }
    const FBagRule BagRules[] = {
        {&BagSpring, false, TEXT("bagSpring")},
        {&BagSummer, false, TEXT("bagSummer")},
        {&BagAutumn, false, TEXT("bagAutumn")},
        {&BagWinter, true, TEXT("bagWinter")},
    };
    for (const FBagRule& Rule : BagRules)
    {
        if (!IsWeatherBagValid(*Rule.Bag, SpellsPerSeason, Rule.bAllowSnow))
        {
            return FString(Rule.Name);
        }
    }
    const FIntFieldRule MinRules[] = {
        {MinSpellTicks, 2000, 48000, TEXT("minSpellTicks")},
        {SpellUnitTicks, 100, 8000, TEXT("spellUnitTicks")},
    };
    if (const TOptional<FString> Fail = ValidateIntRules(MinRules))
    {
        return Fail;
    }
    const FIntFieldRule RemainingRules[] = {
        {TransitionTicks, 500, MinSpellTicks, TEXT("transitionTicks")},
        {WetGainPerStep, 1, MaxSurfacePpm, TEXT("wetGainPerStep")},
        {WetFromMeltPerStep, 0, MaxSurfacePpm, TEXT("wetFromMeltPerStep")},
        {DryPerStep, 1, MaxSurfacePpm, TEXT("dryPerStep")},
        {SnowGainPerStep, 1, MaxSurfacePpm, TEXT("snowGainPerStep")},
        {SnowMeltWinterPerStep, 1, MaxSurfacePpm, TEXT("snowMeltWinterPerStep")},
        {SnowMeltOtherPerStep, 1, MaxSurfacePpm, TEXT("snowMeltOtherPerStep")},
        {SnowMeltRainPerStep, 1, MaxSurfacePpm, TEXT("snowMeltRainPerStep")},
    };
    return ValidateIntRules(RemainingRules);
}

TOptional<FString> ValidateClockWeatherCrossRules(const FClockConfig& Clock, const FWeatherConfig& Weather)
{
    if (Clock.StartTickOfDay >= Weather.MinSpellTicks)
    {
        return FString(TEXT("minSpellTicks"));
    }
    if (Weather.SpellUnitTicks <= 0)
    {
        return FString(TEXT("spellUnitTicks"));
    }
    const int64 SeasonTicks = int64(Clock.DaysPerSeason) * TicksPerDay;
    const int64 Remainder = SeasonTicks - int64(Weather.SpellsPerSeason) * int64(Weather.MinSpellTicks);
    if (Remainder < 0)
    {
        return FString(TEXT("minSpellTicks"));
    }
    if ((Remainder % int64(Weather.SpellUnitTicks)) != 0)
    {
        return FString(TEXT("spellUnitTicks"));
    }
    return {};
}
} // namespace Murim
