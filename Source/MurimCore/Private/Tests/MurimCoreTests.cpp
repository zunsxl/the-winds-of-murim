#include "Math/UnrealMathUtility.h"
#include "Misc/AutomationTest.h"
#include "Sim/MurimSimConfigs.h"
#include "Sim/MurimSimTypes.h"
#include "Sim/MurimWorldSim.h"

#include <limits>

#if WITH_DEV_AUTOMATION_TESTS

namespace
{
using namespace Murim;

constexpr EAutomationTestFlags CoreTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter;

bool WeatherSamplesEqual(const FWeatherSample& A, const FWeatherSample& B)
{
    return A.Current == B.Current && A.Previous == B.Previous && A.BlendPermille == B.BlendPermille &&
           A.RainPermille == B.RainPermille && A.SnowPermille == B.SnowPermille;
}

bool DatesEqual(const FCalendarDate& A, const FCalendarDate& B)
{
    return A.Year == B.Year && A.Season == B.Season && A.Day == B.Day && A.TickOfDay == B.TickOfDay &&
           A.Phase == B.Phase;
}

bool SeasonBlendsEqual(const FSeasonBlend& A, const FSeasonBlend& B)
{
    return A.From == B.From && A.To == B.To && A.Permille == B.Permille;
}

bool SurfacesEqual(const FSurfaceState& A, const FSurfaceState& B)
{
    return A.WetnessPpm == B.WetnessPpm && A.SnowPpm == B.SnowPpm;
}

bool SimStatesEqual(const FWorldSim& A, const FWorldSim& B)
{
    return A.GetTick() == B.GetTick() && DatesEqual(A.GetDate(), B.GetDate()) &&
           SeasonBlendsEqual(A.GetSeasonBlend(), B.GetSeasonBlend()) &&
           A.GetLeafFallPermille() == B.GetLeafFallPermille() && WeatherSamplesEqual(A.GetWeather(), B.GetWeather()) &&
           SurfacesEqual(A.GetSurface(), B.GetSurface());
}

const TArray<int32>& ExpectedBagForSeason(const FWeatherConfig& Config, ESeason Season)
{
    switch (Season)
    {
        case ESeason::Spring:
            return Config.BagSpring;
        case ESeason::Summer:
            return Config.BagSummer;
        case ESeason::Autumn:
            return Config.BagAutumn;
        case ESeason::Winter:
            return Config.BagWinter;
        default:
            return Config.BagSpring;
    }
}
} // namespace

// T-CORE-01: Fixed-step clock advancement, speed multipliers, fractional carry, and delta clamp.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCoreClockAdvancementTest, "Murim.Core.T_CORE_01_ClockAdvancement", CoreTestFlags)

bool FMurimCoreClockAdvancementTest::RunTest(const FString& Parameters)
{
    const EClockSpeed Speeds[] = {EClockSpeed::Ordinary, EClockSpeed::Fast, EClockSpeed::Fastest};
    const int64 ExpectedTotals[] = {100, 300, 800};

    for (int32 Idx = 0; Idx < 3; ++Idx)
    {
        FWorldSim Sim(1);
        Sim.SetHold(EHold::Loading, false);
        Sim.SelectSpeed(Speeds[Idx]);
        const int64 StartTick = Sim.GetTick();
        for (int32 Call = 0; Call < 4; ++Call)
        {
            Sim.Advance(0.25);
        }
        TestEqual(TEXT("T-CORE-01: four 0.25s steps at speed"), Sim.GetTick() - StartTick, ExpectedTotals[Idx]);
    }

    {
        FWorldSim Sim(1);
        Sim.SetHold(EHold::Loading, false);
        const int64 T0 = Sim.GetTick();
        Sim.Advance(0.0078125);
        const int64 T1 = Sim.GetTick();
        Sim.Advance(0.0078125);
        const int64 T2 = Sim.GetTick();
        Sim.Advance(0.0078125);
        const int64 T3 = Sim.GetTick();
        TestEqual(TEXT("T-CORE-01: first 0.0078125s call adds 0"), T1 - T0, int64(0));
        TestEqual(TEXT("T-CORE-01: second 0.0078125s call adds 1"), T2 - T1, int64(1));
        TestEqual(TEXT("T-CORE-01: third 0.0078125s call adds 1"), T3 - T2, int64(1));
    }

    {
        FWorldSim Sim(1);
        Sim.SetHold(EHold::Loading, false);
        const int64 StartTick = Sim.GetTick();
        Sim.Advance(5.0);
        TestEqual(TEXT("T-CORE-01: Advance(5.0) clamps to 0.25s = 25 ticks"), Sim.GetTick() - StartTick, int64(25));
    }

    return true;
}

// T-CORE-02: Pause, speed selection, and independent hold bit flags.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCorePauseSpeedHoldTest, "Murim.Core.T_CORE_02_PauseSpeedAndHolds", CoreTestFlags)

bool FMurimCorePauseSpeedHoldTest::RunTest(const FString& Parameters)
{
    FWorldSim Sim(1);
    TestFalse(TEXT("T-CORE-02: fresh sim is held by Loading"), Sim.IsRunning());
    TestTrue(TEXT("T-CORE-02: fresh holds == Loading"), Sim.GetHolds() == EHold::Loading);
    Sim.Advance(0.1);
    TestEqual(TEXT("T-CORE-02: tick unchanged while Loading hold set"), Sim.GetTick(), int64(2400));

    Sim.SetHold(EHold::Loading, false);
    TestTrue(TEXT("T-CORE-02: running after clearing Loading"), Sim.IsRunning());
    TestTrue(TEXT("T-CORE-02: initial speed is Ordinary"), Sim.GetSpeed() == EClockSpeed::Ordinary);

    Sim.SelectSpeed(EClockSpeed::Fast);
    Sim.TogglePause();
    TestFalse(TEXT("T-CORE-02: paused after TogglePause"), Sim.IsRunning());
    TestTrue(TEXT("T-CORE-02: user paused flag set"), Sim.IsUserPaused());
    Sim.Advance(0.1);
    TestEqual(TEXT("T-CORE-02: tick unchanged while user paused"), Sim.GetTick(), int64(2400));

    Sim.TogglePause();
    TestTrue(TEXT("T-CORE-02: running after second TogglePause"), Sim.IsRunning());
    TestTrue(TEXT("T-CORE-02: speed restored to Fast"), Sim.GetSpeed() == EClockSpeed::Fast);
    Sim.Advance(0.1);
    TestEqual(TEXT("T-CORE-02: Fast advances 30 ticks in 0.1s"), Sim.GetTick(), int64(2430));

    Sim.TogglePause();
    Sim.SelectSpeed(EClockSpeed::Fastest);
    TestTrue(TEXT("T-CORE-02: SelectSpeed resumes while paused"), Sim.IsRunning());
    TestTrue(TEXT("T-CORE-02: speed set to Fastest"), Sim.GetSpeed() == EClockSpeed::Fastest);
    Sim.Advance(0.1);
    TestEqual(TEXT("T-CORE-02: Fastest advances 80 ticks in 0.1s"), Sim.GetTick(), int64(2510));

    Sim.TogglePause();
    Sim.SetHold(EHold::Menu, true);
    TestFalse(TEXT("T-CORE-02: Menu hold while user paused is not running"), Sim.IsRunning());
    Sim.Advance(0.1);
    TestEqual(TEXT("T-CORE-02: tick unchanged under Menu + user pause"), Sim.GetTick(), int64(2510));
    Sim.SetHold(EHold::Menu, false);
    TestFalse(TEXT("T-CORE-02: still user-paused after Menu cleared"), Sim.IsRunning());
    TestTrue(TEXT("T-CORE-02: user pause preserved"), Sim.IsUserPaused());
    Sim.Advance(0.1);
    TestEqual(TEXT("T-CORE-02: tick still unchanged"), Sim.GetTick(), int64(2510));

    Sim.TogglePause();
    Sim.SetHold(EHold::Menu, true);
    Sim.SetHold(EHold::Unfocused, true);
    Sim.SetHold(EHold::Menu, false);
    TestFalse(TEXT("T-CORE-02: still held by Unfocused after Menu cleared"), Sim.IsRunning());
    Sim.Advance(0.1);
    TestEqual(TEXT("T-CORE-02: tick unchanged while Unfocused set"), Sim.GetTick(), int64(2510));

    Sim.SetHold(EHold::Unfocused, false);
    TestTrue(TEXT("T-CORE-02: running once all holds cleared"), Sim.IsRunning());
    TestTrue(TEXT("T-CORE-02: prior speed Fastest preserved"), Sim.GetSpeed() == EClockSpeed::Fastest);
    Sim.Advance(0.1);
    TestEqual(TEXT("T-CORE-02: advances at Fastest after hold release"), Sim.GetTick(), int64(2590));

    return true;
}

// T-CORE-03: Calendar date boundaries, daily phases, and 64-bit year support.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCoreCalendarDateTest, "Murim.Core.T_CORE_03_CalendarAndPhases", CoreTestFlags)

bool FMurimCoreCalendarDateTest::RunTest(const FString& Parameters)
{
#if !UE_BUILD_SHIPPING
    struct FDateExpectation
    {
        int64 TargetTick;
        int64 Year;
        ESeason Season;
        int32 Day;
        int32 TickOfDay;
    };
    const FDateExpectation DateCases[] = {
        {2400, 1, ESeason::Spring, 1, 2400}, {23999, 1, ESeason::Spring, 1, 23999},
        {24000, 1, ESeason::Spring, 2, 0},   {143999, 1, ESeason::Spring, 6, 23999},
        {144000, 1, ESeason::Summer, 1, 0},  {575999, 1, ESeason::Winter, 6, 23999},
        {576000, 2, ESeason::Spring, 1, 0},
    };

    FWorldSim Sim(1);
    Sim.SetHold(EHold::Loading, false);
    for (const FDateExpectation& Case : DateCases)
    {
        const int64 Delta = Case.TargetTick - Sim.GetTick();
        if (Delta > 0)
        {
            Sim.AdvanceTicks(Delta);
        }
        TestEqual(TEXT("T-CORE-03: tick match"), Sim.GetTick(), Case.TargetTick);
        const FCalendarDate Date = Sim.GetDate();
        TestEqual(TEXT("T-CORE-03: year"), Date.Year, Case.Year);
        TestEqual(TEXT("T-CORE-03: season"), static_cast<uint8>(Date.Season), static_cast<uint8>(Case.Season));
        TestEqual(TEXT("T-CORE-03: day"), Date.Day, Case.Day);
        TestEqual(TEXT("T-CORE-03: tickOfDay"), Date.TickOfDay, Case.TickOfDay);
    }

    struct FPhaseCase
    {
        int32 TickOfDay;
        EDayPhase Phase;
    };
    const FPhaseCase PhaseCases[] = {
        {0, EDayPhase::Dawn},     {1999, EDayPhase::Dawn},  {2000, EDayPhase::Day},    {13999, EDayPhase::Day},
        {14000, EDayPhase::Dusk}, {15999, EDayPhase::Dusk}, {16000, EDayPhase::Night}, {23999, EDayPhase::Night},
    };
    for (const FPhaseCase& Case : PhaseCases)
    {
        TestTrue(TEXT("T-CORE-03: DevSetTime valid"), Sim.DevSetTime(1, ESeason::Spring, 1, Case.TickOfDay));
        TestEqual(TEXT("T-CORE-03: phase boundary"), static_cast<uint8>(Sim.GetDate().Phase),
                  static_cast<uint8>(Case.Phase));
    }

    const int64 HugeTick = int64(24000) * int64(24) * int64(4000000000LL);
    TestTrue(TEXT("T-CORE-03: DevSetTime huge year"), Sim.DevSetTime(4000000001LL, ESeason::Spring, 1, 0));
    TestEqual(TEXT("T-CORE-03: huge tick exact"), Sim.GetTick(), HugeTick);
    TestEqual(TEXT("T-CORE-03: huge year 4000000001"), Sim.GetDate().Year, int64(4000000001LL));
#endif
    return true;
}

