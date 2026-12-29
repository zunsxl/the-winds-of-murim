#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Camera/MurimPlayerController.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Cultivation/MurimCultivationSaveGame.h"
#include "Cultivation/MurimCultivationSubsystem.h"
#include "Misc/AutomationTest.h"
#include "MurimCultivationModel.h"
#include "Tests/Runtime/MurimCultivationTestHelper.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"
#include <limits>

// Every expectation here comes from docs/specs/p2-2-cultivation-methods.md, its technical spec and the public headers.
namespace MurimCultivationMethodRuntimeTest
{
using namespace MurimCultivationRuntimeTest;

using ECultMethod = EMurimCultivationMethod;
using ECultCatalyst = EMurimEvolutionCatalyst;
using ECultGrade = EMurimMethodGrade;
using FCultState = FMurimCultivationState;

/** The catalog of rule 5, with the words that the commands take. */
struct FMethodRow
{
	ECultMethod Method;
	const TCHAR* Word;
	const TCHAR* Name;
	ECultPath Path;
	EMurimMethodStyle Style;
	ECultGrade Grade;
	const TCHAR* Trait;
};
const FMethodRow MethodRows[] = {
    {ECultMethod::RiverPoleLoadBreath, TEXT("riverpole"), TEXT("River-Pole Load Breath"), ECultPath::Body,
     EMurimMethodStyle::Orthodox, ECultGrade::Common, TEXT("")},
    {ECultMethod::BellowsIronInnerFurnace, TEXT("bellowsiron"), TEXT("Bellows-Iron Inner Furnace"), ECultPath::Body,
     EMurimMethodStyle::SelfReliant, ECultGrade::Common, TEXT("")},
    {ECultMethod::SaltScourBonePressure, TEXT("saltscour"), TEXT("Salt-Scour Bone Pressure"), ECultPath::Body,
     EMurimMethodStyle::Unorthodox, ECultGrade::Sect, TEXT("Brine-Hard Strike")},
    {ECultMethod::LanternSteadyingCurrent, TEXT("lantern"), TEXT("Lantern-Steadying Current"), ECultPath::Essence,
     EMurimMethodStyle::Orthodox, ECultGrade::Common, TEXT("")},
    {ECultMethod::SealedHearthCirculation, TEXT("sealedhearth"), TEXT("Sealed-Hearth Circulation"), ECultPath::Essence,
     EMurimMethodStyle::SelfReliant, ECultGrade::Sect, TEXT("Banked Ember")},
    {ECultMethod::UndertowSiphonVerse, TEXT("undertow"), TEXT("Undertow Siphon Verse"), ECultPath::Essence,
     EMurimMethodStyle::Unorthodox, ECultGrade::Sect, TEXT("Jagged Undertow")},
    {ECultMethod::BellThroughMarketListening, TEXT("bell"), TEXT("Bell-Through-Market Listening"), ECultPath::Soul,
     EMurimMethodStyle::Orthodox, ECultGrade::Common, TEXT("")},
    {ECultMethod::StoneAnchorMind, TEXT("stoneanchor"), TEXT("Stone-Anchor Mind"), ECultPath::Soul,
     EMurimMethodStyle::SelfReliant, ECultGrade::Sect, TEXT("Unmoved Stone")},
    {ECultMethod::SunkenChasmEchoWatch, TEXT("sunkenchasm"), TEXT("Sunken-Chasm Echo Watch"), ECultPath::Soul,
     EMurimMethodStyle::Unorthodox, ECultGrade::Sect, TEXT("Chasm-Sharp Edge")},
};

/** The command words of the catalysts, in the order of the enumeration. */
const TCHAR* const CatalystWords[] = {
    TEXT("waterfallstair"), TEXT("galepier"),       TEXT("freezethaw"),      TEXT("chasmfooting"), TEXT("loadpoints"),
    TEXT("rockfall"),       TEXT("tidalcurrents"),  TEXT("thermalspring"),   TEXT("reflections"),  TEXT("windshear"),
    TEXT("confluence"),     TEXT("upperstorms"),    TEXT("duskmarket"),      TEXT("woodmist"),     TEXT("abbeyechoes"),
    TEXT("quietvaults"),    TEXT("cityperception"), TEXT("tribulationcalm"),
};
static_assert(UE_ARRAY_COUNT(MethodRows) == MurimCultivation::MethodCount);
static_assert(UE_ARRAY_COUNT(CatalystWords) == MurimCultivation::CatalystCount);

FMurimKnownMethod& Known(FCultState& State, ECultMethod Method)
{
	return State.Methods[static_cast<int32>(Method) - 1];
}
bool& Met(FCultState& State, ECultCatalyst Catalyst)
{
	return State.bCatalystsMet[static_cast<int32>(Catalyst) - 1];
}
FMurimCultivationPathState On(const FCultRig& Rig, ECultPath Path)
{
	return Rig.Model().GetState().Paths[static_cast<int32>(Path)];
}

/** Learns a method and takes it up as the first of its path. */
bool Practice(FMurimCultivationModel& Model, ECultMethod Method)
{
	Model.LearnMethod(Method);
	return Model.BeginSwitch(Method);
}

/** Empties every reserve, whatever the method saves on a price. */
void SpendAll(FMurimCultivationModel& Model)
{
	for (const ECultPath Path : CultPaths)
	{
		const double Left = Model.GetReserve(Path);
		if (Left > 0.0)
		{
			Model.TrySpend(Path, Left * Left / Model.GetPrice(Path, Left));
		}
	}
}

/** Trains one path where the player stands, up to a rank in the first three realms. Returns the sessions used. */
int32 ClimbHere(const FCultRig& Rig, ECultPath Path, int32 Stages)
{
	int32 Used = 0;
	while (Rig.Model().GetRank(Path).StagesEntered < Stages)
	{
		const int32 Before = Rig.Model().GetRank(Path).StagesEntered;
		const bool bTrial = Rig.Model().GetRank(Path).IsAtThreshold();
		Used += Rig.Paths->Train(Path, 1000);
		if (bTrial)
		{
			Rig.Model().ResolveBreakthrough(Path, Rig.Model().BeginBreakthrough(Path), EMurimTrialOutcome::Success);
		}
		if (Rig.Model().GetRank(Path).StagesEntered != Before + 1)
		{
			return -1;
		}
	}
	return Used;
}

/**
 * Every new field at a value of its own. Body is in the middle of a switch with 14 hours to go, Essence of its second
 * evolution with 29, and Soul of an attunement with 3 of 4 sessions to go. Nobody has looked at the last 7 hours.
 */
bool SetMidst(FAutomationTestBase& Test, const FCultRig& Rig)
{
	Rig.Paths->StartNewSession();
	FMurimCultivationModel& Model = Rig.Model();
	bool bReady = Practice(Model, ECultMethod::SaltScourBonePressure) &&
	              Practice(Model, ECultMethod::LanternSteadyingCurrent) &&
	              Practice(Model, ECultMethod::BellThroughMarketListening);
	Model.LearnMethod(ECultMethod::RiverPoleLoadBreath);
	Model.LearnMethod(ECultMethod::StoneAnchorMind);
	for (const ECultCatalyst Catalyst : {ECultCatalyst::RedleafWaterfallStair, ECultCatalyst::ShuangjinTidalCurrents,
	                                     ECultCatalyst::PeachValeThermalSpring, ECultCatalyst::MirrorPoolsReflections,
	                                     ECultCatalyst::HeavensLockConfluence, ECultCatalyst::LanternWardDuskMarket})
	{
		Model.RecordCatalyst(Catalyst);
	}
	bReady &= CultClimb(Model, ECultPath::Body, 3) && CultClimb(Model, ECultPath::Essence, 13) &&
	          CultClimb(Model, ECultPath::Soul, 2) && Model.TrySpend(ECultPath::Essence, 100.0);

	bReady &= Model.BeginEvolution(ECultCatalyst::ShuangjinTidalCurrents);
	Rig.Paths->SetActivity(ECultDoing::MethodSeclusion, ECultPath::Essence);
	Rig.PassHours(24);
	bReady &= Rig.Model().BeginEvolution(ECultCatalyst::MirrorPoolsReflections);
	bReady &= Rig.Model().BeginSwitch(ECultMethod::StoneAnchorMind);
	Rig.Paths->SetActivity(ECultDoing::MethodSeclusion, ECultPath::Soul);
	Rig.PassHours(24);
	bReady &= Rig.Model().Train(ECultPath::Soul, 1) == 1 && Rig.Model().Train(ECultPath::Body, 2) == 2;
	bReady &= Rig.Model().BeginSwitch(ECultMethod::RiverPoleLoadBreath);
	Rig.Paths->SetActivity(ECultDoing::MethodSeclusion, ECultPath::Body);
	Rig.PassHours(10);
	Rig.Paths->SetActivity(ECultDoing::MethodSeclusion, ECultPath::Essence);
	Rig.PassHours(7);
	return Test.TestTrue(TEXT("Two changes and an attunement are under way"), bReady);
}

/** A sound state in the middle of everything, to break in one place at a time. */
bool GetMidst(FAutomationTestBase& Test, FCultState& OutState)
{
	FCultRig Rig;
	if (!Rig.IsReady(Test) || !SetMidst(Test, Rig))
	{
		return false;
	}
	OutState = Rig.Model().GetState();
	return true;
}

struct FStateCase
{
	const TCHAR* What;
	void (*Change)(FCultState&);
};

/** Counts the reports of condemned practice and keeps the last one. */
struct FWitness
{
	UMurimCultivationSubsystem* Paths;
	FDelegateHandle Handle;
	int32 Count = 0;
	ECultPath Path = ECultPath::Body;
	FMurimPublicStanding Standing;

	explicit FWitness(const FCultRig& Rig) : Paths(Rig.Paths)
	{
		Handle = Paths->OnPracticeWitnessed().AddLambda(
		    [this](ECultPath InPath, const FMurimPublicStanding& InStanding)
		    {
			    ++Count;
			    Path = InPath;
			    Standing = InStanding;
		    });
	}
	~FWitness()
	{
		Paths->OnPracticeWitnessed().Remove(Handle);
	}
	FWitness(const FWitness&) = delete;
	FWitness& operator=(const FWitness&) = delete;
};

/** A world run by the game mode, as a player starts it. */
struct FCultGame
{
	FMurimScopedTestWorld Scope;
	AMurimGameMode* Mode = nullptr;
	UMurimTimeWeatherSubsystem* Clock = nullptr;
	UMurimCultivationSubsystem* Paths = nullptr;

	FCultGame() : Scope(false, AMurimGameMode::StaticClass())
	{
		AMurimPlayerController* Controller = Scope.World ? Scope.World->SpawnActor<AMurimPlayerController>() : nullptr;
		if (!Controller)
		{
			return;
		}
		Controller->SetAsLocalPlayerController();
		Scope.World->InitializeActorsForPlay(FURL());
		Scope.World->BeginPlay();
		Mode = Scope.World->GetAuthGameMode<AMurimGameMode>();
		Clock = Scope.World->GetSubsystem<UMurimTimeWeatherSubsystem>();
		Paths = Scope.World->GetSubsystem<UMurimCultivationSubsystem>();
	}
};

/** The lines about one method: from the one with its name to the next one with the name of another. */
FString MethodLines(const FString& Printed, const FMethodRow& Row)
{
	TArray<FString> Lines;
	Printed.ParseIntoArrayLines(Lines);
	FString Found;
	bool bInside = false;
	for (const FString& Line : Lines)
	{
		for (const FMethodRow& Each : MethodRows)
		{
			if (Line.Contains(Each.Name))
			{
				bInside = Each.Method == Row.Method;
			}
		}
		if (bInside)
		{
			Found += Line + TEXT("\n");
		}
	}
	return Found;
}

/** Orthodox also stands in Unorthodox, so it only counts with its capital letter. */
bool SaysStyle(const FString& Text, EMurimMethodStyle Style)
{
	switch (Style)
	{
	case EMurimMethodStyle::Orthodox:
		return Text.Contains(TEXT("Orthodox"), ESearchCase::CaseSensitive);
	case EMurimMethodStyle::SelfReliant:
		return Text.Contains(TEXT("Self-Reliant"));
	default:
		return Text.Contains(TEXT("Unorthodox"));
	}
}

/** What a session is worth, as a multiple or in percent. */
bool SaysWorth(const FString& Text, double Worth)
{
	const FCultWords Words = {TEXT("worth"), TEXT("session"), TEXT("train"), TEXT("rate"), TEXT("attun")};
	return CultFindNumber(Text, Worth, Words) != INDEX_NONE ||
	       CultFindNumber(Text, 100.0 * Worth, Words, 0.51) != INDEX_NONE;
}

bool SaysHours(const FString& Text, double Hours)
{
	return CultFindNumber(Text, Hours, {TEXT("hour")}) != INDEX_NONE;
}

bool SaysMaterials(const FString& Text, double Measures)
{
	return CultFindNumber(Text, Measures, {TEXT("material"), TEXT("measure")}) != INDEX_NONE;
}
} // namespace MurimCultivationMethodRuntimeTest

