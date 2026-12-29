#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Containers/Array.h"
#include "Containers/UnrealString.h"
#include "Misc/AutomationTest.h"
#include "MurimCultivationModel.h"
#include <cmath>
#include <limits>

// Written from docs/specs/p2-2-cultivation-methods.md and docs/cultivation/methods-and-training.md, without sight of
// the model. Expected numbers are typed in, or worked out here in whole numbers.
namespace MurimCultivationMethodTest
{
constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                       EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

using EPath = EMurimCultivationPath;
using EMethod = EMurimCultivationMethod;
using ECatalyst = EMurimEvolutionCatalyst;
using EGround = EMurimCultivationSurroundings;
using EActivity = EMurimCultivationActivity;

constexpr EPath AllPaths[] = {EPath::Body, EPath::Essence, EPath::Soul};
constexpr EGround AllGrounds[] = {EGround::Ordinary, EGround::Favorable, EGround::Thin};
constexpr EActivity AllActivities[] = {EActivity::Combat,          EActivity::Lull,      EActivity::Rest,
                                       EActivity::Circulation,     EActivity::Seclusion, EActivity::Rehabilitation,
                                       EActivity::MethodSeclusion, EActivity::Reflection};
constexpr int32 Summit = 36;
constexpr int32 Orthodox = 0;
constexpr int32 SelfReliant = 1;
constexpr int32 Unorthodox = 2;

template <typename T> int32 Idx(T Value)
{
	return static_cast<int32>(Value);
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

void ExpectNear(FAutomationTestBase& Test, double Got, double Want, const FString& What)
{
	if (!std::isfinite(Got) || std::fabs(Got - Want) > 1e-9 * std::fmax(1.0, std::fabs(Want)))
	{
		Test.AddError(FString::Printf(TEXT("%s: got %.12g, expected %.12g"), *What, Got, Want));
	}
}

void ExpectText(FAutomationTestBase& Test, const TCHAR* Got, const TCHAR* Want)
{
	if (Got == nullptr || !FString(Got).Equals(FString(Want), ESearchCase::CaseSensitive))
	{
		Test.AddError(FString::Printf(TEXT("Got '%s', expected '%s'"), Got != nullptr ? Got : TEXT("null"), Want));
	}
}

FMurimCultivationPathState On(const FMurimCultivationModel& Model, EPath Path)
{
	return Model.GetState().Paths[Idx(Path)];
}

int32 StagesOf(const FMurimCultivationModel& Model, EPath Path)
{
	return Model.GetRank(Path).StagesEntered;
}

/** The catalog lists Orthodox, Self-Reliant and Unorthodox for each path in turn. */
EMethod MethodOf(EPath Path, int32 Style)
{
	return static_cast<EMethod>(Idx(Path) * 3 + Style + 1);
}

/** And two catalysts for each step, the sustained route first. */
ECatalyst CatalystOf(EPath Path, int32 Step, int32 Route)
{
	return static_cast<ECatalyst>(Idx(Path) * 6 + Step * 2 + Route + 1);
}

int32 StartGrade(EPath Path, int32 Style)
{
	return Style == Unorthodox || (Style == SelfReliant && Path != EPath::Body) ? 1 : 0;
}

EMurimDaoDepth GateOf(int32 Realm)
{
	return Realm == 4   ? EMurimDaoDepth::Understanding
	       : Realm == 7 ? EMurimDaoDepth::Embodiment
	       : Realm == 9 ? EMurimDaoDepth::Domain
	                    : EMurimDaoDepth::None;
}

bool IsThreshold(int32 Stages)
{
	return Stages < Summit && Stages % 4 == 0;
}

int32 BandOf(double Stagnation)
{
	return Stagnation <= 25.0 ? 0 : Stagnation <= 55.0 ? 1 : Stagnation <= 80.0 ? 2 : 3;
}

/**
 * Rules 6, 7, 11, 12, 15 and 24 in whole numbers, so that a half is a half. Thousandths of an ordinary session.
 * Attunement is the share of the grade's worth, in thousandths.
 */
int32 WorthOf(int32 Grade, int32 Style, EGround Ground, int32 Band, int32 Attunement = 1000)
{
	constexpr int64 Grades[] = {100, 115, 130, 150};
	constexpr int64 StyleQuarters[] = {4, 4, 5};
	constexpr int64 Grounds[3][3] = {{1000, 1100, 800}, {1000, 1025, 950}, {1000, 1000, 800}};
	constexpr int64 Bands[] = {100, 85, 70, 70};
	int64 Product = Grades[Grade] * Attunement;
	if (Attunement < 1000 && Product < 85000)
	{
		Product = 85000;
	}
	Product *= StyleQuarters[Style] * Grounds[Style][Idx(Ground)] * Bands[Band];
	return static_cast<int32>((Product + 20000000) / 40000000);
}

/** A path as play could have left it. */
struct FPlace
{
	EPath Path = EPath::Body;
	int32 Style = Orthodox;
	int32 Grade = 0;
	int32 Routes = 0; // One bit for each step, set for the burst route
	int32 Stages = 29;
	int32 Effort = 0;
	double Reserve = 50.0;
	double Stagnation = 0.0;
	double DaoHeart = 100.0;
	int32 Left = 0; // Sessions to attune
	int32 Span = 0;
	EMurimDaoDepth Depth = EMurimDaoDepth::Domain;
};

FMurimCultivationState Craft(const FPlace& Place)
{
	FMurimCultivationState State;
	FMurimCultivationPathState& Mine = State.Paths[Idx(Place.Path)];
	Mine.StagesEntered = Place.Stages;
	Mine.Effort = Place.Effort;
	Mine.Reserve = Place.Stages > 0 ? Place.Reserve : 0.0;
	Mine.DemonstratedDepth = Place.Depth;
	Mine.TrialsBegun = (Place.Stages + 3) / 4;
	Mine.Method = MethodOf(Place.Path, Place.Style);
	Mine.ReattunementLeft = Place.Left;
	Mine.ReattunementSpan = Place.Span;
	Mine.Stagnation = Place.Stagnation;
	State.DaoHeart = Place.DaoHeart;
	FMurimKnownMethod& Practiced = State.Methods[Idx(Mine.Method) - 1];
	Practiced.bKnown = true;
	Practiced.bAttunedBefore = Place.Left == 0 || Place.Span == 1;
	for (int32 Step = StartGrade(Place.Path, Place.Style); Step < Place.Grade; ++Step)
	{
		const ECatalyst Catalyst = CatalystOf(Place.Path, Step, (Place.Routes >> Step) & 1);
		Practiced.Absorbed[Step] = Catalyst;
		State.bCatalystsMet[Idx(Catalyst) - 1] = true;
	}
	if (Place.Stagnation > 0.0 || Place.DaoHeart < 100.0) // Only Unorthodox practice can have left it
	{
		FMurimKnownMethod& Source = State.Methods[Idx(MethodOf(Place.Path, Unorthodox)) - 1];
		Source.bAttunedBefore = Source.bKnown ? Source.bAttunedBefore : true;
		Source.bKnown = true;
	}
	if (Place.Left > 0)
	{
		FMurimKnownMethod& Former = State.Methods[Idx(MethodOf(Place.Path, (Place.Style + 1) % 3)) - 1];
		Former.bKnown = true;
		Former.bAttunedBefore = true;
	}
	return State;
}

FMurimCultivationModel Load(FAutomationTestBase& Test, const FPlace& Place)
{
	FMurimCultivationModel Model;
	Expect(Test, Model.RestoreState(Craft(Place)),
	       FString::Printf(TEXT("Path %d, style %d, grade %d, stage %d: a possible state loads"), Idx(Place.Path),
	                       Place.Style, Place.Grade, Place.Stages));
	return Model;
}

void Adopt(FAutomationTestBase& Test, FMurimCultivationModel& Model, EMethod Method)
{
	Model.LearnMethod(Method);
	Expect(Test, Model.BeginSwitch(Method), FString::Printf(TEXT("Method %d is taken up"), Idx(Method)));
}

/** Trains one whole step and passes its trial. Returns the sessions used. */
int32 TakeStep(FAutomationTestBase& Test, FMurimCultivationModel& Model, EPath Path, EGround Ground = EGround::Ordinary)
{
	const int32 Before = StagesOf(Model, Path);
	const int32 Used = Model.Train(Path, 1000, Ground);
	if (IsThreshold(Before))
	{
		Model.RecordDemonstration(Path, GateOf(Before / 4 + 1));
		Model.ResolveBreakthrough(Path, Model.BeginBreakthrough(Path), EMurimTrialOutcome::Success);
	}
	ExpectInt(Test, StagesOf(Model, Path), Before + 1, FString::Printf(TEXT("Path %d, one step"), Idx(Path)));
	return Used;
}

void Climb(FAutomationTestBase& Test, FMurimCultivationModel& Model, EPath Path, int32 Stages)
{
	while (StagesOf(Model, Path) < Stages && !Test.HasAnyErrors())
	{
		TakeStep(Test, Model, Path);
	}
}

void Pass(FMurimCultivationModel& Model, EActivity Activity, double Hours, EPath Treated = EPath::Body,
          EGround Ground = EGround::Ordinary)
{
	FMurimCultivationPastime Pastime;
	Pastime.Activity = Activity;
	Pastime.TreatedPath = Treated;
	Pastime.Surroundings = Ground;
	Pastime.Hours = Hours;
	Model.AdvanceTime(Pastime);
}
} // namespace MurimCultivationMethodTest

// T-CORE-43: AC-020, C26, rules 1 and 4. Untrained, without a method, and without one nothing trains.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationEmptyStartT43Test, "MurimCore.Cultivation.T_CORE_43_EmptyStart",
                                 MurimCultivationMethodTest::Flags)

