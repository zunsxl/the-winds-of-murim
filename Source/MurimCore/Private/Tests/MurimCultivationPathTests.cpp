#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Containers/Array.h"
#include "Containers/UnrealString.h"
#include "Misc/AutomationTest.h"
#include "MurimCultivationModel.h"
#include <limits>

// Written from docs/specs/p2-2-cultivation-paths.md, docs/specs/p2-2-cultivation-methods.md and
// docs/cultivation-baseline.md, without sight of the model. Every cultivator here trains through Common Orthodox
// methods, under which the paths are what they were before there were methods.
namespace MurimCultivationPathTest
{
constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                       EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

constexpr EMurimCultivationPath AllPaths[] = {EMurimCultivationPath::Body, EMurimCultivationPath::Essence,
                                              EMurimCultivationPath::Soul};
constexpr EMurimTrialOutcome AllOutcomes[] = {EMurimTrialOutcome::Success, EMurimTrialOutcome::Failure,
                                              EMurimTrialOutcome::Overstrain};
constexpr int32 Summit = 36;
constexpr int32 MaxInt = std::numeric_limits<int32>::max();
constexpr int32 MinInt = std::numeric_limits<int32>::min();

int32 Idx(EMurimCultivationPath Path)
{
	return static_cast<int32>(Path);
}

const TCHAR* Label(EMurimCultivationPath Path)
{
	constexpr const TCHAR* Labels[] = {TEXT("Body"), TEXT("Essence"), TEXT("Soul")};
	return Labels[Idx(Path)];
}

void Expect(FAutomationTestBase& Test, bool bHolds, const FString& What)
{
	if (!bHolds)
	{
		Test.AddError(What);
	}
}

void ExpectInt(FAutomationTestBase& Test, int32 Got, int32 Want, const FString& What)
{
	if (Got != Want)
	{
		Test.AddError(FString::Printf(TEXT("%s: got %d, expected %d"), *What, Got, Want));
	}
}

FMurimCultivationPathState On(const FMurimCultivationModel& Model, EMurimCultivationPath Path)
{
	return Model.GetState().Paths[Idx(Path)];
}

int32 StagesOf(const FMurimCultivationModel& Model, EMurimCultivationPath Path)
{
	return Model.GetRank(Path).StagesEntered;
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

/** Every path, or every path but one, is exactly as it was, and so is what belongs to no path. */
bool Unchanged(const FMurimCultivationModel& Model, const FMurimCultivationState& Before)
{
	return Model.GetState() == Before;
}

bool OthersUnchanged(const FMurimCultivationModel& Model, const FMurimCultivationState& Before,
                     EMurimCultivationPath Except)
{
	FMurimCultivationState Now = Model.GetState();
	Now.Paths[Idx(Except)] = Before.Paths[Idx(Except)];
	return Now == Before;
}

/** The guide's table of gates, typed in again. */
EMurimDaoDepth GateOf(int32 Realm)
{
	switch (Realm)
	{
	case 4:
		return EMurimDaoDepth::Understanding;
	case 7:
		return EMurimDaoDepth::Embodiment;
	case 9:
		return EMurimDaoDepth::Domain;
	default:
		return EMurimDaoDepth::None;
	}
}

/** Untrained, or Peak of realms 1 to 8. */
bool IsThreshold(int32 Stages)
{
	return Stages < Summit && Stages % 4 == 0;
}

/** Trains the next step and, at a threshold, shows what the gate asks. Stops before the trial. */
int32 Prepare(FMurimCultivationModel& Model, EMurimCultivationPath Path)
{
	const int32 Stages = StagesOf(Model, Path);
	if (IsThreshold(Stages))
	{
		Model.RecordDemonstration(Path, GateOf(Stages / 4 + 1));
	}
	return Model.Train(Path, 10);
}

/** One whole step, through its trial if it has one. Returns the sessions used. */
int32 TakeStep(FMurimCultivationModel& Model, EMurimCultivationPath Path)
{
	const bool bTrial = IsThreshold(StagesOf(Model, Path));
	const int32 Used = Prepare(Model, Path);
	if (bTrial)
	{
		Model.ResolveBreakthrough(Path, Model.BeginBreakthrough(Path), EMurimTrialOutcome::Success);
	}
	return Used;
}

bool Climb(FAutomationTestBase& Test, FMurimCultivationModel& Model, EMurimCultivationPath Path, int32 Stages)
{
	while (StagesOf(Model, Path) < Stages)
	{
		const int32 Before = StagesOf(Model, Path);
		TakeStep(Model, Path);
		if (StagesOf(Model, Path) != Before + 1)
		{
			Test.AddError(FString::Printf(TEXT("%s: one trained step from stage %d led to stage %d"), Label(Path),
			                              Before, StagesOf(Model, Path)));
			return false;
		}
	}
	return true;
}

/** A trial that may not begin costs nothing at all. */
void ExpectRefused(FAutomationTestBase& Test, FMurimCultivationModel& Model, EMurimCultivationPath Path,
                   const FString& What)
{
	const FMurimCultivationState Before = Model.GetState();
	Expect(Test, !Model.PreviewBreakthrough(Path).CanBegin(), What + TEXT(": the preview promises a trial"));
	ExpectInt(Test, Model.BeginBreakthrough(Path), 0, What + TEXT(": the trial number"));
	Expect(Test, Unchanged(Model, Before), What + TEXT(": a refused trial changed the state"));
}
} // namespace MurimCultivationPathTest

// T-CORE-32: C01, AC-001. Each path climbs alone through 36 stages. Early 9 brings immortality and Peak 9 is the end.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationLadderT32Test, "MurimCore.Cultivation.T_CORE_32_EachPathClimbsAlone",
                                 MurimCultivationPathTest::Flags)

