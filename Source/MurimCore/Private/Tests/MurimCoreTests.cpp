#include "Math/UnrealMathUtility.h"
#include "Misc/AutomationTest.h"
#include "Sim/MurimSimConfigs.h"
#include "Sim/MurimSimTypes.h"
#include "Sim/MurimWorldSim.h"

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

#endif
