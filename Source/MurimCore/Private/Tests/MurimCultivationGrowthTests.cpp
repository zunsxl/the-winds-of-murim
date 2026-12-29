#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Containers/Array.h"
#include "Containers/UnrealString.h"
#include "Misc/AutomationTest.h"
#include "MurimCultivationModel.h"
#include "MurimRng.h"
#include <cmath>
#include <limits>

// Written from docs/specs/p2-2-cultivation-methods.md and docs/cultivation/methods-and-training.md, without sight of
// the model. Expected numbers are typed in, or worked out here in whole numbers.
namespace MurimCultivationGrowthTest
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

/** For sums over many thousand ticks. */
void ExpectClose(FAutomationTestBase& Test, double Got, double Want, const FString& What)
{
	if (!std::isfinite(Got) || std::fabs(Got - Want) > 1e-6)
	{
		Test.AddError(FString::Printf(TEXT("%s: got %.12g, expected %.12g"), *What, Got, Want));
	}
}

FString Name(EPath Path, int32 Style)
{
	return FString::Printf(TEXT("Path %d, style %d"), Idx(Path), Style);
}

/** What stands in the way, as bits. */
constexpr int32 Unknown = 1;
constexpr int32 NoMethod = 2;
constexpr int32 Practiced = 4;
constexpr int32 WrongGrade = 8;
constexpr int32 LowRealm = 16;
constexpr int32 UnderWay = 32;
constexpr int32 InTrial = 64;

int32 Bars(const FMurimMethodPreview& Preview)
{
	return (Preview.bUnknown ? Unknown : 0) | (Preview.bNoMethod ? NoMethod : 0) |
	       (Preview.bAlreadyPracticed ? Practiced : 0) | (Preview.bWrongGrade ? WrongGrade : 0) |
	       (Preview.bRealmTooLow ? LowRealm : 0) | (Preview.bChangeUnderWay ? UnderWay : 0) |
	       (Preview.bTrialActive ? InTrial : 0);
}

/** Exactly these things are named, and the refused start changes nothing. */
void ExpectNoEvolution(FAutomationTestBase& Test, FMurimCultivationModel& Model, ECatalyst Catalyst, int32 Want,
                       const FString& What)
{
	const FMurimCultivationState Before = Model.GetState();
	const FMurimMethodPreview Preview = Model.PreviewEvolution(Catalyst);
	ExpectInt(Test, Bars(Preview), Want, What + TEXT(": what stands in the way"));
	Expect(Test, !Preview.CanBegin() && !Model.BeginEvolution(Catalyst), What + TEXT(": it must not begin"));
	Expect(Test, Model.GetState() == Before, What + TEXT(": the refusal changed something"));
}

void ExpectNoSwitch(FAutomationTestBase& Test, FMurimCultivationModel& Model, EMethod Method, int32 Want,
                    const FString& What)
{
	const FMurimCultivationState Before = Model.GetState();
	const FMurimMethodPreview Preview = Model.PreviewSwitch(Method);
	ExpectInt(Test, Bars(Preview), Want, What + TEXT(": what stands in the way"));
	Expect(Test, !Preview.CanBegin() && !Model.BeginSwitch(Method), What + TEXT(": it must not begin"));
	Expect(Test, Model.GetState() == Before, What + TEXT(": the refusal changed something"));
}

void Evolve(FAutomationTestBase& Test, FMurimCultivationModel& Model, EPath Path, int32 Step, int32 Route)
{
	constexpr double Hours[] = {24.0, 36.0, 48.0};
	const ECatalyst Catalyst = CatalystOf(Path, Step, Route);
	Model.RecordCatalyst(Catalyst);
	Expect(Test, Model.BeginEvolution(Catalyst), FString::Printf(TEXT("Catalyst %d is rehearsed"), Idx(Catalyst)));
	Pass(Model, EActivity::MethodSeclusion, Hours[Step], Path);
	ExpectInt(Test, Idx(Model.GetMethodGrade(Model.GetMethod(Path))), Step + 1, TEXT("The grade after a rehearsal"));
}

/** To a known method, with as many sessions as it takes to attune if asked. */
void Turn(FAutomationTestBase& Test, FMurimCultivationModel& Model, EPath Path, int32 Style)
{
	Model.LearnMethod(MethodOf(Path, Style));
	Expect(Test, Model.BeginSwitch(MethodOf(Path, Style)), Name(Path, Style) + TEXT(": the switch begins"));
	Pass(Model, EActivity::MethodSeclusion, Model.GetMethodChangeHoursLeft(Path), Path);
	Expect(Test, Model.GetMethod(Path) == MethodOf(Path, Style), Name(Path, Style) + TEXT(": it is practiced"));
}

/** A new cultivator who has climbed this far on one path with its first method. */
FMurimCultivationModel Climber(FAutomationTestBase& Test, EPath Path, int32 Style, int32 Stages)
{
	FMurimCultivationModel Model;
	Adopt(Test, Model, MethodOf(Path, Style));
	Climb(Test, Model, Path, Stages);
	return Model;
}

// ---- Random play ----

enum class EMove : uint8
{
	Train,
	Show,
	Begin,
	Resolve,
	Spend,
	Wait,
	Learn,
	Meet,
	Switch,
	Evolve,
	Abandon
};

struct FMove
{
	EMove Kind = EMove::Train;
	EPath Path = EPath::Body;
	int32 Sessions = 0;
	int32 Style = 0;
	EGround Ground = EGround::Ordinary;
	EMurimDaoDepth Depth = EMurimDaoDepth::None;
	EMurimTrialOutcome Outcome = EMurimTrialOutcome::Success;
	ECatalyst Catalyst = ECatalyst::None;
	double Amount = 0.0;
	FMurimCultivationPastime Pastime;
};

FMove RollMove(FMurimRng& Rng)
{
	FMove Move;
	Move.Path = AllPaths[Rng.NextIntRange(0, 2)];
	Move.Style = Rng.NextIntRange(0, 2);
	Move.Ground = AllGrounds[Rng.NextIntRange(0, 2)];
	const int32 Kind = Rng.NextIntRange(0, 99);
	if (Kind < 24)
	{
		Move.Kind = EMove::Train;
		Move.Sessions = Rng.NextIntRange(-1, 9);
	}
	else if (Kind < 28)
	{
		Move.Kind = EMove::Show;
		Move.Depth = static_cast<EMurimDaoDepth>(Rng.NextIntRange(0, 5));
	}
	else if (Kind < 36)
	{
		Move.Kind = EMove::Begin;
	}
	else if (Kind < 44)
	{
		const int32 Roll = Rng.NextIntRange(0, 3);
		Move.Kind = EMove::Resolve;
		Move.Outcome = Roll < 2    ? EMurimTrialOutcome::Success
		               : Roll == 2 ? EMurimTrialOutcome::Failure
		                           : EMurimTrialOutcome::Overstrain;
	}
	else if (Kind < 48)
	{
		Move.Kind = EMove::Spend;
		Move.Amount = Rng.NextDouble01() * 60.0;
	}
	else if (Kind < 76)
	{
		Move.Kind = EMove::Wait;
		Move.Pastime.Activity =
		    Rng.NextIntRange(0, 1) == 0 ? EActivity::MethodSeclusion : static_cast<EActivity>(Rng.NextIntRange(0, 7));
		Move.Pastime.TreatedPath = Move.Path;
		Move.Pastime.Surroundings = Move.Ground;
		Move.Pastime.Hours = Rng.NextDouble01() * (Rng.NextIntRange(0, 1) == 0 ? 30.0 : 0.5);
	}
	else if (Kind < 79)
	{
		Move.Kind = EMove::Learn;
	}
	else if (Kind < 82)
	{
		Move.Kind = EMove::Meet;
		Move.Catalyst = static_cast<ECatalyst>(Rng.NextIntRange(0, 19));
	}
	else if (Kind < 87)
	{
		Move.Kind = EMove::Switch;
	}
	else if (Kind < 98)
	{
		Move.Kind = EMove::Evolve;
		Move.Catalyst = static_cast<ECatalyst>(Rng.NextIntRange(0, 19));
	}
	else
	{
		Move.Kind = EMove::Abandon;
	}
	return Move;
}

int32 Play(FMurimCultivationModel& Model, const FMove& Move)
{
	switch (Move.Kind)
	{
	case EMove::Train:
		return Model.Train(Move.Path, Move.Sessions, Move.Ground);
	case EMove::Show:
		Model.RecordDemonstration(Move.Path, Move.Depth);
		return 0;
	case EMove::Begin:
		return Model.BeginBreakthrough(Move.Path);
	case EMove::Resolve:
		return Model.ResolveBreakthrough(Move.Path, Model.GetActiveTrial(Move.Path), Move.Outcome) ? 1 : 0;
	case EMove::Spend:
		return Model.TrySpend(Move.Path, Move.Amount) ? 1 : 0;
	case EMove::Wait:
		Model.AdvanceTime(Move.Pastime);
		return 0;
	case EMove::Learn:
		Model.LearnMethod(MethodOf(Move.Path, Move.Style));
		return 0;
	case EMove::Meet:
		Model.RecordCatalyst(Move.Catalyst);
		return 0;
	case EMove::Switch:
		return Model.BeginSwitch(MethodOf(Move.Path, Move.Style)) ? 1 : 0;
	case EMove::Evolve:
		return Model.BeginEvolution(Move.Catalyst) ? 1 : 0;
	case EMove::Abandon:
		return Model.AbandonMethodChange(Move.Path) ? 1 : 0;
	}
	return 0;
}

// ---- Saved states ----

/** Places that a broken save can start from. */
enum class EBase : uint8
{
	Bare,      // No method and nothing trained
	Untrained, // A Common method, part way to the first realm
	Plain,     // A Common method at Mid 4 and no other
	Grown,     // A Grand method at Mid 4, the other two known and practiced before
	Attuning,  // One session into four
	Switching,
	Evolving,
	Residue // An Unorthodox method that has left its marks
};

constexpr EBase AllBases[] = {EBase::Bare,     EBase::Untrained, EBase::Plain,    EBase::Grown,
                              EBase::Attuning, EBase::Switching, EBase::Evolving, EBase::Residue};

FMurimCultivationState MakeBase(EPath Path, EBase Base)
{
	FPlace Place{.Path = Path, .Stages = 14, .Effort = 3000};
	Place.Stages = Base == EBase::Untrained ? 0 : 14;
	Place.Style = Base == EBase::Residue ? Unorthodox : Orthodox;
	Place.Grade = Base == EBase::Grown ? 2 : Base >= EBase::Attuning && Base != EBase::Switching ? 1 : 0;
	Place.Left = Base == EBase::Attuning ? 3 : 0;
	Place.Span = Base == EBase::Attuning ? 4 : 0;
	Place.Stagnation = Base == EBase::Residue ? 30.0 : 0.0;
	Place.DaoHeart = Base == EBase::Residue ? 60.0 : 100.0;
	FMurimCultivationState State = Base == EBase::Bare ? FMurimCultivationState{} : Craft(Place);
	// The other two paths hold real progress, and every catalyst has been met
	for (const EPath Other : AllPaths)
	{
		if (Other != Path)
		{
			const FMurimCultivationState Part = Craft({.Path = Other, .Stages = 6, .Effort = 2000});
			State.Paths[Idx(Other)] = Part.Paths[Idx(Other)];
			State.Methods[Idx(MethodOf(Other, Orthodox)) - 1] = Part.Methods[Idx(MethodOf(Other, Orthodox)) - 1];
		}
	}
	for (bool& bMet : State.bCatalystsMet)
	{
		bMet = true;
	}
	FMurimCultivationPathState& Mine = State.Paths[Idx(Path)];
	for (const int32 Style : {SelfReliant, Unorthodox})
	{
		FMurimKnownMethod& Second = State.Methods[Idx(MethodOf(Path, Style)) - 1];
		if (Base == EBase::Grown || (Base == EBase::Switching && Style == SelfReliant))
		{
			Second.bKnown = true;
			Second.bAttunedBefore = Base == EBase::Grown;
		}
	}
	if (Base == EBase::Switching)
	{
		Mine.NextMethod = MethodOf(Path, SelfReliant);
		Mine.ChangeHoursLeft = 10.0;
	}
	if (Base == EBase::Evolving)
	{
		Mine.NextCatalyst = CatalystOf(Path, 1, 1);
		Mine.ChangeHoursLeft = 10.0;
	}
	return State;
}