// T-CORE-04: Season blend and Autumn leaf-fall permille curves.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCoreSeasonBlendAndLeafTest, "Murim.Core.T_CORE_04_SeasonBlendAndLeafFall",
                                 CoreTestFlags)

bool FMurimCoreSeasonBlendAndLeafTest::RunTest(const FString& Parameters)
{
#if !UE_BUILD_SHIPPING
    FWorldSim Sim(1);

    auto SetSeasonTick = [&Sim](ESeason Season, int32 SeasonTick) -> bool
    {
        const int32 Day = SeasonTick / TicksPerDay + 1;
        const int32 TickOfDay = SeasonTick % TicksPerDay;
        return Sim.DevSetTime(1, Season, Day, TickOfDay);
    };

    struct FBlendCase
    {
        ESeason Season;
        int32 SeasonTick;
        ESeason From;
        ESeason To;
        int32 Permille;
    };
    const FBlendCase BlendCases[] = {
        {ESeason::Spring, 0, ESeason::Spring, ESeason::Spring, 0},
        {ESeason::Spring, 107999, ESeason::Spring, ESeason::Spring, 0},
        {ESeason::Spring, 108000, ESeason::Spring, ESeason::Summer, 0},
        {ESeason::Spring, 126000, ESeason::Spring, ESeason::Summer, 500},
        {ESeason::Spring, 143999, ESeason::Spring, ESeason::Summer, 999},
        {ESeason::Winter, 143999, ESeason::Winter, ESeason::Spring, 999},
    };
    for (const FBlendCase& Case : BlendCases)
    {
        TestTrue(TEXT("T-CORE-04: set season tick"), SetSeasonTick(Case.Season, Case.SeasonTick));
        const FSeasonBlend Blend = Sim.GetSeasonBlend();
        TestEqual(TEXT("T-CORE-04: From"), static_cast<uint8>(Blend.From), static_cast<uint8>(Case.From));
        TestEqual(TEXT("T-CORE-04: To"), static_cast<uint8>(Blend.To), static_cast<uint8>(Case.To));
        TestEqual(TEXT("T-CORE-04: Permille"), Blend.Permille, Case.Permille);
    }

    struct FLeafCase
    {
        ESeason Season;
        int32 SeasonTick;
        int32 ExpectedPermille;
    };
    const FLeafCase LeafCases[] = {
        {ESeason::Autumn, 0, 0},         {ESeason::Autumn, 6000, 500},   {ESeason::Autumn, 12000, 1000},
        {ESeason::Autumn, 100000, 1000}, {ESeason::Autumn, 138000, 500}, {ESeason::Autumn, 143999, 0},
        {ESeason::Spring, 50000, 0},
    };
    for (const FLeafCase& Case : LeafCases)
    {
        TestTrue(TEXT("T-CORE-04: set leaf tick"), SetSeasonTick(Case.Season, Case.SeasonTick));
        const int32 Actual = Sim.GetLeafFallPermille();
        TestTrue(TEXT("T-CORE-04: leaf fall within 1 permille"), FMath::Abs(Actual - Case.ExpectedPermille) <= 1);
    }
#endif
    return true;
}

// T-CORE-05: Weather schedule invariants across 200 seeds x 40 seasons.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCoreWeatherScheduleTest, "Murim.Core.T_CORE_05_WeatherScheduleInvariants",
                                 CoreTestFlags)

bool FMurimCoreWeatherScheduleTest::RunTest(const FString& Parameters)
{
    const FWeatherConfig DefaultWeather;
    const int64 SeasonTicks = int64(FClockConfig().DaysPerSeason) * int64(TicksPerDay);

    for (int32 Seed = 1; Seed <= 200; ++Seed)
    {
        FWorldSim Sim(Seed);
        Sim.SetHold(EHold::Loading, false);
        bool YearHasWeather[NumWeatherTypes] = {};

        for (int32 SeasonIdx = 0; SeasonIdx < 40; ++SeasonIdx)
        {
            const ESeason Season = static_cast<ESeason>(SeasonIdx % NumSeasons);
            TestEqual(TEXT("T-CORE-05: 8 spells per season"), Sim.GetCurrentSpellCount(), 8);

            int32 Counts[NumWeatherTypes] = {};
            int64 TotalLen = 0;
            for (int32 SpellIdx = 0; SpellIdx < 8; ++SpellIdx)
            {
                const FWeatherSpell Spell = Sim.GetSpell(SpellIdx);
                TestTrue(TEXT("T-CORE-05: min spell length >= 8000"), Spell.LengthTicks >= 8000);
                TestEqual(TEXT("T-CORE-05: spell length multiple of 1000"), Spell.LengthTicks % 1000, 0);
                TestEqual(TEXT("T-CORE-05: contiguous start tick"), Spell.StartTickInSeason, TotalLen);
                TotalLen += Spell.LengthTicks;
                const int32 W = static_cast<int32>(Spell.Weather);
                TestTrue(TEXT("T-CORE-05: valid weather enum"), W >= 0 && W < NumWeatherTypes);
                ++Counts[W];
                YearHasWeather[W] = true;
                if (Season != ESeason::Winter)
                {
                    TestTrue(TEXT("T-CORE-05: no Snow outside Winter"), Spell.Weather != EWeather::Snow);
                }
            }
            TestEqual(TEXT("T-CORE-05: total season spell ticks == 144000"), TotalLen, SeasonTicks);

            const TArray<int32>& ExpectedBag = ExpectedBagForSeason(DefaultWeather, Season);
            for (int32 W = 0; W < NumWeatherTypes; ++W)
            {
                TestEqual(TEXT("T-CORE-05: bag counts match"), Counts[W], ExpectedBag[W]);
            }
            if (SeasonIdx == 0)
            {
                TestTrue(TEXT("T-CORE-05: season 0 starts Clear"), Sim.GetSpell(0).Weather == EWeather::Clear);
            }
            if ((SeasonIdx % NumSeasons) == 3)
            {
                for (int32 W = 0; W < NumWeatherTypes; ++W)
                {
                    TestTrue(TEXT("T-CORE-05: each year has all five weathers"), YearHasWeather[W]);
                    YearHasWeather[W] = false;
                }
            }

            if (SeasonIdx < 39)
            {
                const int64 NextBoundary = int64(SeasonIdx + 1) * SeasonTicks;
                Sim.AdvanceTicks(NextBoundary - Sim.GetTick());
            }
        }
    }

    FWorldSim Sim1A(1);
    FWorldSim Sim1B(1);
    FWorldSim Sim2(2);
    Sim1A.SetHold(EHold::Loading, false);
    Sim1B.SetHold(EHold::Loading, false);
    Sim2.SetHold(EHold::Loading, false);

    bool bSeedsDiffer = false;
    for (int32 i = 0; i < 8; ++i)
    {
        const FWeatherSpell A = Sim1A.GetSpell(i);
        const FWeatherSpell B = Sim1B.GetSpell(i);
        const FWeatherSpell C = Sim2.GetSpell(i);
        TestTrue(TEXT("T-CORE-05: same seed reproduces identical weather"), A.Weather == B.Weather);
        TestEqual(TEXT("T-CORE-05: same seed reproduces identical length"), A.LengthTicks, B.LengthTicks);
        if (A.Weather != C.Weather || A.LengthTicks != C.LengthTicks)
        {
            bSeedsDiffer = true;
        }
    }
    TestTrue(TEXT("T-CORE-05: seeds 1 and 2 differ in season 0"), bSeedsDiffer);

    FWorldSim SimSeason4(1);
    SimSeason4.SetHold(EHold::Loading, false);
    SimSeason4.AdvanceTicks(4 * SeasonTicks - SimSeason4.GetTick());
    bool bSeasonsDiffer = false;
    for (int32 i = 0; i < 8; ++i)
    {
        if (Sim1A.GetSpell(i).Weather != SimSeason4.GetSpell(i).Weather ||
            Sim1A.GetSpell(i).LengthTicks != SimSeason4.GetSpell(i).LengthTicks)
        {
            bSeasonsDiffer = true;
        }
    }
    TestTrue(TEXT("T-CORE-05: season index changes spells"), bSeasonsDiffer);

    return true;
}

// T-CORE-06: Weather sampling transitions, Winter->Spring Snow clamp, DevSetWeather, and pause freeze.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCoreWeatherTransitionsTest, "Murim.Core.T_CORE_06_WeatherTransitions",
                                 CoreTestFlags)