bool FMurimCultivationLadderT32Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationPathTest;

	for (const EMurimCultivationPath Path : AllPaths)
	{
		FMurimCultivationModel Model;
		for (const EMurimCultivationPath Each : AllPaths)
		{
			Expect(*this, On(Model, Each) == FMurimCultivationPathState{}, TEXT("A new cultivator is untrained"));
		}
		Expect(*this, Unchanged(Model, FMurimCultivationState{}), TEXT("A new cultivator has nothing at all"));
		Expect(*this, !Model.IsImmortal(), TEXT("A new cultivator is mortal"));
		TakeUpMethods(Model);
		const FMurimCultivationState Start = Model.GetState();

		for (int32 Stages = 1; Stages <= Summit; ++Stages)
		{
			const FString Where = FString::Printf(TEXT("%s stage %d"), Label(Path), Stages);
			TakeStep(Model, Path);
			const FMurimCultivationRank Rank = Model.GetRank(Path);
			ExpectInt(*this, Rank.StagesEntered, Stages, Where);
			ExpectInt(*this, Rank.GetRealm(), (Stages - 1) / 4 + 1, Where + TEXT(", realm"));
			ExpectInt(*this, static_cast<int32>(Rank.GetStage()), (Stages - 1) % 4, Where + TEXT(", stage in realm"));
			Expect(*this, Rank.IsAtThreshold() == IsThreshold(Stages), Where + TEXT(", threshold"));
			Expect(*this, Rank.IsSummit() == (Stages == Summit), Where + TEXT(", summit"));
			Expect(*this, Model.IsImmortal() == (Stages >= 33), Where + TEXT(", immortality starts at Early 9"));
			Expect(*this, OthersUnchanged(Model, Start, Path), Where + TEXT(", the other two stay untrained"));
		}

		// No tenth realm, whatever is offered or shown
		Model.RecordDemonstration(Path, EMurimDaoDepth::Unity);
		const FMurimCultivationState AtSummit = Model.GetState();
		ExpectInt(*this, Model.GetRemainingSessions(Path), 0, TEXT("Peak 9 lacks nothing"));
		ExpectInt(*this, Model.Train(Path, 1000), 0, TEXT("Peak 9 takes no training"));
		ExpectRefused(*this, Model, Path, TEXT("Peak 9"));
		Expect(*this, Unchanged(Model, AtSummit), TEXT("Nothing moves at Peak 9"));
		const FMurimBreakthroughPreview Preview = Model.PreviewBreakthrough(Path);
		ExpectInt(*this, Preview.Destination.StagesEntered, Summit, TEXT("The destination at Peak 9 is Peak 9"));
		Expect(*this, !Preview.bAtThreshold && !Preview.bHeavenlyTribulation, TEXT("No trial awaits at Peak 9"));
		Expect(*this, Preview.MissingSessions == 0, TEXT("Peak 9 misses no training"));
	}
	return !HasAnyErrors();
}

// T-CORE-32: Rules 1 and 3. Ranks made from a realm and a stage, untrained outside the ladder.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationRankT32Test, "MurimCore.Cultivation.T_CORE_32_RanksAndRealms",
                                 MurimCultivationPathTest::Flags)

bool FMurimCultivationRankT32Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationPathTest;

	int32 Stages = 0;
	for (int32 Realm = 1; Realm <= 9; ++Realm)
	{
		for (int32 Stage = 0; Stage < 4; ++Stage)
		{
			++Stages;
			const EMurimCultivationStage Named = static_cast<EMurimCultivationStage>(Stage);
			const FMurimCultivationRank Rank = FMurimCultivationRank::Make(Realm, Named);
			ExpectInt(*this, Rank.StagesEntered, Stages, FString::Printf(TEXT("Realm %d stage %d"), Realm, Stage));
			ExpectInt(*this, Rank.GetRealm(), Realm, TEXT("The realm comes back"));
			Expect(*this, Rank.GetStage() == Named, TEXT("The stage comes back"));
			Expect(*this, Rank.IsTrained(), TEXT("Every stage is trained"));
		}
	}
	for (const int32 Outside : {0, -1, 10, MinInt, MaxInt})
	{
		const FMurimCultivationRank Rank = FMurimCultivationRank::Make(Outside, EMurimCultivationStage::Peak);
		ExpectInt(*this, Rank.StagesEntered, 0, FString::Printf(TEXT("Realm %d is untrained"), Outside));
	}
	const FMurimCultivationRank Untrained;
	Expect(*this, !Untrained.IsTrained() && Untrained.IsAtThreshold() && !Untrained.IsSummit(),
	       TEXT("Untrained stands before the first trial"));
	ExpectInt(*this, Untrained.GetRealm(), 0, TEXT("Untrained has no realm"));
	Expect(*this, Untrained.GetStage() == EMurimCultivationStage::Early, TEXT("Untrained reads as Early"));
	return !HasAnyErrors();
}

// T-CORE-32: F-02. The owner's 27 realm names, copied from the guide's table and compared letter by letter.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationNamesT32Test, "MurimCore.Cultivation.T_CORE_32_OwnerRealmNames",
                                 MurimCultivationPathTest::Flags)

bool FMurimCultivationNamesT32Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationPathTest;

	constexpr const TCHAR* Names[9][3] = {
	    {TEXT("Body Tempering"), TEXT("Essence Gathering"), TEXT("Consciousness Awakening")},
	    {TEXT("Tendon Transformation"), TEXT("Foundation Establishment"), TEXT("Spiritual Perception")},
	    {TEXT("Bone Forging"), TEXT("Core Formation"), TEXT("Sea of Consciousness")},
	    {TEXT("Marrow Cleansing"), TEXT("Nascent Spirit"), TEXT("Soul Palace")},
	    {TEXT("Blood Refinement"), TEXT("Spirit Transformation"), TEXT("Soul Domain")},
	    {TEXT("Golden Body"), TEXT("Void Refinement"), TEXT("Spiritual World")},
	    {TEXT("Divine Physique"), TEXT("Dao Integration"), TEXT("Divine Consciousness")},
	    {TEXT("Indestructible Body"), TEXT("Heavenly Ascension"), TEXT("Boundless Consciousness")},
	    {TEXT("Immortal Body"), TEXT("True Immortal"), TEXT("Immortal Consciousness")}};
	const auto ExpectName = [this](const TCHAR* Got, const TCHAR* Want)
	{
		Expect(*this, Got != nullptr && FString(Got).Equals(FString(Want), ESearchCase::CaseSensitive),
		       FString::Printf(TEXT("Got the name '%s', expected '%s'"), Got != nullptr ? Got : TEXT("null"), Want));
	};
	for (const EMurimCultivationPath Path : AllPaths)
	{
		for (int32 Realm = 1; Realm <= 9; ++Realm)
		{
			ExpectName(MurimCultivation::GetRealmName(Path, Realm), Names[Realm - 1][Idx(Path)]);
		}
		ExpectName(MurimCultivation::GetRealmName(Path, 0), TEXT("Untrained"));
		for (const int32 Outside : {-1, 10, MinInt, MaxInt})
		{
			ExpectName(MurimCultivation::GetRealmName(Path, Outside), TEXT(""));
		}
		ExpectName(MurimCultivation::GetPathName(Path), Label(Path));
	}
	ExpectName(MurimCultivation::GetStageName(EMurimCultivationStage::Early), TEXT("Early"));
	ExpectName(MurimCultivation::GetStageName(EMurimCultivationStage::Mid), TEXT("Mid"));
	ExpectName(MurimCultivation::GetStageName(EMurimCultivationStage::Late), TEXT("Late"));
	ExpectName(MurimCultivation::GetStageName(EMurimCultivationStage::Peak), TEXT("Peak"));
	return !HasAnyErrors();
}