struct FBreak
{
	const TCHAR* What;
	EBase Base;
	void (*Apply)(FMurimCultivationState& State, FMurimCultivationPathState& Mine, EPath Path);
};

FMurimKnownMethod& Known(FMurimCultivationState& State, EPath Path, int32 Style)
{
	return State.Methods[Idx(MethodOf(Path, Style)) - 1];
}

EPath NextPath(EPath Path)
{
	return AllPaths[(Idx(Path) + 1) % 3];
}
} // namespace MurimCultivationGrowthTest

// T-CORE-45: AC-023, rules 19 to 21 and 30. Each step of each method by both routes, refused a stage too early.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationStepsT45Test, "MurimCore.Cultivation.T_CORE_45_EveryStepByBothRoutes",
                                 MurimCultivationGrowthTest::Flags)

bool FMurimCultivationStepsT45Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationGrowthTest;

	constexpr int32 Realms[] = {2, 4, 7};
	constexpr double Hours[] = {24.0, 36.0, 48.0};
	constexpr double Rates[4][3] = {{1.0, 1.0, 0.0}, {1.15, 1.15, 1.438}, {1.3, 1.3, 1.625}, {1.5, 1.5, 1.875}};
	constexpr double Materials[] = {6.0, 7.5, 6.0};
	for (const EPath Path : AllPaths)
	{
		for (int32 Style = 0; Style < 3; ++Style)
		{
			for (int32 Route = 0; Route < 2 && !HasAnyErrors(); ++Route)
			{
				FMurimCultivationModel Model = Climber(*this, Path, Style, 0);
				const EMethod Method = MethodOf(Path, Style);
				for (int32 Step = StartGrade(Path, Style); Step < 3; ++Step)
				{
					// The route of this step is under test. The steps after it take the other one, and so on.
					const ECatalyst Catalyst = CatalystOf(Path, Step, (Route + Step) % 2);
					const FString Where = Name(Path, Style) + FString::Printf(TEXT(", catalyst %d"), Idx(Catalyst));
					Climb(*this, Model, Path, (Realms[Step] - 1) * 4);
					Model.RecordCatalyst(Catalyst); // Met before its realm
					ExpectNoEvolution(*this, Model, Catalyst, LowRealm, Where + TEXT(", a stage too early"));
					TakeStep(*this, Model, Path);

					const FMurimMethodPreview Preview = Model.PreviewEvolution(Catalyst);
					ExpectInt(*this, Bars(Preview), 0, Where + TEXT(": the way is free"));
					Expect(*this, Preview.Method == Method, Where + TEXT(": the same method"));
					ExpectInt(*this, Idx(Preview.Grade), Step + 1, Where + TEXT(": one grade higher"));
					ExpectNear(*this, Preview.SeclusionHours, Hours[Step], Where + TEXT(": hours"));
					ExpectInt(*this, Preview.ReattunementSessions, 0, Where + TEXT(": nothing to attune"));
					ExpectNear(*this, Preview.FirstTrainingRate, Rates[Step + 1][Style], Where + TEXT(": first"));
					ExpectNear(*this, Preview.FullTrainingRate, Rates[Step + 1][Style], Where + TEXT(": attuned"));
					ExpectNear(*this, Preview.MaterialsPerStage, Materials[Style], Where + TEXT(": materials"));
					ExpectInt(*this, Preview.RequiredRealm, Realms[Step], Where + TEXT(": realm"));

					FMurimCultivationState Want = Model.GetState();
					Expect(*this, Model.BeginEvolution(Catalyst), Where + TEXT(": it begins"));
					Want.Paths[Idx(Path)].NextCatalyst = Catalyst;
					Want.Paths[Idx(Path)].ChangeHoursLeft = Hours[Step];
					Expect(*this, Model.GetState() == Want, Where + TEXT(": beginning changes nothing else"));

					Pass(Model, EActivity::MethodSeclusion, Hours[Step] - 0.5, Path);
					ExpectNear(*this, Model.GetMethodChangeHoursLeft(Path), 0.5, Where + TEXT(": half an hour left"));
					ExpectInt(*this, Idx(Model.GetMethodGrade(Method)), Step, Where + TEXT(": not yet"));
					Pass(Model, EActivity::MethodSeclusion, 0.5, Path);
					Want.Paths[Idx(Path)].NextCatalyst = ECatalyst::None;
					Want.Paths[Idx(Path)].ChangeHoursLeft = 0.0;
					Want.Methods[Idx(Method) - 1].Absorbed[Step] = Catalyst;
					// The hours have cleared some of what Unorthodox practice left
					ExpectNear(*this, Model.GetStagnation(Path),
					           std::fmax(0.0, Want.Paths[Idx(Path)].Stagnation - Hours[Step] * 10.0 / 24.0),
					           Where + TEXT(": stagnation"));
					Want.Paths[Idx(Path)].Stagnation = Model.GetStagnation(Path);
					Expect(*this, Model.GetState() == Want, Where + TEXT(": only the grade has changed"));
					ExpectInt(*this, Idx(Model.GetMethodGrade(Method)), Step + 1, Where + TEXT(": the next grade"));
					Expect(*this, Model.AreTraitsActive(Path), Where + TEXT(": the trait works at once"));

					const TArray<FMurimMethodTrait> Traits = Model.GetMethodTraits(Method);
					const FMurimCatalystEntry* Entry = MurimCultivation::FindCatalyst(Catalyst);
					ExpectInt(*this, Traits.Num(), Step + 1, Where + TEXT(": one more trait"));
					Expect(*this,
					       Traits.Num() == Step + 1 && Entry != nullptr &&
					           Traits.ContainsByPredicate(
					               [Entry](const FMurimMethodTrait& Trait)
					               {
						               return FString(Trait.Name) == Entry->Trait.Name &&
						                      Trait.Nature == Entry->Trait.Nature;
					               }),
					       Where + TEXT(": the trait of its route"));

					// The other route of the same step has nothing left to give
					const ECatalyst Other = CatalystOf(Path, Step, 1 - (Route + Step) % 2);
					Model.RecordCatalyst(Other);
					ExpectNoEvolution(*this, Model, Other, WrongGrade, Where + TEXT(": the other route afterwards"));
				}
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-45: AC-021, AC-023, C01, C26. All eight ways to Supreme, and none of them, from untrained to Peak 9.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationWaysT45Test, "MurimCore.Cultivation.T_CORE_45_EveryWayToPeakNine",
                                 MurimCultivationGrowthTest::Flags)

bool FMurimCultivationWaysT45Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationGrowthTest;

	constexpr int32 Unevolved = 8;
	constexpr int32 EvolutionStages[] = {5, 13, 25}; // Early 2, 4 and 7
	for (const EPath Path : AllPaths)
	{
		for (const int32 Style : {Orthodox, SelfReliant})
		{
			const int32 First = StartGrade(Path, Style);
			TArray<FString> Ways;
			for (int32 Routes = 0; Routes <= Unevolved && !HasAnyErrors(); ++Routes)
			{
				if (First == 1 && Routes < Unevolved && (Routes & 1) != 0)
				{
					continue; // It has no first step to take
				}
				const FString Where = Name(Path, Style) + FString::Printf(TEXT(", routes %d"), Routes);
				const EMethod Method = MethodOf(Path, Style);
				FMurimCultivationModel Model = Climber(*this, Path, Style, 0);
				const FMurimCultivationState Start = Model.GetState();
				int32 Used = 0;
				int32 Burst = 0;
				for (int32 Stages = 0; Stages < Summit && !HasAnyErrors(); ++Stages)
				{
					for (int32 Step = First; Step < 3 && Routes < Unevolved; ++Step)
					{
						if (Stages == EvolutionStages[Step])
						{
							Evolve(*this, Model, Path, Step, (Routes >> Step) & 1);
							Burst += (Routes >> Step) & 1;
						}
					}
					Used += TakeStep(*this, Model, Path);
				}
				// Evolved at the first chance: 50 ordinary sessions, 70 as Sect, 93 as Grand and 74 as Supreme
				const int32 Want = Routes == Unevolved ? (First == 0 ? 360 : 316) : (First == 0 ? 287 : 281);
				ExpectInt(*this, Used, Want, Where + TEXT(": sessions"));
				Expect(*this, Model.GetRank(Path).IsSummit() && Model.IsImmortal(), Where + TEXT(": Peak 9"));
				ExpectInt(*this, Idx(Model.GetMethodGrade(Method)), Routes == Unevolved ? First : 3,
				          Where + TEXT(": the grade"));
				for (const EPath Other : AllPaths)
				{
					Expect(*this, Other == Path || On(Model, Other) == Start.Paths[Idx(Other)],
					       Where + TEXT(": the other paths stay untrained"));
				}
				ExpectInt(*this, Model.Train(Path, 100), 0, Where + TEXT(": no more training"));
				ExpectInt(*this, Model.BeginBreakthrough(Path), 0, Where + TEXT(": no tenth realm"));
				if (Routes < Unevolved)
				{
					ExpectNear(*this, Model.GetPrice(Path, 100.0), 90.0 - 5.0 * Burst, Where + TEXT(": prices"));
					FString Way;
					for (const FMurimMethodTrait& Trait : Model.GetMethodTraits(Method))
					{
						Way += FString(Trait.Name) + TEXT("|");
					}
					Expect(*this, !Ways.Contains(Way), Where + TEXT(": the traits of another way"));
					Ways.Add(Way);
				}
			}
			ExpectInt(*this, Ways.Num(), First == 0 ? 8 : 4, Name(Path, Style) + TEXT(": different ways"));
		}
	}
	return !HasAnyErrors();
}

// T-CORE-45: Rules 19, 27 and 30. Everything that stands in the way of an evolution, alone and together.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationRefusalsT45Test, "MurimCore.Cultivation.T_CORE_45_EveryRefusal",
                                 MurimCultivationGrowthTest::Flags)