bool FMurimCoreWeatherTransitionsTest::RunTest(const FString& Parameters)
{
#if !UE_BUILD_SHIPPING
    {
        FWorldSim Sim(1);
        Sim.SetHold(EHold::Loading, false);
        TestTrue(TEXT("T-CORE-06: jump to tick 0"), Sim.DevSetTime(1, ESeason::Spring, 1, 0));
        const TPair<EWeather, int32> Spells[] = {
            {EWeather::Clear, 24000},
            {EWeather::Rain, 24000},
            {EWeather::Rain, 24000},
            {EWeather::Clear, 72000},
        };
        TestTrue(TEXT("T-CORE-06: install transition spells"),
                 Sim.DevSetSeasonSpells(ESeason::Spring, Spells, EWeather::Clear));

        Sim.AdvanceTicks(24000);
        FWeatherSample S = Sim.GetWeather();
        TestEqual(TEXT("T-CORE-06: 0 into Rain Current"), static_cast<uint8>(S.Current),
                  static_cast<uint8>(EWeather::Rain));
        TestEqual(TEXT("T-CORE-06: 0 into Rain Blend"), S.BlendPermille, 0);
        TestEqual(TEXT("T-CORE-06: 0 into Rain RainPermille"), S.RainPermille, 0);

        Sim.AdvanceTicks(1500);
        S = Sim.GetWeather();
        TestEqual(TEXT("T-CORE-06: 1500 into Rain Blend"), S.BlendPermille, 500);
        TestEqual(TEXT("T-CORE-06: 1500 into Rain RainPermille"), S.RainPermille, 500);

        Sim.AdvanceTicks(1500);
        S = Sim.GetWeather();
        TestEqual(TEXT("T-CORE-06: 3000 into Rain Blend"), S.BlendPermille, 1000);
        TestEqual(TEXT("T-CORE-06: 3000 into Rain RainPermille"), S.RainPermille, 1000);

        Sim.AdvanceTicks(1000);
        S = Sim.GetWeather();
        TestEqual(TEXT("T-CORE-06: 4000 into Rain Blend"), S.BlendPermille, 1000);
        TestEqual(TEXT("T-CORE-06: 4000 into Rain RainPermille"), S.RainPermille, 1000);

        Sim.AdvanceTicks(20000);
        S = Sim.GetWeather();
        TestEqual(TEXT("T-CORE-06: Rain after Rain Current"), static_cast<uint8>(S.Current),
                  static_cast<uint8>(EWeather::Rain));
        TestEqual(TEXT("T-CORE-06: Rain after Rain Blend == 1000"), S.BlendPermille, 1000);
        TestEqual(TEXT("T-CORE-06: Rain after Rain RainPermille == 1000"), S.RainPermille, 1000);
    }

    {
        FWorldSim Sim(1);
        Sim.SetHold(EHold::Loading, false);
        TestTrue(TEXT("T-CORE-06: jump to Winter"), Sim.DevSetTime(1, ESeason::Winter, 1, 0));
        const TPair<EWeather, int32> WinterSpells[] = {
            {EWeather::Clear, 120000},
            {EWeather::Snow, 24000},
        };
        TestTrue(TEXT("T-CORE-06: install Winter Snow"),
                 Sim.DevSetSeasonSpells(ESeason::Winter, WinterSpells, EWeather::Clear));

        Sim.AdvanceTicks(143999);
        const FWeatherSample LastWinter = Sim.GetWeather();
        TestEqual(TEXT("T-CORE-06: last Winter tick SnowPermille == 1000"), LastWinter.SnowPermille, 1000);

        Sim.AdvanceTicks(1);
        TestEqual(TEXT("T-CORE-06: first Spring tick"), static_cast<uint8>(Sim.GetDate().Season),
                  static_cast<uint8>(ESeason::Spring));
        const FWeatherSample FirstSpring = Sim.GetWeather();
        TestEqual(TEXT("T-CORE-06: SnowPermille forced to 0 in Spring"), FirstSpring.SnowPermille, 0);
    }

    {
        FWorldSim Sim(1);
        Sim.SetHold(EHold::Loading, false);
        const TPair<EWeather, int32> SpringClear[] = {{EWeather::Clear, 144000}};
        TestTrue(TEXT("T-CORE-06: install long Clear"),
                 Sim.DevSetSeasonSpells(ESeason::Spring, SpringClear, EWeather::Clear));
        TestFalse(TEXT("T-CORE-06: Snow rejected outside Winter"), Sim.DevSetWeather(EWeather::Snow));
        TestTrue(TEXT("T-CORE-06: DevSetWeather Rain succeeds"), Sim.DevSetWeather(EWeather::Rain));

        FWeatherSample S = Sim.GetWeather();
        TestEqual(TEXT("T-CORE-06: override Current Rain"), static_cast<uint8>(S.Current),
                  static_cast<uint8>(EWeather::Rain));
        TestEqual(TEXT("T-CORE-06: override starts Blend 0"), S.BlendPermille, 0);

        Sim.AdvanceTicks(1500);
        const FWeatherSample Mid = Sim.GetWeather();
        TestEqual(TEXT("T-CORE-06: override mid Blend 500"), Mid.BlendPermille, 500);

        Sim.TogglePause();
        Sim.Advance(0.25);
        Sim.AdvanceTicks(1500);
        TestTrue(TEXT("T-CORE-06: paused advance leaves sample unchanged"), WeatherSamplesEqual(Sim.GetWeather(), Mid));

        Sim.TogglePause();
        Sim.AdvanceTicks(1500);
        TestEqual(TEXT("T-CORE-06: resumed finishes Blend 1000"), Sim.GetWeather().BlendPermille, 1000);
    }

    {
        FWorldSim Sim(1);
        Sim.SetHold(EHold::Loading, false);
        TestTrue(TEXT("T-CORE-06: jump to tick 5"), Sim.DevSetTime(1, ESeason::Spring, 1, 5));
        const TPair<EWeather, int32> TwoSpells[] = {{EWeather::Clear, 10000}, {EWeather::Rain, 134000}};
        TestTrue(TEXT("T-CORE-06: install two spells"),
                 Sim.DevSetSeasonSpells(ESeason::Spring, TwoSpells, EWeather::Clear));
        Sim.DevSetSurface(0, 0);

        TestTrue(TEXT("T-CORE-06: unaligned DevSetWeather Rain"), Sim.DevSetWeather(EWeather::Rain));
        Sim.AdvanceTicks(5);
        TestEqual(TEXT("T-CORE-06: step [0,10) stays dry from pre-override Clear"), Sim.GetSurface().WetnessPpm, 0);

        TestTrue(TEXT("T-CORE-06: second DevSetWeather Mist in same spell"), Sim.DevSetWeather(EWeather::Mist));
        const FWeatherSample Second = Sim.GetWeather();
        TestEqual(TEXT("T-CORE-06: second override Current Mist"), static_cast<uint8>(Second.Current),
                  static_cast<uint8>(EWeather::Mist));
        TestEqual(TEXT("T-CORE-06: second override Previous Rain"), static_cast<uint8>(Second.Previous),
                  static_cast<uint8>(EWeather::Rain));

        Sim.AdvanceTicks(10000 - Sim.GetTick());
        const FWeatherSample NextSpell = Sim.GetWeather();
        TestEqual(TEXT("T-CORE-06: next spell Current Rain"), static_cast<uint8>(NextSpell.Current),
                  static_cast<uint8>(EWeather::Rain));
        TestEqual(TEXT("T-CORE-06: next spell Previous from override Mist"), static_cast<uint8>(NextSpell.Previous),
                  static_cast<uint8>(EWeather::Mist));
    }

    {
        FWorldSim Sim(1);
        Sim.SetHold(EHold::Loading, false);
        TestTrue(TEXT("T-CORE-06: repeated unaligned jump to tick 5"), Sim.DevSetTime(1, ESeason::Spring, 1, 5));
        const TPair<EWeather, int32> TwoSpells[] = {{EWeather::Clear, 10000}, {EWeather::Rain, 134000}};
        TestTrue(TEXT("T-CORE-06: repeated unaligned install spells"),
                 Sim.DevSetSeasonSpells(ESeason::Spring, TwoSpells, EWeather::Clear));

        TestTrue(TEXT("T-CORE-06: DevSetWeather Rain at tick 5"), Sim.DevSetWeather(EWeather::Rain));
        Sim.AdvanceTicks(3010);
        TestEqual(TEXT("T-CORE-06: at tick 3015"), Sim.GetTick(), int64(3015));

        Sim.DevSetSurface(500000, 0);
        TestTrue(TEXT("T-CORE-06: DevSetWeather Mist at tick 3015"), Sim.DevSetWeather(EWeather::Mist));
        Sim.AdvanceTicks(5);
        TestEqual(TEXT("T-CORE-06: step [3010,3020) uses prior Rain override"), Sim.GetSurface().WetnessPpm, 505000);
    }
#endif
    return true;
}

// T-CORE-07: Surface wetness and snow math plus partition-independence across chunkings and speeds.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCoreSurfaceAndPartitionTest,
                                 "Murim.Core.T_CORE_07_SurfaceAndPartitionIndependence", CoreTestFlags)

bool FMurimCoreSurfaceAndPartitionTest::RunTest(const FString& Parameters)
{
#if !UE_BUILD_SHIPPING
    {
        FWorldSim Sim(1);
        Sim.SetHold(EHold::Loading, false);
        TestTrue(TEXT("T-CORE-07: Spring tick 0"), Sim.DevSetTime(1, ESeason::Spring, 1, 0));
        const TPair<EWeather, int32> RainAndDry[] = {{EWeather::Rain, 2000}, {EWeather::Clear, 142000}};
        TestTrue(TEXT("T-CORE-07: set Rain+Clear"),
                 Sim.DevSetSeasonSpells(ESeason::Spring, RainAndDry, EWeather::Rain));
        Sim.DevSetSurface(0, 0);

        Sim.AdvanceTicks(1000);
        TestEqual(TEXT("T-CORE-07: Rain 1000 ticks wet == 500000"), Sim.GetSurface().WetnessPpm, 500000);
        Sim.AdvanceTicks(1000);
        TestEqual(TEXT("T-CORE-07: Rain 2000 ticks wet == 1000000"), Sim.GetSurface().WetnessPpm, 1000000);

        const TPair<EWeather, int32> DryOnly[] = {{EWeather::Clear, 144000}};
        TestTrue(TEXT("T-CORE-07: set Clear"), Sim.DevSetSeasonSpells(ESeason::Spring, DryOnly, EWeather::Clear));
        Sim.AdvanceTicks(3000);
        TestEqual(TEXT("T-CORE-07: 3000 dry ticks wet == 499900"), Sim.GetSurface().WetnessPpm, 499900);
    }

    {
        FWorldSim Sim(1);
        Sim.SetHold(EHold::Loading, false);
        TestTrue(TEXT("T-CORE-07: Winter tick 0"), Sim.DevSetTime(1, ESeason::Winter, 1, 0));
        const TPair<EWeather, int32> SnowOnly[] = {{EWeather::Snow, 144000}};
        TestTrue(TEXT("T-CORE-07: set Snow"), Sim.DevSetSeasonSpells(ESeason::Winter, SnowOnly, EWeather::Snow));
        Sim.DevSetSurface(0, 0);
        Sim.AdvanceTicks(2000);
        TestEqual(TEXT("T-CORE-07: Snow 2000 ticks snow == 500000"), Sim.GetSurface().SnowPpm, 500000);

        const TPair<EWeather, int32> ClearWinter[] = {{EWeather::Clear, 144000}};
        TestTrue(TEXT("T-CORE-07: set Clear Winter"),
                 Sim.DevSetSeasonSpells(ESeason::Winter, ClearWinter, EWeather::Clear));
        Sim.DevSetSurface(0, 1000000);
        Sim.AdvanceTicks(12000);
        TestEqual(TEXT("T-CORE-07: Winter melt 12000 ticks snow == 499600"), Sim.GetSurface().SnowPpm, 499600);

        const TPair<EWeather, int32> RainWinter[] = {{EWeather::Rain, 144000}};
        TestTrue(TEXT("T-CORE-07: set Rain Winter"),
                 Sim.DevSetSeasonSpells(ESeason::Winter, RainWinter, EWeather::Rain));
        Sim.DevSetSurface(0, 1000000);
        Sim.AdvanceTicks(1500);
        TestEqual(TEXT("T-CORE-07: Rain on Snow 1500 ticks snow == 437350"), Sim.GetSurface().SnowPpm, 437350);
    }

    {
        FWorldSim Sim(1);
        Sim.SetHold(EHold::Loading, false);
        TestTrue(TEXT("T-CORE-07: Spring tick 0 for snow melt"), Sim.DevSetTime(1, ESeason::Spring, 1, 0));
        const TPair<EWeather, int32> ClearSpring[] = {{EWeather::Clear, 144000}};
        TestTrue(TEXT("T-CORE-07: set Clear Spring"),
                 Sim.DevSetSeasonSpells(ESeason::Spring, ClearSpring, EWeather::Clear));
        Sim.DevSetSurface(0, 1000000);
        Sim.AdvanceTicks(3000);
        TestEqual(TEXT("T-CORE-07: Spring snow melt 3000 snow == 0"), Sim.GetSurface().SnowPpm, 0);
        TestEqual(TEXT("T-CORE-07: Spring snow melt 3000 wet == 297333"), Sim.GetSurface().WetnessPpm, 297333);
    }

    {
        const int64 StartTick = 120000;
        const int64 RunTicks = 60000;

        auto MakeAlignedSim = [StartTick](EClockSpeed Speed) -> FWorldSim
        {
            FWorldSim S(7);
            S.SetHold(EHold::Loading, false);
            S.AdvanceTicks(StartTick - S.GetTick());
            S.SelectSpeed(Speed);
            return S;
        };

        FWorldSim Ref = MakeAlignedSim(EClockSpeed::Ordinary);
        Ref.AdvanceTicks(RunTicks);

        FWorldSim By7 = MakeAlignedSim(EClockSpeed::Ordinary);
        int64 Rem = RunTicks;
        for (int32 i = 0; i < 6; ++i)
        {
            By7.AdvanceTicks(RunTicks / 7);
            Rem -= RunTicks / 7;
        }
        By7.AdvanceTicks(Rem);
        TestTrue(TEXT("T-CORE-07: 7-call partition identical"), SimStatesEqual(Ref, By7));

        FWorldSim By240 = MakeAlignedSim(EClockSpeed::Ordinary);
        for (int32 i = 0; i < 240; ++i)
        {
            By240.AdvanceTicks(250);
        }
        TestTrue(TEXT("T-CORE-07: 240-call partition identical"), SimStatesEqual(Ref, By240));

        FWorldSim By60k = MakeAlignedSim(EClockSpeed::Ordinary);
        for (int32 i = 0; i < 60000; ++i)
        {
            By60k.AdvanceTicks(1);
        }
        TestTrue(TEXT("T-CORE-07: 60000-call partition identical"), SimStatesEqual(Ref, By60k));

        const EClockSpeed Speeds[] = {EClockSpeed::Ordinary, EClockSpeed::Fast, EClockSpeed::Fastest};
        const int32 CallsAtPointOne[] = {6000, 2000, 750};
        for (int32 Idx = 0; Idx < 3; ++Idx)
        {
            FWorldSim ByDt = MakeAlignedSim(Speeds[Idx]);
            for (int32 Call = 0; Call < CallsAtPointOne[Idx]; ++Call)
            {
                ByDt.Advance(0.1);
            }
            TestTrue(TEXT("T-CORE-07: Advance(0.1) partition identical"), SimStatesEqual(Ref, ByDt));
        }
    }
#endif
    return true;
}

