#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Containers/Array.h"
#include "Containers/UnrealString.h"
#include "Misc/AutomationTest.h"
#include "MurimCultivationModel.h"
#include "MurimRng.h"
#include <cmath>
#include <limits>

// Written from docs/specs/p2-2-cultivation-paths.md, docs/specs/p2-2-cultivation-methods.md and
// docs/cultivation-baseline.md, without sight of the model. Every cultivator here trains through Common Orthodox
// methods, under which the paths are what they were before there were methods.
namespace MurimCultivationArtTest
{
constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                       EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

constexpr EMurimCultivationPath Body = EMurimCultivationPath::Body;
constexpr EMurimCultivationPath Essence = EMurimCultivationPath::Essence;
constexpr EMurimCultivationPath Soul = EMurimCultivationPath::Soul;
constexpr EMurimCultivationPath AllPaths[] = {Body, Essence, Soul};
constexpr EMurimCultivationActivity Combat = EMurimCultivationActivity::Combat;
constexpr EMurimCultivationActivity Lull = EMurimCultivationActivity::Lull;
constexpr EMurimCultivationActivity Rest = EMurimCultivationActivity::Rest;
constexpr EMurimCultivationActivity Circulation = EMurimCultivationActivity::Circulation;
constexpr EMurimCultivationActivity Seclusion = EMurimCultivationActivity::Seclusion;
constexpr EMurimCultivationActivity Rehabilitation = EMurimCultivationActivity::Rehabilitation;
constexpr EMurimCultivationActivity MethodSeclusion = EMurimCultivationActivity::MethodSeclusion;
constexpr EMurimCultivationActivity Reflection = EMurimCultivationActivity::Reflection;
constexpr EMurimCultivationActivity AllActivities[] = {
    Combat, Lull, Rest, Circulation, Seclusion, Rehabilitation, MethodSeclusion, Reflection};
constexpr EMurimCultivationSurroundings Ordinary = EMurimCultivationSurroundings::Ordinary;
constexpr EMurimCultivationSurroundings Favorable = EMurimCultivationSurroundings::Favorable;
constexpr EMurimCultivationSurroundings Thin = EMurimCultivationSurroundings::Thin;
constexpr EMurimCultivationSurroundings AllSurroundings[] = {Ordinary, Favorable, Thin};
constexpr double NaN = std::numeric_limits<double>::quiet_NaN();
constexpr double Endless = std::numeric_limits<double>::infinity();
constexpr double Largest = std::numeric_limits<double>::max();
constexpr double Smallest = std::numeric_limits<double>::denorm_min();

// A tick is 0.05 seconds of play and 1,800 of them are an in-world hour, so that hour lasts 90 seconds
constexpr double TickHours = 1.0 / 1800.0;
constexpr double PlayHours = 1.0 / 90.0;
constexpr double MantleDrain = 5.0 * 90.0; // The guide's 5 per second

int32 Idx(EMurimCultivationPath Path)
{
	return static_cast<int32>(Path);
}

void Expect(FAutomationTestBase& Test, bool bHolds, const FString& What)
{
	if (!bHolds)
	{
		Test.AddError(What);
	}
}

void ExpectExact(FAutomationTestBase& Test, double Got, double Want, const FString& What)
{
	if (!std::isfinite(Got) || Got != Want)
	{
		Test.AddError(FString::Printf(TEXT("%s: got %.17g, expected exactly %.17g"), *What, Got, Want));
	}
}

/** Equal by rule 16: within a billionth of what a sound path holds when full. */
void ExpectAmount(FAutomationTestBase& Test, double Got, double Want, double Whole, const FString& What)
{
	if (!std::isfinite(Got) || !(std::fabs(Got - Want) <= 1e-9 * Whole))
	{
		Test.AddError(FString::Printf(TEXT("%s: got %.17g, expected %.17g"), *What, Got, Want));
	}
}

bool SameState(const FMurimCultivationState& A, const FMurimCultivationState& B)
{
	return A == B;
}

/** Everything about a path but its reserve, and what belongs to no path. */
bool SameProgress(const FMurimCultivationState& A, const FMurimCultivationState& B, EMurimCultivationPath Path)
{
	FMurimCultivationState Want = B;
	for (const EMurimCultivationPath Other : AllPaths)
	{
		if (Other != Path)
		{
			Want.Paths[Idx(Other)] = A.Paths[Idx(Other)];
		}
	}
	Want.Paths[Idx(Path)].Reserve = A.Paths[Idx(Path)].Reserve;
	return A == Want;
}

/** Learns the Common Orthodox method of every path and practices it at once, as a first method allows. */
void TakeUpMethods(FMurimCultivationModel& Model)
{
	for (const EMurimCultivationMethod Method :
	     {EMurimCultivationMethod::RiverPoleLoadBreath, EMurimCultivationMethod::LanternSteadyingCurrent,
	      EMurimCultivationMethod::BellThroughMarketListening})
	{
		Model.LearnMethod(Method);
		Model.BeginSwitch(Method);
	}
}

/** Untrained, but ready to train on every path. */
FMurimCultivationModel NewCultivator(const FMurimCultivationConfig& Config = {})
{
	FMurimCultivationModel Model(Config);
	TakeUpMethods(Model);
	return Model;
}

/** Trains the next step, shows Unity where there is a gate to pass, and leaves the trial to the caller. */
void Prepare(FMurimCultivationModel& Model, EMurimCultivationPath Path)
{
	if (Model.GetRank(Path).StagesEntered % 4 == 0)
	{
		Model.RecordDemonstration(Path, EMurimDaoDepth::Unity);
	}
	Model.Train(Path, Model.GetConfig().SessionsPerStage);
}

void Climb(FAutomationTestBase& Test, FMurimCultivationModel& Model, EMurimCultivationPath Path, int32 Stages)
{
	while (Model.GetRank(Path).StagesEntered < Stages)
	{
		const int32 Before = Model.GetRank(Path).StagesEntered;
		Prepare(Model, Path);
		if (Before % 4 == 0)
		{
			Model.ResolveBreakthrough(Path, Model.BeginBreakthrough(Path), EMurimTrialOutcome::Success);
		}
		if (Model.GetRank(Path).StagesEntered != Before + 1)
		{
			Test.AddError(FString::Printf(TEXT("Path %d is stuck at stage %d"), Idx(Path), Before));
			return;
		}
	}
}

void Pass(FMurimCultivationModel& Model, EMurimCultivationActivity Activity, double Hours,
          EMurimCultivationPath Treated = EMurimCultivationPath::Body,
          EMurimCultivationSurroundings Surroundings = EMurimCultivationSurroundings::Ordinary)
{
	FMurimCultivationPastime Pastime;
	Pastime.Activity = Activity;
	Pastime.TreatedPath = Treated;
	Pastime.Surroundings = Surroundings;
	Pastime.Hours = Hours;
	Model.AdvanceTime(Pastime);
}

void PassTicks(FMurimCultivationModel& Model, EMurimCultivationActivity Activity, int32 Ticks,
               EMurimCultivationPath Treated = EMurimCultivationPath::Body,
               EMurimCultivationSurroundings Surroundings = EMurimCultivationSurroundings::Ordinary)
{
	for (int32 Tick = 0; Tick < Ticks; ++Tick)
	{
		Pass(Model, Activity, TickHours, Treated, Surroundings);
	}
}

/** All three paths at the same stage, with every reserve full. */
FMurimCultivationModel Triple(FAutomationTestBase& Test, int32 Stages, const FMurimCultivationConfig& Config = {})
{
	FMurimCultivationModel Model = NewCultivator(Config);
	for (const EMurimCultivationPath Path : AllPaths)
	{
		Climb(Test, Model, Path, Stages);
	}
	Pass(Model, Circulation, 5000.0);
	Pass(Model, Seclusion, 5000.0);
	return Model;
}

void EmptyAll(FAutomationTestBase& Test, FMurimCultivationModel& Model)
{
	for (const EMurimCultivationPath Path : AllPaths)
	{
		Expect(Test, Model.GetReserve(Path) <= 0.0 || Model.TrySpend(Path, Model.GetReserve(Path)),
		       TEXT("The whole reserve can be spent"));
		ExpectExact(Test, Model.GetReserve(Path), 0.0, TEXT("Nothing is left after spending it all"));
	}
}

void EndTrial(FAutomationTestBase& Test, FMurimCultivationModel& Model, EMurimCultivationPath Path,
              EMurimTrialOutcome Outcome)
{
	Prepare(Model, Path);
	Expect(Test, Model.ResolveBreakthrough(Path, Model.BeginBreakthrough(Path), Outcome), TEXT("The trial ends"));
	Expect(Test, Model.IsInjured(Path) == (Outcome == EMurimTrialOutcome::Overstrain),
	       TEXT("Only an overstrain injures"));
}

/** Begins an art that nothing stands in the way of. */
int64 Hold(FAutomationTestBase& Test, FMurimCultivationModel& Model, EMurimCultivationPath Path, double DrainPerHour)
{
	const int64 Number = Model.BeginSustainedArt(Path, DrainPerHour);
	Expect(Test, Number != 0 && Model.IsSustainingArt(Number),
	       FString::Printf(TEXT("Path %d can hold an art that drains %g an hour"), Idx(Path), DrainPerHour));
	return Number;
}

/** No art with that number is held, and asking to release it changes nothing. */
void ExpectEnded(FAutomationTestBase& Test, FMurimCultivationModel& Model, int64 Number, const FString& Where)
{
	const FMurimCultivationState Before = Model.GetState();
	double Drains[3];
	for (const EMurimCultivationPath Path : AllPaths)
	{
		Drains[Idx(Path)] = Model.GetDrainPerHour(Path);
	}
	Expect(Test, !Model.IsSustainingArt(Number), Where + TEXT(": the art is over"));
	Expect(Test, !Model.ReleaseSustainedArt(Number), Where + TEXT(": there is nothing to release"));
	Expect(Test, SameState(Model.GetState(), Before), Where + TEXT(": the refusal changes no state"));
	for (const EMurimCultivationPath Path : AllPaths)
	{
		ExpectExact(Test, Model.GetDrainPerHour(Path), Drains[Idx(Path)], Where + TEXT(": nor any other art"));
	}
}

/** Hours from empty to full by the table in rule 15. 0 where nothing comes back. */
double HoursToFull(const FMurimCultivationConfig& Config, EMurimCultivationPath Path,
                   EMurimCultivationActivity Activity, EMurimCultivationSurroundings Surroundings)
{
	if (Path == Body)
	{
		return Activity == Combat ? 0.0
		       : Activity == Lull ? Config.BloodEssenceLullHours
		                          : Config.BloodEssenceRestHours;
	}
	if (Path == Essence)
	{
		return Activity != Circulation     ? 0.0
		       : Surroundings == Favorable ? Config.EssenceFavorableHours
		       : Surroundings == Thin      ? Config.EssenceThinHours
		                                   : Config.EssenceHours;
	}
	return Activity == Seclusion ? Config.SoulEssenceHours : 0.0;
}

struct FForecast
{
	double Reserve = 0.0;
	bool bHeld = false;
};

/** Rules 15 and 23 to 25 for one sound path: drain to the end of the reserve, then recover for what time is left. */
FForecast Foretell(double Reserve, double Drain, double Capacity, double ToFull, double Hours)
{
	FForecast Forecast;
	const double Crumb = 1e-9 * Capacity;
	if (Drain > 0.0 && Reserve > 0.0)
	{
		if (Reserve - Drain * Hours > Crumb)
		{
			Forecast.Reserve = Reserve - Drain * Hours;
			Forecast.bHeld = true;
			return Forecast;
		}
		Hours = std::fmax(0.0, Hours - Reserve / Drain);
		Reserve = 0.0;
	}
	Forecast.Reserve = ToFull > 0.0 ? std::fmin(Capacity, Reserve + Capacity * Hours / ToFull) : Reserve;
	return Forecast;
}

/** Every number differs from every other, so that no field can stand in for another unnoticed. */
FMurimCultivationConfig OddConfig()
{
	FMurimCultivationConfig Config;
	Config.SessionsPerStage = 3;
	Config.BloodEssenceCapacity = 80.0;
	Config.BloodEssenceGrowthPerRealm = 2.0;
	Config.EssenceCapacity = 120.0;
	Config.EssenceGrowthPerRealm = 1.5;
	Config.SoulEssenceCapacity = 60.0;
	Config.SoulEssenceGrowthPerRealm = 3.0;
	Config.BloodEssenceLullHours = 2.5;
	Config.BloodEssenceRestHours = 0.5;
	Config.EssenceHours = 10.0;
	Config.EssenceFavorableHours = 7.0;
	Config.EssenceThinHours = 18.0;
	Config.SoulEssenceHours = 40.0;
	Config.RehabilitationHours = 20.0;
	Config.InjuredBloodEssenceShare = 0.25;
	return Config;
}

void ExpectFatigue(FAutomationTestBase& Test, const FMurimCultivationModel& Model, EMurimBodyFatigue Mark,
                   double Penalty, const FString& Where)
{
	Expect(Test, Model.GetFatigue() == Mark,
	       FString::Printf(TEXT("%s: fatigue %d, expected %d"), *Where, static_cast<int32>(Model.GetFatigue()),
	                       static_cast<int32>(Mark)));
	const FMurimBodyAttributes Trained = Model.GetTrainedBody();
	const FMurimBodyAttributes Effective = Model.GetEffectiveBody();
	ExpectAmount(Test, Effective.Strength, Trained.Strength * Penalty, Trained.Strength, Where + TEXT(", strength"));
	ExpectAmount(Test, Effective.Speed, Trained.Speed * Penalty, Trained.Speed, Where + TEXT(", speed"));
	ExpectAmount(Test, Effective.Durability, Trained.Durability * Penalty, Trained.Durability,
	             Where + TEXT(", durability"));
}
} // namespace MurimCultivationArtTest