bool FMurimCultivationRefusalsT45Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationGrowthTest;

	for (const EPath Path : AllPaths)
	{
		const ECatalyst ToSect = CatalystOf(Path, 0, 0);
		const ECatalyst ToGrand = CatalystOf(Path, 1, 1);
		const ECatalyst ToSupreme = CatalystOf(Path, 2, 0);

		FMurimCultivationModel Early = Climber(*this, Path, Orthodox, 5);
		ExpectNoEvolution(*this, Early, ToSect, Unknown, TEXT("Never met"));
		Early.RecordCatalyst(CatalystOf(Path, 0, 1));
		ExpectNoEvolution(*this, Early, ToSect, Unknown, TEXT("Only the other route was met"));
		ExpectNoEvolution(*this, Early, ToSupreme, Unknown | WrongGrade | LowRealm, TEXT("Two steps too far"));
		Early.RecordCatalyst(ToSect);
		Early.LearnMethod(MethodOf(Path, SelfReliant));
		FMurimCultivationModel Turning = Early;
		Expect(*this, Turning.BeginSwitch(MethodOf(Path, SelfReliant)), TEXT("A switch begins"));
		ExpectNoEvolution(*this, Turning, ToSect, UnderWay, TEXT("During a switch"));
		FMurimCultivationModel Rehearsing = Early;
		Expect(*this, Rehearsing.BeginEvolution(ToSect), TEXT("An evolution begins"));
		ExpectNoEvolution(*this, Rehearsing, ToSect, UnderWay, TEXT("During the same evolution"));
		ExpectNoEvolution(*this, Rehearsing, CatalystOf(Path, 0, 1), UnderWay, TEXT("During another"));

		FMurimCultivationModel Higher = Climber(*this, Path, Orthodox, 13);
		Higher.RecordCatalyst(ToGrand);
		ExpectNoEvolution(*this, Higher, ToGrand, WrongGrade, TEXT("A Common method cannot skip Sect"));

		// No method: the other paths' methods and progress do not help
		FMurimCultivationModel Without = Climber(*this, NextPath(Path), Orthodox, 5);
		const int32 Missing = Bars(Without.PreviewEvolution(ToSect));
		Expect(*this, (Missing & (Unknown | NoMethod)) == (Unknown | NoMethod), TEXT("Neither method nor catalyst"));
		Without.RecordCatalyst(ToSect);
		Without.LearnMethod(MethodOf(Path, Orthodox));
		const FMurimCultivationState Before = Without.GetState();
		const int32 Rest = Bars(Without.PreviewEvolution(ToSect));
		Expect(*this, (Rest & NoMethod) != 0 && (Rest & Unknown) == 0, TEXT("Known, but not practiced"));
		Expect(*this, !Without.BeginEvolution(ToSect) && Without.GetState() == Before, TEXT("It cannot evolve"));

		// During a trial, alone and with all the rest
		FMurimCultivationModel Trying = Climber(*this, Path, Orthodox, 8);
		Trying.RecordCatalyst(ToSect);
		Trying.LearnMethod(MethodOf(Path, SelfReliant));
		Trying.Train(Path, 10);
		FMurimCultivationModel Busy = Trying;
		Expect(*this, Trying.BeginBreakthrough(Path) != 0, TEXT("A trial"));
		ExpectNoEvolution(*this, Trying, ToSect, InTrial, TEXT("During a trial"));
		Expect(*this, Busy.BeginSwitch(MethodOf(Path, SelfReliant)) && Busy.BeginBreakthrough(Path) != 0,
		       TEXT("A trial during a switch"));
		ExpectNoEvolution(*this, Busy, ToSupreme, Unknown | WrongGrade | LowRealm | UnderWay | InTrial,
		                  TEXT("Everything at once"));

		// A trial and a change on this path bar nothing on another
		const EPath Other = NextPath(Path);
		Adopt(*this, Busy, MethodOf(Other, Orthodox));
		Climb(*this, Busy, Other, 5);
		Evolve(*this, Busy, Other, 0, 1);

		// An injury does not bar it either
		Trying.ResolveBreakthrough(Path, Trying.GetActiveTrial(Path), EMurimTrialOutcome::Overstrain);
		Expect(*this, Trying.IsInjured(Path), TEXT("Injured"));
		Evolve(*this, Trying, Path, 0, 0);
		ExpectNear(*this, Trying.GetInjuryHoursLeft(Path), 48.0, TEXT("And the injury is no nearer to healed"));

		// Supreme is the end
		FMurimCultivationModel Best = Load(*this, {.Path = Path, .Grade = 3, .Stages = Summit});
		for (int32 Step = 0; Step < 3; ++Step)
		{
			for (int32 Route = 0; Route < 2; ++Route)
			{
				Best.RecordCatalyst(CatalystOf(Path, Step, Route));
				ExpectNoEvolution(*this, Best, CatalystOf(Path, Step, Route), WrongGrade, TEXT("Beyond Supreme"));
			}
		}

		// And what is no catalyst does nothing
		for (const int32 Outside : {0, 19, 255})
		{
			const ECatalyst Nothing = static_cast<ECatalyst>(Outside);
			const FMurimCultivationState Kept = Early.GetState();
			Early.RecordCatalyst(Nothing);
			Expect(*this,
			       !Early.HasMetCatalyst(Nothing) && !Early.PreviewEvolution(Nothing).CanBegin() &&
			           !Early.BeginEvolution(Nothing) && Early.GetState() == Kept,
			       FString::Printf(TEXT("Catalyst %d is nothing"), Outside));
		}
	}
	return !HasAnyErrors();
}

// T-CORE-45: EC-23, rules 20 and 22. A humble method at realm 9, and one catalyst for every method of its path.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationLateT45Test, "MurimCore.Cultivation.T_CORE_45_LateAndForEveryMethod",
                                 MurimCultivationGrowthTest::Flags)

bool FMurimCultivationLateT45Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationGrowthTest;

	for (const EPath Path : AllPaths)
	{
		// Every catalyst is met while still untrained and stays met
		FMurimCultivationModel Model;
		for (int32 Step = 0; Step < 3; ++Step)
		{
			Model.RecordCatalyst(CatalystOf(Path, Step, 0));
			Model.RecordCatalyst(CatalystOf(Path, Step, 0));
			Expect(*this, Model.HasMetCatalyst(CatalystOf(Path, Step, 0)), TEXT("Met"));
			Expect(*this, !Model.HasMetCatalyst(CatalystOf(Path, Step, 1)), TEXT("The other route was not"));
			Expect(*this, !Model.HasMetCatalyst(CatalystOf(NextPath(Path), Step, 0)), TEXT("Nor another path's"));
		}
		Adopt(*this, Model, MethodOf(Path, Orthodox));
		Climb(*this, Model, Path, 33);
		Expect(*this, Idx(Model.GetMethodGrade(MethodOf(Path, Orthodox))) == 0, TEXT("Common at realm 9"));
		for (int32 Step = 0; Step < 3; ++Step)
		{
			const ECatalyst Catalyst = CatalystOf(Path, Step, 0);
			Expect(*this, Model.BeginEvolution(Catalyst), TEXT("A late step"));
			Pass(Model, EActivity::MethodSeclusion, 24.0 + 12.0 * Step, Path);
			ExpectInt(*this, Idx(Model.GetMethodGrade(MethodOf(Path, Orthodox))), Step + 1, TEXT("Still possible"));
			Expect(*this, Model.HasMetCatalyst(Catalyst), TEXT("Absorbing does not use it up"));
		}

		// The same catalysts serve the next method. Each keeps its own grade and traits.
		const int32 First = StartGrade(Path, SelfReliant);
		Turn(*this, Model, Path, SelfReliant);
		ExpectInt(*this, Idx(Model.GetMethodGrade(MethodOf(Path, SelfReliant))), First, TEXT("A method of its own"));
		for (int32 Step = First; Step < 3; ++Step)
		{
			Expect(*this, Model.BeginEvolution(CatalystOf(Path, Step, 0)), TEXT("The same experience again"));
			Pass(Model, EActivity::MethodSeclusion, 24.0 + 12.0 * Step, Path);
		}
		ExpectInt(*this, Idx(Model.GetMethodGrade(MethodOf(Path, SelfReliant))), 3, TEXT("A second Supreme"));
		Turn(*this, Model, Path, Unorthodox);
		ExpectInt(*this, Idx(Model.GetMethodGrade(MethodOf(Path, Unorthodox))), 1, TEXT("The third is still Sect"));
		ExpectInt(*this, Model.GetMethodTraits(MethodOf(Path, Unorthodox)).Num(), 1, TEXT("With its lineage"));
		ExpectInt(*this, Idx(Model.GetMethodGrade(MethodOf(Path, Orthodox))), 3, TEXT("The first keeps its grade"));
		ExpectInt(*this, Model.GetMethodTraits(MethodOf(Path, Orthodox)).Num(), 3, TEXT("And its traits"));
		Turn(*this, Model, Path, Orthodox);
		ExpectNear(*this, Model.GetTrainingRate(Path), 1.05, TEXT("Supreme when taken up again, and familiar"));
		ExpectInt(*this, Model.GetReattunementLeft(Path), 1, TEXT("One session"));
	}
	return !HasAnyErrors();
}

// T-CORE-46: AC-024, rules 23, 24 and 30. The hours of a switch at every kind of realm, and what the preview says.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationSwitchT46Test, "MurimCore.Cultivation.T_CORE_46_SwitchAtEveryRealm",
                                 MurimCultivationGrowthTest::Flags)

bool FMurimCultivationSwitchT46Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationGrowthTest;

	struct FRow
	{
		int32 Stages;
		double Hours;
	};
	// Untrained, Early 1, Early and Peak 3, Early 4, Peak 6, Early 7, Early and Peak 9
	constexpr FRow Rows[] = {{0, 24.0},  {1, 24.0},  {9, 24.0},  {12, 24.0}, {13, 48.0},
	                         {24, 48.0}, {25, 72.0}, {33, 72.0}, {36, 72.0}};
	for (const EPath Path : AllPaths)
	{
		for (const FRow& Row : Rows)
		{
			for (const int32 Style : {SelfReliant, Unorthodox})
			{
				const EMethod Old = MethodOf(Path, Orthodox);
				const EMethod New = MethodOf(Path, Style);
				const FString Where = Name(Path, Style) + FString::Printf(TEXT(", stage %d"), Row.Stages);
				FMurimCultivationModel Model = Climber(*this, Path, Orthodox, Row.Stages);
				Model.LearnMethod(New);
				const FMurimMethodPreview Preview = Model.PreviewSwitch(New);
				const bool bSect = StartGrade(Path, Style) == 1;
				ExpectInt(*this, Bars(Preview), 0, Where + TEXT(": the way is free"));
				Expect(*this, Preview.Method == New && Idx(Preview.Grade) == (bSect ? 1 : 0), Where + TEXT(": ahead"));
				ExpectNear(*this, Preview.SeclusionHours, Row.Hours, Where + TEXT(": hours"));
				ExpectInt(*this, Preview.ReattunementSessions, 4, Where + TEXT(": sessions to attune"));
				ExpectNear(*this, Preview.FirstTrainingRate, Style == Unorthodox ? 1.063 : 0.85,
				           Where + TEXT(": first"));
				ExpectNear(*this, Preview.FullTrainingRate,
				           Style == Unorthodox ? 1.438
				           : bSect             ? 1.15
				                               : 1.0,
				           Where + TEXT(": attuned"));
				ExpectNear(*this, Preview.MaterialsPerStage, Style == Unorthodox ? 6.0 : 7.5,
				           Where + TEXT(": materials"));
				ExpectInt(*this, Preview.RequiredRealm, 0, Where + TEXT(": no realm is asked for"));

				FMurimCultivationState Want = Model.GetState();
				Expect(*this, Model.BeginSwitch(New), Where + TEXT(": it begins"));
				Want.Paths[Idx(Path)].NextMethod = New;
				Want.Paths[Idx(Path)].ChangeHoursLeft = Row.Hours;
				Expect(*this, Model.GetState() == Want, Where + TEXT(": beginning changes nothing else"));
				Pass(Model, EActivity::MethodSeclusion, Row.Hours - 0.01, Path);
				Expect(*this, Model.GetMethod(Path) == Old, Where + TEXT(": the old one stays"));
				if (Row.Stages < Summit)
				{
					ExpectInt(*this, Model.Train(Path, 1), 1, Where + TEXT(": and can be practiced"));
					Want.Paths[Idx(Path)].Effort += 1000;
					ExpectInt(*this, On(Model, Path).Effort, Want.Paths[Idx(Path)].Effort, Where + TEXT(": as before"));
				}
				Pass(Model, EActivity::MethodSeclusion, 0.01, Path);
				Want.Paths[Idx(Path)].NextMethod = EMethod::None;
				Want.Paths[Idx(Path)].ChangeHoursLeft = 0.0;
				Want.Paths[Idx(Path)].Method = New;
				Want.Paths[Idx(Path)].ReattunementLeft = 4;
				Want.Paths[Idx(Path)].ReattunementSpan = 4;
				Expect(*this, On(Model, Path) == Want.Paths[Idx(Path)],
				       Where + TEXT(": the new one, and nothing else"));
				Expect(*this, !Model.AreTraitsActive(Path), Where + TEXT(": its traits wait"));
				ExpectNear(*this, Model.GetTrainingRate(Path), Preview.FirstTrainingRate,
				           Where + TEXT(": as foretold"));
			}
		}

		// The realm at the start counts, even if the next one is entered on the way
		FMurimCultivationModel Rising = Climber(*this, Path, Orthodox, 12);
		Rising.LearnMethod(MethodOf(Path, SelfReliant));
		Rising.BeginSwitch(MethodOf(Path, SelfReliant));
		Pass(Rising, EActivity::MethodSeclusion, 10.0, Path);
		TakeStep(*this, Rising, Path);
		ExpectNear(*this, Rising.GetMethodChangeHoursLeft(Path), 14.0, TEXT("Realm 4 adds no hours"));
		Pass(Rising, EActivity::MethodSeclusion, 14.0, Path);
		Expect(*this, Rising.GetMethod(Path) == MethodOf(Path, SelfReliant), TEXT("24 hours in all"));
		ExpectNear(*this, Rising.PreviewSwitch(MethodOf(Path, Orthodox)).SeclusionHours, 48.0,
		           TEXT("The next takes 48"));

		// What bars a switch
		FMurimCultivationModel Barred = Climber(*this, Path, Orthodox, 4);
		ExpectNoSwitch(*this, Barred, MethodOf(Path, SelfReliant), Unknown, TEXT("Never learned"));
		ExpectNoSwitch(*this, Barred, MethodOf(Path, Orthodox), Practiced, TEXT("Practiced already"));
		Barred.LearnMethod(MethodOf(Path, SelfReliant));
		Barred.Train(Path, 10);
		FMurimCultivationModel Trying = Barred;
		Trying.BeginBreakthrough(Path);
		ExpectNoSwitch(*this, Trying, MethodOf(Path, SelfReliant), InTrial, TEXT("During a trial"));
		Barred.BeginSwitch(MethodOf(Path, SelfReliant));
		ExpectNoSwitch(*this, Barred, MethodOf(Path, SelfReliant), UnderWay, TEXT("Under way already"));
		ExpectNoSwitch(*this, Barred, MethodOf(Path, Orthodox), Practiced | UnderWay, TEXT("Back before it is done"));
		Barred.BeginBreakthrough(Path);
		ExpectNoSwitch(*this, Barred, MethodOf(Path, Unorthodox), Unknown | UnderWay | InTrial, TEXT("All at once"));
		Trying.ResolveBreakthrough(Path, Trying.GetActiveTrial(Path), EMurimTrialOutcome::Overstrain);
		Expect(*this, Trying.BeginSwitch(MethodOf(Path, SelfReliant)), TEXT("An injury does not bar it"));
	}
	return !HasAnyErrors();
}