// T-ENG-62, AC-029, EC-25: a switch, an evolution and an attunement go through a slot together and carry on the same.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationMidstT62Test, "Murim.Runtime.Cultivation.T_ENG_62_InTheMiddle",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationMidstT62Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodRuntimeTest;
	const FCultSlot Slot;
	FCultRig First;
	FCultRig Second;
	if (!First.IsReady(*this) || !Second.IsReady(*this) || !SetMidst(*this, First) || !CultStartFull(*this, Second))
	{
		return false;
	}
	// Nobody has read the model since the last hours, so the save itself has to count them.
	TestTrue(TEXT("It is saved"), First.Paths->SaveToSlot(Slot.Name));
	Second.Paths->SetActivity(ECultDoing::MethodSeclusion, ECultPath::Essence);
	Second.PassHours(30);
	TestTrue(TEXT("It is loaded in another world"), Second.Paths->LoadFromSlot(Slot.Name));
	FCultState Loaded = Second.Model().GetState();
	CultSame(*this, TEXT("Exactly the same state comes back"), Loaded, First.Model().GetState());
	TestTrue(TEXT("and goes on in a lull"), Second.Paths->GetActivity() == ECultDoing::Lull);

	const FMurimCultivationPathState& Body = Loaded.Paths[0];
	const FMurimCultivationPathState& Essence = Loaded.Paths[1];
	const FMurimCultivationPathState& Soul = Loaded.Paths[2];
	TestEqual(TEXT("The second schema"), Loaded.SchemaVersion, 2);
	TestTrue(TEXT("Body is on its way from one method to another"),
	         Body.Method == ECultMethod::SaltScourBonePressure && Body.NextMethod == ECultMethod::RiverPoleLoadBreath);
	TestEqual(TEXT("with 14 hours to go"), Body.ChangeHoursLeft, 14.0, CultNear);
	// 24 sessions to Late 1, of which 48 hours cleared 20, then 2 more, and 17 hours since.
	TestEqual(TEXT("and what the harsh method left"), Body.Stagnation, 58.0 - 170.0 / 24.0, CultNear);
	TestEqual(TEXT("in the Dao Heart too"), Loaded.DaoHeart, 87.0, CultNear);
	TestTrue(TEXT("Essence rehearses its catalyst"), Essence.Method == ECultMethod::LanternSteadyingCurrent &&
	                                                     Essence.NextMethod == ECultMethod::None &&
	                                                     Essence.NextCatalyst == ECultCatalyst::MirrorPoolsReflections);
	TestEqual(TEXT("with 29 hours to go"), Essence.ChangeHoursLeft, 29.0, CultNear);
	TestTrue(TEXT("Soul attunes to a new method"), Soul.Method == ECultMethod::StoneAnchorMind);
	TestEqual(TEXT("for 3 more sessions"), Soul.ReattunementLeft, 3);
	TestEqual(TEXT("of 4"), Soul.ReattunementSpan, 4);
	TestEqual(TEXT("after a first one at the floor"), Soul.Effort, 850);
	TestTrue(TEXT("The first evolution is kept"),
	         Known(Loaded, ECultMethod::LanternSteadyingCurrent).Absorbed[0] == ECultCatalyst::ShuangjinTidalCurrents);
	TestTrue(TEXT("and a method that was learned and never practiced"),
	         Known(Loaded, ECultMethod::RiverPoleLoadBreath).bKnown);
	TestFalse(TEXT("but none that was not"), Known(Loaded, ECultMethod::BellowsIronInnerFurnace).bKnown);
	TestTrue(TEXT("A catalyst that was met and not used"), Met(Loaded, ECultCatalyst::HeavensLockConfluence));
	TestFalse(TEXT("and none that was not met"), Met(Loaded, ECultCatalyst::RimePeakUpperStorms));

	First.Paths->SetActivity(ECultDoing::Lull);
	for (const FCultRig* Rig : {&First, &Second})
	{
		const FString Who = Rig == &First ? TEXT("Never saved: ") : TEXT("Loaded: ");
		Rig->Paths->SetActivity(ECultDoing::MethodSeclusion, ECultPath::Body);
		Rig->PassHours(13);
		Rig->PassTicks(1799);
		TestTrue(Who + TEXT("one tick short the old method stays"),
		         Rig->Model().GetMethod(ECultPath::Body) == ECultMethod::SaltScourBonePressure);
		Rig->PassTicks(1);
		TestTrue(Who + TEXT("then the switch is done"),
		         Rig->Model().GetMethod(ECultPath::Body) == ECultMethod::RiverPoleLoadBreath);
		TestEqual(Who + TEXT("and takes 4 sessions to attune"), Rig->Model().GetReattunementLeft(ECultPath::Body), 4);
		Rig->Paths->SetActivity(ECultDoing::MethodSeclusion, ECultPath::Essence);
		Rig->PassHours(29);
		TestTrue(Who + TEXT("the evolution is done"),
		         Rig->Model().GetMethodGrade(ECultMethod::LanternSteadyingCurrent) == ECultGrade::Grand);
		const TArray<FMurimMethodTrait> Traits = Rig->Model().GetMethodTraits(ECultMethod::LanternSteadyingCurrent);
		TestTrue(Who + TEXT("with the traits of both catalysts"),
		         Traits.Num() == 2 && FString(Traits[0].Name) == TEXT("Tide-Long Breath") &&
		             FString(Traits[1].Name) == TEXT("Still-Water Return"));
		TestFalse(Who + TEXT("Soul is not attuned yet"), Rig->Model().AreTraitsActive(ECultPath::Soul));
		TestEqual(Who + TEXT("Three sessions train"), Rig->Model().Train(ECultPath::Soul, 3), 3);
		TestTrue(Who + TEXT("and attune it"), Rig->Model().AreTraitsActive(ECultPath::Soul));
		TestEqual(Who + TEXT("rising evenly"), On(*Rig, ECultPath::Soul).Effort, 850 + 891 + 978 + 1064);
		TestEqual(Who + TEXT("The former method is remembered as attuned"),
		          Rig->Model().PreviewSwitch(ECultMethod::BellThroughMarketListening).ReattunementSessions, 1);
	}
	CultSame(*this, TEXT("The loaded state carries on like the one never saved"), Second.Model().GetState(),
	         First.Model().GetState(), 1e-9);
	return !HasAnyErrors();
}

// T-ENG-62, EC-25: saved at the first moment, after one tick or before the last, a change still takes 24 hours in all.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationMomentsT62Test, "Murim.Runtime.Cultivation.T_ENG_62_AtAnyMoment",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationMomentsT62Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodRuntimeTest;
	const FCultSlot Slot;
	FCultRig Rig;
	if (!Rig.IsReady(*this))
	{
		return false;
	}
	constexpr ECultPath Path = ECultPath::Essence;
	auto Reload = [this, &Rig, &Slot](const FString& Case)
	{
		const bool bSaved = Rig.Paths->SaveToSlot(Slot.Name);
		const FCultState Saved = Rig.Model().GetState();
		Rig.Paths->StartNewSession();
		TestTrue(Case + TEXT("saved and loaded"), bSaved && Rig.Paths->LoadFromSlot(Slot.Name));
		CultSame(*this, Case + TEXT("the same state"), Rig.Model().GetState(), Saved);
	};
	for (const bool bEvolution : {true, false})
	{
		for (const int32 Ticks : {0, 1, 17001, 43198})
		{
			const FString Case =
			    FString::Printf(TEXT("%s after %d ticks: "), bEvolution ? TEXT("Evolution") : TEXT("Switch"), Ticks);
			Rig.Paths->StartNewSession();
			Rig.Model().LearnMethod(ECultMethod::UndertowSiphonVerse);
			Rig.Model().RecordCatalyst(ECultCatalyst::PeachValeThermalSpring);
			const bool bReady = CultTakeUpMethods(Rig.Model()) && CultClimb(Rig.Model(), Path, 5) &&
			                    (bEvolution ? Rig.Model().BeginEvolution(ECultCatalyst::PeachValeThermalSpring)
			                                : Rig.Model().BeginSwitch(ECultMethod::UndertowSiphonVerse));
			if (!TestTrue(Case + TEXT("it begins"), bReady))
			{
				continue;
			}
			auto IsDone = [&Rig, bEvolution]
			{
				const ECultMethod Method = Rig.Model().GetMethod(Path);
				return bEvolution ? Method == ECultMethod::LanternSteadyingCurrent &&
				                        Rig.Model().GetMethodGrade(Method) == ECultGrade::Sect
				                  : Method == ECultMethod::UndertowSiphonVerse;
			};
			Rig.Paths->SetActivity(ECultDoing::MethodSeclusion, Path);
			Rig.PassTicks(Ticks);
			Reload(Case);
			Rig.PassHours(5);
			TestEqual(Case + TEXT("the lull after a load carries nothing on"),
			          Rig.Model().GetMethodChangeHoursLeft(Path), 24.0 - Ticks / CultTicksPerHour, CultNear);
			Rig.Paths->SetActivity(ECultDoing::MethodSeclusion, Path);
			Rig.PassTicks(43199 - Ticks);
			TestFalse(Case + TEXT("not done a tick too early"), IsDone());
			Rig.PassTicks(1);
			TestTrue(Case + TEXT("done after 24 hours in all"), IsDone());
			TestTrue(Case + TEXT("and nothing is left of it"), Rig.Model().GetMethodChangeHoursLeft(Path) == 0.0);
		}
	}

	// The worth of each session on the way is told by what is left to attune, so a wrong count would show.
	const int32 Efforts[] = {850, 891, 978, 1064};
	for (int32 Before = 0; Before < 4; ++Before)
	{
		const FString Case = FString::Printf(TEXT("Attunement after %d sessions: "), Before);
		Rig.Paths->StartNewSession();
		Rig.Model().LearnMethod(ECultMethod::SealedHearthCirculation);
		bool bReady = CultTakeUpMethods(Rig.Model()) && CultClimb(Rig.Model(), Path, 1) &&
		              Rig.Model().BeginSwitch(ECultMethod::SealedHearthCirculation);
		Rig.Paths->SetActivity(ECultDoing::MethodSeclusion, Path);
		Rig.PassHours(24);
		bReady &= Rig.Model().Train(Path, Before) == Before;
		TestTrue(Case + TEXT("it is under way"), bReady && Rig.Model().GetReattunementLeft(Path) == 4 - Before);
		Reload(Case);
		int32 Effort = On(Rig, Path).Effort;
		for (int32 Session = Before; Session < 4; ++Session)
		{
			Rig.Model().Train(Path, 1);
			Effort += Efforts[Session];
			TestEqual(Case + TEXT("the next session is worth its share"), On(Rig, Path).Effort, Effort);
		}
		TestTrue(Case + TEXT("and the method is attuned"), Rig.Model().AreTraitsActive(Path));
		Rig.Model().Train(Path, 1);
		TestEqual(Case + TEXT("and then worth its grade"), On(Rig, Path).Effort, Effort + 1150);
	}
	return !HasAnyErrors();
}

// T-ENG-62, EC-21: a change that waits for a trial is saved with it, waits on after the load and goes on afterwards.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationWaitingT62Test, "Murim.Runtime.Cultivation.T_ENG_62_BehindATrial",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationWaitingT62Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodRuntimeTest;
	const FCultSlot Slot;
	FCultRig Rig;
	if (!Rig.IsReady(*this))
	{
		return false;
	}
	constexpr ECultPath Path = ECultPath::Soul;
	bool bReady = CultTakeUpMethods(Rig.Model()) && CultClimb(Rig.Model(), Path, 8);
	Rig.Model().Train(Path, 10);
	Rig.Model().RecordCatalyst(ECultCatalyst::FoxgloveWoodMist);
	bReady &= Rig.Model().BeginEvolution(ECultCatalyst::FoxgloveWoodMist);
	Rig.Paths->SetActivity(ECultDoing::MethodSeclusion, Path);
	Rig.PassHours(5);
	const int32 Trial = Rig.Model().BeginBreakthrough(Path);
	if (!TestTrue(TEXT("A trial begins over an evolution"), bReady && Trial != 0))
	{
		return false;
	}
	const FCultState Saved = Rig.Model().GetState();
	TestTrue(TEXT("Both are saved"), Rig.Paths->SaveToSlot(Slot.Name));
	Rig.Paths->StartNewSession();
	TestTrue(TEXT("and loaded"), Rig.Paths->LoadFromSlot(Slot.Name));
	CultSame(*this, TEXT("as they were"), Rig.Model().GetState(), Saved);
	Rig.Paths->SetActivity(ECultDoing::MethodSeclusion, Path);
	Rig.PassHours(30);
	TestEqual(TEXT("During the trial no hour counts"), Rig.Model().GetMethodChangeHoursLeft(Path), 19.0, CultNear);
	TestTrue(TEXT("The trial succeeds"), Rig.Model().ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Success));
	Rig.PassHours(19);
	TestTrue(TEXT("and the evolution ends 19 hours later"),
	         Rig.Model().GetMethodGrade(ECultMethod::BellThroughMarketListening) == ECultGrade::Sect);
	return !HasAnyErrors();
}