// T-CORE-41: C19, AC-011, rules 23, 25 and 26. The guide's mantle at Body 4 Early: 20 seconds from a full reserve, or 6
// and then 14 more. The same with no mystic reserve at all and beside a full one, which it never touches.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationMantleT41Test, "MurimCore.Cultivation.T_CORE_41_BellBronzeMantle",
                                 MurimCultivationArtTest::Flags)

bool FMurimCultivationMantleT41Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationArtTest;

	for (const int32 MysticStages : {0, 9})
	{
		FMurimCultivationModel Rested = NewCultivator();
		Climb(*this, Rested, Body, 13);
		Climb(*this, Rested, Essence, MysticStages);
		Pass(Rested, Circulation, 100.0);
		const double Mystic = Rested.GetReserve(Essence);
		ExpectExact(*this, Mystic, MysticStages == 0 ? 0.0 : 400.0, TEXT("The mystic reserve to leave alone"));

		for (const bool bByTicks : {false, true})
		{
			const auto Fight = [bByTicks](FMurimCultivationModel& Model, int32 Ticks)
			{
				if (bByTicks)
				{
					PassTicks(Model, Combat, Ticks);
				}
				else
				{
					Pass(Model, Combat, Ticks * TickHours);
				}
			};
			const FString Where = FString::Printf(TEXT("Mystic stage %d, by ticks %d"), MysticStages, bByTicks ? 1 : 0);

			// Held to the end
			FMurimCultivationModel Whole = Rested;
			const int64 Mantle = Hold(*this, Whole, Body, MantleDrain);
			ExpectExact(*this, Whole.GetDrainPerHour(Body), 450.0, Where + TEXT(", 5 a second are 450 an hour"));
			ExpectExact(*this, Whole.GetReserve(Body), 100.0, Where + TEXT(", beginning costs nothing by itself"));
			Fight(Whole, 399);
			ExpectAmount(*this, Whole.GetReserve(Body), 0.25, 100.0, Where + TEXT(", a tick short of 20 seconds"));
			Expect(*this, Whole.IsSustainingArt(Mantle), Where + TEXT(", the last tick is still held"));
			Fight(Whole, 1);
			ExpectExact(*this, Whole.GetReserve(Body), 0.0, Where + TEXT(", empty after 20 seconds"));
			ExpectEnded(*this, Whole, Mantle, Where + TEXT(", after 20 seconds"));
			ExpectExact(*this, Whole.GetDrainPerHour(Body), 0.0, Where + TEXT(", nothing drains any more"));
			Fight(Whole, 1800);
			ExpectExact(*this, Whole.GetReserve(Body), 0.0, Where + TEXT(", never below zero"));

			// Released after 6 seconds and resumed at once
			FMurimCultivationModel Model = Rested;
			const int64 First = Hold(*this, Model, Body, MantleDrain);
			Fight(Model, 120);
			ExpectAmount(*this, Model.GetReserve(Body), 70.0, 100.0, Where + TEXT(", 6 seconds cost 30"));
			const double Left = Model.GetReserve(Body);
			Expect(*this, Model.ReleaseSustainedArt(First), Where + TEXT(", the mantle can be let go"));
			ExpectExact(*this, Model.GetReserve(Body), Left, Where + TEXT(", the rest is kept"));
			ExpectEnded(*this, Model, First, Where + TEXT(", once released"));
			ExpectExact(*this, Model.GetDrainPerHour(Body), 0.0, Where + TEXT(", released arts drain nothing"));
			Fight(Model, 1800);
			ExpectExact(*this, Model.GetReserve(Body), Left, Where + TEXT(", fighting on without it costs nothing"));
			const int64 Second = Hold(*this, Model, Body, MantleDrain);
			Expect(*this, Second != First, Where + TEXT(", a new art has a new number"));
			Fight(Model, 279);
			Expect(*this, Model.IsSustainingArt(Second) && Model.GetReserve(Body) > 0.0,
			       Where + TEXT(", a tick short of 14 more seconds"));
			Fight(Model, 1);
			ExpectExact(*this, Model.GetReserve(Body), 0.0, Where + TEXT(", 14 more seconds empty it"));
			ExpectEnded(*this, Model, Second, Where + TEXT(", after 14 more seconds"));

			// Released, it recovers at the pace of a lull and then of rest
			FMurimCultivationModel Calm = Rested;
			const int64 Brief = Hold(*this, Calm, Body, MantleDrain);
			Fight(Calm, 120);
			Pass(Calm, Lull, 6.0 * PlayHours);
			ExpectAmount(*this, Calm.GetReserve(Body), 40.0, 100.0, Where + TEXT(", a lull does not help while held"));
			Expect(*this, Calm.ReleaseSustainedArt(Brief), Where + TEXT(", released in the lull"));
			Pass(Calm, Lull, 0.25);
			ExpectAmount(*this, Calm.GetReserve(Body), 65.0, 100.0, Where + TEXT(", a quarter comes back"));
			Pass(Calm, Rest, 0.05);
			ExpectAmount(*this, Calm.GetReserve(Body), 85.0, 100.0, Where + TEXT(", and faster at rest"));

			for (const FMurimCultivationModel* Each : {&Whole, &Model, &Calm})
			{
				ExpectExact(*this, Each->GetReserve(Essence), Mystic,
				            Where + TEXT(", the mystic reserve is untouched"));
				ExpectExact(*this, Each->GetDrainPerHour(Essence), 0.0, Where + TEXT(", and nothing drains it"));
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-41: Rules 16, 23 and 26, EC-9. Whatever cannot be held or released is refused and leaves everything alone.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationArtRefusalT41Test, "MurimCore.Cultivation.T_CORE_41_EveryRefusal",
                                 MurimCultivationArtTest::Flags)

bool FMurimCultivationArtRefusalT41Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationArtTest;

	for (const EMurimCultivationPath Path : AllPaths)
	{
		const FString Where = FString::Printf(TEXT("Path %d"), Idx(Path));
		const auto Refuses =
		    [this, &Where](FMurimCultivationModel& Model, EMurimCultivationPath On, double Drain, const TCHAR* Why)
		{
			const FMurimCultivationState Before = Model.GetState();
			const double Held = Model.GetDrainPerHour(On);
			Expect(*this, Model.BeginSustainedArt(On, Drain) == 0,
			       Where + FString::Printf(TEXT(", %s: a drain of %g is refused"), Why, Drain));
			Expect(*this, SameState(Model.GetState(), Before), Where + TEXT(", ") + Why + TEXT(": no state changes"));
			ExpectExact(*this, Model.GetDrainPerHour(On), Held, Where + TEXT(", ") + Why + TEXT(": nothing is held"));
		};

		// Untrained, even in the middle of the first trial and beside two trained paths
		FMurimCultivationModel Novice = NewCultivator();
		Refuses(Novice, Path, 10.0, TEXT("untrained"));
		for (const EMurimCultivationPath Other : AllPaths)
		{
			if (Other != Path)
			{
				Climb(*this, Novice, Other, 5);
			}
		}
		Refuses(Novice, Path, 10.0, TEXT("untrained beside others"));
		Prepare(Novice, Path);
		const int32 Trial = Novice.BeginBreakthrough(Path);
		Refuses(Novice, Path, 10.0, TEXT("in the first trial"));
		Expect(*this, Novice.ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Success), Where + TEXT(", enters"));
		Hold(*this, Novice, Path, 10.0); // Early 1 starts with a full reserve

		// Drains that are no drains, with nothing held and beside a held art
		FMurimCultivationModel Model = Triple(*this, 5);
		int64 Held = 0;
		for (const bool bHolding : {false, true})
		{
			if (bHolding)
			{
				Held = Hold(*this, Model, Path, 10.0);
			}
			for (const double Bad : {0.0, -0.0, -1.0, -Smallest, NaN, Endless, -Endless, -Largest})
			{
				Refuses(Model, Path, Bad, bHolding ? TEXT("holding another") : TEXT("holding none"));
			}
			Expect(*this, Model.IsSustainingArt(Held) == bHolding, Where + TEXT(", the held art goes on"));
		}

		// Numbers that name nothing
		for (const int64 Wrong : {static_cast<int64>(0), static_cast<int64>(-1), -Held, Held + 1, Held + 1000,
		                          std::numeric_limits<int64>::max(), std::numeric_limits<int64>::min()})
		{
			ExpectEnded(*this, Model, Wrong, Where + FString::Printf(TEXT(", number %lld"), Wrong));
		}
		ExpectExact(*this, Model.GetDrainPerHour(Path), 10.0, Where + TEXT(", the held art still drains 10"));

		// No time is no drain
		const FMurimCultivationState Before = Model.GetState();
		for (const EMurimCultivationActivity Activity : AllActivities)
		{
			for (const double Hours : {0.0, -1.0, NaN, -Endless})
			{
				Pass(Model, Activity, Hours);
			}
		}
		Expect(*this, SameState(Model.GetState(), Before) && Model.IsSustainingArt(Held),
		       Where + TEXT(", hours not above zero drain nothing and end nothing"));
		Expect(*this, Model.ReleaseSustainedArt(Held), Where + TEXT(", released once"));
		ExpectEnded(*this, Model, Held, Where + TEXT(", released twice"));

		// Empty, and by rule 16 a crumb within a billionth is empty too
		Expect(*this, Model.TrySpend(Path, Model.GetReserve(Path)), Where + TEXT(", spent"));
		Refuses(Model, Path, 10.0, TEXT("empty"));
		Refuses(Model, Path, Smallest, TEXT("empty"));
		FMurimCultivationState State = Model.GetState();
		State.Paths[Idx(Path)].Reserve = 0.5e-9 * Model.GetReserveCapacity(Path);
		FMurimCultivationModel Crumb;
		Expect(*this, Crumb.RestoreState(State), Where + TEXT(", a crumb can be saved"));
		Refuses(Crumb, Path, 10.0, TEXT("a crumb"));
		State.Paths[Idx(Path)].Reserve = 1e-6 * Model.GetReserveCapacity(Path);
		Expect(*this, Crumb.RestoreState(State), Where + TEXT(", a millionth can be saved"));
		Hold(*this, Crumb, Path, 10.0);
	}
	return !HasAnyErrors();
}

// T-CORE-41: Rule 23. Several arts on a path add up, any of them can go, and each path pays for its own alone.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationSeveralArtsT41Test, "MurimCore.Cultivation.T_CORE_41_SeveralArts",
                                 MurimCultivationArtTest::Flags)