// T-CORE-46: AC-024, rules 9 and 24. The ramp of every grade session by session, its floor, and the traits after it.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationRampT46Test, "MurimCore.Cultivation.T_CORE_46_TheRampOfEveryGrade",
                                 MurimCultivationGrowthTest::Flags)

bool FMurimCultivationRampT46Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationGrowthTest;

	struct FRow
	{
		int32 Style;
		int32 Grade;
		int32 Span;
		EGround Ground;
		int32 Worth[5]; // The last once attuned
	};
	const FRow Rows[] = {{Orthodox, 0, 4, EGround::Ordinary, {850, 850, 850, 925, 1000}},
	                     {Orthodox, 1, 4, EGround::Ordinary, {850, 891, 978, 1064, 1150}},
	                     {Orthodox, 2, 4, EGround::Ordinary, {910, 1008, 1105, 1203, 1300}},
	                     {Orthodox, 3, 4, EGround::Ordinary, {1050, 1163, 1275, 1388, 1500}},
	                     {SelfReliant, 1, 4, EGround::Ordinary, {850, 891, 978, 1064, 1150}},
	                     {SelfReliant, 3, 4, EGround::Ordinary, {1050, 1163, 1275, 1388, 1500}},
	                     {Unorthodox, 1, 4, EGround::Ordinary, {1063, 1114, 1222, 1330, 1438}},
	                     {Unorthodox, 2, 4, EGround::Ordinary, {1138, 1259, 1381, 1503, 1625}},
	                     {Unorthodox, 3, 4, EGround::Ordinary, {1313, 1453, 1594, 1734, 1875}},
	                     // The floor holds for the grade. The ground still counts after it.
	                     {Orthodox, 1, 4, EGround::Thin, {680, 713, 782, 851, 920}},
	                     {Orthodox, 3, 4, EGround::Thin, {840, 930, 1020, 1110, 1200}},
	                     {Orthodox, 0, 4, EGround::Favorable, {935, 935, 935, 1018, 1100}},
	                     // One session for a familiar method
	                     {Orthodox, 0, 1, EGround::Ordinary, {850, 1000, 1000, 1000, 1000}},
	                     {Orthodox, 1, 1, EGround::Ordinary, {850, 1150, 1150, 1150, 1150}},
	                     {Orthodox, 2, 1, EGround::Ordinary, {910, 1300, 1300, 1300, 1300}},
	                     {Orthodox, 3, 1, EGround::Ordinary, {1050, 1500, 1500, 1500, 1500}}};
	for (const EPath Path : AllPaths)
	{
		for (const FRow& Row : Rows)
		{
			FMurimCultivationModel Model =
			    Load(*this, {.Path = Path, .Style = Row.Style, .Grade = Row.Grade, .Left = Row.Span, .Span = Row.Span});
			int32 Sum = 0;
			for (int32 Session = 0; Session < 5; ++Session)
			{
				const FString Where =
				    Name(Path, Row.Style) + FString::Printf(TEXT(", grade %d, span %d, ground %d, session %d"),
				                                            Row.Grade, Row.Span, Idx(Row.Ground), Session);
				ExpectInt(*this, Model.GetReattunementLeft(Path), Session < Row.Span ? Row.Span - Session : 0,
				          Where + TEXT(": left to attune"));
				ExpectNear(*this, Model.GetTrainingRate(Path, Row.Ground), Row.Worth[Session] / 1000.0,
				           Where + TEXT(": the rate"));
				if (Row.Grade > 0)
				{
					Expect(*this, Model.AreTraitsActive(Path) == (Session >= Row.Span), Where + TEXT(": traits"));
				}
				ExpectInt(*this, Model.Train(Path, 1, Row.Ground), 1, Where);
				Sum += Row.Worth[Session];
				ExpectInt(*this, On(Model, Path).Effort, Sum, Where + TEXT(": effort"));
			}
			ExpectInt(*this, On(Model, Path).ReattunementSpan, 0, TEXT("Nothing is left of the attunement"));
			Expect(*this, Model.GetState().Methods[Idx(MethodOf(Path, Row.Style)) - 1].bAttunedBefore,
			       TEXT("It is familiar from now on"));
		}

		// Over five sessions, 0.70 rises by 0.06 at a time
		FMurimCultivationConfig Config;
		Config.Methods.ReattunementSessions = 5;
		FMurimCultivationModel Longer(Config);
		Expect(*this, Longer.RestoreState(Craft({.Path = Path, .Grade = 3, .Left = 5, .Span = 5})), TEXT("Five"));
		for (const int32 Worth : {1050, 1140, 1230, 1320, 1410, 1500})
		{
			ExpectNear(*this, Longer.GetTrainingRate(Path), Worth / 1000.0, TEXT("A ramp of five sessions"));
			Longer.Train(Path, 1);
		}

		// Four sessions for a strange method, one for a familiar one. Left too soon, a method stays strange.
		FMurimCultivationModel Model = Climber(*this, Path, Orthodox, 5);
		Turn(*this, Model, Path, SelfReliant);
		ExpectInt(*this, Model.GetReattunementLeft(Path), 4, TEXT("A strange method"));
		Model.Train(Path, 2);
		Turn(*this, Model, Path, Orthodox);
		ExpectInt(*this, Model.GetReattunementLeft(Path), 1, TEXT("The first method was attuned from the start"));
		Turn(*this, Model, Path, SelfReliant);
		ExpectInt(*this, Model.GetReattunementLeft(Path), 4, TEXT("Two sessions did not make it familiar"));
		ExpectInt(*this, Model.Train(Path, 4), 4, TEXT("Now it is attuned"));
		ExpectInt(*this, Model.GetReattunementLeft(Path), 0, TEXT("All of it"));
		ExpectInt(*this, Model.PreviewSwitch(MethodOf(Path, Orthodox)).ReattunementSessions, 1,
		          TEXT("The familiar one was left before its session and stays familiar"));
		Turn(*this, Model, Path, Orthodox);
		ExpectInt(*this, Model.GetReattunementLeft(Path), 1, TEXT("One session back"));
		Turn(*this, Model, Path, SelfReliant);
		ExpectInt(*this, Model.GetReattunementLeft(Path), 1, TEXT("And one forth"));
	}
	return !HasAnyErrors();
}

// T-CORE-46: AC-024, C26, rules 21 and 26. In the middle of a realm nothing that was earned is lost.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationLosslessT46Test, "MurimCore.Cultivation.T_CORE_46_NothingIsLost",
                                 MurimCultivationGrowthTest::Flags)

bool FMurimCultivationLosslessT46Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationGrowthTest;

	for (const EPath Path : AllPaths)
	{
		// Mid 4 with 3 of 10 sessions, one failed trial, a spent reserve and some residue
		FMurimCultivationState Rich =
		    Craft({.Path = Path, .Stages = 14, .Effort = 3000, .Reserve = 40.0, .Stagnation = 50.0, .DaoHeart = 80.0});
		Rich.Paths[Idx(Path)].TrialsBegun = 5;
		for (const EPath Other : AllPaths)
		{
			if (Other != Path)
			{
				const FMurimCultivationState Part =
				    Craft({.Path = Other, .Stages = 7, .Effort = 6000, .Reserve = 100.0});
				Rich.Paths[Idx(Other)] = Part.Paths[Idx(Other)];
				Rich.Methods[Idx(MethodOf(Other, Orthodox)) - 1] = Part.Methods[Idx(MethodOf(Other, Orthodox)) - 1];
			}
		}
		Known(Rich, Path, SelfReliant).bKnown = true;
		Rich.bCatalystsMet[Idx(CatalystOf(Path, 0, 1)) - 1] = true;
		FMurimCultivationModel Start;
		Expect(*this, Start.RestoreState(Rich), TEXT("A rich life"));

		// 48 hours clear 20 of the stagnation and rest a body. Everything else is as it was.
		FMurimCultivationState Want = Rich;
		FMurimCultivationPathState& Mine = Want.Paths[Idx(Path)];
		Mine.Reserve = Path == EPath::Body ? 100.0 : 40.0;
		FMurimCultivationModel Turned = Start;
		Turn(*this, Turned, Path, SelfReliant);
		ExpectNear(*this, Turned.GetStagnation(Path), 30.0, TEXT("Two days have cleared 20"));
		Mine.Stagnation = Turned.GetStagnation(Path);
		Mine.Method = MethodOf(Path, SelfReliant);
		Mine.ReattunementLeft = 4;
		Mine.ReattunementSpan = 4;
		FMurimCultivationState Got = Turned.GetState();
		ExpectNear(*this, Got.Paths[Idx(Path)].Reserve, Mine.Reserve, TEXT("The reserve after a switch"));
		Got.Paths[Idx(Path)].Reserve = Mine.Reserve;
		Expect(*this, Got == Want, TEXT("A switch loses nothing"));

		// 24 hours for an evolution
		FMurimCultivationModel Grown = Start;
		Evolve(*this, Grown, Path, 0, 1);
		Want = Rich;
		Want.Paths[Idx(Path)].Reserve = Path == EPath::Body ? 100.0 : 40.0;
		ExpectNear(*this, Grown.GetStagnation(Path), 40.0, TEXT("A day has cleared 10"));
		Want.Paths[Idx(Path)].Stagnation = Grown.GetStagnation(Path);
		Known(Want, Path, Orthodox).Absorbed[0] = CatalystOf(Path, 0, 1);
		Got = Grown.GetState();
		ExpectNear(*this, Got.Paths[Idx(Path)].Reserve, Path == EPath::Body ? 100.0 : 40.0, TEXT("After an evolution"));
		Got.Paths[Idx(Path)].Reserve = Want.Paths[Idx(Path)].Reserve;
		Expect(*this, Got == Want, TEXT("An evolution loses nothing"));

		// An overstrained path at Peak 6
		FMurimCultivationModel Hurt = Climber(*this, Path, Orthodox, 24);
		Hurt.Train(Path, 10);
		Hurt.RecordDemonstration(Path, EMurimDaoDepth::Embodiment);
		Hurt.ResolveBreakthrough(Path, Hurt.BeginBreakthrough(Path), EMurimTrialOutcome::Overstrain);
		Turn(*this, Hurt, Path, SelfReliant);
		ExpectNear(*this, Hurt.GetInjuryHoursLeft(Path), 48.0, TEXT("The injury stays"));
		ExpectInt(*this, On(Hurt, Path).Effort, 10000, TEXT("The trained step stays"));
		ExpectInt(*this, On(Hurt, Path).TrialsBegun, 7, TEXT("The trials stay"));
		Expect(*this, Hurt.GetDemonstratedDepth(Path) == EMurimDaoDepth::Embodiment, TEXT("The insight stays"));

		// An evolution in the middle of an attunement leaves it where it was
		FMurimCultivationModel Both = Climber(*this, Path, Orthodox, 13);
		Turn(*this, Both, Path, SelfReliant);
		Both.Train(Path, 1);
		const int32 Step = StartGrade(Path, SelfReliant);
		Both.RecordCatalyst(CatalystOf(Path, Step, 0));
		const FMurimMethodPreview Preview = Both.PreviewEvolution(CatalystOf(Path, Step, 0));
		const double Next = Step == 0 ? 0.891 : 1.008; // 0.775 of 1.15 or of 1.30
		ExpectInt(*this, Preview.ReattunementSessions, 3, TEXT("The preview counts the sessions left"));
		ExpectNear(*this, Preview.FirstTrainingRate, Next, TEXT("And the session after it"));
		ExpectNear(*this, Preview.FullTrainingRate, Step == 0 ? 1.15 : 1.3, TEXT("And an attuned one"));
		Evolve(*this, Both, Path, Step, 0);
		ExpectInt(*this, Both.GetReattunementLeft(Path), 3, TEXT("Three sessions are left"));
		ExpectNear(*this, Both.GetTrainingRate(Path), Next, TEXT("The second session at the new grade"));
		Expect(*this, !Both.AreTraitsActive(Path), TEXT("The new trait waits as well"));
		Both.Train(Path, 3);
		Expect(*this, Both.AreTraitsActive(Path), TEXT("And works after the last session"));
		ExpectNear(*this, Both.GetTrainingRate(Path), Step == 0 ? 1.15 : 1.3, TEXT("All of the grade"));
	}
	return !HasAnyErrors();
}