// T-ENG-62, rules 18 and 34: what a harsh method left is saved after it was given up, even before it was ever attuned.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationResidueT62Test,
                                 "Murim.Runtime.Cultivation.T_ENG_62_ResidueOfAFormerMethod",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationResidueT62Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodRuntimeTest;
	const FCultSlot Slot;
	FCultRig Rig;
	if (!Rig.IsReady(*this))
	{
		return false;
	}
	constexpr ECultPath Body = ECultPath::Body;
	auto TurnTo = [&Rig](ECultMethod Method)
	{
		const bool bBegun = Rig.Model().BeginSwitch(Method);
		Rig.Paths->SetActivity(ECultDoing::MethodSeclusion, Body);
		Rig.PassHours(24);
		return bBegun && Rig.Model().GetMethod(Body) == Method;
	};
	for (const bool bAttuned : {true, false})
	{
		const FString Case = bAttuned ? TEXT("An attuned method: ") : TEXT("A method never attuned: ");
		Rig.Paths->StartNewSession();
		Rig.Model().LearnMethod(ECultMethod::SaltScourBonePressure);
		Rig.Model().LearnMethod(ECultMethod::RiverPoleLoadBreath);
		// Either it is the first, which is attuned at once, or it is left again after three of four sessions. Six
		// sessions leave 18 and three leave 9, of which the day of the switch clears 10 or all.
		const bool bReady = bAttuned ? Rig.Model().BeginSwitch(ECultMethod::SaltScourBonePressure) &&
		                                   Rig.Model().Train(Body, 6) == 6 && TurnTo(ECultMethod::RiverPoleLoadBreath)
		                             : Rig.Model().BeginSwitch(ECultMethod::RiverPoleLoadBreath) &&
		                                   TurnTo(ECultMethod::SaltScourBonePressure) &&
		                                   Rig.Model().Train(Body, 3) == 3 && TurnTo(ECultMethod::RiverPoleLoadBreath);
		TestTrue(Case + TEXT("it is given up"), bReady);
		TestEqual(Case + TEXT("its stagnation stays"), Rig.Model().GetStagnation(Body), bAttuned ? 8.0 : 0.0, CultNear);
		TestEqual(Case + TEXT("and the strain"), Rig.Model().GetDaoHeart(), bAttuned ? 97.0 : 98.5, CultNear);
		Rig.Model().Train(Body, 1); // attunes the present method again
		const FCultState Saved = Rig.Model().GetState();
		TestTrue(Case + TEXT("saved"), Rig.Paths->SaveToSlot(Slot.Name));
		Rig.Paths->StartNewSession();
		TestTrue(Case + TEXT("and loaded"), Rig.Paths->LoadFromSlot(Slot.Name));
		CultSame(*this, Case + TEXT("with all it left"), Rig.Model().GetState(), Saved);
	}
	return !HasAnyErrors();
}

// T-ENG-62, AC-029: amounts without a short form come back to the last bit, also the second time.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationExactT62Test, "Murim.Runtime.Cultivation.T_ENG_62_ExactAmounts",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationExactT62Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodRuntimeTest;
	const FCultSlot Slot;
	FCultRig Rig;
	if (!Rig.IsReady(*this))
	{
		return false;
	}
	// A harsh method on every path, so that each of them can have a residue.
	Rig.Model().LearnMethod(ECultMethod::RiverPoleLoadBreath);
	Rig.Model().RecordCatalyst(ECultCatalyst::MirrorPoolsReflections);
	const bool bReady = Practice(Rig.Model(), ECultMethod::SaltScourBonePressure) &&
	                    Practice(Rig.Model(), ECultMethod::UndertowSiphonVerse) &&
	                    Practice(Rig.Model(), ECultMethod::SunkenChasmEchoWatch) &&
	                    CultClimb(Rig.Model(), ECultPath::Body, 2) && CultClimb(Rig.Model(), ECultPath::Essence, 13) &&
	                    CultClimb(Rig.Model(), ECultPath::Soul, 1) &&
	                    Rig.Model().BeginSwitch(ECultMethod::RiverPoleLoadBreath) &&
	                    Rig.Model().BeginEvolution(ECultCatalyst::MirrorPoolsReflections);
	if (!TestTrue(TEXT("Two changes over three harsh methods"), bReady))
	{
		return false;
	}
	FCultState State = Rig.Model().GetState();
	State.Paths[0].ChangeHoursLeft = 24.0 / 7.0;
	State.Paths[1].ChangeHoursLeft = 36.0 / 7.0;
	State.Paths[0].Stagnation = 100.0 / 7.0;
	State.Paths[1].Stagnation = 200.0 / 7.0;
	State.Paths[2].Stagnation = 100.0;
	State.DaoHeart = 100.0 / 3.0;
	TestTrue(TEXT("The state is written"), Slot.Put(State));
	TestTrue(TEXT("and loaded"), Rig.Paths->LoadFromSlot(Slot.Name));
	CultSame(*this, TEXT("Exactly the same amounts"), Rig.Model().GetState(), State);
	TestTrue(TEXT("The subsystem saves it"), Rig.Paths->SaveToSlot(Slot.Name));
	Rig.Paths->StartNewSession();
	TestTrue(TEXT("and loads it"), Rig.Paths->LoadFromSlot(Slot.Name));
	CultSame(*this, TEXT("Exactly the same again"), Rig.Model().GetState(), State);
	return !HasAnyErrors();
}

// T-ENG-62: the save object keeps each method and catalyst in its own place, and any other number of them is refused.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationObjectT62Test, "Murim.Runtime.Cultivation.T_ENG_62_SaveObject",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationObjectT62Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodRuntimeTest;
	AllowRefusalLogs(*this);
	const FCultSlot Slot;
	FCultState State;
	FCultRig Rig;
	if (!Rig.IsReady(*this) || !GetMidst(*this, State))
	{
		return false;
	}
	UMurimCultivationSaveGame* Save = NewObject<UMurimCultivationSaveGame>();
	Save->Write(FCultState{});
	Save->Write(State);
	TestEqual(TEXT("The second schema"), Save->SchemaVersion, 2);
	if (!TestTrue(TEXT("Three paths, nine methods and eighteen catalysts after two writes"),
	              Save->Paths.Num() == 3 && Save->Methods.Num() == 9 && Save->CatalystsMet.Num() == 18))
	{
		return false;
	}
	for (int32 Index = 0; Index < 9; ++Index)
	{
		const FString Case = FString::Printf(TEXT("Method %d"), Index + 1);
		const FMurimKnownMethodSave& Method = Save->Methods[Index];
		TestTrue(Case + TEXT(" is known if it was"), Method.bKnown == State.Methods[Index].bKnown);
		TestTrue(Case + TEXT(" was attuned if it was"), Method.bAttunedBefore == State.Methods[Index].bAttunedBefore);
		TestEqual(Case + TEXT(" has room for three catalysts"), Method.Absorbed.Num(), 3);
	}
	const FMurimKnownMethodSave& Lantern = Save->Methods[3];
	TestTrue(TEXT("The fourth method has absorbed catalyst 7 first"),
	         Lantern.Absorbed.Num() == 3 && Lantern.Absorbed[0] == 7 && Lantern.Absorbed[1] == 0);
	for (int32 Index = 0; Index < 18; ++Index)
	{
		const bool bMet = Index == 0 || Index == 6 || Index == 7 || Index == 8 || Index == 10 || Index == 12;
		TestTrue(FString::Printf(TEXT("Catalyst %d is met or not"), Index + 1), Save->CatalystsMet[Index] == bMet);
	}
	TestTrue(TEXT("Body holds the numbers of both its methods"),
	         Save->Paths[0].Method == 3 && Save->Paths[0].NextMethod == 1 && Save->Paths[0].NextCatalyst == 0);
	TestTrue(TEXT("Essence that of its catalyst"), Save->Paths[1].Method == 4 && Save->Paths[1].NextCatalyst == 9);
	TestTrue(TEXT("Soul its attunement"), Save->Paths[2].ReattunementLeft == 3 && Save->Paths[2].ReattunementSpan == 4);
	FCultState Read;
	TestTrue(TEXT("It reads back"), Save->Read(Read));
	CultSame(*this, TEXT("as it was"), Read, State);

	if (!CultSetPresent(*this, Rig))
	{
		return false;
	}
	auto Refuses =
	    [this, &State, &Rig, &Slot](const FString& What, TFunctionRef<void(UMurimCultivationSaveGame&)> Break)
	{
		UMurimCultivationSaveGame* Broken = NewObject<UMurimCultivationSaveGame>();
		Broken->Write(State);
		Break(*Broken);
		FCultState Ignored;
		TestFalse(What + TEXT(" cannot be read"), Broken->Read(Ignored));
		TestTrue(What + TEXT(" is written"), Broken->WriteToSlot(Slot.Name));
		CultExpectRefusedLoad(*this, Rig, Slot.Name, What);
	};
	for (const int32 Count : {0, 1, 2, 4})
	{
		Refuses(FString::Printf(TEXT("A save with %d paths"), Count),
		        [Count](UMurimCultivationSaveGame& S) { S.Paths.SetNum(Count); });
	}
	for (const int32 Count : {0, 8, 10})
	{
		Refuses(FString::Printf(TEXT("A save with %d methods"), Count),
		        [Count](UMurimCultivationSaveGame& S)
		        {
			        S.Methods.SetNum(Count);
			        for (FMurimKnownMethodSave& Method : S.Methods)
			        {
				        Method.Absorbed.SetNum(3); // only the number of methods is wrong
			        }
		        });
	}
	for (const int32 Count : {0, 17, 19})
	{
		Refuses(FString::Printf(TEXT("A save with %d catalysts"), Count),
		        [Count](UMurimCultivationSaveGame& S) { S.CatalystsMet.SetNumZeroed(Count); });
	}
	for (const int32 Method : {0, 3, 8})
	{
		for (const int32 Count : {0, 2, 4})
		{
			Refuses(FString::Printf(TEXT("Method %d with %d places"), Method + 1, Count),
			        [Method, Count](UMurimCultivationSaveGame& S) { S.Methods[Method].Absorbed.SetNumZeroed(Count); });
		}
	}

	// Saves of the first schema, in the new shape and in their own, which had no methods.
	for (const bool bOldShape : {false, true})
	{
		UMurimCultivationSaveGame* Old = NewObject<UMurimCultivationSaveGame>();
		Old->Write(State);
		Old->SchemaVersion = 1;
		if (bOldShape)
		{
			Old->Methods.Reset();
			Old->CatalystsMet.Reset();
			Old->DaoHeart = 0.0;
			for (FMurimCultivationPathSave& Path : Old->Paths)
			{
				Path = FMurimCultivationPathSave{};
			}
		}
		TestTrue(TEXT("An old save is written"), Old->WriteToSlot(Slot.Name));
		CultExpectRefusedLoad(*this, Rig, Slot.Name,
		                      bOldShape ? TEXT("A save of the first schema")
		                                : TEXT("A new save that calls itself old"));
	}
	TestTrue(TEXT("The sound save is written"), Save->WriteToSlot(Slot.Name));
	TestTrue(TEXT("Control: and loads"), Rig.Paths->LoadFromSlot(Slot.Name));
	CultSame(*this, TEXT("as it was"), Rig.Model().GetState(), State);
	return !HasAnyErrors();
}