bool FMurimCultivationSeveralArtsT41Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationArtTest;

	for (const EMurimCultivationPath Path : AllPaths)
	{
		const FString Where = FString::Printf(TEXT("Path %d"), Idx(Path));
		for (int32 Gone = 0; Gone < 3; ++Gone) // Whichever is let go, the other two stay
		{
			FMurimCultivationModel Model = Triple(*this, 1);
			constexpr double Drains[] = {10.0, 25.0, 45.0};
			int64 Arts[3];
			for (int32 Art = 0; Art < 3; ++Art)
			{
				Arts[Art] = Hold(*this, Model, Path, Drains[Art]);
			}
			Expect(*this, Arts[0] != Arts[1] && Arts[1] != Arts[2] && Arts[0] != Arts[2],
			       Where + TEXT(", each has its own number"));
			ExpectExact(*this, Model.GetDrainPerHour(Path), 80.0, Where + TEXT(", they drain together"));
			Pass(Model, Combat, 0.5);
			ExpectAmount(*this, Model.GetReserve(Path), 60.0, 100.0, Where + TEXT(", half an hour of all three"));

			Expect(*this, Model.ReleaseSustainedArt(Arts[Gone]), Where + TEXT(", one is let go"));
			const double Rate = 80.0 - Drains[Gone];
			ExpectExact(*this, Model.GetDrainPerHour(Path), Rate, Where + TEXT(", two drain on"));
			for (int32 Art = 0; Art < 3; ++Art)
			{
				Expect(*this, Model.IsSustainingArt(Arts[Art]) == (Art != Gone), Where + TEXT(", only that one went"));
			}
			Pass(Model, Combat, 0.5);
			ExpectAmount(*this, Model.GetReserve(Path), 60.0 - 0.5 * Rate, 100.0,
			             Where + TEXT(", two for half an hour"));

			// All that are left end together, however little each of them took
			Pass(Model, Combat, 60.0 / Rate - 0.5);
			ExpectExact(*this, Model.GetReserve(Path), 0.0, Where + TEXT(", the reserve is gone"));
			ExpectExact(*this, Model.GetDrainPerHour(Path), 0.0, Where + TEXT(", and every drain with it"));
			for (const int64 Art : Arts)
			{
				ExpectEnded(*this, Model, Art, Where + TEXT(", at the end"));
			}
		}

		// The same art twice is two arts
		FMurimCultivationModel Twice = Triple(*this, 1);
		const int64 One = Hold(*this, Twice, Path, 20.0);
		const int64 Two = Hold(*this, Twice, Path, 20.0);
		Pass(Twice, Combat, 1.0);
		ExpectAmount(*this, Twice.GetReserve(Path), 60.0, 100.0, Where + TEXT(", twice the drain"));
		Expect(*this, Twice.ReleaseSustainedArt(One) && Twice.IsSustainingArt(Two), Where + TEXT(", one of the twins"));
		ExpectExact(*this, Twice.GetDrainPerHour(Path), 20.0, Where + TEXT(", the other drains on"));
	}

	// One stretch in which each reserve runs out at its own moment, or not at all, and goes its own way afterwards
	FMurimCultivationModel Model = Triple(*this, 1);
	const int64 Mantle = Hold(*this, Model, Body, 400.0);  // Empty after a quarter of an hour
	const int64 Veil = Hold(*this, Model, Essence, 200.0); // After half an hour
	const int64 Phantom = Hold(*this, Model, Soul, 100.0); // After a whole one
	ExpectExact(*this, Model.GetDrainPerHour(Body), 400.0, TEXT("Blood Essence pays for the mantle"));
	ExpectExact(*this, Model.GetDrainPerHour(Essence), 200.0, TEXT("Essence pays for the veil"));
	ExpectExact(*this, Model.GetDrainPerHour(Soul), 100.0, TEXT("Soul Essence pays for the phantom"));
	Pass(Model, Circulation, 0.375);
	Expect(*this, !Model.IsSustainingArt(Mantle) && Model.IsSustainingArt(Veil) && Model.IsSustainingArt(Phantom),
	       TEXT("Only the mantle is over"));
	ExpectAmount(*this, Model.GetReserve(Body), 50.0, 100.0, TEXT("The body rests while the others drain"));
	ExpectAmount(*this, Model.GetReserve(Essence), 25.0, 100.0, TEXT("Essence drains while the body rests"));
	Pass(Model, Circulation, 0.375);
	Expect(*this, !Model.IsSustainingArt(Veil) && Model.IsSustainingArt(Phantom), TEXT("Only the phantom is held"));
	ExpectExact(*this, Model.GetReserve(Body), 100.0, TEXT("The body is rested"));
	ExpectAmount(*this, Model.GetReserve(Essence), 3.125, 100.0, TEXT("A quarter hour of circulation"));
	ExpectAmount(*this, Model.GetReserve(Soul), 25.0, 100.0, TEXT("A quarter of the soul is left"));
	return !HasAnyErrors();
}

// T-CORE-41: EC-8, AC-011, rules 16, 24 and 25. One stretch past the moment of exhaustion, against the same stretch cut
// at that moment, in uneven parts and in single ticks. For each path, activity and surroundings, with two sets of
// numbers.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationRunOutT41Test, "MurimCore.Cultivation.T_CORE_41_EmptyInsideAStretch",
                                 MurimCultivationArtTest::Flags)

bool FMurimCultivationRunOutT41Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationArtTest;

	// By hand: 20 seconds of the mantle, then 10 seconds, a ninth of an hour, of recovery
	const double Ninth[] = {0.0,         100.0 / 9.0, 400.0 / 9.0, 400.0 / 9.0,
	                        400.0 / 9.0, 400.0 / 9.0, 400.0 / 9.0, 400.0 / 9.0};
	for (const EMurimCultivationActivity Activity : AllActivities)
	{
		FMurimCultivationModel Model = Triple(*this, 13);
		const int64 Mantle = Hold(*this, Model, Body, MantleDrain);
		Pass(Model, Activity, 30.0 * PlayHours);
		const FString Where = FString::Printf(TEXT("30 seconds of activity %d"), static_cast<int32>(Activity));
		ExpectAmount(*this, Model.GetReserve(Body), Ninth[static_cast<int32>(Activity)], 100.0, Where);
		ExpectEnded(*this, Model, Mantle, Where);
	}

	for (const bool bOdd : {false, true})
	{
		const FMurimCultivationConfig Config = bOdd ? OddConfig() : FMurimCultivationConfig{};
		for (const int32 Stages : {1, 14})
		{
			const FMurimCultivationModel Full = Triple(*this, Stages, Config);
			for (const EMurimCultivationPath Path : AllPaths)
			{
				const double Capacity = Full.GetReserveCapacity(Path);
				for (const EMurimCultivationActivity Activity : AllActivities)
				{
					for (const EMurimCultivationSurroundings Surroundings : AllSurroundings)
					{
						if (Surroundings != Ordinary && Activity != Circulation)
						{
							continue; // T-CORE-42 shows that they make no difference there
						}
						const double ToFull = HoursToFull(Config, Path, Activity, Surroundings);
						for (const int32 Ticks : {399, 400, 401, 720})
						{
							// Two arts that need 400 ticks for the whole reserve between them
							FMurimCultivationModel Start = Full;
							const double Drain = Capacity / (400.0 * TickHours);
							const int64 Large = Hold(*this, Start, Path, 0.7 * Drain);
							const int64 Small = Hold(*this, Start, Path, 0.3 * Drain);
							const FForecast Want = Foretell(Capacity, Drain, Capacity, ToFull, Ticks * TickHours);

							FMurimCultivationModel Once = Start;
							Pass(Once, Activity, Ticks * TickHours, Body, Surroundings);
							FMurimCultivationModel Cut = Start;
							Pass(Cut, Activity, std::fmin(400.0, Ticks) * TickHours, Body, Surroundings);
							Pass(Cut, Activity, (Ticks - 400) * TickHours, Body, Surroundings); // Nothing if too short
							FMurimCultivationModel Uneven = Start;
							for (const double Share : {0.37, 0.01, 0.23, 0.39})
							{
								Pass(Uneven, Activity, Share * Ticks * TickHours, Body, Surroundings);
							}
							FMurimCultivationModel Ticked = Start;
							PassTicks(Ticked, Activity, Ticks, Body, Surroundings);

							int32 Way = 0;
							for (FMurimCultivationModel* Each : {&Once, &Cut, &Uneven, &Ticked})
							{
								const FString Where =
								    FString::Printf(TEXT("Numbers %d, stage %d, path %d, activity %d, surroundings %d, "
								                         "%d ticks, way %d"),
								                    bOdd ? 1 : 0, Stages, Idx(Path), static_cast<int32>(Activity),
								                    static_cast<int32>(Surroundings), Ticks, Way++);
								ExpectAmount(*this, Each->GetReserve(Path), Want.Reserve, Capacity, Where);
								Expect(*this, Each->GetReserve(Path) >= 0.0, Where + TEXT(", never below zero"));
								Expect(*this, Want.bHeld == (Ticks < 400), Where + TEXT(", the end by hand"));
								for (const int64 Art : {Large, Small})
								{
									if (Want.bHeld)
									{
										Expect(*this, Each->IsSustainingArt(Art), Where + TEXT(", still held"));
									}
									else
									{
										ExpectEnded(*this, *Each, Art, Where);
									}
								}
								if (Ticks == 400)
								{
									// Not a moment of recovery on the last tick, so there is nothing to begin with
									Expect(*this, Each->BeginSustainedArt(Path, 1.0) == 0, Where + TEXT(", empty"));
									Expect(*this, Path != Body || Each->GetFatigue() == EMurimBodyFatigue::Exhausted,
									       Where + TEXT(", exhausted"));
								}
								for (const EMurimCultivationPath Other : AllPaths)
								{
									ExpectExact(*this, Each->GetReserve(Other),
									            Other == Path ? Each->GetReserve(Path) : Full.GetReserve(Other),
									            Where + TEXT(", full reserves stay full"));
								}
							}
						}
					}
				}
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-41: Rule 24. Under a held art no activity gives its reserve anything, down to a drain that takes less in a
// tick than a crumb. The other two reserves recover to the last digit as if no art were held.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationNoRecoveryT41Test,
                                 "MurimCore.Cultivation.T_CORE_41_NoRecoveryWhileHeld", MurimCultivationArtTest::Flags)

bool FMurimCultivationNoRecoveryT41Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationArtTest;

	for (const EMurimCultivationPath Path : AllPaths)
	{
		FMurimCultivationModel Half = Triple(*this, 6);
		for (const EMurimCultivationPath Each : AllPaths)
		{
			Expect(*this, Half.TrySpend(Each, 0.5 * Half.GetReserveCapacity(Each)), TEXT("Half of each"));
		}
		const double Capacity = Half.GetReserveCapacity(Path);
		for (const EMurimCultivationActivity Activity : AllActivities)
		{
			for (const EMurimCultivationSurroundings Surroundings : AllSurroundings)
			{
				const FString Where = FString::Printf(TEXT("Path %d, activity %d, surroundings %d"), Idx(Path),
				                                      static_cast<int32>(Activity), static_cast<int32>(Surroundings));
				FMurimCultivationModel Holding = Half;
				FMurimCultivationModel Free = Half;
				const int64 Art = Hold(*this, Holding, Path, Capacity / 100.0);
				for (const double Hours : {0.1, 0.9, 9.0, 30.0})
				{
					const double Before = Holding.GetReserve(Path);
					Pass(Holding, Activity, Hours, Body, Surroundings);
					Pass(Free, Activity, Hours, Body, Surroundings);
					ExpectAmount(*this, Holding.GetReserve(Path), Before - Capacity * Hours / 100.0, Capacity,
					             Where + TEXT(", it only drains"));
					for (const EMurimCultivationPath Other : AllPaths)
					{
						if (Other != Path)
						{
							ExpectExact(*this, Holding.GetReserve(Other), Free.GetReserve(Other),
							            Where + FString::Printf(TEXT(", path %d is as free as ever"), Idx(Other)));
						}
					}
				}
				// Once released, it recovers as a free one does from the same amount
				Expect(*this, Holding.ReleaseSustainedArt(Art), Where + TEXT(", released"));
				const double Left = Holding.GetReserve(Path);
				const double ToFull = HoursToFull(Holding.GetConfig(), Path, Activity, Surroundings);
				Pass(Holding, Activity, 0.05, Body, Surroundings);
				ExpectAmount(*this, Holding.GetReserve(Path), Foretell(Left, 0.0, Capacity, ToFull, 0.05).Reserve,
				             Capacity, Where + TEXT(", released, it recovers"));

				// From a full reserve, a millionth of it an hour. A tick of that is under a billionth.
				FMurimCultivationModel Slow = Triple(*this, 6);
				const int64 Whisper = Hold(*this, Slow, Path, 1e-6 * Capacity);
				PassTicks(Slow, Activity, 1800, Body, Surroundings);
				ExpectAmount(*this, Capacity - Slow.GetReserve(Path), 1e-6 * Capacity, 1e-4 * Capacity,
				             Where + TEXT(", crumbs add up"));
				Expect(*this, Slow.IsSustainingArt(Whisper), Where + TEXT(", and the whisper is held"));
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-41: Rules 14, 16 and 25. Spending the last of a reserve ends its arts at once. Spending less, or failing to
// spend, ends none.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationSpentArtT41Test, "MurimCore.Cultivation.T_CORE_41_SpendingTheLast",
                                 MurimCultivationArtTest::Flags)

bool FMurimCultivationSpentArtT41Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationArtTest;

	for (const EMurimCultivationPath Path : AllPaths)
	{
		const FString Where = FString::Printf(TEXT("Path %d"), Idx(Path));
		FMurimCultivationModel Start = Triple(*this, 1);
		int64 Arts[3];
		for (const EMurimCultivationPath Each : AllPaths)
		{
			Arts[Idx(Each)] = Hold(*this, Start, Each, 10.0);
		}
		const int64 Extra = Hold(*this, Start, Path, 30.0);
		Pass(Start, Combat, 1.0);
		ExpectAmount(*this, Start.GetReserve(Path), 60.0, 100.0, Where + TEXT(", an hour of both arts"));

		// A burst beside the held arts
		Expect(*this, Start.TrySpend(Path, 20.0), Where + TEXT(", a burst while holding"));
		Expect(*this, Start.IsSustainingArt(Arts[Idx(Path)]) && Start.IsSustainingArt(Extra),
		       Where + TEXT(", a burst ends nothing"));
		const FMurimCultivationState Before = Start.GetState();
		for (const double Bad : {0.0, -1.0, 41.0, NaN, Endless})
		{
			Expect(*this, !Start.TrySpend(Path, Bad), Where + TEXT(", a cost that cannot be paid"));
		}
		Expect(*this,
		       SameState(Start.GetState(), Before) && Start.IsSustainingArt(Arts[Idx(Path)]) &&
		           Start.IsSustainingArt(Extra),
		       Where + TEXT(", a refused cost ends nothing"));
		ExpectExact(*this, Start.GetDrainPerHour(Path), 40.0, Where + TEXT(", both still drain"));

		// All of it, or all but what counts as nothing
		for (const double Crumb : {0.0, -5e-8, 5e-8})
		{
			FMurimCultivationModel Model = Start;
			Expect(*this, Model.CanSpend(Path, Model.GetReserve(Path) + Crumb),
			       Where + TEXT(", the last can be spent"));
			Expect(*this, Model.IsSustainingArt(Arts[Idx(Path)]) && Model.IsSustainingArt(Extra),
			       Where + TEXT(", asking ends nothing"));
			Expect(*this, Model.TrySpend(Path, Model.GetReserve(Path) + Crumb), Where + TEXT(", the last of it"));
			ExpectExact(*this, Model.GetReserve(Path), 0.0, Where + TEXT(", nothing is left"));
			ExpectExact(*this, Model.GetDrainPerHour(Path), 0.0, Where + TEXT(", nothing drains"));
			ExpectEnded(*this, Model, Arts[Idx(Path)], Where + TEXT(", the last was spent"));
			ExpectEnded(*this, Model, Extra, Where + TEXT(", the last was spent"));
			for (const EMurimCultivationPath Other : AllPaths)
			{
				if (Other != Path)
				{
					Expect(*this, Model.IsSustainingArt(Arts[Idx(Other)]), Where + TEXT(", other paths hold on"));
					ExpectExact(*this, Model.GetDrainPerHour(Other), 10.0, Where + TEXT(", and drain on"));
				}
			}
			// No art is left to stand in the way of recovery
			Pass(Model, Path == Essence ? Circulation : Seclusion, 0.125);
			const double ToFull = Path == Body ? 0.25 : Path == Essence ? 8.0 : 96.0;
			ExpectAmount(*this, Model.GetReserve(Path), 100.0 * 0.125 / ToFull, 100.0, Where + TEXT(", it recovers"));
		}

		// A millionth is something, and an art can live on it
		FMurimCultivationModel Nearly = Start;
		Expect(*this, Nearly.TrySpend(Path, Nearly.GetReserve(Path) - 1e-4), Where + TEXT(", nearly all"));
		Expect(*this, Nearly.IsSustainingArt(Extra), Where + TEXT(", a millionth still holds it"));
		Pass(Nearly, Combat, TickHours);
		ExpectExact(*this, Nearly.GetReserve(Path), 0.0, Where + TEXT(", for less than a tick"));
		ExpectEnded(*this, Nearly, Extra, Where + TEXT(", a tick later"));
	}
	return !HasAnyErrors();
}

// T-CORE-41: Rule 26. A number is used once, across releases, exhaustion, refusals, Reset, Configure and loading.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationArtNumbersT41Test,
                                 "MurimCore.Cultivation.T_CORE_41_NumbersNeverReturn", MurimCultivationArtTest::Flags)

bool FMurimCultivationArtNumbersT41Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationArtTest;

	FMurimCultivationModel Model = NewCultivator();
	TArray<int64> Numbers;
	const FMurimCultivationState Trained = Triple(*this, 1).GetState();
	FMurimCultivationConfig Broken;
	Broken.EssenceFavorableHours = NaN;
	for (int32 Round = 0; Round < 24; ++Round)
	{
		const FString Where = FString::Printf(TEXT("Round %d"), Round);
		TakeUpMethods(Model); // Starting over forgets them
		for (const EMurimCultivationPath Path : AllPaths)
		{
			Climb(*this, Model, Path, 1);
		}
		TArray<int64> Mine;
		for (const EMurimCultivationPath Path : AllPaths)
		{
			for (int32 Art = 0; Art < 2; ++Art)
			{
				Model.BeginSustainedArt(Path, NaN); // A refusal in between must not upset the count
				const int64 Number = Hold(*this, Model, Path, 100.0);
				Expect(*this, !Numbers.Contains(Number), Where + TEXT(": a number came back"));
				Numbers.Add(Number);
				Mine.Add(Number);
			}
		}

		switch (Round % 6)
		{
		case 0:
			Model.Reset();
			break;
		case 1:
			Model.Configure(OddConfig());
			break;
		case 2:
			Model.Configure(Broken);
			break;
		case 3:
			Expect(*this, Model.RestoreState(Trained), Where + TEXT(": the saved state loads"));
			break;
		case 4:
			Pass(Model, Seclusion, 1.0); // 200 an hour leave nothing after half of one
			break;
		default:
			for (const int64 Number : Mine)
			{
				Expect(*this, Model.ReleaseSustainedArt(Number), Where + TEXT(": released"));
			}
			break;
		}
		for (const int64 Number : Mine)
		{
			ExpectEnded(*this, Model, Number, Where);
		}
		for (const EMurimCultivationPath Path : AllPaths)
		{
			ExpectExact(*this, Model.GetDrainPerHour(Path), 0.0, Where + TEXT(": nothing is held any more"));
		}
		if (Round % 6 == 4 || Round % 6 == 5)
		{
			Expect(*this, Model.RestoreState(Trained), Where + TEXT(": full again"));
		}
	}
	// An old number names no new art either
	const int64 Last = Hold(*this, Model, Body, 1.0);
	for (const int64 Number : Numbers)
	{
		ExpectEnded(*this, Model, Number, TEXT("Every old number"));
	}
	Expect(*this, Model.IsSustainingArt(Last), TEXT("The one art that is held"));
	return !HasAnyErrors();
}

// T-CORE-41: EC-10, rules 20 to 22 and 27. A state knows nothing of arts. Taking one ends them, a refused one does not.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationArtSavedT41Test, "MurimCore.Cultivation.T_CORE_41_LoadingEndsArts",
                                 MurimCultivationArtTest::Flags)

