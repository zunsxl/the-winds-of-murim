#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Containers/UnrealString.h"
#include "Misc/AutomationTest.h"
#include "MurimCultivationModel.h"
#include <cmath>
#include <limits>

// Written from docs/specs/p2-2-cultivation-paths.md, docs/specs/p2-2-cultivation-methods.md and
// docs/cultivation-baseline.md, without sight of the model. Every cultivator here trains through Common Orthodox
// methods, under which the paths are what they were before there were methods.
namespace MurimCultivationReserveTest
{
constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                       EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

constexpr EMurimCultivationPath Body = EMurimCultivationPath::Body;
constexpr EMurimCultivationPath Essence = EMurimCultivationPath::Essence;
constexpr EMurimCultivationPath Soul = EMurimCultivationPath::Soul;
constexpr EMurimCultivationPath AllPaths[] = {Body, Essence, Soul};
constexpr EMurimCultivationActivity AllActivities[] = {EMurimCultivationActivity::Combat,
                                                       EMurimCultivationActivity::Lull,
                                                       EMurimCultivationActivity::Rest,
                                                       EMurimCultivationActivity::Circulation,
                                                       EMurimCultivationActivity::Seclusion,
                                                       EMurimCultivationActivity::Rehabilitation,
                                                       EMurimCultivationActivity::MethodSeclusion,
                                                       EMurimCultivationActivity::Reflection};
constexpr int32 Summit = 36;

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

/** Where the rules promise a number, nothing else will do. */
void ExpectExact(FAutomationTestBase& Test, double Got, double Want, const FString& What)
{
	if (!std::isfinite(Got) || Got != Want)
	{
		Test.AddError(FString::Printf(TEXT("%s: got %.17g, expected exactly %.17g"), *What, Got, Want));
	}
}

/** One part in a billion, for a value worked out by another route. */
void ExpectNear(FAutomationTestBase& Test, double Got, double Want, const FString& What)
{
	if (!std::isfinite(Got) || !(std::fabs(Got - Want) <= 1e-9 * std::fmax(1.0, std::fabs(Want))))
	{
		Test.AddError(FString::Printf(TEXT("%s: got %.17g, expected %.17g"), *What, Got, Want));
	}
}

FMurimCultivationPathState On(const FMurimCultivationModel& Model, EMurimCultivationPath Path)
{
	return Model.GetState().Paths[Idx(Path)];
}

bool Unchanged(const FMurimCultivationModel& Model, const FMurimCultivationState& Before)
{
	return Model.GetState() == Before;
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

/** All three paths at the same stage. */
FMurimCultivationModel Triple(FAutomationTestBase& Test, int32 Stages, const FMurimCultivationConfig& Config = {})
{
	FMurimCultivationModel Model = NewCultivator(Config);
	for (const EMurimCultivationPath Path : AllPaths)
	{
		Climb(Test, Model, Path, Stages);
	}
	return Model;
}

void Pass(FMurimCultivationModel& Model, EMurimCultivationActivity Activity, double Hours,
          EMurimCultivationPath Treated = EMurimCultivationPath::Body)
{
	FMurimCultivationPastime Pastime;
	Pastime.Activity = Activity;
	Pastime.TreatedPath = Treated;
	Pastime.Hours = Hours;
	Model.AdvanceTime(Pastime);
}

/** Fills every reserve that nothing hinders. */
void FillAll(FMurimCultivationModel& Model)
{
	Pass(Model, EMurimCultivationActivity::Circulation, 5000.0);
	Pass(Model, EMurimCultivationActivity::Seclusion, 5000.0);
}

void EmptyAll(FAutomationTestBase& Test, FMurimCultivationModel& Model)
{
	for (const EMurimCultivationPath Path : AllPaths)
	{
		if (Model.GetReserve(Path) > 0.0)
		{
			Expect(Test, Model.TrySpend(Path, Model.GetReserve(Path)), TEXT("The whole reserve can be spent"));
		}
		ExpectExact(Test, Model.GetReserve(Path), 0.0, TEXT("Nothing is left after spending it all"));
	}
}

void Fail(FAutomationTestBase& Test, FMurimCultivationModel& Model, EMurimCultivationPath Path,
          EMurimTrialOutcome Outcome)
{
	Prepare(Model, Path);
	Expect(Test, Model.ResolveBreakthrough(Path, Model.BeginBreakthrough(Path), Outcome), TEXT("The trial fails"));
	Expect(Test, Model.IsInjured(Path) == (Outcome == EMurimTrialOutcome::Overstrain),
	       TEXT("Only an overstrain injures"));
}

void ExpectFatigue(FAutomationTestBase& Test, const FMurimCultivationModel& Model, EMurimBodyFatigue Mark,
                   double Penalty, const FString& Where)
{
	Expect(Test, Model.GetFatigue() == Mark,
	       FString::Printf(TEXT("%s: fatigue %d, expected %d"), *Where, static_cast<int32>(Model.GetFatigue()),
	                       static_cast<int32>(Mark)));
	const FMurimBodyAttributes Trained = Model.GetTrainedBody();
	const FMurimBodyAttributes Effective = Model.GetEffectiveBody();
	ExpectNear(Test, Effective.Strength, Trained.Strength * Penalty, Where + TEXT(", strength"));
	ExpectNear(Test, Effective.Speed, Trained.Speed * Penalty, Where + TEXT(", speed"));
	ExpectNear(Test, Effective.Durability, Trained.Durability * Penalty, Where + TEXT(", durability"));
}

/** Growth over whole realms by plain multiplication, and over quarters by two square roots. No power function. */
double Curve(double Start, double Growth, int32 Quarters)
{
	double Value = Start;
	for (int32 Realm = 0; Realm < Quarters / 4; ++Realm)
	{
		Value *= Growth;
	}
	const double QuarterGrowth = std::sqrt(std::sqrt(Growth));
	for (int32 Quarter = 0; Quarter < Quarters % 4; ++Quarter)
	{
		Value *= QuarterGrowth;
	}
	return Value;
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
	Config.StrengthGrowthPerRealm = 1.2;
	Config.SpeedGrowthPerRealm = 1.05;
	Config.DurabilityGrowthPerRealm = 1.3;
	Config.SoulStrengthGrowthPerRealm = 1.4;
	Config.BloodEssenceLullHours = 2.0;
	Config.BloodEssenceRestHours = 0.5;
	Config.EssenceHours = 10.0;
	Config.EssenceFavorableHours = 6.0;
	Config.EssenceThinHours = 18.0;
	Config.SoulEssenceHours = 40.0;
	Config.RehabilitationHours = 20.0;
	Config.InjuredBloodEssenceShare = 0.25;
	return Config;
}

/** The usual numbers, a Blood Essence that doubles every realm, and OddConfig. */
FMurimCultivationConfig ConfigOf(int32 Set)
{
	FMurimCultivationConfig Config = Set == 2 ? OddConfig() : FMurimCultivationConfig{};
	Config.BloodEssenceGrowthPerRealm = Set == 0 ? 1.0 : 2.0;
	return Config;
}
} // namespace MurimCultivationReserveTest

// T-CORE-36: Rules 9 and 10, C06, AC-004. An overstrain bars one path until 48 hours of its own treatment.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationOverstrainT36Test,
                                 "MurimCore.Cultivation.T_CORE_36_OverstrainAndTreatment",
                                 MurimCultivationReserveTest::Flags)

bool FMurimCultivationOverstrainT36Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationReserveTest;

	for (const EMurimCultivationPath Path : AllPaths)
	{
		for (const int32 Peak : {0, 8, 12, 32})
		{
			FMurimCultivationModel Model = Triple(*this, Peak);
			const FMurimCultivationState Before = Model.GetState();
			Fail(*this, Model, Path, EMurimTrialOutcome::Overstrain);
			ExpectExact(*this, Model.GetInjuryHoursLeft(Path), 48.0, TEXT("A new injury"));
			Expect(*this, On(Model, Path).StagesEntered == Peak && On(Model, Path).Effort == 10000,
			       TEXT("Rank and sessions stay"));
			Expect(*this, On(Model, Path).DemonstratedDepth == EMurimDaoDepth::Unity, TEXT("Insight stays"));

			// Trained in full, only the injury stands in the way
			Expect(*this, Model.GetRemainingSessions(Path) == 0 && Model.Train(Path, 10) == 0,
			       TEXT("The next attempt needs no new sessions"));
			const FMurimBreakthroughPreview Preview = Model.PreviewBreakthrough(Path);
			Expect(*this, Preview.bInjured && Preview.MissingSessions == 0 && !Preview.CanBegin(),
			       TEXT("The preview names the injury"));
			const FMurimCultivationState Injured = Model.GetState();
			Expect(*this, Model.BeginBreakthrough(Path) == 0, TEXT("No trial on an injured path"));
			Expect(*this, Unchanged(Model, Injured), TEXT("The refusal costs nothing"));

			for (const EMurimCultivationPath Other : AllPaths)
			{
				if (Other != Path)
				{
					Expect(*this, On(Model, Other) == Before.Paths[Idx(Other)] && !Model.IsInjured(Other),
					       TEXT("The other paths are untouched"));
					Climb(*this, Model, Other, Peak + 1); // and free
					// Treating a sound path heals nobody
					Pass(Model, EMurimCultivationActivity::Rehabilitation, 200.0, Other);
				}
			}
			for (const EMurimCultivationActivity Activity : AllActivities)
			{
				if (Activity != EMurimCultivationActivity::Rehabilitation)
				{
					Pass(Model, Activity, 200.0, Path);
				}
			}
			ExpectExact(*this, Model.GetInjuryHoursLeft(Path), 48.0, TEXT("Only its own treatment heals"));

			Pass(Model, EMurimCultivationActivity::Rehabilitation, 47.75, Path);
			ExpectExact(*this, Model.GetInjuryHoursLeft(Path), 0.25, TEXT("A quarter of an hour left"));
			Expect(*this, Model.IsInjured(Path) && Model.BeginBreakthrough(Path) == 0, TEXT("Nearly healed is hurt"));
			Pass(Model, EMurimCultivationActivity::Rehabilitation, 0.25, Path);
			ExpectExact(*this, Model.GetInjuryHoursLeft(Path), 0.0, TEXT("Healed after 48 hours"));
			Expect(*this, !Model.IsInjured(Path), TEXT("No longer injured"));
			Expect(*this, On(Model, Path).Effort == 10000, TEXT("Treatment costs time alone"));
			Climb(*this, Model, Path, Peak + 1);
		}
	}
	return !HasAnyErrors();
}

// T-CORE-36: Rule 10, C06. Treatment can be broken off and resumed, one path at a time, and never adds up twice.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationInterruptedT36Test,
                                 "MurimCore.Cultivation.T_CORE_36_InterruptedTreatment",
                                 MurimCultivationReserveTest::Flags)