bool FMurimCultivationEmptyStartT43Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodTest;

	FMurimCultivationModel Used;
	for (int32 Method = 1; Method <= 9; ++Method)
	{
		Used.LearnMethod(static_cast<EMethod>(Method));
	}
	for (int32 Catalyst = 1; Catalyst <= 18; ++Catalyst)
	{
		Used.RecordCatalyst(static_cast<ECatalyst>(Catalyst));
	}
	Used.BeginSwitch(EMethod::SaltScourBonePressure);
	Climb(*this, Used, EPath::Body, 5);
	Expect(*this, Used.GetDaoHeart() < 100.0 && Used.GetStagnation(EPath::Body) > 0.0, TEXT("There is much to forget"));
	Used.Reset();

	const FMurimCultivationModel Fresh;
	for (const FMurimCultivationModel* Start : {&Fresh, static_cast<const FMurimCultivationModel*>(&Used)})
	{
		FMurimCultivationModel Model = *Start;
		const FMurimCultivationState Empty = Model.GetState();
		ExpectInt(*this, Empty.SchemaVersion, 2, TEXT("The schema"));
		ExpectNear(*this, Model.GetDaoHeart(), 100.0, TEXT("A settled heart"));
		Expect(*this, Model.GetDaoHeartBand() == EMurimDaoHeart::Clear, TEXT("A clear heart"));
		for (int32 Method = 1; Method <= 9; ++Method)
		{
			Expect(*this, !Model.KnowsMethod(static_cast<EMethod>(Method)), TEXT("No method is known"));
		}
		for (int32 Catalyst = 1; Catalyst <= 18; ++Catalyst)
		{
			Expect(*this, !Model.HasMetCatalyst(static_cast<ECatalyst>(Catalyst)), TEXT("No catalyst is met"));
		}
		for (const EPath Path : AllPaths)
		{
			Expect(*this, On(Model, Path) == FMurimCultivationPathState{}, TEXT("An untouched path"));
			Expect(*this, Model.GetMethod(Path) == EMethod::None, TEXT("No method is practiced"));
			for (const EGround Ground : AllGrounds)
			{
				ExpectInt(*this, Model.Train(Path, 10, Ground), 0, TEXT("Training without a method"));
				ExpectInt(*this, Model.GetRemainingSessions(Path, Ground), 10, TEXT("Ordinary sessions are counted"));
				ExpectNear(*this, Model.GetTrainingRate(Path, Ground), 1.0, TEXT("The rate without a method"));
			}
			ExpectInt(*this, Model.GetSessionsTo(Path, FMurimCultivationRank::Make(9, EMurimCultivationStage::Peak)),
			          360, TEXT("The whole way in ordinary sessions"));
			ExpectInt(*this, Model.BeginBreakthrough(Path), 0, TEXT("No trial without training"));
			Expect(*this, !Model.AbandonMethodChange(Path), TEXT("No change to abandon"));
			ExpectInt(*this, Model.GetReattunementLeft(Path), 0, TEXT("Nothing to attune"));
		}
		Expect(*this, Model.GetState() == Empty, TEXT("None of this left a mark"));
	}
	Expect(*this, Used.GetState() == Fresh.GetState(), TEXT("A reset forgets everything"));

	// A method on one path trains no other
	for (const EPath Path : AllPaths)
	{
		FMurimCultivationModel Model;
		Adopt(*this, Model, MethodOf(Path, Orthodox));
		for (const EPath Each : AllPaths)
		{
			ExpectInt(*this, Model.Train(Each, 3), Each == Path ? 3 : 0, TEXT("Only the practiced path trains"));
			ExpectInt(*this, On(Model, Each).Effort, Each == Path ? 3000 : 0, TEXT("Effort"));
		}
	}
	return !HasAnyErrors();
}

// T-CORE-43: Rules 5, 9 and 20. The nine methods and eighteen catalysts, copied from the tables of the spec.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationCatalogT43Test, "MurimCore.Cultivation.T_CORE_43_Catalog",
                                 MurimCultivationMethodTest::Flags)

bool FMurimCultivationCatalogT43Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodTest;

	struct FMethodRow
	{
		EMethod Method;
		const TCHAR* Name;
		EPath Path;
		EMurimMethodStyle Style;
		EMurimMethodGrade Grade;
		const TCHAR* Trait;
		EMurimTraitNature Nature;
	};
	using EStyle = EMurimMethodStyle;
	using EGrade = EMurimMethodGrade;
	using ENature = EMurimTraitNature;
	const FMethodRow Methods[] = {{EMethod::RiverPoleLoadBreath, TEXT("River-Pole Load Breath"), EPath::Body,
	                               EStyle::Orthodox, EGrade::Common, nullptr, ENature::Sustained},
	                              {EMethod::BellowsIronInnerFurnace, TEXT("Bellows-Iron Inner Furnace"), EPath::Body,
	                               EStyle::SelfReliant, EGrade::Common, nullptr, ENature::Sustained},
	                              {EMethod::SaltScourBonePressure, TEXT("Salt-Scour Bone Pressure"), EPath::Body,
	                               EStyle::Unorthodox, EGrade::Sect, TEXT("Brine-Hard Strike"), ENature::Burst},
	                              {EMethod::LanternSteadyingCurrent, TEXT("Lantern-Steadying Current"), EPath::Essence,
	                               EStyle::Orthodox, EGrade::Common, nullptr, ENature::Sustained},
	                              {EMethod::SealedHearthCirculation, TEXT("Sealed-Hearth Circulation"), EPath::Essence,
	                               EStyle::SelfReliant, EGrade::Sect, TEXT("Banked Ember"), ENature::Sustained},
	                              {EMethod::UndertowSiphonVerse, TEXT("Undertow Siphon Verse"), EPath::Essence,
	                               EStyle::Unorthodox, EGrade::Sect, TEXT("Jagged Undertow"), ENature::Burst},
	                              {EMethod::BellThroughMarketListening, TEXT("Bell-Through-Market Listening"),
	                               EPath::Soul, EStyle::Orthodox, EGrade::Common, nullptr, ENature::Sustained},
	                              {EMethod::StoneAnchorMind, TEXT("Stone-Anchor Mind"), EPath::Soul,
	                               EStyle::SelfReliant, EGrade::Sect, TEXT("Unmoved Stone"), ENature::Sustained},
	                              {EMethod::SunkenChasmEchoWatch, TEXT("Sunken-Chasm Echo Watch"), EPath::Soul,
	                               EStyle::Unorthodox, EGrade::Sect, TEXT("Chasm-Sharp Edge"), ENature::Burst}};
	const FMurimCultivationModel Nobody;
	for (const FMethodRow& Row : Methods)
	{
		const FMurimMethodEntry* Entry = MurimCultivation::FindMethod(Row.Method);
		if (Entry == nullptr)
		{
			AddError(FString::Printf(TEXT("%s is not in the catalog"), Row.Name));
			continue;
		}
		ExpectText(*this, Entry->Name, Row.Name);
		Expect(*this,
		       Entry->Method == Row.Method && Entry->Path == Row.Path && Entry->Style == Row.Style &&
		           Entry->StartGrade == Row.Grade,
		       FString::Printf(TEXT("%s: the kind of method"), Row.Name));
		Expect(*this, Nobody.GetMethodGrade(Row.Method) == Row.Grade,
		       FString::Printf(TEXT("%s: the grade it starts with"), Row.Name));
		const TArray<FMurimMethodTrait> Traits = Nobody.GetMethodTraits(Row.Method);
		ExpectInt(*this, Traits.Num(), Row.Trait != nullptr ? 1 : 0, FString(Row.Name) + TEXT(": lineage traits"));
		if (Row.Trait != nullptr && Traits.Num() == 1)
		{
			ExpectText(*this, Entry->LineageTrait.Name, Row.Trait);
			ExpectText(*this, Traits[0].Name, Row.Trait);
			Expect(*this, Entry->LineageTrait.Nature == Row.Nature && Traits[0].Nature == Row.Nature,
			       FString::Printf(TEXT("%s: the nature"), Row.Trait));
		}
	}

	struct FCatalystRow
	{
		ECatalyst Catalyst;
		const TCHAR* Place; // A word of the experience that no other route of its step shares
		const TCHAR* Trait;
	};
	// By path, then by step, the sustained route before the burst route
	const FCatalystRow Catalysts[] = {
	    {ECatalyst::RedleafWaterfallStair, TEXT("Redleaf"), TEXT("Unhurried Load")},
	    {ECatalyst::SaltwindGalePier, TEXT("Saltwind"), TEXT("Gale-Snap Footing")},
	    {ECatalyst::RimePeakFreezeThaw, TEXT("Rime Peak"), TEXT("Frost-Slow Marrow")},
	    {ECatalyst::SunkenCourtChasmFooting, TEXT("Sunken Court"), TEXT("Chasm-Drop Heel")},
	    {ECatalyst::WidowsSpanLoadPoints, TEXT("Widow's Span"), TEXT("Span-Borne Frame")},
	    {ECatalyst::ThreadPassRockfall, TEXT("Thread Pass"), TEXT("Rockfall Release")},
	    {ECatalyst::ShuangjinTidalCurrents, TEXT("Shuangjin"), TEXT("Tide-Long Breath")},
	    {ECatalyst::PeachValeThermalSpring, TEXT("Peach Vale"), TEXT("Spring-Boil Surge")},
	    {ECatalyst::MirrorPoolsReflections, TEXT("Mirror Pools"), TEXT("Still-Water Return")},
	    {ECatalyst::CloudstepWindShear, TEXT("Cloudstep"), TEXT("Shear-Edge Turn")},
	    {ECatalyst::HeavensLockConfluence, TEXT("Heaven's Lock"), TEXT("Lock-Steady Flow")},
	    {ECatalyst::RimePeakUpperStorms, TEXT("Rime Peak"), TEXT("Stormhead Release")},
	    {ECatalyst::LanternWardDuskMarket, TEXT("Lantern Ward"), TEXT("Held Cadence")},
	    {ECatalyst::FoxgloveWoodMist, TEXT("Foxglove"), TEXT("Mist-Parting Glance")},
	    {ECatalyst::SnowmeltAbbeyEchoes, TEXT("Snowmelt"), TEXT("Snow-Quiet Intent")},
	    {ECatalyst::SunkenCourtQuietVaults, TEXT("Sunken Court"), TEXT("Vault-Breaking Call")},
	    {ECatalyst::CitywidePerception, TEXT("city"), TEXT("City-Wide Stillness")},
	    {ECatalyst::TribulationCalm, TEXT("tribulation"), TEXT("After-Thunder Clarity")}};
	int32 Index = 0;
	for (const FCatalystRow& Row : Catalysts)
	{
		const FMurimCatalystEntry* Entry = MurimCultivation::FindCatalyst(Row.Catalyst);
		if (Entry == nullptr)
		{
			AddError(FString::Printf(TEXT("%s has no catalyst"), Row.Trait));
			++Index;
			continue;
		}
		ExpectText(*this, Entry->Trait.Name, Row.Trait);
		Expect(*this,
		       Entry->Catalyst == Row.Catalyst && Entry->Path == AllPaths[Index / 6] &&
		           Idx(Entry->From) == Index / 2 % 3 && Idx(Entry->Trait.Nature) == Index % 2,
		       FString::Printf(TEXT("%s: path, step and nature"), Row.Trait));
		Expect(*this, FString(Entry->Experience).Contains(Row.Place),
		       FString::Printf(TEXT("%s: '%s' does not name %s"), Row.Trait, Entry->Experience, Row.Place));
		++Index;
	}

	for (const int32 Outside : {0, 10, 19, 255})
	{
		Expect(*this, MurimCultivation::FindMethod(static_cast<EMethod>(Outside)) == nullptr,
		       FString::Printf(TEXT("Method %d does not exist"), Outside));
		if (Outside != 10)
		{
			Expect(*this, MurimCultivation::FindCatalyst(static_cast<ECatalyst>(Outside)) == nullptr,
			       FString::Printf(TEXT("Catalyst %d does not exist"), Outside));
		}
	}
	constexpr const TCHAR* Grades[] = {TEXT("Common"), TEXT("Sect"), TEXT("Grand"), TEXT("Supreme")};
	constexpr const TCHAR* Styles[] = {TEXT("Orthodox"), TEXT("Self-Reliant"), TEXT("Unorthodox")};
	for (int32 Grade = 0; Grade < 4; ++Grade)
	{
		ExpectText(*this, MurimCultivation::GetGradeName(static_cast<EGrade>(Grade)), Grades[Grade]);
	}
	for (int32 Style = 0; Style < 3; ++Style)
	{
		ExpectText(*this, MurimCultivation::GetStyleName(static_cast<EStyle>(Style)), Styles[Style]);
	}
	return !HasAnyErrors();
}