// T-ENG-62, rule 34: a state of methods that play cannot reach is refused whole and changes nothing.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationImpossibleT62Test,
                                 "Murim.Runtime.Cultivation.T_ENG_62_ImpossibleStates",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationImpossibleT62Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodRuntimeTest;
	AllowRefusalLogs(*this);
	const FCultSlot Slot;
	FCultState Sound;
	FCultRig Rig;
	if (!Rig.IsReady(*this) || !GetMidst(*this, Sound))
	{
		return false;
	}
	using FState = FCultState;
	constexpr double Endless = std::numeric_limits<double>::infinity();
	constexpr double NoNumber = std::numeric_limits<double>::quiet_NaN();

	// Some faults need more than one change. These are the same states without the fault, and they load.
	const FStateCase Controls[] = {
	    {TEXT("The state as it is"), [](FState&) {}},
	    {TEXT("Essence without its evolution"),
	     [](FState& S)
	     {
		     S.Paths[1].NextCatalyst = ECultCatalyst::None;
		     S.Paths[1].ChangeHoursLeft = 0.0;
	     }},
	    {TEXT("Essence with a second method"),
	     [](FState& S) { Known(S, ECultMethod::SealedHearthCirculation).bKnown = true; }},
	    {TEXT("Soul untrained with a method"),
	     [](FState& S)
	     {
		     S.Paths[2] = {};
		     S.Paths[2].Method = ECultMethod::BellThroughMarketListening;
	     }},
	    {TEXT("One more catalyst"), [](FState& S) { Met(S, ECultCatalyst::SnowmeltAbbeyEchoes) = true; }},
	};
	for (const FStateCase& Case : Controls)
	{
		FState State = Sound;
		Case.Change(State);
		TestTrue(TEXT("The sound state is written"), Slot.Put(State));
		TestTrue(FString(TEXT("Control: ")) + Case.What + TEXT(" loads"), Rig.Paths->LoadFromSlot(Slot.Name));
		CultSame(*this, Case.What, Rig.Model().GetState(), State);
	}
	if (!CultSetPresent(*this, Rig))
	{
		return false;
	}

	const FStateCase Faults[] = {
	    {TEXT("The first schema"), [](FState& S) { S.SchemaVersion = 1; }},
	    {TEXT("A method past the catalog"), [](FState& S) { S.Paths[2].Method = static_cast<ECultMethod>(10); }},
	    {TEXT("The last byte as a method"), [](FState& S) { S.Paths[2].Method = static_cast<ECultMethod>(255); }},
	    {TEXT("A switch to a method past the catalog"),
	     [](FState& S) { S.Paths[0].NextMethod = static_cast<ECultMethod>(10); }},
	    {TEXT("An evolution past the catalog"),
	     [](FState& S) { S.Paths[1].NextCatalyst = static_cast<ECultCatalyst>(19); }},
	    {TEXT("The last byte as a catalyst"),
	     [](FState& S) { S.Paths[1].NextCatalyst = static_cast<ECultCatalyst>(255); }},
	    {TEXT("An absorbed catalyst past the catalog"), [](FState& S)
	     { Known(S, ECultMethod::LanternSteadyingCurrent).Absorbed[0] = static_cast<ECultCatalyst>(19); }},
	    {TEXT("A rank without a method"),
	     [](FState& S)
	     {
		     S.Paths[1].Method = ECultMethod::None;
		     S.Paths[1].NextCatalyst = ECultCatalyst::None;
		     S.Paths[1].ChangeHoursLeft = 0.0;
	     }},
	    {TEXT("Training without a method"),
	     [](FState& S)
	     {
		     S.Paths[2] = {};
		     S.Paths[2].Effort = 1000;
	     }},
	    {TEXT("A method on the wrong path"), [](FState& S) { S.Paths[2].Method = ECultMethod::RiverPoleLoadBreath; }},
	    {TEXT("A practiced method that was never learned"),
	     [](FState& S) { S.Paths[2].Method = ECultMethod::SunkenChasmEchoWatch; }},
	    {TEXT("A catalyst of another path absorbed"), [](FState& S)
	     { Known(S, ECultMethod::LanternSteadyingCurrent).Absorbed[0] = ECultCatalyst::LanternWardDuskMarket; }},
	    {TEXT("A catalyst of another step absorbed"), [](FState& S)
	     { Known(S, ECultMethod::LanternSteadyingCurrent).Absorbed[0] = ECultCatalyst::HeavensLockConfluence; }},
	    {TEXT("A step that a method starting at Sect never took"),
	     [](FState& S) { Known(S, ECultMethod::StoneAnchorMind).Absorbed[0] = ECultCatalyst::LanternWardDuskMarket; }},
	    {TEXT("A step absorbed over a gap"),
	     [](FState& S)
	     {
		     S.Paths[1].NextCatalyst = ECultCatalyst::None;
		     S.Paths[1].ChangeHoursLeft = 0.0;
		     Known(S, ECultMethod::LanternSteadyingCurrent).Absorbed[0] = ECultCatalyst::None;
		     Known(S, ECultMethod::LanternSteadyingCurrent).Absorbed[1] = ECultCatalyst::MirrorPoolsReflections;
	     }},
	    {TEXT("An absorbed catalyst that was never met"),
	     [](FState& S) { Met(S, ECultCatalyst::ShuangjinTidalCurrents) = false; }},
	    {TEXT("A method that evolved on an untrained path"),
	     [](FState& S)
	     {
		     S.Paths[2] = {};
		     S.Paths[2].Method = ECultMethod::BellThroughMarketListening;
		     Known(S, ECultMethod::BellThroughMarketListening).Absorbed[0] = ECultCatalyst::LanternWardDuskMarket;
	     }},
	    {TEXT("A method that evolved and was never learned"), [](FState& S)
	     { Known(S, ECultMethod::BellowsIronInnerFurnace).Absorbed[0] = ECultCatalyst::RedleafWaterfallStair; }},
	    {TEXT("An attunement longer than it began"), [](FState& S) { S.Paths[2].ReattunementSpan = 2; }},
	    {TEXT("An attunement that never began"), [](FState& S) { S.Paths[2].ReattunementSpan = 0; }},
	    {TEXT("A negative attunement"), [](FState& S) { S.Paths[2].ReattunementLeft = -1; }},
	    {TEXT("An attunement without a former method"),
	     [](FState& S)
	     {
		     S.Paths[1].ReattunementLeft = 1;
		     S.Paths[1].ReattunementSpan = 4;
	     }},
	    {TEXT("A switch without hours"), [](FState& S) { S.Paths[0].ChangeHoursLeft = 0.0; }},
	    {TEXT("An evolution without hours"), [](FState& S) { S.Paths[1].ChangeHoursLeft = 0.0; }},
	    {TEXT("Hours without a change"), [](FState& S) { S.Paths[2].ChangeHoursLeft = 5.0; }},
	    {TEXT("Two changes on one path"),
	     [](FState& S)
	     {
		     Known(S, ECultMethod::SealedHearthCirculation).bKnown = true;
		     S.Paths[1].NextMethod = ECultMethod::SealedHearthCirculation;
	     }},
	    {TEXT("A switch to the practiced method"),
	     [](FState& S) { S.Paths[0].NextMethod = ECultMethod::SaltScourBonePressure; }},
	    {TEXT("A switch to a method that was never learned"),
	     [](FState& S) { S.Paths[0].NextMethod = ECultMethod::BellowsIronInnerFurnace; }},
	    {TEXT("A switch to a method of another path"),
	     [](FState& S) { S.Paths[0].NextMethod = ECultMethod::BellThroughMarketListening; }},
	    {TEXT("An evolution from another grade"),
	     [](FState& S) { S.Paths[1].NextCatalyst = ECultCatalyst::PeachValeThermalSpring; }},
	    {TEXT("An evolution by a catalyst never met"),
	     [](FState& S) { S.Paths[1].NextCatalyst = ECultCatalyst::CloudstepWindShear; }},
	    {TEXT("An evolution by a catalyst of another path"),
	     [](FState& S)
	     {
		     Met(S, ECultCatalyst::SnowmeltAbbeyEchoes) = true;
		     S.Paths[1].NextCatalyst = ECultCatalyst::SnowmeltAbbeyEchoes;
	     }},
	    {TEXT("A change with negative hours"), [](FState& S) { S.Paths[0].ChangeHoursLeft = -1.0; }},
	    {TEXT("A change whose hours are no number"), [](FState& S) { S.Paths[0].ChangeHoursLeft = NoNumber; }},
	    {TEXT("An endless change"), [](FState& S) { S.Paths[1].ChangeHoursLeft = Endless; }},
	    {TEXT("Stagnation below its scale"), [](FState& S) { S.Paths[0].Stagnation = -0.5; }},
	    {TEXT("Stagnation above its scale"), [](FState& S) { S.Paths[0].Stagnation = 100.5; }},
	    {TEXT("Stagnation that is no number"), [](FState& S) { S.Paths[0].Stagnation = NoNumber; }},
	    {TEXT("A Dao Heart below its scale"), [](FState& S) { S.DaoHeart = -0.5; }},
	    {TEXT("A Dao Heart above its scale"), [](FState& S) { S.DaoHeart = 100.5; }},
	    {TEXT("A Dao Heart that is no number"), [](FState& S) { S.DaoHeart = NoNumber; }},
	    {TEXT("Stagnation where no harsh method was learned"), [](FState& S) { S.Paths[1].Stagnation = 5.0; }},
	    {TEXT("A strained Dao Heart without any harsh method"),
	     [](FState& S)
	     {
		     S = CultPossibleState();
		     S.DaoHeart = 99.0;
	     }},
	};
	for (const FStateCase& Fault : Faults)
	{
		FState State = Sound;
		Fault.Change(State);
		TestTrue(TEXT("The faulty state is written"), Slot.Put(State));
		CultExpectRefusedLoad(*this, Rig, Slot.Name, Fault.What);
	}

	// Rule 35: too much of what is left is no fault. It is lowered to what the numbers allow.
	FState Lowered = Sound;
	Lowered.Paths[0].ChangeHoursLeft = 24.0;
	Lowered.Paths[1].ChangeHoursLeft = 36.0;
	Lowered.Paths[2].ReattunementLeft = 4;
	FState Long = Lowered;
	Long.Paths[0].ChangeHoursLeft = 500.0;
	Long.Paths[1].ChangeHoursLeft = 500.0;
	Long.Paths[2].ReattunementLeft = 90;
	Long.Paths[2].ReattunementSpan = 100;
	TestTrue(TEXT("The long changes are written"), Slot.Put(Long));
	TestTrue(TEXT("and loaded"), Rig.Paths->LoadFromSlot(Slot.Name));
	CultSame(*this, TEXT("at the present length"), Rig.Model().GetState(), Lowered);
	return !HasAnyErrors();
}

// T-ENG-63, AC-020: every session starts untrained, without a method, a catalyst or a residue of the one before.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationFreshT63Test, "Murim.Runtime.Cultivation.T_ENG_63_NewSession",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationFreshT63Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodRuntimeTest;
	const FCultGame Game;
	UMurimCultivationSubsystem* Paths = Game.Paths;
	if (!TestTrue(TEXT("Mode, clock and paths"), Game.Mode && Game.Clock && Paths))
	{
		return false;
	}
	Game.Mode->StartNewSession();
	auto ExpectFresh = [this, Paths](const FString& When)
	{
		const FMurimCultivationModel& Model = Paths->GetModel();
		CultSame(*this, When + TEXT("nothing is known, met or trained"), Model.GetState(), FCultState{});
		TestTrue(When + TEXT("the Dao Heart is whole"), Model.GetDaoHeart() == 100.0);
		TestTrue(When + TEXT("a lull"), Paths->GetActivity() == ECultDoing::Lull);
		TestTrue(When + TEXT("ordinary ground"), Paths->GetSurroundings() == ECultPlace::Ordinary);
		for (const FMethodRow& Row : MethodRows)
		{
			TestFalse(When + Row.Name + TEXT(" is not known"), Model.KnowsMethod(Row.Method));
		}
		for (const ECultPath Path : CultPaths)
		{
			TestTrue(When + TEXT("no method is practiced"), Model.GetMethod(Path) == ECultMethod::None);
			TestEqual(When + TEXT("and no session is taken"), Paths->Train(Path, 10), 0);
		}
		CultSame(*this, When + TEXT("Training without a method changes nothing"), Paths->GetModel().GetState(),
		         FCultState{});
	};
	ExpectFresh(TEXT("First session: "));

	Paths->GetModel().LearnMethod(ECultMethod::UndertowSiphonVerse);
	TestEqual(TEXT("A method that is only known takes no session"), Paths->Train(ECultPath::Essence, 10), 0);
	TestTrue(TEXT("It is taken up at once"), Paths->GetModel().BeginSwitch(ECultMethod::UndertowSiphonVerse));
	TestEqual(TEXT("without anything to attune"), Paths->GetModel().GetReattunementLeft(ECultPath::Essence), 0);
	TestEqual(TEXT("and trains"), Paths->Train(ECultPath::Essence, 5), 5);
	TestEqual(TEXT("on its own path only"), Paths->Train(ECultPath::Body, 5), 0);

	// Something of every kind for the next session to forget, and a seclusion on a path other than the usual one.
	Paths->GetModel().LearnMethod(ECultMethod::LanternSteadyingCurrent);
	Paths->GetModel().RecordCatalyst(ECultCatalyst::CitywidePerception);
	TestTrue(TEXT("A switch is under way"), Paths->GetModel().BeginSwitch(ECultMethod::LanternSteadyingCurrent));
	Paths->SetSurroundings(ECultPlace::Thin);
	Paths->SetActivity(ECultDoing::MethodSeclusion, ECultPath::Essence);
	Game.Clock->AdvanceTimeTicks(1800);
	TestTrue(TEXT("There is a residue"),
	         Paths->GetModel().GetDaoHeart() < 100.0 && Paths->GetModel().GetStagnation(ECultPath::Essence) > 0.0);
	Game.Mode->ReturnToTitle();
	Game.Mode->StartNewSession();
	ExpectFresh(TEXT("Next session: "));
	return !HasAnyErrors();
}