// T-CORE-08: Config field range validation, bag rules, and cross-file validation rules.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCoreConfigValidationTest, "Murim.Core.T_CORE_08_ConfigValidation", CoreTestFlags)

bool FMurimCoreConfigValidationTest::RunTest(const FString& Parameters)
{
    const FClockConfig DefaultClock;
    const FWeatherConfig DefaultWeather;
    TestFalse(TEXT("T-CORE-08: default clock valid"), DefaultClock.Validate().IsSet());
    TestFalse(TEXT("T-CORE-08: default weather valid"), DefaultWeather.Validate().IsSet());
    TestFalse(TEXT("T-CORE-08: default cross-rules valid"),
              ValidateClockWeatherCrossRules(DefaultClock, DefaultWeather).IsSet());

    auto ExpectClockFail = [this](const FClockConfig& Cfg, const TCHAR* ExpectedField)
    {
        const TOptional<FString> Res = Cfg.Validate();
        TestTrue(ExpectedField, Res.IsSet() && Res.GetValue() == ExpectedField);
    };

    {
        FClockConfig C = DefaultClock;
        C.OrdinaryTicksPerSecond = 9;
        ExpectClockFail(C, TEXT("ordinaryTicksPerSecond"));
        C.OrdinaryTicksPerSecond = 1001;
        ExpectClockFail(C, TEXT("ordinaryTicksPerSecond"));
    }
    {
        FClockConfig C = DefaultClock;
        C.SpeedMultipliers = {1, 3};
        ExpectClockFail(C, TEXT("speedMultipliers"));
        C.SpeedMultipliers = {1, 3, 8, 12};
        ExpectClockFail(C, TEXT("speedMultipliers"));
        C.SpeedMultipliers = {3, 3, 8};
        ExpectClockFail(C, TEXT("speedMultipliers"));
        C.SpeedMultipliers = {0, 3, 8};
        ExpectClockFail(C, TEXT("speedMultipliers"));
        C.SpeedMultipliers = {1, 3, 65};
        ExpectClockFail(C, TEXT("speedMultipliers"));
    }
    {
        FClockConfig C = DefaultClock;
        C.DaysPerSeason = 1;
        ExpectClockFail(C, TEXT("daysPerSeason"));
        C.DaysPerSeason = 31;
        ExpectClockFail(C, TEXT("daysPerSeason"));
    }
    {
        FClockConfig C = DefaultClock;
        C.StartTickOfDay = 1999;
        ExpectClockFail(C, TEXT("startTickOfDay"));
        C.StartTickOfDay = 5001;
        ExpectClockFail(C, TEXT("startTickOfDay"));
    }
    {
        FClockConfig C = DefaultClock;
        C.SeasonBlendTicks = 999;
        ExpectClockFail(C, TEXT("seasonBlendTicks"));
        C.SeasonBlendTicks = C.DaysPerSeason * TicksPerDay - C.StartTickOfDay;
        ExpectClockFail(C, TEXT("seasonBlendTicks"));
    }
    {
        FClockConfig C = DefaultClock;
        C.LeafRampTicks = 999;
        ExpectClockFail(C, TEXT("leafRampTicks"));
        C.LeafRampTicks = C.DaysPerSeason * 12000 + 1;
        ExpectClockFail(C, TEXT("leafRampTicks"));
    }
    {
        FClockConfig C = DefaultClock;
        C.MaxRealDeltaSeconds = 0.049;
        ExpectClockFail(C, TEXT("maxRealDeltaSeconds"));
        C.MaxRealDeltaSeconds = 1.001;
        ExpectClockFail(C, TEXT("maxRealDeltaSeconds"));
    }

    auto ExpectWeatherFail = [this](const FWeatherConfig& Cfg, const TCHAR* ExpectedField)
    {
        const TOptional<FString> Res = Cfg.Validate();
        TestTrue(ExpectedField, Res.IsSet() && Res.GetValue() == ExpectedField);
    };

    {
        FWeatherConfig W = DefaultWeather;
        W.SpellsPerSeason = 4;
        ExpectWeatherFail(W, TEXT("spellsPerSeason"));
        W.SpellsPerSeason = 33;
        ExpectWeatherFail(W, TEXT("spellsPerSeason"));
    }
    {
        FWeatherConfig W = DefaultWeather;
        W.BagSpring = {2, 1, 2, 2, 0};
        ExpectWeatherFail(W, TEXT("bagSpring"));
        W.BagSpring = {3, 0, 2, 3, 0};
        ExpectWeatherFail(W, TEXT("bagSpring"));
        W.BagSpring = {2, 1, 2, 2, 1};
        ExpectWeatherFail(W, TEXT("bagSpring"));
        W.BagSpring = {1073741824, 1073741824, 1073741824, 1073741832, 0};
        ExpectWeatherFail(W, TEXT("bagSpring"));
        W.BagSpring = {3, 1, 2, 2, -1};
        ExpectWeatherFail(W, TEXT("bagSpring"));
    }
    {
        FWeatherConfig W = DefaultWeather;
        W.BagSummer = {3, 1, 2, 1};
        ExpectWeatherFail(W, TEXT("bagSummer"));
    }
    {
        FWeatherConfig W = DefaultWeather;
        W.BagAutumn = {3, 2, 1, 1, 1};
        ExpectWeatherFail(W, TEXT("bagAutumn"));
    }
    {
        FWeatherConfig W = DefaultWeather;
        W.BagWinter = {3, 2, 2, 1, 0};
        ExpectWeatherFail(W, TEXT("bagWinter"));
        W.BagWinter = {1, 1, 1, 1, 1073741825};
        ExpectWeatherFail(W, TEXT("bagWinter"));
    }
    {
        FWeatherConfig W = DefaultWeather;
        W.MinSpellTicks = 1999;
        ExpectWeatherFail(W, TEXT("minSpellTicks"));
        W.MinSpellTicks = 48001;
        ExpectWeatherFail(W, TEXT("minSpellTicks"));
    }
    {
        FWeatherConfig W = DefaultWeather;
        W.SpellUnitTicks = 99;
        ExpectWeatherFail(W, TEXT("spellUnitTicks"));
        W.SpellUnitTicks = 8001;
        ExpectWeatherFail(W, TEXT("spellUnitTicks"));
    }
    {
        FWeatherConfig W = DefaultWeather;
        W.TransitionTicks = 499;
        ExpectWeatherFail(W, TEXT("transitionTicks"));
        W.TransitionTicks = W.MinSpellTicks + 1;
        ExpectWeatherFail(W, TEXT("transitionTicks"));
    }

    auto CheckRateBounds =
        [&DefaultWeather, &ExpectWeatherFail](int32 FWeatherConfig::* Member, const TCHAR* Name, int32 MinVal)
    {
        FWeatherConfig Low = DefaultWeather;
        Low.*Member = MinVal - 1;
        ExpectWeatherFail(Low, Name);
        FWeatherConfig High = DefaultWeather;
        High.*Member = MaxSurfacePpm + 1;
        ExpectWeatherFail(High, Name);
    };
    CheckRateBounds(&FWeatherConfig::WetGainPerStep, TEXT("wetGainPerStep"), 1);
    CheckRateBounds(&FWeatherConfig::WetFromMeltPerStep, TEXT("wetFromMeltPerStep"), 0);
    CheckRateBounds(&FWeatherConfig::DryPerStep, TEXT("dryPerStep"), 1);
    CheckRateBounds(&FWeatherConfig::SnowGainPerStep, TEXT("snowGainPerStep"), 1);
    CheckRateBounds(&FWeatherConfig::SnowMeltWinterPerStep, TEXT("snowMeltWinterPerStep"), 1);
    CheckRateBounds(&FWeatherConfig::SnowMeltOtherPerStep, TEXT("snowMeltOtherPerStep"), 1);
    CheckRateBounds(&FWeatherConfig::SnowMeltRainPerStep, TEXT("snowMeltRainPerStep"), 1);

    {
        FClockConfig C = DefaultClock;
        FWeatherConfig W = DefaultWeather;
        C.StartTickOfDay = 4000;
        W.MinSpellTicks = 4000;
        const TOptional<FString> Cross1 = ValidateClockWeatherCrossRules(C, W);
        TestTrue(TEXT("T-CORE-08: startTickOfDay < minSpellTicks"),
                 Cross1.IsSet() && Cross1.GetValue() == TEXT("minSpellTicks"));
    }
    {
        FClockConfig C = DefaultClock;
        FWeatherConfig W = DefaultWeather;
        W.SpellUnitTicks = 700;
        const TOptional<FString> Cross2 = ValidateClockWeatherCrossRules(C, W);
        TestTrue(TEXT("T-CORE-08: spellUnitTicks remainder"),
                 Cross2.IsSet() && Cross2.GetValue() == TEXT("spellUnitTicks"));
    }
    {
        FClockConfig C = DefaultClock;
        FWeatherConfig W = DefaultWeather;
        C.DaysPerSeason = 2;
        const TOptional<FString> Cross3 = ValidateClockWeatherCrossRules(C, W);
        TestTrue(TEXT("T-CORE-08: negative remainder"), Cross3.IsSet() && Cross3.GetValue() == TEXT("minSpellTicks"));
    }

    return true;
}