// T-CORE-33: Rules 2 and 3, EC-3. Any portions train a step, the surplus comes back and one call never trains two.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationPortionsT33Test, "MurimCore.Cultivation.T_CORE_33_PortionsAndSurplus",
                                 MurimCultivationPathTest::Flags)

bool FMurimCultivationPortionsT33Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationPathTest;

	for (const EMurimCultivationPath Path : AllPaths)
	{
		FMurimCultivationModel Model = NewCultivator();
		Climb(*this, Model, Path, 1);

		// In portions, the last one too large
		ExpectInt(*this, Model.GetRemainingSessions(Path), 10, TEXT("A fresh step"));
		ExpectInt(*this, Model.Train(Path, 4), 4, TEXT("Four sessions"));
		ExpectInt(*this, Model.Train(Path, 5), 5, TEXT("Five more"));
		ExpectInt(*this, Model.GetRemainingSessions(Path), 1, TEXT("One session short"));
		ExpectInt(*this, StagesOf(Model, Path), 1, TEXT("One session short enters nothing"));
		ExpectInt(*this, Model.Train(Path, 4), 1, TEXT("Only the last session is used"));
		ExpectInt(*this, StagesOf(Model, Path), 2, TEXT("Mid opens the moment the step is trained"));
		ExpectInt(*this, Model.GetRemainingSessions(Path), 10, TEXT("Nothing carries into Mid"));

		// One at a time
		for (int32 Session = 1; Session <= 10; ++Session)
		{
			ExpectInt(*this, StagesOf(Model, Path), 2, TEXT("Still Mid"));
			ExpectInt(*this, Model.Train(Path, 1), 1, TEXT("A single session"));
			ExpectInt(*this, Model.GetRemainingSessions(Path), Session < 10 ? 10 - Session : 10, TEXT("What is left"));
		}
		ExpectInt(*this, StagesOf(Model, Path), 3, TEXT("Late opens after ten"));

		// Exactly one step, then far more than one
		ExpectInt(*this, Model.Train(Path, 10), 10, TEXT("A whole step"));
		ExpectInt(*this, StagesOf(Model, Path), 4, TEXT("Peak opens"));

		// At Peak the trained step waits
		ExpectInt(*this, Model.Train(Path, MaxInt), 10, TEXT("A vast offer"));
		ExpectInt(*this, StagesOf(Model, Path), 4, TEXT("Early waits for a trial"));
		ExpectInt(*this, Model.GetActiveTrial(Path), 0, TEXT("Training begins no trial"));
		ExpectInt(*this, Model.GetRemainingSessions(Path), 0, TEXT("The step is trained"));
		const FMurimCultivationState Waiting = Model.GetState();
		ExpectInt(*this, Model.Train(Path, 10), 0, TEXT("A trained step takes no more"));
		Expect(*this, Unchanged(Model, Waiting), TEXT("And does not change"));
	}

	// Negative numbers count as zero, and one vast offer inside a realm still trains one step
	for (const EMurimCultivationPath Path : AllPaths)
	{
		FMurimCultivationModel Model = NewCultivator();
		Climb(*this, Model, Path, 1);
		Model.Train(Path, 4);
		const FMurimCultivationState Before = Model.GetState();
		for (const int32 Nothing : {0, -1, -10, MinInt})
		{
			ExpectInt(*this, Model.Train(Path, Nothing), 0, TEXT("Nothing to train with"));
		}
		Expect(*this, Unchanged(Model, Before), TEXT("Negative and empty offers change nothing"));
		ExpectInt(*this, Model.Train(Path, MaxInt), 6, TEXT("A vast offer inside a realm"));
		ExpectInt(*this, StagesOf(Model, Path), 2, TEXT("One call never trains two steps"));
		ExpectInt(*this, Model.GetRemainingSessions(Path), 10, TEXT("The next step is untouched"));
	}
	return !HasAnyErrors();
}

// T-CORE-33: Methods rules 1 and 4. Without a method the steps cost what they always do, and no session is taken. A
// method opens its own path and no other.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationNoMethodT33Test,
                                 "MurimCore.Cultivation.T_CORE_33_NoTrainingWithoutAMethod",
                                 MurimCultivationPathTest::Flags)

bool FMurimCultivationNoMethodT33Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationPathTest;

	constexpr EMurimCultivationMethod Methods[] = {EMurimCultivationMethod::RiverPoleLoadBreath,
	                                               EMurimCultivationMethod::LanternSteadyingCurrent,
	                                               EMurimCultivationMethod::BellThroughMarketListening};
	const FMurimCultivationRank Last = FMurimCultivationRank::Make(9, EMurimCultivationStage::Peak);
	for (const EMurimCultivationPath Path : AllPaths)
	{
		FMurimCultivationModel Model;
		for (const EMurimCultivationMethod Method : Methods)
		{
			// Knowing a method is not practicing it, and practicing one on another path does not help
			Model.LearnMethod(Method);
			if (Method != Methods[Idx(Path)])
			{
				Expect(*this, Model.BeginSwitch(Method), TEXT("A first method is taken up"));
			}
		}
		for (const FMurimCultivationModel& Start : {FMurimCultivationModel{}, Model})
		{
			for (const EMurimCultivationSurroundings Ground :
			     {EMurimCultivationSurroundings::Ordinary, EMurimCultivationSurroundings::Favorable,
			      EMurimCultivationSurroundings::Thin})
			{
				const FString Where =
				    FString::Printf(TEXT("%s without a method on ground %d"), Label(Path), static_cast<int32>(Ground));
				FMurimCultivationModel Idle = Start;
				const FMurimCultivationState Before = Idle.GetState();
				Expect(*this, Idle.GetMethod(Path) == EMurimCultivationMethod::None, Where + TEXT(", none"));
				for (const int32 Offer : {1, 9, 10, 11, MaxInt})
				{
					ExpectInt(*this, Idle.Train(Path, Offer, Ground), 0, Where + TEXT(", sessions used"));
				}
				Expect(*this, Unchanged(Idle, Before), Where + TEXT(", nothing changes"));
				ExpectInt(*this, Idle.GetRemainingSessions(Path, Ground), 10, Where + TEXT(", the step"));
				ExpectInt(*this, Idle.GetSessionsTo(Path, Last, Ground), 360, Where + TEXT(", the ladder"));
				ExpectInt(*this, Idle.PreviewBreakthrough(Path).MissingSessions, 10, Where + TEXT(", missing"));
				ExpectRefused(*this, Idle, Path, Where);
			}
		}
		Expect(*this, Model.BeginSwitch(Methods[Idx(Path)]), TEXT("The path's own method is taken up"));
		ExpectInt(*this, Model.Train(Path, 10), 10, TEXT("With it the path trains"));
	}
	return !HasAnyErrors();
}