bool FMurimCultivationInterruptedT36Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationReserveTest;

	for (const EMurimCultivationPath Path : AllPaths)
	{
		FMurimCultivationModel Model = Triple(*this, 4);
		for (const EMurimCultivationPath Each : AllPaths)
		{
			Fail(*this, Model, Each, EMurimTrialOutcome::Overstrain);
		}
		Pass(Model, EMurimCultivationActivity::Rehabilitation, 10.0, Path);
		ExpectExact(*this, Model.GetInjuryHoursLeft(Path), 38.0, TEXT("Ten hours of treatment"));
		Pass(Model, EMurimCultivationActivity::Combat, 30.0, Path);
		Pass(Model, EMurimCultivationActivity::Rest, 30.0, Path);
		ExpectExact(*this, Model.GetInjuryHoursLeft(Path), 38.0, TEXT("A break loses and gains nothing"));

		FMurimCultivationModel Loaded;
		Expect(*this, Loaded.RestoreState(Model.GetState()), TEXT("A half treated injury can be saved"));
		Pass(Loaded, EMurimCultivationActivity::Rehabilitation, 37.5, Path);
		ExpectExact(*this, Loaded.GetInjuryHoursLeft(Path), 0.5, TEXT("Treatment resumes after loading"));
		Pass(Loaded, EMurimCultivationActivity::Rehabilitation, 0.5, Path);
		for (const EMurimCultivationPath Each : AllPaths)
		{
			ExpectExact(*this, Loaded.GetInjuryHoursLeft(Each), Each == Path ? 0.0 : 48.0,
			            TEXT("One path is treated at a time"));
		}

		// A second overstrain is a new injury of the same length
		Fail(*this, Loaded, Path, EMurimTrialOutcome::Overstrain);
		ExpectExact(*this, Loaded.GetInjuryHoursLeft(Path), 48.0, TEXT("Injuries do not add up"));
	}
	return !HasAnyErrors();
}

// T-CORE-36: Rule 17, EC-4. A fractured foundation holds half, loses the rest at once and is not refilled by healing.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationFractureT36Test,
                                 "MurimCore.Cultivation.T_CORE_36_FracturedFoundation",
                                 MurimCultivationReserveTest::Flags)

bool FMurimCultivationFractureT36Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationReserveTest;

	FMurimCultivationModel Whole = Triple(*this, 8);
	FillAll(Whole);
	const FMurimCultivationState Before = Whole.GetState();

	// An ordinary failure leaves the body sound
	FMurimCultivationModel Failed = Whole;
	Fail(*this, Failed, Body, EMurimTrialOutcome::Failure);
	ExpectExact(*this, Failed.GetReserveCapacity(Body), 100.0, TEXT("A failure alone breaks nothing"));
	ExpectExact(*this, Failed.GetReserve(Body), 100.0, TEXT("A failure alone spills nothing"));

	FMurimCultivationModel Model = Whole;
	Fail(*this, Model, Body, EMurimTrialOutcome::Overstrain);
	ExpectExact(*this, Model.GetReserveCapacity(Body), 50.0, TEXT("A fractured foundation holds half"));
	ExpectExact(*this, Model.GetReserve(Body), 50.0, TEXT("The rest is lost at once"));
	for (const EMurimCultivationPath Other : {Essence, Soul})
	{
		ExpectExact(*this, Model.GetReserveCapacity(Other), Whole.GetReserveCapacity(Other), TEXT("Others hold all"));
		Expect(*this, On(Model, Other) == Before.Paths[Idx(Other)], TEXT("Others keep all"));
	}
	Pass(Model, EMurimCultivationActivity::Rest, 1000.0);
	ExpectExact(*this, Model.GetReserve(Body), 50.0, TEXT("Rest fills no further than the injury allows"));
	Expect(*this, !Model.TrySpend(Body, 50.5) && Model.GetReserve(Body) == 50.0, TEXT("More than it holds"));

	Pass(Model, EMurimCultivationActivity::Rehabilitation, 48.0, Body);
	ExpectExact(*this, Model.GetReserveCapacity(Body), 100.0, TEXT("Healing gives back the capacity"));
	ExpectExact(*this, Model.GetReserve(Body), 50.0, TEXT("Healing refills nothing"));
	Pass(Model, EMurimCultivationActivity::Rest, 0.125);
	ExpectNear(*this, Model.GetReserve(Body), 100.0, TEXT("Rest fills the healed body again"));

	// Below the lowered limit nothing is lost, and the limit counts once however often it is asked for
	FMurimCultivationModel Low = Whole;
	Expect(*this, Low.TrySpend(Body, 70.0), TEXT("Seventy of a hundred"));
	Fail(*this, Low, Body, EMurimTrialOutcome::Overstrain);
	ExpectExact(*this, Low.GetReserve(Body), 30.0, TEXT("Thirty fit into fifty"));

	// The treatment ends in the middle of one long stretch. The healed body rests for what is left of it.
	FMurimCultivationModel Long = Whole;
	Fail(*this, Long, Body, EMurimTrialOutcome::Overstrain);
	EmptyAll(*this, Long);
	Pass(Long, EMurimCultivationActivity::Rehabilitation, 48.1, Body);
	Expect(*this, !Long.IsInjured(Body), TEXT("Healed within the stretch"));
	ExpectNear(*this, Long.GetReserve(Body), 90.0, TEXT("Half from the injured hours and 40 from six minutes after"));

	FMurimCultivationModel Odd = Triple(*this, 8, OddConfig()); // Peak 2 holds 80 x 2^(7/4)
	FillAll(Odd);
	Fail(*this, Odd, Body, EMurimTrialOutcome::Overstrain);
	ExpectNear(*this, Odd.GetReserveCapacity(Body), 0.25 * Curve(80.0, 2.0, 7), TEXT("The share is a setting"));
	ExpectNear(*this, Odd.GetReserve(Body), 0.25 * Curve(80.0, 2.0, 7), TEXT("So is what is lost"));
	ExpectExact(*this, Odd.GetInjuryHoursLeft(Body), 20.0, TEXT("So is the treatment"));
	return !HasAnyErrors();
}

// T-CORE-36: Rules 15 and 17. A fractured body fills its smaller reserve in the time a sound one needs for all of it.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationFracturePaceT36Test,
                                 "MurimCore.Cultivation.T_CORE_36_FracturedBodyFillsInTheSameTime",
                                 MurimCultivationReserveTest::Flags)

bool FMurimCultivationFracturePaceT36Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationReserveTest;

	for (int32 Set = 0; Set < 3; ++Set)
	{
		const FMurimCultivationConfig Config = ConfigOf(Set);
		for (const int32 Peak : {4, 8, 20})
		{
			FMurimCultivationModel Hurt = Triple(*this, Peak, Config);
			FillAll(Hurt);
			Fail(*this, Hurt, Body, EMurimTrialOutcome::Overstrain);
			const double Whole = Curve(Config.BloodEssenceCapacity, Config.BloodEssenceGrowthPerRealm, Peak - 1);
			const double Lowered = Whole * (Set == 2 ? 0.25 : 0.5);
			ExpectNear(*this, Hurt.GetReserveCapacity(Body), Lowered, TEXT("The lowered capacity"));
			ExpectExact(*this, Hurt.GetReserve(Body), Hurt.GetReserveCapacity(Body), TEXT("Full to the lowered limit"));
			EmptyAll(*this, Hurt);
			for (const EMurimCultivationActivity Activity : AllActivities)
			{
				if (Activity == EMurimCultivationActivity::Combat)
				{
					continue;
				}
				const double ToFull =
				    Activity == EMurimCultivationActivity::Lull ? (Set == 2 ? 2.0 : 1.0) : (Set == 2 ? 0.5 : 0.25);
				const FString Where =
				    FString::Printf(TEXT("Numbers %d, stage %d, activity %d"), Set, Peak, static_cast<int32>(Activity));
				FMurimCultivationModel Model = Hurt;
				Pass(Model, Activity, 0.25 * ToFull);
				ExpectNear(*this, Model.GetReserve(Body), 0.25 * Lowered, Where + TEXT(", a quarter of the time"));
				Pass(Model, Activity, 0.5 * ToFull);
				ExpectNear(*this, Model.GetReserve(Body), 0.75 * Lowered, Where + TEXT(", three quarters"));
				Expect(*this, Model.GetReserve(Body) < Model.GetReserveCapacity(Body), Where + TEXT(", not yet full"));
				Pass(Model, Activity, 0.25 * ToFull);
				ExpectNear(*this, Model.GetReserve(Body), Lowered, Where + TEXT(", full on time"));
				Pass(Model, Activity, ToFull);
				ExpectExact(*this, Model.GetReserve(Body), Model.GetReserveCapacity(Body), Where + TEXT(", no fuller"));
			}

			// Healed half way through a quarter's rest: a part at the lowered pace, a part at the full one
			FMurimCultivationModel Model = Hurt;
			const double Quarter = 0.25 * Config.BloodEssenceRestHours;
			Pass(Model, EMurimCultivationActivity::Rehabilitation, Config.RehabilitationHours - Quarter, Body);
			EmptyAll(*this, Model);
			Pass(Model, EMurimCultivationActivity::Rehabilitation, 2.0 * Quarter, Body);
			Expect(*this, !Model.IsInjured(Body), TEXT("Healed on the way"));
			ExpectNear(*this, Model.GetReserve(Body), 0.25 * Lowered + 0.25 * Whole, TEXT("Two paces in one stretch"));
		}
	}
	return !HasAnyErrors();
}

// T-CORE-36: Rule 17. An injured Essence path does not circulate. An injured Soul only waits for its next trial.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationInjuryEffectsT36Test,
                                 "MurimCore.Cultivation.T_CORE_36_EssenceAndSoulInjuries",
                                 MurimCultivationReserveTest::Flags)

bool FMurimCultivationInjuryEffectsT36Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationReserveTest;

	const FMurimCultivationModel Whole = Triple(*this, 4);
	FMurimCultivationModel Empty = Whole;
	EmptyAll(*this, Empty);

	FMurimCultivationModel Blocked = Empty;
	Fail(*this, Blocked, Essence, EMurimTrialOutcome::Overstrain);
	ExpectExact(*this, Blocked.GetReserveCapacity(Essence), Whole.GetReserveCapacity(Essence),
	            TEXT("A blocked channel holds as much"));
	Pass(Blocked, EMurimCultivationActivity::Circulation, 500.0);
	ExpectExact(*this, Blocked.GetReserve(Essence), 0.0, TEXT("A blocked channel does not circulate"));
	ExpectExact(*this, Blocked.GetReserve(Body), 100.0, TEXT("The body rests all the same"));
	Pass(Blocked, EMurimCultivationActivity::Seclusion, 96.0);
	ExpectNear(*this, Blocked.GetReserve(Soul), 100.0, TEXT("The soul recovers all the same"));
	Pass(Blocked, EMurimCultivationActivity::Rehabilitation, 48.0, Essence);
	ExpectExact(*this, Blocked.GetReserve(Essence), 0.0, TEXT("Treatment restores no Essence"));
	Pass(Blocked, EMurimCultivationActivity::Circulation, 4.0);
	ExpectNear(*this, Blocked.GetReserve(Essence), 0.5 * Whole.GetReserveCapacity(Essence),
	           TEXT("A healed channel circulates"));

	FMurimCultivationModel Kept = Whole;
	Fail(*this, Kept, Essence, EMurimTrialOutcome::Overstrain);
	ExpectExact(*this, Kept.GetReserve(Essence), Whole.GetReserve(Essence), TEXT("No Essence is lost"));

	FMurimCultivationModel Dazed = Empty;
	Fail(*this, Dazed, Soul, EMurimTrialOutcome::Overstrain);
	ExpectExact(*this, Dazed.GetReserveCapacity(Soul), 100.0, TEXT("An injured soul holds as much"));
	ExpectExact(*this, Dazed.GetSoulStrength(), Whole.GetSoulStrength(), TEXT("An injured soul is as strong"));
	Pass(Dazed, EMurimCultivationActivity::Seclusion, 24.0);
	ExpectNear(*this, Dazed.GetReserve(Soul), 25.0, TEXT("An injured soul recovers as fast"));

	FMurimCultivationModel Fractured = Empty;
	Fail(*this, Fractured, Body, EMurimTrialOutcome::Overstrain);
	Pass(Fractured, EMurimCultivationActivity::Circulation, 4.0);
	ExpectNear(*this, Fractured.GetReserve(Essence), 0.5 * Whole.GetReserveCapacity(Essence),
	           TEXT("A fractured body does not hinder circulation"));
	return !HasAnyErrors();
}