// T-CORE-46: EC-22, AC-024, C03, rule 25. Sessions attune where nothing is left to train, and prove nothing.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationNoWorkT46Test, "MurimCore.Cultivation.T_CORE_46_AttuningWithoutWork",
                                 MurimCultivationGrowthTest::Flags)

bool FMurimCultivationNoWorkT46Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationGrowthTest;

	for (const EPath Path : AllPaths)
	{
		for (const int32 Stages : {0, 12, Summit})
		{
			for (const int32 Style : {SelfReliant, Unorthodox})
			{
				const FString Where = Name(Path, Style) + FString::Printf(TEXT(", stage %d"), Stages);
				FMurimCultivationModel Model = Climber(*this, Path, Orthodox, Stages);
				Model.Train(Path, 1000);
				Turn(*this, Model, Path, Style);
				FMurimCultivationState Want = Model.GetState();
				ExpectInt(*this, On(Model, Path).Effort, Stages == Summit ? 0 : 10000,
				          Where + TEXT(": all is trained"));
				ExpectInt(*this, Model.GetRemainingSessions(Path), 0, Where + TEXT(": nothing remains"));
				ExpectInt(*this, Model.PreviewBreakthrough(Path).MissingSessions, 0,
				          Where + TEXT(": nothing is missing"));
				ExpectInt(*this, Model.Train(Path, 1), 1, Where + TEXT(": one session attunes"));
				ExpectInt(*this, Model.Train(Path, 1000), 3, Where + TEXT(": and three more"));
				Want.Paths[Idx(Path)].ReattunementLeft = 0;
				Want.Paths[Idx(Path)].ReattunementSpan = 0;
				Want.Methods[Idx(MethodOf(Path, Style)) - 1].bAttunedBefore = true;
				Want.Paths[Idx(Path)].Stagnation = Style == Unorthodox ? 12.0 : 0.0; // They are sessions all the same
				Want.DaoHeart = Style == Unorthodox ? 98.0 : 100.0;
				Expect(*this, Model.GetState() == Want, Where + TEXT(": they train nothing"));
				ExpectInt(*this, Model.Train(Path, 1000), 0, Where + TEXT(": then no session is taken"));
				Expect(*this, Model.GetState() == Want, Where + TEXT(": and none leaves a mark"));
			}
		}

		// The call that trains the step stops there. The next one goes on attuning, though not during the trial.
		FMurimCultivationModel Last = Climber(*this, Path, Orthodox, 12);
		Last.Train(Path, 9);
		Last.RecordDemonstration(Path, EMurimDaoDepth::Understanding);
		Turn(*this, Last, Path, SelfReliant);
		ExpectInt(*this, Last.GetRemainingSessions(Path), 2, TEXT("Two sessions of 0.85 or a little more"));
		ExpectInt(*this, Last.Train(Path, 1000), 2, TEXT("The step is trained"));
		ExpectInt(*this, Last.GetReattunementLeft(Path), 2, TEXT("Two sessions still to attune"));
		const int32 Trial = Last.BeginBreakthrough(Path);
		Expect(*this, Trial != 0, TEXT("An attunement does not bar the trial"));
		ExpectInt(*this, Last.Train(Path, 1000), 0, TEXT("A trial takes no sessions"));
		ExpectInt(*this, Last.GetReattunementLeft(Path), 2, TEXT("Not even to attune"));
		Last.ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Failure);
		ExpectInt(*this, Last.Train(Path, 1000), 2, TEXT("Afterwards it goes on"));

		// However often it is repeated, none of this is a demonstration
		FMurimCultivationModel Model = Climber(*this, Path, Orthodox, 12);
		Model.Train(Path, 10);
		for (int32 Round = 0; Round < 6; ++Round)
		{
			Turn(*this, Model, Path, Round % 2 == 0 ? SelfReliant : Orthodox);
			ExpectInt(*this, Model.Train(Path, 1000), Round == 0 ? 4 : 1, TEXT("Attuning again and again"));
			Expect(*this, Model.GetDemonstratedDepth(Path) == EMurimDaoDepth::None, TEXT("Practice proves nothing"));
		}
		for (const EPath Other : AllPaths)
		{
			if (Other != Path)
			{
				Model.RecordDemonstration(Other, EMurimDaoDepth::Unity);
			}
		}
		Expect(*this, Model.GetDemonstratedDepth(Path) == EMurimDaoDepth::None && Model.BeginBreakthrough(Path) == 0,
		       TEXT("A demonstration elsewhere opens nothing here"));
		Model.RecordDemonstration(Path, EMurimDaoDepth::Understanding);
		Expect(*this, Model.BeginBreakthrough(Path) != 0, TEXT("One shown here does"));
	}
	return !HasAnyErrors();
}

// T-CORE-46: EC-20, EC-24, rules 8, 9 and 28. Held arts across a change, and the rest after it.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationHeldT46Test, "MurimCore.Cultivation.T_CORE_46_ArtsHeldAcrossAChange",
                                 MurimCultivationGrowthTest::Flags)

bool FMurimCultivationHeldT46Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationGrowthTest;

	for (const EPath Path : AllPaths)
	{
		// 24 hours at 2 under the Common method, then 10 at 1.94 while the Sect method attunes
		const int32 Style = Path == EPath::Body ? Unorthodox : SelfReliant;
		FMurimCultivationModel Model = Climber(*this, Path, Orthodox, 1);
		Model.LearnMethod(MethodOf(Path, Style));
		const int64 Art = Model.BeginSustainedArt(Path, 2.0);
		Expect(*this, Art != 0 && Model.BeginSwitch(MethodOf(Path, Style)), TEXT("An art is held, a switch begins"));
		ExpectNear(*this, Model.GetDrainPerHour(Path), 2.0, TEXT("By the old method"));
		Pass(Model, EActivity::MethodSeclusion, 34.0, Path);
		Expect(*this, Model.GetMethod(Path) == MethodOf(Path, Style) && Model.IsSustainingArt(Art),
		       TEXT("The change is done and the art goes on"));
		ExpectNear(*this, Model.GetDrainPerHour(Path), 1.94, TEXT("By the new method"));
		ExpectNear(*this, Model.GetReserve(Path), 32.6, TEXT("100 - 48 - 19.4"));
		Model.Train(Path, 4);
		// Attuned, a sustained trait saves another 5%. The burst trait of Salt-Scour does not.
		Pass(Model, EActivity::Combat, 10.0);
		ExpectNear(*this, Model.GetReserve(Path), Path == EPath::Body ? 13.2 : 14.2, TEXT("Ten hours later"));

		// An evolution: the new trait works from the moment it is done
		FMurimCultivationModel Rising = Climber(*this, Path, Orthodox, 5);
		Rising.RecordCatalyst(CatalystOf(Path, 0, 0));
		const double Full = Rising.GetReserve(Path);
		Rising.BeginSustainedArt(Path, 2.0);
		Rising.BeginEvolution(CatalystOf(Path, 0, 0));
		Pass(Rising, EActivity::MethodSeclusion, 34.0, Path);
		ExpectNear(*this, Rising.GetReserve(Path), Full - 48.0 - 18.4, TEXT("24 hours at 2 and 10 at 1.84"));
	}

	// The reserve runs dry after the change: 4 left at 3.88 an hour, and then the body rests
	FMurimCultivationModel Dry = Climber(*this, EPath::Body, Orthodox, 1);
	Dry.LearnMethod(EMethod::SaltScourBonePressure);
	const int64 Art = Dry.BeginSustainedArt(EPath::Body, 4.0);
	Dry.BeginSwitch(EMethod::SaltScourBonePressure);
	FMurimCultivationModel Later = Dry;
	Pass(Dry, EActivity::MethodSeclusion, 25.0, EPath::Body);
	ExpectNear(*this, Dry.GetReserve(EPath::Body), 0.12, TEXT("An hour after the change"));
	Expect(*this, Dry.IsSustainingArt(Art), TEXT("Still held"));
	Pass(Later, EActivity::MethodSeclusion, 25.1, EPath::Body);
	Expect(*this, !Later.IsSustainingArt(Art), TEXT("Over"));
	ExpectNear(*this, Later.GetReserve(EPath::Body), 400.0 * (1.1 - 4.0 / 3.88), TEXT("The rest of the time is rest"));

	// Without an art: blood recovers as at rest before and after the change, the other reserves not at all
	for (const EPath Path : AllPaths)
	{
		FMurimCultivationModel Model = Load(*this, {.Path = Path, .Stages = 1, .Reserve = 10.0});
		Model.LearnMethod(MethodOf(Path, SelfReliant));
		Model.BeginSwitch(MethodOf(Path, SelfReliant));
		Pass(Model, EActivity::MethodSeclusion, 0.1, Path);
		ExpectNear(*this, Model.GetReserve(Path), Path == EPath::Body ? 50.0 : 10.0, TEXT("Six minutes"));
		Pass(Model, EActivity::MethodSeclusion, 23.8, Path);
		if (Path == EPath::Body)
		{
			Model.TrySpend(Path, 90.0);
		}
		Pass(Model, EActivity::MethodSeclusion, 0.2, Path); // Half before the change and half after
		ExpectNear(*this, Model.GetReserve(Path), Path == EPath::Body ? 90.0 : 10.0, TEXT("Across the change"));
		Expect(*this, Model.GetMethod(Path) == MethodOf(Path, SelfReliant), TEXT("It is done"));
		Pass(Model, EActivity::MethodSeclusion, 100.0, Path);
		ExpectInt(*this, Model.GetReattunementLeft(Path), 4, TEXT("More seclusion attunes nothing"));
		ExpectNear(*this, Model.GetReserve(Path), Path == EPath::Body ? 100.0 : 10.0, TEXT("And is ordinary rest"));
	}
	return !HasAnyErrors();
}

// T-CORE-46: Rule 28. Single ticks, random parts or one stretch: the same change at the same moment.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationDividedT46Test, "MurimCore.Cultivation.T_CORE_46_AnyDivisionOfTime",
                                 MurimCultivationGrowthTest::Flags)