// T-ENG-63, rule 28: method seclusion carries on the change of one path, on the running clock and through Pass Time.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationSeclusionT63Test,
                                 "Murim.Runtime.Cultivation.T_ENG_63_MethodSeclusion",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationSeclusionT63Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodRuntimeTest;
	FCultRig Rig;
	if (!Rig.IsReady(*this))
	{
		return false;
	}
	/** Early 1 on every path with empty reserves, and a switch of 24 hours under way on Body and on Soul. */
	auto Begin = [this](const FCultRig& Which)
	{
		if (!CultStartEmpty(*this, Which))
		{
			return false;
		}
		Which.Model().LearnMethod(ECultMethod::BellowsIronInnerFurnace);
		Which.Model().LearnMethod(ECultMethod::StoneAnchorMind);
		return TestTrue(TEXT("Two switches begin"), Which.Model().BeginSwitch(ECultMethod::BellowsIronInnerFurnace) &&
		                                                Which.Model().BeginSwitch(ECultMethod::StoneAnchorMind));
	};
	auto ExpectHours = [this, &Rig](const TCHAR* What, double Body, double Soul)
	{
		TestEqual(FString(What) + TEXT(": Body"), Rig.Model().GetMethodChangeHoursLeft(ECultPath::Body), Body,
		          CultNear);
		TestEqual(FString(What) + TEXT(": Soul"), Rig.Model().GetMethodChangeHoursLeft(ECultPath::Soul), Soul,
		          CultNear);
	};
	if (!Begin(Rig))
	{
		return false;
	}
	for (const ECultDoing Doing : {ECultDoing::Combat, ECultDoing::Lull, ECultDoing::Rest, ECultDoing::Circulation,
	                               ECultDoing::Seclusion, ECultDoing::Rehabilitation, ECultDoing::Reflection})
	{
		Rig.Paths->SetActivity(Doing, ECultPath::Soul);
		Rig.PassHours(1);
	}
	ExpectHours(TEXT("No other activity carries a change on"), 24.0, 24.0);

	SpendAll(Rig.Model());
	Rig.Paths->SetActivity(ECultDoing::MethodSeclusion, ECultPath::Soul);
	TestTrue(TEXT("The activity is the one that was set"), Rig.Paths->GetActivity() == ECultDoing::MethodSeclusion);
	Rig.PassTicks(180);
	ExpectHours(TEXT("Six minutes for the soul"), 24.0, 23.9);
	TestEqual(TEXT("Blood Essence recovers as at rest"), Rig.Reserve(ECultPath::Body), 40.0, CultNear);
	TestEqual(TEXT("Essence does not"), Rig.Reserve(ECultPath::Essence), 0.0, CultNear);
	TestEqual(TEXT("nor does Soul Essence"), Rig.Reserve(ECultPath::Soul), 0.0, CultNear);

	const double Start = Rig.HoursOnClock();
	Rig.Play(180);
	const double Left = 23.9 - (Rig.HoursOnClock() - Start);
	TestTrue(TEXT("The clock runs in play"), Left < 23.8);
	ExpectHours(TEXT("Frames of play count"), 24.0, Left);
	Rig.Clock->SetPaused(true);
	Rig.Play(100);
	ExpectHours(TEXT("A paused clock does not"), 24.0, Left);
	Rig.Clock->SetPaused(false);

	// Nobody reads the model between the changes, so the subsystem alone has to keep the hours apart.
	Rig.PassHours(6);
	Rig.Paths->SetActivity(ECultDoing::MethodSeclusion);
	Rig.PassHours(23);
	Rig.Paths->SetActivity(ECultDoing::Combat);
	Rig.PassHours(30);
	ExpectHours(TEXT("Six hours for the soul, then 23 for the body when no path is named"), 1.0, Left - 6.0);
	TestTrue(TEXT("Until it is done the old method stays"),
	         Rig.Model().GetMethod(ECultPath::Body) == ECultMethod::RiverPoleLoadBreath);

	// EC-20: past the end the rest is rest under the new method, and no other change profits.
	SpendAll(Rig.Model());
	Rig.Paths->SetActivity(ECultDoing::MethodSeclusion, ECultPath::Body);
	Rig.PassTicks(1799);
	TestTrue(TEXT("One tick short"), Rig.Model().GetMethod(ECultPath::Body) == ECultMethod::RiverPoleLoadBreath);
	Rig.PassTicks(1);
	TestTrue(TEXT("The hour is up"), Rig.Model().GetMethod(ECultPath::Body) == ECultMethod::BellowsIronInnerFurnace);
	TestEqual(TEXT("and the new method has to be attuned"), Rig.Model().GetReattunementLeft(ECultPath::Body), 4);
	Rig.PassHours(10);
	ExpectHours(TEXT("Ten hours more"), 0.0, Left - 6.0);
	TestEqual(TEXT("attune nothing"), Rig.Model().GetReattunementLeft(ECultPath::Body), 4);
	TestTrue(TEXT("and leave the activity"), Rig.Paths->GetActivity() == ECultDoing::MethodSeclusion);

	// The same 30 hours tick by tick with somebody always looking, and in one piece with nobody.
	FCultRig Piece;
	if (!Piece.IsReady(*this) || !Begin(Rig) || !Begin(Piece))
	{
		return false;
	}
	for (const FCultRig* Each : {&Rig, &Piece})
	{
		Each->Paths->SetActivity(ECultDoing::MethodSeclusion, ECultPath::Soul);
	}
	for (int32 Tick = 0; Tick < 30 * 1800; ++Tick)
	{
		Rig.PassTicks(1);
		Rig.Model();
	}
	Piece.PassHours(30);
	TestTrue(TEXT("The soul has its new method"),
	         Rig.Model().GetMethod(ECultPath::Soul) == ECultMethod::StoneAnchorMind);
	CultSame(*this, TEXT("However the time is divided"), Rig.Model().GetState(), Piece.Model().GetState(), CultNear);

	// The same for an evolution.
	Rig.Paths->StartNewSession();
	Rig.Model().RecordCatalyst(ECultCatalyst::SaltwindGalePier);
	TestTrue(TEXT("An evolution begins"), CultTakeUpMethods(Rig.Model()) &&
	                                          CultClimb(Rig.Model(), ECultPath::Body, 5) &&
	                                          Rig.Model().BeginEvolution(ECultCatalyst::SaltwindGalePier));
	Rig.Paths->SetActivity(ECultDoing::MethodSeclusion, ECultPath::Body);
	Rig.PassTicks(43199);
	TestTrue(TEXT("A tick short of a day the grade stays"),
	         Rig.Model().GetMethodGrade(ECultMethod::RiverPoleLoadBreath) == ECultGrade::Common);
	Rig.PassTicks(1);
	TestTrue(TEXT("A day raises it"), Rig.Model().GetMethodGrade(ECultMethod::RiverPoleLoadBreath) == ECultGrade::Sect);
	return !HasAnyErrors();
}

// T-ENG-63, AC-027: reflection settles the Dao Heart and nothing else does. Stagnation clears whatever happens.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationReflectionT63Test, "Murim.Runtime.Cultivation.T_ENG_63_Reflection",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationReflectionT63Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodRuntimeTest;
	FCultRig Rig;
	if (!Rig.IsReady(*this))
	{
		return false;
	}
	constexpr ECultPath Body = ECultPath::Body;
	bool bReady = Practice(Rig.Model(), ECultMethod::SaltScourBonePressure) &&
	              Practice(Rig.Model(), ECultMethod::LanternSteadyingCurrent) &&
	              Practice(Rig.Model(), ECultMethod::BellThroughMarketListening) &&
	              CultClimb(Rig.Model(), ECultPath::Essence, 1) && CultClimb(Rig.Model(), ECultPath::Soul, 1);
	TestTrue(TEXT("Orthodox practice leaves nothing"),
	         Rig.Model().GetDaoHeart() == 100.0 && Rig.Model().GetStagnation(ECultPath::Essence) == 0.0);
	// Seven clear sessions of 1.438, then two more and six clouded ones of 1.222.
	bReady &= ClimbHere(Rig, Body, 2) == 15;
	if (!TestTrue(TEXT("Fifteen harsh sessions to Mid 1"), bReady))
	{
		return false;
	}
	double Heart = 92.5;
	double Residue = 45.0;
	auto Expect = [this, &Rig, &Heart, &Residue](const FString& What)
	{
		TestEqual(What + TEXT(": the Dao Heart"), Rig.Model().GetDaoHeart(), Heart, CultNear);
		TestEqual(What + TEXT(": stagnation"), Rig.Model().GetStagnation(Body), Residue, CultNear);
	};
	Expect(TEXT("After the sessions"));

	SpendAll(Rig.Model());
	Rig.Paths->SetActivity(ECultDoing::Reflection);
	TestTrue(TEXT("The activity is the one that was set"), Rig.Paths->GetActivity() == ECultDoing::Reflection);
	Rig.PassTicks(180);
	TestEqual(TEXT("Blood Essence recovers as at rest"), Rig.Reserve(Body), 40.0, CultNear);
	TestEqual(TEXT("Essence does not"), Rig.Reserve(ECultPath::Essence), 0.0, CultNear);
	TestEqual(TEXT("nor does Soul Essence"), Rig.Reserve(ECultPath::Soul), 0.0, CultNear);
	double Start = Rig.HoursOnClock();
	Rig.Play(180);
	const double Played = 0.1 + Rig.HoursOnClock() - Start;
	TestTrue(TEXT("The clock runs in play"), Played > 0.2);
	Heart += 5.0 * Played / 24.0;
	Residue -= 10.0 * Played / 24.0;
	Expect(TEXT("In play"));
	Rig.Clock->SetPaused(true);
	Rig.Play(100);
	Expect(TEXT("While paused"));
	Rig.Clock->SetPaused(false);
	Rig.PassHours(12);
	Heart += 2.5;
	Residue -= 5.0;
	Expect(TEXT("Half a day through Pass Time"));

	for (const ECultDoing Doing : {ECultDoing::Combat, ECultDoing::Lull, ECultDoing::Rest, ECultDoing::Circulation,
	                               ECultDoing::Seclusion, ECultDoing::Rehabilitation, ECultDoing::MethodSeclusion})
	{
		Rig.Paths->SetActivity(Doing);
		Rig.PassHours(6);
		Residue -= 2.5;
		Expect(FString::Printf(TEXT("Six hours of activity %d"), static_cast<int32>(Doing)));
	}
	Rig.Paths->SetActivity(ECultDoing::Reflection);
	Rig.PassHours(72);
	TestTrue(TEXT("A settled heart stops at 100"), Rig.Model().GetDaoHeart() == 100.0);
	TestTrue(TEXT("and stagnation at nothing"), Rig.Model().GetStagnation(Body) == 0.0);
	return !HasAnyErrors();
}