// T-CORE-37: C12, AC-005, rule 12. All 36 capacities, with two sets of numbers, against repeated multiplication.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationCapacityT37Test, "MurimCore.Cultivation.T_CORE_37_EveryCapacity",
                                 MurimCultivationReserveTest::Flags)

bool FMurimCultivationCapacityT37Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationReserveTest;

	FMurimCultivationModel Usual = NewCultivator();
	FMurimCultivationModel Odd = NewCultivator(OddConfig());
	for (const EMurimCultivationPath Path : AllPaths)
	{
		ExpectExact(*this, Usual.GetReserveCapacity(Path), 0.0, TEXT("Untrained holds nothing"));
		ExpectExact(*this, Usual.GetReserve(Path), 0.0, TEXT("Untrained has nothing"));
	}
	for (int32 Index = 0; Index < Summit; ++Index)
	{
		const FString Where = FString::Printf(TEXT("Stage index %d"), Index);
		for (const EMurimCultivationPath Path : AllPaths)
		{
			Climb(*this, Usual, Path, Index + 1);
			Climb(*this, Odd, Path, Index + 1);
		}
		ExpectExact(*this, Usual.GetReserveCapacity(Body), 100.0, Where + TEXT(", Blood Essence"));
		ExpectExact(*this, Usual.GetReserveCapacity(Soul), 100.0, Where + TEXT(", Soul Essence"));
		ExpectNear(*this, Usual.GetReserveCapacity(Essence), Curve(100.0, 2.0, Index), Where + TEXT(", Essence"));
		if (Index % 4 == 0)
		{
			ExpectExact(*this, Usual.GetReserveCapacity(Essence), 100.0 * static_cast<double>(1 << (Index / 4)),
			            Where + TEXT(", Essence at Early"));
		}
		ExpectNear(*this, Odd.GetReserveCapacity(Body), Curve(80.0, 2.0, Index), Where + TEXT(", other Blood Essence"));
		ExpectNear(*this, Odd.GetReserveCapacity(Essence), Curve(120.0, 1.5, Index), Where + TEXT(", other Essence"));
		ExpectNear(*this, Odd.GetReserveCapacity(Soul), Curve(60.0, 3.0, Index), Where + TEXT(", other Soul Essence"));
	}
	return !HasAnyErrors();
}

// T-CORE-37: Rule 13. The first realm fills the reserve. Every later step only makes room.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationNoRefillT37Test,
                                 "MurimCore.Cultivation.T_CORE_37_AdvanceRefillsNothing",
                                 MurimCultivationReserveTest::Flags)

bool FMurimCultivationNoRefillT37Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationReserveTest;

	const FMurimCultivationConfig Odd = OddConfig();
	const double Starts[2][3] = {{100.0, 100.0, 100.0},
	                             {Odd.BloodEssenceCapacity, Odd.EssenceCapacity, Odd.SoulEssenceCapacity}};
	for (int32 Set = 0; Set < 2; ++Set)
	{
		for (const EMurimCultivationPath Path : AllPaths)
		{
			FMurimCultivationModel Model = NewCultivator(Set == 0 ? FMurimCultivationConfig{} : Odd);
			Climb(*this, Model, Path, 1);
			ExpectExact(*this, Model.GetReserve(Path), Starts[Set][Idx(Path)], TEXT("Early 1 starts full"));
			ExpectExact(*this, Model.GetReserveCapacity(Path), Starts[Set][Idx(Path)], TEXT("Early 1 capacity"));
			Expect(*this, Model.TrySpend(Path, 17.0), TEXT("A small cost"));
			const double Left = Model.GetReserve(Path);
			for (int32 Stages = 2; Stages <= Summit; ++Stages)
			{
				Climb(*this, Model, Path, Stages);
				ExpectExact(*this, Model.GetReserve(Path), Left,
				            FString::Printf(TEXT("Path %d keeps its amount on entering stage %d"), Idx(Path), Stages));
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-37: C12, C18, AC-005, rule 14. The guide's costs, spent whole or not at all, each from its own reserve.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationSpendT37Test, "MurimCore.Cultivation.T_CORE_37_SpendingAllOrNothing",
                                 MurimCultivationReserveTest::Flags)

bool FMurimCultivationSpendT37Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationReserveTest;

	// 25 fits 4, 8 and 16 times
	for (int32 Realm = 1; Realm <= 3; ++Realm)
	{
		FMurimCultivationModel Model = NewCultivator();
		Climb(*this, Model, Essence, (Realm - 1) * 4 + 1);
		FillAll(Model);
		int32 Casts = 0;
		while (Casts < 100 && Model.TrySpend(Essence, 25.0))
		{
			++Casts;
		}
		Expect(*this, Casts == (2 << Realm), FString::Printf(TEXT("%d jets at Early %d"), Casts, Realm));
		ExpectExact(*this, Model.GetReserve(Essence), 0.0, TEXT("The jets empty the reserve"));
	}

	// 300 at Late 2 and Peak 2
	FMurimCultivationModel Surge = NewCultivator();
	Climb(*this, Surge, Essence, 7);
	FillAll(Surge);
	const double AtLate = Surge.GetReserve(Essence);
	Expect(*this, !Surge.TrySpend(Essence, 300.0), TEXT("300 does not fit at Late 2"));
	ExpectExact(*this, Surge.GetReserve(Essence), AtLate, TEXT("A refused surge spends nothing"));
	Climb(*this, Surge, Essence, 8);
	Expect(*this, !Surge.TrySpend(Essence, 300.0), TEXT("Room for 300 is not 300"));
	FillAll(Surge);
	const double AtPeak = Surge.GetReserve(Essence);
	ExpectExact(*this, AtPeak, Surge.GetReserveCapacity(Essence), TEXT("Full is full"));
	Expect(*this, Surge.TrySpend(Essence, 300.0), TEXT("300 fits a full Peak 2"));
	ExpectExact(*this, Surge.GetReserve(Essence), AtPeak - 300.0, TEXT("Exactly 300 is deducted"));

	// 6,400 at Peak 6 and Early 7
	FMurimCultivationModel Fireball = NewCultivator();
	Climb(*this, Fireball, Essence, 24);
	FillAll(Fireball);
	Expect(*this, !Fireball.TrySpend(Essence, 6400.0), TEXT("6,400 does not fit at Peak 6"));
	Climb(*this, Fireball, Essence, 25);
	FillAll(Fireball);
	FMurimCultivationModel Short = Fireball;
	Expect(*this, Short.TrySpend(Essence, 1.0), TEXT("One off the top"));
	Expect(*this, !Short.TrySpend(Essence, 6400.0), TEXT("6,399 refuses 6,400"));
	ExpectExact(*this, Short.GetReserve(Essence), 6399.0, TEXT("6,399 stay"));
	Expect(*this, Short.TrySpend(Essence, 1600.0), TEXT("The cheaper tier still works"));
	Expect(*this, Fireball.TrySpend(Essence, 6400.0), TEXT("A full Early 7 pays 6,400"));
	ExpectExact(*this, Fireball.GetReserve(Essence), 0.0, TEXT("Exactly once"));
	Expect(*this, !Fireball.TrySpend(Essence, 6400.0), TEXT("Never twice"));

	// Each path pays for itself, and nonsense is refused
	for (const EMurimCultivationPath Path : AllPaths)
	{
		FMurimCultivationModel Model = Triple(*this, 1);
		const FMurimCultivationState Before = Model.GetState();
		for (const double Bad :
		     {0.0, -0.0, -1.0, std::numeric_limits<double>::quiet_NaN(), std::numeric_limits<double>::infinity(),
		      -std::numeric_limits<double>::infinity(), 100.0001, std::numeric_limits<double>::max()})
		{
			Expect(*this, !Model.TrySpend(Path, Bad), FString::Printf(TEXT("%g cannot be spent"), Bad));
		}
		Expect(*this, Unchanged(Model, Before), TEXT("Refused spending changes nothing"));
		Expect(*this, Model.TrySpend(Path, 100.0), TEXT("The whole reserve"));
		Expect(*this, !Model.TrySpend(Path, 1.0), TEXT("No other reserve steps in"));
		for (const EMurimCultivationPath Each : AllPaths)
		{
			ExpectExact(*this, Model.GetReserve(Each), Each == Path ? 0.0 : 100.0, TEXT("Only its own reserve pays"));
		}
		FMurimCultivationModel Untrained;
		Expect(*this, !Untrained.TrySpend(Path, 1.0), TEXT("An untrained path has nothing to spend"));
	}
	return !HasAnyErrors();
}

// T-CORE-37: Rules 14 and 16. Asking whether a cost can be paid gives the answer that paying it would, for every sort
// of amount, and changes nothing. A caller who compares the reserve with the price would be wrong by a rounding crumb.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationCanSpendT37Test, "MurimCore.Cultivation.T_CORE_37_CanSpendAgrees",
                                 MurimCultivationReserveTest::Flags)