bool FMurimCultivationDividedT46Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationGrowthTest;

	constexpr double Tick = 1.0 / 1800.0;
	constexpr int32 ChangeTicks = 24 * 1800;
	for (const EPath Path : AllPaths)
	{
		for (const bool bEvolves : {true, false})
		{
			const FString Where =
			    FString::Printf(TEXT("Path %d, %s"), Idx(Path), bEvolves ? TEXT("evolution") : TEXT("switch"));
			FMurimCultivationModel Start =
			    Load(*this, {.Path = Path, .Stages = 5, .Reserve = 100.0, .Stagnation = 60.0, .DaoHeart = 90.0});
			Start.RecordCatalyst(CatalystOf(Path, 0, 0));
			const EMethod New = MethodOf(Path, Unorthodox); // Attuned before, but its trait waits for a session
			Expect(*this, bEvolves ? Start.BeginEvolution(CatalystOf(Path, 0, 0)) : Start.BeginSwitch(New),
			       Where + TEXT(": it begins"));
			Start.BeginSustainedArt(Path, 1.5);

			const auto IsDone = [&](const FMurimCultivationModel& Model)
			{ return bEvolves ? Idx(Model.GetMethodGrade(Model.GetMethod(Path))) == 1 : Model.GetMethod(Path) == New; };
			FMurimCultivationModel Once = Start;
			Pass(Once, EActivity::MethodSeclusion, 30.0, Path);

			FMurimCultivationModel Ticking = Start;
			for (int32 Count = 1; Count <= ChangeTicks + 6 * 1800; ++Count)
			{
				Pass(Ticking, EActivity::MethodSeclusion, Tick, Path);
				if (Count == ChangeTicks - 1)
				{
					Expect(*this, !IsDone(Ticking), Where + TEXT(": a tick too soon"));
				}
				else if (Count == ChangeTicks)
				{
					Expect(*this, IsDone(Ticking), Where + TEXT(": done on the stroke"));
				}
			}

			FMurimRng Rng(20261229ULL + static_cast<uint64>(Idx(Path)));
			FMurimCultivationModel Parts = Start;
			double Left = 30.0;
			while (Left > 0.0)
			{
				const double Part = std::fmin(Left, Rng.NextDouble01() * Rng.NextDouble01() * 3.0);
				Pass(Parts, EActivity::MethodSeclusion, Part, Path);
				Left -= Part;
			}

			// 24 hours at 1.5, then 6 at 92% after the sustained route or at 97% while attuning
			const double Reserve = bEvolves ? 100.0 - 36.0 - 8.28 : 100.0 - 36.0 - 8.73;
			for (const FMurimCultivationModel* Model : {&Once, &Ticking, &Parts})
			{
				Expect(*this, IsDone(*Model), Where + TEXT(": done"));
				ExpectNear(*this, Model->GetMethodChangeHoursLeft(Path), 0.0, Where + TEXT(": no hours left"));
				ExpectClose(*this, Model->GetReserve(Path), Reserve, Where + TEXT(": reserve"));
				ExpectClose(*this, Model->GetStagnation(Path), 47.5, Where + TEXT(": stagnation"));
				ExpectNear(*this, Model->GetDaoHeart(), 90.0, Where + TEXT(": the heart"));
				FMurimCultivationState Same = Model->GetState();
				Same.Paths[Idx(Path)].Reserve = On(Once, Path).Reserve;
				Same.Paths[Idx(Path)].Stagnation = On(Once, Path).Stagnation;
				Expect(*this, Same == Once.GetState(), Where + TEXT(": the same state"));
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-46: EC-21, rules 27 to 29. Trials, interruptions, other paths and giving up.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationPausedT46Test, "MurimCore.Cultivation.T_CORE_46_PausedAndAbandoned",
                                 MurimCultivationGrowthTest::Flags)

bool FMurimCultivationPausedT46Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationGrowthTest;

	for (const EPath Path : AllPaths)
	{
		for (const EMurimTrialOutcome Outcome :
		     {EMurimTrialOutcome::Success, EMurimTrialOutcome::Failure, EMurimTrialOutcome::Overstrain})
		{
			for (const bool bEvolves : {false, true})
			{
				const FString Where =
				    FString::Printf(TEXT("Path %d, outcome %d, evolves %d"), Idx(Path), Idx(Outcome), bEvolves ? 1 : 0);
				FMurimCultivationModel Model = Climber(*this, Path, Orthodox, 8);
				Model.Train(Path, 10);
				Model.LearnMethod(MethodOf(Path, SelfReliant));
				Model.RecordCatalyst(CatalystOf(Path, 0, 1));
				Expect(*this,
				       bEvolves ? Model.BeginEvolution(CatalystOf(Path, 0, 1))
				                : Model.BeginSwitch(MethodOf(Path, SelfReliant)),
				       Where + TEXT(": it begins"));
				Pass(Model, EActivity::MethodSeclusion, 10.0, Path);
				const int32 Trial = Model.BeginBreakthrough(Path);
				Expect(*this, Trial != 0, Where + TEXT(": a change does not bar the trial"));
				if (Path == EPath::Body)
				{
					Model.TrySpend(Path, 80.0);
				}
				const FMurimCultivationState During = Model.GetState();
				Pass(Model, EActivity::MethodSeclusion, 0.125, Path);
				if (Path == EPath::Body)
				{
					ExpectNear(*this, Model.GetReserve(Path), 70.0, Where + TEXT(": rest during the trial"));
				}
				Pass(Model, EActivity::MethodSeclusion, 50.0, Path);
				FMurimCultivationState After = Model.GetState();
				After.Paths[Idx(Path)].Reserve = During.Paths[Idx(Path)].Reserve;
				Expect(*this, After == During, Where + TEXT(": the change waits for the trial"));
				Expect(*this, Model.ResolveBreakthrough(Path, Trial, Outcome), Where + TEXT(": the trial ends"));
				ExpectNear(*this, Model.GetMethodChangeHoursLeft(Path), 14.0, Where + TEXT(": 14 hours are left"));
				Pass(Model, EActivity::MethodSeclusion, 13.9, Path);
				Expect(*this, Model.GetMethodChangeHoursLeft(Path) > 0.0, Where + TEXT(": not yet"));
				Pass(Model, EActivity::MethodSeclusion, 0.1, Path);
				ExpectNear(*this, Model.GetMethodChangeHoursLeft(Path), 0.0, Where + TEXT(": done"));
				Expect(*this,
				       Model.GetMethod(Path) == MethodOf(Path, bEvolves ? Orthodox : SelfReliant) &&
				           (!bEvolves || Idx(Model.GetMethodGrade(MethodOf(Path, Orthodox))) == 1),
				       Where + TEXT(": and it holds"));
				ExpectNear(*this, Model.GetInjuryHoursLeft(Path),
				           Outcome == EMurimTrialOutcome::Overstrain ? 48.0 : 0.0,
				           Where + TEXT(": seclusion heals nothing"));
			}
		}

		// Only method seclusion on this path counts. Two paths change one after the other.
		const EPath Other = NextPath(Path);
		FMurimCultivationModel Model = Climber(*this, Path, Orthodox, 5);
		Adopt(*this, Model, MethodOf(Other, Orthodox));
		for (const EPath Each : {Path, Other})
		{
			Model.LearnMethod(MethodOf(Each, SelfReliant));
			Expect(*this, Model.BeginSwitch(MethodOf(Each, SelfReliant)), TEXT("One change on each path"));
		}
		for (const EActivity Activity : {EActivity::Combat, EActivity::Lull, EActivity::Rest, EActivity::Circulation,
		                                 EActivity::Seclusion, EActivity::Rehabilitation, EActivity::Reflection})
		{
			Pass(Model, Activity, 30.0, Path);
		}
		ExpectNear(*this, Model.GetMethodChangeHoursLeft(Path), 24.0, TEXT("Other pastimes do not count"));
		for (int32 Part = 0; Part < 4; ++Part)
		{
			Pass(Model, EActivity::MethodSeclusion, 5.0, Path);
			Pass(Model, EActivity::Lull, 7.0);
		}
		ExpectNear(*this, Model.GetMethodChangeHoursLeft(Path), 4.0, TEXT("Twenty hours in four parts"));
		ExpectNear(*this, Model.GetMethodChangeHoursLeft(Other), 24.0, TEXT("None of them for the other path"));
		Pass(Model, EActivity::MethodSeclusion, 60.0, Path);
		Expect(*this, Model.GetMethod(Path) == MethodOf(Path, SelfReliant), TEXT("The first is done"));
		ExpectNear(*this, Model.GetMethodChangeHoursLeft(Other), 24.0, TEXT("What was left over is rest, no more"));
		for (const double Nothing : {0.0, -3.0, std::numeric_limits<double>::quiet_NaN()})
		{
			Pass(Model, EActivity::MethodSeclusion, Nothing, Other);
		}
		ExpectNear(*this, Model.GetMethodChangeHoursLeft(Other), 24.0, TEXT("No time is no time"));

		// Giving up costs the hours and nothing else
		for (const bool bEvolves : {false, true})
		{
			FMurimCultivationModel Wavering = Climber(*this, Path, Orthodox, 6);
			Wavering.Train(Path, 3);
			Wavering.LearnMethod(MethodOf(Path, SelfReliant));
			Wavering.RecordCatalyst(CatalystOf(Path, 0, 0));
			const FMurimCultivationState Before = Wavering.GetState();
			Expect(*this, !Wavering.AbandonMethodChange(Path) && Wavering.GetState() == Before,
			       TEXT("None to abandon"));
			const auto Begin = [&]
			{
				return bEvolves ? Wavering.BeginEvolution(CatalystOf(Path, 0, 0))
				                : Wavering.BeginSwitch(MethodOf(Path, SelfReliant));
			};
			Begin();
			Pass(Wavering, EActivity::MethodSeclusion, 23.0, Path);
			Expect(*this, !Wavering.AbandonMethodChange(Other), TEXT("Nothing on another path"));
			Expect(*this, Wavering.AbandonMethodChange(Path), TEXT("Abandoned"));
			Expect(*this, Wavering.GetState() == Before, TEXT("Everything else is as it was"));
			Expect(*this, !Wavering.AbandonMethodChange(Path), TEXT("Only once"));
			Pass(Wavering, EActivity::MethodSeclusion, 5.0, Path);
			Expect(*this, Wavering.GetState() == Before, TEXT("Nothing goes on by itself"));
			Expect(*this, Begin(), TEXT("It can begin again"));
			ExpectNear(*this, Wavering.GetMethodChangeHoursLeft(Path), 24.0, TEXT("From the start"));
		}
	}
	return !HasAnyErrors();
}

// T-CORE-46: Rule 26. Two busy paths stay bit for bit as they are while a third evolves, switches and trains.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationApartT46Test, "MurimCore.Cultivation.T_CORE_46_PathsStayApart",
                                 MurimCultivationGrowthTest::Flags)