bool FMurimCultivationArtSavedT41Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationArtTest;

	FMurimCultivationModel Start = Triple(*this, 7);
	const FMurimCultivationState Untouched = Start.GetState();
	int64 Arts[3];
	for (const EMurimCultivationPath Path : AllPaths)
	{
		Arts[Idx(Path)] = Hold(*this, Start, Path, 20.0);
	}
	Expect(*this, SameState(Start.GetState(), Untouched), TEXT("Holding an art is not part of the state"));
	Pass(Start, Combat, 2.0);
	const FMurimCultivationState Drained = Start.GetState();

	// Refused states of every sort, the last of them broken on one path alone
	constexpr int32 Sorts = 6;
	for (int32 Sort = 0; Sort < Sorts; ++Sort)
	{
		for (const EMurimCultivationPath Path : AllPaths)
		{
			FMurimCultivationState Bad = Untouched;
			FMurimCultivationPathState& Mine = Bad.Paths[Idx(Path)];
			Bad.SchemaVersion = Sort == 0 ? 1 : 2;
			Mine.Reserve = Sort == 1 ? -1.0 : Sort == 2 ? NaN : Sort == 3 ? Endless : Mine.Reserve;
			Mine.StagesEntered = Sort == 4 ? 37 : Mine.StagesEntered;
			Mine.TrialsBegun = Sort == 5 ? 0 : Mine.TrialsBegun;
			const FString Where = FString::Printf(TEXT("Refused state %d on path %d"), Sort, Idx(Path));
			FMurimCultivationModel Model = Start;
			Expect(*this, !Model.RestoreState(Bad), Where);
			Expect(*this, SameState(Model.GetState(), Drained), Where + TEXT(": the present stays"));
			for (const EMurimCultivationPath Each : AllPaths)
			{
				Expect(*this, Model.IsSustainingArt(Arts[Idx(Each)]), Where + TEXT(": every art is still held"));
				ExpectExact(*this, Model.GetDrainPerHour(Each), 20.0, Where + TEXT(": every art still drains"));
			}
			Pass(Model, Rest, 1.0);
			ExpectAmount(*this, Model.GetReserve(Body), 40.0, 100.0, Where + TEXT(": and goes on"));
			Expect(*this, Model.ReleaseSustainedArt(Arts[Idx(Path)]), Where + TEXT(": until it is released"));
		}
	}

	// Accepted: an older state, the present one as it is, and an empty beginning
	for (const FMurimCultivationState& Good : {Untouched, Drained, FMurimCultivationState{}})
	{
		FMurimCultivationModel Model = Start;
		Expect(*this, Model.RestoreState(Good) && SameState(Model.GetState(), Good), TEXT("A good state is taken"));
		for (const EMurimCultivationPath Path : AllPaths)
		{
			ExpectEnded(*this, Model, Arts[Idx(Path)], TEXT("After loading"));
			ExpectExact(*this, Model.GetDrainPerHour(Path), 0.0, TEXT("Nothing drains after loading"));
		}
		// From there it goes on like one that never held anything
		FMurimCultivationModel Fresh;
		Expect(*this, Fresh.RestoreState(Good), TEXT("Another cultivator takes it too"));
		for (const EMurimCultivationActivity Activity : AllActivities)
		{
			Pass(Model, Activity, 0.1);
			Pass(Fresh, Activity, 0.1);
		}
		Expect(*this, SameState(Model.GetState(), Fresh.GetState()), TEXT("No trace of the arts is left"));
	}
	return !HasAnyErrors();
}

// T-CORE-41: Rules 13, 17 and 27. A stage gained, a trial and an injury leave an art held. It lives on what they leave
// in the reserve.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationArtThroughT41Test,
                                 "MurimCore.Cultivation.T_CORE_41_HeldThroughStageTrialAndInjury",
                                 MurimCultivationArtTest::Flags)

bool FMurimCultivationArtThroughT41Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationArtTest;

	for (const EMurimCultivationPath Path : AllPaths)
	{
		const FString Where = FString::Printf(TEXT("Path %d"), Idx(Path));

		// Late 2, Peak 2, the trial and Early 3, with a tenth of an hour of the art between them
		FMurimCultivationModel Model = Triple(*this, 7);
		double Left = Model.GetReserve(Path);
		const int64 Art = Hold(*this, Model, Path, 100.0);
		const auto HeldOn = [this, &Model, &Left, &Where, Path, Art](const TCHAR* When)
		{
			ExpectExact(*this, Model.GetReserve(Path), Left, Where + TEXT(", nothing is lost ") + When);
			Expect(*this, Model.IsSustainingArt(Art), Where + TEXT(", held ") + When);
			ExpectExact(*this, Model.GetDrainPerHour(Path), 100.0, Where + TEXT(", the same drain ") + When);
			Pass(Model, Rest, 0.1);
			ExpectAmount(*this, Model.GetReserve(Path), Left - 10.0, 100.0, Where + TEXT(", it drains on ") + When);
			Left = Model.GetReserve(Path);
		};
		Prepare(Model, Path);
		Expect(*this, Model.GetRank(Path).StagesEntered == 8, Where + TEXT(", a stage gained"));
		HeldOn(TEXT("on entering Peak"));
		Prepare(Model, Path);
		HeldOn(TEXT("while waiting for the trial"));
		int32 Trial = Model.BeginBreakthrough(Path);
		Expect(*this, Trial != 0, Where + TEXT(", a held art bars no trial"));
		HeldOn(TEXT("during the trial"));
		Expect(*this, Model.ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Failure), Where + TEXT(", it fails"));
		HeldOn(TEXT("after a failure"));
		Trial = Model.BeginBreakthrough(Path);
		Expect(*this, Model.ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Success),
		       Where + TEXT(", it succeeds"));
		Expect(*this, Model.GetRank(Path).StagesEntered == 9, Where + TEXT(", a realm gained"));
		HeldOn(TEXT("in the new realm"));

		// An art can begin during a trial, and end in it without ending the trial
		FMurimCultivationModel Trying = Triple(*this, 8);
		Prepare(Trying, Path);
		Trial = Trying.BeginBreakthrough(Path);
		const int64 Desperate = Hold(*this, Trying, Path, 100.0);
		Pass(Trying, Combat, 24.0);
		ExpectEnded(*this, Trying, Desperate, Where + TEXT(", exhausted in the trial"));
		Expect(*this, Trying.GetActiveTrial(Path) == Trial, Where + TEXT(", the trial goes on"));
		Expect(*this, Trying.ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Success),
		       Where + TEXT(", and can be won empty"));

		// An injury on the path itself, and on another
		for (const EMurimCultivationPath Injured : AllPaths)
		{
			FMurimCultivationModel Hurt = Triple(*this, 8);
			const double Whole = Hurt.GetReserveCapacity(Path);
			const int64 Held = Hold(*this, Hurt, Path, 0.2 * Whole);
			Pass(Hurt, Combat, 1.0);
			EndTrial(*this, Hurt, Injured, EMurimTrialOutcome::Overstrain);
			const FString Place = Where + FString::Printf(TEXT(", injury %d"), Idx(Injured));
			// 80 of 100 do not fit into a fractured body. Every other reserve keeps what it has.
			const double Kept = Path == Body && Injured == Body ? 0.5 * Whole : 0.8 * Whole;
			ExpectAmount(*this, Hurt.GetReserve(Path), Kept, Whole, Place + TEXT(": what is left"));
			Expect(*this, Hurt.IsSustainingArt(Held), Place + TEXT(": still held"));
			ExpectExact(*this, Hurt.GetDrainPerHour(Path), 0.2 * Whole, Place + TEXT(": the same drain"));
			const double Lasts = Kept / (0.2 * Whole);
			Pass(Hurt, Combat, Lasts - 0.25);
			ExpectAmount(*this, Hurt.GetReserve(Path), 0.05 * Whole, Whole, Place + TEXT(": a quarter hour short"));
			Expect(*this, Hurt.IsSustainingArt(Held), Place + TEXT(": held to the last"));
			Pass(Hurt, Combat, 0.25);
			ExpectExact(*this, Hurt.GetReserve(Path), 0.0, Place + TEXT(": empty"));
			ExpectEnded(*this, Hurt, Held, Place);
			ExpectExact(*this, Hurt.GetInjuryHoursLeft(Injured), 48.0, Place + TEXT(": no art heals or harms"));
		}
	}

	// The mantle over a fracture: 5 a second from the 50 that fit, then half a reserve at the injured pace
	FMurimCultivationModel Cracked = Triple(*this, 12);
	const int64 Mantle = Hold(*this, Cracked, Body, MantleDrain);
	EndTrial(*this, Cracked, Body, EMurimTrialOutcome::Overstrain);
	Pass(Cracked, Rest, 9.0 * PlayHours);
	ExpectAmount(*this, Cracked.GetReserve(Body), 5.0, 100.0, TEXT("Nine seconds from fifty"));
	Pass(Cracked, Rest, PlayHours + 0.125);
	ExpectEnded(*this, Cracked, Mantle, TEXT("After ten seconds"));
	ExpectAmount(*this, Cracked.GetReserve(Body), 25.0, 100.0, TEXT("Half of the fifty that a fractured body holds"));

	// Blocked channels still pay for an art, but no circulation brings the Essence back after it
	for (const EMurimCultivationSurroundings Surroundings : AllSurroundings)
	{
		FMurimCultivationModel Blocked = Triple(*this, 4);
		const int64 Veil = Hold(*this, Blocked, Essence, Blocked.GetReserve(Essence));
		EndTrial(*this, Blocked, Essence, EMurimTrialOutcome::Overstrain);
		Pass(Blocked, Circulation, 50.0, Body, Surroundings);
		ExpectEnded(*this, Blocked, Veil, TEXT("Fifty hours over blocked channels"));
		ExpectExact(*this, Blocked.GetReserve(Essence), 0.0, TEXT("Nothing comes back to a blocked channel"));
	}
	return !HasAnyErrors();
}