bool FMurimCultivationCanSpendT37Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationReserveTest;

	constexpr double NaN = std::numeric_limits<double>::quiet_NaN();
	constexpr double Infinity = std::numeric_limits<double>::infinity();
	const auto Asks =
	    [this](const FMurimCultivationModel& Model, EMurimCultivationPath Path, double Amount, const FString& Where)
	{
		const FString What = Where + FString::Printf(TEXT(", path %d asked for %.17g"), Idx(Path), Amount);
		const FMurimCultivationState Before = Model.GetState();
		const bool bCan = Model.CanSpend(Path, Amount);
		Expect(*this, Model.CanSpend(Path, Amount) == bCan, What + TEXT(": the same answer twice"));
		Expect(*this, Unchanged(Model, Before), What + TEXT(": asking changes nothing"));
		FMurimCultivationModel Payer = Model;
		Expect(*this, Payer.TrySpend(Path, Amount) == bCan, What + TEXT(": paying agrees"));
		return bCan;
	};

	for (const EMurimCultivationPath Path : AllPaths)
	{
		for (const int32 Stages : {0, 1, 8, 25})
		{
			for (const bool bFractured : {false, true})
			{
				if (bFractured && (Path != Body || Stages != 8))
				{
					continue; // Only a body at a threshold can be fractured
				}
				FMurimCultivationModel Full = Triple(*this, Stages);
				FillAll(Full);
				const double Sound = Full.GetReserveCapacity(Path);
				if (bFractured)
				{
					Fail(*this, Full, Body, EMurimTrialOutcome::Overstrain);
				}
				for (const double Share : {1.0, 0.4, 1e-6, 0.5e-9, 0.0})
				{
					FMurimCultivationState State = Full.GetState();
					State.Paths[Idx(Path)].Reserve = Share * Full.GetReserveCapacity(Path);
					FMurimCultivationModel Model;
					Expect(*this, Model.RestoreState(State), TEXT("Any amount up to the capacity can be left"));
					const double Holds = Model.GetReserve(Path);
					const FString Where = FString::Printf(TEXT("Stage %d, fractured %d, holding %.17g"), Stages,
					                                      bFractured ? 1 : 0, Holds);
					for (const double Bad : {0.0, -0.0, -1.0, -Holds, NaN, Infinity, -Infinity,
					                         std::numeric_limits<double>::max(), Holds + 1.0})
					{
						Expect(*this, !Asks(Model, Path, Bad, Where), Where + TEXT(": no such cost can be paid"));
					}
					// Up to a billionth of the sound reserve counts as equal, further off does not
					for (const double Off : {-1e-6, -5e-9, -0.7e-9, 0.0, 0.7e-9, 5e-9, 1e-6})
					{
						const bool bCan = Asks(Model, Path, Holds + Sound * Off, Where);
						if (Share >= 0.4)
						{
							Expect(*this, bCan == (Sound > 0.0 && Off < 1e-9),
							       Where + FString::Printf(TEXT(": off by %g"), Off));
						}
					}
					for (const double Small : {1.0, 1e-3, 1e-12, 1e-300, std::numeric_limits<double>::denorm_min()})
					{
						const bool bCan = Asks(Model, Path, Small, Where);
						Expect(*this, Share > 0.0 && Sound > 0.0 ? true : !bCan,
						       Where + TEXT(": nothing pays nothing"));
					}
				}
			}
		}

		// The other two reserves never answer for this one
		FMurimCultivationModel Spent = Triple(*this, 1);
		Expect(*this, Asks(Spent, Path, 100.0, TEXT("Full")), TEXT("A full reserve"));
		Expect(*this, Spent.TrySpend(Path, 100.0), TEXT("The whole reserve"));
		for (const EMurimCultivationPath Each : AllPaths)
		{
			Expect(*this, Asks(Spent, Each, 1.0, TEXT("One of them empty")) == (Each != Path),
			       TEXT("Each reserve answers for itself"));
		}
	}

	// Two hours of circulation at Early 1 pay for one jet of 25, however many ticks they come in
	for (const int32 Parts : {1, 7, 3600})
	{
		FMurimCultivationModel Jet = Triple(*this, 1);
		EmptyAll(*this, Jet);
		const FString Where = FString::Printf(TEXT("Two hours in %d parts"), Parts);
		for (int32 Part = 0; Part < Parts; ++Part)
		{
			Pass(Jet, EMurimCultivationActivity::Circulation, 2.0 / Parts);
		}
		Expect(*this, Asks(Jet, Essence, 25.0, Where), Where + TEXT(": the jet can be paid"));
		Expect(*this, !Asks(Jet, Essence, 25.0001, Where), Where + TEXT(": and nothing dearer"));
		Expect(*this, Jet.TrySpend(Essence, 25.0), Where + TEXT(": and is"));
		Expect(*this, !Asks(Jet, Essence, 25.0, Where) && !Asks(Jet, Essence, 1e-12, Where), Where + TEXT(": once"));
	}

	// The ticks above may or may not round down on a given machine. These reserves surely lie below the price.
	for (const double Holds : {std::nextafter(25.0, 0.0), 25.0 - 1e-12, 25.0 - 5e-8})
	{
		FMurimCultivationState State = Triple(*this, 1).GetState();
		State.Paths[Idx(Essence)].Reserve = Holds;
		FMurimCultivationModel Short;
		Expect(*this, Short.RestoreState(State) && Short.GetReserve(Essence) < 25.0, TEXT("A crumb below the price"));
		Expect(*this, Asks(Short, Essence, 25.0, TEXT("A crumb short")), TEXT("A crumb short is not short"));
	}
	return !HasAnyErrors();
}

// T-CORE-37: Rule 15, C21, AC-007. The whole table of activities, with two sets of numbers, from empty and part full.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationRecoveryT37Test, "MurimCore.Cultivation.T_CORE_37_RecoveryTable",
                                 MurimCultivationReserveTest::Flags)

bool FMurimCultivationRecoveryT37Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationReserveTest;

	struct FTable
	{
		FMurimCultivationConfig Config;
		double HoursToFull[8][3]; // By activity and path. 0 where nothing comes back
	};
	const FTable Tables[] = {{FMurimCultivationConfig{},
	                          {{0.0, 0.0, 0.0},
	                           {1.0, 0.0, 0.0},
	                           {0.25, 0.0, 0.0},
	                           {0.25, 8.0, 0.0},
	                           {0.25, 0.0, 96.0},
	                           {0.25, 0.0, 0.0},
	                           {0.25, 0.0, 0.0},
	                           {0.25, 0.0, 0.0}}},
	                         {OddConfig(),
	                          {{0.0, 0.0, 0.0},
	                           {2.0, 0.0, 0.0},
	                           {0.5, 0.0, 0.0},
	                           {0.5, 10.0, 0.0},
	                           {0.5, 0.0, 40.0},
	                           {0.5, 0.0, 0.0},
	                           {0.5, 0.0, 0.0},
	                           {0.5, 0.0, 0.0}}}};
	for (const FTable& Table : Tables)
	{
		for (const int32 Stages : {1, 14, 36})
		{
			const FMurimCultivationModel Full = Triple(*this, Stages, Table.Config);
			for (const EMurimCultivationActivity Activity : AllActivities)
			{
				for (const double Hours : {0.01, 0.1, 0.25, 0.7, 6.0, 9.0, 24.0, 1000.0})
				{
					for (const double Share : {0.0, 0.3})
					{
						FMurimCultivationModel Model = Full;
						FillAll(Model);
						for (const EMurimCultivationPath Path : AllPaths)
						{
							Model.TrySpend(Path, Model.GetReserve(Path) * (1.0 - Share));
						}
						const FMurimCultivationState Before = Model.GetState();
						Pass(Model, Activity, Hours);
						FMurimCultivationState Rest = Model.GetState();
						for (const EMurimCultivationPath Path : AllPaths)
						{
							const FString Where =
							    FString::Printf(TEXT("Path %d at stage %d, activity %d for %g h"), Idx(Path), Stages,
							                    static_cast<int32>(Activity), Hours);
							const double ToFull = Table.HoursToFull[static_cast<int32>(Activity)][Idx(Path)];
							const double Capacity = Model.GetReserveCapacity(Path);
							const double Start = Before.Paths[Idx(Path)].Reserve;
							if (ToFull <= 0.0)
							{
								ExpectExact(*this, Model.GetReserve(Path), Start, Where);
							}
							else if (Hours > ToFull)
							{
								ExpectExact(*this, Model.GetReserve(Path), Capacity, Where);
							}
							else
							{
								ExpectNear(*this, Model.GetReserve(Path),
								           std::fmin(Capacity, Start + Capacity * Hours / ToFull), Where);
							}
							FMurimCultivationPathState Other = On(Model, Path);
							Other.Reserve = Start;
							Expect(*this, Other == Before.Paths[Idx(Path)], Where + TEXT(", time only moves reserves"));
							Rest.Paths[Idx(Path)].Reserve = Start;
						}
						Expect(*this, Rest == Before, TEXT("Time moves nothing beside the paths"));
					}
				}
			}
		}
	}

	// The guide's own example for the soul
	FMurimCultivationModel Model = Triple(*this, 1);
	EmptyAll(*this, Model);
	Pass(Model, EMurimCultivationActivity::Seclusion, 6.0);
	ExpectNear(*this, Model.GetReserve(Soul), 6.25, TEXT("Six hours of seclusion"));

	// Hours that are no hours, and people without training
	const FMurimCultivationState Before = Model.GetState();
	FMurimCultivationModel Untrained;
	const FMurimCultivationState Nobody = Untrained.GetState();
	for (const EMurimCultivationActivity Activity : AllActivities)
	{
		for (const double Bad :
		     {0.0, -1.0, std::numeric_limits<double>::quiet_NaN(), -std::numeric_limits<double>::infinity()})
		{
			Pass(Model, Activity, Bad);
		}
		Pass(Untrained, Activity, 1000.0);
	}
	Expect(*this, Unchanged(Model, Before), TEXT("Hours not above zero change nothing"));
	Expect(*this, Unchanged(Untrained, Nobody), TEXT("An untrained cultivator has nothing to recover"));
	return !HasAnyErrors();
}

// T-CORE-37: Time without end fills and heals all that its activity reaches and nothing else.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationEndlessT37Test, "MurimCore.Cultivation.T_CORE_37_EndlessHours",
                                 MurimCultivationReserveTest::Flags)

bool FMurimCultivationEndlessT37Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationReserveTest;

	constexpr double Endless = std::numeric_limits<double>::infinity();
	for (int32 Hurt = 0; Hurt < 4; ++Hurt) // Body, Essence, Soul or nobody
	{
		for (const bool bFull : {false, true})
		{
			FMurimCultivationModel Start = Triple(*this, 8);
			if (bFull)
			{
				FillAll(Start);
			}
			if (Hurt < 3)
			{
				Fail(*this, Start, AllPaths[Hurt], EMurimTrialOutcome::Overstrain);
			}
			if (!bFull)
			{
				EmptyAll(*this, Start);
			}
			for (const EMurimCultivationActivity Activity : AllActivities)
			{
				for (const EMurimCultivationPath Treated : AllPaths)
				{
					const FString Where = FString::Printf(TEXT("Injury %d, activity %d, treating %d"), Hurt,
					                                      static_cast<int32>(Activity), Idx(Treated));
					FMurimCultivationModel Long = Start;
					Pass(Long, Activity, 1.0e6, Treated);
					FMurimCultivationModel Model = Start;
					Pass(Model, Activity, Endless, Treated);
					Expect(*this, Unchanged(Model, Long.GetState()), Where + TEXT(": as good as a million hours"));
					const bool bHealed = Activity == EMurimCultivationActivity::Rehabilitation && Hurt < 3 &&
					                     Treated == AllPaths[Hurt % 3];
					Expect(*this, Hurt == 3 || Model.IsInjured(AllPaths[Hurt % 3]) == !bHealed,
					       Where + TEXT(": healed by its own treatment alone"));
					if (Activity != EMurimCultivationActivity::Combat)
					{
						ExpectExact(*this, Model.GetReserve(Body), Hurt == 0 && !bHealed ? 50.0 : 100.0,
						            Where + TEXT(": Blood Essence"));
					}
					Pass(Model, Activity, std::numeric_limits<double>::quiet_NaN(), Treated);
					Expect(*this, Unchanged(Model, Long.GetState()), Where + TEXT(": NaN hours are ignored"));
				}
			}
		}
	}
	FMurimCultivationModel Untrained;
	const FMurimCultivationState Nobody = Untrained.GetState();
	for (const EMurimCultivationActivity Activity : AllActivities)
	{
		Pass(Untrained, Activity, Endless);
	}
	Expect(*this, Unchanged(Untrained, Nobody), TEXT("Endless time gives an untrained cultivator nothing"));
	return !HasAnyErrors();
}

// T-CORE-37: C21, AC-007. From empty, each with its own best rest, Blood Essence is full first and Soul Essence last.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationOrderT37Test, "MurimCore.Cultivation.T_CORE_37_OrderToFull",
                                 MurimCultivationReserveTest::Flags)

bool FMurimCultivationOrderT37Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationReserveTest;

	const auto QuartersToFull = [this](EMurimCultivationPath Path, EMurimCultivationActivity Activity, int32 Stages)
	{
		FMurimCultivationModel Model = Triple(*this, Stages);
		EmptyAll(*this, Model);
		int32 Quarters = 0;
		while (Quarters < 1000 && Model.GetReserve(Path) < Model.GetReserveCapacity(Path) * (1.0 - 1e-9))
		{
			Pass(Model, Activity, 0.25);
			++Quarters;
		}
		return Quarters;
	};
	for (const int32 Stages : {1, 25, 36})
	{
		Expect(*this, QuartersToFull(Body, EMurimCultivationActivity::Rest, Stages) == 1, TEXT("15 minutes of rest"));
		Expect(*this, QuartersToFull(Body, EMurimCultivationActivity::Lull, Stages) == 4, TEXT("One hour of lull"));
		Expect(*this, QuartersToFull(Essence, EMurimCultivationActivity::Circulation, Stages) == 32,
		       TEXT("Eight hours of circulation"));
		Expect(*this, QuartersToFull(Soul, EMurimCultivationActivity::Seclusion, Stages) == 384,
		       TEXT("Four days of seclusion"));
	}
	return !HasAnyErrors();
}