// T-CORE-09: Config validation and cross-rules with extreme boundary values, non-finite doubles, and swapped bounds.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCoreExtremeConfigBoundaryTest, "Murim.Core.T_CORE_09_ExtremeConfigBoundaries",
                                 CoreTestFlags)

bool FMurimCoreExtremeConfigBoundaryTest::RunTest(const FString& Parameters)
{
    const FClockConfig DefaultClock;
    const FWeatherConfig DefaultWeather;

    auto ExpectClockFail = [this](const FClockConfig& Cfg, const TCHAR* ExpectedField, const TCHAR* CaseLabel)
    {
        const TOptional<FString> Res = Cfg.Validate();
        TestTrue(FString::Printf(TEXT("T-CORE-09 clock [%s] rejected"), CaseLabel), Res.IsSet());
        if (Res.IsSet())
        {
            TestEqual(FString::Printf(TEXT("T-CORE-09 clock [%s] field"), CaseLabel), Res.GetValue(),
                      FString(ExpectedField));
        }
    };

    auto ExpectWeatherFail = [this](const FWeatherConfig& Cfg, const TCHAR* ExpectedField, const TCHAR* CaseLabel)
    {
        const TOptional<FString> Res = Cfg.Validate();
        TestTrue(FString::Printf(TEXT("T-CORE-09 weather [%s] rejected"), CaseLabel), Res.IsSet());
        if (Res.IsSet())
        {
            TestEqual(FString::Printf(TEXT("T-CORE-09 weather [%s] field"), CaseLabel), Res.GetValue(),
                      FString(ExpectedField));
        }
    };

    auto ExpectCrossFail = [this](const FClockConfig& Clk, const FWeatherConfig& Wth, const TCHAR* ExpectedField,
                                  const TCHAR* CaseLabel)
    {
        const TOptional<FString> Res = ValidateClockWeatherCrossRules(Clk, Wth);
        TestTrue(FString::Printf(TEXT("T-CORE-09 cross [%s] rejected"), CaseLabel), Res.IsSet());
        if (Res.IsSet())
        {
            TestEqual(FString::Printf(TEXT("T-CORE-09 cross [%s] field"), CaseLabel), Res.GetValue(),
                      FString(ExpectedField));
        }
    };

    // Valid extreme inclusive boundaries for FClockConfig.
    {
        FClockConfig MinValid = DefaultClock;
        MinValid.OrdinaryTicksPerSecond = 10;
        MinValid.SpeedMultipliers = {1, 2, 3};
        MinValid.DaysPerSeason = 2;
        MinValid.StartTickOfDay = 2000;
        MinValid.SeasonBlendTicks = 1000;
        MinValid.LeafRampTicks = 1000;
        MinValid.MaxRealDeltaSeconds = 0.05;
        TestFalse(TEXT("T-CORE-09: min valid FClockConfig passes"), MinValid.Validate().IsSet());

        FClockConfig MaxValid = DefaultClock;
        MaxValid.OrdinaryTicksPerSecond = 1000;
        MaxValid.SpeedMultipliers = {62, 63, 64};
        MaxValid.DaysPerSeason = 30;
        MaxValid.StartTickOfDay = 5000;
        MaxValid.SeasonBlendTicks = 30 * TicksPerDay - 5000 - 1;
        MaxValid.LeafRampTicks = 30 * 12000;
        MaxValid.MaxRealDeltaSeconds = 1.0;
        TestFalse(TEXT("T-CORE-09: max valid FClockConfig passes"), MaxValid.Validate().IsSet());
    }

    // Extreme integer boundaries on FClockConfig fields.
    const int32 ExtremeInts[] = {MIN_int32, -1000, -1, 0, MAX_int32};
    for (const int32 Val : ExtremeInts)
    {
        {
            FClockConfig C = DefaultClock;
            C.OrdinaryTicksPerSecond = Val;
            ExpectClockFail(C, TEXT("ordinaryTicksPerSecond"), TEXT("ordinaryTicksPerSecond extreme"));
        }
        {
            FClockConfig C = DefaultClock;
            C.DaysPerSeason = Val;
            ExpectClockFail(C, TEXT("daysPerSeason"), TEXT("daysPerSeason extreme"));
        }
        {
            FClockConfig C = DefaultClock;
            C.StartTickOfDay = Val;
            ExpectClockFail(C, TEXT("startTickOfDay"), TEXT("startTickOfDay extreme"));
        }
        {
            FClockConfig C = DefaultClock;
            C.SeasonBlendTicks = Val;
            ExpectClockFail(C, TEXT("seasonBlendTicks"), TEXT("seasonBlendTicks extreme"));
        }
        {
            FClockConfig C = DefaultClock;
            C.LeafRampTicks = Val;
            ExpectClockFail(C, TEXT("leafRampTicks"), TEXT("leafRampTicks extreme"));
        }
        {
            FClockConfig C = DefaultClock;
            C.SpeedMultipliers = {Val, 3, 8};
            if (Val < 1 || Val >= 3)
            {
                ExpectClockFail(C, TEXT("speedMultipliers"), TEXT("speedMultipliers[0] extreme"));
            }
            C.SpeedMultipliers = {1, 3, Val};
            if (Val <= 3 || Val > 64)
            {
                ExpectClockFail(C, TEXT("speedMultipliers"), TEXT("speedMultipliers[2] extreme"));
            }
        }
    }

    // Swapped / empty / unsorted SpeedMultipliers and dependent SeasonBlendTicks/LeafRampTicks limits.
    {
        FClockConfig C = DefaultClock;
        C.SpeedMultipliers.Empty();
        ExpectClockFail(C, TEXT("speedMultipliers"), TEXT("empty speedMultipliers"));
        C.SpeedMultipliers = {8, 3, 1};
        ExpectClockFail(C, TEXT("speedMultipliers"), TEXT("reversed speedMultipliers"));
    }
    {
        FClockConfig C = DefaultClock;
        C.DaysPerSeason = 2;
        C.StartTickOfDay = 5000;
        C.SeasonBlendTicks = 2 * TicksPerDay - 5000;
        ExpectClockFail(C, TEXT("seasonBlendTicks"), TEXT("seasonBlendTicks exceeds Days*24000-Start"));
        C.SeasonBlendTicks = 1000;
        C.LeafRampTicks = 2 * 12000 + 1;
        ExpectClockFail(C, TEXT("leafRampTicks"), TEXT("leafRampTicks exceeds Days*12000"));
    }

    // Extreme doubles (0, -0, negative, NaN, +Inf, -Inf, DBL_MAX) on MaxRealDeltaSeconds.
    const double ExtremeDoubles[] = {
        0.0,
        -0.0,
        -1.0,
        -std::numeric_limits<double>::max(),
        std::numeric_limits<double>::max(),
        std::numeric_limits<double>::quiet_NaN(),
        std::numeric_limits<double>::infinity(),
        -std::numeric_limits<double>::infinity(),
    };
    for (const double Val : ExtremeDoubles)
    {
        FClockConfig C = DefaultClock;
        C.MaxRealDeltaSeconds = Val;
        ExpectClockFail(C, TEXT("maxRealDeltaSeconds"), TEXT("maxRealDeltaSeconds extreme"));
    }

    // Valid extreme inclusive boundaries for FWeatherConfig.
    {
        FWeatherConfig MinW = DefaultWeather;
        MinW.SpellsPerSeason = 5;
        MinW.BagSpring = {1, 2, 1, 1, 0};
        MinW.BagSummer = {1, 1, 2, 1, 0};
        MinW.BagAutumn = {2, 1, 1, 1, 0};
        MinW.BagWinter = {1, 1, 1, 1, 1};
        MinW.MinSpellTicks = 2000;
        MinW.SpellUnitTicks = 100;
        MinW.TransitionTicks = 500;
        MinW.WetGainPerStep = 1;
        MinW.WetFromMeltPerStep = 0;
        MinW.DryPerStep = 1;
        MinW.SnowGainPerStep = 1;
        MinW.SnowMeltWinterPerStep = 1;
        MinW.SnowMeltOtherPerStep = 1;
        MinW.SnowMeltRainPerStep = 1;
        TestFalse(TEXT("T-CORE-09: min valid FWeatherConfig passes"), MinW.Validate().IsSet());

        FWeatherConfig MaxW = DefaultWeather;
        MaxW.SpellsPerSeason = 32;
        MaxW.BagSpring = {29, 1, 1, 1, 0};
        MaxW.BagSummer = {1, 29, 1, 1, 0};
        MaxW.BagAutumn = {1, 1, 29, 1, 0};
        MaxW.BagWinter = {1, 1, 1, 1, 28};
        MaxW.MinSpellTicks = 48000;
        MaxW.SpellUnitTicks = 8000;
        MaxW.TransitionTicks = 48000;
        MaxW.WetGainPerStep = MaxSurfacePpm;
        MaxW.WetFromMeltPerStep = MaxSurfacePpm;
        MaxW.DryPerStep = MaxSurfacePpm;
        MaxW.SnowGainPerStep = MaxSurfacePpm;
        MaxW.SnowMeltWinterPerStep = MaxSurfacePpm;
        MaxW.SnowMeltOtherPerStep = MaxSurfacePpm;
        MaxW.SnowMeltRainPerStep = MaxSurfacePpm;
        TestFalse(TEXT("T-CORE-09: max valid FWeatherConfig passes"), MaxW.Validate().IsSet());
    }

    // Extreme integer boundaries on FWeatherConfig fields.
    for (const int32 Val : ExtremeInts)
    {
        {
            FWeatherConfig W = DefaultWeather;
            W.SpellsPerSeason = Val;
            ExpectWeatherFail(W, TEXT("spellsPerSeason"), TEXT("spellsPerSeason extreme"));
        }
        {
            FWeatherConfig W = DefaultWeather;
            W.BagSpring = {Val, 1, 2, 2, 0};
            ExpectWeatherFail(W, TEXT("bagSpring"), TEXT("bagSpring extreme"));
        }
        {
            FWeatherConfig W = DefaultWeather;
            W.BagWinter = {2, 2, 1, 1, Val};
            ExpectWeatherFail(W, TEXT("bagWinter"), TEXT("bagWinter snow extreme"));
        }
        {
            FWeatherConfig W = DefaultWeather;
            W.MinSpellTicks = Val;
            ExpectWeatherFail(W, TEXT("minSpellTicks"), TEXT("minSpellTicks extreme"));
        }
        {
            FWeatherConfig W = DefaultWeather;
            W.SpellUnitTicks = Val;
            ExpectWeatherFail(W, TEXT("spellUnitTicks"), TEXT("spellUnitTicks extreme"));
        }
        {
            FWeatherConfig W = DefaultWeather;
            W.TransitionTicks = Val;
            ExpectWeatherFail(W, TEXT("transitionTicks"), TEXT("transitionTicks extreme"));
        }

        {
            FWeatherConfig W = DefaultWeather;
            W.WetGainPerStep = Val;
            ExpectWeatherFail(W, TEXT("wetGainPerStep"), TEXT("wetGainPerStep extreme"));
        }
        if (Val != 0)
        {
            FWeatherConfig W = DefaultWeather;
            W.WetFromMeltPerStep = Val;
            ExpectWeatherFail(W, TEXT("wetFromMeltPerStep"), TEXT("wetFromMeltPerStep extreme"));
        }
        {
            FWeatherConfig W = DefaultWeather;
            W.DryPerStep = Val;
            ExpectWeatherFail(W, TEXT("dryPerStep"), TEXT("dryPerStep extreme"));
        }
        {
            FWeatherConfig W = DefaultWeather;
            W.SnowGainPerStep = Val;
            ExpectWeatherFail(W, TEXT("snowGainPerStep"), TEXT("snowGainPerStep extreme"));
        }
        {
            FWeatherConfig W = DefaultWeather;
            W.SnowMeltWinterPerStep = Val;
            ExpectWeatherFail(W, TEXT("snowMeltWinterPerStep"), TEXT("snowMeltWinterPerStep extreme"));
        }
        {
            FWeatherConfig W = DefaultWeather;
            W.SnowMeltOtherPerStep = Val;
            ExpectWeatherFail(W, TEXT("snowMeltOtherPerStep"), TEXT("snowMeltOtherPerStep extreme"));
        }
        {
            FWeatherConfig W = DefaultWeather;
            W.SnowMeltRainPerStep = Val;
            ExpectWeatherFail(W, TEXT("snowMeltRainPerStep"), TEXT("snowMeltRainPerStep extreme"));
        }
    }

    // Empty / oversized / snow-rule bags and swapped TransitionTicks > MinSpellTicks bound.
    {
        FWeatherConfig W = DefaultWeather;
        W.BagSpring.Empty();
        ExpectWeatherFail(W, TEXT("bagSpring"), TEXT("empty bagSpring"));
        W = DefaultWeather;
        W.BagSummer = {4, 1, 2, 1, 0, 0};
        ExpectWeatherFail(W, TEXT("bagSummer"), TEXT("6-element bagSummer"));
        W = DefaultWeather;
        W.MinSpellTicks = 2000;
        W.TransitionTicks = 3000; // Swapped relative to MinSpellTicks ceiling.
        ExpectWeatherFail(W, TEXT("transitionTicks"), TEXT("transitionTicks > minSpellTicks"));
    }

    // Extreme cross-rule checks: zero/negative SpellUnitTicks, MIN_int32/MAX_int32, non-divisible remainder,
    // and swapped bounds.
    {
        FClockConfig C = DefaultClock;
        FWeatherConfig W = DefaultWeather;
        W.SpellUnitTicks = 0;
        ExpectCrossFail(C, W, TEXT("spellUnitTicks"), TEXT("SpellUnitTicks == 0"));

        W.SpellUnitTicks = -1;
        ExpectCrossFail(C, W, TEXT("spellUnitTicks"), TEXT("SpellUnitTicks == -1"));

        W.SpellUnitTicks = MIN_int32;
        ExpectCrossFail(C, W, TEXT("spellUnitTicks"), TEXT("SpellUnitTicks == MIN_int32"));
    }
    {
        FClockConfig C = DefaultClock;
        FWeatherConfig W = DefaultWeather;
        W.SpellUnitTicks = 7999; // 144000 - 64000 = 80000; 80000 % 7999 != 0
        ExpectCrossFail(C, W, TEXT("spellUnitTicks"), TEXT("Remainder % SpellUnitTicks != 0"));

        C.DaysPerSeason = 7; // SeasonTicks = 168000, Remainder = 104000; 104000 % 3000 != 0
        W.SpellUnitTicks = 3000;
        ExpectCrossFail(C, W, TEXT("spellUnitTicks"), TEXT("7-day season non-divisible"));
    }
    {
        FClockConfig C = DefaultClock;
        FWeatherConfig W = DefaultWeather;
        C.StartTickOfDay = 5000;
        W.MinSpellTicks = 2000; // StartTickOfDay >= MinSpellTicks (swapped bound)
        ExpectCrossFail(C, W, TEXT("minSpellTicks"), TEXT("StartTickOfDay >= MinSpellTicks"));

        C.StartTickOfDay = MAX_int32;
        W.MinSpellTicks = MAX_int32;
        ExpectCrossFail(C, W, TEXT("minSpellTicks"), TEXT("MAX_int32 StartTickOfDay == MinSpellTicks"));

        C.StartTickOfDay = MIN_int32;
        W.MinSpellTicks = MIN_int32;
        ExpectCrossFail(C, W, TEXT("minSpellTicks"), TEXT("MIN_int32 StartTickOfDay == MinSpellTicks"));

        C.StartTickOfDay = MIN_int32;
        C.DaysPerSeason = MAX_int32;
        W.SpellsPerSeason = MAX_int32;
        W.MinSpellTicks = MAX_int32;
        W.SpellUnitTicks = MAX_int32;
        ExpectCrossFail(C, W, TEXT("minSpellTicks"), TEXT("MAX_int32 product remainder negative without overflow"));

        C.StartTickOfDay = MIN_int32;
        C.DaysPerSeason = MIN_int32;
        W.SpellsPerSeason = MIN_int32;
        W.MinSpellTicks = MAX_int32;
        W.SpellUnitTicks = 1;
        // (-2147483648 * 24000) - (-2147483648 * 2147483647) > 0, divisible by 1; must complete with no int64 UB.
        TestFalse(TEXT("T-CORE-09: MIN_int32*MAX_int32 cross-rule completes without overflow"),
                  ValidateClockWeatherCrossRules(C, W).IsSet());
    }

    return true;
}