// T-CORE-43: Rules 2 and 3. Learning practices nothing and is done once. The first method is taken up at once.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationLearningT43Test,
                                 "MurimCore.Cultivation.T_CORE_43_LearningAndTheFirstMethod",
                                 MurimCultivationMethodTest::Flags)

bool FMurimCultivationLearningT43Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodTest;

	// First and full rates and materials of each method, in the order of the catalog
	constexpr double Rates[] = {1.0, 1.0, 1.438, 1.0, 1.15, 1.438, 1.0, 1.15, 1.438};
	constexpr double Materials[] = {6.0, 7.5, 6.0, 6.0, 7.5, 6.0, 6.0, 7.5, 6.0};
	for (int32 Number = 1; Number <= 9; ++Number)
	{
		const EMethod Method = static_cast<EMethod>(Number);
		const EPath Path = AllPaths[(Number - 1) / 3];
		const FString Where = FString::Printf(TEXT("Method %d"), Number);
		FMurimCultivationModel Model;
		const FMurimCultivationState Empty = Model.GetState();
		Expect(*this, Model.PreviewSwitch(Method).bUnknown, Where + TEXT(" is not known yet"));
		Expect(*this, !Model.BeginSwitch(Method) && Model.GetState() == Empty, Where + TEXT(" cannot be taken up"));

		Model.LearnMethod(Method);
		FMurimCultivationState Learned = Empty;
		Learned.Methods[Number - 1].bKnown = true;
		Expect(*this, Model.GetState() == Learned, Where + TEXT(": learning only makes it known"));
		for (int32 Other = 1; Other <= 9; ++Other)
		{
			Expect(*this, Model.KnowsMethod(static_cast<EMethod>(Other)) == (Other == Number), TEXT("One is known"));
		}
		ExpectInt(*this, Model.Train(Path, 1), 0, Where + TEXT(": known is not practiced"));
		Model.LearnMethod(Method);
		Expect(*this, Model.GetState() == Learned, Where + TEXT(": learning it again changes nothing"));

		const FMurimMethodPreview Preview = Model.PreviewSwitch(Method);
		Expect(*this, Preview.CanBegin(), Where + TEXT(": the way is free"));
		Expect(*this, Preview.Method == Method && Preview.Grade == Model.GetMethodGrade(Method),
		       Where + TEXT(": the method and grade ahead"));
		ExpectNear(*this, Preview.SeclusionHours, 0.0, Where + TEXT(": no seclusion"));
		ExpectInt(*this, Preview.ReattunementSessions, 0, Where + TEXT(": no re-attunement"));
		ExpectNear(*this, Preview.FirstTrainingRate, Rates[Number - 1], Where + TEXT(": the first session"));
		ExpectNear(*this, Preview.FullTrainingRate, Rates[Number - 1], Where + TEXT(": an attuned session"));
		ExpectNear(*this, Preview.MaterialsPerStage, Materials[Number - 1], Where + TEXT(": materials"));
		ExpectInt(*this, Preview.RequiredRealm, 0, Where + TEXT(": no realm is asked for"));
		Expect(*this, Model.GetState() == Learned, Where + TEXT(": a preview changes nothing"));

		Expect(*this, Model.BeginSwitch(Method), Where + TEXT(": taken up"));
		Expect(*this, Model.GetMethod(Path) == Method, Where + TEXT(": practiced at once"));
		ExpectNear(*this, Model.GetMethodChangeHoursLeft(Path), 0.0, Where + TEXT(": no change under way"));
		ExpectInt(*this, Model.GetReattunementLeft(Path), 0, Where + TEXT(": attuned"));
		for (const EPath Each : AllPaths)
		{
			FMurimCultivationPathState Want;
			Want.Method = Each == Path ? Method : EMethod::None;
			Expect(*this, On(Model, Each) == Want, Where + TEXT(": nothing else on any path"));
		}
		ExpectInt(*this, Model.Train(Path, 1), 1, Where + TEXT(": it trains"));
		ExpectInt(*this, On(Model, Path).Effort, FMath::RoundToInt32(Rates[Number - 1] * 1000.0),
		          Where + TEXT(": the first session's worth"));
	}

	// Nothing outside the catalog can be learned or taken up
	FMurimCultivationModel Model;
	const FMurimCultivationState Empty = Model.GetState();
	for (const int32 Outside : {0, 10, 255})
	{
		const EMethod Method = static_cast<EMethod>(Outside);
		Model.LearnMethod(Method);
		Expect(*this,
		       !Model.KnowsMethod(Method) && !Model.PreviewSwitch(Method).CanBegin() && !Model.BeginSwitch(Method) &&
		           Model.GetState() == Empty,
		       FString::Printf(TEXT("Method %d is nothing"), Outside));
	}

	// The second method of a path is a switch. Learning again takes nothing from a grown method.
	for (const EPath Path : AllPaths)
	{
		FMurimCultivationModel Grown = Load(*this, {.Path = Path, .Grade = 2, .Routes = 1, .Effort = 4200});
		const FMurimCultivationState Before = Grown.GetState();
		Grown.LearnMethod(MethodOf(Path, Orthodox));
		Expect(*this, Grown.GetState() == Before, TEXT("Learning a grown method again keeps its growth"));
		Expect(*this, Idx(Grown.GetMethodGrade(MethodOf(Path, Orthodox))) == 2, TEXT("Still Grand"));
		Grown.LearnMethod(MethodOf(Path, Unorthodox));
		Expect(*this, Grown.BeginSwitch(MethodOf(Path, Unorthodox)), TEXT("A second method"));
		Expect(*this, Grown.GetMethod(Path) == MethodOf(Path, Orthodox), TEXT("It is not practiced at once"));
	}
	return !HasAnyErrors();
}

// T-CORE-44: AC-022, AC-026, rules 6, 7, 11, 12 and 15. What one session is worth.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationWorthT44Test, "MurimCore.Cultivation.T_CORE_44_WorthOfASession",
                                 MurimCultivationMethodTest::Flags)