// T-CORE-33: C11, AC-003, rule 4. 10 sessions on one path, 20 on two, 30 on three. A paused path costs nobody anything.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationBreadthT33Test, "MurimCore.Cultivation.T_CORE_33_OneTwoAndThreePaths",
                                 MurimCultivationPathTest::Flags)

bool FMurimCultivationBreadthT33Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationPathTest;

	for (int32 Count = 1; Count <= 3; ++Count)
	{
		for (int32 First = 0; First < 3; ++First)
		{
			FMurimCultivationModel Model = NewCultivator();
			int32 Total = 0;
			for (int32 Stages = 1; Stages <= Summit; ++Stages)
			{
				int32 Round = 0;
				for (int32 Offset = 0; Offset < Count; ++Offset)
				{
					const EMurimCultivationPath Path = AllPaths[(First + Offset) % 3];
					const FMurimCultivationState Before = Model.GetState();
					ExpectInt(*this, Model.GetRemainingSessions(Path), 10, TEXT("The price of any step"));
					Round += TakeStep(Model, Path);
					ExpectInt(*this, StagesOf(Model, Path), Stages, TEXT("The trained path moves"));
					Expect(*this, OthersUnchanged(Model, Before, Path), TEXT("The paused paths stay where they are"));
				}
				ExpectInt(*this, Round, 10 * Count, FString::Printf(TEXT("One step on %d paths"), Count));
				Total += Round;
			}
			ExpectInt(*this, Total, 360 * Count, FString::Printf(TEXT("The climb on %d paths"), Count));
		}
	}

	// A path left half way keeps its place and its price through a whole climb elsewhere
	for (const EMurimCultivationPath Paused : AllPaths)
	{
		for (const EMurimCultivationPath Path : AllPaths)
		{
			if (Path != Paused)
			{
				FMurimCultivationModel Model = NewCultivator();
				Climb(*this, Model, Paused, 6);
				Model.Train(Paused, 4);
				const FMurimCultivationPathState Left = On(Model, Paused);
				Climb(*this, Model, Path, Summit);
				Expect(*this, On(Model, Paused) == Left, TEXT("A paused path neither advances nor slips"));
				ExpectInt(*this, Model.GetRemainingSessions(Paused), 6, TEXT("A paused path keeps its price"));
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-33: Rule 4. The sessions to every rank from every other, less those already done.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationSessionsToT33Test,
                                 "MurimCore.Cultivation.T_CORE_33_SessionsToEveryRank", MurimCultivationPathTest::Flags)

bool FMurimCultivationSessionsToT33Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationPathTest;

	for (const EMurimCultivationPath Path : AllPaths)
	{
		FMurimCultivationModel Model = NewCultivator();
		ExpectInt(*this, Model.GetSessionsTo(Path, FMurimCultivationRank::Make(9, EMurimCultivationStage::Peak)), 360,
		          TEXT("Untrained to Peak 9"));
		for (int32 From = 0; From <= Summit; ++From)
		{
			for (const bool bPartWay : {false, true})
			{
				const int32 Sessions = bPartWay && From < Summit ? 3 : 0;
				Model.Train(Path, Sessions);
				for (int32 To = 0; To <= Summit; ++To)
				{
					FMurimCultivationRank Target;
					Target.StagesEntered = To;
					const int32 Steps = To > From ? To - From : 0;
					ExpectInt(*this, Model.GetSessionsTo(Path, Target), Steps > 0 ? Steps * 10 - Sessions : 0,
					          FString::Printf(TEXT("%s from %d to %d"), Label(Path), From, To));
				}
			}
			if (From < Summit && !Climb(*this, Model, Path, From + 1))
			{
				break;
			}
		}
	}

	// A failed trial adds nothing to the way
	FMurimCultivationModel Model = NewCultivator();
	Prepare(Model, EMurimCultivationPath::Soul);
	Model.ResolveBreakthrough(EMurimCultivationPath::Soul, Model.BeginBreakthrough(EMurimCultivationPath::Soul),
	                          EMurimTrialOutcome::Failure);
	ExpectInt(
	    *this,
	    Model.GetSessionsTo(EMurimCultivationPath::Soul, FMurimCultivationRank::Make(1, EMurimCultivationStage::Mid)),
	    10, TEXT("Untrained to Mid 1 after a failure"));
	return !HasAnyErrors();
}

// T-CORE-33: The way to a rank during a trial leaves out the step under trial, and no rank lies above the summit.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationSessionEdgesT33Test,
                                 "MurimCore.Cultivation.T_CORE_33_SessionsDuringTrial", MurimCultivationPathTest::Flags)