// T-ENG-63, rules 11 and 12: training and circulation feel the ground the player stands on, as the method lets them.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationGroundT63Test, "Murim.Runtime.Cultivation.T_ENG_63_PresentGround",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationGroundT63Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodRuntimeTest;
	FCultRig Rig;
	if (!Rig.IsReady(*this))
	{
		return false;
	}
	struct FExpected
	{
		ECultMethod Method;
		int32 Ordinary;
		int32 Favorable;
		int32 Thin;
	};
	const FExpected Table[] = {{ECultMethod::RiverPoleLoadBreath, 1000, 1100, 800},
	                           {ECultMethod::BellowsIronInnerFurnace, 1000, 1025, 950},
	                           {ECultMethod::SaltScourBonePressure, 1438, 1438, 1150},
	                           {ECultMethod::LanternSteadyingCurrent, 1000, 1100, 800},
	                           {ECultMethod::SealedHearthCirculation, 1150, 1179, 1093},
	                           {ECultMethod::UndertowSiphonVerse, 1438, 1438, 1150},
	                           {ECultMethod::BellThroughMarketListening, 1000, 1100, 800},
	                           {ECultMethod::StoneAnchorMind, 1150, 1179, 1093},
	                           {ECultMethod::SunkenChasmEchoWatch, 1438, 1438, 1150}};
	for (const FExpected& Row : Table)
	{
		const ECultPath Path = MethodRows[static_cast<int32>(Row.Method) - 1].Path;
		const TPair<ECultPlace, int32> Grounds[] = {
		    {ECultPlace::Ordinary, Row.Ordinary}, {ECultPlace::Favorable, Row.Favorable}, {ECultPlace::Thin, Row.Thin}};
		for (const TPair<ECultPlace, int32>& Ground : Grounds)
		{
			const FString Case = FString::Printf(TEXT("Method %d on ground %d: "), static_cast<int32>(Row.Method),
			                                     static_cast<int32>(Ground.Key));
			Rig.Paths->StartNewSession();
			Practice(Rig.Model(), Row.Method);
			Rig.Paths->SetSurroundings(Ground.Key);
			TestEqual(Case + TEXT("one session is taken"), Rig.Paths->Train(Path, 1), 1);
			TestEqual(Case + TEXT("and worth"), On(Rig, Path).Effort, Ground.Value);
			TestTrue(Case + TEXT("The ground stays"), Rig.Paths->GetSurroundings() == Ground.Key);
		}
	}

	// A whole step, and the ground changing in the middle of one.
	const TPair<ECultPlace, int32> Steps[] = {
	    {ECultPlace::Ordinary, 10}, {ECultPlace::Favorable, 10}, {ECultPlace::Thin, 13}};
	for (const TPair<ECultPlace, int32>& Step : Steps)
	{
		Rig.Paths->StartNewSession();
		CultTakeUpMethods(Rig.Model());
		Rig.Paths->SetSurroundings(Step.Key);
		TestEqual(TEXT("A step takes what the ground asks"), Rig.Paths->Train(ECultPath::Soul, 100), Step.Value);
	}
	Rig.Paths->StartNewSession();
	CultTakeUpMethods(Rig.Model());
	Rig.Paths->SetSurroundings(ECultPlace::Thin);
	Rig.Paths->Train(ECultPath::Essence, 2);
	Rig.Paths->SetSurroundings(ECultPlace::Favorable);
	Rig.Paths->Train(ECultPath::Essence, 3);
	Rig.Paths->SetSurroundings(ECultPlace::Ordinary);
	Rig.Paths->Train(ECultPath::Essence, 1);
	TestEqual(TEXT("Each session counts where it was held"), On(Rig, ECultPath::Essence).Effort,
	          2 * 800 + 3 * 1100 + 1000);

	// Time that nobody has looked at has cleared the stagnation before the next session is judged.
	Rig.Paths->StartNewSession();
	TestTrue(TEXT("Mid 1 by a harsh method"),
	         Practice(Rig.Model(), ECultMethod::SaltScourBonePressure) && ClimbHere(Rig, ECultPath::Body, 2) == 15 &&
	             Rig.Model().GetStagnationBand(ECultPath::Body) == EMurimStagnation::Clouded);
	const int32 Before = On(Rig, ECultPath::Body).Effort;
	Rig.PassHours(60);
	Rig.Paths->Train(ECultPath::Body, 1);
	TestEqual(TEXT("Two and a half days later a session is worth all of itself again"),
	          On(Rig, ECultPath::Body).Effort - Before, 1438);

	// Circulation on thin ground: 16 hours to full, or 8 over seven eighths for a furnace of one's own.
	const TPair<ECultMethod, double> Fills[] = {{ECultMethod::LanternSteadyingCurrent, 25.0},
	                                            {ECultMethod::SealedHearthCirculation, 43.75},
	                                            {ECultMethod::UndertowSiphonVerse, 25.0}};
	for (const TPair<ECultMethod, double>& Row : Fills)
	{
		const FString Case = FString::Printf(TEXT("Method %d: "), static_cast<int32>(Row.Key));
		Rig.Paths->StartNewSession();
		const bool bReady = Practice(Rig.Model(), Row.Key) && ClimbHere(Rig, ECultPath::Essence, 1) > 0;
		SpendAll(Rig.Model());
		Rig.Paths->SetActivity(ECultDoing::Circulation);
		Rig.Paths->SetSurroundings(ECultPlace::Thin);
		TestTrue(Case + TEXT("Early 1 and empty on thin ground"),
		         bReady && Rig.Reserve(ECultPath::Essence) == 0.0 && Rig.Paths->GetSurroundings() == ECultPlace::Thin);
		Rig.PassHours(4);
		TestEqual(Case + TEXT("four hours of circulation there"), Rig.Reserve(ECultPath::Essence), Row.Value, CultNear);
	}
	return !HasAnyErrors();
}

// T-ENG-63, AC-028: a witness makes of a method what its style deserves, and only a condemned one is announced.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationWitnessT63Test,
                                 "Murim.Runtime.Cultivation.T_ENG_63_WitnessedPractice",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationWitnessT63Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodRuntimeTest;
	FCultRig Rig;
	if (!Rig.IsReady(*this))
	{
		return false;
	}
	FWitness Heard(Rig);
	auto IsHarmless = [](const FMurimPublicStanding& Standing)
	{
		return Standing.YamenHeat == 0.0 && Standing.SectHostility == 0.0 &&
		       Standing.WorstResidentHarm == EMurimResidentHarm::None;
	};
	for (const ECultPath Path : CultPaths)
	{
		TestTrue(TEXT("Without a method there is nothing to see"),
		         IsHarmless(Rig.Paths->ReportWitnessedPractice(Path)));
	}
	for (const FMethodRow& Row : MethodRows)
	{
		Rig.Model().LearnMethod(Row.Method);
	}
	for (const ECultPath Path : CultPaths)
	{
		TestTrue(TEXT("nor when methods are only known"), IsHarmless(Rig.Paths->ReportWitnessedPractice(Path)));
	}
	TestEqual(TEXT("and nothing is announced"), Heard.Count, 0);

	for (const FMethodRow& Row : MethodRows)
	{
		const FString Case = FString(Row.Name) + TEXT(": ");
		Rig.Paths->StartNewSession();
		Practice(Rig.Model(), Row.Method);
		Heard.Count = 0;
		Rig.Paths->Train(Row.Path, 3);
		TestEqual(Case + TEXT("practice without a witness is not announced"), Heard.Count, 0);
		const FCultState Before = Rig.Model().GetState();
		const FMurimPublicStanding Standing = Rig.Paths->ReportWitnessedPractice(Row.Path);
		CultSame(*this, Case + TEXT("a report changes no progress"), Rig.Model().GetState(), Before);
		if (Row.Style != EMurimMethodStyle::Unorthodox)
		{
			TestTrue(Case + TEXT("its regard"),
			         Standing.Regard == (Row.Style == EMurimMethodStyle::Orthodox ? EMurimPublicRegard::Respected
			                                                                      : EMurimPublicRegard::Tolerated));
			TestTrue(Case + TEXT("no heat, hostility or harm"), IsHarmless(Standing));
			TestEqual(Case + TEXT("and no announcement"), Heard.Count, 0);
			continue;
		}
		TestTrue(Case + TEXT("it is condemned"), Standing.Regard == EMurimPublicRegard::Condemned);
		TestTrue(Case + TEXT("with heat and hostility of 10"),
		         Standing.YamenHeat == 10.0 && Standing.SectHostility == 10.0);
		TestTrue(Case + TEXT("and residents recover"), Standing.WorstResidentHarm == EMurimResidentHarm::Incapacitated);
		TestEqual(Case + TEXT("it is announced once"), Heard.Count, 1);
		TestTrue(Case + TEXT("for its path"), Heard.Path == Row.Path);
		TestTrue(Case + TEXT("with the same standing"),
		         Heard.Standing.Regard == EMurimPublicRegard::Condemned && Heard.Standing.YamenHeat == 10.0 &&
		             Heard.Standing.SectHostility == 10.0 &&
		             Heard.Standing.WorstResidentHarm == EMurimResidentHarm::Incapacitated);
		for (const ECultPath Other : CultPaths)
		{
			if (Other != Row.Path)
			{
				TestTrue(Case + TEXT("the other paths are not blamed"),
				         IsHarmless(Rig.Paths->ReportWitnessedPractice(Other)));
			}
		}
		TestEqual(Case + TEXT("nor announced"), Heard.Count, 1);
		const FMurimPublicStanding Again = Rig.Paths->ReportWitnessedPractice(Row.Path);
		TestTrue(Case + TEXT("Every sighting costs the same"),
		         Heard.Count == 2 && Again.YamenHeat == 10.0 && Again.SectHostility == 10.0);
	}

	// While a switch is under way the old method is still the one that is seen. The hours count before the report.
	Rig.Paths->StartNewSession();
	Rig.Model().LearnMethod(ECultMethod::RiverPoleLoadBreath);
	TestTrue(TEXT("A switch away from a condemned method"),
	         Practice(Rig.Model(), ECultMethod::SaltScourBonePressure) &&
	             Rig.Model().BeginSwitch(ECultMethod::RiverPoleLoadBreath));
	Rig.Paths->SetActivity(ECultDoing::MethodSeclusion, ECultPath::Body);
	Heard.Count = 0;
	Rig.PassHours(23);
	TestTrue(TEXT("An hour before the end it is still condemned"),
	         Rig.Paths->ReportWitnessedPractice(ECultPath::Body).Regard == EMurimPublicRegard::Condemned);
	TestEqual(TEXT("and announced"), Heard.Count, 1);
	Rig.PassHours(1);
	TestTrue(TEXT("Then the new one is respected"),
	         Rig.Paths->ReportWitnessedPractice(ECultPath::Body).Regard == EMurimPublicRegard::Respected);
	TestEqual(TEXT("without an announcement"), Heard.Count, 1);
	return !HasAnyErrors();
}

// T-ENG-64: Learn, Meet and Methods. Each word names its own method or catalyst, in any letter case.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationLearnT64Test, "Murim.Runtime.Cultivation.T_ENG_64_LearnAndMeet",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationLearnT64Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodRuntimeTest;
	FCultRig Rig;
	FCultRig Other;
	if (!Rig.IsReady(*this) || !Other.IsReady(*this))
	{
		return false;
	}
	auto Run = [this, &Rig](const FString& Rest) { return CultRun(*this, Rig, Rest); };
	FString Printed = Run(TEXT("Methods"));
	for (const FMethodRow& Row : MethodRows)
	{
		TestFalse(TEXT("No method is claimed at first: ") + Printed, Printed.Contains(Row.Name));
	}
	TestTrue(TEXT("The Dao Heart is whole: ") + Printed, CultFindNumber(Printed, 100.0, {TEXT("heart")}) != INDEX_NONE);

	FCultState Expected;
	for (const FMethodRow& Row : MethodRows)
	{
		const FString Word = FString(Row.Word);
		Printed = Run(TEXT("Learn ") + (static_cast<int32>(Row.Method) % 2 == 0 ? Word.ToUpper() : Word));
		TestFalse(Word + TEXT(" is answered"), Printed.IsEmpty());
		Known(Expected, Row.Method).bKnown = true;
		CultSame(*this, TEXT("Learn ") + Word + TEXT(" teaches that method and no more"), Rig.Model().GetState(),
		         Expected);
		Printed = Run(TEXT("Methods"));
		const FString Lines = MethodLines(Printed, Row);
		TestTrue(TEXT("Methods prints it with its style: ") + Printed, SaysStyle(Lines, Row.Style));
		TestTrue(TEXT("and its grade: ") + Lines, Lines.Contains(MurimCultivation::GetGradeName(Row.Grade)));
		TestTrue(TEXT("and its trait: ") + Lines, FCString::Strlen(Row.Trait) == 0 || Lines.Contains(Row.Trait));
		for (const FMethodRow& Later : MethodRows)
		{
			TestTrue(TEXT("Methods prints what is known and no more: ") + Printed,
			         Printed.Contains(Later.Name) == Rig.Model().KnowsMethod(Later.Method));
		}
	}
	Run(TEXT("Learn bell"));
	CultSame(*this, TEXT("Learning again changes nothing"), Rig.Model().GetState(), Expected);

	for (int32 Index = 0; Index < MurimCultivation::CatalystCount; ++Index)
	{
		const FString Word = CatalystWords[Index];
		const ECultCatalyst Catalyst = static_cast<ECultCatalyst>(Index + 1);
		const FMurimCatalystEntry* Entry = MurimCultivation::FindCatalyst(Catalyst);
		if (!TestNotNull(TEXT("The catalog has it"), Entry))
		{
			return false;
		}
		const FCultWords Names = {CatalystWords[Index], Entry->Experience, Entry->Trait.Name};
		TestFalse(Word + TEXT(" is not claimed before"), CultSays(Run(TEXT("Methods")), Names));
		TestFalse(Word + TEXT(" is answered"), Run(TEXT("Meet ") + (Index % 2 == 0 ? Word.ToUpper() : Word)).IsEmpty());
		Met(Expected, Catalyst) = true;
		CultSame(*this, TEXT("Meet ") + Word + TEXT(" records that catalyst and no more"), Rig.Model().GetState(),
		         Expected);
		Printed = Run(TEXT("Methods"));
		TestTrue(TEXT("Methods prints ") + Word + TEXT(": ") + Printed, CultSays(Printed, Names));
	}

	// An evolved method shows its new grade and trait, and a strained heart its number.
	TestTrue(TEXT("Two methods in use"), Rig.Model().BeginSwitch(ECultMethod::SunkenChasmEchoWatch) &&
	                                         Rig.Model().BeginSwitch(ECultMethod::RiverPoleLoadBreath) &&
	                                         CultClimb(Rig.Model(), ECultPath::Body, 5) &&
	                                         Rig.Model().BeginEvolution(ECultCatalyst::RedleafWaterfallStair));
	Rig.Paths->SetActivity(ECultDoing::MethodSeclusion, ECultPath::Body);
	Rig.PassHours(24);
	Rig.Model().Train(ECultPath::Soul, 5);
	const FCultState Before = Rig.Model().GetState();
	Printed = Run(TEXT("Methods"));
	const FString Lines = MethodLines(Printed, MethodRows[0]);
	TestTrue(TEXT("The new grade and trait stand with the method: ") + Printed,
	         Lines.Contains(TEXT("Sect")) && Lines.Contains(TEXT("Unhurried Load")));
	TestTrue(TEXT("The Dao Heart is 97.5: ") + Printed, CultFindNumber(Printed, 97.5, {TEXT("heart")}) != INDEX_NONE);
	CultSame(*this, TEXT("Methods changes nothing"), Rig.Model().GetState(), Before);
	CultSame(*this, TEXT("The other world is untouched"), Other.Model().GetState(), FCultState{});
	return !HasAnyErrors();
}