// T-CORE-10: 10-year (40 seasons, 240 days, 5,760,000 ticks) deterministic simulation with mixed Advance/AdvanceTicks.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCoreTenYearDeterminismTest, "Murim.Core.T_CORE_10_TenYearDeterminism",
                                 CoreTestFlags)

bool FMurimCoreTenYearDeterminismTest::RunTest(const FString& Parameters)
{
    constexpr int32 TotalYears = 10;
    constexpr int32 SeasonsPerYear = NumSeasons;
    constexpr int32 TotalSeasons = TotalYears * SeasonsPerYear; // 40
    const int64 SeasonTicks = int64(FClockConfig().DaysPerSeason) * int64(TicksPerDay); // 144,000
    const int64 YearTicks = SeasonTicks * int64(SeasonsPerYear);                       // 576,000

    FWorldSim Sim42A(42);
    FWorldSim Sim42B(42);
    FWorldSim Sim43(43);
    Sim42A.SetHold(EHold::Loading, false);
    Sim42B.SetHold(EHold::Loading, false);
    Sim43.SetHold(EHold::Loading, false);

    // Year 1 Season 0 spell sequence: seed 42 matches itself, seed 43 diverges.
    bool bSeed43DivergedSeason0 = false;
    for (int32 SpellIdx = 0; SpellIdx < 8; ++SpellIdx)
    {
        const FWeatherSpell S42A = Sim42A.GetSpell(SpellIdx);
        const FWeatherSpell S42B = Sim42B.GetSpell(SpellIdx);
        const FWeatherSpell S43 = Sim43.GetSpell(SpellIdx);
        TestTrue(TEXT("T-CORE-10: seed 42 Season 0 spell weather identical"), S42A.Weather == S42B.Weather);
        TestEqual(TEXT("T-CORE-10: seed 42 Season 0 spell length identical"), S42A.LengthTicks, S42B.LengthTicks);
        if (S42A.Weather != S43.Weather || S42A.LengthTicks != S43.LengthTicks)
        {
            bSeed43DivergedSeason0 = true;
        }
    }
    TestTrue(TEXT("T-CORE-10: seed 43 diverges on Year 1 Season 0 spell sequence"), bSeed43DivergedSeason0);

    bool YearHasWeather42[NumWeatherTypes] = {};
    bool YearHasWeather43[NumWeatherTypes] = {};
    const EClockSpeed Speeds[] = {EClockSpeed::Ordinary, EClockSpeed::Fast, EClockSpeed::Fastest};

    for (int32 SeasonIdx = 0; SeasonIdx < TotalSeasons; ++SeasonIdx)
    {
        TestEqual(TEXT("T-CORE-10: Sim42A 8 spells"), Sim42A.GetCurrentSpellCount(), 8);
        TestEqual(TEXT("T-CORE-10: Sim42B 8 spells"), Sim42B.GetCurrentSpellCount(), 8);
        TestEqual(TEXT("T-CORE-10: Sim43 8 spells"), Sim43.GetCurrentSpellCount(), 8);

        for (int32 SpellIdx = 0; SpellIdx < 8; ++SpellIdx)
        {
            const FWeatherSpell S42A = Sim42A.GetSpell(SpellIdx);
            const FWeatherSpell S42B = Sim42B.GetSpell(SpellIdx);
            const FWeatherSpell S43 = Sim43.GetSpell(SpellIdx);
            TestTrue(TEXT("T-CORE-10: seed 42 spell weather identical across 40 seasons"),
                     S42A.Weather == S42B.Weather);
            TestEqual(TEXT("T-CORE-10: seed 42 spell length identical across 40 seasons"), S42A.LengthTicks,
                      S42B.LengthTicks);
            YearHasWeather42[static_cast<int32>(S42A.Weather)] = true;
            YearHasWeather43[static_cast<int32>(S43.Weather)] = true;
        }

        const int64 NextSeasonTick = int64(SeasonIdx + 1) * SeasonTicks;

        // Run 42A: mix Advance(1/60) at rotating speeds with AdvanceTicks chunks.
        Sim42A.SelectSpeed(Speeds[SeasonIdx % 3]);
        for (int32 Frame = 0; Frame < 900; ++Frame)
        {
            Sim42A.Advance(1.0 / 60.0);
        }
        if (Sim42A.GetTick() + 1777 < NextSeasonTick)
        {
            Sim42A.AdvanceTicks(1777);
        }
        Sim42A.AdvanceTicks(NextSeasonTick - Sim42A.GetTick());

        // Run 42B: different mix of Advance(1/60) frame counts/speeds and AdvanceTicks chunks.
        Sim42B.SelectSpeed(Speeds[(SeasonIdx + 1) % 3]);
        for (int32 Frame = 0; Frame < 450; ++Frame)
        {
            Sim42B.Advance(1.0 / 60.0);
        }
        Sim42B.SelectSpeed(Speeds[(SeasonIdx + 2) % 3]);
        for (int32 Frame = 0; Frame < 600; ++Frame)
        {
            Sim42B.Advance(1.0 / 60.0);
        }
        if (Sim42B.GetTick() + 5000 < NextSeasonTick)
        {
            Sim42B.AdvanceTicks(5000);
        }
        Sim42B.AdvanceTicks(NextSeasonTick - Sim42B.GetTick());

        // Run 43: advance to the same season boundary.
        Sim43.SelectSpeed(EClockSpeed::Fastest);
        for (int32 Frame = 0; Frame < 600; ++Frame)
        {
            Sim43.Advance(1.0 / 60.0);
        }
        Sim43.AdvanceTicks(NextSeasonTick - Sim43.GetTick());

        if ((SeasonIdx % SeasonsPerYear) == (SeasonsPerYear - 1))
        {
            const int32 CompletedYear = SeasonIdx / SeasonsPerYear + 1;
            for (int32 W = 0; W < NumWeatherTypes; ++W)
            {
                TestTrue(FString::Printf(TEXT("T-CORE-10: seed 42 year %d has weather %d"), CompletedYear, W),
                         YearHasWeather42[W]);
                TestTrue(FString::Printf(TEXT("T-CORE-10: seed 43 year %d has weather %d"), CompletedYear, W),
                         YearHasWeather43[W]);
                YearHasWeather42[W] = false;
                YearHasWeather43[W] = false;
            }

            const int64 ExpectedBoundaryTick = int64(CompletedYear) * YearTicks;
            TestEqual(TEXT("T-CORE-10: Sim42A year boundary tick"), Sim42A.GetTick(), ExpectedBoundaryTick);
            TestEqual(TEXT("T-CORE-10: Sim42B year boundary tick"), Sim42B.GetTick(), ExpectedBoundaryTick);

            const FCalendarDate D42A = Sim42A.GetDate();
            const FCalendarDate D42B = Sim42B.GetDate();
            TestEqual(TEXT("T-CORE-10: boundary Year"), D42A.Year, int64(CompletedYear + 1));
            TestTrue(TEXT("T-CORE-10: bit-identical Date at year boundary"), DatesEqual(D42A, D42B));

            const FSeasonBlend B42A = Sim42A.GetSeasonBlend();
            const FSeasonBlend B42B = Sim42B.GetSeasonBlend();
            TestTrue(TEXT("T-CORE-10: bit-identical SeasonBlend at year boundary"), SeasonBlendsEqual(B42A, B42B));

            const FWeatherSample W42A = Sim42A.GetWeather();
            const FWeatherSample W42B = Sim42B.GetWeather();
            TestTrue(TEXT("T-CORE-10: bit-identical WeatherSample at year boundary"), WeatherSamplesEqual(W42A, W42B));

            const FSurfaceState S42A = Sim42A.GetSurface();
            const FSurfaceState S42B = Sim42B.GetSurface();
            TestEqual(TEXT("T-CORE-10: bit-identical WetnessPpm at year boundary"), S42A.WetnessPpm, S42B.WetnessPpm);
            TestEqual(TEXT("T-CORE-10: bit-identical SnowPpm at year boundary"), S42A.SnowPpm, S42B.SnowPpm);
        }
    }

    // Advance the remaining 2,400 ticks so exactly 5,760,000 ticks have elapsed since StartTickOfDay (2,400).
    Sim42A.AdvanceTicks(2400);
    Sim42B.AdvanceTicks(2400);
    TestEqual(TEXT("T-CORE-10: final tick after 5,760,000 elapsed ticks"), Sim42A.GetTick(),
              YearTicks * int64(TotalYears) + int64(FClockConfig().StartTickOfDay));
    TestTrue(TEXT("T-CORE-10: bit-identical final state after 5,760,000 ticks"), SimStatesEqual(Sim42A, Sim42B));

    return true;
}