bool FMurimCultivationSessionEdgesT33Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationPathTest;

	for (const EMurimCultivationPath Path : AllPaths)
	{
		FMurimCultivationModel Model = NewCultivator();
		for (int32 Peak = 0; Peak < Summit; Peak += 4)
		{
			Climb(*this, Model, Path, Peak);
			Prepare(Model, Path);
			FMurimCultivationModel Trying = Model;
			Expect(*this, Trying.BeginBreakthrough(Path) != 0, TEXT("The trial begins"));
			for (int32 To = 0; To <= Summit; ++To)
			{
				FMurimCultivationRank Target;
				Target.StagesEntered = To;
				const int32 Steps = To > Peak + 1 ? To - Peak - 1 : 0;
				ExpectInt(*this, Trying.GetSessionsTo(Path, Target), Steps * 10,
				          FString::Printf(TEXT("%s to %d during the trial at %d"), Label(Path), To, Peak));
			}
		}

		FMurimCultivationModel Climber = NewCultivator();
		for (int32 From = 0; From <= Summit; ++From)
		{
			Climb(*this, Climber, Path, From);
			Climber.Train(Path, 3);
			const int32 Steps = Summit - From;
			for (const int32 Above : {Summit, Summit + 1, Summit + 4, MaxInt})
			{
				FMurimCultivationRank Target;
				Target.StagesEntered = Above;
				ExpectInt(*this, Climber.GetSessionsTo(Path, Target), Steps > 0 ? Steps * 10 - 3 : 0,
				          FString::Printf(TEXT("%s from %d to rank %d"), Label(Path), From, Above));
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-34: Rules 1, 5 and 6. The preview at all 37 ranks. Below realm 9 it looks to Early of the next realm. In realm
// 9 there is nothing further to preview, and the three steps left there need no trial.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationPreviewT34Test, "MurimCore.Cultivation.T_CORE_34_PreviewAtEveryRank",
                                 MurimCultivationPathTest::Flags)

bool FMurimCultivationPreviewT34Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationPathTest;

	for (const EMurimCultivationPath Path : AllPaths)
	{
		FMurimCultivationModel Climber = NewCultivator();
		EMurimDaoDepth Shown = EMurimDaoDepth::None;
		for (int32 Stages = 0; Stages <= Summit; ++Stages)
		{
			Climb(*this, Climber, Path, Stages);
			const bool bLastRealm = Stages >= 33;
			const int32 Next = Stages == 0 ? 1 : (Stages - 1) / 4 + 2; // The realm to come, where there is one
			if (Stages % 4 == 1)
			{
				const EMurimDaoDepth Passed = GateOf(Next - 1);
				Shown = Passed > Shown ? Passed : Shown;
			}
			for (const int32 Done : {0, 3, 9})
			{
				const FString Where =
				    FString::Printf(TEXT("%s stage %d with %d sessions done"), Label(Path), Stages, Done);
				FMurimCultivationModel Model = Climber;
				Model.Train(Path, Done);
				const FMurimCultivationState Before = Model.GetState();
				const FMurimBreakthroughPreview Preview = Model.PreviewBreakthrough(Path);
				Expect(*this, Unchanged(Model, Before), Where + TEXT(", looking changes nothing"));
				Expect(*this, Preview.DemonstratedDepth == Shown, Where + TEXT(", the insight so far"));
				Expect(*this, !Preview.bInjured && !Preview.bTrialActive, Where + TEXT(", sound and idle"));
				Expect(*this, Preview.bAtThreshold == IsThreshold(Stages), Where + TEXT(", threshold"));
				if (bLastRealm)
				{
					ExpectInt(*this, Preview.Destination.StagesEntered, Stages, Where + TEXT(", destination"));
					ExpectInt(*this, Preview.MissingSessions, 0, Where + TEXT(", missing"));
					Expect(*this, Preview.RequiredDepth == EMurimDaoDepth::None, Where + TEXT(", no gate"));
					Expect(*this, !Preview.bHeavenlyTribulation, Where + TEXT(", no tribulation"));
				}
				else
				{
					const int32 Early = (Next - 1) * 4 + 1;
					ExpectInt(*this, Preview.Destination.StagesEntered, Early, Where + TEXT(", destination"));
					ExpectInt(*this, Preview.MissingSessions, (Early - Stages) * 10 - Done, Where + TEXT(", missing"));
					Expect(*this, Preview.RequiredDepth == GateOf(Next), Where + TEXT(", gate"));
					Expect(*this, Preview.bHeavenlyTribulation == (Next == 4 || Next == 7 || Next == 9),
					       Where + TEXT(", tribulation"));
				}
				ExpectRefused(*this, Model, Path, Where);
			}

			// With everything a trial could ask for, only the thresholds offer one
			FMurimCultivationModel Ready = Climber;
			Ready.RecordDemonstration(Path, EMurimDaoDepth::Unity);
			const int32 Trials = On(Ready, Path).TrialsBegun;
			Ready.Train(Path, 10);
			if (IsThreshold(Stages))
			{
				Expect(*this, Ready.PreviewBreakthrough(Path).CanBegin(), TEXT("A trained threshold offers its trial"));
			}
			else
			{
				ExpectRefused(*this, Ready, Path, TEXT("Away from a threshold with Unity"));
				ExpectInt(*this, StagesOf(Ready, Path), Stages < Summit ? Stages + 1 : Summit,
				          TEXT("The trained step opened without a trial"));
				ExpectInt(*this, On(Ready, Path).TrialsBegun, Trials, TEXT("No trial was counted"));
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-34: Rule 5. Every missing condition refuses the trial, costs nothing and shows in the preview.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationRefusalT34Test, "MurimCore.Cultivation.T_CORE_34_RefusalsCostNothing",
                                 MurimCultivationPathTest::Flags)

bool FMurimCultivationRefusalT34Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationPathTest;

	for (const EMurimCultivationPath Path : AllPaths)
	{
		FMurimCultivationModel Climber = NewCultivator();
		for (int32 Stages = 0; Stages < Summit; ++Stages)
		{
			const FString Where = FString::Printf(TEXT("%s stage %d"), Label(Path), Stages);
			const EMurimDaoDepth Gate = GateOf(Stages / 4 + 1);
			Climber.RecordDemonstration(Path, Gate);
			ExpectRefused(*this, Climber, Path, Where + TEXT(", untrained step"));

			FMurimCultivationModel Short = Climber;
			Short.Train(Path, 9);
			ExpectRefused(*this, Short, Path, Where + TEXT(", one session short"));

			// Below realm 9 the preview always speaks of the next realm and adds up the way there
			const int32 Next = (Stages + 3) / 4 + 1;
			const FMurimBreakthroughPreview Preview = Short.PreviewBreakthrough(Path);
			Expect(*this, Preview.bAtThreshold == IsThreshold(Stages), Where + TEXT(", threshold in the preview"));
			Expect(*this, !Preview.bInjured && !Preview.bTrialActive, Where + TEXT(", sound and idle"));
			if (Next <= 9)
			{
				const int32 Steps = (Next - 1) * 4 + 1 - Stages;
				ExpectInt(*this, Preview.Destination.StagesEntered, (Next - 1) * 4 + 1, Where + TEXT(", destination"));
				ExpectInt(*this, Preview.MissingSessions, Steps * 10 - 9, Where + TEXT(", missing"));
				Expect(*this, Preview.RequiredDepth == GateOf(Next), Where + TEXT(", depth in the preview"));
				Expect(*this, Preview.bHeavenlyTribulation == (Next == 4 || Next == 7 || Next == 9),
				       Where + TEXT(", heavenly tribulation"));
			}
			if (!Climb(*this, Climber, Path, Stages + 1))
			{
				break;
			}
		}
	}

	// The preview's verdict needs every condition at once
	FMurimBreakthroughPreview Ready;
	Ready.bAtThreshold = true;
	Ready.RequiredDepth = EMurimDaoDepth::Embodiment;
	Ready.DemonstratedDepth = EMurimDaoDepth::Embodiment;
	Expect(*this, Ready.CanBegin(), TEXT("Nothing is missing"));
	FMurimBreakthroughPreview Deeper = Ready;
	Deeper.DemonstratedDepth = EMurimDaoDepth::Unity;
	Expect(*this, Deeper.CanBegin(), TEXT("Deeper than asked"));
	FMurimBreakthroughPreview Below = Ready;
	Below.bAtThreshold = false;
	Expect(*this, !Below.CanBegin(), TEXT("Below Peak"));
	FMurimBreakthroughPreview Shallow = Ready;
	Shallow.DemonstratedDepth = EMurimDaoDepth::Understanding;
	Expect(*this, !Shallow.CanBegin(), TEXT("One depth short"));
	FMurimBreakthroughPreview Untaught = Ready;
	Untaught.MissingSessions = 1;
	Expect(*this, !Untaught.CanBegin(), TEXT("One session short"));
	FMurimBreakthroughPreview Hurt = Ready;
	Hurt.bInjured = true;
	Expect(*this, !Hurt.CanBegin(), TEXT("Injured"));
	FMurimBreakthroughPreview Busy = Ready;
	Busy.bTrialActive = true;
	Expect(*this, !Busy.CanBegin(), TEXT("Already in a trial"));
	FMurimBreakthroughPreview Spent = Ready;
	Spent.bTrialsSpent = true;
	Expect(*this, !Spent.CanBegin(), TEXT("No trials left"));
	return !HasAnyErrors();
}

// T-CORE-34: Rules 7, 8, 9 and 11, EC-1, C06. One trial from start to end at every threshold of every path.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationTrialT34Test, "MurimCore.Cultivation.T_CORE_34_OneTrialEndsOnce",
                                 MurimCultivationPathTest::Flags)

bool FMurimCultivationTrialT34Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationPathTest;

	for (const EMurimCultivationPath Path : AllPaths)
	{
		for (int32 Peak = 0; Peak < Summit; Peak += 4)
		{
			const FString Where = FString::Printf(TEXT("%s from stage %d"), Label(Path), Peak);
			FMurimCultivationModel Model = NewCultivator();
			for (const EMurimCultivationPath Other : AllPaths)
			{
				Climb(*this, Model, Other, Other == Path ? Peak : 2); // The others have something to lose
				Model.Train(Other, Other == Path ? 0 : 5);
			}
			Prepare(Model, Path);
			const FMurimCultivationState Ready = Model.GetState();
			Expect(*this, Model.PreviewBreakthrough(Path).CanBegin(), Where + TEXT(", ready"));
			Expect(*this, Unchanged(Model, Ready), Where + TEXT(", a preview commits to nothing"));

			const int32 Trial = Model.BeginBreakthrough(Path);
			Expect(*this, Trial != 0, Where + TEXT(", the trial begins"));
			ExpectInt(*this, Model.GetActiveTrial(Path), Trial, Where + TEXT(", the trial under way"));
			ExpectInt(*this, StagesOf(Model, Path), Peak, Where + TEXT(", beginning is not entering"));
			ExpectInt(*this, On(Model, Path).Effort, 10000, Where + TEXT(", beginning costs no training"));
			ExpectInt(*this, On(Model, Path).TrialsBegun, Ready.Paths[Idx(Path)].TrialsBegun + 1,
			          Where + TEXT(", one more trial"));
			Expect(*this, OthersUnchanged(Model, Ready, Path), Where + TEXT(", the others do not notice"));

			FMurimCultivationState Begun = Ready;
			Begun.Paths[Idx(Path)].bTrialActive = true;
			++Begun.Paths[Idx(Path)].TrialsBegun;
			Expect(*this, Unchanged(Model, Begun), Where + TEXT(", beginning changes nothing else"));

			// Under way: no training, no second start, no other number
			const FMurimCultivationState During = Model.GetState();
			const FMurimBreakthroughPreview Preview = Model.PreviewBreakthrough(Path);
			Expect(*this, Preview.bTrialActive && !Preview.CanBegin(), Where + TEXT(", the preview shows the trial"));
			ExpectInt(*this, Model.GetRemainingSessions(Path), 0, Where + TEXT(", nothing is due during a trial"));
			ExpectInt(*this, Model.Train(Path, 10), 0, Where + TEXT(", no training"));
			ExpectInt(*this, Model.BeginBreakthrough(Path), 0, Where + TEXT(", no second trial"));
			for (const EMurimTrialOutcome Outcome : AllOutcomes)
			{
				for (const int32 Wrong : {0, -1, Trial - 1, Trial + 1, -Trial, MinInt, MaxInt})
				{
					Expect(*this, !Model.ResolveBreakthrough(Path, Wrong, Outcome), Where + TEXT(", a wrong number"));
				}
				for (const EMurimCultivationPath Other : AllPaths)
				{
					if (Other != Path)
					{
						Expect(*this, !Model.ResolveBreakthrough(Other, Trial, Outcome), Where + TEXT(", wrong path"));
					}
				}
			}
			Expect(*this, Unchanged(Model, During), Where + TEXT(", refusals change nothing"));

			for (const EMurimTrialOutcome Outcome : AllOutcomes)
			{
				FMurimCultivationModel Ended = Model;
				Expect(*this, Ended.ResolveBreakthrough(Path, Trial, Outcome), Where + TEXT(", the trial ends"));
				const FMurimCultivationPathState After = On(Ended, Path);
				const bool bWon = Outcome == EMurimTrialOutcome::Success;
				ExpectInt(*this, After.StagesEntered, bWon ? Peak + 1 : Peak, Where + TEXT(", rank after"));
				ExpectInt(*this, After.Effort, bWon ? 0 : 10000, Where + TEXT(", sessions after"));
				ExpectInt(*this, After.TrialsBegun, Ready.Paths[Idx(Path)].TrialsBegun + 1, Where + TEXT(", count"));
				Expect(*this, After.DemonstratedDepth == Ready.Paths[Idx(Path)].DemonstratedDepth,
				       Where + TEXT(", the insight stays"));
				ExpectInt(*this, Ended.GetRemainingSessions(Path), bWon ? 10 : 0, Where + TEXT(", due after"));
				Expect(*this, Ended.IsInjured(Path) == (Outcome == EMurimTrialOutcome::Overstrain),
				       Where + TEXT(", only an overstrain injures"));
				ExpectInt(*this, Ended.GetActiveTrial(Path), 0, Where + TEXT(", nothing under way"));
				Expect(*this, OthersUnchanged(Ended, Ready, Path), Where + TEXT(", the others stay"));

				if (Outcome == EMurimTrialOutcome::Failure)
				{
					FMurimCultivationState Counted = Ready;
					++Counted.Paths[Idx(Path)].TrialsBegun;
					Expect(*this, Unchanged(Ended, Counted), Where + TEXT(", a failure leaves nothing but its number"));
				}
				Expect(*this, Ended.PreviewBreakthrough(Path).CanBegin() == (Outcome == EMurimTrialOutcome::Failure),
				       Where + TEXT(", only a plain failure can be tried again at once"));

				const FMurimCultivationState Final = Ended.GetState();
				for (const EMurimTrialOutcome Again : AllOutcomes)
				{
					Expect(*this, !Ended.ResolveBreakthrough(Path, Trial, Again), Where + TEXT(", ended twice"));
				}
				Expect(*this, Unchanged(Ended, Final), Where + TEXT(", a second end changes nothing"));
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-34: Rules 9 and 11. A new attempt needs no new sessions, and no number ever comes back.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationRetryT34Test, "MurimCore.Cultivation.T_CORE_34_ManyFailedAttempts",
                                 MurimCultivationPathTest::Flags)

bool FMurimCultivationRetryT34Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationPathTest;

	for (const EMurimCultivationPath Path : AllPaths)
	{
		FMurimCultivationModel Model = NewCultivator();
		Climb(*this, Model, Path, 12);
		ExpectInt(*this, Prepare(Model, Path), 10, TEXT("The only sessions of eleven attempts"));
		TArray<int32> Numbers;
		for (int32 Attempt = 0; Attempt < 10; ++Attempt)
		{
			const int32 Trial = Model.BeginBreakthrough(Path);
			Expect(*this, Trial != 0 && !Numbers.Contains(Trial), TEXT("Every trial has a number of its own"));
			for (const int32 Old : Numbers)
			{
				Expect(*this, !Model.ResolveBreakthrough(Path, Old, EMurimTrialOutcome::Success),
				       TEXT("An old number is refused during a later trial"));
			}
			ExpectInt(*this, Model.GetActiveTrial(Path), Trial, TEXT("The later trial goes on"));
			Numbers.Add(Trial);

			// A loaded game does not hand out old numbers either
			FMurimCultivationModel Loaded;
			Expect(*this, Loaded.RestoreState(Model.GetState()), TEXT("A trial under way can be saved"));
			Model = Loaded;
			Expect(*this, Model.ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Failure), TEXT("It fails"));

			ExpectInt(*this, StagesOf(Model, Path), 12, TEXT("A failure keeps Peak 3"));
			ExpectInt(*this, Model.Train(Path, 10), 0, TEXT("A new attempt needs no new sessions"));
		}
		Expect(*this, Model.ResolveBreakthrough(Path, Model.BeginBreakthrough(Path), EMurimTrialOutcome::Success),
		       TEXT("The eleventh succeeds"));
		ExpectInt(*this, StagesOf(Model, Path), 13, TEXT("Early 4 after ten failures"));
	}

	// Three trials at once stay three
	FMurimCultivationModel Model = NewCultivator();
	int32 Trials[3] = {};
	for (const EMurimCultivationPath Path : AllPaths)
	{
		Prepare(Model, Path);
		Trials[Idx(Path)] = Model.BeginBreakthrough(Path);
		Expect(*this, Trials[Idx(Path)] != 0, TEXT("A trial on one path leaves the others free"));
	}
	Model.ResolveBreakthrough(EMurimCultivationPath::Essence, Trials[1], EMurimTrialOutcome::Success);
	ExpectInt(*this, Model.GetActiveTrial(EMurimCultivationPath::Body), Trials[0], TEXT("Body's trial goes on"));
	ExpectInt(*this, Model.GetActiveTrial(EMurimCultivationPath::Essence), 0, TEXT("Essence's trial is over"));
	ExpectInt(*this, Model.GetActiveTrial(EMurimCultivationPath::Soul), Trials[2], TEXT("Soul's trial goes on"));
	ExpectInt(*this, Model.Train(EMurimCultivationPath::Essence, 10), 10,
	          TEXT("Essence trains on during the other trials"));
	Model.ResolveBreakthrough(EMurimCultivationPath::Soul, Trials[2], EMurimTrialOutcome::Failure);
	Model.ResolveBreakthrough(EMurimCultivationPath::Body, Trials[0], EMurimTrialOutcome::Success);
	ExpectInt(*this, StagesOf(Model, EMurimCultivationPath::Body), 1, TEXT("Body entered realm 1"));
	ExpectInt(*this, StagesOf(Model, EMurimCultivationPath::Essence), 2, TEXT("Essence reached Mid 1"));
	ExpectInt(*this, StagesOf(Model, EMurimCultivationPath::Soul), 0, TEXT("Soul is still untrained"));
	return !HasAnyErrors();
}

// T-CORE-34: Rules 7, 9 and 10, AC-004. Failing a thousand times in a row takes no rank, insight or session. Only the
// number of the trial rises, by one each time. An overstrain at the end still bars the path.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationFailuresT34Test,
                                 "MurimCore.Cultivation.T_CORE_34_FailingCostsNoProgress",
                                 MurimCultivationPathTest::Flags)

bool FMurimCultivationFailuresT34Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationPathTest;

	for (const EMurimCultivationPath Path : AllPaths)
	{
		FMurimCultivationModel Climber = NewCultivator();
		for (int32 Peak = 0; Peak < Summit; Peak += 4)
		{
			const FString Where = FString::Printf(TEXT("%s from stage %d"), Label(Path), Peak);
			Climb(*this, Climber, Path, Peak);
			Prepare(Climber, Path);
			FMurimCultivationModel Model = Climber;
			FMurimCultivationState Want = Model.GetState();
			FMurimCultivationPathState& Mine = Want.Paths[Idx(Path)];
			int32 Last = 0;
			for (int32 Attempt = 1; Attempt <= 1000 && !HasAnyErrors(); ++Attempt)
			{
				Expect(*this, Model.PreviewBreakthrough(Path).CanBegin(), Where + TEXT(", promised at once"));
				const int32 Trial = Model.BeginBreakthrough(Path);
				Expect(*this, Trial != 0 && (Attempt == 1 || Trial == Last + 1), Where + TEXT(", the next number"));
				Last = Trial;
				Expect(*this, Model.ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Failure),
				       Where + TEXT(", another failure"));
				++Mine.TrialsBegun;
				Expect(*this, Unchanged(Model, Want), Where + TEXT(", nothing but the count has moved"));
				ExpectInt(*this, Model.GetRemainingSessions(Path), 0, Where + TEXT(", no session is due"));
			}

			const int32 Trial = Model.BeginBreakthrough(Path);
			ExpectInt(*this, Trial, Last + 1, Where + TEXT(", one more number"));
			FMurimCultivationModel Won = Model;
			Expect(*this, Won.ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Success), Where + TEXT(", success"));
			ExpectInt(*this, StagesOf(Won, Path), Peak + 1, Where + TEXT(", Early after a thousand failures"));
			Expect(*this, Model.ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Overstrain),
			       Where + TEXT(", an overstrain"));
			ExpectInt(*this, On(Model, Path).Effort, 10000, Where + TEXT(", an overstrain keeps the sessions"));
			ExpectRefused(*this, Model, Path, Where + TEXT(", injured"));
		}
	}
	return !HasAnyErrors();
}