// T-CORE-41: Rules 10, 16, 17, 24 and 25. The treatment heals while an art is held, whether the art outlasts it or not.
// A body emptied before it heals recovers at the injured pace first and at its full pace afterwards.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationArtTreatedT41Test,
                                 "MurimCore.Cultivation.T_CORE_41_HeldThroughTreatment", MurimCultivationArtTest::Flags)

bool FMurimCultivationArtTreatedT41Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationArtTest;

	FMurimCultivationModel Hurt = Triple(*this, 8);
	EndTrial(*this, Hurt, Body, EMurimTrialOutcome::Overstrain);
	ExpectExact(*this, Hurt.GetReserve(Body), 50.0, TEXT("A fractured body starts with fifty"));

	// One point an hour lasts two hours longer than the injury
	FMurimCultivationModel Long = Hurt;
	const int64 Slow = Hold(*this, Long, Body, 1.0);
	FMurimCultivationModel Longer = Long;
	Pass(Long, Rehabilitation, 47.0);
	ExpectAmount(*this, Long.GetReserve(Body), 3.0, 100.0, TEXT("47 hours, injured"));
	Expect(*this, Long.IsInjured(Body) && Long.IsSustainingArt(Slow), TEXT("Injured and holding"));
	Pass(Long, Rehabilitation, 2.0);
	ExpectAmount(*this, Long.GetReserve(Body), 1.0, 100.0, TEXT("49 hours, no rest from the healed one"));
	Expect(*this, !Long.IsInjured(Body) && Long.IsSustainingArt(Slow), TEXT("Healed and holding"));
	Pass(Long, Rehabilitation, 1.125);
	ExpectAmount(*this, Long.GetReserve(Body), 50.0, 100.0, TEXT("Empty after 50, then half a rest"));
	Pass(Longer, Rehabilitation, 50.125);
	ExpectAmount(*this, Longer.GetReserve(Body), 50.0, 100.0, TEXT("The same in one stretch"));
	ExpectEnded(*this, Longer, Slow, TEXT("After fifty hours"));

	// A tenth of an hour of treatment left. The art ends before, at and after the moment of healing.
	FMurimCultivationModel Nearly = Hurt;
	Pass(Nearly, Rehabilitation, 47.9);
	ExpectExact(*this, Nearly.GetReserve(Body), 50.0, TEXT("All that a fractured body holds"));
	struct FCase
	{
		double ArtHours;
		int32 Ticks;
		double Left;
	};
	const FCase Cases[] = {{0.05, 270, 30.0},  // 0.05 h at 200 an hour, then 0.05 h at 400
	                       {0.1, 270, 20.0},   // 0.05 h at 400
	                       {0.15, 360, 20.0}}; // The same, later
	for (const FCase& Case : Cases)
	{
		FMurimCultivationModel Start = Nearly;
		const int64 Art = Hold(*this, Start, Body, 50.0 / Case.ArtHours);
		FMurimCultivationModel Once = Start;
		Pass(Once, Rehabilitation, Case.Ticks * TickHours);
		FMurimCultivationModel Thirds = Start;
		for (int32 Part = 0; Part < 3; ++Part)
		{
			Pass(Thirds, Rehabilitation, Case.Ticks * TickHours / 3.0);
		}
		FMurimCultivationModel Ticked = Start;
		PassTicks(Ticked, Rehabilitation, Case.Ticks);
		for (FMurimCultivationModel* Each : {&Once, &Thirds, &Ticked})
		{
			const FString Where = FString::Printf(TEXT("An art of %g h in %d ticks"), Case.ArtHours, Case.Ticks);
			ExpectAmount(*this, Each->GetReserve(Body), Case.Left, 100.0, Where);
			Expect(*this, !Each->IsInjured(Body), Where + TEXT(": healed"));
			ExpectExact(*this, Each->GetReserveCapacity(Body), 100.0, Where + TEXT(": the whole capacity"));
			ExpectEnded(*this, *Each, Art, Where);
		}
	}

	// On the other two paths treatment heals the injury and gives nothing back. The body beside them rests.
	for (const EMurimCultivationPath Path : {Essence, Soul})
	{
		FMurimCultivationModel Model = Triple(*this, 8);
		EndTrial(*this, Model, Path, EMurimTrialOutcome::Overstrain);
		Expect(*this, Model.TrySpend(Body, 100.0), TEXT("A tired body"));
		const double Capacity = Model.GetReserveCapacity(Path);
		const int64 Art = Hold(*this, Model, Path, Capacity / 60.0);
		Pass(Model, Rehabilitation, 48.0, Path);
		Expect(*this, !Model.IsInjured(Path) && Model.IsSustainingArt(Art), TEXT("Healed under a held art"));
		ExpectAmount(*this, Model.GetReserve(Path), 0.2 * Capacity, Capacity, TEXT("48 of 60 hours"));
		ExpectExact(*this, Model.GetReserve(Body), 100.0, TEXT("A rested body"));
		Pass(Model, Rehabilitation, 48.0, Path);
		ExpectEnded(*this, Model, Art, TEXT("After 60 hours"));
		ExpectExact(*this, Model.GetReserve(Path), 0.0, TEXT("Treatment restores neither Essence nor Soul Essence"));
	}
	return !HasAnyErrors();
}

// T-CORE-41: Time without end, and drains at both ends of what a number can hold. Nothing sticks, overflows or goes
// below zero.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationArtEndlessT41Test, "MurimCore.Cultivation.T_CORE_41_EndlessHours",
                                 MurimCultivationArtTest::Flags)

bool FMurimCultivationArtEndlessT41Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationArtTest;

	const FMurimCultivationModel Full = Triple(*this, 8);
	for (const EMurimCultivationPath Path : AllPaths)
	{
		const double Capacity = Full.GetReserveCapacity(Path);
		for (const EMurimCultivationActivity Activity : AllActivities)
		{
			const FString Where =
			    FString::Printf(TEXT("Path %d, activity %d"), Idx(Path), static_cast<int32>(Activity));
			const bool bRestores = HoursToFull(Full.GetConfig(), Path, Activity, Ordinary) > 0.0;
			for (const double Drain : {1.0, 1e6, Largest})
			{
				for (const double Hours : {1e6, Largest, Endless})
				{
					FMurimCultivationModel Model = Full;
					const int64 Art = Hold(*this, Model, Path, Drain);
					Pass(Model, Activity, Hours);
					ExpectEnded(*this, Model, Art, Where + TEXT(", in the end"));
					ExpectExact(*this, Model.GetReserve(Path), bRestores ? Capacity : 0.0, Where + TEXT(", for good"));
				}
			}

			// A drain so small that its end is out of reach of any finite number of hours
			FMurimCultivationModel Faint = Full;
			const int64 Breath = Hold(*this, Faint, Path, Smallest);
			Pass(Faint, Activity, 1e6);
			Expect(*this, Faint.IsSustainingArt(Breath), Where + TEXT(", a breath lasts a million hours"));
			ExpectAmount(*this, Faint.GetReserve(Path), Capacity, Capacity, Where + TEXT(", and costs nothing"));
			Pass(Faint, Activity, Endless);
			ExpectEnded(*this, Faint, Breath, Where + TEXT(", though not forever"));
			ExpectExact(*this, Faint.GetReserve(Path), bRestores ? Capacity : 0.0, Where + TEXT(", and then for good"));

			// Two of the largest drains add up to more than a number can hold, so the second cannot begin
			FMurimCultivationModel Torrent = Full;
			const int64 One = Hold(*this, Torrent, Path, Largest);
			Expect(*this, Torrent.BeginSustainedArt(Path, Largest) == 0, Where + TEXT(", no second torrent"));
			ExpectExact(*this, Torrent.GetDrainPerHour(Path), Largest, Where + TEXT(", the first alone"));
			Pass(Torrent, Activity, TickHours);
			ExpectEnded(*this, Torrent, One, Where + TEXT(", a torrent"));
			const double ToFull = HoursToFull(Full.GetConfig(), Path, Activity, Ordinary);
			ExpectAmount(*this, Torrent.GetReserve(Path), ToFull > 0.0 ? Capacity * TickHours / ToFull : 0.0, Capacity,
			             Where + TEXT(", gone at once"));
		}
	}
	return !HasAnyErrors();
}

// T-CORE-41: EC-8, rules 16 and 25. The moment of the end is a time, so neither the pace of a drain nor the size of a
// reserve may shift what recovers after it. In a reserve of 1.3 billion the billionth that counts as empty is 1.3.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationArtPaceT41Test, "MurimCore.Cultivation.T_CORE_41_AnyPaceEndsOnTime",
                                 MurimCultivationArtTest::Flags)