// T-CORE-11: Exhaustive 8-hold-bitmask x UserPaused x Speed (48 states) and all hold-flag permutations.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCoreHoldMatrixTest, "Murim.Core.T_CORE_11_ExhaustiveHoldMatrix", CoreTestFlags)

bool FMurimCoreHoldMatrixTest::RunTest(const FString& Parameters)
{
    const EHold HoldFlags[3] = {EHold::Loading, EHold::Menu, EHold::Unfocused};
    const EClockSpeed Speeds[3] = {EClockSpeed::Ordinary, EClockSpeed::Fast, EClockSpeed::Fastest};
    const int32 Permutations[6][3] = {
        {0, 1, 2}, {0, 2, 1}, {1, 0, 2}, {1, 2, 0}, {2, 0, 1}, {2, 1, 0},
    };

    auto ApplyHoldMask = [&HoldFlags](FWorldSim& Sim, uint8 Mask, const int32 Order[3])
    {
        for (int32 Step = 0; Step < 3; ++Step)
        {
            const int32 BitIdx = Order[Step];
            const bool bOn = (Mask & (1u << BitIdx)) != 0;
            Sim.SetHold(HoldFlags[BitIdx], bOn);
        }
    };

    // 1. All 48 states: 8 hold masks x 2 UserPaused x 3 Speeds.
    for (uint8 Mask = 0; Mask < 8; ++Mask)
    {
        for (int32 PausedInt = 0; PausedInt < 2; ++PausedInt)
        {
            const bool bUserPaused = (PausedInt != 0);
            for (const EClockSpeed Speed : Speeds)
            {
                FWorldSim Sim(1);
                Sim.SelectSpeed(Speed);
                if (bUserPaused)
                {
                    Sim.TogglePause();
                }
                ApplyHoldMask(Sim, Mask, Permutations[0]);

                const bool bExpectedRunning = (Mask == 0 && !bUserPaused);
                TestEqual(TEXT("T-CORE-11: Holds bitmask"), static_cast<uint8>(Sim.GetHolds()), Mask);
                TestEqual(TEXT("T-CORE-11: UserPaused preserved"), Sim.IsUserPaused(), bUserPaused);
                TestEqual(TEXT("T-CORE-11: Speed preserved"), static_cast<uint8>(Sim.GetSpeed()),
                          static_cast<uint8>(Speed));
                TestEqual(TEXT("T-CORE-11: IsRunning == (HoldMask == 0 && !UserPaused)"), Sim.IsRunning(),
                          bExpectedRunning);

                const int64 BeforeTick = Sim.GetTick();
                Sim.Advance(0.25);
                Sim.AdvanceTicks(100);
                if (bExpectedRunning)
                {
                    TestTrue(TEXT("T-CORE-11: ticks advance when running"), Sim.GetTick() > BeforeTick);
                }
                else
                {
                    TestEqual(TEXT("T-CORE-11: zero ticks advance when held or paused"), Sim.GetTick(), BeforeTick);
                }
            }
        }
    }

    // 2. Exhaustive mask-to-mask transitions across all 6 permutations of setting and clearing hold flags.
    for (int32 PausedInt = 0; PausedInt < 2; ++PausedInt)
    {
        const bool bUserPaused = (PausedInt != 0);
        for (const EClockSpeed Speed : Speeds)
        {
            for (uint8 FromMask = 0; FromMask < 8; ++FromMask)
            {
                for (uint8 ToMask = 0; ToMask < 8; ++ToMask)
                {
                    for (int32 PermIdx = 0; PermIdx < 6; ++PermIdx)
                    {
                        FWorldSim Sim(1);
                        Sim.SelectSpeed(Speed);
                        if (bUserPaused)
                        {
                            Sim.TogglePause();
                        }
                        ApplyHoldMask(Sim, FromMask, Permutations[PermIdx]);

                        uint8 TrackingMask = FromMask;
                        for (int32 Step = 0; Step < 3; ++Step)
                        {
                            const int32 BitIdx = Permutations[PermIdx][Step];
                            const bool bOn = (ToMask & (1u << BitIdx)) != 0;
                            Sim.SetHold(HoldFlags[BitIdx], bOn);
                            if (bOn)
                            {
                                TrackingMask |= static_cast<uint8>(1u << BitIdx);
                            }
                            else
                            {
                                TrackingMask &= static_cast<uint8>(~(1u << BitIdx));
                            }
                            TestEqual(TEXT("T-CORE-11: intermediate Holds match"), static_cast<uint8>(Sim.GetHolds()),
                                      TrackingMask);
                            TestEqual(TEXT("T-CORE-11: intermediate IsRunning"), Sim.IsRunning(),
                                      TrackingMask == 0 && !bUserPaused);
                        }

                        // Clear all holds in reverse-index permutation order and verify pre-hold state restoration.
                        ApplyHoldMask(Sim, 0, Permutations[5 - PermIdx]);
                        TestEqual(TEXT("T-CORE-11: cleared Holds == None"), static_cast<uint8>(Sim.GetHolds()),
                                  uint8(0));
                        TestEqual(TEXT("T-CORE-11: restored UserPaused"), Sim.IsUserPaused(), bUserPaused);
                        TestEqual(TEXT("T-CORE-11: restored Speed"), static_cast<uint8>(Sim.GetSpeed()),
                                  static_cast<uint8>(Speed));
                        TestEqual(TEXT("T-CORE-11: restored IsRunning"), Sim.IsRunning(), !bUserPaused);
                    }
                }
            }
        }
    }

    return true;
}

// T-CORE-12: Same-weather transitions, rapid 1-tick DevSetWeather overrides, and 100k-tick surface saturation clamps.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCoreWeatherAndSurfaceSaturationTest,
                                 "Murim.Core.T_CORE_12_WeatherAndSurfaceSaturation", CoreTestFlags)