// T-ENG-64: Switch prints what is coming and begins it, or prints what is missing. Abandon gives it up.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationSwitchT64Test, "Murim.Runtime.Cultivation.T_ENG_64_SwitchAndAbandon",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationSwitchT64Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodRuntimeTest;
	FCultRig Rig;
	if (!Rig.IsReady(*this))
	{
		return false;
	}
	auto Run = [this, &Rig](const FString& Rest) { return CultRun(*this, Rig, Rest); };
	TArray<FString> Refusals;
	auto Refuses = [this, &Rig, &Run, &Refusals](const FString& Rest, const FCultWords& Reason)
	{
		const FCultState Before = Rig.Model().GetState();
		const FString Printed = Run(Rest);
		CultSame(*this, Rest + TEXT(" is refused and changes nothing"), Rig.Model().GetState(), Before);
		TestTrue(Rest + TEXT(" prints what is missing: ") + Printed, CultSays(Printed, Reason));
		for (const FString& Earlier : Refusals)
		{
			TestTrue(TEXT("Each reason reads differently: ") + Printed, Printed != Earlier);
		}
		Refusals.Add(Printed);
	};

	Refuses(TEXT("Switch riverpole"), {TEXT("learn"), TEXT("know")});
	Run(TEXT("Learn riverpole"));
	Run(TEXT("Switch RIVERPOLE"));
	TestTrue(TEXT("The first method is taken up at once"),
	         Rig.Model().GetMethod(ECultPath::Body) == ECultMethod::RiverPoleLoadBreath &&
	             Rig.Model().GetMethodChangeHoursLeft(ECultPath::Body) == 0.0);
	Refuses(TEXT("Switch riverpole"), {TEXT("already"), TEXT("practic")});

	// In realm 4 a switch takes 48 hours.
	Run(TEXT("Learn bellowsiron"));
	Run(TEXT("Learn saltscour"));
	if (!TestTrue(TEXT("Early 4"), CultClimb(Rig.Model(), ECultPath::Body, 13)))
	{
		return false;
	}
	FString Printed = Run(TEXT("Switch bellowsiron"));
	TestTrue(TEXT("The switch is under way"),
	         On(Rig, ECultPath::Body).NextMethod == ECultMethod::BellowsIronInnerFurnace &&
	             On(Rig, ECultPath::Body).Method == ECultMethod::RiverPoleLoadBreath);
	TestEqual(TEXT("for 48 hours"), Rig.Model().GetMethodChangeHoursLeft(ECultPath::Body), 48.0, CultNear);
	TestTrue(TEXT("The preview names the method and grade: ") + Printed,
	         Printed.Contains(TEXT("Bellows-Iron Inner Furnace")) && Printed.Contains(TEXT("Common")));
	TestTrue(TEXT("the hours: ") + Printed, SaysHours(Printed, 48.0));
	TestTrue(TEXT("the sessions: ") + Printed, CultFindNumber(Printed, 4.0, {TEXT("session")}) != INDEX_NONE);
	TestTrue(TEXT("the first and the attuned worth: ") + Printed, SaysWorth(Printed, 0.85) && SaysWorth(Printed, 1.0));
	TestTrue(TEXT("and the materials: ") + Printed, SaysMaterials(Printed, 7.5));
	Refuses(TEXT("Switch saltscour"), {TEXT("under way"), TEXT("underway"), TEXT("already"), TEXT("in progress")});

	Rig.Paths->SetActivity(ECultDoing::MethodSeclusion, ECultPath::Body);
	Rig.PassHours(10);
	FCultState Expected = Rig.Model().GetState();
	Expected.Paths[0].NextMethod = ECultMethod::None;
	Expected.Paths[0].ChangeHoursLeft = 0.0;
	const FString GivenUp = Run(TEXT("Abandon BODY"));
	CultSame(*this, TEXT("Abandon loses the change and nothing else"), Rig.Model().GetState(), Expected);
	const FString Nothing = Run(TEXT("Abandon body"));
	CultSame(*this, TEXT("A second one changes nothing"), Rig.Model().GetState(), Expected);
	TestTrue(TEXT("and says that there is none: ") + GivenUp + Nothing,
	         !GivenUp.IsEmpty() && GivenUp != Nothing &&
	             CultSays(Nothing, {TEXT("no "), TEXT("not"), TEXT("none"), TEXT("n't")}));

	Printed = Run(TEXT("Switch saltscour"));
	TestEqual(TEXT("The next switch takes all its hours"), Rig.Model().GetMethodChangeHoursLeft(ECultPath::Body), 48.0,
	          CultNear);
	TestTrue(TEXT("Its preview has numbers of its own: ") + Printed,
	         Printed.Contains(TEXT("Salt-Scour Bone Pressure")) && Printed.Contains(TEXT("Sect")) &&
	             SaysWorth(Printed, 1.0625) && SaysWorth(Printed, 1.4375) && SaysMaterials(Printed, 6.0));

	// Abandon acts on the path that was named.
	TestTrue(TEXT("Another change on Soul"), Practice(Rig.Model(), ECultMethod::BellThroughMarketListening));
	Rig.Model().LearnMethod(ECultMethod::StoneAnchorMind);
	Run(TEXT("Switch stoneanchor"));
	Run(TEXT("Abandon body"));
	TestTrue(TEXT("Only the change of Body is given up"),
	         Rig.Model().GetMethodChangeHoursLeft(ECultPath::Body) == 0.0 &&
	             On(Rig, ECultPath::Soul).NextMethod == ECultMethod::StoneAnchorMind);
	Run(TEXT("Abandon soul"));
	Rig.Model().Train(ECultPath::Soul, 10);
	TestTrue(TEXT("A trial on Soul"), Rig.Model().BeginBreakthrough(ECultPath::Soul) != 0);
	Refuses(TEXT("Switch stoneanchor"), {TEXT("trial")});
	return !HasAnyErrors();
}

// T-ENG-64: Evolve prints what is coming and begins it, or prints what is missing.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationEvolveT64Test, "Murim.Runtime.Cultivation.T_ENG_64_Evolve",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationEvolveT64Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodRuntimeTest;
	FCultRig Rig;
	if (!Rig.IsReady(*this))
	{
		return false;
	}
	auto Run = [this, &Rig](const FString& Rest) { return CultRun(*this, Rig, Rest); };
	TArray<FString> Refusals;
	auto Refuses = [this, &Refusals](const FString& Rest, const FString& Printed, bool bNamed)
	{
		TestTrue(Rest + TEXT(" prints what is missing: ") + Printed, bNamed);
		TestFalse(TEXT("Each reason reads differently: ") + Printed, Refusals.Contains(Printed));
		Refusals.Add(Printed);
	};
	auto Try = [this, &Rig, &Run](const FString& Rest)
	{
		const FCultState Before = Rig.Model().GetState();
		const FString Printed = Run(Rest);
		CultSame(*this, Rest + TEXT(" is refused and changes nothing"), Rig.Model().GetState(), Before);
		return Printed;
	};
	const TCHAR* Tidal = TEXT("Evolve tidalcurrents");
	Run(TEXT("Meet tidalcurrents"));
	FString Printed = Try(Tidal);
	Refuses(Tidal, Printed, CultSays(Printed, {TEXT("method")}));
	Practice(Rig.Model(), ECultMethod::LanternSteadyingCurrent);
	if (!TestTrue(TEXT("Peak 1"), CultClimb(Rig.Model(), ECultPath::Essence, 4)))
	{
		return false;
	}
	Printed = Try(Tidal);
	Refuses(Tidal, Printed, CultFindNumber(Printed, 2.0, {TEXT("realm")}) != INDEX_NONE);
	TestTrue(TEXT("Early 2"), CultClimb(Rig.Model(), ECultPath::Essence, 5));
	Printed = Try(TEXT("Evolve thermalspring"));
	Refuses(TEXT("A catalyst never met"), Printed,
	        CultSays(Printed, {TEXT("not met"), TEXT("never"), TEXT("unmet"), TEXT("not been met"), TEXT("experience"),
	                           TEXT("catalyst")}));

	Printed = Run(TEXT("Evolve TIDALCURRENTS"));
	TestTrue(TEXT("The evolution is under way"),
	         On(Rig, ECultPath::Essence).NextCatalyst == ECultCatalyst::ShuangjinTidalCurrents);
	TestEqual(TEXT("for 24 hours"), Rig.Model().GetMethodChangeHoursLeft(ECultPath::Essence), 24.0, CultNear);
	TestTrue(TEXT("The preview names the method and its next grade: ") + Printed,
	         Printed.Contains(TEXT("Lantern-Steadying Current")) && Printed.Contains(TEXT("Sect")));
	TestTrue(TEXT("the hours: ") + Printed, SaysHours(Printed, 24.0));
	TestTrue(TEXT("the worth of a session: ") + Printed, SaysWorth(Printed, 1.15));
	TestTrue(TEXT("and the materials: ") + Printed, SaysMaterials(Printed, 6.0));
	Printed = Try(Tidal);
	Refuses(TEXT("A second evolution"), Printed,
	        CultSays(Printed, {TEXT("under way"), TEXT("underway"), TEXT("already"), TEXT("in progress")}));

	Run(TEXT("Activity method essence"));
	Rig.PassHours(24);
	TestTrue(TEXT("The seclusion of the command completes it"),
	         Rig.Model().GetMethodGrade(ECultMethod::LanternSteadyingCurrent) == ECultGrade::Sect);
	Printed = Try(Tidal);
	Refuses(TEXT("The same step again"), Printed, CultSays(Printed, {TEXT("grade"), TEXT("step"), TEXT("Common")}));

	TestTrue(TEXT("Realm 4 opens the next step"), CultClimb(Rig.Model(), ECultPath::Essence, 13));
	Run(TEXT("Meet windshear"));
	Printed = Run(TEXT("Evolve windshear"));
	TestTrue(TEXT("which has numbers of its own: ") + Printed,
	         Printed.Contains(TEXT("Grand")) && SaysHours(Printed, 36.0) && SaysWorth(Printed, 1.3));
	Run(TEXT("Abandon essence"));
	TestTrue(TEXT("and can be given up"),
	         On(Rig, ECultPath::Essence).NextCatalyst == ECultCatalyst::None &&
	             Rig.Model().GetMethodGrade(ECultMethod::LanternSteadyingCurrent) == ECultGrade::Sect);
	return !HasAnyErrors();
}