// T-CORE-37: Rule 16. One stretch, two uneven halves, sevenths or hundredths: the same reserves and the same injury.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationSplitT37Test, "MurimCore.Cultivation.T_CORE_37_DividedTimeIsTheSame",
                                 MurimCultivationReserveTest::Flags)

bool FMurimCultivationSplitT37Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationReserveTest;

	for (const bool bOdd : {false, true})
	{
		const FMurimCultivationConfig Config = bOdd ? OddConfig() : FMurimCultivationConfig{};
		for (int32 Hurt = 0; Hurt < 4; ++Hurt) // Body, Essence, Soul or nobody
		{
			FMurimCultivationModel Start = Triple(*this, 12, Config);
			if (Hurt < 3)
			{
				Fail(*this, Start, AllPaths[Hurt], EMurimTrialOutcome::Overstrain);
			}
			EmptyAll(*this, Start);
			const EMurimCultivationPath Treated = AllPaths[Hurt % 3];
			const double Heal = Config.RehabilitationHours;
			for (const EMurimCultivationActivity Activity : AllActivities)
			{
				for (const double Hours : {0.05, 0.3, 5.0, Heal - 0.1, Heal + 0.1, Heal + 30.0})
				{
					const FString Where = FString::Printf(TEXT("Injury %d, activity %d, %g h"), Hurt,
					                                      static_cast<int32>(Activity), Hours);
					FMurimCultivationModel One = Start;
					Pass(One, Activity, Hours, Treated);
					FMurimCultivationModel Two = Start;
					Pass(Two, Activity, Hours * 0.37, Treated);
					Pass(Two, Activity, Hours * 0.63, Treated);
					FMurimCultivationModel Seven = Start;
					for (int32 Part = 0; Part < 7; ++Part)
					{
						Pass(Seven, Activity, Hours / 7.0, Treated);
					}
					FMurimCultivationModel Hundred = Start;
					for (int32 Part = 0; Part < 100; ++Part)
					{
						Pass(Hundred, Activity, Hours / 100.0, Treated);
					}
					for (const EMurimCultivationPath Path : AllPaths)
					{
						for (const FMurimCultivationModel* Parts : {&Two, &Seven, &Hundred})
						{
							ExpectNear(*this, Parts->GetReserve(Path), One.GetReserve(Path), Where);
							ExpectNear(*this, Parts->GetInjuryHoursLeft(Path), One.GetInjuryHoursLeft(Path), Where);
							Expect(*this, Parts->IsInjured(Path) == One.IsInjured(Path), Where + TEXT(", injured"));
							ExpectNear(*this, Parts->GetReserveCapacity(Path), One.GetReserveCapacity(Path), Where);
						}
					}
				}
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-37: Rules 10, 15 and 16. Once the parts add up to the whole time, full is full and healed is healed. A last
// crumb lost to rounding would refuse a cast of the full reserve, or a trial. No part here is shorter than its
// fraction.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationOnTimeT37Test, "MurimCore.Cultivation.T_CORE_37_FullAndHealedOnTime",
                                 MurimCultivationReserveTest::Flags)

bool FMurimCultivationOnTimeT37Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationReserveTest;

	struct FCase
	{
		EMurimCultivationPath Path;
		EMurimCultivationActivity Activity;
		int32 Parts;
		double Hours;
	};
	const FCase Cases[] = {{Body, EMurimCultivationActivity::Lull, 1, 1.0},
	                       {Body, EMurimCultivationActivity::Lull, 10, 0.1},
	                       {Body, EMurimCultivationActivity::Rest, 1, 0.25},
	                       {Body, EMurimCultivationActivity::Rest, 25, 0.01},
	                       {Essence, EMurimCultivationActivity::Circulation, 1, 8.0},
	                       {Essence, EMurimCultivationActivity::Circulation, 8, 1.0},
	                       {Essence, EMurimCultivationActivity::Circulation, 80, 0.1},
	                       {Soul, EMurimCultivationActivity::Seclusion, 1, 96.0},
	                       {Soul, EMurimCultivationActivity::Seclusion, 96, 1.0},
	                       {Soul, EMurimCultivationActivity::Seclusion, 960, 0.1}};
	for (const FCase& Case : Cases)
	{
		for (const int32 Stages : {1, 8, 25})
		{
			FMurimCultivationModel Model = Triple(*this, Stages);
			EmptyAll(*this, Model);
			for (int32 Part = 0; Part < Case.Parts; ++Part)
			{
				Pass(Model, Case.Activity, Case.Hours);
			}
			const FString Where =
			    FString::Printf(TEXT("Path %d, %d times %g h"), Idx(Case.Path), Case.Parts, Case.Hours);
			ExpectExact(*this, Model.GetReserve(Case.Path), Model.GetReserveCapacity(Case.Path), Where);
			Expect(*this, Model.TrySpend(Case.Path, Model.GetReserveCapacity(Case.Path)),
			       Where + TEXT(", a full reserve pays its full worth"));
		}
	}
	for (const EMurimCultivationPath Path : AllPaths)
	{
		FMurimCultivationModel Model = Triple(*this, 4);
		Fail(*this, Model, Path, EMurimTrialOutcome::Overstrain);
		for (int32 Part = 0; Part < 480; ++Part)
		{
			Pass(Model, EMurimCultivationActivity::Rehabilitation, 0.1, Path);
		}
		ExpectExact(*this, Model.GetInjuryHoursLeft(Path), 0.0, TEXT("480 times six minutes are 48 hours"));
		Expect(*this, !Model.IsInjured(Path), TEXT("Healed on time"));
	}
	return !HasAnyErrors();
}

// T-CORE-37: Rule 16. Minute by minute is the same as all at once. The last minute heals or fills, the one before does
// not.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationMinutesT37Test, "MurimCore.Cultivation.T_CORE_37_OneMinuteParts",
                                 MurimCultivationReserveTest::Flags)