// T-CORE-35: C02, C03, AC-002, rule 6. Every path, every realm and every depth, with Unity shown on the other two.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationGatesT35Test, "MurimCore.Cultivation.T_CORE_35_EveryGateAndDepth",
                                 MurimCultivationPathTest::Flags)

bool FMurimCultivationGatesT35Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationPathTest;

	for (const EMurimCultivationPath Path : AllPaths)
	{
		// The depth the climb itself had to show before each realm
		EMurimDaoDepth Shown = EMurimDaoDepth::None;
		FMurimCultivationModel Climber = NewCultivator();
		for (const EMurimCultivationPath Other : AllPaths)
		{
			if (Other != Path)
			{
				Climber.RecordDemonstration(Other, EMurimDaoDepth::Unity);
			}
		}
		for (int32 Realm = 1; Realm <= 9; ++Realm)
		{
			Climb(*this, Climber, Path, (Realm - 1) * 4);
			Climber.Train(Path, 10);
			const EMurimDaoDepth Gate = GateOf(Realm);
			for (int32 Depth = 0; Depth <= 5; ++Depth)
			{
				const FString Where = FString::Printf(TEXT("%s realm %d depth %d"), Label(Path), Realm, Depth);
				const EMurimDaoDepth Offered = static_cast<EMurimDaoDepth>(Depth);
				const EMurimDaoDepth Deepest = Offered > Shown ? Offered : Shown;
				FMurimCultivationModel Model = Climber;
				Model.RecordDemonstration(Path, Offered);
				Expect(*this, Model.GetDemonstratedDepth(Path) == Deepest, Where + TEXT(", the deepest counts"));
				const FMurimBreakthroughPreview Preview = Model.PreviewBreakthrough(Path);
				Expect(*this, Preview.DemonstratedDepth == Deepest, Where + TEXT(", shown in the preview"));
				Expect(*this, Preview.RequiredDepth == Gate, Where + TEXT(", asked in the preview"));
				if (Deepest >= Gate)
				{
					Expect(*this, Preview.CanBegin(), Where + TEXT(", the gate is open"));
					const int32 Trial = Model.BeginBreakthrough(Path);
					Expect(*this, Trial != 0, Where + TEXT(", the trial begins"));
					Expect(*this, Model.ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Success),
					       Where + TEXT(", the trial succeeds"));
					ExpectInt(*this, StagesOf(Model, Path), (Realm - 1) * 4 + 1, Where + TEXT(", Early is entered"));
					Expect(*this, Model.GetDemonstratedDepth(Path) == Deepest, Where + TEXT(", no insight is granted"));
				}
				else
				{
					ExpectRefused(*this, Model, Path, Where);
				}
			}
			Shown = Gate > Shown ? Gate : Shown;
		}
	}

	for (int32 Realm = -1; Realm <= 11; ++Realm)
	{
		Expect(*this, MurimCultivation::GetRequiredDepth(Realm) == GateOf(Realm),
		       FString::Printf(TEXT("The gate of realm %d"), Realm));
	}
	return !HasAnyErrors();
}