bool FMurimCultivationArtPaceT41Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationArtTest;

	FMurimCultivationConfig Vast;
	Vast.BloodEssenceCapacity = 10000.0;
	Vast.BloodEssenceGrowthPerRealm = 4.0;
	const FMurimCultivationModel Small = Triple(*this, 1);
	const FMurimCultivationModel Late = Triple(*this, 35, Vast);

	struct FCase
	{
		const TCHAR* Name;
		const FMurimCultivationModel& Start;
		EMurimCultivationPath Path;
		EMurimCultivationActivity Activity;
		double Reserve;
		double Drain;
		double Hours; // in all
	};
	const FCase Cases[] = {
	    {TEXT("a whisper"), Small, Body, EMurimCultivationActivity::Rest, 1e-6, 1e-7, 10.1},
	    {TEXT("a murmur"), Small, Body, EMurimCultivationActivity::Rest, 0.01, 1e-4, 100.0109},
	    {TEXT("a murmur, circulating"), Small, Essence, EMurimCultivationActivity::Circulation, 0.01, 1e-4, 101.0},
	    {TEXT("a vast reserve"), Late, Body, EMurimCultivationActivity::Lull, 1.5, 1.0, 2.0},
	    {TEXT("the guide's pace"), Small, Body, EMurimCultivationActivity::Lull, 70.0, 450.0, 0.25},
	    {TEXT("a torrent"), Small, Soul, EMurimCultivationActivity::Seclusion, 100.0, Largest, 2.0},
	    {TEXT("a torrent, longer"), Small, Soul, EMurimCultivationActivity::Seclusion, 100.0, Largest, 9.0}};
	for (const FCase& Case : Cases)
	{
		FMurimCultivationModel Start = Case.Start;
		FMurimCultivationState State = Start.GetState();
		State.Paths[Idx(Case.Path)].Reserve = Case.Reserve;
		Expect(*this, Start.RestoreState(State), FString(Case.Name) + TEXT(", set up"));

		const double Capacity = Start.GetReserveCapacity(Case.Path);
		const double ToFull = HoursToFull(Start.GetConfig(), Case.Path, Case.Activity, Ordinary);
		const double Want = Capacity * (Case.Hours - Case.Reserve / Case.Drain) / ToFull;
		// The last two cuts fall just before and just after the end
		const double End = Case.Reserve / Case.Drain;
		for (const double Cut : {0.0, 0.5 * Case.Hours, 0.6667 * End, 0.99999 * End, 1.00001 * End})
		{
			FMurimCultivationModel Model = Start;
			const int64 Art = Hold(*this, Model, Case.Path, Case.Drain);
			Pass(Model, Case.Activity, Cut);
			Pass(Model, Case.Activity, Case.Hours - Cut);
			const FString Where = FString::Printf(TEXT("%s, cut at %g"), Case.Name, Cut);
			ExpectEnded(*this, Model, Art, Where);
			const double Got = Model.GetReserve(Case.Path);
			Expect(*this, std::fabs(Got - Want) <= 1e-6 * Capacity,
			       FString::Printf(TEXT("%s: got %.17g, expected %.17g"), *Where, Got, Want));
		}
	}

	// Rounding over a million ticks must not keep two arts alive past their end, where one could then block recovery.
	FMurimCultivationModel Whole = Small;
	FMurimCultivationModel Ticked = Small;
	const int64 WholeArts[] = {Hold(*this, Whole, Body, 0.159999999), Hold(*this, Whole, Body, 1e-9)};
	const int64 TickedArts[] = {Hold(*this, Ticked, Body, 0.159999999), Hold(*this, Ticked, Body, 1e-9)};
	Pass(Whole, EMurimCultivationActivity::Combat, 625.0);
	PassTicks(Ticked, EMurimCultivationActivity::Combat, 625 * 1800);
	for (int32 ArtIdx = 0; ArtIdx < 2; ++ArtIdx)
	{
		ExpectEnded(*this, Whole, WholeArts[ArtIdx], TEXT("625 hours at once"));
		ExpectEnded(*this, Ticked, TickedArts[ArtIdx], TEXT("625 hours in ticks"));
	}

	// So long that the last step before the end rounds to nothing left. Nothing left means that it has ended.
	FMurimCultivationModel Ages = Small;
	const int64 AgesArt = Hold(*this, Ages, Body, 8.9e-7);
	Pass(Ages, EMurimCultivationActivity::Combat, std::nextafter(100.0 / 8.9e-7, 0.0));
	Expect(*this, Ages.IsSustainingArt(AgesArt) == (Ages.GetReserve(Body) > 0.0), TEXT("Nothing left, nothing held"));

	// A stage gained lets a little more count as empty. The art lives on what is left all the same.
	FMurimCultivationModel Grown = Late;
	FMurimCultivationState State = Grown.GetState();
	State.Paths[Idx(Body)].Reserve = 1.5;
	Expect(*this, Grown.RestoreState(State), TEXT("A crumb at Late 9"));
	const int64 Art = Hold(*this, Grown, Body, 1.0);
	Grown.Train(Body, Grown.GetConfig().SessionsPerStage);
	Expect(*this, Grown.GetRank(Body).IsSummit(), TEXT("Peak 9"));
	Pass(Grown, EMurimCultivationActivity::Combat, 1.4);
	Expect(*this, Grown.IsSustainingArt(Art), TEXT("It lasts an hour and a half"));
	Pass(Grown, EMurimCultivationActivity::Combat, 0.1);
	ExpectEnded(*this, Grown, Art, TEXT("And no longer"));
	return !HasAnyErrors();
}

// T-CORE-41: C23, AC-006, rules 19 and 25. Draining tires the body at the same marks as spending. The guide's fighter
// strikes for 200, 180 and 150 under the mantle and for 60 when it collapses. Penalties lift again and never stack.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationArtFatigueT41Test,
                                 "MurimCore.Cultivation.T_CORE_41_FatigueWhileDraining", MurimCultivationArtTest::Flags)

bool FMurimCultivationArtFatigueT41Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationArtTest;

	struct FMark
	{
		int32 Ticks;
		EMurimBodyFatigue Mark;
		double Penalty;
	};
	// A quarter point a tick
	const FMark Down[] = {{0, EMurimBodyFatigue::Fresh, 1.0},      {199, EMurimBodyFatigue::Fresh, 1.0},
	                      {200, EMurimBodyFatigue::Visible, 1.0},  {299, EMurimBodyFatigue::Visible, 1.0},
	                      {300, EMurimBodyFatigue::Labored, 0.9},  {359, EMurimBodyFatigue::Labored, 0.9},
	                      {360, EMurimBodyFatigue::Severe, 0.75},  {399, EMurimBodyFatigue::Severe, 0.75},
	                      {400, EMurimBodyFatigue::Exhausted, 0.6}};
	// A point in 18 ticks of a lull
	const FMark Up[] = {{1, EMurimBodyFatigue::Severe, 0.75},   {180, EMurimBodyFatigue::Severe, 0.75},
	                    {181, EMurimBodyFatigue::Labored, 0.9}, {450, EMurimBodyFatigue::Labored, 0.9},
	                    {451, EMurimBodyFatigue::Visible, 1.0}, {900, EMurimBodyFatigue::Visible, 1.0},
	                    {901, EMurimBodyFatigue::Fresh, 1.0},   {1800, EMurimBodyFatigue::Fresh, 1.0}};
	for (const EMurimCultivationActivity Activity : {Combat, Rest})
	{
		const FMurimCultivationModel Full = Triple(*this, 13);
		const FMurimBodyAttributes Trained = Full.GetTrainedBody();
		FMurimCultivationModel Ticked = Full;
		const int64 Mantle = Hold(*this, Ticked, Body, MantleDrain);
		const FMurimCultivationModel Start = Ticked;
		int32 Done = 0;
		for (const FMark& Mark : Down)
		{
			PassTicks(Ticked, Activity, Mark.Ticks - Done);
			Done = Mark.Ticks;
			FMurimCultivationModel Once = Start;
			Pass(Once, Activity, Mark.Ticks * TickHours);
			for (const FMurimCultivationModel* Each : {&Ticked, &Once})
			{
				const FString Where = FString::Printf(TEXT("%d ticks of the mantle in activity %d, at once %d"),
				                                      Mark.Ticks, static_cast<int32>(Activity), Each == &Once ? 1 : 0);
				ExpectFatigue(*this, *Each, Mark.Mark, Mark.Penalty, Where);
				ExpectExact(*this, Each->GetTrainedBody().Strength, Trained.Strength, Where + TEXT(", training stays"));
				const bool bHeld = Each->IsSustainingArt(Mantle);
				Expect(*this, bHeld == (Mark.Ticks < 400), Where + TEXT(", held until it is empty"));
				const double Strike =
				    100.0 * Each->GetEffectiveBody().Strength / Trained.Strength * (bHeld ? 2.0 : 1.0);
				ExpectAmount(*this, Strike, Mark.Ticks < 400 ? 200.0 * Mark.Penalty : 60.0, 100.0,
				             Where + TEXT(", the strike"));
			}
		}

		Done = 0;
		for (const FMark& Mark : Up)
		{
			PassTicks(Ticked, Lull, Mark.Ticks - Done);
			Done = Mark.Ticks;
			ExpectFatigue(*this, Ticked, Mark.Mark, Mark.Penalty,
			              FString::Printf(TEXT("%d ticks of a lull later"), Mark.Ticks));
		}
		ExpectExact(*this, Ticked.GetEffectiveBody().Strength, Trained.Strength, TEXT("Full recovery"));

		// Held at ten points, rest lifts nothing. Released, it does.
		FMurimCultivationModel Tired = Start;
		Pass(Tired, Activity, 360 * TickHours);
		Pass(Tired, Rest, TickHours);
		ExpectFatigue(*this, Tired, EMurimBodyFatigue::Severe, 0.75, TEXT("Resting under the mantle"));
		Expect(*this, Tired.ReleaseSustainedArt(Mantle), TEXT("Released in time"));
		ExpectFatigue(*this, Tired, EMurimBodyFatigue::Severe, 0.75, TEXT("Letting go restores nothing by itself"));
		Pass(Tired, Rest, 0.01);
		ExpectFatigue(*this, Tired, EMurimBodyFatigue::Labored, 0.9, TEXT("Rest after letting go"));
	}

	// The other two reserves tire nobody, with a trained body or without one
	for (const int32 BodyStages : {0, 13})
	{
		FMurimCultivationModel Dual = NewCultivator();
		Climb(*this, Dual, Body, BodyStages);
		for (const EMurimCultivationPath Path : {Essence, Soul})
		{
			Climb(*this, Dual, Path, 5);
			const int64 Art = Hold(*this, Dual, Path, 1000.0);
			Pass(Dual, Combat, 10.0);
			ExpectEnded(*this, Dual, Art, TEXT("A mystic or spiritual art at its end"));
			ExpectFatigue(*this, Dual, EMurimBodyFatigue::Fresh, 1.0, TEXT("The body did not pay"));
		}
	}
	return !HasAnyErrors();
}

// T-CORE-41: Rules 14 and 25. Draining and spending, to the last drop and again and again, cost no rank, session,
// insight or trained strength on any path.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationArtProgressT41Test,
                                 "MurimCore.Cultivation.T_CORE_41_ExhaustionCostsNoProgress",
                                 MurimCultivationArtTest::Flags)

bool FMurimCultivationArtProgressT41Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationArtTest;

	for (const int32 Stages : {1, 12, 14, 36})
	{
		FMurimCultivationModel Model = Triple(*this, Stages);
		for (const EMurimCultivationPath Path : AllPaths)
		{
			Model.Train(Path, 7); // Something done towards the next step, except at the summit
			Model.RecordDemonstration(Path, EMurimDaoDepth::Embodiment);
		}
		const FMurimCultivationState Before = Model.GetState();
		const FMurimBodyAttributes Trained = Model.GetTrainedBody();
		const double Spirit = Model.GetSoulStrength();
		for (int32 Round = 0; Round < 4; ++Round)
		{
			for (const EMurimCultivationPath Path : AllPaths)
			{
				const FString Where = FString::Printf(TEXT("Stage %d, round %d, path %d"), Stages, Round, Idx(Path));
				if (Round % 2 == 0)
				{
					Hold(*this, Model, Path, Model.GetReserve(Path));
					Pass(Model, Combat, 1.0);
				}
				else
				{
					Expect(*this, Model.TrySpend(Path, Model.GetReserve(Path)), Where + TEXT(": spent"));
				}
				ExpectExact(*this, Model.GetReserve(Path), 0.0, Where + TEXT(": empty"));
				for (const EMurimCultivationPath Each : AllPaths)
				{
					Expect(*this, SameProgress(Model.GetState(), Before, Each), Where + TEXT(": progress stays"));
					Expect(*this, !Model.IsInjured(Each), Where + TEXT(": nobody is hurt"));
				}
				ExpectExact(*this, Model.GetTrainedBody().Strength, Trained.Strength, Where + TEXT(": strength"));
				ExpectExact(*this, Model.GetTrainedBody().Speed, Trained.Speed, Where + TEXT(": speed"));
				ExpectExact(*this, Model.GetTrainedBody().Durability, Trained.Durability, Where + TEXT(": durability"));
				ExpectExact(*this, Model.GetSoulStrength(), Spirit, Where + TEXT(": soul strength"));
				Expect(*this, Model.IsImmortal() == (Stages == 36), Where + TEXT(": immortality"));
			}
			Pass(Model, Circulation, 5000.0);
			Pass(Model, Seclusion, 5000.0);
		}
	}
	return !HasAnyErrors();
}

// T-CORE-41: C21. Two cultivators have two sets of reserves and arts, even when their arts bear the same numbers.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationArtTwoT41Test, "MurimCore.Cultivation.T_CORE_41_TwoCultivators",
                                 MurimCultivationArtTest::Flags)

bool FMurimCultivationArtTwoT41Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationArtTest;

	FMurimCultivationModel Hero = Triple(*this, 5);
	FMurimCultivationModel Rival = Triple(*this, 5);
	for (const EMurimCultivationPath Path : AllPaths)
	{
		const FString Where = FString::Printf(TEXT("Path %d"), Idx(Path));
		const FMurimCultivationState Before = Rival.GetState();
		const int64 Mine = Hold(*this, Hero, Path, 50.0);
		ExpectExact(*this, Rival.GetDrainPerHour(Path), 0.0, Where + TEXT(", the rival holds nothing"));
		const int64 Theirs = Hold(*this, Rival, Path, 5.0);
		Pass(Hero, Combat, 1.0);
		Expect(*this, SameState(Rival.GetState(), Before), Where + TEXT(", the hero's hour is not the rival's"));
		ExpectExact(*this, Rival.GetDrainPerHour(Path), 5.0, Where + TEXT(", nor is the hero's drain"));
		Expect(*this, Hero.ReleaseSustainedArt(Mine), Where + TEXT(", the hero lets go"));
		Expect(*this, Rival.IsSustainingArt(Theirs), Where + TEXT(", the rival does not"));

		const double Left = Hero.GetReserve(Path);
		Pass(Rival, Combat, 1.0);
		ExpectAmount(*this, Rival.GetReserve(Path), Rival.GetReserveCapacity(Path) - 5.0,
		             Rival.GetReserveCapacity(Path), Where + TEXT(", the rival pays for one art"));
		ExpectExact(*this, Hero.GetReserve(Path), Left, Where + TEXT(", the hero for none of it"));
		const int64 Again = Hold(*this, Hero, Path, 1.0);
		Rival.Reset();
		Expect(*this, Hero.IsSustainingArt(Again), Where + TEXT(", the rival starting over ends no art of the hero's"));
		Expect(*this, Hero.ReleaseSustainedArt(Again), Where + TEXT(", tidied up"));
		Rival = Triple(*this, 5);
	}
	return !HasAnyErrors();
}

// T-CORE-41: Rules 14 to 16 and 23 to 27 at once. Random arts, costs, waits and loads on three sound paths, against
// what the rules foretell. Beside it a twin whose time comes in many parts must lead the same life.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationArtRandomT41Test, "MurimCore.Cultivation.T_CORE_41_RandomArts",
                                 MurimCultivationArtTest::Flags)

bool FMurimCultivationArtRandomT41Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationArtTest;

	struct FHeld
	{
		int64 Number = 0;
		int64 TwinNumber = 0;
		EMurimCultivationPath Path = EMurimCultivationPath::Body;
		double Drain = 0.0;
		bool bHeld = false;
	};
	int32 RanOut = 0;
	int32 SpentOut = 0;
	int32 Releases = 0;
	int32 Loads = 0;
	int32 Together = 0;
	for (int32 Life = 0; Life < 10; ++Life)
	{
		FMurimRng Rng(20261229ULL + static_cast<uint64>(Life));
		const FMurimCultivationConfig Config = Life % 2 == 0 ? FMurimCultivationConfig{} : OddConfig();
		FMurimCultivationModel Model = Triple(*this, 1 + 3 * Life, Config);
		FMurimCultivationModel Twin = Model;
		TArray<FHeld> Arts;
		for (int32 Turn = 0; Turn < 1500; ++Turn)
		{
			const EMurimCultivationPath Path = AllPaths[Rng.NextIntRange(0, 2)];
			const double Capacity = Model.GetReserveCapacity(Path);
			const int32 Kind = Rng.NextIntRange(0, 99);
			const FString Where =
			    FString::Printf(TEXT("Life %d, turn %d, kind %d, path %d"), Life, Turn, Kind, Idx(Path));
			double Want[3];
			double Slack[3] = {}; // A cost is exact. Only time may round.
			for (const EMurimCultivationPath Each : AllPaths)
			{
				Want[Idx(Each)] = Model.GetReserve(Each);
			}
			const auto EndAllOn = [&Arts](EMurimCultivationPath On)
			{
				for (FHeld& Art : Arts)
				{
					Art.bHeld = Art.bHeld && Art.Path != On;
				}
			};

			if (Kind < 25)
			{
				// From an art that lasts days to one that lasts a minute
				FHeld Art;
				Art.Path = Path;
				Art.Drain = Capacity * 0.02 * std::pow(3000.0, Rng.NextDouble01());
				Art.Number = Model.BeginSustainedArt(Path, Art.Drain);
				Art.TwinNumber = Twin.BeginSustainedArt(Path, Art.Drain);
				Art.bHeld = Model.GetReserve(Path) > 1e-9 * Capacity;
				Expect(*this, (Art.Number != 0) == Art.bHeld && (Art.TwinNumber != 0) == Art.bHeld,
				       Where + TEXT(": an art can begin on anything but an empty reserve"));
				if (Art.bHeld)
				{
					Together += Model.GetDrainPerHour(Path) > Art.Drain ? 1 : 0;
					Arts.Add(Art);
				}
			}
			else if (Kind < 40)
			{
				if (Arts.Num() > 0)
				{
					// Mostly one of the latest, which may still be held, and now and then any that ever was
					const int32 Oldest = Rng.NextIntRange(0, 4) == 0 || Arts.Num() < 3 ? 0 : Arts.Num() - 3;
					FHeld& Art = Arts[Rng.NextIntRange(Oldest, Arts.Num() - 1)];
					Expect(*this, Model.ReleaseSustainedArt(Art.Number) == Art.bHeld, Where + TEXT(": the release"));
					Expect(*this, Twin.ReleaseSustainedArt(Art.TwinNumber) == Art.bHeld, Where + TEXT(": the twin's"));
					Releases += Art.bHeld ? 1 : 0;
					Art.bHeld = false;
				}
			}
			else if (Kind < 52)
			{
				const int32 Choice = Rng.NextIntRange(0, 5);
				const double Share = Choice == 0 ? 1.0 : Choice == 1 ? 1.5 : 0.9 * Rng.NextDouble01();
				const bool bPays = Want[Idx(Path)] > 1e-6 * Capacity && Share > 0.0 && Share <= 1.0;
				const double Amount = Share * Model.GetReserve(Path);
				if (Want[Idx(Path)] <= 0.0 || Want[Idx(Path)] > 1e-6 * Capacity) // Crumbs have tests of their own
				{
					SpentOut += bPays && Choice == 0 && Model.GetDrainPerHour(Path) > 0.0 ? 1 : 0;
					Expect(*this, Model.CanSpend(Path, Amount) == bPays, Where + TEXT(": the answer beforehand"));
					Expect(*this, Model.TrySpend(Path, Amount) == bPays, Where + TEXT(": the cost"));
					Expect(*this, Twin.TrySpend(Path, Share * Twin.GetReserve(Path)) == bPays,
					       Where + TEXT(": the twin's cost"));
					Want[Idx(Path)] -= bPays ? Amount : 0.0;
					if (bPays && Choice == 0)
					{
						EndAllOn(Path);
					}
				}
			}
			else if (Kind < 54)
			{
				Expect(*this, Model.RestoreState(Model.GetState()) && Twin.RestoreState(Twin.GetState()),
				       Where + TEXT(": any moment can be saved and loaded"));
				for (const EMurimCultivationPath Each : AllPaths)
				{
					EndAllOn(Each);
				}
				++Loads;
			}
			else
			{
				const EMurimCultivationActivity Activity = AllActivities[Rng.NextIntRange(0, 7)];
				const EMurimCultivationSurroundings Surroundings = AllSurroundings[Rng.NextIntRange(0, 2)];
				const double Hours = 0.001 * std::pow(20000.0, Rng.NextDouble01()); // Up to 20
				for (const EMurimCultivationPath Each : AllPaths)
				{
					const double Whole = Model.GetReserveCapacity(Each);
					double Drain = 0.0;
					for (const FHeld& Art : Arts)
					{
						Drain += Art.bHeld && Art.Path == Each ? Art.Drain : 0.0;
					}
					const FForecast Forecast = Foretell(Want[Idx(Each)], Drain, Whole,
					                                    HoursToFull(Config, Each, Activity, Surroundings), Hours);
					Want[Idx(Each)] = Forecast.Reserve;
					Slack[Idx(Each)] = Whole;
					if (Drain > 0.0 && !Forecast.bHeld)
					{
						EndAllOn(Each);
						++RanOut;
					}
				}
				Pass(Model, Activity, Hours, Path, Surroundings);
				const int32 Parts = Rng.NextIntRange(2, 40);
				for (int32 Part = 0; Part < Parts; ++Part)
				{
					Pass(Twin, Activity, Hours / Parts, Path, Surroundings);
				}
			}

			for (const EMurimCultivationPath Each : AllPaths)
			{
				const FString Place = Where + FString::Printf(TEXT(": reserve %d"), Idx(Each));
				const double Whole = Model.GetReserveCapacity(Each);
				ExpectAmount(*this, Model.GetReserve(Each), Want[Idx(Each)], Slack[Idx(Each)], Place);
				ExpectAmount(*this, Twin.GetReserve(Each), Model.GetReserve(Each), Whole, Place + TEXT(" of the twin"));
				Expect(*this, Model.GetReserve(Each) >= 0.0 && Model.GetReserve(Each) <= Whole,
				       Place + TEXT(" in bounds"));
				double Drain = 0.0;
				for (const FHeld& Art : Arts)
				{
					Drain += Art.bHeld && Art.Path == Each ? Art.Drain : 0.0;
				}
				ExpectAmount(*this, Model.GetDrainPerHour(Each), Drain, std::fmax(Drain, 1.0),
				             Place + TEXT(", its drain"));
			}
			for (const FHeld& Art : Arts)
			{
				Expect(*this, Model.IsSustainingArt(Art.Number) == Art.bHeld, Where + TEXT(": held or over"));
				Expect(*this, Twin.IsSustainingArt(Art.TwinNumber) == Art.bHeld, Where + TEXT(": the twin's art"));
			}
			if (HasAnyErrors())
			{
				return false; // The first broken turn is the one to read
			}
		}
	}

	// The play above must have been worth watching
	Expect(*this, RanOut >= 100 && SpentOut >= 20 && Releases >= 100 && Loads >= 20 && Together >= 100,
	       FString::Printf(TEXT("Too little happened: %d ran out, %d spent out, %d releases, %d loads, %d together"),
	                       RanOut, SpentOut, Releases, Loads, Together));
	return !HasAnyErrors();
}

// T-CORE-42: AC-012, rules 12, 15 and 16. From empty, circulation fills Essence in 8 hours, 4 where the surroundings
// are good and 16 on thin ground (methods rule 12), at any capacity, in one stretch or by the tick, and in proportion
// when the surroundings change on the way.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationFavorableT42Test, "MurimCore.Cultivation.T_CORE_42_EightHoursOrFour",
                                 MurimCultivationArtTest::Flags)

bool FMurimCultivationFavorableT42Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationArtTest;

	Expect(*this, FMurimCultivationPastime{}.Surroundings == Ordinary, TEXT("Surroundings are ordinary unless told"));
	for (const bool bOdd : {false, true})
	{
		const FMurimCultivationConfig Config = bOdd ? OddConfig() : FMurimCultivationConfig{};
		const int32 SlowHours = bOdd ? 10 : 8;
		const int32 FastHours = bOdd ? 7 : 4;
		const int32 ThinHours = bOdd ? 18 : 16;
		const auto HoursIn = [SlowHours, FastHours, ThinHours](EMurimCultivationSurroundings Surroundings)
		{
			return Surroundings == Favorable ? FastHours : Surroundings == Thin ? ThinHours : SlowHours;
		};
		for (const int32 Stages : {1, 8, 25, 36})
		{
			FMurimCultivationModel Empty = Triple(*this, Stages, Config);
			EmptyAll(*this, Empty);
			const double Capacity = Empty.GetReserveCapacity(Essence);
			for (const EMurimCultivationSurroundings Surroundings : AllSurroundings)
			{
				const int32 ToFull = HoursIn(Surroundings);
				const FString Where =
				    FString::Printf(TEXT("Numbers %d, stage %d, %d hours"), bOdd ? 1 : 0, Stages, ToFull);
				FMurimCultivationModel Hourly = Empty;
				for (int32 Hour = 1; Hour <= ToFull; ++Hour)
				{
					Pass(Hourly, Circulation, 1.0, Body, Surroundings);
					ExpectAmount(*this, Hourly.GetReserve(Essence), Capacity * Hour / ToFull, Capacity,
					             Where + FString::Printf(TEXT(", hour %d"), Hour));
				}
				FMurimCultivationModel Once = Empty;
				Pass(Once, Circulation, ToFull, Body, Surroundings);
				FMurimCultivationModel Ticked = Empty;
				PassTicks(Ticked, Circulation, ToFull * 1800 - 1, Body, Surroundings);
				Expect(*this, !Ticked.TrySpend(Essence, Capacity), Where + TEXT(", a tick short is not full"));
				PassTicks(Ticked, Circulation, 1, Body, Surroundings);
				for (FMurimCultivationModel* Each : {&Hourly, &Once, &Ticked})
				{
					ExpectExact(*this, Each->GetReserve(Essence), Capacity, Where + TEXT(", full on time"));
					Pass(*Each, Circulation, 100.0, Body, Surroundings);
					ExpectExact(*this, Each->GetReserve(Essence), Capacity, Where + TEXT(", and no fuller"));
					Expect(*this, Each->TrySpend(Essence, Capacity), Where + TEXT(", worth all it holds"));
				}
			}

			// Half of it in each place, for any two places in either order
			for (const EMurimCultivationSurroundings First : AllSurroundings)
			{
				for (const EMurimCultivationSurroundings Second : AllSurroundings)
				{
					FMurimCultivationModel Moving = Empty;
					Pass(Moving, Circulation, 0.5 * HoursIn(First), Body, First);
					ExpectAmount(*this, Moving.GetReserve(Essence), 0.5 * Capacity, Capacity,
					             TEXT("Half in one place"));
					Pass(Moving, Circulation, 0.5 * HoursIn(Second), Body, Second);
					ExpectExact(*this, Moving.GetReserve(Essence), Capacity, TEXT("The other half in the other"));
				}
			}
		}
	}

	// A place that is no better than another is allowed by the numbers and makes no difference
	FMurimCultivationConfig Plain;
	Plain.EssenceFavorableHours = Plain.EssenceHours;
	Plain.EssenceThinHours = Plain.EssenceHours;
	FMurimCultivationModel Here = Triple(*this, 5, Plain);
	ExpectExact(*this, Here.GetConfig().EssenceFavorableHours, 8.0, TEXT("The numbers are taken"));
	EmptyAll(*this, Here);
	ExpectExact(*this, Here.GetConfig().EssenceThinHours, 8.0, TEXT("All of them"));
	FMurimCultivationModel There = Here;
	FMurimCultivationModel Yonder = Here;
	Pass(Here, Circulation, 3.0, Body, Ordinary);
	Pass(There, Circulation, 3.0, Body, Favorable);
	Pass(Yonder, Circulation, 3.0, Body, Thin);
	Expect(*this, SameState(Here.GetState(), There.GetState()), TEXT("Equal numbers, equal places"));
	Expect(*this, SameState(Here.GetState(), Yonder.GetState()), TEXT("Equal numbers, equal thin ground"));
	return !HasAnyErrors();
}