bool FMurimCultivationMinutesT37Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationReserveTest;

	constexpr double Minute = 1.0 / 60.0;
	const auto PassMinutes = [](FMurimCultivationModel& Model, EMurimCultivationActivity Activity, int32 Minutes,
	                            EMurimCultivationPath Treated)
	{
		for (int32 Part = 0; Part < Minutes; ++Part)
		{
			Pass(Model, Activity, 1.0 / 60.0, Treated);
		}
	};
	for (const EMurimCultivationPath Path : AllPaths)
	{
		for (const int32 Peak : {0, 12})
		{
			FMurimCultivationModel Model = Triple(*this, Peak);
			Fail(*this, Model, Path, EMurimTrialOutcome::Overstrain);
			PassMinutes(Model, EMurimCultivationActivity::Rehabilitation, 2879, Path);
			Expect(*this, Model.IsInjured(Path), TEXT("A minute short of 48 hours is injured"));
			ExpectNear(*this, Model.GetInjuryHoursLeft(Path), Minute, TEXT("One minute left"));
			PassMinutes(Model, EMurimCultivationActivity::Rehabilitation, 1, Path);
			Expect(*this, !Model.IsInjured(Path), TEXT("2,880 minutes heal"));
			ExpectExact(*this, Model.GetInjuryHoursLeft(Path), 0.0, TEXT("No crumb of the injury is left"));
			Prepare(Model, Path);
			Expect(*this, Model.BeginBreakthrough(Path) != 0, TEXT("The next trial is free to begin"));
		}
	}

	struct FCase
	{
		EMurimCultivationPath Path;
		EMurimCultivationActivity Activity;
		int32 Minutes;
	};
	const FCase Cases[] = {{Body, EMurimCultivationActivity::Lull, 60},
	                       {Body, EMurimCultivationActivity::Rest, 15},
	                       {Essence, EMurimCultivationActivity::Circulation, 480},
	                       {Soul, EMurimCultivationActivity::Seclusion, 5760}};
	for (const FCase& Case : Cases)
	{
		for (const int32 Stages : {1, 8, 25})
		{
			for (const bool bFractured : {false, true})
			{
				if (bFractured && (Case.Path != Body || Stages != 8))
				{
					continue; // Only a body at a threshold can be fractured
				}
				FMurimCultivationModel Model = Triple(*this, Stages);
				if (bFractured)
				{
					Fail(*this, Model, Body, EMurimTrialOutcome::Overstrain);
				}
				EmptyAll(*this, Model);
				const FString Where = FString::Printf(TEXT("Path %d at stage %d, activity %d by the minute"),
				                                      Idx(Case.Path), Stages, static_cast<int32>(Case.Activity));
				const double Capacity = Model.GetReserveCapacity(Case.Path);
				PassMinutes(Model, Case.Activity, Case.Minutes - 1, Body);
				ExpectNear(*this, Model.GetReserve(Case.Path), Capacity * (Case.Minutes - 1) / Case.Minutes,
				           Where + TEXT(", a minute short"));
				Expect(*this, !Model.TrySpend(Case.Path, Capacity), Where + TEXT(", not yet full"));
				PassMinutes(Model, Case.Activity, 1, Body);
				ExpectExact(*this, Model.GetReserve(Case.Path), Capacity, Where + TEXT(", full"));
				Expect(*this, Model.TrySpend(Case.Path, Capacity), Where + TEXT(", worth all it holds"));
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-37: Rule 16. Time by the clock's ticks, 1,800 to the hour, leads to the same decisions as one long stretch:
// what can be spent, when a reserve is empty or full and how tired the body is.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationTicksT37Test, "MurimCore.Cultivation.T_CORE_37_TicksDecideAlike",
                                 MurimCultivationReserveTest::Flags)

bool FMurimCultivationTicksT37Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationReserveTest;

	const auto PassTicks = [](FMurimCultivationModel& Model, EMurimCultivationActivity Activity, int32 Ticks)
	{
		for (int32 Tick = 0; Tick < Ticks; ++Tick)
		{
			Pass(Model, Activity, 1.0 / 1800.0);
		}
	};
	struct FCase
	{
		EMurimCultivationPath Path;
		EMurimCultivationActivity Activity;
		int32 TicksToFull;
	};
	const FCase Cases[] = {{Body, EMurimCultivationActivity::Lull, 1800},
	                       {Body, EMurimCultivationActivity::Rest, 450},
	                       {Essence, EMurimCultivationActivity::Circulation, 14400},
	                       {Soul, EMurimCultivationActivity::Seclusion, 172800}};
	for (const FCase& Case : Cases)
	{
		for (const int32 Stages : {1, 14, 33})
		{
			FMurimCultivationModel Empty = Triple(*this, Stages, ConfigOf(Case.Path == Body ? 1 : 0));
			EmptyAll(*this, Empty);
			const double Capacity = Empty.GetReserveCapacity(Case.Path);
			FMurimCultivationModel Ticked = Empty;
			int32 Ticks = 0;
			for (const int32 Part : {10, 4, 2, 1}) // A tenth, a quarter, a half and all of it
			{
				if (Case.TicksToFull % Part != 0)
				{
					continue;
				}
				PassTicks(Ticked, Case.Activity, Case.TicksToFull / Part - Ticks);
				Ticks = Case.TicksToFull / Part;
				FMurimCultivationModel Once = Empty;
				Pass(Once, Case.Activity, Ticks / 1800.0);
				const double Amount = Capacity / Part;
				for (const FMurimCultivationModel* Way : {&Once, &Ticked})
				{
					const FString Where =
					    FString::Printf(TEXT("Path %d at stage %d, %d ticks %s"), Idx(Case.Path), Stages, Ticks,
					                    Way == &Once ? TEXT("at once") : TEXT("one by one"));
					ExpectNear(*this, Way->GetReserve(Case.Path), Amount, Where);
					Expect(*this, Way->GetFatigue() == Once.GetFatigue(), Where + TEXT(", fatigue"));
					FMurimCultivationModel Spender = *Way;
					Expect(*this, !Spender.TrySpend(Case.Path, Amount + Capacity * 1e-6),
					       Where + TEXT(", a millionth more is too much"));
					ExpectExact(*this, Spender.GetReserve(Case.Path), Way->GetReserve(Case.Path),
					            Where + TEXT(", and spends nothing"));
					FMurimCultivationModel Thrifty = *Way;
					Expect(*this, Thrifty.TrySpend(Case.Path, Amount - Capacity * 1e-6),
					       Where + TEXT(", a millionth less"));
					Expect(*this, Thrifty.GetReserve(Case.Path) > 0.0, Where + TEXT(", leaves something"));
					Expect(*this, Spender.TrySpend(Case.Path, Amount), Where + TEXT(", exactly the amount"));
					ExpectExact(*this, Spender.GetReserve(Case.Path), 0.0, Where + TEXT(", leaves nothing"));
					Expect(*this, !Spender.TrySpend(Case.Path, 1e-12), Where + TEXT(", not even a crumb"));
				}
			}
			ExpectExact(*this, Ticked.GetReserve(Case.Path), Capacity, TEXT("Full after the last tick"));
		}
	}

	// The guide's own numbers: two hours of circulation at Early 1 pay for one jet of 25
	FMurimCultivationModel Jet = Triple(*this, 1);
	EmptyAll(*this, Jet);
	PassTicks(Jet, EMurimCultivationActivity::Circulation, 3600);
	Expect(*this, Jet.TrySpend(Essence, 25.0), TEXT("3,600 ticks pay for a jet"));
	ExpectExact(*this, Jet.GetReserve(Essence), 0.0, TEXT("And for no more"));

	// Fatigue stays on its mark until the tick after it
	struct FMark
	{
		int32 Part; // Of a sound reserve
		EMurimBodyFatigue On;
		double OnPenalty;
		EMurimBodyFatigue Beyond;
		double BeyondPenalty;
	};
	const FMark Marks[] = {{10, EMurimBodyFatigue::Severe, 0.75, EMurimBodyFatigue::Labored, 0.9},
	                       {4, EMurimBodyFatigue::Labored, 0.9, EMurimBodyFatigue::Visible, 1.0},
	                       {2, EMurimBodyFatigue::Visible, 1.0, EMurimBodyFatigue::Fresh, 1.0}};
	for (int32 Set = 0; Set < 2; ++Set)
	{
		for (const int32 Stages : {1, 8, 20, 36})
		{
			for (const bool bInjured : {false, true})
			{
				if (bInjured && Stages % 4 != 0)
				{
					continue;
				}
				if (bInjured && Stages == Summit)
				{
					continue;
				}
				FMurimCultivationModel Empty = Triple(*this, Stages, ConfigOf(Set));
				if (bInjured)
				{
					Fail(*this, Empty, Body, EMurimTrialOutcome::Overstrain);
				}
				EmptyAll(*this, Empty);
				for (const FMark& Mark : Marks)
				{
					// A fractured body holds half and fills it in the same time, so each share takes twice as long
					const int32 Ticks = (bInjured ? 3600 : 1800) / Mark.Part;
					const FString Where = FString::Printf(TEXT("Numbers %d, stage %d, injured %d, one part in %d"), Set,
					                                      Stages, bInjured ? 1 : 0, Mark.Part);
					FMurimCultivationModel Once = Empty;
					Pass(Once, EMurimCultivationActivity::Lull, Ticks / 1800.0);
					ExpectFatigue(*this, Once, Mark.On, Mark.OnPenalty, Where + TEXT(", at once"));
					FMurimCultivationModel Ticked = Empty;
					PassTicks(Ticked, EMurimCultivationActivity::Lull, Ticks);
					ExpectFatigue(*this, Ticked, Mark.On, Mark.OnPenalty, Where + TEXT(", tick by tick"));
					PassTicks(Ticked, EMurimCultivationActivity::Lull, 1);
					const bool bFull = bInjured && Mark.Part == 2; // Half is all that a fractured body holds
					ExpectFatigue(*this, Ticked, bFull ? Mark.On : Mark.Beyond,
					              bFull ? Mark.OnPenalty : Mark.BeyondPenalty, Where + TEXT(", one tick on"));
				}
			}
		}
	}

	// The same marks on the way down, a tenth of a point at a time
	FMurimCultivationModel Tired = Triple(*this, 1);
	const auto Drain = [this, &Tired](int32 Times)
	{
		for (int32 Time = 0; Time < Times; ++Time)
		{
			Expect(*this, Tired.TrySpend(Body, 0.1), TEXT("A thousand tenths fit into a hundred"));
		}
	};
	Drain(500);
	ExpectFatigue(*this, Tired, EMurimBodyFatigue::Visible, 1.0, TEXT("500 tenths spent"));
	Drain(249);
	ExpectFatigue(*this, Tired, EMurimBodyFatigue::Visible, 1.0, TEXT("749 tenths spent"));
	Drain(1);
	ExpectFatigue(*this, Tired, EMurimBodyFatigue::Labored, 0.9, TEXT("750 tenths spent"));
	Drain(149);
	ExpectFatigue(*this, Tired, EMurimBodyFatigue::Labored, 0.9, TEXT("899 tenths spent"));
	Drain(1);
	ExpectFatigue(*this, Tired, EMurimBodyFatigue::Severe, 0.75, TEXT("900 tenths spent"));
	Drain(99);
	ExpectFatigue(*this, Tired, EMurimBodyFatigue::Severe, 0.75, TEXT("999 tenths spent"));
	Drain(1);
	ExpectExact(*this, Tired.GetReserve(Body), 0.0, TEXT("A thousand tenths empty it"));
	ExpectFatigue(*this, Tired, EMurimBodyFatigue::Exhausted, 0.6, TEXT("1,000 tenths spent"));
	return !HasAnyErrors();
}

// T-CORE-37: Rule 16. A billionth of a sound full reserve, small or large, is the line between nothing and something.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationCrumbsT37Test, "MurimCore.Cultivation.T_CORE_37_CrumbsCountAsNothing",
                                 MurimCultivationReserveTest::Flags)