bool FMurimCultivationApartT46Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationGrowthTest;

	for (const EPath Path : AllPaths)
	{
		const EPath Turning = NextPath(Path);
		const EPath Attuning = NextPath(Turning);
		FMurimCultivationModel Model;
		for (const EPath Each : {Turning, Attuning})
		{
			Adopt(*this, Model, MethodOf(Each, Orthodox));
			Climb(*this, Model, Each, 6);
			Model.LearnMethod(MethodOf(Each, SelfReliant));
			Expect(*this, Model.BeginSwitch(MethodOf(Each, SelfReliant)), TEXT("A change on each"));
		}
		Pass(Model, EActivity::MethodSeclusion, 11.0, Turning);
		Pass(Model, EActivity::MethodSeclusion, 24.0, Attuning);
		Model.Train(Attuning, 2);
		const FMurimCultivationState Before = Model.GetState();

		Adopt(*this, Model, MethodOf(Path, Orthodox));
		Climb(*this, Model, Path, 5);
		Evolve(*this, Model, Path, 0, 1);
		Turn(*this, Model, Path, Unorthodox);
		Climb(*this, Model, Path, 15);
		Model.BeginSwitch(MethodOf(Path, Orthodox));
		Model.AbandonMethodChange(Path);
		Expect(*this, Model.GetStagnation(Path) > 0.0 && Model.GetDaoHeart() < 100.0, TEXT("Enough has happened"));
		for (const EPath Other : {Turning, Attuning})
		{
			Expect(*this, On(Model, Other) == Before.Paths[Idx(Other)],
			       FString::Printf(TEXT("Path %d moved with path %d"), Idx(Other), Idx(Path)));
			for (int32 Style = 0; Style < 3; ++Style)
			{
				const int32 Index = Idx(MethodOf(Other, Style)) - 1;
				Expect(*this, Model.GetState().Methods[Index] == Before.Methods[Index], TEXT("So did its methods"));
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-48: AC-029, EC-25, C06, rule 33. Random lives saved and loaded after every move, beside one never saved and
// an NPC who does the same. The forecast is checked on the way.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationTwinsT48Test, "MurimCore.Cultivation.T_CORE_48_SavedAtAnyPoint",
                                 MurimCultivationGrowthTest::Flags)

bool FMurimCultivationTwinsT48Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationGrowthTest;

	int32 Switches = 0;
	int32 Evolutions = 0;
	int32 MidChange = 0;
	int32 MidAttunement = 0;
	int32 ChangeInTrial = 0;
	int32 Residue = 0;
	for (int32 Life = 0; Life < 6; ++Life)
	{
		FMurimRng Rng(48000ULL + static_cast<uint64>(Life));
		FMurimCultivationModel Unsaved;
		FMurimCultivationModel Saved;
		FMurimCultivationModel Npc;
		for (int32 Moves = 0; Moves < 4000; ++Moves)
		{
			const FMove Move = RollMove(Rng);
			const FString Where = FString::Printf(TEXT("Life %d, move %d of kind %d on path %d"), Life, Moves,
			                                      Idx(Move.Kind), Idx(Move.Path));
			const FMurimCultivationState Before = Unsaved.GetState();
			const int32 Answer = Play(Unsaved, Move);
			ExpectInt(*this, Play(Saved, Move), Answer, Where + TEXT(": the saved one answers differently"));
			ExpectInt(*this, Play(Npc, Move), Answer, Where + TEXT(": the NPC answers differently"));
			const FMurimCultivationState Now = Unsaved.GetState();
			Expect(*this, Npc.GetState() == Now, Where + TEXT(": the NPC went another way"));

			FMurimCultivationModel Loaded;
			Expect(*this, Loaded.RestoreState(Saved.GetState()), Where + TEXT(": a state from play was refused"));
			Saved = Loaded;
			Expect(*this, Saved.GetState() == Now, Where + TEXT(": the saved one went another way"));

			const FMurimCultivationPathState& Old = Before.Paths[Idx(Move.Path)];
			const FMurimCultivationPathState& New = Now.Paths[Idx(Move.Path)];
			Switches += Old.Method != EMethod::None && Old.Method != New.Method ? 1 : 0;
			Evolutions +=
			    Old.NextCatalyst != ECatalyst::None && New.NextCatalyst == ECatalyst::None && Move.Kind == EMove::Wait
			        ? 1
			        : 0;
			MidChange += New.ChangeHoursLeft > 0.0 ? 1 : 0;
			MidAttunement += New.ReattunementLeft > 0 ? 1 : 0;
			ChangeInTrial += New.ChangeHoursLeft > 0.0 && New.bTrialActive ? 1 : 0;
			Residue += New.Stagnation > 25.0 ? 1 : 0;

			const int32 Remaining = Unsaved.GetRemainingSessions(Move.Path, Move.Ground);
			if (New.Method != EMethod::None && Remaining > 0)
			{
				FMurimCultivationModel Ahead = Saved;
				ExpectInt(*this, Ahead.Train(Move.Path, 1000, Move.Ground), Remaining, Where + TEXT(": the forecast"));
			}
			if (HasAnyErrors())
			{
				return false; // The first broken move is the one to read
			}
		}
	}
	Expect(*this,
	       Switches >= 40 && Evolutions >= 20 && MidChange >= 500 && MidAttunement >= 500 && ChangeInTrial >= 20 &&
	           Residue >= 200,
	       FString::Printf(TEXT("Too little happened: %d switches, %d evolutions, %d moves during a change, %d while "
	                            "attuning, %d in a trial with a change, %d with residue"),
	                       Switches, Evolutions, MidChange, MidAttunement, ChangeInTrial, Residue));

	// Residue from an Unorthodox method that was left before it was ever attuned is still residue from play
	for (const EPath Path : AllPaths)
	{
		FMurimCultivationModel Model = Climber(*this, Path, Orthodox, 5);
		Turn(*this, Model, Path, Unorthodox);
		Model.Train(Path, 3);
		Model.LearnMethod(MethodOf(Path, Orthodox));
		Model.BeginSwitch(MethodOf(Path, Orthodox));
		Model.Train(Path, 1);
		Pass(Model, EActivity::MethodSeclusion, 24.0, Path);
		ExpectNear(*this, Model.GetStagnation(Path), 2.0, TEXT("Four sessions and a day"));
		FMurimCultivationModel Loaded;
		Expect(*this, Loaded.RestoreState(Model.GetState()) && Loaded.GetState() == Model.GetState(), TEXT("It loads"));

		Model = Climber(*this, Path, Orthodox, 5);
		Turn(*this, Model, Path, Unorthodox);
		Model.Train(Path, 2);
		Turn(*this, Model, Path, Orthodox);
		Model.Train(Path, 1);
		ExpectNear(*this, Model.GetDaoHeart(), 99.0, TEXT("Two sessions on the heart"));
		Expect(*this, Loaded.RestoreState(Model.GetState()) && Loaded.GetState() == Model.GetState(),
		       TEXT("And so does one that turned away half way"));
	}
	return !HasAnyErrors();
}

// T-CORE-48: AC-029, C06, rule 34. One impossible value refuses the whole state and keeps the present one.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationRefusedT48Test, "MurimCore.Cultivation.T_CORE_48_ImpossibleStates",
                                 MurimCultivationGrowthTest::Flags)

bool FMurimCultivationRefusedT48Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationGrowthTest;
	using FState = FMurimCultivationState;
	using FMine = FMurimCultivationPathState;
	constexpr double NaN = std::numeric_limits<double>::quiet_NaN();
	constexpr double Infinity = std::numeric_limits<double>::infinity();

	const FBreak Breaks[] = {
	    // Training or a rank without a method
	    {TEXT("Training without a method"), EBase::Bare, [](FState&, FMine& P, EPath) { P.Effort = 1000; }},
	    {TEXT("A little training without one"), EBase::Bare, [](FState&, FMine& P, EPath) { P.Effort = 1; }},
	    {TEXT("A rank without a method"), EBase::Plain, [](FState&, FMine& P, EPath) { P.Method = EMethod::None; }},
	    {TEXT("A switch without a method"), EBase::Bare,
	     [](FState& S, FMine& P, EPath Path)
	     {
		     Known(S, Path, Orthodox).bKnown = true;
		     P.NextMethod = MethodOf(Path, Orthodox);
		     P.ChangeHoursLeft = 10.0;
	     }},
	    // Methods that do not exist, stand on another path or were never learned
	    {TEXT("Method 10"), EBase::Plain, [](FState&, FMine& P, EPath) { P.Method = static_cast<EMethod>(10); }},
	    {TEXT("Method 255"), EBase::Plain, [](FState&, FMine& P, EPath) { P.Method = static_cast<EMethod>(255); }},
	    {TEXT("A method of another path"), EBase::Plain,
	     [](FState&, FMine& P, EPath Path) { P.Method = MethodOf(NextPath(Path), Orthodox); }},
	    {TEXT("A method never learned"), EBase::Plain,
	     [](FState& S, FMine&, EPath Path) { Known(S, Path, Orthodox) = FMurimKnownMethod{}; }},
	    // Catalysts that cannot have been absorbed
	    {TEXT("Catalyst 19"), EBase::Grown,
	     [](FState& S, FMine&, EPath Path) { Known(S, Path, Orthodox).Absorbed[1] = static_cast<ECatalyst>(19); }},
	    {TEXT("Catalyst 255"), EBase::Grown,
	     [](FState& S, FMine&, EPath Path) { Known(S, Path, Orthodox).Absorbed[0] = static_cast<ECatalyst>(255); }},
	    {TEXT("A catalyst of another path"), EBase::Grown,
	     [](FState& S, FMine&, EPath Path) { Known(S, Path, Orthodox).Absorbed[0] = CatalystOf(NextPath(Path), 0, 0); }},
	    {TEXT("A catalyst of a later step"), EBase::Grown,
	     [](FState& S, FMine&, EPath Path) { Known(S, Path, Orthodox).Absorbed[0] = CatalystOf(Path, 1, 1); }},
	    {TEXT("A catalyst of an earlier step"), EBase::Grown,
	     [](FState& S, FMine&, EPath Path) { Known(S, Path, Orthodox).Absorbed[1] = CatalystOf(Path, 0, 1); }},
	    {TEXT("A first step left out"), EBase::Grown,
	     [](FState& S, FMine&, EPath Path) { Known(S, Path, Orthodox).Absorbed[0] = ECatalyst::None; }},
	    {TEXT("A second step left out"), EBase::Grown,
	     [](FState& S, FMine&, EPath Path)
	     {
		     Known(S, Path, Orthodox).Absorbed[1] = ECatalyst::None;
		     Known(S, Path, Orthodox).Absorbed[2] = CatalystOf(Path, 2, 0);
	     }},
	    {TEXT("A Sect lineage that rose from Common"), EBase::Grown,
	     [](FState& S, FMine&, EPath Path) { Known(S, Path, Unorthodox).Absorbed[0] = CatalystOf(Path, 0, 0); }},
	    {TEXT("A Sect lineage that skipped Grand"), EBase::Grown,
	     [](FState& S, FMine&, EPath Path) { Known(S, Path, Unorthodox).Absorbed[2] = CatalystOf(Path, 2, 0); }},
	    {TEXT("A catalyst never met"), EBase::Grown,
	     [](FState& S, FMine&, EPath Path) { S.bCatalystsMet[Idx(CatalystOf(Path, 1, 0)) - 1] = false; }},
	    {TEXT("A step on an untrained path"), EBase::Untrained,
	     [](FState& S, FMine&, EPath Path) { Known(S, Path, Orthodox).Absorbed[0] = CatalystOf(Path, 0, 0); }},
	    {TEXT("A step of a method never learned"), EBase::Plain,
	     [](FState& S, FMine&, EPath Path) { Known(S, Path, Unorthodox).Absorbed[1] = CatalystOf(Path, 1, 0); }},
	    // Attunement
	    {TEXT("More to attune than it began with"), EBase::Attuning,
	     [](FState&, FMine& P, EPath) { P.ReattunementLeft = 5; }},
	    {TEXT("A negative attunement"), EBase::Attuning, [](FState&, FMine& P, EPath) { P.ReattunementLeft = -1; }},
	    {TEXT("An attunement of the only method"), EBase::Attuning,
	     [](FState& S, FMine&, EPath Path)
	     {
		     Known(S, Path, SelfReliant) = FMurimKnownMethod{};
		     Known(S, Path, Unorthodox) = FMurimKnownMethod{};
	     }},
	    // Changes
	    {TEXT("A switch without hours"), EBase::Switching, [](FState&, FMine& P, EPath) { P.ChangeHoursLeft = 0.0; }},
	    {TEXT("A switch of negative hours"), EBase::Switching,
	     [](FState&, FMine& P, EPath) { P.ChangeHoursLeft = -1.0; }},
	    {TEXT("A switch of NaN hours"), EBase::Switching, [](FState&, FMine& P, EPath) { P.ChangeHoursLeft = NaN; }},
	    {TEXT("A switch without an end"), EBase::Switching,
	     [](FState&, FMine& P, EPath) { P.ChangeHoursLeft = Infinity; }},
	    {TEXT("Hours without a change"), EBase::Plain, [](FState&, FMine& P, EPath) { P.ChangeHoursLeft = 10.0; }},
	    {TEXT("NaN hours without a change"), EBase::Plain, [](FState&, FMine& P, EPath) { P.ChangeHoursLeft = NaN; }},
	    {TEXT("Two changes on one path"), EBase::Switching,
	     [](FState&, FMine& P, EPath Path) { P.NextCatalyst = CatalystOf(Path, 0, 0); }},
	    {TEXT("A switch to the practiced method"), EBase::Switching,
	     [](FState&, FMine& P, EPath) { P.NextMethod = P.Method; }},
	    {TEXT("A switch to a method never learned"), EBase::Switching,
	     [](FState& S, FMine&, EPath Path) { Known(S, Path, SelfReliant) = FMurimKnownMethod{}; }},
	    {TEXT("A switch to method 10"), EBase::Switching,
	     [](FState&, FMine& P, EPath) { P.NextMethod = static_cast<EMethod>(10); }},
	    {TEXT("A switch to another path's method"), EBase::Switching,
	     [](FState&, FMine& P, EPath Path) { P.NextMethod = MethodOf(NextPath(Path), Orthodox); }},
	    {TEXT("An evolution without hours"), EBase::Evolving, [](FState&, FMine& P, EPath) { P.ChangeHoursLeft = 0.0; }},
	    {TEXT("An evolution from a lower grade"), EBase::Evolving,
	     [](FState&, FMine& P, EPath Path) { P.NextCatalyst = CatalystOf(Path, 0, 1); }},
	    {TEXT("An evolution from a higher grade"), EBase::Evolving,
	     [](FState&, FMine& P, EPath Path) { P.NextCatalyst = CatalystOf(Path, 2, 1); }},
	    {TEXT("An evolution by catalyst 19"), EBase::Evolving,
	     [](FState&, FMine& P, EPath) { P.NextCatalyst = static_cast<ECatalyst>(19); }},
	    {TEXT("An evolution by another path's catalyst"), EBase::Evolving,
	     [](FState&, FMine& P, EPath Path) { P.NextCatalyst = CatalystOf(NextPath(Path), 1, 1); }},
	    {TEXT("An evolution by a catalyst never met"), EBase::Evolving,
	     [](FState& S, FMine&, EPath Path) { S.bCatalystsMet[Idx(CatalystOf(Path, 1, 1)) - 1] = false; }},
	    // Residue off its scale, or where no Unorthodox method was ever learned
	    {TEXT("Stagnation below 0"), EBase::Residue, [](FState&, FMine& P, EPath) { P.Stagnation = -0.001; }},
	    {TEXT("Stagnation above 100"), EBase::Residue, [](FState&, FMine& P, EPath) { P.Stagnation = 100.001; }},
	    {TEXT("Stagnation of NaN"), EBase::Residue, [](FState&, FMine& P, EPath) { P.Stagnation = NaN; }},
	    {TEXT("Endless stagnation"), EBase::Residue, [](FState&, FMine& P, EPath) { P.Stagnation = Infinity; }},
	    {TEXT("A Dao Heart below 0"), EBase::Residue, [](FState& S, FMine&, EPath) { S.DaoHeart = -0.001; }},
	    {TEXT("A Dao Heart above 100"), EBase::Residue, [](FState& S, FMine&, EPath) { S.DaoHeart = 100.001; }},
	    {TEXT("A Dao Heart of NaN"), EBase::Residue, [](FState& S, FMine&, EPath) { S.DaoHeart = NaN; }},
	    {TEXT("An endless Dao Heart"), EBase::Residue, [](FState& S, FMine&, EPath) { S.DaoHeart = Infinity; }},
	    {TEXT("Stagnation without an Unorthodox method"), EBase::Plain,
	     [](FState&, FMine& P, EPath) { P.Stagnation = 3.0; }},
	    {TEXT("Stagnation from a method of another path"), EBase::Residue,
	     [](FState& S, FMine&, EPath Path) { S.Paths[Idx(NextPath(Path))].Stagnation = 3.0; }},
	    {TEXT("Strain without an Unorthodox method"), EBase::Plain, [](FState& S, FMine&, EPath) { S.DaoHeart = 99.5; }},
	    // Schemas
	    {TEXT("The first schema"), EBase::Plain, [](FState& S, FMine&, EPath) { S.SchemaVersion = 1; }},
	    {TEXT("No schema"), EBase::Plain, [](FState& S, FMine&, EPath) { S.SchemaVersion = 0; }},
	    {TEXT("A later schema"), EBase::Plain, [](FState& S, FMine&, EPath) { S.SchemaVersion = 3; }}};

	for (const EPath Path : AllPaths)
	{
		for (const EBase Base : AllBases)
		{
			const FMurimCultivationState Good = MakeBase(Path, Base);
			FMurimCultivationModel Model;
			Expect(*this, Model.RestoreState(Good) && Model.GetState() == Good,
			       FString::Printf(TEXT("Path %d, base %d: without a fault it loads"), Idx(Path), Idx(Base)));
		}

		// The present one is in the middle of a switch and holds an art
		FMurimCultivationModel Present;
		Expect(*this, Present.RestoreState(MakeBase(Path, EBase::Switching)), TEXT("The present"));
		const int64 Art = Present.BeginSustainedArt(Path, 1.0);
		const FMurimCultivationState Kept = Present.GetState();
		for (const FBreak& Break : Breaks)
		{
			const FString Where = FString::Printf(TEXT("%s on path %d"), Break.What, Idx(Path));
			FMurimCultivationState Bad = MakeBase(Path, Break.Base);
			Break.Apply(Bad, Bad.Paths[Idx(Path)], Path);
			Expect(*this, !Present.RestoreState(Bad), Where + TEXT(" was accepted"));
			if (!(Present.GetState() == Kept))
			{
				AddError(Where + TEXT(" changed the present state"));
				Present.RestoreState(Kept);
			}
		}
		Expect(*this, Present.IsSustainingArt(Art), TEXT("Refusals leave the held art alone"));
	}
	return !HasAnyErrors();
}