bool FMurimCultivationWorthT44Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodTest;

	// Ordinary, favorable and thin ground, attuned and clear. No Unorthodox method is Common.
	constexpr int32 Clear[4][3][3] = {{{1000, 1100, 800}, {1000, 1025, 950}, {0, 0, 0}},
	                                  {{1150, 1265, 920}, {1150, 1179, 1093}, {1438, 1438, 1150}},
	                                  {{1300, 1430, 1040}, {1300, 1333, 1235}, {1625, 1625, 1300}},
	                                  {{1500, 1650, 1200}, {1500, 1538, 1425}, {1875, 1875, 1500}}};
	// The same on ordinary ground when clouded, and when stagnant or blocked
	constexpr int32 Dull[4][3][2] = {{{850, 700}, {850, 700}, {0, 0}},
	                                 {{978, 805}, {978, 805}, {1222, 1006}},
	                                 {{1105, 910}, {1105, 910}, {1381, 1138}},
	                                 {{1275, 1050}, {1275, 1050}, {1594, 1313}}};
	for (const EPath Path : AllPaths)
	{
		for (int32 Style = 0; Style < 3; ++Style)
		{
			for (int32 Grade = StartGrade(Path, Style); Grade < 4; ++Grade)
			{
				for (const EGround Ground : AllGrounds)
				{
					for (const double Stagnation : {0.0, 40.0, 70.0, 90.0})
					{
						const int32 Band = BandOf(Stagnation);
						const FString Where =
						    FString::Printf(TEXT("Path %d, style %d, grade %d, ground %d, stagnation %g"), Idx(Path),
						                    Style, Grade, Idx(Ground), Stagnation);
						const int32 Want = Band == 0                     ? Clear[Grade][Style][Idx(Ground)]
						                   : Ground == EGround::Ordinary ? Dull[Grade][Style][Band == 1 ? 0 : 1]
						                                                 : WorthOf(Grade, Style, Ground, Band);
						ExpectInt(*this, WorthOf(Grade, Style, Ground, Band), Want, Where + TEXT(": the test's sums"));
						FMurimCultivationModel Model =
						    Load(*this, {.Path = Path, .Style = Style, .Grade = Grade, .Stagnation = Stagnation});
						ExpectNear(*this, Model.GetTrainingRate(Path, Ground), Want / 1000.0, Where + TEXT(": rate"));
						ExpectInt(*this, Model.Train(Path, 1, Ground), 1, Where);
						ExpectInt(*this, On(Model, Path).Effort, Want, Where + TEXT(": effort"));
					}
				}
			}
		}
	}

	// The numbers come from the config
	FMurimCultivationConfig Config;
	Config.Methods.SectTrainingRate = 1.2;
	Config.Methods.UnorthodoxTrainingRate = 1.5;
	Config.Methods.FavorableTrainingRate = 1.4;
	Config.Methods.ThinTrainingRate = 0.5;
	Config.Methods.SelfReliantGroundShare = 0.5;
	FMurimCultivationModel Tuned(Config);
	Adopt(*this, Tuned, EMethod::SealedHearthCirculation);
	ExpectNear(*this, Tuned.GetTrainingRate(EPath::Essence, EGround::Favorable), 1.44, TEXT("Half of 40% on 1.2"));
	ExpectNear(*this, Tuned.GetTrainingRate(EPath::Essence, EGround::Thin), 0.9, TEXT("Half of -50% on 1.2"));
	Adopt(*this, Tuned, EMethod::SaltScourBonePressure);
	ExpectNear(*this, Tuned.GetTrainingRate(EPath::Body, EGround::Favorable), 1.8, TEXT("Good ground gives nothing"));
	ExpectNear(*this, Tuned.GetTrainingRate(EPath::Body, EGround::Thin), 0.9, TEXT("Thin ground takes all"));
	return !HasAnyErrors();
}

// T-CORE-44: Rule 7. What is left over goes on inside a realm and is dropped at its end.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationLeftOverT44Test, "MurimCore.Cultivation.T_CORE_44_WhatIsLeftOver",
                                 MurimCultivationMethodTest::Flags)

bool FMurimCultivationLeftOverT44Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodTest;

	struct FRow
	{
		const TCHAR* Name;
		EPath Path;
		int32 Style;
		int32 Grade;
		int32 From;        // At an Early stage, or untrained
		int32 Sessions[5]; // For each of the next steps, one after another
		int32 LeftOver[5];
	};
	const FRow Rows[] = {
	    {TEXT("Sealed-Hearth, untrained"), EPath::Essence, SelfReliant, 1, 0, {9, 9, 9, 9, 8}, {0, 350, 700, 1050, 0}},
	    {TEXT("Stone-Anchor, untrained"), EPath::Soul, SelfReliant, 1, 0, {9, 9, 9, 9, 8}, {0, 350, 700, 1050, 0}},
	    {TEXT("Salt-Scour, untrained"), EPath::Body, Unorthodox, 1, 0, {7, 8, 9, 10, 10}, {0, 208, 126, 186, 0}},
	    {TEXT("A Grand method, Early 6"), EPath::Body, Orthodox, 2, 21, {8, 8, 8, 7, 8}, {400, 800, 1200, 0, 400}},
	    {TEXT("A Supreme method, Early 7"), EPath::Soul, Orthodox, 3, 25, {7, 7, 6, 7, 7}, {500, 1000, 0, 0, 500}},
	    {TEXT("A Sect method, Early 8"), EPath::Essence, Orthodox, 1, 29, {9, 9, 9, 8, 9}, {350, 700, 1050, 0, 350}}};
	for (const FRow& Row : Rows)
	{
		FMurimCultivationModel Whole =
		    Load(*this, {.Path = Row.Path, .Style = Row.Style, .Grade = Row.Grade, .Stages = Row.From});
		FMurimCultivationModel Single = Whole;
		for (int32 Step = 0; Step < 5; ++Step)
		{
			const int32 Before = Row.From + Step;
			const FString Where = FString::Printf(TEXT("%s, stage %d"), Row.Name, Before);
			ExpectInt(*this, Whole.Train(Row.Path, 1000), Row.Sessions[Step], Where + TEXT(": sessions"));
			for (int32 Session = 0; Session < Row.Sessions[Step]; ++Session)
			{
				ExpectInt(*this, StagesOf(Single, Row.Path), Before, Where + TEXT(": not trained yet"));
				Expect(*this, !IsThreshold(Before) || On(Single, Row.Path).Effort < 10000, Where + TEXT(": not full"));
				ExpectInt(*this, Single.Train(Row.Path, 1), 1, Where + TEXT(": a single session"));
			}
			Expect(*this, Single.GetState() == Whole.GetState(), Where + TEXT(": one call is as good as many"));
			if (IsThreshold(Before))
			{
				ExpectInt(*this, On(Whole, Row.Path).Effort, 10000, Where + TEXT(": effort stops at the full step"));
				ExpectInt(*this, Whole.Train(Row.Path, 5), 0, Where + TEXT(": and takes no more"));
				for (FMurimCultivationModel* Model : {&Whole, &Single})
				{
					Expect(*this,
					       Model->ResolveBreakthrough(Row.Path, Model->BeginBreakthrough(Row.Path),
					                                  EMurimTrialOutcome::Success),
					       Where + TEXT(": the trial"));
				}
			}
			ExpectInt(*this, StagesOf(Whole, Row.Path), Before + 1, Where + TEXT(": the next stage"));
			ExpectInt(*this, On(Whole, Row.Path).Effort, Row.LeftOver[Step], Where + TEXT(": left over"));
		}
	}

	// At Peak 9 there is nothing it could count towards
	for (const EPath Path : AllPaths)
	{
		FMurimCultivationModel Model = Load(*this, {.Path = Path, .Grade = 1, .Stages = 35, .Effort = 700});
		ExpectInt(*this, Model.Train(Path, 1000), 9, TEXT("The last step"));
		ExpectInt(*this, StagesOf(Model, Path), Summit, TEXT("Peak 9"));
		ExpectInt(*this, On(Model, Path).Effort, 0, TEXT("Nothing is left over at Peak 9"));
		ExpectInt(*this, Model.Train(Path, 1000), 0, TEXT("Peak 9 takes no training"));
		FMurimCultivationModel Loaded;
		Expect(*this, Loaded.RestoreState(Model.GetState()), TEXT("Peak 9 can be saved"));
	}
	return !HasAnyErrors();
}

// T-CORE-44: Rule 7. Every forecast is what then happens, for every method, grade, ground, stagnation and attunement.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationForecastT44Test, "MurimCore.Cultivation.T_CORE_44_ForecastsHold",
                                 MurimCultivationMethodTest::Flags)

bool FMurimCultivationForecastT44Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodTest;

	struct FAttuning
	{
		int32 Left;
		int32 Span;
	};
	constexpr FAttuning Attunings[] = {{0, 0}, {4, 4}, {2, 4}, {1, 1}};
	for (const EPath Path : AllPaths)
	{
		for (int32 Case = 0; Case < 12 && !HasAnyErrors(); ++Case)
		{
			const int32 Style = Case / 4;
			const int32 Grade = Case % 4;
			if (Grade < StartGrade(Path, Style))
			{
				continue;
			}
			for (const EGround Ground : AllGrounds)
			{
				for (const double Stagnation : {0.0, 22.0, 25.0, 49.0, 79.0, 98.0})
				{
					for (const FAttuning& Attuning : Attunings)
					{
						for (const int32 Effort : {0, 350, 9999})
						{
							for (const int32 Stages : {29, 32})
							{
								const FMurimCultivationModel Start = Load(*this, {.Path = Path,
								                                                  .Style = Style,
								                                                  .Grade = Grade,
								                                                  .Stages = Stages,
								                                                  .Effort = Effort,
								                                                  .Stagnation = Stagnation,
								                                                  .Left = Attuning.Left,
								                                                  .Span = Attuning.Span});
								// The rules by hand
								int32 Sessions = 0;
								int32 Sum = Effort;
								int32 Left = Attuning.Left;
								double Residue = Stagnation;
								while (Sum < 10000)
								{
									const int32 Share =
									    Left > 0 ? 700 + 300 * (Attuning.Span - Left) / Attuning.Span : 1000;
									Sum += WorthOf(Grade, Style, Ground, BandOf(Residue), Share);
									Left = Left > 0 ? Left - 1 : 0;
									Residue = Style == Unorthodox ? std::fmin(100.0, Residue + 3.0) : Residue;
									++Sessions;
								}
								const FString Where = FString::Printf(
								    TEXT("Path %d, style %d, grade %d, ground %d, stagnation %g, attuning %d of %d, "
								         "effort %d, stage %d"),
								    Idx(Path), Style, Grade, Idx(Ground), Stagnation, Attuning.Left, Attuning.Span,
								    Effort, Stages);
								ExpectInt(*this, Start.GetRemainingSessions(Path, Ground), Sessions,
								          Where + TEXT(": remaining"));
								FMurimCultivationRank Next;
								Next.StagesEntered = Stages + 1;
								ExpectInt(*this, Start.GetSessionsTo(Path, Next, Ground), Sessions,
								          Where + TEXT(": to the next stage"));
								if (Ground == EGround::Ordinary)
								{
									ExpectInt(*this, Start.PreviewBreakthrough(Path).MissingSessions,
									          Stages == 32 ? Sessions : Start.GetSessionsTo(Path, {33}),
									          Where + TEXT(": to the trial"));
								}
								FMurimCultivationModel Whole = Start;
								ExpectInt(*this, Whole.Train(Path, 1000, Ground), Sessions, Where + TEXT(": used"));
								const FMurimCultivationPathState After = On(Whole, Path);
								ExpectInt(*this, After.StagesEntered, Stages == 32 ? 32 : 30, Where + TEXT(": stage"));
								ExpectInt(*this, After.Effort, Stages == 32 ? 10000 : Sum - 10000,
								          Where + TEXT(": effort"));
								ExpectInt(*this, After.ReattunementLeft, Left, Where + TEXT(": attunement"));
								ExpectNear(*this, After.Stagnation, Residue, Where + TEXT(": stagnation"));
								FMurimCultivationModel Single = Start;
								for (int32 Session = 0; Session < Sessions; ++Session)
								{
									Single.Train(Path, 1, Ground);
								}
								Expect(*this, Single.GetState() == Whole.GetState(), Where + TEXT(": one at a time"));
							}
						}
					}
				}
			}
		}
	}

	// Whole climbs: the forecast to every rank ahead, from the start and from the middle
	constexpr int32 Totals[3][3] = {{360, 360, 354}, {360, 316, 354}, {360, 316, 354}}; // On ordinary ground
	for (const EPath Path : AllPaths)
	{
		for (int32 Style = 0; Style < 3; ++Style)
		{
			for (const EGround Ground : AllGrounds)
			{
				for (const int32 From : {0, 10})
				{
					FMurimCultivationModel Model;
					Adopt(*this, Model, MethodOf(Path, Style));
					while (StagesOf(Model, Path) < From && !HasAnyErrors())
					{
						TakeStep(*this, Model, Path, Ground);
					}
					Model.Train(Path, From > 0 ? 3 : 0, Ground);
					const FMurimCultivationModel Start = Model;
					int32 Used = 0;
					for (int32 Stages = From + 1; Stages <= Summit && !HasAnyErrors(); ++Stages)
					{
						Used += TakeStep(*this, Model, Path, Ground);
						ExpectInt(*this, Start.GetSessionsTo(Path, {Stages}, Ground), Used,
						          FString::Printf(TEXT("Path %d, style %d, ground %d: from stage %d to %d"), Idx(Path),
						                          Style, Idx(Ground), From, Stages));
					}
					if (From == 0 && Ground == EGround::Ordinary)
					{
						ExpectInt(*this, Used, Totals[Idx(Path)][Style],
						          FString::Printf(TEXT("Path %d, style %d: the whole climb"), Idx(Path), Style));
					}
					ExpectInt(*this, Model.GetSessionsTo(Path, {From}, Ground), 0, TEXT("A rank already reached"));
				}
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-44: AC-022, rules 8 and 9. Prices and drains by grade, route and attunement. Capacity and recovery stay.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationPricesT44Test, "MurimCore.Cultivation.T_CORE_44_PricesAndDrains",
                                 MurimCultivationMethodTest::Flags)

bool FMurimCultivationPricesT44Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodTest;

	// Of a listed 100, by grade and by the number of traits of that nature
	constexpr double Paid[4][4] = {
	    {100.0, 0.0, 0.0, 0.0}, {97.0, 92.0, 0.0, 0.0}, {94.0, 89.0, 84.0, 0.0}, {90.0, 85.0, 80.0, 75.0}};
	for (const EPath Path : AllPaths)
	{
		for (int32 Style = 0; Style < 3; ++Style)
		{
			const int32 First = StartGrade(Path, Style);
			for (int32 Grade = First; Grade < 4; ++Grade)
			{
				for (int32 Routes = 0; Routes < 8; ++Routes)
				{
					if ((Routes >> Grade) != 0 || (First == 1 && (Routes & 1) != 0))
					{
						continue; // Only the steps that were taken
					}
					int32 Burst = First == 1 && Style == Unorthodox ? 1 : 0; // The lineage trait
					for (int32 Step = First; Step < Grade; ++Step)
					{
						Burst += (Routes >> Step) & 1;
					}
					for (const bool bAttuned : {true, false})
					{
						const FString Where =
						    FString::Printf(TEXT("Path %d, style %d, grade %d, routes %d, attuned %d"), Idx(Path),
						                    Style, Grade, Routes, bAttuned ? 1 : 0);
						const double Price = Paid[Grade][bAttuned ? Burst : 0];
						const double Drain = Paid[Grade][bAttuned ? Grade - Burst : 0];
						FPlace Place{.Path = Path, .Style = Style, .Grade = Grade, .Routes = Routes, .Reserve = 100.0};
						Place.Left = bAttuned ? 0 : 1;
						Place.Span = bAttuned ? 0 : 4;
						const FMurimCultivationModel Start = Load(*this, Place);
						ExpectInt(*this, Start.GetMethodTraits(MethodOf(Path, Style)).Num(), Grade,
						          Where + TEXT(": one trait for each grade above Common"));
						if (Grade > 0)
						{
							Expect(*this, Start.AreTraitsActive(Path) == bAttuned, Where + TEXT(": active traits"));
						}
						ExpectNear(*this, Start.GetPrice(Path, 100.0), Price, Where + TEXT(": price"));

						FMurimCultivationModel Spending = Start;
						Expect(*this, Spending.TrySpend(Path, 100.0), Where + TEXT(": a listed 100 is paid"));
						ExpectNear(*this, Spending.GetReserve(Path), 100.0 - Price, Where + TEXT(": what is left"));

						// To the last drop, and a little short of it
						Place.Reserve = Price;
						FMurimCultivationModel Exact = Load(*this, Place);
						Expect(*this, Exact.CanSpend(Path, 100.0) && Exact.TrySpend(Path, 100.0),
						       Where + TEXT(": the last of it"));
						ExpectNear(*this, Exact.GetReserve(Path), 0.0, Where + TEXT(": empty"));
						Place.Reserve = Price - 0.001;
						FMurimCultivationModel Short = Load(*this, Place);
						const FMurimCultivationState Before = Short.GetState();
						Expect(*this,
						       !Short.CanSpend(Path, 100.0) && !Short.TrySpend(Path, 100.0) &&
						           Short.GetState() == Before,
						       Where + TEXT(": a little short"));

						FMurimCultivationModel Holding = Start;
						Expect(*this, Holding.BeginSustainedArt(Path, 30.0) != 0, Where + TEXT(": a first art"));
						Expect(*this, Holding.BeginSustainedArt(Path, 70.0) != 0, Where + TEXT(": a second art"));
						ExpectNear(*this, Holding.GetDrainPerHour(Path), Drain, Where + TEXT(": drain"));
						Pass(Holding, EActivity::Combat, 0.5);
						ExpectNear(*this, Holding.GetReserve(Path), 100.0 - Drain / 2.0,
						           Where + TEXT(": after half an hour"));

						ExpectNear(*this, Start.GetReserveCapacity(Path), Path == EPath::Essence ? 12800.0 : 100.0,
						           Where + TEXT(": the capacity at Early 8"));
					}
				}
			}
		}
	}

	// The listed drains must have a finite sum, even where the method would save enough of it
	for (const EPath Path : AllPaths)
	{
		constexpr double Vast = 0.6 * std::numeric_limits<double>::max();
		FMurimCultivationModel Model = Load(*this, {.Path = Path, .Grade = 3});
		Expect(*this, Model.BeginSustainedArt(Path, Vast) != 0, TEXT("One vast art"));
		const double Drain = Model.GetDrainPerHour(Path);
		Expect(*this, std::isfinite(Drain), TEXT("Its drain is a number"));
		Expect(*this, Model.BeginSustainedArt(Path, Vast) == 0, TEXT("A second one passes every number"));
		Expect(*this, Model.GetDrainPerHour(Path) == Drain, TEXT("And adds nothing"));
	}

	// Recovery at Early 8 does not depend on the grade
	for (int32 Grade = 0; Grade < 4; ++Grade)
	{
		FMurimCultivationModel Body = Load(*this, {.Path = EPath::Body, .Grade = Grade, .Reserve = 0.0});
		Pass(Body, EActivity::Rest, 0.05);
		ExpectNear(*this, Body.GetReserve(EPath::Body), 20.0, TEXT("Three minutes of rest"));
		FMurimCultivationModel Essence = Load(*this, {.Path = EPath::Essence, .Grade = Grade, .Reserve = 0.0});
		Pass(Essence, EActivity::Circulation, 2.0);
		ExpectNear(*this, Essence.GetReserve(EPath::Essence), 3200.0, TEXT("Two hours of circulation"));
		FMurimCultivationModel Soul = Load(*this, {.Path = EPath::Soul, .Grade = Grade, .Reserve = 0.0});
		Pass(Soul, EActivity::Seclusion, 24.0);
		ExpectNear(*this, Soul.GetReserve(EPath::Soul), 25.0, TEXT("A day of seclusion"));
	}
	return !HasAnyErrors();
}

// T-CORE-44: AC-025, C11, rules 10 and 13. One, two and three paths at the same grade and style.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationCostsT44Test, "MurimCore.Cultivation.T_CORE_44_CostOfOneTwoAndThree",
                                 MurimCultivationMethodTest::Flags)

bool FMurimCultivationCostsT44Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodTest;

	constexpr double Materials[] = {6.0, 7.5, 6.0};
	constexpr int32 Climbs[3][3] = {{360, 360, 354}, {360, 316, 354}, {360, 316, 354}}; // By path and style
	for (int32 Style = 0; Style < 3; ++Style)
	{
		for (int32 Count = 1; Count <= 3; ++Count)
		{
			FMurimCultivationModel Model;
			int32 Used[3] = {};
			for (int32 Path = 0; Path < Count; ++Path)
			{
				Adopt(*this, Model, MethodOf(AllPaths[Path], Style));
			}
			for (int32 Stage = 0; Stage < Summit && !HasAnyErrors(); ++Stage)
			{
				double Measures = 0.0;
				int32 Round = 0;
				for (int32 Path = 0; Path < Count; ++Path)
				{
					// Neither the other paths nor the strain they put on the heart change a price
					Measures += Model.GetMaterialsPerStage(AllPaths[Path]);
					const FMurimCultivationState Before = Model.GetState();
					const int32 Sessions = TakeStep(*this, Model, AllPaths[Path]);
					Round += Sessions;
					Used[Path] += Sessions;
					for (int32 Other = 0; Other < 3; ++Other)
					{
						Expect(*this, Other == Path || On(Model, AllPaths[Other]) == Before.Paths[Other],
						       TEXT("A paused path stays as it is"));
					}
				}
				ExpectNear(*this, Measures, Count * Materials[Style], TEXT("Materials for a stage"));
				if (Style == Orthodox)
				{
					ExpectInt(*this, Round, 10 * Count, TEXT("Sessions for a stage"));
				}
			}
			for (int32 Path = 0; Path < Count; ++Path)
			{
				ExpectInt(*this, Used[Path], Climbs[Path][Style],
				          FString::Printf(TEXT("Style %d, path %d of %d: the climb"), Style, Path + 1, Count));
			}
		}
	}

	// A grade changes no quote. The practiced method does.
	for (const EPath Path : AllPaths)
	{
		for (int32 Style = 0; Style < 3; ++Style)
		{
			const FMurimCultivationModel Model = Load(*this, {.Path = Path, .Style = Style, .Grade = 3});
			ExpectNear(*this, Model.GetMaterialsPerStage(Path), Materials[Style], TEXT("A Supreme quote"));
		}
	}
	FMurimCultivationConfig Config;
	Config.Methods.MaterialsPerStage = 10.0;
	Config.Methods.SelfReliantMaterialRate = 1.5;
	FMurimCultivationModel Tuned(Config);
	Adopt(*this, Tuned, EMethod::BellowsIronInnerFurnace);
	Adopt(*this, Tuned, EMethod::BellThroughMarketListening);
	ExpectNear(*this, Tuned.GetMaterialsPerStage(EPath::Body), 15.0, TEXT("A tuned Self-Reliant quote"));
	ExpectNear(*this, Tuned.GetMaterialsPerStage(EPath::Soul), 10.0, TEXT("A tuned Orthodox quote"));
	return !HasAnyErrors();
}

// T-CORE-44: AC-026, rule 12. Hours in which circulation fills Essence, by style and ground.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationGroundT44Test, "MurimCore.Cultivation.T_CORE_44_GroundAndCirculation",
                                 MurimCultivationMethodTest::Flags)

bool FMurimCultivationGroundT44Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodTest;

	constexpr double Hours[3][3] = {{8.0, 4.0, 16.0}, {8.0, 6.4, 64.0 / 7.0}, {8.0, 8.0, 16.0}};
	for (int32 Style = 0; Style < 3; ++Style)
	{
		for (const EGround Ground : AllGrounds)
		{
			for (const double Stagnation : {0.0, 100.0}) // Only training is slowed by it
			{
				const FString Where =
				    FString::Printf(TEXT("Style %d, ground %d, stagnation %g"), Style, Idx(Ground), Stagnation);
				const double Full = Hours[Style][Idx(Ground)];
				FMurimCultivationModel Model = Load(*this, {.Path = EPath::Essence,
				                                            .Style = Style,
				                                            .Grade = 1,
				                                            .Stages = 25,
				                                            .Reserve = 0.0,
				                                            .Stagnation = Stagnation});
				Pass(Model, EActivity::Circulation, Full / 4.0, EPath::Body, Ground);
				ExpectNear(*this, Model.GetReserve(EPath::Essence), 1600.0, Where + TEXT(": a quarter"));
				Pass(Model, EActivity::Circulation, Full * 0.74, EPath::Body, Ground);
				ExpectNear(*this, Model.GetReserve(EPath::Essence), 6336.0, Where + TEXT(": nearly full"));
				Pass(Model, EActivity::Circulation, Full * 0.02, EPath::Body, Ground);
				ExpectNear(*this, Model.GetReserve(EPath::Essence), 6400.0, Where + TEXT(": full"));
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-44: AC-022, C26, rule 10. No grade opens a gate, and no grade shuts one.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationNoGateT44Test, "MurimCore.Cultivation.T_CORE_44_NoGradeOpensAGate",
                                 MurimCultivationMethodTest::Flags)

bool FMurimCultivationNoGateT44Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodTest;

	constexpr EMurimDaoDepth Depths[] = {EMurimDaoDepth::Understanding, EMurimDaoDepth::Embodiment,
	                                     EMurimDaoDepth::Domain};
	constexpr int32 Peaks[] = {12, 24, 32};
	for (const EPath Path : AllPaths)
	{
		for (int32 Grade = 0; Grade < 4; ++Grade)
		{
			for (int32 Gate = 0; Gate < 3; ++Gate)
			{
				const FString Where = FString::Printf(TEXT("Path %d, grade %d, gate %d"), Idx(Path), Grade, Gate);
				FMurimCultivationModel Model =
				    Load(*this, {.Path = Path,
				                 .Grade = Grade,
				                 .Stages = Peaks[Gate],
				                 .Effort = 10000,
				                 .Depth = static_cast<EMurimDaoDepth>(Idx(Depths[Gate]) - 1)});
				const FMurimCultivationState Before = Model.GetState();
				Expect(*this, Model.PreviewBreakthrough(Path).RequiredDepth == Depths[Gate], Where + TEXT(": depth"));
				Expect(*this, Model.BeginBreakthrough(Path) == 0 && Model.GetState() == Before,
				       Where + TEXT(": one depth short"));
				Model.RecordDemonstration(Path, Depths[Gate]);
				const int32 Trial = Model.BeginBreakthrough(Path);
				Expect(*this, Trial != 0, Where + TEXT(": the exact depth"));
				ExpectInt(*this, StagesOf(Model, Path), Peaks[Gate], Where + TEXT(": the trial is not skipped"));
				Model.ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Success);
				ExpectInt(*this, StagesOf(Model, Path), Peaks[Gate] + 1, Where + TEXT(": the next realm"));
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-47: AC-027, EC-26, rules 11, 15 and 16. Session by session up to the ends of both scales.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationResidueT47Test, "MurimCore.Cultivation.T_CORE_47_ResidueBuildsUp",
                                 MurimCultivationMethodTest::Flags)

bool FMurimCultivationResidueT47Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodTest;

	for (const EPath Path : AllPaths)
	{
		FMurimCultivationModel Model;
		Adopt(*this, Model, MethodOf(Path, Unorthodox));
		int32 Trained = 0;
		while (Trained < 230 && !HasAnyErrors())
		{
			// What the present session is worth depends on the band before it: 9 clear, 10 clouded, the rest stagnant
			const int32 Worth = Trained < 9 ? 1438 : Trained < 19 ? 1222 : 1006;
			const FString Where = FString::Printf(TEXT("Path %d after %d sessions"), Idx(Path), Trained);
			ExpectNear(*this, Model.GetTrainingRate(Path), Worth / 1000.0, Where + TEXT(": the next session"));
			const EMurimStagnation Band = Trained <= 8    ? EMurimStagnation::Clear
			                              : Trained <= 18 ? EMurimStagnation::Clouded
			                              : Trained <= 26 ? EMurimStagnation::Stagnant
			                                              : EMurimStagnation::Blocked;
			Expect(*this, Model.GetStagnationBand(Path) == Band, Where + TEXT(": the band"));
			ExpectNear(*this, Model.GetStagnation(Path), Trained < 34 ? 3.0 * Trained : 100.0,
			           Where + TEXT(": stagnation"));
			const EMurimDaoHeart Heart = Trained <= 60    ? EMurimDaoHeart::Clear
			                             : Trained <= 130 ? EMurimDaoHeart::Unsettled
			                                              : EMurimDaoHeart::Strained;
			Expect(*this, Model.GetDaoHeartBand() == Heart, Where + TEXT(": the heart"));
			ExpectNear(*this, Model.GetDaoHeart(), Trained < 200 ? 100.0 - 0.5 * Trained : 0.0,
			           Where + TEXT(": the Dao Heart"));
			for (const EPath Other : AllPaths)
			{
				Expect(*this, Other == Path || On(Model, Other) == FMurimCultivationPathState{},
				       Where + TEXT(": the residue stays on its path"));
			}

			const int32 Stage = StagesOf(Model, Path);
			const int32 Effort = On(Model, Path).Effort;
			ExpectInt(*this, Model.Train(Path, 1), 1, Where + TEXT(": training goes on"));
			++Trained;
			if (StagesOf(Model, Path) == Stage && On(Model, Path).Effort < 10000)
			{
				ExpectInt(*this, On(Model, Path).Effort - Effort, Worth, Where + TEXT(": effort"));
			}
			if (IsThreshold(StagesOf(Model, Path)) && Model.GetRemainingSessions(Path) == 0)
			{
				TakeStep(*this, Model, Path); // Only the trial is left of it
			}
		}
	}

	// The other styles leave nothing
	for (const EPath Path : AllPaths)
	{
		for (const int32 Style : {Orthodox, SelfReliant})
		{
			FMurimCultivationModel Model;
			Adopt(*this, Model, MethodOf(Path, Style));
			Climb(*this, Model, Path, 9);
			ExpectNear(*this, Model.GetStagnation(Path), 0.0, TEXT("No stagnation"));
			ExpectNear(*this, Model.GetDaoHeart(), 100.0, TEXT("No strain"));
		}
	}

	// The heart is one for all three paths. Stagnation on one slows no other.
	FMurimCultivationModel Triple;
	Adopt(*this, Triple, EMethod::SaltScourBonePressure);
	Adopt(*this, Triple, EMethod::UndertowSiphonVerse);
	Adopt(*this, Triple, EMethod::BellThroughMarketListening);
	ExpectInt(*this, TakeStep(*this, Triple, EPath::Body), 7, TEXT("Seven sessions to the first realm"));
	ExpectInt(*this, Triple.Train(EPath::Body, 7), 7, TEXT("And seven more"));
	Triple.Train(EPath::Essence, 4);
	Triple.Train(EPath::Soul, 6);
	ExpectNear(*this, Triple.GetStagnation(EPath::Body), 42.0, TEXT("Fourteen sessions on Body"));
	ExpectNear(*this, Triple.GetStagnation(EPath::Essence), 12.0, TEXT("Four sessions on Essence"));
	ExpectNear(*this, Triple.GetStagnation(EPath::Soul), 0.0, TEXT("None on Soul"));
	ExpectNear(*this, Triple.GetDaoHeart(), 91.0, TEXT("Eighteen sessions on one heart"));
	ExpectNear(*this, Triple.GetTrainingRate(EPath::Body), 1.222, TEXT("Body is clouded"));
	ExpectNear(*this, Triple.GetTrainingRate(EPath::Essence), 1.438, TEXT("Essence is not"));
	ExpectNear(*this, Triple.GetTrainingRate(EPath::Soul), 1.0, TEXT("Nor is Soul"));
	return !HasAnyErrors();
}

// T-CORE-47: Rules 15 and 16. The marks from both sides, for every style.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationMarksT47Test, "MurimCore.Cultivation.T_CORE_47_MarksOfBothScales",
                                 MurimCultivationMethodTest::Flags)

bool FMurimCultivationMarksT47Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodTest;

	struct FMark
	{
		double At;
		EMurimStagnation Through;
		EMurimStagnation Above;
		int32 WorthThrough; // Of a Common Orthodox session
		int32 WorthAbove;
	};
	constexpr FMark Marks[] = {{25.0, EMurimStagnation::Clear, EMurimStagnation::Clouded, 1000, 850},
	                           {55.0, EMurimStagnation::Clouded, EMurimStagnation::Stagnant, 850, 700},
	                           {80.0, EMurimStagnation::Stagnant, EMurimStagnation::Blocked, 700, 700}};
	for (const EPath Path : AllPaths)
	{
		for (const FMark& Mark : Marks)
		{
			for (const double Offset : {-1.0, -1e-6, -1e-9, 0.0, 1e-9, 1e-6, 1.0})
			{
				const bool bAbove = Offset > 1e-7; // Within a billionth of the scale it is on the mark
				const FString Where = FString::Printf(TEXT("Path %d, %g%+g"), Idx(Path), Mark.At, Offset);
				FMurimCultivationModel Model = Load(*this, {.Path = Path, .Stagnation = Mark.At + Offset});
				Expect(*this, Model.GetStagnationBand(Path) == (bAbove ? Mark.Above : Mark.Through), Where);
				Expect(*this, Model.PreviewBreakthrough(Path).Stagnation == Model.GetStagnationBand(Path),
				       Where + TEXT(": the preview of a breakthrough"));
				Model.Train(Path, 1);
				ExpectInt(*this, On(Model, Path).Effort, bAbove ? Mark.WorthAbove : Mark.WorthThrough,
				          Where + TEXT(": the session"));
			}
		}
		for (const double Mark : {70.0, 35.0})
		{
			for (const double Offset : {-1.0, -1e-6, -1e-9, 0.0, 1e-9, 1e-6, 1.0})
			{
				const bool bBelow = Offset < -1e-7;
				const EMurimDaoHeart Want = Mark > 50.0
				                                ? (bBelow ? EMurimDaoHeart::Unsettled : EMurimDaoHeart::Clear)
				                                : (bBelow ? EMurimDaoHeart::Strained : EMurimDaoHeart::Unsettled);
				const FMurimCultivationModel Model = Load(*this, {.Path = Path, .DaoHeart = Mark + Offset});
				Expect(*this, Model.GetDaoHeartBand() == Want && Model.PreviewBreakthrough(Path).DaoHeart == Want,
				       FString::Printf(TEXT("A Dao Heart of %g%+g"), Mark, Offset));
			}
		}
		for (const double End : {0.0, 100.0})
		{
			const FMurimCultivationModel Model = Load(*this, {.Path = Path, .Stagnation = End, .DaoHeart = End});
			Expect(*this,
			       Model.GetStagnationBand(Path) == (End > 0.0 ? EMurimStagnation::Blocked : EMurimStagnation::Clear) &&
			           Model.GetDaoHeartBand() == (End > 0.0 ? EMurimDaoHeart::Clear : EMurimDaoHeart::Strained),
			       TEXT("The ends of both scales"));
		}
	}
	return !HasAnyErrors();
}

// T-CORE-47: AC-027, rules 15, 16 and 28. Time clears stagnation, and only reflection settles the heart.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationClearingT47Test, "MurimCore.Cultivation.T_CORE_47_TimeAndReflection",
                                 MurimCultivationMethodTest::Flags)

bool FMurimCultivationClearingT47Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodTest;

	for (const EPath Path : AllPaths)
	{
		for (const EActivity Activity : AllActivities)
		{
			const bool bReflects = Activity == EActivity::Reflection;
			const FString Where = FString::Printf(TEXT("Path %d, activity %d"), Idx(Path), Idx(Activity));
			FMurimCultivationState Heavy =
			    Craft({.Path = Path, .Style = Unorthodox, .Grade = 1, .Stagnation = 90.0, .DaoHeart = 40.0});
			const EPath Second = AllPaths[(Idx(Path) + 1) % 3];
			const FMurimCultivationState Other = Craft({.Path = Second, .Stagnation = 5.0});
			Heavy.Paths[Idx(Second)] = Other.Paths[Idx(Second)];
			for (int32 Style = 0; Style < 3; ++Style)
			{
				Heavy.Methods[Idx(MethodOf(Second, Style)) - 1] = Other.Methods[Idx(MethodOf(Second, Style)) - 1];
			}
			FMurimCultivationModel Model;
			Expect(*this, Model.RestoreState(Heavy), Where + TEXT(": the start loads"));
			Pass(Model, Activity, 6.0, Path);
			ExpectNear(*this, Model.GetStagnation(Path), 87.5, Where + TEXT(": six hours"));
			ExpectNear(*this, Model.GetStagnation(Second), 2.5, Where + TEXT(": the second path clears as well"));
			ExpectNear(*this, Model.GetDaoHeart(), bReflects ? 41.25 : 40.0, Where + TEXT(": the heart"));
			Pass(Model, Activity, 18.0, Path);
			ExpectNear(*this, Model.GetStagnation(Path), 80.0, Where + TEXT(": a day"));
			ExpectNear(*this, Model.GetStagnation(Second), 0.0, Where + TEXT(": nothing below zero"));
			ExpectNear(*this, Model.GetDaoHeart(), bReflects ? 45.0 : 40.0, Where + TEXT(": the heart after a day"));
			Pass(Model, Activity, 24.0 * 12.0, Path);
			ExpectNear(*this, Model.GetStagnation(Path), 0.0, Where + TEXT(": clear in the end"));
			ExpectNear(*this, Model.GetDaoHeart(), bReflects ? 100.0 : 40.0, Where + TEXT(": the heart in the end"));
			Pass(Model, Activity, -5.0, Path);
			ExpectNear(*this, Model.GetStagnation(Path), 0.0, Where + TEXT(": time does not run back"));
		}

		// On the way down the marks are met on the stroke, in one stretch or in single ticks
		constexpr double Tick = 1.0 / 1800.0;
		const FPlace Clouded{.Path = Path, .Style = Unorthodox, .Grade = 1, .Stagnation = 27.0, .DaoHeart = 69.5};
		FMurimCultivationModel Once = Load(*this, Clouded);
		Pass(Once, EActivity::Combat, 4.8);
		Expect(*this, Once.GetStagnationBand(Path) == EMurimStagnation::Clear, TEXT("27 is clear after 4.8 hours"));
		FMurimCultivationModel Ticking = Load(*this, Clouded);
		for (int32 Count = 0; Count < 8639; ++Count)
		{
			Pass(Ticking, EActivity::Combat, Tick);
		}
		Expect(*this, Ticking.GetStagnationBand(Path) == EMurimStagnation::Clouded, TEXT("A tick before, it is not"));
		Pass(Ticking, EActivity::Combat, Tick);
		Expect(*this, Ticking.GetStagnationBand(Path) == EMurimStagnation::Clear, TEXT("And then it is"));

		FMurimCultivationModel Calm = Load(*this, Clouded);
		for (int32 Count = 0; Count < 4319; ++Count)
		{
			Pass(Calm, EActivity::Reflection, Tick);
		}
		Expect(*this, Calm.GetDaoHeartBand() == EMurimDaoHeart::Unsettled, TEXT("A tick before 2.4 hours"));
		Pass(Calm, EActivity::Reflection, Tick);
		Expect(*this, Calm.GetDaoHeartBand() == EMurimDaoHeart::Clear, TEXT("69.5 is clear after 2.4 hours"));
	}

	// Reflection is rest for the blood and nothing for the other reserves
	FMurimCultivationState Tired = Craft({.Path = EPath::Body, .Reserve = 0.0});
	for (const EPath Path : {EPath::Essence, EPath::Soul})
	{
		const FMurimCultivationState Part = Craft({.Path = Path, .Reserve = 10.0});
		Tired.Paths[Idx(Path)] = Part.Paths[Idx(Path)];
		Tired.Methods[Idx(MethodOf(Path, Orthodox)) - 1] = Part.Methods[Idx(MethodOf(Path, Orthodox)) - 1];
	}
	FMurimCultivationModel Resting;
	Expect(*this, Resting.RestoreState(Tired), TEXT("A tired cultivator"));
	Pass(Resting, EActivity::Reflection, 0.125);
	ExpectNear(*this, Resting.GetReserve(EPath::Body), 50.0, TEXT("Blood Essence in reflection"));
	Pass(Resting, EActivity::Reflection, 24.0);
	ExpectNear(*this, Resting.GetReserve(EPath::Body), 100.0, TEXT("Blood Essence after a day of it"));
	ExpectNear(*this, Resting.GetReserve(EPath::Essence), 10.0, TEXT("Essence in reflection"));
	ExpectNear(*this, Resting.GetReserve(EPath::Soul), 10.0, TEXT("Soul Essence in reflection"));
	return !HasAnyErrors();
}

// T-CORE-47: AC-027, rules 17 and 18. The worst residue bars nothing, and turning away clears nothing.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationNoBarT47Test, "MurimCore.Cultivation.T_CORE_47_ResidueBarsNothing",
                                 MurimCultivationMethodTest::Flags)

bool FMurimCultivationNoBarT47Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodTest;

	for (const EPath Path : AllPaths)
	{
		const FPlace Worst{.Path = Path,
		                   .Style = Unorthodox,
		                   .Grade = 1,
		                   .Stages = 24,
		                   .Effort = 9000,
		                   .Stagnation = 100.0,
		                   .DaoHeart = 0.0};
		FMurimCultivationModel Trying = Load(*this, Worst);
		ExpectInt(*this, Trying.Train(Path, 10), 1, TEXT("Training goes on"));
		ExpectNear(*this, Trying.GetStagnation(Path), 100.0, TEXT("Not past 100"));
		ExpectNear(*this, Trying.GetDaoHeart(), 0.0, TEXT("Not below 0"));
		const FMurimBreakthroughPreview Preview = Trying.PreviewBreakthrough(Path);
		Expect(*this, Preview.CanBegin(), TEXT("The trial is open"));
		Expect(*this, Preview.Stagnation == EMurimStagnation::Blocked && Preview.DaoHeart == EMurimDaoHeart::Strained,
		       TEXT("The preview names both"));
		ExpectNear(*this, Preview.TribulationIntensity, 1.25, TEXT("And the storm"));
		Expect(*this,
		       Trying.ResolveBreakthrough(Path, Trying.BeginBreakthrough(Path), EMurimTrialOutcome::Success) &&
		           StagesOf(Trying, Path) == 25,
		       TEXT("The trial can be won"));
		ExpectNear(*this, Trying.GetStagnation(Path), 100.0, TEXT("A realm clears nothing"));

		FMurimCultivationModel Evolving = Load(*this, Worst);
		Evolving.RecordCatalyst(CatalystOf(Path, 1, 0));
		Expect(*this, Evolving.BeginEvolution(CatalystOf(Path, 1, 0)), TEXT("An evolution is open"));

		// To an Orthodox method after thirteen sessions: 39, a day later 29, and still clouded while it attunes
		FMurimCultivationModel Turning = Load(
		    *this, {.Path = Path, .Style = Unorthodox, .Grade = 1, .Stages = 6, .Stagnation = 39.0, .DaoHeart = 60.0});
		Turning.LearnMethod(MethodOf(Path, Orthodox));
		Expect(*this, Turning.BeginSwitch(MethodOf(Path, Orthodox)), TEXT("A switch is open"));
		ExpectNear(*this, Turning.GetStagnation(Path), 39.0, TEXT("Beginning it clears nothing"));
		Pass(Turning, EActivity::MethodSeclusion, 24.0, Path);
		Expect(*this, Turning.GetMethod(Path) == MethodOf(Path, Orthodox), TEXT("Orthodox now"));
		ExpectNear(*this, Turning.GetStagnation(Path), 29.0, TEXT("Only the day has cleared any"));
		ExpectNear(*this, Turning.GetDaoHeart(), 60.0, TEXT("The heart stays unsettled"));
		ExpectNear(*this, Turning.GetTrainingRate(Path), 0.723, TEXT("0.85 of a clouded 0.85"));
		ExpectInt(*this, Turning.Train(Path, 4), 4, TEXT("Four sessions to attune"));
		ExpectInt(*this, On(Turning, Path).Effort, 723 + 723 + 723 + 786, TEXT("All of them clouded"));
		ExpectNear(*this, Turning.GetStagnation(Path), 29.0, TEXT("Orthodox sessions add none"));
		ExpectNear(*this, Turning.GetDaoHeart(), 60.0, TEXT("And strain nothing"));
		ExpectNear(*this, Turning.GetTrainingRate(Path), 0.85, TEXT("Attuned and clouded"));
	}
	return !HasAnyErrors();
}

// T-CORE-47: AC-026, rules 11 and 14. The storm at 4, 7 and 9, by style alone.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationStormT47Test, "MurimCore.Cultivation.T_CORE_47_TribulationByStyle",
                                 MurimCultivationMethodTest::Flags)

bool FMurimCultivationStormT47Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodTest;

	constexpr double Storms[] = {1.0, 1.2, 1.25};
	for (const EPath Path : AllPaths)
	{
		for (int32 Style = 0; Style < 3; ++Style)
		{
			for (const int32 Grade : {1, 3})
			{
				for (int32 Realm = 1; Realm <= 8; ++Realm)
				{
					const bool bStorm = Realm == 3 || Realm == 6 || Realm == 8;
					const FMurimBreakthroughPreview Preview =
					    Load(*this, {.Path = Path, .Style = Style, .Grade = Grade, .Stages = Realm * 4})
					        .PreviewBreakthrough(Path);
					const FString Where =
					    FString::Printf(TEXT("Path %d, style %d, from Peak %d"), Idx(Path), Style, Realm);
					Expect(*this, Preview.bHeavenlyTribulation == bStorm, Where + TEXT(": a tribulation"));
					ExpectNear(*this, Preview.TribulationIntensity, bStorm ? Storms[Style] : 1.0,
					           Where + TEXT(": its strength"));
				}
				const FMurimCultivationModel Last =
				    Load(*this, {.Path = Path, .Style = Style, .Grade = Grade, .Stages = Summit});
				ExpectNear(*this, Last.PreviewBreakthrough(Path).TribulationIntensity, 1.0, TEXT("None at Peak 9"));
			}
		}
		const FMurimCultivationModel Empty;
		ExpectNear(*this, Empty.PreviewBreakthrough(Path).TribulationIntensity, 1.0, TEXT("None without a method"));
	}
	return !HasAnyErrors();
}

// T-CORE-47: AC-028, C26, rules 31 and 32. What witnesses make of a method. Harm to a resident is never lethal.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationStandingT47Test, "MurimCore.Cultivation.T_CORE_47_PublicStanding",
                                 MurimCultivationMethodTest::Flags)

bool FMurimCultivationStandingT47Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationMethodTest;

	const auto ExpectStanding =
	    [this](const FMurimPublicStanding& Got, int32 Style, double Heat, double Hostility, const FString& Where)
	{
		Expect(*this, Idx(Got.Regard) == Style, Where + TEXT(": the regard"));
		ExpectNear(*this, Got.YamenHeat, Style == Unorthodox ? Heat : 0.0, Where + TEXT(": heat"));
		ExpectNear(*this, Got.SectHostility, Style == Unorthodox ? Hostility : 0.0, Where + TEXT(": hostility"));
		Expect(*this,
		       Got.WorstResidentHarm ==
		           (Style == Unorthodox ? EMurimResidentHarm::Incapacitated : EMurimResidentHarm::None),
		       Where + TEXT(": the worst harm"));
	};
	FMurimCultivationConfig Config;
	Config.Methods.UnorthodoxYamenHeat = 7.0;
	Config.Methods.UnorthodoxSectHostility = 23.0;
	for (const EPath Path : AllPaths)
	{
		const FMurimPublicStanding Nothing = FMurimCultivationModel().GetPublicStanding(Path);
		Expect(*this,
		       Nothing.YamenHeat == 0.0 && Nothing.SectHostility == 0.0 &&
		           Nothing.WorstResidentHarm == EMurimResidentHarm::None,
		       TEXT("Without a method there is nothing to see"));
		for (int32 Style = 0; Style < 3; ++Style)
		{
			const FString Where = FString::Printf(TEXT("Path %d, style %d"), Idx(Path), Style);
			for (const int32 Grade : {1, 3})
			{
				const FMurimCultivationModel Model = Load(*this, {.Path = Path, .Style = Style, .Grade = Grade});
				const FMurimCultivationState Before = Model.GetState();
				ExpectStanding(Model.GetPublicStanding(Path), Style, 10.0, 10.0, Where);
				Expect(*this, Model.GetState() == Before, Where + TEXT(": asking leaves no mark"));
				for (const EPath Other : AllPaths)
				{
					Expect(*this, Other == Path || Model.GetPublicStanding(Other).YamenHeat == 0.0,
					       Where + TEXT(": the other paths"));
				}
			}
			FMurimCultivationModel Tuned(Config);
			Adopt(*this, Tuned, MethodOf(Path, Style));
			ExpectStanding(Tuned.GetPublicStanding(Path), Style, 7.0, 23.0, Where + TEXT(", tuned"));
		}

		// Witnesses see what is practiced, not what is known or under way
		FMurimCultivationModel Turning;
		Adopt(*this, Turning, MethodOf(Path, Orthodox));
		Turning.LearnMethod(MethodOf(Path, Unorthodox));
		ExpectStanding(Turning.GetPublicStanding(Path), Orthodox, 10.0, 10.0, TEXT("Known"));
		Turning.BeginSwitch(MethodOf(Path, Unorthodox));
		Pass(Turning, EActivity::MethodSeclusion, 23.0, Path);
		ExpectStanding(Turning.GetPublicStanding(Path), Orthodox, 10.0, 10.0, TEXT("Under way"));
		Pass(Turning, EActivity::MethodSeclusion, 1.0, Path);
		ExpectStanding(Turning.GetPublicStanding(Path), Unorthodox, 10.0, 10.0, TEXT("Practiced"));
	}
	return !HasAnyErrors();
}

#endif