// T-CORE-42: AC-012, rules 15 and 17. Good surroundings and thin ground do nothing for the other reserves, in any other
// activity, for an injury, for a blocked channel or for a reserve under a held art.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationNothingElseT42Test,
                                 "MurimCore.Cultivation.T_CORE_42_NothingButCirculation",
                                 MurimCultivationArtTest::Flags)

bool FMurimCultivationNothingElseT42Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationArtTest;

	for (int32 Hurt = 0; Hurt < 4; ++Hurt) // Body, Essence, Soul or nobody
	{
		for (const bool bHolding : {false, true})
		{
			FMurimCultivationModel Start = Triple(*this, 8);
			if (Hurt < 3)
			{
				EndTrial(*this, Start, AllPaths[Hurt], EMurimTrialOutcome::Overstrain);
			}
			EmptyAll(*this, Start);
			if (bHolding)
			{
				// A little back in every reserve, and an art on Essence that outlasts everything below
				Pass(Start, Circulation, 1.0);
				Pass(Start, Seclusion, 1.0);
				FMurimCultivationState Some = Start.GetState();
				Some.Paths[Idx(Essence)].Reserve = 100.0;
				Expect(*this, Start.RestoreState(Some), TEXT("Some Essence to hold an art on"));
				Hold(*this, Start, Essence, 0.5);
			}
			for (const EMurimCultivationActivity Activity : AllActivities)
			{
				for (const double Hours : {0.1, 3.0, 50.0})
				{
					for (const EMurimCultivationPath Treated : AllPaths)
					{
						const FString Where =
						    FString::Printf(TEXT("Injury %d, holding %d, activity %d, %g h, treating %d"), Hurt,
						                    bHolding ? 1 : 0, static_cast<int32>(Activity), Hours, Idx(Treated));
						FMurimCultivationModel Plain = Start;
						Pass(Plain, Activity, Hours, Treated, Ordinary);
						for (const EMurimCultivationSurroundings Elsewhere : {Favorable, Thin})
						{
							const FString Place =
							    Where + FString::Printf(TEXT(", surroundings %d"), static_cast<int32>(Elsewhere));
							FMurimCultivationModel Other = Start;
							Pass(Other, Activity, Hours, Treated, Elsewhere);
							const FMurimCultivationState Here = Plain.GetState();
							const FMurimCultivationState There = Other.GetState();
							Expect(*this, Here.Paths[0] == There.Paths[0] && Here.Paths[2] == There.Paths[2],
							       Place + TEXT(": Body and Soul do not notice"));
							const bool bDiffers = Activity == Circulation && Hurt != 1 && !bHolding;
							if (bDiffers)
							{
								const double Capacity = Other.GetReserveCapacity(Essence);
								const double ToFull = Elsewhere == Favorable ? 4.0 : 16.0;
								ExpectAmount(*this, Other.GetReserve(Essence),
								             std::fmin(Capacity, Capacity * Hours / ToFull), Capacity,
								             Place + TEXT(": four hours, or sixteen"));
								ExpectAmount(*this, Plain.GetReserve(Essence),
								             std::fmin(Capacity, Capacity * Hours / 8.0), Capacity,
								             Place + TEXT(": eight hours"));
								Expect(*this, SameProgress(Here, There, Essence),
								       Place + TEXT(": only the reserve differs"));
							}
							else
							{
								Expect(*this, SameState(Here, There), Place + TEXT(": Essence does not notice"));
							}
						}
					}
				}
			}
		}
	}

	// A blocked channel gets nothing from the best of places. Once healed it circulates in four hours again.
	FMurimCultivationModel Blocked = Triple(*this, 8);
	EndTrial(*this, Blocked, Essence, EMurimTrialOutcome::Overstrain);
	EmptyAll(*this, Blocked);
	Pass(Blocked, Circulation, 500.0, Body, Favorable);
	ExpectExact(*this, Blocked.GetReserve(Essence), 0.0, TEXT("Blocked in good surroundings"));
	ExpectExact(*this, Blocked.GetReserve(Body), 100.0, TEXT("The body rests all the same"));
	Pass(Blocked, Rehabilitation, 48.0, Essence, Favorable);
	ExpectExact(*this, Blocked.GetReserve(Essence), 0.0, TEXT("Treatment there restores none either"));
	Pass(Blocked, Circulation, 2.0, Body, Favorable);
	ExpectAmount(*this, Blocked.GetReserve(Essence), 0.5 * Blocked.GetReserveCapacity(Essence),
	             Blocked.GetReserveCapacity(Essence), TEXT("Healed, half in two hours"));
	return !HasAnyErrors();
}

// T-CORE-42: C21, AC-007, AC-012. All reserves start empty. Each at its own best rest, Blood Essence is full first and
// Soul Essence last, in any surroundings and at the closest numbers the ranges allow.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationFullOrderT42Test, "MurimCore.Cultivation.T_CORE_42_OrderToFull",
                                 MurimCultivationArtTest::Flags)

bool FMurimCultivationFullOrderT42Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationArtTest;

	FMurimCultivationConfig Closest;
	Closest.BloodEssenceRestHours = 1.0;
	Closest.BloodEssenceLullHours = 2.0;
	Closest.EssenceFavorableHours = 4.0;
	Closest.EssenceHours = 4.0;
	Closest.EssenceThinHours = 4.0;
	Closest.SoulEssenceHours = 8.0;
	struct FSetting
	{
		FMurimCultivationConfig Config;
		int32 Minutes[6]; // Rest, lull, favorable, ordinary and thin circulation, seclusion
	};
	const FSetting Settings[] = {{FMurimCultivationConfig{}, {15, 60, 240, 480, 960, 5760}},
	                             {Closest, {60, 120, 240, 240, 240, 480}}};
	for (const FSetting& Setting : Settings)
	{
		for (const int32 Stages : {1, 25, 36})
		{
			FMurimCultivationModel Empty = Triple(*this, Stages, Setting.Config);
			ExpectExact(*this, Empty.GetConfig().SoulEssenceHours, Setting.Config.SoulEssenceHours,
			            TEXT("The numbers are taken"));
			EmptyAll(*this, Empty);
			const auto MinutesToFull = [&Empty](EMurimCultivationPath Path, EMurimCultivationActivity Activity,
			                                    EMurimCultivationSurroundings Surroundings)
			{
				FMurimCultivationModel Model = Empty;
				int32 Minutes = 0;
				while (Minutes < 10000 && Model.GetReserve(Path) < Model.GetReserveCapacity(Path))
				{
					Pass(Model, Activity, 1.0 / 60.0, Body, Surroundings);
					++Minutes;
				}
				return Minutes;
			};
			const int32 Resting = MinutesToFull(Body, Rest, Ordinary);
			const int32 Waiting = MinutesToFull(Body, Lull, Ordinary);
			const int32 Good = MinutesToFull(Essence, Circulation, Favorable);
			const int32 Usual = MinutesToFull(Essence, Circulation, Ordinary);
			const int32 Barren = MinutesToFull(Essence, Circulation, Thin);
			const int32 Secluded = MinutesToFull(Soul, Seclusion, Ordinary);
			const FString Got = FString::Printf(TEXT("Stage %d: %d, %d, %d, %d, %d and %d minutes"), Stages, Resting,
			                                    Waiting, Good, Usual, Barren, Secluded);
			Expect(*this,
			       Resting == Setting.Minutes[0] && Waiting == Setting.Minutes[1] && Good == Setting.Minutes[2] &&
			           Usual == Setting.Minutes[3] && Barren == Setting.Minutes[4] && Secluded == Setting.Minutes[5],
			       Got);
			Expect(*this, Resting < Good && Waiting < Good && Good <= Usual && Usual <= Barren && Barren < Secluded,
			       Got + TEXT(", Blood Essence first and Soul Essence last"));

			// Within the same circulation the body is rested long before the Essence is back
			for (const EMurimCultivationSurroundings Surroundings : AllSurroundings)
			{
				Expect(*this, MinutesToFull(Body, Circulation, Surroundings) == Setting.Minutes[0],
				       Got + TEXT(", the body rests as fast in any place"));
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-42: C21, AC-007, rule 15. Soul Essence: nothing from combat or a night's sleep, 6.25% for six hours of
// seclusion, all of it after four days. Interrupted, saved and resumed, it keeps what was earned and earns nothing
// twice. The same for another cultivator.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationSeclusionT42Test,
                                 "MurimCore.Cultivation.T_CORE_42_SeclusionInterrupted", MurimCultivationArtTest::Flags)

bool FMurimCultivationSeclusionT42Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationArtTest;

	FMurimCultivationConfig Deep;
	Deep.SoulEssenceCapacity = 400.0;
	FMurimCultivationModel Hero = Triple(*this, 1);
	FMurimCultivationModel Rival = Triple(*this, 30, Deep);
	EmptyAll(*this, Hero);
	EmptyAll(*this, Rival);
	const FMurimCultivationState RivalBefore = Rival.GetState();
	for (FMurimCultivationModel* Each : {&Hero, &Rival})
	{
		FMurimCultivationModel& Model = *Each;
		const double Capacity = Model.GetReserveCapacity(Soul);
		ExpectExact(*this, Capacity, Each == &Hero ? 100.0 : 400.0, TEXT("What a full soul holds"));
		Pass(Model, Combat, 1000.0);
		Pass(Model, Lull, 8.0);
		Pass(Model, Rest, 8.0);
		Pass(Model, Circulation, 8.0, Body, Favorable);
		ExpectExact(*this, Model.GetReserve(Soul), 0.0, TEXT("No ordinary break restores the soul"));

		FMurimCultivationModel Undisturbed = Model;
		Pass(Undisturbed, Seclusion, 6.0);
		ExpectAmount(*this, Undisturbed.GetReserve(Soul), 0.0625 * Capacity, Capacity, TEXT("Six hours of seclusion"));

		// The same six hours in pieces, with a fight, a rest and a save between them
		Pass(Model, Seclusion, 2.5);
		const double Earned = Model.GetReserve(Soul);
		ExpectAmount(*this, Earned, Capacity * 2.5 / 96.0, Capacity, TEXT("What two and a half hours earn"));
		Pass(Model, Combat, 5.0);
		Pass(Model, Rest, 5.0);
		ExpectExact(*this, Model.GetReserve(Soul), Earned, TEXT("A disturbance takes and gives nothing"));
		const FMurimCultivationState Save = Model.GetState();
		Pass(Model, Seclusion, 1.0);
		Expect(*this, Model.RestoreState(Save), TEXT("Back to the save"));
		ExpectExact(*this, Model.GetReserve(Soul), Earned, TEXT("The hour after the save is gone"));
		Pass(Model, Seclusion, 3.5);
		ExpectAmount(*this, Model.GetReserve(Soul), 0.0625 * Capacity, Capacity, TEXT("Six hours in all"));

		Pass(Model, Seclusion, 89.0);
		Expect(*this, Model.GetReserve(Soul) < Capacity, TEXT("An hour short of four days"));
		Pass(Model, Seclusion, 1.0);
		ExpectExact(*this, Model.GetReserve(Soul), Capacity, TEXT("Four days in all"));
		if (Each == &Hero)
		{
			Expect(*this, SameState(Rival.GetState(), RivalBefore), TEXT("Another cultivator earns nothing by it"));
		}
	}
	return !HasAnyErrors();
}

#endif