bool FMurimCultivationCrumbsT37Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationReserveTest;

	FMurimCultivationConfig Tiny;
	Tiny.BloodEssenceCapacity = 1.0;
	Tiny.EssenceCapacity = 1.0;
	Tiny.SoulEssenceCapacity = 1.0;
	FMurimCultivationConfig Vast;
	Vast.BloodEssenceCapacity = 10000.0;
	Vast.EssenceCapacity = 10000.0;
	Vast.SoulEssenceCapacity = 10000.0;
	for (const FMurimCultivationConfig& Config : {FMurimCultivationConfig{}, Tiny, Vast})
	{
		for (const EMurimCultivationPath Path : AllPaths)
		{
			for (const int32 Stages : {1, 8, 25})
			{
				for (const bool bFractured : {false, true})
				{
					if (bFractured && (Path != Body || Stages != 8))
					{
						continue;
					}
					FMurimCultivationModel Full = Triple(*this, Stages, Config);
					FillAll(Full);
					const double Sound = Full.GetReserveCapacity(Path);
					if (bFractured)
					{
						Fail(*this, Full, Body, EMurimTrialOutcome::Overstrain);
					}
					const double Holds = Full.GetReserve(Path);
					const FString Where = FString::Printf(TEXT("Path %d at stage %d holding %g, fractured %d"),
					                                      Idx(Path), Stages, Holds, bFractured ? 1 : 0);
					// 0.7 billionths of the sound reserve are 1.4 billionths of what a fractured body holds
					for (const double Crumb : {-0.7e-9, 0.0, 0.7e-9})
					{
						FMurimCultivationModel Model = Full;
						Expect(*this, Model.TrySpend(Path, Holds + Sound * Crumb), Where + TEXT(", all but a crumb"));
						ExpectExact(*this, Model.GetReserve(Path), 0.0, Where + TEXT(", nothing is left"));
						Expect(*this, Path != Body || Model.GetFatigue() == EMurimBodyFatigue::Exhausted,
						       Where + TEXT(", exhausted"));
						for (const double Amount : {1.0, Sound * 1e-6, Sound * 1e-10, 1e-12, 1e-300,
						                            std::numeric_limits<double>::denorm_min()})
						{
							Expect(*this, !Model.TrySpend(Path, Amount), Where + TEXT(", nothing pays for nothing"));
						}
						ExpectExact(*this, Model.GetReserve(Path), 0.0, Where + TEXT(", still nothing"));
					}
					for (const double Beyond : {5e-9, 1e-6})
					{
						FMurimCultivationModel Model = Full;
						Expect(*this, !Model.TrySpend(Path, Holds + Sound * Beyond), Where + TEXT(", too much"));
						ExpectExact(*this, Model.GetReserve(Path), Holds, Where + TEXT(", nothing was spent"));
						Expect(*this, Model.TrySpend(Path, Holds - Sound * Beyond), Where + TEXT(", nearly all"));
						Expect(*this, Model.GetReserve(Path) > 0.0, Where + TEXT(", something is left"));
						Expect(*this, Path != Body || Model.GetFatigue() == EMurimBodyFatigue::Severe,
						       Where + TEXT(", not yet exhausted"));
					}

					// A moment of its own rest closes a gap within the billionth and no other
					const EMurimCultivationActivity Own = Path == Body      ? EMurimCultivationActivity::Rest
					                                      : Path == Essence ? EMurimCultivationActivity::Circulation
					                                                        : EMurimCultivationActivity::Seclusion;
					for (const bool bClose : {true, false})
					{
						FMurimCultivationState State = Full.GetState();
						State.Paths[Idx(Path)].Reserve = Holds - Sound * (bClose ? 0.7e-9 : 1e-6);
						FMurimCultivationModel Model(Config);
						Expect(*this, Model.RestoreState(State), Where + TEXT(", nearly full"));
						Pass(Model, Own, 1e-14);
						Expect(*this, (Model.GetReserve(Path) == Model.GetReserveCapacity(Path)) == bClose,
						       Where + (bClose ? TEXT(", counts as full") : TEXT(", is not full")));
					}

					FMurimCultivationModel Untrained(Config);
					for (const double Amount : {1e-6, 1e-12, 1e-300, std::numeric_limits<double>::denorm_min()})
					{
						Expect(*this, !Untrained.TrySpend(Path, Amount), TEXT("Untrained pays for nothing"));
					}
				}
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-36, T-CORE-37: Rules 10, 16 and 17. The whole treatment in one stretch, tick by tick or in uneven parts heals
// at the same moment and leaves no crumb of healthy rest that would lift fatigue. One more tick is healthy rest.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationTreatmentT36Test,
                                 "MurimCore.Cultivation.T_CORE_36_TreatmentLeavesNoHealthyRest",
                                 MurimCultivationReserveTest::Flags)

bool FMurimCultivationTreatmentT36Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationReserveTest;

	struct FSetting
	{
		int32 Hours;
		double Share;
		double Growth;
		EMurimBodyFatigue On; // Holding all that a fractured body can
		double OnPenalty;
		EMurimBodyFatigue Beyond; // After one tick of healthy rest
		double BeyondPenalty;
	};
	const FSetting Settings[] = {{240, 0.25, 1.0, EMurimBodyFatigue::Labored, 0.9, EMurimBodyFatigue::Visible, 1.0},
	                             {48, 0.5, 1.0, EMurimBodyFatigue::Visible, 1.0, EMurimBodyFatigue::Fresh, 1.0},
	                             {48, 0.25, 2.0, EMurimBodyFatigue::Labored, 0.9, EMurimBodyFatigue::Visible, 1.0},
	                             {24, 0.1, 1.0, EMurimBodyFatigue::Severe, 0.75, EMurimBodyFatigue::Labored, 0.9},
	                             {7, 0.25, 1.5, EMurimBodyFatigue::Labored, 0.9, EMurimBodyFatigue::Visible, 1.0},
	                             {1, 0.5, 1.0, EMurimBodyFatigue::Visible, 1.0, EMurimBodyFatigue::Fresh, 1.0}};
	constexpr double Tick = 1.0 / 1800.0;
	const auto Treat = [](FMurimCultivationModel& Model, double Hours)
	{ Pass(Model, EMurimCultivationActivity::Rehabilitation, Hours, Body); };

	for (const FSetting& Setting : Settings)
	{
		FMurimCultivationConfig Config;
		Config.RehabilitationHours = Setting.Hours;
		Config.InjuredBloodEssenceShare = Setting.Share;
		Config.BloodEssenceGrowthPerRealm = Setting.Growth;
		for (const bool bEmpty : {false, true})
		{
			if (bEmpty && Setting.Hours > 48)
			{
				continue; // The longest treatment once is enough
			}
			FMurimCultivationModel Hurt = NewCultivator(Config);
			Climb(*this, Hurt, Body, 8);
			FillAll(Hurt);
			const double Whole = Hurt.GetReserveCapacity(Body);
			Fail(*this, Hurt, Body, EMurimTrialOutcome::Overstrain);
			ExpectExact(*this, Hurt.GetInjuryHoursLeft(Body), Setting.Hours, TEXT("The whole treatment is due"));
			if (bEmpty)
			{
				EmptyAll(*this, Hurt);
			}

			FMurimCultivationModel Once = Hurt;
			Treat(Once, Setting.Hours);

			FMurimCultivationModel Ticked = Hurt;
			for (int32 Step = 1; Step < Setting.Hours * 1800; ++Step)
			{
				Treat(Ticked, Tick);
			}
			Expect(*this, Ticked.IsInjured(Body), TEXT("One tick short of the treatment is injured"));
			Treat(Ticked, Tick);

			FMurimCultivationModel Uneven = Hurt;
			constexpr double Parts[] = {0.1, 1.0 / 3.0, 0.7, 1.0 / 7.0, 0.013};
			double Done = 0.0;
			for (int32 Turn = 0; Done + Parts[Turn % 5] < Setting.Hours - 0.01; ++Turn)
			{
				Treat(Uneven, Parts[Turn % 5]);
				Done += Parts[Turn % 5];
			}
			Expect(*this, Uneven.IsInjured(Body), TEXT("The last uneven part is still due"));
			Treat(Uneven, Setting.Hours - Done);

			FMurimCultivationModel Elevenths = Hurt;
			for (int32 Part = 0; Part < 11; ++Part)
			{
				Treat(Elevenths, Setting.Hours / 11.0);
			}

			struct FWay
			{
				const TCHAR* Name;
				const FMurimCultivationModel* Model;
			};
			const double Holds = Setting.Share * Whole;
			const double Crumb = 1e-9 * Whole;
			for (const FWay& Way : {FWay{TEXT("in one stretch"), &Once}, FWay{TEXT("tick by tick"), &Ticked},
			                        FWay{TEXT("in uneven parts"), &Uneven}, FWay{TEXT("in elevenths"), &Elevenths}})
			{
				const FString Where = FString::Printf(TEXT("%d h with a share of %g, from empty %d, %s"), Setting.Hours,
				                                      Setting.Share, bEmpty ? 1 : 0, Way.Name);
				Expect(*this, !Way.Model->IsInjured(Body), Where + TEXT(": healed"));
				ExpectExact(*this, Way.Model->GetInjuryHoursLeft(Body), 0.0, Where + TEXT(": nothing left to treat"));
				ExpectExact(*this, Way.Model->GetReserveCapacity(Body), Whole, Where + TEXT(": the whole capacity"));
				const double Reserve = Way.Model->GetReserve(Body);
				Expect(*this, std::isfinite(Reserve) && std::fabs(Reserve - Holds) <= Crumb,
				       Where + FString::Printf(TEXT(": %.17g left, expected %.17g"), Reserve, Holds));
				ExpectFatigue(*this, *Way.Model, Setting.On, Setting.OnPenalty, Where);

				FMurimCultivationModel Spender = *Way.Model;
				Expect(*this, !Spender.TrySpend(Body, Holds + 1e-6 * Whole), Where + TEXT(": a millionth too much"));
				Expect(*this, Spender.TrySpend(Body, Holds), Where + TEXT(": all that is there"));
				ExpectExact(*this, Spender.GetReserve(Body), 0.0, Where + TEXT(": and nothing more"));

				FMurimCultivationModel Rested = *Way.Model;
				Treat(Rested, Tick);
				ExpectNear(*this, Rested.GetReserve(Body), Holds + Whole * Tick / 0.25, Where + TEXT(": one tick on"));
				ExpectFatigue(*this, Rested, Setting.Beyond, Setting.BeyondPenalty, Where + TEXT(": one tick on"));
			}

			// The same extra tick inside the one long stretch
			FMurimCultivationModel Longer = Hurt;
			Treat(Longer, Setting.Hours + Tick);
			ExpectNear(*this, Longer.GetReserve(Body), Holds + Whole * Tick / 0.25, TEXT("One stretch and a tick"));
			ExpectFatigue(*this, Longer, Setting.Beyond, Setting.BeyondPenalty, TEXT("One stretch and a tick"));

			// Half a billionth of the treatment is no time, a millionth is
			for (const double Off : {-1e-6, -5e-10, 5e-10, 1e-6})
			{
				const FString Where = FString::Printf(TEXT("%d h, off by %g of it"), Setting.Hours, Off);
				FMurimCultivationModel Model = Hurt;
				Treat(Model, Setting.Hours * (1.0 + Off));
				Expect(*this, Model.IsInjured(Body) == (Off < -1e-9), Where + TEXT(": injured or healed"));
				const bool bRested = Off > 1e-9;
				ExpectFatigue(*this, Model, bRested ? Setting.Beyond : Setting.On,
				              bRested ? Setting.BeyondPenalty : Setting.OnPenalty, Where);
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-38: C13, AC-006, rule 18. Every stage raises its own attributes along its own curve and nobody else's.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationAttributesT38Test,
                                 "MurimCore.Cultivation.T_CORE_38_AttributesByStage",
                                 MurimCultivationReserveTest::Flags)

bool FMurimCultivationAttributesT38Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationReserveTest;

	for (const bool bOdd : {false, true})
	{
		const FMurimCultivationConfig Config = bOdd ? OddConfig() : FMurimCultivationConfig{};
		const double Strength = bOdd ? 1.2 : 1.35;
		const double Speed = bOdd ? 1.05 : 1.04;
		const double Durability = bOdd ? 1.3 : 1.35;
		const double Spirit = bOdd ? 1.4 : 1.35;
		FMurimCultivationModel Fighter = NewCultivator(Config);
		FMurimCultivationModel Mystic = NewCultivator(Config);
		FMurimCultivationModel Caster = NewCultivator(Config);
		FMurimBodyAttributes Last;
		double LastSpirit = 1.0;
		for (int32 Stages = 0; Stages <= Summit; ++Stages)
		{
			const FString Where = FString::Printf(TEXT("After %d stages"), Stages);
			Climb(*this, Fighter, Body, Stages);
			Climb(*this, Mystic, Soul, Stages);
			Climb(*this, Caster, Essence, Stages);
			FillAll(Fighter);
			const FMurimBodyAttributes Trained = Fighter.GetTrainedBody();
			const FMurimBodyAttributes Effective = Fighter.GetEffectiveBody();
			ExpectNear(*this, Trained.Strength, Curve(1.0, Strength, Stages), Where + TEXT(", strength"));
			ExpectNear(*this, Trained.Speed, Curve(1.0, Speed, Stages), Where + TEXT(", speed"));
			ExpectNear(*this, Trained.Durability, Curve(1.0, Durability, Stages), Where + TEXT(", durability"));
			ExpectNear(*this, Mystic.GetSoulStrength(), Curve(1.0, Spirit, Stages), Where + TEXT(", soul strength"));
			ExpectExact(*this, Effective.Strength, Trained.Strength, Where + TEXT(", rested strength"));
			ExpectExact(*this, Effective.Speed, Trained.Speed, Where + TEXT(", rested speed"));
			ExpectExact(*this, Effective.Durability, Trained.Durability, Where + TEXT(", rested durability"));
			if (Stages > 0)
			{
				Expect(*this,
				       Trained.Strength > Last.Strength && Trained.Speed > Last.Speed &&
				           Trained.Durability > Last.Durability && Mystic.GetSoulStrength() > LastSpirit,
				       Where + TEXT(", every stage raises every attribute"));
			}
			Last = Trained;
			LastSpirit = Mystic.GetSoulStrength();

			ExpectExact(*this, Fighter.GetSoulStrength(), 1.0, Where + TEXT(", Body strengthens no soul"));
			ExpectExact(*this, Caster.GetSoulStrength(), 1.0, Where + TEXT(", Essence strengthens no soul"));
			for (const FMurimCultivationModel* Other : {&Mystic, &Caster})
			{
				const FMurimBodyAttributes Untrained = Other->GetEffectiveBody();
				ExpectExact(*this, Untrained.Strength, 1.0, Where + TEXT(", no strength without Body"));
				ExpectExact(*this, Untrained.Speed, 1.0, Where + TEXT(", no speed without Body"));
				ExpectExact(*this, Untrained.Durability, 1.0, Where + TEXT(", no durability without Body"));
			}
		}
		// Soul strength outlasts the reserve
		EmptyAll(*this, Mystic);
		ExpectExact(*this, Mystic.GetSoulStrength(), LastSpirit, TEXT("An empty reserve weakens no soul"));
	}
	return !HasAnyErrors();
}

// T-CORE-38: C23, AC-006, rule 19. The marks at 50%, 25%, 10% and zero: at each, just above and just below.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationMarksT38Test, "MurimCore.Cultivation.T_CORE_38_FatigueMarks",
                                 MurimCultivationReserveTest::Flags)

bool FMurimCultivationMarksT38Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationReserveTest;

	struct FMark
	{
		double Share;
		EMurimBodyFatigue Mark;
		double Penalty;
	};
	constexpr double Hair = 1e-6;   // Clearly beyond a mark
	constexpr double Crumb = 5e-10; // Within the billionth that counts as on it
	const FMark Marks[] = {{1.0, EMurimBodyFatigue::Fresh, 1.0},
	                       {0.75, EMurimBodyFatigue::Fresh, 1.0},
	                       {0.5 + Hair, EMurimBodyFatigue::Fresh, 1.0},
	                       {0.5, EMurimBodyFatigue::Visible, 1.0},
	                       {0.5 + Crumb, EMurimBodyFatigue::Visible, 1.0},
	                       {0.5 - Crumb, EMurimBodyFatigue::Visible, 1.0},
	                       {0.25 + Crumb, EMurimBodyFatigue::Labored, 0.9},
	                       {0.25 - Crumb, EMurimBodyFatigue::Labored, 0.9},
	                       {0.1 + Crumb, EMurimBodyFatigue::Severe, 0.75},
	                       {0.1 - Crumb, EMurimBodyFatigue::Severe, 0.75},
	                       {Crumb, EMurimBodyFatigue::Exhausted, 0.6},
	                       {0.5 - Hair, EMurimBodyFatigue::Visible, 1.0},
	                       {0.25 + Hair, EMurimBodyFatigue::Visible, 1.0},
	                       {0.25, EMurimBodyFatigue::Labored, 0.9},
	                       {0.25 - Hair, EMurimBodyFatigue::Labored, 0.9},
	                       {0.1 + Hair, EMurimBodyFatigue::Labored, 0.9},
	                       {0.1, EMurimBodyFatigue::Severe, 0.75},
	                       {0.1 - Hair, EMurimBodyFatigue::Severe, 0.75},
	                       {Hair, EMurimBodyFatigue::Severe, 0.75},
	                       {0.0, EMurimBodyFatigue::Exhausted, 0.6}};

	// Down and up again through every mark, with a reserve of 100 and one of 160
	for (const bool bOdd : {false, true})
	{
		const FMurimCultivationConfig Config = bOdd ? OddConfig() : FMurimCultivationConfig{};
		const FMurimCultivationModel Start = Triple(*this, 5, Config);
		const double Capacity = bOdd ? 160.0 : 100.0;
		const FMurimBodyAttributes Rested = Start.GetTrainedBody();
		FMurimCultivationModel Model(Config);
		constexpr int32 Count = static_cast<int32>(sizeof(Marks) / sizeof(Marks[0]));
		for (int32 Visit = 0; Visit < 2 * Count; ++Visit)
		{
			const FMark& Mark = Marks[Visit < Count ? Visit : 2 * Count - 1 - Visit];
			FMurimCultivationState State = Start.GetState();
			State.Paths[0].Reserve = Capacity * Mark.Share;
			Expect(*this, Model.RestoreState(State), TEXT("Any amount up to the capacity can be left"));
			ExpectFatigue(*this, Model, Mark.Mark, Mark.Penalty,
			              FString::Printf(TEXT("At %.12g of %g"), Mark.Share, Capacity));
			ExpectExact(*this, Model.GetTrainedBody().Strength, Rested.Strength, TEXT("Training itself never tires"));
			ExpectExact(*this, Model.GetSoulStrength(), Start.GetSoulStrength(), TEXT("The soul does not tire"));
		}
	}

	// The same marks in play: spend down to each, then recover past each
	FMurimCultivationModel Model = Triple(*this, 13);
	const FMurimBodyAttributes Trained = Model.GetTrainedBody();
	FillAll(Model);
	Model.TrySpend(Body, 49.0);
	ExpectFatigue(*this, Model, EMurimBodyFatigue::Fresh, 1.0, TEXT("51 left"));
	Model.TrySpend(Body, 1.0);
	ExpectFatigue(*this, Model, EMurimBodyFatigue::Visible, 1.0, TEXT("50 left"));
	Model.TrySpend(Body, 24.0);
	ExpectFatigue(*this, Model, EMurimBodyFatigue::Visible, 1.0, TEXT("26 left"));
	Model.TrySpend(Body, 1.0);
	ExpectFatigue(*this, Model, EMurimBodyFatigue::Labored, 0.9, TEXT("25 left"));
	Model.TrySpend(Body, 14.0);
	ExpectFatigue(*this, Model, EMurimBodyFatigue::Labored, 0.9, TEXT("11 left"));
	Model.TrySpend(Body, 1.0);
	ExpectFatigue(*this, Model, EMurimBodyFatigue::Severe, 0.75, TEXT("10 left"));
	Model.TrySpend(Body, 10.0);
	ExpectFatigue(*this, Model, EMurimBodyFatigue::Exhausted, 0.6, TEXT("Nothing left"));
	Pass(Model, EMurimCultivationActivity::Combat, 100.0);
	ExpectFatigue(*this, Model, EMurimBodyFatigue::Exhausted, 0.6, TEXT("Fighting on"));
	Pass(Model, EMurimCultivationActivity::Lull, 0.09);
	ExpectFatigue(*this, Model, EMurimBodyFatigue::Severe, 0.75, TEXT("9 back"));
	Pass(Model, EMurimCultivationActivity::Lull, 0.02);
	ExpectFatigue(*this, Model, EMurimBodyFatigue::Labored, 0.9, TEXT("11 back"));
	Pass(Model, EMurimCultivationActivity::Lull, 0.13);
	ExpectFatigue(*this, Model, EMurimBodyFatigue::Labored, 0.9, TEXT("24 back"));
	Pass(Model, EMurimCultivationActivity::Lull, 0.02);
	ExpectFatigue(*this, Model, EMurimBodyFatigue::Visible, 1.0, TEXT("26 back"));
	Pass(Model, EMurimCultivationActivity::Lull, 0.23);
	ExpectFatigue(*this, Model, EMurimBodyFatigue::Visible, 1.0, TEXT("49 back"));
	Pass(Model, EMurimCultivationActivity::Lull, 0.02);
	ExpectFatigue(*this, Model, EMurimBodyFatigue::Fresh, 1.0, TEXT("51 back"));
	Pass(Model, EMurimCultivationActivity::Lull, 10.0);
	ExpectExact(*this, Model.GetEffectiveBody().Strength, Trained.Strength, TEXT("Full recovery, strength"));
	ExpectExact(*this, Model.GetEffectiveBody().Speed, Trained.Speed, TEXT("Full recovery, speed"));
	ExpectExact(*this, Model.GetEffectiveBody().Durability, Trained.Durability, TEXT("Full recovery, durability"));

	// Only Blood Essence tires the body, and only a trained one
	Model.TrySpend(Essence, Model.GetReserve(Essence));
	Model.TrySpend(Soul, Model.GetReserve(Soul));
	ExpectFatigue(*this, Model, EMurimBodyFatigue::Fresh, 1.0, TEXT("The other two reserves empty"));
	FMurimCultivationModel Dual = NewCultivator();
	Climb(*this, Dual, Essence, 5);
	Climb(*this, Dual, Soul, 5);
	EmptyAll(*this, Dual);
	ExpectFatigue(*this, Dual, EMurimBodyFatigue::Fresh, 1.0, TEXT("Exhausted without Body training"));
	return !HasAnyErrors();
}

// T-CORE-38: Rules 17 and 19. Fatigue is judged against a sound body's reserve, so an injury never lifts it.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationHurtMarksT38Test,
                                 "MurimCore.Cultivation.T_CORE_38_FatigueWhenInjured",
                                 MurimCultivationReserveTest::Flags)