// T-ENG-64: Witness, Activity, Surroundings and Train do what the table says about methods.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationExtendedT64Test,
                                 "Murim.Runtime.Cultivation.T_ENG_64_ExtendedCommands",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationExtendedT64Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodRuntimeTest;
	FCultRig Rig;
	FCultRig Other;
	if (!Rig.IsReady(*this) || !Other.IsReady(*this))
	{
		return false;
	}
	auto Run = [this, &Rig](const FString& Rest) { return CultRun(*this, Rig, Rest); };
	FWitness Heard(Rig);
	const FWitness Elsewhere(Other);

	FString Printed = Run(TEXT("Train body 5"));
	CultSame(*this, TEXT("Without a method Train takes nothing"), Rig.Model().GetState(), FCultState{});
	TestTrue(TEXT("and says so: ") + Printed,
	         CultFindNumber(Printed, 0.0, {TEXT("session"), TEXT("used")}) != INDEX_NONE ||
	             CultSays(Printed, {TEXT("no "), TEXT("not"), TEXT("none"), TEXT("method")}));

	TestTrue(TEXT("One method of each style"), Practice(Rig.Model(), ECultMethod::RiverPoleLoadBreath) &&
	                                               Practice(Rig.Model(), ECultMethod::SealedHearthCirculation) &&
	                                               Practice(Rig.Model(), ECultMethod::SunkenChasmEchoWatch));
	const FString Respected = Run(TEXT("Witness body"));
	const FString Tolerated = Run(TEXT("Witness essence"));
	TestEqual(TEXT("Two styles are not announced"), Heard.Count, 0);
	const FString Condemned = Run(TEXT("Witness SOUL"));
	TestTrue(TEXT("The third is, for its path"), Heard.Count == 1 && Heard.Path == ECultPath::Soul);
	TestEqual(TEXT("in its own world only"), Elsewhere.Count, 0);
	TestTrue(TEXT("Respected: ") + Respected, Respected.Contains(TEXT("respected")));
	TestTrue(TEXT("Tolerated: ") + Tolerated, Tolerated.Contains(TEXT("tolerated")));
	TestTrue(TEXT("Condemned: ") + Condemned, Condemned.Contains(TEXT("condemned")));
	TestTrue(TEXT("with its heat and hostility: ") + Condemned,
	         CultFindNumber(Condemned, 10.0, {TEXT("heat"), TEXT("yamen")}) != INDEX_NONE &&
	             CultFindNumber(Condemned, 10.0, {TEXT("hostil"), TEXT("sect")}) != INDEX_NONE);
	TestTrue(TEXT("and none for the others: ") + Respected + Tolerated,
	         CultFindNumber(Respected + Tolerated, 10.0, {TEXT("heat"), TEXT("hostil")}) == INDEX_NONE);

	CultPrints(*this, TEXT("Surroundings THIN"), Run(TEXT("Surroundings THIN")), TEXT("Surroundings: thin."));
	TestTrue(TEXT("Thin ground is set"), Rig.Paths->GetSurroundings() == ECultPlace::Thin);
	Printed = Run(TEXT("Train body 1"));
	TestEqual(TEXT("A session counts for the present ground"), On(Rig, ECultPath::Body).Effort, 800);
	TestTrue(TEXT("and is printed: ") + Printed,
	         CultFindNumber(Printed, 1.0, {TEXT("session"), TEXT("used")}) != INDEX_NONE);
	Printed += Run(TEXT("Begin body"));
	TestTrue(TEXT("with the twelve sessions that this ground still asks for: ") + Printed,
	         Printed.Contains(TEXT("lacks 12 sessions")) && Printed.Contains(TEXT("Missing: 12 sessions")));
	Run(TEXT("Surroundings favorable"));
	Run(TEXT("Train body 1"));
	TestEqual(TEXT("as does the next"), On(Rig, ECultPath::Body).Effort, 1900);

	Rig.Model().LearnMethod(ECultMethod::BellowsIronInnerFurnace);
	Rig.Model().LearnMethod(ECultMethod::StoneAnchorMind);
	TestTrue(TEXT("Two changes under way"), Rig.Model().BeginSwitch(ECultMethod::BellowsIronInnerFurnace) &&
	                                            Rig.Model().BeginSwitch(ECultMethod::StoneAnchorMind));
	Run(TEXT("Activity method SOUL"));
	TestTrue(TEXT("Method seclusion is set"), Rig.Paths->GetActivity() == ECultDoing::MethodSeclusion);
	Rig.PassHours(3);
	TestEqual(TEXT("for the soul"), Rig.Model().GetMethodChangeHoursLeft(ECultPath::Soul), 21.0, CultNear);
	TestEqual(TEXT("and not the body"), Rig.Model().GetMethodChangeHoursLeft(ECultPath::Body), 24.0, CultNear);
	Run(TEXT("Activity method body"));
	Rig.PassHours(1);
	TestEqual(TEXT("until the body is named"), Rig.Model().GetMethodChangeHoursLeft(ECultPath::Body), 23.0, CultNear);

	Run(TEXT("Train soul 4"));
	TestEqual(TEXT("Harsh sessions strain the heart"), Rig.Model().GetDaoHeart(), 98.0, CultNear);
	Run(TEXT("Activity reflection"));
	TestTrue(TEXT("Reflection is set"), Rig.Paths->GetActivity() == ECultDoing::Reflection);
	Rig.PassHours(6);
	TestEqual(TEXT("and settles it"), Rig.Model().GetDaoHeart(), 99.25, CultNear);

	CultSame(*this, TEXT("The other world is untouched"), Other.Model().GetState(), FCultState{});
	TestTrue(TEXT("its place and activity too"),
	         Other.Paths->GetSurroundings() == ECultPlace::Ordinary && Other.Paths->GetActivity() == ECultDoing::Lull);
	return !HasAnyErrors();
}

// T-ENG-64: Show also prints the method, the sessions to attune, the change under way and the stagnation of each path.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationShowT64Test, "Murim.Runtime.Cultivation.T_ENG_64_WhatShowPrints",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationShowT64Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodRuntimeTest;
	FCultRig Rig;
	if (!Rig.IsReady(*this) || !SetMidst(*this, Rig))
	{
		return false;
	}
	const FCultState Before = Rig.Model().GetState();
	const FString Printed = CultRun(*this, Rig, TEXT("Show"));
	CultSame(*this, TEXT("Show changes nothing"), Rig.Model().GetState(), Before);
	auto Expect = [this, &Printed](const TCHAR* What, bool bFound)
	{ TestTrue(bFound ? FString(What) : FString::Printf(TEXT("%s, in:\n%s"), What, *Printed), bFound); };
	const FString Body = CultSection(Printed, ECultPath::Body);
	const FString Essence = CultSection(Printed, ECultPath::Essence);
	const FString Soul = CultSection(Printed, ECultPath::Soul);

	const int32 Practiced = Body.Find(TEXT("Salt-Scour Bone Pressure"));
	const int32 Next = Body.Find(TEXT("River-Pole Load Breath"));
	Expect(TEXT("Body practices one method and turns to another"), Practiced != INDEX_NONE && Next != INDEX_NONE);
	Expect(TEXT("in 14 hours"), SaysHours(Body, 14.0));
	Expect(TEXT("Essence practices its method"), Essence.Contains(TEXT("Lantern-Steadying Current")));
	Expect(TEXT("and rehearses a catalyst"), CultSays(Essence, {TEXT("evol"), TEXT("Mirror Pools"), TEXT("Grand"),
	                                                            TEXT("Still-Water Return"), TEXT("reflections")}));
	Expect(TEXT("for 29 hours more"), SaysHours(Essence, 29.0));
	Expect(TEXT("Soul practices its new method"), Soul.Contains(TEXT("Stone-Anchor Mind")));
	Expect(TEXT("with 3 sessions to attune"), CultFindNumber(Soul, 3.0, {TEXT("attun")}) != INDEX_NONE);
	Expect(TEXT("Body shows its stagnation"),
	       CultFindNumber(Body, 58.0 - 170.0 / 24.0, {TEXT("stagnat")}, 0.51) != INDEX_NONE);
	Expect(TEXT("and the others have none of it"),
	       CultFindNumber(Essence + Soul, 58.0 - 170.0 / 24.0, {TEXT("stagnat")}, 0.51) == INDEX_NONE &&
	           CultSays(Essence, {TEXT("stagnat")}) && CultSays(Soul, {TEXT("stagnat")}));
	return !HasAnyErrors();
}

// T-ENG-64: a missing, extra or unreadable argument prints the usage of its command and changes nothing.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationBadArgumentsT64Test,
                                 "Murim.Runtime.Cultivation.T_ENG_64_BadArguments",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationBadArgumentsT64Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodRuntimeTest;
	FCultRig Rig;
	if (!Rig.IsReady(*this))
	{
		return false;
	}
	// Body has a change to lose and a method to be seen with. Essence could switch and evolve. Several methods and
	// catalysts are still open. A command that slips through shows in one of them.
	Rig.Model().LearnMethod(ECultMethod::RiverPoleLoadBreath);
	bool bReady = Practice(Rig.Model(), ECultMethod::SaltScourBonePressure) &&
	              Practice(Rig.Model(), ECultMethod::LanternSteadyingCurrent) &&
	              Practice(Rig.Model(), ECultMethod::BellThroughMarketListening) &&
	              CultClimb(Rig.Model(), ECultPath::Body, 1) && CultClimb(Rig.Model(), ECultPath::Essence, 5) &&
	              Rig.Model().BeginSwitch(ECultMethod::RiverPoleLoadBreath);
	Rig.Model().LearnMethod(ECultMethod::SealedHearthCirculation);
	Rig.Model().RecordCatalyst(ECultCatalyst::PeachValeThermalSpring);
	const int64 Art = Rig.Paths->BeginSustainedArtPerSecond(ECultPath::Body, 1.0);
	Rig.Paths->SetActivity(ECultDoing::Seclusion);
	Rig.Paths->SetSurroundings(ECultPlace::Favorable);
	const FCultState Before = Rig.Model().GetState();
	bReady &= Art != 0 && Rig.Model().PreviewSwitch(ECultMethod::SealedHearthCirculation).CanBegin() &&
	          Rig.Model().PreviewEvolution(ECultCatalyst::PeachValeThermalSpring).CanBegin();
	if (!TestTrue(TEXT("Something to lose for every command"), bReady))
	{
		return false;
	}
	const FWitness Heard(Rig);
	auto Keeps = [this, &Rig, &Before, &Heard, Art](const FString& Rest)
	{
		const FString Printed = CultRun(*this, Rig, Rest);
		CultSame(*this, Rest + TEXT(" changes nothing"), Rig.Model().GetState(), Before);
		TestTrue(Rest + TEXT(" leaves the activity"), Rig.Paths->GetActivity() == ECultDoing::Seclusion);
		TestTrue(Rest + TEXT(" leaves the surroundings"), Rig.Paths->GetSurroundings() == ECultPlace::Favorable);
		TestTrue(Rest + TEXT(" leaves the held art"), Rig.Model().IsSustainingArt(Art));
		TestEqual(Rest + TEXT(" announces nothing"), Heard.Count, 0);
		return Printed;
	};
	struct FRefused
	{
		const TCHAR* Command;
		TArray<const TCHAR*> Arguments;
	};
	const FRefused Table[] = {
	    {TEXT("Methods"), {TEXT("body"), TEXT("riverpole"), TEXT("0")}},
	    {TEXT("Learn"),
	     {TEXT(""), TEXT("under"), TEXT("undertows"), TEXT("6"), TEXT("0"), TEXT("none"), TEXT("undertow now"),
	      TEXT("undertow bellowsiron"), TEXT("tidalcurrents"), TEXT("essence"), TEXT("\"\"")}},
	    {TEXT("Switch"),
	     {TEXT(""), TEXT("sealed"), TEXT("sealedhearths"), TEXT("5"), TEXT("0"), TEXT("none"), TEXT("sealedhearth now"),
	      TEXT("sealedhearth sealedhearth"), TEXT("essence sealedhearth"), TEXT("thermalspring")}},
	    {TEXT("Meet"),
	     {TEXT(""), TEXT("tidal"), TEXT("tidalcurrentss"), TEXT("7"), TEXT("0"), TEXT("none"),
	      TEXT("tidalcurrents now"), TEXT("tidalcurrents rockfall"), TEXT("undertow")}},
	    {TEXT("Evolve"),
	     {TEXT(""), TEXT("thermal"), TEXT("thermalsprings"), TEXT("8"), TEXT("0"), TEXT("none"),
	      TEXT("thermalspring now"), TEXT("lantern thermalspring"), TEXT("lantern"), TEXT("essence")}},
	    {TEXT("Abandon"),
	     {TEXT(""), TEXT("bo"), TEXT("bodys"), TEXT("0"), TEXT("mind"), TEXT("body now"), TEXT("body soul"),
	      TEXT("riverpole")}},
	    {TEXT("Witness"),
	     {TEXT(""), TEXT("bo"), TEXT("bodys"), TEXT("0"), TEXT("mind"), TEXT("body now"), TEXT("body soul"),
	      TEXT("saltscour")}},
	    {TEXT("Activity"),
	     {TEXT("method"), TEXT("method mind"), TEXT("method bo"), TEXT("method 0"), TEXT("method body soul"),
	      TEXT("method saltscour"), TEXT("meth body"), TEXT("body method"), TEXT("reflection body"),
	      TEXT("reflection now"), TEXT("reflect"), TEXT("7")}},
	    {TEXT("Surroundings"), {TEXT("thi"), TEXT("thinn"), TEXT("thin now"), TEXT("body thin"), TEXT("2")}},
	};
	for (const FRefused& Row : Table)
	{
		for (const TCHAR* Arguments : Row.Arguments)
		{
			const FString Rest = FString(Row.Command) + TEXT(" ") + Arguments;
			const FString Printed = Keeps(Rest);
			TestTrue(Rest + TEXT(" prints the usage of that command: ") + Printed,
			         Printed.StartsWith(FString(TEXT("Usage: Murim.Cultivation.")) + Row.Command,
			                            ESearchCase::CaseSensitive));
		}
	}

	// These are well formed and still have nothing to act on, so they are answered and not with the usage.
	for (const TCHAR* Rest :
	     {TEXT("Abandon essence"), TEXT("Learn saltscour"), TEXT("Meet thermalspring"), TEXT("Evolve tidalcurrents"),
	      TEXT("Switch undertow"), TEXT("Switch lantern"), TEXT("Witness soul")})
	{
		const FString Printed = Keeps(Rest);
		TestTrue(FString(Rest) + TEXT(" is answered: ") + Printed,
		         !Printed.IsEmpty() && !Printed.StartsWith(TEXT("Usage")));
	}

	// Control: the same words alone do act.
	for (const TCHAR* Rest : {TEXT("Learn undertow"), TEXT("Meet tidalcurrents"), TEXT("Evolve thermalspring"),
	                          TEXT("Abandon body"), TEXT("Witness body")})
	{
		CultRun(*this, Rig, Rest);
	}
	TestTrue(TEXT("Learn and Meet have acted"), Rig.Model().KnowsMethod(ECultMethod::UndertowSiphonVerse) &&
	                                                Rig.Model().HasMetCatalyst(ECultCatalyst::ShuangjinTidalCurrents));
	TestTrue(TEXT("Evolve and Abandon too"),
	         On(Rig, ECultPath::Essence).NextCatalyst == ECultCatalyst::PeachValeThermalSpring &&
	             On(Rig, ECultPath::Body).NextMethod == ECultMethod::None);
	TestEqual(TEXT("and Witness"), Heard.Count, 1);
	return !HasAnyErrors();
}

#endif // WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING
