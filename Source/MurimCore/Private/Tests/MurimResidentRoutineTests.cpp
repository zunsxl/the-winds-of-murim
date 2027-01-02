#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Misc/AutomationTest.h"
#include "MurimClockModel.h"
#include "MurimResidentRoutineModel.h"
#include "MurimResidentRoutineValidator.h"
#include "MurimRng.h"

/** Where the residents are, without an engine (v0.4.0): parts of the day, chance, skipped time and data. */
namespace MurimResidentRoutineTest
{
constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                       EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

constexpr uint64 Seeds[] = {0, 1, 20260101};
constexpr int32 DayTicks = 43200;
constexpr int32 HourTicks = 1800;
constexpr int32 TwentyMinutes = 600;
constexpr int32 DaysPerYear = 24;
constexpr int32 FirstDay = -6; // A season before the calendar begins, because the first night belongs to day -1

/** The first Varying parts have this many alternatives. Each place id tells its part and its option. */
FMurimResidentRoutine MakeRoutine(int32 Id, int32 Varying = 4, int32 Alternatives = 1)
{
	FMurimResidentRoutine Out;
	Out.ResidentId = Id;
	Out.Name = TEXT("Song Meilan");
	for (int32 Part = 0; Part < MurimDayParts; ++Part)
	{
		for (int32 Option = 0; Option <= (Part < Varying ? Alternatives : 0); ++Option)
		{
			Out.Places[Part].Add(FString::Printf(TEXT("Place-%d-%d"), Part, Option));
		}
	}
	return Out;
}

/** A clock that has gone this many ticks since the midnight before the first day. */
FMurimClockModel ClockAt(int64 Ticks)
{
	FMurimClockConfig Config;
	Config.InitialTickInDay = 0;
	FMurimClockModel Out(Config);
	Out.AdvanceByTicks(static_cast<uint64>(Ticks));
	return Out;
}

FString PlacesOf(const FMurimResidentRoutine& Routine, const FMurimResidentDay& Day)
{
	FString Out;
	for (int32 Part = 0; Part < MurimDayParts; ++Part)
	{
		Out += Routine.Places[Part][Day.Stops[Part].Option] + TEXT(" ");
	}
	return Out;
}

FString TimesOf(const FMurimResidentDay& Day)
{
	FString Out;
	for (const FMurimResidentStop& Stop : Day.Stops)
	{
		Out += FString::Printf(TEXT("%d "), Stop.LeaveTick);
	}
	return Out;
}

int32 CountChanges(const FMurimResidentDay& Day)
{
	int32 Out = 0;
	for (const FMurimResidentStop& Stop : Day.Stops)
	{
		Out += Stop.Option > 0 ? 1 : 0;
	}
	return Out;
}

bool AreSame(const FMurimResidentWhereabouts& A, const FMurimResidentWhereabouts& B)
{
	return A.Day == B.Day && A.Stop.Part == B.Stop.Part && A.Stop.Option == B.Stop.Option &&
	       A.Stop.LeaveTick == B.Stop.LeaveTick && A.PlaceId == B.PlaceId;
}
} // namespace MurimResidentRoutineTest

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimRoutinePartsTest, "MurimCore.Routine.T_CORE_44_Parts",
                                 MurimResidentRoutineTest::Flags)
bool FMurimRoutinePartsTest::RunTest(const FString&)
{
	using namespace MurimResidentRoutineTest;
	const int32 Seconds[] = {180, 360, 180, 450, 180, 360, 450};
	const EMurimDayPhase Phases[] = {EMurimDayPhase::Dawn, EMurimDayPhase::Day,  EMurimDayPhase::Day,
	                                 EMurimDayPhase::Day,  EMurimDayPhase::Dusk, EMurimDayPhase::Night,
	                                 EMurimDayPhase::Night};
	for (int32 Part = 0; Part < MurimDayParts; ++Part)
	{
		const int32 Start = MurimDayPartHours[Part] * HourTicks;
		const int32 End = Part + 1 < MurimDayParts ? MurimDayPartHours[Part + 1] * HourTicks : 29 * HourTicks;
		TestEqual(FString::Printf(TEXT("T-CORE-44 real seconds of part %d"), Part), (End - Start) / 20, Seconds[Part]);
		TestTrue(FString::Printf(TEXT("T-CORE-44 part %d lies in its phase of the clock"), Part),
		         ClockAt(Start).GetDayPhase() == Phases[Part] && ClockAt(End - 1).GetDayPhase() == Phases[Part]);
	}

	int32 WrongBorders = 0;
	int32 AwakeAtNight = 0;
	for (int32 Id = 1; Id <= 20; ++Id)
	{
		const FMurimResidentRoutine Routine = MakeRoutine(Id);
		const auto At = [&](int64 Ticks) { return MurimResidentRoutineModel::Where(7, Routine, ClockAt(Ticks)); };
		for (int64 Day = 0; Day < DaysPerYear + 2; ++Day)
		{
			const FMurimResidentDay Plan = MurimResidentRoutineModel::PlanDay(7, Routine, Day, FMurimClockConfig{});
			for (int32 Part = 0; Part < MurimDayParts; ++Part)
			{
				const int64 Leaves = Day * DayTicks + Plan.Stops[Part].LeaveTick;
				const FMurimResidentWhereabouts Before = At(Leaves - 1);
				const FMurimResidentWhereabouts After = At(Leaves);
				const bool bBefore =
				    static_cast<int32>(Before.Stop.Part) == (Part + MurimDayParts - 1) % MurimDayParts &&
				    Before.Day == (Part == 0 ? Day - 1 : Day);
				const bool bAfter = static_cast<int32>(After.Stop.Part) == Part && After.Day == Day &&
				                    After.PlaceId == Routine.Places[Part][Plan.Stops[Part].Option];
				WrongBorders += bBefore && bAfter ? 0 : 1;
			}
			for (const int32 Tick : {0, 1, 4500, 5 * HourTicks - 1})
			{
				const FMurimResidentWhereabouts Now = At(Day * DayTicks + Tick);
				AwakeAtNight += Now.Stop.Part == EMurimDayPart::Night && Now.Day == Day - 1 ? 0 : 1;
			}
		}
	}
	TestEqual(TEXT("T-CORE-44 people change place at the tick of leaving and in order"), WrongBorders, 0);
	TestEqual(TEXT("T-CORE-44 from 00:00 to 05:00 the night of the day before holds"), AwakeAtNight, 0);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimRoutineChanceTest, "MurimCore.Routine.T_CORE_45_Chance",
                                 MurimResidentRoutineTest::Flags)
bool FMurimRoutineChanceTest::RunTest(const FString&)
{
	using namespace MurimResidentRoutineTest;
	constexpr int32 People = 200;
	constexpr int32 Quarters = 4;
	const FMurimClockConfig Clock;
	TSet<FString> Seen;
	TArray<FString> Places;
	TArray<FString> Times;
	int32 Outside = 0;
	int32 Counts[MurimDayParts][Quarters] = {};
	for (const uint64 Seed : Seeds)
	{
		for (int32 Id = 1; Id <= People; ++Id)
		{
			const FMurimResidentRoutine Routine = MakeRoutine(Id);
			for (int64 Day = FirstDay; Day < FirstDay + DaysPerYear; ++Day)
			{
				const FMurimResidentDay Plan = MurimResidentRoutineModel::PlanDay(Seed, Routine, Day, Clock);
				Places.Add(PlacesOf(Routine, Plan));
				Times.Add(TimesOf(Plan));
				Seen.Add(Times.Last());
				for (int32 Part = 0; Part < MurimDayParts; ++Part)
				{
					const int32 Off = Plan.Stops[Part].LeaveTick - MurimDayPartHours[Part] * HourTicks;
					const int32 Least = Part == 0 ? 0 : -TwentyMinutes;
					const int32 Most = Part == MurimDayParts - 1 ? 0 : TwentyMinutes;
					const bool bInside = Off >= Least && Off <= Most;
					Outside += bInside ? 0 : 1;
					++Counts[Part][bInside ? (Off - Least) * Quarters / (Most - Least + 1) : 0];
				}
			}
		}
	}
	const int32 Days = Times.Num();
	TestEqual(TEXT("T-CORE-45 nobody leaves more than 20 game minutes off, late at night or before dawn"), Outside, 0);
	TestEqual(TEXT("T-CORE-45 no two people, days or seeds share their times"), Seen.Num(), Days);
	for (int32 Part = 0; Part < MurimDayParts; ++Part)
	{
		for (int32 Quarter = 0; Quarter < Quarters; ++Quarter)
		{
			const double Share = static_cast<double>(Counts[Part][Quarter]) / Days;
			TestTrue(FString::Printf(TEXT("T-CORE-45 part %d, quarter %d of the range has %.3f"), Part, Quarter, Share),
			         FMath::Abs(Share - 0.25) < 0.02);
		}
	}

	// Backwards, so that any memory of earlier calls would show
	int32 Different = 0;
	for (int32 Index = Days - 1; Index >= 0; --Index)
	{
		const FMurimResidentRoutine Routine = MakeRoutine(1 + Index / DaysPerYear % People);
		const FMurimResidentDay Plan = MurimResidentRoutineModel::PlanDay(Seeds[Index / DaysPerYear / People], Routine,
		                                                                  FirstDay + Index % DaysPerYear, Clock);
		Different += PlacesOf(Routine, Plan) == Places[Index] && TimesOf(Plan) == Times[Index] ? 0 : 1;
	}
	TestEqual(TEXT("T-CORE-45 the order of calls does not matter"), Different, 0);

	// Two people who changed the same parts every day would show up as a pattern. By chance it is one day in nine.
	int32 Alike = 0;
	for (int32 Index = 0; Index + DaysPerYear < Days; ++Index)
	{
		Alike += Places[Index] == Places[Index + DaysPerYear] ? 1 : 0;
	}
	const double AlikeShare = static_cast<double>(Alike) / (Days - DaysPerYear);
	TestTrue(
	    FString::Printf(TEXT("T-CORE-45 neighbours in the list change the same parts on %.3f of the days"), AlikeShare),
	    AlikeShare > 0.09 && AlikeShare < 0.13);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimRoutineSkippedTest, "MurimCore.Routine.T_CORE_46_PlayedAndSkipped",
                                 MurimResidentRoutineTest::Flags)
bool FMurimRoutineSkippedTest::RunTest(const FString&)
{
	using namespace MurimResidentRoutineTest;
	FMurimClockConfig Config;
	Config.InitialSeasonIndex = 3; // Winter, so that the year ends on the way
	Config.InitialDayOfSeason = 4;
	TArray<FMurimResidentRoutine> People;
	for (int32 Id = 1; Id <= 40; ++Id)
	{
		People.Add(MakeRoutine(Id, 4 + Id % 4, 1 + Id % 3));
	}

	// Every tick of a season: a clock that jumps there at once agrees, and people go from one part to the next
	FMurimClockModel Played(Config);
	constexpr int32 Followed = 3;
	FMurimResidentWhereabouts Last[Followed];
	int32 Apart = 0;
	int32 OutOfOrder = 0;
	int32 Moves = 0;
	for (int32 Tick = 0; Tick <= Config.DaysPerSeason * DayTicks; ++Tick)
	{
		FMurimClockModel Skipped(Config);
		Skipped.AdvanceByTicks(static_cast<uint64>(Tick));
		for (int32 Index = 0; Index < Followed; ++Index)
		{
			const FMurimResidentWhereabouts Now = MurimResidentRoutineModel::Where(11, People[Index], Played);
			Apart += AreSame(Now, MurimResidentRoutineModel::Where(11, People[Index], Skipped)) ? 0 : 1;
			const int64 Order = Now.Day * MurimDayParts + static_cast<int64>(Now.Stop.Part);
			const int64 Before = Last[Index].Day * MurimDayParts + static_cast<int64>(Last[Index].Stop.Part);
			if (Tick > 0 && !AreSame(Now, Last[Index]))
			{
				OutOfOrder += Order == Before + 1 ? 0 : 1;
				++Moves;
			}
			Last[Index] = Now;
		}
		Played.Step(Config.BaseTickSeconds);
	}
	TestEqual(TEXT("T-CORE-46 the year has turned"), Played.GetYear(), 2);
	TestEqual(TEXT("T-CORE-46 every tick of a season agrees with a jump there"), Apart, 0);
	TestEqual(TEXT("T-CORE-46 nobody goes back or leaves out a part"), OutOfOrder, 0);
	TestTrue(FString::Printf(TEXT("T-CORE-46 %d moves in a season"), Moves),
	         FMath::Abs(Moves - Followed * MurimDayParts * Config.DaysPerSeason) <= Followed);

	// Pass Time by every preset and by odd numbers of ticks, against a clock that plays the same hours
	FMurimClockModel Jumping(Config);
	FMurimClockModel Walking(Config);
	const EMurimPassTimePreset Presets[] = {
	    EMurimPassTimePreset::CustomHours, EMurimPassTimePreset::NextDawn,  EMurimPassTimePreset::NextDay,
	    EMurimPassTimePreset::NextDusk,    EMurimPassTimePreset::NextNight, EMurimPassTimePreset::PlusOneDay,
	    EMurimPassTimePreset::NextSeason,  EMurimPassTimePreset::NextNight, EMurimPassTimePreset::CustomHours};
	for (const EMurimPassTimePreset Preset : Presets)
	{
		for (const uint64 Odd : {1ull, 599ull, 1801ull, 20011ull, 0ull})
		{
			const uint64 Ticks = Odd > 0 ? Odd : Jumping.ComputePassTimeDeltaTicks(Preset, 6);
			Jumping.AdvanceByTicks(Ticks);
			for (uint64 Tick = 0; Tick < Ticks; ++Tick)
			{
				Walking.Step(Config.BaseTickSeconds);
			}
			for (const FMurimResidentRoutine& Person : People)
			{
				Apart += AreSame(MurimResidentRoutineModel::Where(11, Person, Jumping),
				                 MurimResidentRoutineModel::Where(11, Person, Walking))
				             ? 0
				             : 1;
			}
		}
	}
	TestEqual(TEXT("T-CORE-46 both clocks have gone equally far"), Jumping.GetTotalTicks(), Walking.GetTotalTicks());
	TestEqual(TEXT("T-CORE-46 passed and played hours agree"), Apart, 0);
	return !HasAnyErrors();
}

namespace MurimResidentRoutineTest
{
/** How the days of many people with equally many choices turn out. */
struct FTally
{
	int32 Days = 0;
	int32 Changes = 0;
	int32 SingleDays = 0;
	int32 WrongCounts = 0;
	int32 Repeats = 0;
	int32 Options[MurimDayParts][4] = {};

	FTally(int32 Varying, int32 Alternatives, const FMurimClockConfig& Clock)
	{
		constexpr int32 Seasons = 8;
		for (const uint64 Seed : Seeds)
		{
			for (int32 Id = 1; Id <= 100; ++Id)
			{
				const FMurimResidentRoutine Routine = MakeRoutine(Id, Varying, Alternatives);
				for (int32 Season = -1; Season < Seasons - 1; ++Season)
				{
					AddSeason(Seed, Routine, Season, Clock);
				}
			}
		}
	}

	void AddSeason(uint64 Seed, const FMurimResidentRoutine& Routine, int64 Season, const FMurimClockConfig& Clock)
	{
		TSet<FString> Seen;
		for (int32 Index = 0; Index < Clock.DaysPerSeason; ++Index)
		{
			const FMurimResidentDay Plan =
			    MurimResidentRoutineModel::PlanDay(Seed, Routine, Season * Clock.DaysPerSeason + Index, Clock);
			const int32 Changed = CountChanges(Plan);
			++Days;
			Changes += Changed;
			SingleDays += Changed == 1 ? 1 : 0;
			WrongCounts += Changed == 1 || Changed == 2 ? 0 : 1;
			Seen.Add(PlacesOf(Routine, Plan));
			for (int32 Part = 0; Part < MurimDayParts; ++Part)
			{
				++Options[Part][Plan.Stops[Part].Option];
			}
		}
		Repeats += Clock.DaysPerSeason - Seen.Num();
	}
};
} // namespace MurimResidentRoutineTest

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimRoutineDaysDifferTest, "MurimCore.Routine.T_CORE_47_DaysDiffer",
                                 MurimResidentRoutineTest::Flags)
bool FMurimRoutineDaysDifferTest::RunTest(const FString&)
{
	using namespace MurimResidentRoutineTest;
	for (const int32 Varying : {3, 4, 5, 7})
	{
		for (const int32 Alternatives : {1, 3})
		{
			const FTally Tally(Varying, Alternatives, FMurimClockConfig{});
			const FString Who =
			    FString::Printf(TEXT("T-CORE-47 %d parts with %d alternatives: "), Varying, Alternatives);
			const double Share = static_cast<double>(Tally.Changes) / (Tally.Days * MurimDayParts);
			const double Single = static_cast<double>(Tally.SingleDays) / Tally.Days;
			TestEqual(Who + TEXT("days of a season with the same places"), Tally.Repeats, 0);
			TestEqual(Who + TEXT("days without one or two changes"), Tally.WrongCounts, 0);
			if (Varying == 3)
			{
				// Three singles and three pairs just fill the season, and the habit only keeps half the days
				TestEqual(Who + TEXT("days that change one part"), 2 * Tally.SingleDays, Tally.Days);
				for (int32 Part = 0; Part < Varying; ++Part)
				{
					TestEqual(Who + TEXT("days with the habit"), 2 * Tally.Options[Part][0], Tally.Days);
				}
				continue;
			}
			TestTrue(Who + FString::Printf(TEXT("%.4f of the stops change"), Share), FMath::Abs(Share - 0.25) < 0.01);
			TestTrue(Who + FString::Printf(TEXT("%.3f of the days change one part"), Single),
			         FMath::Abs(Single - 0.25) < 0.02);
			for (int32 Part = 0; Part < Varying; ++Part)
			{
				const int32* const Options = Tally.Options[Part];
				const double Even = static_cast<double>(Tally.Days - Options[0]) / Alternatives;
				bool bEven = true;
				for (int32 Option = 1; Option <= Alternatives; ++Option)
				{
					bEven &= Options[0] > Options[Option] && FMath::Abs(Options[Option] - Even) < 0.1 * Even;
				}
				TestTrue(Who + FString::Printf(TEXT("in part %d the habit leads and the others share evenly"), Part),
				         bEven);
			}
		}
	}

	// Four singles and six pairs just fill a season of ten days
	FMurimClockConfig Long;
	Long.DaysPerSeason = 10;
	const FTally Full(4, 1, Long);
	TestTrue(TEXT("T-CORE-47 a season that needs every set still repeats no day"),
	         Full.Repeats == 0 && Full.WrongCounts == 0);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimRoutineValidatorTest, "MurimCore.Routine.T_CORE_48_Validator",
                                 MurimResidentRoutineTest::Flags)
bool FMurimRoutineValidatorTest::RunTest(const FString&)
{
	using namespace MurimResidentRoutineTest;
	struct FCase
	{
		const TCHAR* Fault;
		TFunction<void(FMurimResidentRoutine&)> Break;
	};
	const FCase Cases[] = {
	    {TEXT("00 Song Meilan: id"), [](FMurimResidentRoutine& R) { R.ResidentId = 0; }},
	    {TEXT("02 Song Meilan: household"), [](FMurimResidentRoutine& R) { R.Unreadable = TEXT("household"); }},
	    {TEXT("03 Song Meilan: listed twice"), [](FMurimResidentRoutine& R) { R.ResidentId = 3; }},
	    {TEXT("02 Song Meilan: night, no place"), [](FMurimResidentRoutine& R) { R.Places[6].Reset(); }},
	    {TEXT("02 Song Meilan: dawn, more than 4 places"),
	     [](FMurimResidentRoutine& R) { R.Places[0] = {TEXT("A"), TEXT("B"), TEXT("C"), TEXT("D"), TEXT("E")}; }},
	    {TEXT("02 Song Meilan: dusk, a place id is empty or too long"),
	     [](FMurimResidentRoutine& R) { R.Places[4][0].Reset(); }},
	    {TEXT("02 Song Meilan: evening, a place id is empty or too long"),
	     [](FMurimResidentRoutine& R) { R.Places[5][0] = FString::ChrN(65, TEXT('x')); }},
	    {TEXT("02 Song Meilan: midday, a place is listed twice"),
	     [](FMurimResidentRoutine& R) { R.Places[2][1] = R.Places[2][0]; }},
	    {TEXT("02 Song Meilan: too few parts with an alternative"),
	     [](FMurimResidentRoutine& R)
	     {
		     R.Places[0].Pop();
		     R.Places[1].Pop();
	     }},
	};
	for (const FCase& Case : Cases)
	{
		TArray<FMurimResidentRoutine> People = {MakeRoutine(3), MakeRoutine(2), MakeRoutine(1)};
		Case.Break(People[1]);
		const FMurimConfigValidationResult Result =
		    MurimResidentRoutineValidator::ValidateRoutines(People, FMurimClockConfig{});
		TestTrue(FString::Printf(TEXT("T-CORE-48 \"%s\" leaves out one person"), Case.Fault),
		         Result.bValid && People.Num() == 2 && People[0].ResidentId == 1 && People[1].ResidentId == 3);
		TestEqual(TEXT("T-CORE-48 and is the only warning"), FString::Join(Result.Warnings, TEXT("; ")),
		          FString(Case.Fault));
	}

	const auto CountValid = [this](FMurimClockConfig Clock, int32 Varying)
	{
		TArray<FMurimResidentRoutine> People = {MakeRoutine(1, Varying, 3)};
		People[0].Places[6][0] = FString::ChrN(64, TEXT('x'));
		const FMurimConfigValidationResult Result = MurimResidentRoutineValidator::ValidateRoutines(People, Clock);
		TestTrue(TEXT("T-CORE-48 whoever is refused is named, and nobody else"),
		         Result.bValid == !People.IsEmpty() && Result.Warnings.Num() == 1 - People.Num());
		return People.Num();
	};
	FMurimClockConfig Clock;
	TestEqual(TEXT("T-CORE-48 the longest ids and lists pass"), CountValid(Clock, 7), 1);
	TestEqual(TEXT("T-CORE-48 three parts are enough for six days"), CountValid(Clock, 3), 1);
	TestEqual(TEXT("T-CORE-48 and two are not"), CountValid(Clock, 2), 0);
	Clock.DaysPerSeason = 7;
	TestEqual(TEXT("T-CORE-48 nor three for seven"), CountValid(Clock, 3), 0);
	Clock.DaysPerSeason = 10;
	TestEqual(TEXT("T-CORE-48 four parts are enough for ten days"), CountValid(Clock, 4), 1);
	Clock.DaysPerSeason = 11;
	TestEqual(TEXT("T-CORE-48 and not for eleven"), CountValid(Clock, 4), 0);
	TestEqual(TEXT("T-CORE-48 five are"), CountValid(Clock, 5), 1);
	Clock = FMurimClockConfig{};
	Clock.TicksPerGameDay += 1;
	TestEqual(TEXT("T-CORE-48 a clock without 24 even hours is refused"), CountValid(Clock, 7), 0);

	// Hour, day, season and year. The last hour is so long that 24 of them only make 8 ticks in 32 bits.
	const int32 BadClocks[][4] = {{0, 0, 6, 4},         {-1800, -43200, 6, 4}, {1800, 43200, 0, 4},
	                              {1800, 43200, -6, 4}, {1800, 43200, 6, 0},   {1800, 43200, 6, -4},
	                              {1800, 43201, 6, 4},  {1800, 0, 6, 4},       {178956971, 8, 6, 4}};
	for (const int32(&Bad)[4] : BadClocks)
	{
		Clock = FMurimClockConfig{};
		Clock.TicksPerGameHour = Bad[0];
		Clock.TicksPerGameDay = Bad[1];
		Clock.DaysPerSeason = Bad[2];
		Clock.SeasonsPerYear = Bad[3];
		const FString Which = FString::Printf(TEXT("T-CORE-48 clock %d %d %d %d "), Bad[0], Bad[1], Bad[2], Bad[3]);
		FString Fault;
		TestFalse(Which + TEXT("is no good"), MurimResidentRoutineValidator::IsValidClock(Clock, Fault));
		TestTrue(Which + TEXT("has a fault of its own"), Fault.StartsWith(TEXT("the clock")));
		Fault.Reset();
		TestFalse(Which + TEXT("plans nobody's day"),
		          MurimResidentRoutineValidator::IsValidRoutine(MakeRoutine(1, 7), Clock, Fault));
		TestTrue(Which + TEXT("is what is at fault"), Fault.StartsWith(TEXT("the clock")));
		TArray<FMurimResidentRoutine> People = {MakeRoutine(1, 7), MakeRoutine(2, 7)};
		const FMurimConfigValidationResult Result = MurimResidentRoutineValidator::ValidateRoutines(People, Clock);
		TestTrue(Which + TEXT("leaves nobody"), !Result.bValid && People.IsEmpty());
		TestEqual(Which + TEXT("is the only warning"), FString::Join(Result.Warnings, TEXT("; ")), Fault);
	}
	return !HasAnyErrors();
}

#endif