// T-CORE-48: Rule 35. Retuning lowers what is left to do, and takes no grade away.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationLoweredT48Test, "MurimCore.Cultivation.T_CORE_48_LoweredToTheConfig",
                                 MurimCultivationGrowthTest::Flags)

bool FMurimCultivationLoweredT48Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationGrowthTest;

	FMurimCultivationConfig Quick;
	Quick.Methods.ReattunementSessions = 2;
	Quick.Methods.SectEvolutionHours = 10.0;
	Quick.Methods.GrandEvolutionHours = 11.0;
	Quick.Methods.SupremeEvolutionHours = 12.0;
	Quick.Methods.LowRealmSwitchHours = 13.0;
	Quick.Methods.MiddleRealmSwitchHours = 14.0;
	Quick.Methods.HighRealmSwitchHours = 15.0;
	for (const EPath Path : AllPaths)
	{
		const auto Lowered = [&](const FMurimCultivationState& State, const FString& What)
		{
			FMurimCultivationModel Model(Quick);
			Expect(*this, Model.RestoreState(State), What + TEXT(": it loads"));
			return Model;
		};

		// Attunement: four of four, one of four, and one of one
		struct FAttuning
		{
			int32 Left;
			int32 Span;
			int32 WantLeft;
			int32 WantSpan;
			double WantRate; // Supreme
		};
		constexpr FAttuning Attunings[] = {
		    {4, 4, 2, 2, 1.05}, {3, 4, 2, 2, 1.05}, {1, 4, 1, 2, 1.275}, {1, 1, 1, 1, 1.05}};
		for (const FAttuning& Attuning : Attunings)
		{
			const FMurimCultivationState Old =
			    Craft({.Path = Path, .Grade = 3, .Effort = 4100, .Left = Attuning.Left, .Span = Attuning.Span});
			const FString Where = FString::Printf(TEXT("Path %d, %d of %d"), Idx(Path), Attuning.Left, Attuning.Span);
			const FMurimCultivationModel Model = Lowered(Old, Where);
			FMurimCultivationState Want = Old;
			Want.Paths[Idx(Path)].ReattunementLeft = Attuning.WantLeft;
			Want.Paths[Idx(Path)].ReattunementSpan = Attuning.WantSpan;
			Expect(*this, Model.GetState() == Want, Where + TEXT(": lowered, and nothing else"));
			ExpectNear(*this, Model.GetTrainingRate(Path), Attuning.WantRate, Where + TEXT(": the next session"));
		}

		// Hours of an evolution at each step, and of a switch in each group of realms
		for (int32 Step = 0; Step < 3; ++Step)
		{
			for (const bool bEvolves : {true, false})
			{
				constexpr int32 Stages[] = {5, 13, 25};
				const double Limit = bEvolves ? 10.0 + Step : 13.0 + Step;
				for (const double Hours : {Limit + 5.0, Limit, Limit - 5.0})
				{
					const FString Where = FString::Printf(TEXT("Path %d, step %d, evolves %d, %g h"), Idx(Path), Step,
					                                      bEvolves ? 1 : 0, Hours);
					FMurimCultivationState Old = Craft({.Path = Path, .Grade = Step, .Stages = Stages[Step]});
					FMurimCultivationPathState& Mine = Old.Paths[Idx(Path)];
					Mine.ChangeHoursLeft = Hours;
					if (bEvolves)
					{
						Mine.NextCatalyst = CatalystOf(Path, Step, 1);
						Old.bCatalystsMet[Idx(Mine.NextCatalyst) - 1] = true;
					}
					else
					{
						Mine.NextMethod = MethodOf(Path, SelfReliant);
						Known(Old, Path, SelfReliant).bKnown = true;
					}
					const FMurimCultivationModel Model = Lowered(Old, Where);
					FMurimCultivationState Want = Old;
					Want.Paths[Idx(Path)].ChangeHoursLeft = std::fmin(Hours, Limit);
					Expect(*this, Model.GetState() == Want, Where + TEXT(": lowered, and nothing else"));
				}
			}
		}

		// A familiar method once took three sessions. Now it takes one.
		FMurimCultivationConfig Slow;
		Slow.Methods.FamiliarReattunementSessions = 3;
		FMurimCultivationModel Before(Slow);
		Adopt(*this, Before, MethodOf(Path, Orthodox));
		Turn(*this, Before, Path, SelfReliant);
		Turn(*this, Before, Path, Orthodox);
		ExpectInt(*this, Before.GetReattunementLeft(Path), 3, TEXT("Three sessions by the old numbers"));
		FMurimCultivationModel Now;
		Expect(*this, Now.RestoreState(Before.GetState()), TEXT("It loads"));
		ExpectInt(*this, Now.GetReattunementLeft(Path), 1, TEXT("One by the new"));
		ExpectInt(*this, On(Now, Path).ReattunementSpan, 1, TEXT("Of one"));

		// A switch keeps the hours of the realm it began in, whichever way they are tuned
		FMurimCultivationConfig Falling;
		Falling.Methods.LowRealmSwitchHours = 720.0;
		Falling.Methods.MiddleRealmSwitchHours = 1.0;
		Falling.Methods.HighRealmSwitchHours = 1.0;
		FMurimCultivationModel Crossing(Falling);
		Adopt(*this, Crossing, MethodOf(Path, Orthodox));
		Climb(*this, Crossing, Path, 12);
		Crossing.LearnMethod(MethodOf(Path, SelfReliant));
		Expect(*this, Crossing.BeginSwitch(MethodOf(Path, SelfReliant)), TEXT("A switch begins at Peak 3"));
		Climb(*this, Crossing, Path, 13);
		FMurimCultivationModel Reloaded(Falling);
		Expect(*this, Reloaded.RestoreState(Crossing.GetState()) && Reloaded.GetState() == Crossing.GetState(),
		       TEXT("It goes on in realm 4 as it was"));
		ExpectNear(*this, Reloaded.GetMethodChangeHoursLeft(Path), 720.0, TEXT("With all its hours"));

		// Grades won when evolution came early stay
		FMurimCultivationConfig Generous;
		Generous.Methods.SectEvolutionRealm = 1;
		Generous.Methods.GrandEvolutionRealm = 1;
		Generous.Methods.SupremeEvolutionRealm = 1;
		FMurimCultivationModel Young(Generous);
		Adopt(*this, Young, MethodOf(Path, Orthodox));
		Climb(*this, Young, Path, 1);
		for (int32 Step = 0; Step < 3; ++Step)
		{
			Evolve(*this, Young, Path, Step, Step % 2);
		}
		Expect(*this, Now.RestoreState(Young.GetState()) && Now.GetState() == Young.GetState(),
		       TEXT("Supreme at realm 1 loads as it was"));
		ExpectInt(*this, Idx(Now.GetMethodGrade(MethodOf(Path, Orthodox))), 3, TEXT("And stays Supreme"));
		ExpectNear(*this, Now.GetTrainingRate(Path), 1.5, TEXT("With all its worth"));
	}
	return !HasAnyErrors();
}

#endif