bool FMurimCultivationHurtMarksT38Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationReserveTest;

	struct FMark
	{
		double Share;
		EMurimBodyFatigue Mark;
		double Penalty;
	};
	constexpr double Hair = 1e-6;   // Clearly beyond a mark
	constexpr double Crumb = 5e-10; // Within the billionth that counts as on it
	const FMark Marks[] = {
	    {0.5, EMurimBodyFatigue::Visible, 1.0},          {0.5 + Crumb, EMurimBodyFatigue::Visible, 1.0},
	    {0.5 - Crumb, EMurimBodyFatigue::Visible, 1.0},  {0.25 + Crumb, EMurimBodyFatigue::Labored, 0.9},
	    {0.25 - Crumb, EMurimBodyFatigue::Labored, 0.9}, {0.1 + Crumb, EMurimBodyFatigue::Severe, 0.75},
	    {0.1 - Crumb, EMurimBodyFatigue::Severe, 0.75},  {Crumb, EMurimBodyFatigue::Exhausted, 0.6},
	    {0.5 - Hair, EMurimBodyFatigue::Visible, 1.0},   {0.4, EMurimBodyFatigue::Visible, 1.0},
	    {0.25 + Hair, EMurimBodyFatigue::Visible, 1.0},  {0.25, EMurimBodyFatigue::Labored, 0.9},
	    {0.2, EMurimBodyFatigue::Labored, 0.9},          {0.125, EMurimBodyFatigue::Labored, 0.9},
	    {0.1 + Hair, EMurimBodyFatigue::Labored, 0.9},   {0.1 - Hair, EMurimBodyFatigue::Severe, 0.75},
	    {0.05, EMurimBodyFatigue::Severe, 0.75},         {Hair, EMurimBodyFatigue::Severe, 0.75},
	    {0.0, EMurimBodyFatigue::Exhausted, 0.6}};
	for (int32 Set = 0; Set < 3; ++Set)
	{
		const FMurimCultivationConfig Config = ConfigOf(Set);
		const double MostShare = Set == 2 ? 0.25 : 0.5;
		for (const int32 Peak : {4, 8, 20})
		{
			FMurimCultivationModel Sound = Triple(*this, Peak, Config);
			FillAll(Sound);
			const double Whole = Sound.GetReserveCapacity(Body);
			FMurimCultivationModel Hurt = Sound;
			Fail(*this, Hurt, Body, EMurimTrialOutcome::Overstrain);
			ExpectFatigue(*this, Hurt, Set == 2 ? EMurimBodyFatigue::Labored : EMurimBodyFatigue::Visible,
			              Set == 2 ? 0.9 : 1.0, TEXT("A full fractured body"));
			for (const FMark& Mark : Marks)
			{
				const FString Where = FString::Printf(TEXT("Numbers %d, stage %d, %.12g left"), Set, Peak, Mark.Share);
				FMurimCultivationState State = Sound.GetState();
				State.Paths[0].Reserve = Whole * Mark.Share;
				FMurimCultivationModel Model(Config);
				Expect(*this, Model.RestoreState(State), Where + TEXT(", sound"));
				ExpectFatigue(*this, Model, Mark.Mark, Mark.Penalty, Where + TEXT(", sound"));
				if (Mark.Share <= MostShare)
				{
					// The same amount before and after the injury is the same fatigue
					Fail(*this, Model, Body, EMurimTrialOutcome::Overstrain);
					const double Room = MostShare - Mark.Share;
					if (Mark.Share != Crumb && (Room <= 0.0 || Room > Hair)) // Crumbs may be swept up or filled
					{
						ExpectExact(*this, Model.GetReserve(Body), Whole * Mark.Share,
						            Where + TEXT(", nothing is lost"));
					}
					ExpectFatigue(*this, Model, Mark.Mark, Mark.Penalty, Where + TEXT(", injured"));
				}
			}
		}
	}

	// In the numbers of the rules: 20 of 100, then resting while injured, then healed
	FMurimCultivationModel Model = Triple(*this, 8);
	FillAll(Model);
	Expect(*this, Model.TrySpend(Body, 80.0), TEXT("Eighty of a hundred"));
	Fail(*this, Model, Body, EMurimTrialOutcome::Overstrain);
	ExpectFatigue(*this, Model, EMurimBodyFatigue::Labored, 0.9, TEXT("20 of 100, injured"));
	Pass(Model, EMurimCultivationActivity::Lull, 0.08); // 4 of the 50 that fit
	ExpectFatigue(*this, Model, EMurimBodyFatigue::Labored, 0.9, TEXT("24 of 100, injured"));
	Pass(Model, EMurimCultivationActivity::Lull, 0.04);
	ExpectFatigue(*this, Model, EMurimBodyFatigue::Visible, 1.0, TEXT("26 of 100, injured"));
	Pass(Model, EMurimCultivationActivity::Rehabilitation, 48.0, Body);
	ExpectFatigue(*this, Model, EMurimBodyFatigue::Visible, 1.0, TEXT("50 of 100, just healed"));
	Pass(Model, EMurimCultivationActivity::Rest, 0.01);
	ExpectFatigue(*this, Model, EMurimBodyFatigue::Fresh, 1.0, TEXT("54 of 100, healed"));
	return !HasAnyErrors();
}

#endif