// T-CORE-35: Rule 6, C03. A shallower demonstration never replaces a deeper one, and each path keeps its own.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationDepthsT35Test, "MurimCore.Cultivation.T_CORE_35_DeepestInsightStays",
                                 MurimCultivationPathTest::Flags)

bool FMurimCultivationDepthsT35Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationPathTest;

	for (const EMurimCultivationPath Path : AllPaths)
	{
		for (int32 First = 0; First <= 5; ++First)
		{
			for (int32 Second = 0; Second <= 5; ++Second)
			{
				FMurimCultivationModel Model;
				Model.RecordDemonstration(Path, static_cast<EMurimDaoDepth>(First));
				Model.RecordDemonstration(Path, static_cast<EMurimDaoDepth>(Second));
				ExpectInt(*this, static_cast<int32>(Model.GetDemonstratedDepth(Path)), First > Second ? First : Second,
				          TEXT("The deeper of two demonstrations"));
				ExpectInt(*this, StagesOf(Model, Path), 0, TEXT("Insight alone enters nothing"));
				for (const EMurimCultivationPath Other : AllPaths)
				{
					Expect(*this, Other == Path || On(Model, Other) == FMurimCultivationPathState{},
					       TEXT("A demonstration belongs to one path"));
				}
			}
		}
	}
	return !HasAnyErrors();
}

#endif