bool FMurimCoreWeatherAndSurfaceSaturationTest::RunTest(const FString& Parameters)
{
#if !UE_BUILD_SHIPPING
    auto AssertValidSample = [this](const FWeatherSample& S, const TCHAR* Context)
    {
        TestTrue(Context, S.BlendPermille >= 0 && S.BlendPermille <= 1000);
        TestTrue(Context, S.RainPermille >= 0 && S.RainPermille <= 1000);
        TestTrue(Context, S.SnowPermille >= 0 && S.SnowPermille <= 1000);
        TestTrue(Context, S.RainPermille + S.SnowPermille <= 1000);
        const double BlendFloat = static_cast<double>(S.BlendPermille) / 1000.0;
        const double RainFloat = static_cast<double>(S.RainPermille) / 1000.0;
        const double SnowFloat = static_cast<double>(S.SnowPermille) / 1000.0;
        TestTrue(Context, FMath::IsFinite(BlendFloat) && BlendFloat >= 0.0 && BlendFloat <= 1.0);
        TestTrue(Context, FMath::IsFinite(RainFloat) && RainFloat >= 0.0 && RainFloat <= 1.0);
        TestTrue(Context, FMath::IsFinite(SnowFloat) && SnowFloat >= 0.0 && SnowFloat <= 1.0);
    };

    // 1. Same-weather transitions (Snow->Snow in Winter, Mist->Mist in Spring/Summer) preserve BlendPermille == 1000.
    {
        FWorldSim Sim(1);
        Sim.SetHold(EHold::Loading, false);
        TestTrue(TEXT("T-CORE-12: Winter tick 0"), Sim.DevSetTime(1, ESeason::Winter, 1, 0));
        const TPair<EWeather, int32> WinterSnowPairs[] = {
            {EWeather::Snow, 72000},
            {EWeather::Snow, 72000},
        };
        TestTrue(TEXT("T-CORE-12: Snow->Snow season setup"),
                 Sim.DevSetSeasonSpells(ESeason::Winter, WinterSnowPairs, EWeather::Snow));
        FWeatherSample S = Sim.GetWeather();
        TestEqual(TEXT("T-CORE-12: Snow->Snow at tick 0 Current"), static_cast<uint8>(S.Current),
                  static_cast<uint8>(EWeather::Snow));
        TestEqual(TEXT("T-CORE-12: Snow->Snow at tick 0 Blend == 1000"), S.BlendPermille, 1000);
        TestEqual(TEXT("T-CORE-12: Snow->Snow at tick 0 SnowPermille == 1000"), S.SnowPermille, 1000);

        Sim.AdvanceTicks(72000);
        S = Sim.GetWeather();
        TestEqual(TEXT("T-CORE-12: Snow->Snow spell boundary Blend == 1000"), S.BlendPermille, 1000);
        TestEqual(TEXT("T-CORE-12: Snow->Snow spell boundary SnowPermille == 1000"), S.SnowPermille, 1000);
        TestTrue(TEXT("T-CORE-12: DevSetWeather(Snow) on Snow succeeds"), Sim.DevSetWeather(EWeather::Snow));
        TestEqual(TEXT("T-CORE-12: DevSetWeather(Snow->Snow) Blend == 1000"), Sim.GetWeather().BlendPermille, 1000);

        TestTrue(TEXT("T-CORE-12: Spring tick 0"), Sim.DevSetTime(1, ESeason::Spring, 1, 0));
        const TPair<EWeather, int32> SpringMistPairs[] = {
            {EWeather::Mist, 72000},
            {EWeather::Mist, 72000},
        };
        TestTrue(TEXT("T-CORE-12: Mist->Mist season setup"),
                 Sim.DevSetSeasonSpells(ESeason::Spring, SpringMistPairs, EWeather::Mist));
        S = Sim.GetWeather();
        TestEqual(TEXT("T-CORE-12: Mist->Mist at tick 0 Blend == 1000"), S.BlendPermille, 1000);
        Sim.AdvanceTicks(72000);
        S = Sim.GetWeather();
        TestEqual(TEXT("T-CORE-12: Mist->Mist spell boundary Blend == 1000"), S.BlendPermille, 1000);
        TestEqual(TEXT("T-CORE-12: Mist->Mist RainPermille == 0"), S.RainPermille, 0);
        TestEqual(TEXT("T-CORE-12: Mist->Mist SnowPermille == 0"), S.SnowPermille, 0);
        TestTrue(TEXT("T-CORE-12: DevSetWeather(Mist) on Mist succeeds"), Sim.DevSetWeather(EWeather::Mist));
        TestEqual(TEXT("T-CORE-12: DevSetWeather(Mist->Mist) Blend == 1000"), Sim.GetWeather().BlendPermille, 1000);
    }

    // 2. Rapid 1-tick back-to-back DevSetWeather overrides and monotonic completion without NaN or negative weights.
    {
        FWorldSim Sim(1);
        Sim.SetHold(EHold::Loading, false);
        TestTrue(TEXT("T-CORE-12: jump to Winter for rapid overrides"), Sim.DevSetTime(1, ESeason::Winter, 1, 0));
        const TPair<EWeather, int32> LongClear[] = {{EWeather::Clear, 144000}};
        TestTrue(TEXT("T-CORE-12: install long Clear"),
                 Sim.DevSetSeasonSpells(ESeason::Winter, LongClear, EWeather::Clear));

        const EWeather RapidSequence[] = {
            EWeather::Rain,     EWeather::Snow,     EWeather::Mist, EWeather::Overcast, EWeather::Rain,
            EWeather::Clear,    EWeather::Snow,     EWeather::Rain, EWeather::Mist,     EWeather::Snow,
            EWeather::Overcast, EWeather::Rain,
        };
        for (const EWeather W : RapidSequence)
        {
            TestTrue(TEXT("T-CORE-12: rapid DevSetWeather succeeds"), Sim.DevSetWeather(W));
            AssertValidSample(Sim.GetWeather(), TEXT("T-CORE-12: rapid override sample valid"));
            Sim.AdvanceTicks(1);
            AssertValidSample(Sim.GetWeather(), TEXT("T-CORE-12: post-1-tick rapid override sample valid"));
        }

        // Transition from final Rain override to Snow, then step 1 tick at a time across full TransitionTicks.
        TestTrue(TEXT("T-CORE-12: DevSetWeather(Snow) after rapid sequence"), Sim.DevSetWeather(EWeather::Snow));
        FWeatherSample PrevSample = Sim.GetWeather();
        AssertValidSample(PrevSample, TEXT("T-CORE-12: Rain->Snow start sample valid"));
        TestEqual(TEXT("T-CORE-12: Rain->Snow Blend starts at 0"), PrevSample.BlendPermille, 0);
        TestEqual(TEXT("T-CORE-12: Rain->Snow RainPermille starts at 1000"), PrevSample.RainPermille, 1000);
        TestEqual(TEXT("T-CORE-12: Rain->Snow SnowPermille starts at 0"), PrevSample.SnowPermille, 0);

        const int32 TransitionTicks = Sim.GetWeatherConfig().TransitionTicks;
        for (int32 T = 1; T <= TransitionTicks + 10; ++T)
        {
            Sim.AdvanceTicks(1);
            const FWeatherSample Cur = Sim.GetWeather();
            AssertValidSample(Cur, TEXT("T-CORE-12: monotonic blend sample valid"));
            TestTrue(TEXT("T-CORE-12: BlendPermille monotonically non-decreasing"),
                     Cur.BlendPermille >= PrevSample.BlendPermille);
            TestTrue(TEXT("T-CORE-12: SnowPermille monotonically non-decreasing"),
                     Cur.SnowPermille >= PrevSample.SnowPermille);
            TestTrue(TEXT("T-CORE-12: RainPermille monotonically non-increasing"),
                     Cur.RainPermille <= PrevSample.RainPermille);
            PrevSample = Cur;
        }
        TestEqual(TEXT("T-CORE-12: Rain->Snow completes Blend == 1000"), PrevSample.BlendPermille, 1000);
        TestEqual(TEXT("T-CORE-12: Rain->Snow completes Snow == 1000"), PrevSample.SnowPermille, 1000);
        TestEqual(TEXT("T-CORE-12: Rain->Snow completes Rain == 0"), PrevSample.RainPermille, 0);
    }

    // 3. Surface saturation clamps [0, 1,000,000] over 100,000 Rain, Dry, and Snow ticks.
    auto AssertSurfaceInBounds = [this](const FSurfaceState& Surf, const TCHAR* Context)
    {
        TestTrue(Context, Surf.WetnessPpm >= 0 && Surf.WetnessPpm <= MaxSurfacePpm);
        TestTrue(Context, Surf.SnowPpm >= 0 && Surf.SnowPpm <= MaxSurfacePpm);
    };

    // 3a. 100,000 Rain ticks in Spring from (0, 0): saturates at 1,000,000 and blocks further gain.
    {
        FWorldSim Sim(1);
        Sim.SetHold(EHold::Loading, false);
        TestTrue(TEXT("T-CORE-12: Spring tick 0 for 100k Rain"), Sim.DevSetTime(1, ESeason::Spring, 1, 0));
        const TPair<EWeather, int32> RainAll[] = {{EWeather::Rain, 144000}};
        TestTrue(TEXT("T-CORE-12: install Spring Rain"),
                 Sim.DevSetSeasonSpells(ESeason::Spring, RainAll, EWeather::Rain));
        Sim.DevSetSurface(0, 0);

        for (int32 T = 0; T < 100000; T += 10)
        {
            Sim.AdvanceTicks(10);
            const FSurfaceState S = Sim.GetSurface();
            AssertSurfaceInBounds(S, TEXT("T-CORE-12: 100k Rain bounds"));
            if (T + 10 >= 2000)
            {
                TestEqual(TEXT("T-CORE-12: Wetness == 1,000,000 blocks further gain"), S.WetnessPpm, MaxSurfacePpm);
            }
            TestEqual(TEXT("T-CORE-12: Snow stays 0 during Spring Rain"), S.SnowPpm, 0);
        }
    }

    // 3b. 100,000 Dry (Clear) ticks in Spring from (1,000,000, 0): clamps at 0 without underflow.
    {
        FWorldSim Sim(1);
        Sim.SetHold(EHold::Loading, false);
        TestTrue(TEXT("T-CORE-12: Spring tick 0 for 100k Dry"), Sim.DevSetTime(1, ESeason::Spring, 1, 0));
        const TPair<EWeather, int32> ClearAll[] = {{EWeather::Clear, 144000}};
        TestTrue(TEXT("T-CORE-12: install Spring Clear"),
                 Sim.DevSetSeasonSpells(ESeason::Spring, ClearAll, EWeather::Clear));
        Sim.DevSetSurface(MaxSurfacePpm, 0);

        for (int32 T = 0; T < 100000; T += 10)
        {
            Sim.AdvanceTicks(10);
            const FSurfaceState S = Sim.GetSurface();
            AssertSurfaceInBounds(S, TEXT("T-CORE-12: 100k Dry bounds"));
            if (T + 10 >= 6000)
            {
                TestEqual(TEXT("T-CORE-12: Wetness == 0 blocks further drying"), S.WetnessPpm, 0);
            }
        }
    }

    // 3c. 100,000 Snow ticks in Winter from (0, 0): saturates at 1,000,000 and blocks further gain.
    {
        FWorldSim Sim(1);
        Sim.SetHold(EHold::Loading, false);
        TestTrue(TEXT("T-CORE-12: Winter tick 0 for 100k Snow"), Sim.DevSetTime(1, ESeason::Winter, 1, 0));
        const TPair<EWeather, int32> SnowAll[] = {{EWeather::Snow, 144000}};
        TestTrue(TEXT("T-CORE-12: install Winter Snow"),
                 Sim.DevSetSeasonSpells(ESeason::Winter, SnowAll, EWeather::Snow));
        Sim.DevSetSurface(0, 0);

        for (int32 T = 0; T < 100000; T += 10)
        {
            Sim.AdvanceTicks(10);
            const FSurfaceState S = Sim.GetSurface();
            AssertSurfaceInBounds(S, TEXT("T-CORE-12: 100k Snow bounds"));
            if (T + 10 >= 4000)
            {
                TestEqual(TEXT("T-CORE-12: Snow == 1,000,000 blocks further gain"), S.SnowPpm, MaxSurfacePpm);
            }
        }
    }

    // 3d. 100,000 Dry (Clear) ticks in Winter from (0, 1,000,000): melt-to-wet saturation & clamp to (0, 0).
    {
        FWorldSim Sim(1);
        Sim.SetHold(EHold::Loading, false);
        TestTrue(TEXT("T-CORE-12: Winter tick 0 for 100k Clear melt"), Sim.DevSetTime(1, ESeason::Winter, 1, 0));
        const TPair<EWeather, int32> ClearAll[] = {{EWeather::Clear, 144000}};
        TestTrue(TEXT("T-CORE-12: install Winter Clear"),
                 Sim.DevSetSeasonSpells(ESeason::Winter, ClearAll, EWeather::Clear));
        Sim.DevSetSurface(0, MaxSurfacePpm);

        for (int32 T = 0; T < 100000; T += 10)
        {
            Sim.AdvanceTicks(10);
            AssertSurfaceInBounds(Sim.GetSurface(), TEXT("T-CORE-12: 100k Winter melt bounds"));
        }
        TestEqual(TEXT("T-CORE-12: Snow settles at 0 after 100k Winter Clear"), Sim.GetSurface().SnowPpm, 0);
        TestEqual(TEXT("T-CORE-12: Wetness settles at 0 after 100k Winter Clear"), Sim.GetSurface().WetnessPpm, 0);
    }
#endif
    return true;
}

#endif
