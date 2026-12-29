#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Containers/Array.h"
#include "Containers/UnrealString.h"
#include "Misc/AutomationTest.h"
#include "MurimConfigValidator.h"
#include "MurimCultivationModel.h"
#include "MurimRng.h"
#include <cmath>
#include <limits>

// Written from docs/specs/p2-2-cultivation-paths.md, docs/specs/p2-2-cultivation-methods.md and
// docs/cultivation-baseline.md, without sight of the model. Every cultivator here trains through Common Orthodox
// methods, under which the paths are what they were before there were methods.
namespace MurimCultivationStateTest
{
constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                       EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

constexpr EMurimCultivationPath AllPaths[] = {EMurimCultivationPath::Body, EMurimCultivationPath::Essence,
                                              EMurimCultivationPath::Soul};
constexpr int32 Summit = 36;
constexpr int32 MaxInt = std::numeric_limits<int32>::max();
constexpr int32 MinInt = std::numeric_limits<int32>::min();
constexpr double NaN = std::numeric_limits<double>::quiet_NaN();
constexpr double Infinity = std::numeric_limits<double>::infinity();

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

bool Near(double Got, double Want)
{
	return std::isfinite(Got) && std::fabs(Got - Want) <= 1e-9 * std::fmax(1.0, std::fabs(Want));
}

bool SameState(const FMurimCultivationState& A, const FMurimCultivationState& B)
{
	return A == B;
}

/** Everything a caller can see, without tolerance. */
bool SameView(const FMurimCultivationModel& A, const FMurimCultivationModel& B)
{
	const FMurimBodyAttributes BodyA = A.GetEffectiveBody();
	const FMurimBodyAttributes BodyB = B.GetEffectiveBody();
	bool bSame = SameState(A.GetState(), B.GetState()) && A.IsImmortal() == B.IsImmortal() &&
	             A.GetFatigue() == B.GetFatigue() && A.GetSoulStrength() == B.GetSoulStrength() &&
	             A.GetDaoHeart() == B.GetDaoHeart() && A.GetDaoHeartBand() == B.GetDaoHeartBand() &&
	             BodyA.Strength == BodyB.Strength && BodyA.Speed == BodyB.Speed && BodyA.Durability == BodyB.Durability;
	for (const EMurimCultivationPath Path : AllPaths)
	{
		bSame = bSame && A.GetRank(Path) == B.GetRank(Path) &&
		        A.GetRemainingSessions(Path) == B.GetRemainingSessions(Path) &&
		        A.GetActiveTrial(Path) == B.GetActiveTrial(Path) &&
		        A.GetDemonstratedDepth(Path) == B.GetDemonstratedDepth(Path) &&
		        A.GetReserve(Path) == B.GetReserve(Path) && A.GetReserveCapacity(Path) == B.GetReserveCapacity(Path) &&
		        A.GetInjuryHoursLeft(Path) == B.GetInjuryHoursLeft(Path) && A.GetMethod(Path) == B.GetMethod(Path) &&
		        A.GetTrainingRate(Path) == B.GetTrainingRate(Path) &&
		        A.GetReattunementLeft(Path) == B.GetReattunementLeft(Path) &&
		        A.GetMethodChangeHoursLeft(Path) == B.GetMethodChangeHoursLeft(Path) &&
		        A.GetStagnation(Path) == B.GetStagnation(Path) &&
		        A.PreviewBreakthrough(Path).bTrialsSpent == B.PreviewBreakthrough(Path).bTrialsSpent &&
		        A.PreviewBreakthrough(Path).CanBegin() == B.PreviewBreakthrough(Path).CanBegin();
	}
	return bSame;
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

bool IsThreshold(int32 Stages)
{
	return Stages < Summit && Stages % 4 == 0;
}

void Climb(FAutomationTestBase& Test, FMurimCultivationModel& Model, EMurimCultivationPath Path, int32 Stages)
{
	while (Model.GetRank(Path).StagesEntered < Stages)
	{
		const int32 Before = Model.GetRank(Path).StagesEntered;
		Model.Train(Path, Model.GetConfig().SessionsPerStage);
		if (IsThreshold(Before))
		{
			Model.RecordDemonstration(Path, GateOf(Before / 4 + 1));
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
          EMurimCultivationPath Treated)
{
	FMurimCultivationPastime Pastime;
	Pastime.Activity = Activity;
	Pastime.TreatedPath = Treated;
	Pastime.Hours = Hours;
	Model.AdvanceTime(Pastime);
}

// ---- Random play, and what the rules say it must lead to ----

enum class EMove : uint8
{
	Train,
	Show,
	Begin,
	Resolve,
	Spend,
	Wait
};

struct FMove
{
	EMove Kind = EMove::Train;
	EMurimCultivationPath Path = EMurimCultivationPath::Body;
	int32 Sessions = 0;
	EMurimDaoDepth Depth = EMurimDaoDepth::None;
	EMurimTrialOutcome Outcome = EMurimTrialOutcome::Success;
	int32 Choice = 0; // Which number or amount to try, some of them wrong on purpose
	double Share = 0.0;
	FMurimCultivationPastime Pastime;
};

FMove RollMove(FMurimRng& Rng)
{
	FMove Move;
	Move.Path = AllPaths[Rng.NextIntRange(0, 2)];
	Move.Choice = Rng.NextIntRange(0, 9);
	Move.Share = Rng.NextDouble01();
	const int32 Kind = Rng.NextIntRange(0, 99);
	if (Kind < 40)
	{
		Move.Kind = EMove::Train;
		Move.Sessions = Move.Choice == 0 ? MaxInt : Rng.NextIntRange(-2, 12);
	}
	else if (Kind < 45)
	{
		// Mostly shallow, so that gates are met both open and shut
		const int32 Roll = Rng.NextIntRange(0, 99);
		Move.Kind = EMove::Show;
		Move.Depth = Roll < 70   ? EMurimDaoDepth::Glimpse
		             : Roll < 90 ? EMurimDaoDepth::Understanding
		             : Roll < 97 ? EMurimDaoDepth::Embodiment
		             : Roll < 99 ? EMurimDaoDepth::Domain
		                         : EMurimDaoDepth::Unity;
	}
	else if (Kind < 57)
	{
		Move.Kind = EMove::Begin;
	}
	else if (Kind < 69)
	{
		const int32 Roll = Rng.NextIntRange(0, 3);
		Move.Kind = EMove::Resolve;
		Move.Outcome = Roll < 2    ? EMurimTrialOutcome::Success
		               : Roll == 2 ? EMurimTrialOutcome::Failure
		                           : EMurimTrialOutcome::Overstrain;
	}
	else if (Kind < 79)
	{
		Move.Kind = EMove::Spend;
	}
	else
	{
		// Quarter hours and 128ths, so that hours of treatment add up without rounding
		Move.Kind = EMove::Wait;
		Move.Pastime.Activity = static_cast<EMurimCultivationActivity>(Rng.NextIntRange(0, 7));
		Move.Pastime.TreatedPath = Move.Path;
		Move.Pastime.Surroundings = static_cast<EMurimCultivationSurroundings>(Move.Choice % 3);
		Move.Pastime.Hours =
		    Move.Choice < 5 ? Rng.NextIntRange(0, 128) * 0.25 : Rng.NextIntRange(-2, 32) * (1.0 / 128.0);
	}
	return Move;
}

int32 NumberFor(const FMurimCultivationModel& Model, const FMove& Move)
{
	const int32 Active = Model.GetActiveTrial(Move.Path);
	return Move.Choice == 0 ? Active + 1 : Move.Choice == 1 ? Active - 1 : Active;
}

double AmountFor(double Reserve, const FMove& Move)
{
	switch (Move.Choice)
	{
	case 0:
		return 0.0;
	case 1:
		return -5.0;
	case 2:
		return NaN;
	case 3:
		return Infinity;
	case 4:
		return Reserve;
	case 5:
		return Reserve + 1.0;
	default:
		return Reserve * Move.Share;
	}
}

struct FAnswer
{
	int32 Used = 0; // Sessions
	int32 Trial = 0;
	bool bDone = false;
};

FAnswer Play(FMurimCultivationModel& Model, const FMove& Move)
{
	FAnswer Answer;
	switch (Move.Kind)
	{
	case EMove::Train:
		Answer.Used = Model.Train(Move.Path, Move.Sessions);
		break;
	case EMove::Show:
		Model.RecordDemonstration(Move.Path, Move.Depth);
		break;
	case EMove::Begin:
		Answer.Trial = Model.BeginBreakthrough(Move.Path);
		Answer.bDone = Answer.Trial != 0;
		break;
	case EMove::Resolve:
		Answer.bDone = Model.ResolveBreakthrough(Move.Path, NumberFor(Model, Move), Move.Outcome);
		break;
	case EMove::Spend:
		Answer.bDone = Model.TrySpend(Move.Path, AmountFor(Model.GetReserve(Move.Path), Move));
		break;
	case EMove::Wait:
		Model.AdvanceTime(Move.Pastime);
		break;
	}
	return Answer;
}

/** Hours from empty to full by the table in rule 15. 0 where nothing comes back. */
double HoursToFull(int32 Path, EMurimCultivationActivity Activity, EMurimCultivationSurroundings Surroundings)
{
	if (Path == 0 && Activity != EMurimCultivationActivity::Combat)
	{
		return Activity == EMurimCultivationActivity::Lull ? 1.0 : 0.25;
	}
	if (Path == 1 && Activity == EMurimCultivationActivity::Circulation)
	{
		return Surroundings == EMurimCultivationSurroundings::Favorable ? 4.0
		       : Surroundings == EMurimCultivationSurroundings::Thin    ? 16.0
		                                                                : 8.0;
	}
	return Path == 2 && Activity == EMurimCultivationActivity::Seclusion ? 96.0 : 0.0;
}

double SoundCapacity(int32 Path, int32 StagesEntered, double BloodGrowth)
{
	const double Growth = Path == 0 ? BloodGrowth : Path == 1 ? 2.0 : 1.0;
	return StagesEntered == 0 ? 0.0 : 100.0 * std::pow(Growth, (StagesEntered - 1) / 4.0);
}

double WorkedOutCapacity(int32 Path, const FMurimCultivationPathState& State, double BloodGrowth)
{
	const double Whole = SoundCapacity(Path, State.StagesEntered, BloodGrowth);
	return Path == 0 && State.InjuryHoursLeft > 0.0 ? 0.5 * Whole : Whole;
}

/** The state and the answer that the rules demand, worked out from the state before the move. */
FMurimCultivationState Foretell(const FMurimCultivationState& Before, const FMove& Move, double BloodGrowth,
                                FAnswer& OutAnswer)
{
	FMurimCultivationState After = Before;
	FMurimCultivationPathState& Mine = After.Paths[Idx(Move.Path)];
	switch (Move.Kind)
	{
	case EMove::Train:
		if (!Mine.bTrialActive && Mine.StagesEntered < Summit)
		{
			const int32 Need = 10 - Mine.Effort / 1000;
			OutAnswer.Used = Move.Sessions <= 0 ? 0 : Move.Sessions < Need ? Move.Sessions : Need;
			Mine.Effort += 1000 * OutAnswer.Used;
			if (Mine.Effort == 10000 && !IsThreshold(Mine.StagesEntered))
			{
				++Mine.StagesEntered;
				Mine.Effort = 0;
			}
		}
		break;
	case EMove::Show:
		Mine.DemonstratedDepth = Move.Depth > Mine.DemonstratedDepth ? Move.Depth : Mine.DemonstratedDepth;
		break;
	case EMove::Begin:
		if (IsThreshold(Mine.StagesEntered) && Mine.Effort == 10000 && !Mine.bTrialActive &&
		    Mine.InjuryHoursLeft <= 0.0 && Mine.DemonstratedDepth >= GateOf(Mine.StagesEntered / 4 + 1))
		{
			Mine.bTrialActive = true;
			++Mine.TrialsBegun;
			OutAnswer.bDone = true;
		}
		break;
	case EMove::Resolve:
		if (Mine.bTrialActive && Move.Choice > 1)
		{
			OutAnswer.bDone = true;
			Mine.bTrialActive = false;
			if (Move.Outcome == EMurimTrialOutcome::Success)
			{
				++Mine.StagesEntered;
				Mine.Effort = 0;
				Mine.Reserve = Mine.StagesEntered == 1 ? 100.0 : Mine.Reserve;
			}
			else if (Move.Outcome == EMurimTrialOutcome::Overstrain)
			{
				Mine.InjuryHoursLeft = 48.0;
				if (Move.Path == EMurimCultivationPath::Body)
				{
					Mine.Reserve = std::fmin(Mine.Reserve, WorkedOutCapacity(0, Mine, BloodGrowth));
				}
			}
		}
		break;
	case EMove::Spend:
	{
		const double Amount = AmountFor(Mine.Reserve, Move);
		const double Crumb = 1e-9 * SoundCapacity(Idx(Move.Path), Mine.StagesEntered, BloodGrowth);
		if (std::isfinite(Amount) && Amount > 0.0 && Mine.Reserve > 0.0 && Amount <= Mine.Reserve + Crumb)
		{
			OutAnswer.bDone = true;
			Mine.Reserve = Mine.Reserve - Amount <= Crumb ? 0.0 : Mine.Reserve - Amount;
		}
		break;
	}
	case EMove::Wait:
		if (Move.Pastime.Hours > 0.0)
		{
			for (int32 Path = 0; Path < 3; ++Path)
			{
				FMurimCultivationPathState& Each = After.Paths[Path];
				const double ToFull = HoursToFull(Path, Move.Pastime.Activity, Move.Pastime.Surroundings);
				const bool bBlocked = Path == 1 && Each.InjuryHoursLeft > 0.0;
				if (ToFull > 0.0 && !bBlocked)
				{
					// A body healed on the way rests at the lowered pace first and at its full pace afterwards
					const bool bHeals = Path == 0 && Move.Path == EMurimCultivationPath::Body &&
					                    Move.Pastime.Activity == EMurimCultivationActivity::Rehabilitation;
					const double Lowered =
					    bHeals ? std::fmin(Move.Pastime.Hours, Each.InjuryHoursLeft) : Move.Pastime.Hours;
					const double Capacity = WorkedOutCapacity(Path, Each, BloodGrowth);
					Each.Reserve = std::fmin(Capacity, Each.Reserve + Capacity * Lowered / ToFull);
					if (Move.Pastime.Hours > Lowered)
					{
						const double Whole = SoundCapacity(Path, Each.StagesEntered, BloodGrowth);
						Each.Reserve = std::fmin(Whole, Each.Reserve + Whole * (Move.Pastime.Hours - Lowered) / ToFull);
					}
					FMurimCultivationPathState Later = Each;
					Later.InjuryHoursLeft = bHeals ? Each.InjuryHoursLeft - Lowered : Each.InjuryHoursLeft;
					const double Limit = WorkedOutCapacity(Path, Later, BloodGrowth);
					const double Crumb = 1e-9 * SoundCapacity(Path, Each.StagesEntered, BloodGrowth);
					Each.Reserve = Limit - Each.Reserve <= Crumb ? Limit : Each.Reserve;
				}
			}
			if (Move.Pastime.Activity == EMurimCultivationActivity::Rehabilitation)
			{
				Mine.InjuryHoursLeft = std::fmax(0.0, Mine.InjuryHoursLeft - Move.Pastime.Hours);
			}
		}
		break;
	}
	return After;
}

// ---- Saved states ----

/** Places in play that a broken save can start from. */
enum class EPlace : uint8
{
	Untrained,      // Trained for the first realm
	UntrainedTrial, // In the first trial
	UntrainedHurt,
	Inside, // Mid 4, part way
	Peak,   // Peak 3, trained and shown Understanding
	Trial,  // The trial for realm 4
	Hurt,   // Overstrained in it
	Realm7, // Early 7
	Realm9, // Early 9
	Summit
};

constexpr EPlace AllPlaces[] = {EPlace::Untrained, EPlace::UntrainedTrial, EPlace::UntrainedHurt, EPlace::Inside,
                                EPlace::Peak,      EPlace::Trial,          EPlace::Hurt,          EPlace::Realm7,
                                EPlace::Realm9,    EPlace::Summit};

/** Plays one path to that place, with 40 left in any reserve. */
void PlayTo(FAutomationTestBase& Test, FMurimCultivationModel& Model, EMurimCultivationPath Path, EPlace Place)
{
	constexpr int32 Stages[] = {0, 0, 0, 14, 12, 12, 12, 25, 33, 36};
	Climb(Test, Model, Path, Stages[static_cast<int32>(Place)]);
	if (Model.GetReserve(Path) > 40.0)
	{
		Model.TrySpend(Path, Model.GetReserve(Path) - 40.0);
	}
	if (Place == EPlace::Inside)
	{
		Model.Train(Path, 3);
	}
	const bool bFirst = Place == EPlace::UntrainedTrial || Place == EPlace::UntrainedHurt;
	const bool bFourth = Place == EPlace::Peak || Place == EPlace::Trial || Place == EPlace::Hurt;
	if (bFirst || bFourth || Place == EPlace::Untrained)
	{
		Model.Train(Path, 10);
	}
	if (bFourth)
	{
		Model.RecordDemonstration(Path, EMurimDaoDepth::Understanding);
	}
	if (bFirst || Place == EPlace::Trial || Place == EPlace::Hurt)
	{
		const int32 Trial = Model.BeginBreakthrough(Path);
		if (Place == EPlace::UntrainedHurt || Place == EPlace::Hurt)
		{
			Model.ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Overstrain);
		}
	}
}

struct FBreak
{
	const TCHAR* Name;
	EPlace Place;
	void (*Apply)(FMurimCultivationPathState&);
};

// ---- Config ----

using FReal = double FMurimCultivationConfig::*;

constexpr FReal RealFields[] = {&FMurimCultivationConfig::BloodEssenceCapacity,
                                &FMurimCultivationConfig::BloodEssenceGrowthPerRealm,
                                &FMurimCultivationConfig::EssenceCapacity,
                                &FMurimCultivationConfig::EssenceGrowthPerRealm,
                                &FMurimCultivationConfig::SoulEssenceCapacity,
                                &FMurimCultivationConfig::SoulEssenceGrowthPerRealm,
                                &FMurimCultivationConfig::StrengthGrowthPerRealm,
                                &FMurimCultivationConfig::SpeedGrowthPerRealm,
                                &FMurimCultivationConfig::DurabilityGrowthPerRealm,
                                &FMurimCultivationConfig::SoulStrengthGrowthPerRealm,
                                &FMurimCultivationConfig::BloodEssenceLullHours,
                                &FMurimCultivationConfig::BloodEssenceRestHours,
                                &FMurimCultivationConfig::EssenceHours,
                                &FMurimCultivationConfig::EssenceFavorableHours,
                                &FMurimCultivationConfig::EssenceThinHours,
                                &FMurimCultivationConfig::SoulEssenceHours,
                                &FMurimCultivationConfig::RehabilitationHours,
                                &FMurimCultivationConfig::InjuredBloodEssenceShare};

using FMethods = FMurimCultivationMethodConfig;
using FMethodReal = double FMethods::*;
using FMethodWhole = int32 FMethods::*;

constexpr FMethodReal MethodReals[] = {&FMethods::SectTrainingRate,
                                       &FMethods::GrandTrainingRate,
                                       &FMethods::SupremeTrainingRate,
                                       &FMethods::SectReserveSaving,
                                       &FMethods::GrandReserveSaving,
                                       &FMethods::SupremeReserveSaving,
                                       &FMethods::TraitReserveSaving,
                                       &FMethods::MaterialsPerStage,
                                       &FMethods::SelfReliantMaterialRate,
                                       &FMethods::SelfReliantGroundShare,
                                       &FMethods::SelfReliantTribulationIntensity,
                                       &FMethods::UnorthodoxTribulationIntensity,
                                       &FMethods::UnorthodoxTrainingRate,
                                       &FMethods::UnorthodoxStagnationPerSession,
                                       &FMethods::UnorthodoxHeartStrainPerSession,
                                       &FMethods::UnorthodoxYamenHeat,
                                       &FMethods::UnorthodoxSectHostility,
                                       &FMethods::FavorableTrainingRate,
                                       &FMethods::ThinTrainingRate,
                                       &FMethods::CloudedTrainingRate,
                                       &FMethods::StagnantTrainingRate,
                                       &FMethods::StagnationClearedPerDay,
                                       &FMethods::DaoHeartSettledPerDay,
                                       &FMethods::SectEvolutionHours,
                                       &FMethods::GrandEvolutionHours,
                                       &FMethods::SupremeEvolutionHours,
                                       &FMethods::LowRealmSwitchHours,
                                       &FMethods::MiddleRealmSwitchHours,
                                       &FMethods::HighRealmSwitchHours,
                                       &FMethods::ReattunementStart,
                                       &FMethods::ReattunementFloor};
constexpr FMethodWhole MethodWholes[] = {&FMethods::SectEvolutionRealm, &FMethods::GrandEvolutionRealm,
                                         &FMethods::SupremeEvolutionRealm, &FMethods::ReattunementSessions,
                                         &FMethods::FamiliarReattunementSessions};

bool SameConfig(const FMurimCultivationConfig& A, const FMurimCultivationConfig& B)
{
	bool bSame = A.SchemaVersion == B.SchemaVersion && A.SessionsPerStage == B.SessionsPerStage;
	for (const FReal Field : RealFields)
	{
		bSame = bSame && A.*Field == B.*Field;
	}
	for (const FMethodReal Field : MethodReals)
	{
		bSame = bSame && A.Methods.*Field == B.Methods.*Field;
	}
	for (const FMethodWhole Field : MethodWholes)
	{
		bSame = bSame && A.Methods.*Field == B.Methods.*Field;
	}
	return bSame;
}

/** Accepted as it is, or refused and replaced whole. The model must take the same view as the validator. */
void ExpectConfig(FAutomationTestBase& Test, const FMurimCultivationConfig& Config, bool bAccepted, const FString& What)
{
	const FMurimCultivationConfig& Want = bAccepted ? Config : FMurimCultivationConfig{};
	FMurimCultivationConfig Checked = Config;
	const bool bValid = MurimConfigValidator::ValidateCultivationConfig(Checked).bValid;
	Expect(Test, bValid == bAccepted, What + (bAccepted ? TEXT(" should be accepted") : TEXT(" should be refused")));
	Expect(Test, SameConfig(Checked, Want), What + TEXT(": the numbers after validation"));
	const FMurimCultivationModel Built(Config);
	Expect(Test, SameConfig(Built.GetConfig(), Want), What + TEXT(": the numbers a new model uses"));
	FMurimCultivationModel Configured;
	Configured.Configure(Config);
	Expect(Test, SameConfig(Configured.GetConfig(), Want), What + TEXT(": the numbers after Configure"));
}
} // namespace MurimCultivationStateTest

// T-CORE-39: Rules 1 to 20 at once. Long random play on three paths. After every move the whole state is what the rules
// demand, the other paths are as they were, nothing is trained or gained twice, and the state could be saved and
// loaded.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationRandomT39Test, "MurimCore.Cultivation.T_CORE_39_RandomPlayInvariants",
                                 MurimCultivationStateTest::Flags)

bool FMurimCultivationRandomT39Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationStateTest;

	int32 Wins = 0;
	int32 Failures = 0;
	int32 Injuries = 0;
	int32 Healings = 0;
	int32 ShutGates = 0;
	int32 Summits = 0;
	for (int32 Life = 0; Life < 12; ++Life)
	{
		FMurimRng Rng(20261228ULL + static_cast<uint64>(Life));
		// Every other life has a Blood Essence that grows
		const double BloodGrowth = Life % 2 == 0 ? 1.0 : 1.5;
		FMurimCultivationConfig Config;
		Config.BloodEssenceGrowthPerRealm = BloodGrowth;
		FMurimCultivationModel Model = NewCultivator(Config);
		int32 Used[3] = {};
		TArray<int32> Numbers[3];
		for (int32 Turn = 0; Turn < 6000; ++Turn)
		{
			const FMove Move = RollMove(Rng);
			const int32 Mine = Idx(Move.Path);
			const FMurimCultivationState Before = Model.GetState();
			const bool bPromised = Model.PreviewBreakthrough(Move.Path).CanBegin();
			FAnswer Want;
			FMurimCultivationState Expected = Foretell(Before, Move, BloodGrowth, Want);
			const FAnswer Got = Play(Model, Move);
			FMurimCultivationState After = Model.GetState();
			const FString Where = FString::Printf(TEXT("Life %d, turn %d, move %d on path %d"), Life, Turn,
			                                      static_cast<int32>(Move.Kind), Mine);

			Expect(*this, Got.Used == Want.Used && Got.bDone == Want.bDone, Where + TEXT(": the answer"));
			if (Move.Kind == EMove::Begin)
			{
				Expect(*this, bPromised == Want.bDone, Where + TEXT(": the preview keeps its word"));
				if (Got.bDone)
				{
					Expect(*this, !Numbers[Mine].Contains(Got.Trial), Where + TEXT(": a number came back"));
					Numbers[Mine].Add(Got.Trial);
				}
				const FMurimCultivationPathState& Asked = Before.Paths[Mine];
				ShutGates += IsThreshold(Asked.StagesEntered) && Asked.Effort == 10000 &&
				                     Asked.InjuryHoursLeft <= 0.0 && !Want.bDone
				                 ? 1
				                 : 0;
			}
			if (Move.Kind == EMove::Resolve && Got.bDone)
			{
				Wins += Move.Outcome == EMurimTrialOutcome::Success ? 1 : 0;
				Failures += Move.Outcome == EMurimTrialOutcome::Failure ? 1 : 0;
				Injuries += Move.Outcome == EMurimTrialOutcome::Overstrain ? 1 : 0;
			}

			Used[Mine] += Got.Used;
			for (int32 Path = 0; Path < 3; ++Path)
			{
				const FMurimCultivationPathState& Now = After.Paths[Path];
				const double Capacity = WorkedOutCapacity(Path, Now, BloodGrowth);
				Expect(*this, Near(Model.GetReserveCapacity(AllPaths[Path]), Capacity), Where + TEXT(": capacity"));
				Expect(*this, Now.Reserve >= 0.0 && Now.Reserve <= Model.GetReserveCapacity(AllPaths[Path]),
				       Where + TEXT(": the reserve is within its bounds"));
				Expect(*this, Now.StagesEntered >= Before.Paths[Path].StagesEntered, Where + TEXT(": a rank fell"));
				Healings += Before.Paths[Path].InjuryHoursLeft > 0.0 && Now.InjuryHoursLeft <= 0.0 ? 1 : 0;

				// Every session used is in a step entered or in the next one, however many trials have failed
				Expect(*this, 1000 * Used[Path] == 10000 * Now.StagesEntered + Now.Effort,
				       Where + TEXT(": sessions were lost or made"));

				// A cost is exact. Only recovery and the limit of a fractured body may round.
				if (Move.Kind == EMove::Wait)
				{
					Expect(*this, Now.Reserve >= Before.Paths[Path].Reserve, Where + TEXT(": time drained a reserve"));
				}
				if (Move.Kind != EMove::Spend && Expected.Paths[Path].Reserve != Before.Paths[Path].Reserve)
				{
					Expect(*this, Near(Now.Reserve, Expected.Paths[Path].Reserve), Where + TEXT(": the reserve"));
					Expected.Paths[Path].Reserve = Now.Reserve;
				}
				Expect(*this, Now == Expected.Paths[Path],
				       Where + FString::Printf(TEXT(": path %d is not what the rules demand"), Path));
			}
			Expect(*this, SameState(After, Expected), Where + TEXT(": something beside the paths has moved"));

			// Fatigue by the share of a sound body's reserve. Amounts within rounding of a mark have their own test.
			const FMurimCultivationPathState& Flesh = After.Paths[0];
			const double Share =
			    Flesh.StagesEntered == 0 ? 1.0 : Flesh.Reserve / SoundCapacity(0, Flesh.StagesEntered, BloodGrowth);
			const auto IsBy = [Share](double Mark) { return std::fabs(Share - Mark) < 1e-8; };
			if (!IsBy(0.5) && !IsBy(0.25) && !IsBy(0.1))
			{
				const EMurimBodyFatigue Mark = Share > 0.5    ? EMurimBodyFatigue::Fresh
				                               : Share > 0.25 ? EMurimBodyFatigue::Visible
				                               : Share > 0.1  ? EMurimBodyFatigue::Labored
				                               : Share > 0.0  ? EMurimBodyFatigue::Severe
				                                              : EMurimBodyFatigue::Exhausted;
				Expect(*this, Model.GetFatigue() == Mark, Where + TEXT(": fatigue"));
			}

			FMurimCultivationModel Loaded(Config);
			Expect(*this, Loaded.RestoreState(After) && SameState(Loaded.GetState(), After),
			       Where + TEXT(": the state cannot be loaded"));
			if (HasAnyErrors())
			{
				return false; // The first broken move is the one to read
			}
		}
		for (const EMurimCultivationPath Path : AllPaths)
		{
			Summits += Model.GetRank(Path).IsSummit() ? 1 : 0;
		}
	}

	// The play above must have been worth watching
	Expect(
	    *this, Wins >= 50 && Failures >= 20 && Injuries >= 20 && Healings >= 20 && ShutGates > 0 && Summits > 0,
	    FString::Printf(TEXT("Too little happened: %d wins, %d failures, %d injuries, %d healings, %d shut gates, %d "
	                         "summits"),
	                    Wins, Failures, Injuries, Healings, ShutGates, Summits));
	return !HasAnyErrors();
}

// T-CORE-39: AC-008, rule 20, C06. A scripted climb, saved and loaded after every action, beside one never saved.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationTwinT39Test, "MurimCore.Cultivation.T_CORE_39_SavedAndUnsavedTwins",
                                 MurimCultivationStateTest::Flags)

bool FMurimCultivationTwinT39Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationStateTest;

	FMurimCultivationModel Unsaved = NewCultivator();
	FMurimCultivationModel Saved = NewCultivator();
	const auto Both = [&](const TCHAR* What, auto&& Act)
	{
		Act(Unsaved);
		Act(Saved);
		FMurimCultivationModel Loaded;
		Expect(*this, Loaded.RestoreState(Saved.GetState()), FString(What) + TEXT(": the save loads"));
		Saved = Loaded;
		Expect(*this, SameView(Saved, Unsaved),
		       FString::Printf(TEXT("%s at stage %d: the twins differ"), What,
		                       Unsaved.GetRank(EMurimCultivationPath::Body).StagesEntered));
	};

	for (int32 Stage = 0; Stage < Summit && !HasAnyErrors(); ++Stage)
	{
		for (const EMurimCultivationPath Path : AllPaths)
		{
			const auto Resolve = [Path](EMurimTrialOutcome Outcome)
			{
				return [Path, Outcome](FMurimCultivationModel& Model)
				{ Model.ResolveBreakthrough(Path, Model.GetActiveTrial(Path), Outcome); };
			};
			const auto Begin = [Path](FMurimCultivationModel& Model) { Model.BeginBreakthrough(Path); };
			const auto Train = [Path](FMurimCultivationModel& Model) { Model.Train(Path, 7); };
			const auto Treat = [Path](FMurimCultivationModel& Model)
			{ Pass(Model, EMurimCultivationActivity::Rehabilitation, 48.0 / 7.0, Path); };

			Both(TEXT("Some training"), Train);
			if (IsThreshold(Stage))
			{
				Both(TEXT("A demonstration"), [Path, Stage](FMurimCultivationModel& Model)
				     { Model.RecordDemonstration(Path, GateOf(Stage / 4 + 1)); });
				Both(TEXT("The rest of the training"), Train);
				Both(TEXT("A trial"), Begin);
				Both(TEXT("A failure"), Resolve(EMurimTrialOutcome::Failure));
				Both(TEXT("A second trial at once"), Begin);
				Both(TEXT("Rest during a trial"), [Path](FMurimCultivationModel& Model)
				     { Pass(Model, EMurimCultivationActivity::Lull, 0.11, Path); });
				Both(TEXT("An overstrain"), Resolve(EMurimTrialOutcome::Overstrain));
				for (int32 Part = 0; Part < 8; ++Part)
				{
					Both(TEXT("Treatment"), Treat);
				}
				Both(TEXT("Training that nothing needs"), Train);
				Both(TEXT("A third trial"), Begin);
				Both(TEXT("A success"), Resolve(EMurimTrialOutcome::Success));
			}
			else
			{
				Both(TEXT("The rest of the training"), Train);
			}
			Both(TEXT("An odd cost"),
			     [Path](FMurimCultivationModel& Model) { Model.TrySpend(Path, Model.GetReserve(Path) / 3.0); });
			Both(TEXT("A little circulation"), [Path](FMurimCultivationModel& Model)
			     { Pass(Model, EMurimCultivationActivity::Circulation, 0.013, Path); });
			Both(TEXT("A little seclusion"), [Path](FMurimCultivationModel& Model)
			     { Pass(Model, EMurimCultivationActivity::Seclusion, 0.7, Path); });
			Expect(*this, Unsaved.GetRank(Path).StagesEntered == Stage + 1, TEXT("The script climbs every stage"));
		}
	}

	// And once more without a script
	FMurimRng Rng(4711ULL);
	Unsaved.Reset();
	Saved.Reset();
	TakeUpMethods(Unsaved);
	TakeUpMethods(Saved);
	for (int32 Turn = 0; Turn < 6000 && !HasAnyErrors(); ++Turn)
	{
		const FMove Move = RollMove(Rng);
		Both(TEXT("A random move"), [&Move](FMurimCultivationModel& Model) { Play(Model, Move); });
	}
	return !HasAnyErrors();
}

// T-CORE-39: EC-2, C06. A trial saved half way is the same trial: begun once, ended once, under the same number.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationResumeT39Test, "MurimCore.Cultivation.T_CORE_39_ResumeDuringTrial",
                                 MurimCultivationStateTest::Flags)

bool FMurimCultivationResumeT39Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationStateTest;

	for (const EMurimCultivationPath Path : AllPaths)
	{
		for (const EMurimTrialOutcome Outcome :
		     {EMurimTrialOutcome::Success, EMurimTrialOutcome::Failure, EMurimTrialOutcome::Overstrain})
		{
			FMurimCultivationModel Model = NewCultivator();
			PlayTo(*this, Model, Path, EPlace::Trial);
			const int32 Trial = Model.GetActiveTrial(Path);
			Expect(*this, Trial != 0, TEXT("A trial is under way"));

			FMurimCultivationModel Loaded = NewCultivator();
			Climb(*this, Loaded, Path, 2); // Loading replaces whatever was there
			Expect(*this, Loaded.RestoreState(Model.GetState()), TEXT("The save loads"));
			Expect(*this, SameView(Loaded, Model), TEXT("Nothing changed on the way"));
			Expect(*this, Loaded.GetActiveTrial(Path) == Trial, TEXT("The same trial under the same number"));
			Expect(*this, Loaded.BeginBreakthrough(Path) == 0, TEXT("It cannot begin again"));
			Expect(*this, Loaded.Train(Path, 10) == 0, TEXT("It takes no training"));
			Expect(*this, !Loaded.ResolveBreakthrough(Path, Trial + 1, Outcome), TEXT("Another number"));
			Expect(*this, Loaded.ResolveBreakthrough(Path, Trial, Outcome), TEXT("It ends"));
			Expect(*this, Loaded.GetRank(Path).StagesEntered == (Outcome == EMurimTrialOutcome::Success ? 13 : 12),
			       TEXT("The rank after it"));

			FMurimCultivationModel Later;
			Expect(*this, Later.RestoreState(Loaded.GetState()), TEXT("The end can be saved"));
			Expect(*this, !Later.ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Success),
			       TEXT("An ended trial stays ended after loading"));
			Expect(*this, SameState(Later.GetState(), Loaded.GetState()), TEXT("The refusal changes nothing"));
		}
	}
	return !HasAnyErrors();
}

// T-CORE-39: EC-7, AC-008, rule 21. One impossible value on any path refuses the whole save and keeps the present.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationImpossibleT39Test, "MurimCore.Cultivation.T_CORE_39_ImpossibleStates",
                                 MurimCultivationStateTest::Flags)

bool FMurimCultivationImpossibleT39Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationStateTest;
	using FPath = FMurimCultivationPathState;

	FMurimCultivationModel Present = NewCultivator();
	Climb(*this, Present, EMurimCultivationPath::Body, 7);
	Climb(*this, Present, EMurimCultivationPath::Essence, 13);
	Present.Train(EMurimCultivationPath::Soul, 4);
	const FMurimCultivationState Kept = Present.GetState();

	const auto ExpectRefused = [this, &Present, &Kept](const FMurimCultivationState& State, const FString& What)
	{
		Expect(*this, !Present.RestoreState(State), What + TEXT(" was accepted"));
		if (!SameState(Present.GetState(), Kept))
		{
			AddError(What + TEXT(" changed the present state"));
			Present.RestoreState(Kept);
		}
	};
	const auto MakeSave = [this](EMurimCultivationPath Path, EPlace Place)
	{
		// The other two paths hold real progress that a careless loader would let through
		FMurimCultivationModel Model = NewCultivator();
		for (const EMurimCultivationPath Each : AllPaths)
		{
			PlayTo(*this, Model, Each, Each == Path ? Place : EPlace::Inside);
		}
		return Model.GetState();
	};

	const FBreak Breaks[] = {
	    // Ranks and depths that do not exist
	    {TEXT("A rank below untrained"), EPlace::Untrained, [](FPath& P) { P.StagesEntered = -1; }},
	    {TEXT("A rank above the summit"), EPlace::Summit, [](FPath& P) { P.StagesEntered = 37; }},
	    {TEXT("The largest rank"), EPlace::Summit, [](FPath& P) { P.StagesEntered = MaxInt; }},
	    {TEXT("The smallest rank"), EPlace::Untrained, [](FPath& P) { P.StagesEntered = MinInt; }},
	    {TEXT("A sixth depth"), EPlace::Inside, [](FPath& P) { P.DemonstratedDepth = static_cast<EMurimDaoDepth>(6); }},
	    {TEXT("Depth 255"), EPlace::Untrained, [](FPath& P) { P.DemonstratedDepth = static_cast<EMurimDaoDepth>(255); }},
	    // Amounts that are no amounts
	    {TEXT("Negative sessions"), EPlace::Inside, [](FPath& P) { P.Effort = -1; }},
	    {TEXT("The fewest sessions"), EPlace::Inside, [](FPath& P) { P.Effort = MinInt; }},
	    {TEXT("A negative reserve"), EPlace::Inside, [](FPath& P) { P.Reserve = -1e-9; }},
	    {TEXT("A reserve of NaN"), EPlace::Inside, [](FPath& P) { P.Reserve = NaN; }},
	    {TEXT("An infinite reserve"), EPlace::Inside, [](FPath& P) { P.Reserve = Infinity; }},
	    {TEXT("A reserve below all"), EPlace::Inside, [](FPath& P) { P.Reserve = -Infinity; }},
	    {TEXT("An untrained reserve of NaN"), EPlace::Untrained, [](FPath& P) { P.Reserve = NaN; }},
	    {TEXT("A negative injury"), EPlace::Hurt, [](FPath& P) { P.InjuryHoursLeft = -1.0; }},
	    {TEXT("An injury of NaN"), EPlace::Hurt, [](FPath& P) { P.InjuryHoursLeft = NaN; }},
	    {TEXT("An infinite injury"), EPlace::Hurt, [](FPath& P) { P.InjuryHoursLeft = Infinity; }},
	    {TEXT("A sound path with NaN hours"), EPlace::Inside, [](FPath& P) { P.InjuryHoursLeft = NaN; }},
	    // Trial counts
	    {TEXT("A negative count"), EPlace::Untrained, [](FPath& P) { P.TrialsBegun = -1; }},
	    {TEXT("More than a million trials"), EPlace::Inside, [](FPath& P) { P.TrialsBegun = 1000001; }},
	    {TEXT("The largest count"), EPlace::Inside, [](FPath& P) { P.TrialsBegun = MaxInt; }},
	    {TEXT("Three trials for realm 4"), EPlace::Inside, [](FPath& P) { P.TrialsBegun = 3; }},
	    {TEXT("Two trials for realm 3"), EPlace::Peak, [](FPath& P) { P.TrialsBegun = 2; }},
	    {TEXT("Six trials for realm 7"), EPlace::Realm7, [](FPath& P) { P.TrialsBegun = 6; }},
	    {TEXT("Eight trials for realm 9"), EPlace::Summit, [](FPath& P) { P.TrialsBegun = 8; }},
	    {TEXT("A trial that was never begun"), EPlace::Trial, [](FPath& P) { P.TrialsBegun = 3; }},
	    {TEXT("A first trial never begun"), EPlace::UntrainedTrial, [](FPath& P) { P.TrialsBegun = 0; }},
	    {TEXT("An injury from no trial"), EPlace::Hurt, [](FPath& P) { P.TrialsBegun = 3; }},
	    {TEXT("A first injury from no trial"), EPlace::UntrainedHurt, [](FPath& P) { P.TrialsBegun = 0; }},
	    // Gates passed or tried without the demonstration
	    {TEXT("Realm 4 with a Glimpse"), EPlace::Inside, [](FPath& P) { P.DemonstratedDepth = EMurimDaoDepth::Glimpse; }},
	    {TEXT("Realm 7 with Understanding"), EPlace::Realm7,
	     [](FPath& P) { P.DemonstratedDepth = EMurimDaoDepth::Understanding; }},
	    {TEXT("Realm 9 with Embodiment"), EPlace::Realm9,
	     [](FPath& P) { P.DemonstratedDepth = EMurimDaoDepth::Embodiment; }},
	    {TEXT("Peak 9 with nothing"), EPlace::Summit, [](FPath& P) { P.DemonstratedDepth = EMurimDaoDepth::None; }},
	    {TEXT("A trial at a shut gate"), EPlace::Trial, [](FPath& P) { P.DemonstratedDepth = EMurimDaoDepth::Glimpse; }},
	    {TEXT("An injury at a shut gate"), EPlace::Hurt,
	     [](FPath& P) { P.DemonstratedDepth = EMurimDaoDepth::Glimpse; }},
	    // Trials and injuries where there can be none
	    {TEXT("A trial inside a realm"), EPlace::Inside,
	     [](FPath& P)
	     {
		     P.bTrialActive = true;
		     P.TrialsBegun = 9;
	     }},
	    {TEXT("A trial at the summit"), EPlace::Summit,
	     [](FPath& P)
	     {
		     P.bTrialActive = true;
		     P.TrialsBegun = 20;
	     }},
	    {TEXT("A trial with an injury"), EPlace::Trial,
	     [](FPath& P)
	     {
		     P.InjuryHoursLeft = 10.0;
		     P.TrialsBegun = 9;
	     }},
	    {TEXT("An injury inside a realm"), EPlace::Inside,
	     [](FPath& P)
	     {
		     P.InjuryHoursLeft = 10.0;
		     P.TrialsBegun = 9;
	     }},
	    {TEXT("An injury at the summit"), EPlace::Summit,
	     [](FPath& P)
	     {
		     P.InjuryHoursLeft = 10.0;
		     P.TrialsBegun = 20;
	     }},
	    // Things a path cannot have
	    {TEXT("A reserve without training"), EPlace::Untrained, [](FPath& P) { P.Reserve = 1.0; }},
	    {TEXT("Work beyond the summit"), EPlace::Summit, [](FPath& P) { P.Effort = 1; }}};

	for (const EMurimCultivationPath Path : AllPaths)
	{
		for (const EPlace Place : AllPlaces) // Without the fault, every one of these is a good save
		{
			const FMurimCultivationState Good = MakeSave(Path, Place);
			FMurimCultivationModel Loaded;
			Expect(*this, Loaded.RestoreState(Good) && SameState(Loaded.GetState(), Good),
			       FString::Printf(TEXT("Path %d, place %d: a state from play loads"), Idx(Path),
			                       static_cast<int32>(Place)));
		}
		for (const FBreak& Break : Breaks)
		{
			FMurimCultivationState Bad = MakeSave(Path, Break.Place);
			Break.Apply(Bad.Paths[Idx(Path)]);
			ExpectRefused(Bad, FString::Printf(TEXT("%s on path %d"), Break.Name, Idx(Path)));
		}

		// The counts just inside the limits, and failures without a realm to show for them
		FMurimCultivationState Many = MakeSave(Path, EPlace::Inside);
		Many.Paths[Idx(Path)].TrialsBegun = 1000000;
		FMurimCultivationModel Loaded;
		Expect(*this, Loaded.RestoreState(Many) && SameState(Loaded.GetState(), Many), TEXT("A million trials"));
		FMurimCultivationState Unlucky = MakeSave(Path, EPlace::Untrained);
		Unlucky.Paths[Idx(Path)].TrialsBegun = 5;
		Expect(*this, Loaded.RestoreState(Unlucky) && SameState(Loaded.GetState(), Unlucky),
		       TEXT("Five failures before the first realm"));
	}
	for (const int32 Schema : {0, 1, 3, -1, MaxInt, MinInt})
	{
		FMurimCultivationState Bad = MakeSave(EMurimCultivationPath::Body, EPlace::Inside);
		Bad.SchemaVersion = Schema;
		ExpectRefused(Bad, FString::Printf(TEXT("Schema %d"), Schema));
	}

	// Refusals leave a trial under way alone as well
	FMurimCultivationModel Trying = NewCultivator();
	PlayTo(*this, Trying, EMurimCultivationPath::Essence, EPlace::Trial);
	const FMurimCultivationState During = Trying.GetState();
	FMurimCultivationState Bad = Kept;
	Bad.Paths[2].Reserve = NaN;
	Expect(*this, !Trying.RestoreState(Bad) && SameState(Trying.GetState(), During),
	       TEXT("A refused save during a trial"));
	return !HasAnyErrors();
}

// T-CORE-39: Dearer numbers leave a saved trial or injury short of sessions. It loads and goes on.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationFewSessionsT39Test, "MurimCore.Cultivation.T_CORE_39_TooFewSessions",
                                 MurimCultivationStateTest::Flags)

bool FMurimCultivationFewSessionsT39Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationStateTest;

	FMurimCultivationConfig Cheap;
	Cheap.SessionsPerStage = 4;
	for (const EMurimCultivationPath Path : AllPaths)
	{
		for (const EPlace Place : {EPlace::UntrainedTrial, EPlace::Trial, EPlace::UntrainedHurt, EPlace::Hurt})
		{
			FMurimCultivationModel Old = NewCultivator(Cheap);
			PlayTo(*this, Old, Path, Place);
			const FMurimCultivationState Save = Old.GetState();
			const int32 Stages = Save.Paths[Idx(Path)].StagesEntered;
			FMurimCultivationModel Loaded;
			Expect(
			    *this, Loaded.RestoreState(Save) && SameState(Loaded.GetState(), Save),
			    FString::Printf(TEXT("Path %d, place %d: four sessions of ten"), Idx(Path), static_cast<int32>(Place)));
			const FMurimCultivationRank Early =
			    FMurimCultivationRank::Make(Stages / 4 + 1, EMurimCultivationStage::Early);
			if (Place == EPlace::Trial || Place == EPlace::UntrainedTrial)
			{
				const int32 Trial = Loaded.GetActiveTrial(Path);
				Expect(*this, Trial == Old.GetActiveTrial(Path), TEXT("The trial keeps its number"));
				Expect(*this, Loaded.GetRemainingSessions(Path) == 0 && Loaded.GetSessionsTo(Path, Early) == 0,
				       TEXT("The step under trial needs nothing more"));
				Expect(*this, Loaded.Train(Path, 10) == 0, TEXT("No training during it"));
				FMurimCultivationModel Won = Loaded;
				Expect(*this, Won.ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Success), TEXT("It succeeds"));
				Expect(*this, Won.GetRank(Path) == Early && Won.GetState().Paths[Idx(Path)].Effort == 0,
				       TEXT("It leads to Early with nothing done"));
				Expect(*this, Loaded.ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Failure), TEXT("It fails"));
			}
			Expect(*this, Loaded.GetRemainingSessions(Path) == 6,
			       TEXT("The next attempt needs what is missing under the new numbers"));
			Expect(*this, Loaded.BeginBreakthrough(Path) == 0, TEXT("It cannot begin before"));
			Expect(*this, Loaded.Train(Path, 10) == 6, TEXT("It can be trained, injured or not"));
			Pass(Loaded, EMurimCultivationActivity::Rehabilitation, 48.0, Path);
			Expect(*this, Loaded.BeginBreakthrough(Path) != 0, TEXT("And tried again"));
		}
	}
	return !HasAnyErrors();
}

// T-CORE-39: Rules 1, 21 and 22 in the last realm. No trial and no injury can belong to Early, Mid, Late or Peak 9.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationLastRealmT39Test, "MurimCore.Cultivation.T_CORE_39_LastRealmStates",
                                 MurimCultivationStateTest::Flags)

bool FMurimCultivationLastRealmT39Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationStateTest;
	using FPath = FMurimCultivationPathState;

	const FBreak Breaks[] = {
	    {TEXT("A trial for a tenth realm"), EPlace::Realm9,
	     [](FPath& P)
	     {
		     P.bTrialActive = true;
		     P.TrialsBegun = 10;
	     }},
	    {TEXT("A trained trial for a tenth realm"), EPlace::Realm9,
	     [](FPath& P)
	     {
		     P.bTrialActive = true;
		     P.Effort = 10000;
		     P.TrialsBegun = 10;
	     }},
	    {TEXT("An injury from a tenth realm"), EPlace::Realm9,
	     [](FPath& P)
	     {
		     P.InjuryHoursLeft = 48.0;
		     P.TrialsBegun = 10;
	     }},
	    {TEXT("Eight trials"), EPlace::Realm9, [](FPath& P) { P.TrialsBegun = 8; }},
	    {TEXT("Embodiment alone"), EPlace::Realm9, [](FPath& P) { P.DemonstratedDepth = EMurimDaoDepth::Embodiment; }}};
	for (const EMurimCultivationPath Path : AllPaths)
	{
		for (int32 Stages = 33; Stages <= Summit; ++Stages)
		{
			FMurimCultivationModel Model = NewCultivator();
			Climb(*this, Model, Path, Stages);
			const FMurimCultivationState Good = Model.GetState();
			FMurimCultivationModel Loaded;
			Expect(*this, Loaded.RestoreState(Good) && SameState(Loaded.GetState(), Good), TEXT("Realm 9 loads"));
			Expect(*this, Loaded.IsImmortal(), TEXT("Immortality is loaded with it"));
			FMurimCultivationModel Present = NewCultivator();
			Climb(*this, Present, Path, 3);
			const FMurimCultivationState Kept = Present.GetState();
			for (const FBreak& Break : Breaks)
			{
				FMurimCultivationState Bad = Good;
				Break.Apply(Bad.Paths[Idx(Path)]);
				Expect(*this, !Present.RestoreState(Bad) && SameState(Present.GetState(), Kept),
				       FString::Printf(TEXT("%s, path %d at stage %d"), Break.Name, Idx(Path), Stages));
			}

			// Too much work enters one stage more below the summit, and is impossible on it
			FMurimCultivationState Much = Good;
			Much.Paths[Idx(Path)].Effort = MaxInt;
			if (Stages < Summit)
			{
				FMurimCultivationState Want = Good;
				Want.Paths[Idx(Path)].StagesEntered = Stages + 1;
				Expect(*this, Loaded.RestoreState(Much) && SameState(Loaded.GetState(), Want),
				       TEXT("A trained step of realm 9 is entered without a trial"));
				FMurimCultivationState Partly = Good;
				Partly.Paths[Idx(Path)].Effort = 9000;
				Expect(*this, Loaded.RestoreState(Partly) && SameState(Loaded.GetState(), Partly),
				       TEXT("Work towards the next stage of realm 9"));
			}
			else
			{
				Expect(*this, !Present.RestoreState(Much) && SameState(Present.GetState(), Kept),
				       TEXT("Work beyond the summit is refused, not lowered"));
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-39: Rules 6 and 21. Every gate a save has passed must have been shown, not only the gate of its present realm.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationPassedGatesT39Test, "MurimCore.Cultivation.T_CORE_39_EveryGatePassed",
                                 MurimCultivationStateTest::Flags)

bool FMurimCultivationPassedGatesT39Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationStateTest;

	for (const EMurimCultivationPath Path : AllPaths)
	{
		FMurimCultivationModel Present = NewCultivator();
		Climb(*this, Present, Path, 6);
		const FMurimCultivationState Kept = Present.GetState();
		const auto ExpectLoad = [&](const FMurimCultivationState& Save, bool bAccepted, const FString& What)
		{
			FMurimCultivationModel Model = Present;
			Expect(*this, Model.RestoreState(Save) == bAccepted,
			       What + (bAccepted ? TEXT(" should load") : TEXT(" should be refused")));
			Expect(*this, SameState(Model.GetState(), bAccepted ? Save : Kept), What + TEXT(": the state after it"));
		};

		FMurimCultivationModel Climber = NewCultivator();
		for (int32 Stages = 0; Stages <= Summit; ++Stages)
		{
			Climb(*this, Climber, Path, Stages);
			const EMurimDaoDepth Passed = Stages >= 33   ? EMurimDaoDepth::Domain
			                              : Stages >= 25 ? EMurimDaoDepth::Embodiment
			                              : Stages >= 13 ? EMurimDaoDepth::Understanding
			                                             : EMurimDaoDepth::None;
			for (int32 Raw = 0; Raw <= 5; ++Raw)
			{
				const EMurimDaoDepth Depth = static_cast<EMurimDaoDepth>(Raw);
				const FString Where = FString::Printf(TEXT("Path %d, stage %d, depth %d"), Idx(Path), Stages, Raw);
				FMurimCultivationState Save = Climber.GetState();
				Save.Paths[Idx(Path)].DemonstratedDepth = Depth;
				ExpectLoad(Save, Depth >= Passed, Where);
				if (IsThreshold(Stages))
				{
					// A trial, or an injury from one, has met the next gate as well
					const EMurimDaoDepth Next = GateOf(Stages / 4 + 1);
					const bool bMet = Depth >= Passed && Depth >= Next;
					FMurimCultivationModel Trying = Climber;
					Trying.RecordDemonstration(Path, EMurimDaoDepth::Unity);
					Trying.Train(Path, 10);
					const int32 Trial = Trying.BeginBreakthrough(Path);
					Save = Trying.GetState();
					Save.Paths[Idx(Path)].DemonstratedDepth = Depth;
					ExpectLoad(Save, bMet, Where + TEXT(", in a trial"));
					Trying.ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Overstrain);
					Save = Trying.GetState();
					Save.Paths[Idx(Path)].DemonstratedDepth = Depth;
					ExpectLoad(Save, bMet, Where + TEXT(", injured"));
				}
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-39: Rules 5, 20 and 21. The millionth trial begins and can be saved. There is no trial after it.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationMillionT39Test, "MurimCore.Cultivation.T_CORE_39_OneMillionTrials",
                                 MurimCultivationStateTest::Flags)

bool FMurimCultivationMillionT39Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationStateTest;

	constexpr int32 Million = 1000000;
	for (const EMurimCultivationPath Path : AllPaths)
	{
		for (const EPlace Place : {EPlace::Untrained, EPlace::Peak})
		{
			FMurimCultivationModel Start = NewCultivator();
			PlayTo(*this, Start, Path, Place);
			FMurimCultivationState Save = Start.GetState();
			Save.Paths[Idx(Path)].TrialsBegun = Million - 1;
			FMurimCultivationModel Model;
			Expect(*this, Model.RestoreState(Save), TEXT("999,999 trials load"));
			Expect(*this, !Model.PreviewBreakthrough(Path).bTrialsSpent && Model.PreviewBreakthrough(Path).CanBegin(),
			       TEXT("One more is promised"));
			Expect(*this, Model.BeginBreakthrough(Path) == Million, TEXT("The millionth trial has that number"));
			Expect(*this, Model.GetActiveTrial(Path) == Million, TEXT("It is under way"));
			Expect(*this, Model.PreviewBreakthrough(Path).bTrialsSpent, TEXT("It was the last one"));
			Expect(*this, Model.GetState().Paths[Idx(Path)].TrialsBegun == Million, TEXT("It is counted"));

			FMurimCultivationModel Loaded;
			Expect(*this, Loaded.RestoreState(Model.GetState()) && SameView(Loaded, Model),
			       TEXT("The millionth trial can be saved"));
			FMurimCultivationState Beyond = Model.GetState();
			Beyond.Paths[Idx(Path)].TrialsBegun = Million + 1;
			Expect(*this, !Loaded.RestoreState(Beyond) && SameView(Loaded, Model), TEXT("1,000,001 is refused"));

			// Failed, or overstrained and healed again, there is no next one
			for (const EMurimTrialOutcome Outcome : {EMurimTrialOutcome::Failure, EMurimTrialOutcome::Overstrain})
			{
				FMurimCultivationModel Last = Loaded;
				Expect(*this, Last.ResolveBreakthrough(Path, Million, Outcome), TEXT("The millionth trial ends"));
				Pass(Last, EMurimCultivationActivity::Rehabilitation, 48.0, Path);
				const FMurimCultivationState Before = Last.GetState();
				const FMurimBreakthroughPreview Preview = Last.PreviewBreakthrough(Path);
				Expect(*this,
				       Preview.bAtThreshold && Preview.MissingSessions == 0 && !Preview.bInjured &&
				           !Preview.bTrialActive && Preview.DemonstratedDepth >= Preview.RequiredDepth,
				       TEXT("Nothing else is missing"));
				Expect(*this, Preview.bTrialsSpent && !Preview.CanBegin(), TEXT("The preview names the limit"));
				Expect(*this, Last.BeginBreakthrough(Path) == 0, TEXT("No trial after the millionth"));
				Expect(*this, SameState(Last.GetState(), Before), TEXT("The refusal costs nothing"));
				Expect(*this, Last.GetActiveTrial(Path) == 0, TEXT("Nothing is under way"));
				FMurimCultivationModel Again;
				Expect(*this, Again.RestoreState(Before) && SameState(Again.GetState(), Before),
				       TEXT("A million trials load"));

				// The limit belongs to one path
				for (const EMurimCultivationPath Other : AllPaths)
				{
					if (Other != Path)
					{
						Last.Train(Other, 10);
						const FMurimBreakthroughPreview Free = Last.PreviewBreakthrough(Other);
						Expect(*this, !Free.bTrialsSpent && Free.CanBegin(),
						       TEXT("The other paths have their trials left"));
						Climb(*this, Last, Other, 1);
					}
				}
			}

			// Won, the millionth trial still leads on
			Expect(*this, Loaded.ResolveBreakthrough(Path, Million, EMurimTrialOutcome::Success),
			       TEXT("It can succeed"));
			Expect(*this, Loaded.PreviewBreakthrough(Path).bTrialsSpent, TEXT("The limit holds in the next realm"));
			Expect(*this, Loaded.GetRank(Path).GetRealm() == (Place == EPlace::Untrained ? 1 : 4),
			       TEXT("The next realm"));
		}
	}
	return !HasAnyErrors();
}

// T-CORE-39: Rule 21. No trial and no injury comes from nothing: a step takes at least one session, and a
// failure keeps it. Fewer sessions than the present numbers ask for are the work of retuning.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationNoSessionT39Test, "MurimCore.Cultivation.T_CORE_39_TrialsWithoutWork",
                                 MurimCultivationStateTest::Flags)

bool FMurimCultivationNoSessionT39Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationStateTest;

	for (const EMurimCultivationPath Path : AllPaths)
	{
		FMurimCultivationModel Present = NewCultivator();
		Climb(*this, Present, Path, 6);
		const FMurimCultivationState Kept = Present.GetState();
		const auto ExpectLoad = [&](FMurimCultivationState Save, int32 Sessions, bool bAccepted, const TCHAR* What)
		{
			Save.Paths[Idx(Path)].Effort = 1000 * Sessions;
			FMurimCultivationModel Model = Present;
			const bool bLoaded = Model.RestoreState(Save);
			Expect(*this, bLoaded == bAccepted && SameState(Model.GetState(), bAccepted ? Save : Kept),
			       FString::Printf(TEXT("Path %d at stage %d: %s with %d sessions"), Idx(Path),
			                       Save.Paths[Idx(Path)].StagesEntered, What, Sessions));
		};

		FMurimCultivationModel Climber = NewCultivator();
		for (int32 Peak = 0; Peak < Summit; Peak += 4)
		{
			Climb(*this, Climber, Path, Peak);
			FMurimCultivationModel Trying = Climber;
			Trying.RecordDemonstration(Path, EMurimDaoDepth::Unity);
			Trying.Train(Path, 10);
			const int32 Trial = Trying.BeginBreakthrough(Path);
			FMurimCultivationModel Hurt = Trying;
			Hurt.ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Overstrain);
			FMurimCultivationModel Failed = Trying;
			Failed.ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Failure);
			for (const int32 Sessions : {0, 1, 9, 10})
			{
				ExpectLoad(Trying.GetState(), Sessions, Sessions > 0, TEXT("a trial"));
				ExpectLoad(Hurt.GetState(), Sessions, Sessions > 0, TEXT("an injury"));
				// Once trained, the extra trial may have failed in an earlier realm, whose work is gone
				ExpectLoad(Failed.GetState(), Sessions, Sessions > 0 || Peak > 0, TEXT("a failure"));
				ExpectLoad(Climber.GetState(), Sessions, true, TEXT("a sound path"));
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-39: Rule 22. Amounts above the present numbers are lowered to them. No retuning costs a rank.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationRetuneT39Test, "MurimCore.Cultivation.T_CORE_39_AmountsLowered",
                                 MurimCultivationStateTest::Flags)

bool FMurimCultivationRetuneT39Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationStateTest;

	FMurimCultivationConfig Cheaper;
	Cheaper.SessionsPerStage = 4;
	FMurimCultivationConfig Dearer;
	Dearer.SessionsPerStage = 20;
	FMurimCultivationConfig Smaller;
	Smaller.EssenceGrowthPerRealm = 1.5;
	Smaller.BloodEssenceCapacity = 30.0;
	Smaller.SoulEssenceCapacity = 45.0;

	for (const EMurimCultivationPath Path : AllPaths)
	{
		for (int32 Stages = 0; Stages < Summit; ++Stages)
		{
			const FString Where = FString::Printf(TEXT("Path %d at stage %d"), Idx(Path), Stages);
			FMurimCultivationModel Old = NewCultivator();
			Climb(*this, Old, Path, Stages);
			Pass(Old, EMurimCultivationActivity::Circulation, 1000.0, Path);
			const FMurimCultivationState Climbed = Old.GetState();
			Old.Train(Path, 9);
			const FMurimCultivationState Save = Old.GetState();

			// Cheaper steps: what is now fully trained is entered inside a realm and waits at a threshold
			FMurimCultivationModel Loaded(Cheaper);
			Expect(*this, Loaded.RestoreState(Save), Where + TEXT(": cheaper steps accept the save"));
			FMurimCultivationState Want = Save;
			FMurimCultivationPathState& Mine = Want.Paths[Idx(Path)];
			const bool bWaits = IsThreshold(Stages);
			Mine.StagesEntered = bWaits ? Stages : Stages + 1;
			Mine.Effort = bWaits ? 4000 : 0;
			Expect(*this, SameState(Loaded.GetState(), Want), Where + TEXT(": cheaper steps"));

			// Dearer steps: nothing is lost and the rest is still due
			FMurimCultivationModel Costly(Dearer);
			Expect(*this, Costly.RestoreState(Save) && SameState(Costly.GetState(), Save), Where + TEXT(": dearer"));
			Expect(*this, Costly.GetRemainingSessions(Path) == 11, Where + TEXT(": still due"));

			// Smaller reserves spill what they cannot hold
			FMurimCultivationModel Tight(Smaller);
			Expect(*this, Tight.RestoreState(Climbed), Where + TEXT(": smaller reserves accept the save"));
			Want = Climbed;
			Want.Paths[Idx(Path)].Reserve = std::fmin(Climbed.Paths[Idx(Path)].Reserve, Tight.GetReserveCapacity(Path));
			Expect(*this, SameState(Tight.GetState(), Want), Where + TEXT(": smaller reserves"));
		}

		// Amounts far above, under the same numbers
		FMurimCultivationModel Model = NewCultivator();
		PlayTo(*this, Model, Path, EPlace::Inside);
		FMurimCultivationState Much = Model.GetState();
		Much.Paths[Idx(Path)].Effort = MaxInt;
		FMurimCultivationState Want = Much;
		Want.Paths[Idx(Path)].StagesEntered = 15;
		Want.Paths[Idx(Path)].Effort = 0;
		FMurimCultivationModel Loaded;
		Expect(*this, Loaded.RestoreState(Much) && SameState(Loaded.GetState(), Want), TEXT("One step, never two"));
		FMurimCultivationModel Waiting = NewCultivator();
		PlayTo(*this, Waiting, Path, EPlace::Peak);
		Want = Waiting.GetState();
		Much = Want;
		Much.Paths[Idx(Path)].Effort = MaxInt;
		Expect(*this, Loaded.RestoreState(Much) && SameState(Loaded.GetState(), Want),
		       TEXT("Peak waits for its trial"));

		// Too long an injury, and too full a fractured body
		FMurimCultivationModel Hurt = NewCultivator();
		PlayTo(*this, Hurt, Path, EPlace::Hurt);
		FMurimCultivationState Long = Hurt.GetState();
		Long.Paths[Idx(Path)].InjuryHoursLeft = 1e6;
		Long.Paths[Idx(Path)].Reserve = 1e6;
		Expect(*this, Loaded.RestoreState(Long), TEXT("A long injury loads"));
		Expect(*this, Loaded.GetInjuryHoursLeft(Path) == 48.0, TEXT("An injury lasts 48 hours at most"));
		Expect(*this, Loaded.GetReserve(Path) == Loaded.GetReserveCapacity(Path), TEXT("Full and no fuller"));
		Expect(*this, Path != EMurimCultivationPath::Body || Loaded.GetReserve(Path) == 50.0,
		       TEXT("A fractured body holds half"));
	}

	// Ten of twenty sessions under older numbers are all ten of the present ones, so rule 3 enters the step
	FMurimCultivationConfig Older;
	Older.SessionsPerStage = 20;
	FMurimCultivationModel Old = NewCultivator(Older);
	Climb(*this, Old, EMurimCultivationPath::Body, 1);
	Old.Train(EMurimCultivationPath::Body, 10);
	FMurimCultivationModel Loaded;
	Expect(*this, Loaded.RestoreState(Old.GetState()), TEXT("A save from play loads under new numbers"));
	Expect(*this, Loaded.GetRank(EMurimCultivationPath::Body).StagesEntered == 2, TEXT("A trained step is entered"));

	// A trial under way outlives cheaper numbers
	FMurimCultivationModel Trying = NewCultivator();
	PlayTo(*this, Trying, EMurimCultivationPath::Soul, EPlace::Trial);
	const int32 Trial = Trying.GetActiveTrial(EMurimCultivationPath::Soul);
	FMurimCultivationModel Resumed(Cheaper);
	Expect(*this, Resumed.RestoreState(Trying.GetState()), TEXT("A trial loads under cheaper numbers"));
	Expect(*this, Resumed.ResolveBreakthrough(EMurimCultivationPath::Soul, Trial, EMurimTrialOutcome::Success),
	       TEXT("It ends under its own number"));
	Expect(*this, Resumed.GetRank(EMurimCultivationPath::Soul).StagesEntered == 13, TEXT("It leads to Early 4"));
	return !HasAnyErrors();
}

// T-CORE-40: EC-6, AC-010. The defaults, both ends of every range, just outside, NaN and infinity. All or nothing.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationConfigT40Test, "MurimCore.Cultivation.T_CORE_40_ConfigRanges",
                                 MurimCultivationStateTest::Flags)

bool FMurimCultivationConfigT40Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationStateTest;
	using FConfig = FMurimCultivationConfig;

	const FConfig Shipped;
	const double Rules[] = {100.0, 1.0, 100.0, 2.0, 100.0, 1.0,  1.35, 1.04, 1.35,
	                        1.35,  1.0, 0.25,  8.0, 4.0,   16.0, 96.0, 48.0, 0.5}; // In the order of RealFields
	static_assert(sizeof(Rules) / sizeof(Rules[0]) == sizeof(RealFields) / sizeof(RealFields[0]));
	Expect(*this, Shipped.SchemaVersion == 1 && Shipped.SessionsPerStage == 10, TEXT("The whole numbers of the rules"));
	for (int32 Field = 0; Field < static_cast<int32>(sizeof(Rules) / sizeof(Rules[0])); ++Field)
	{
		Expect(*this, Shipped.*RealFields[Field] == Rules[Field], FString::Printf(TEXT("Default %d"), Field));
	}
	ExpectConfig(*this, Shipped, true, TEXT("The compiled defaults"));

	// A second, valid change sits beside every fault. A fault must take it back too.
	FConfig Base;
	Base.SessionsPerStage = 11;
	Base.InjuredBloodEssenceShare = 0.6;
	Base.Methods.TraitReserveSaving = 0.06;
	ExpectConfig(*this, Base, true, TEXT("Valid changes"));

	for (const int32 Value : {1, 1000, 0, 1001, -1, MaxInt, MinInt})
	{
		FConfig Config = Base;
		Config.SoulEssenceCapacity = 50.0;
		Config.SessionsPerStage = Value;
		ExpectConfig(*this, Config, Value >= 1 && Value <= 1000, FString::Printf(TEXT("A step of %d"), Value));
	}
	for (const int32 Schema : {0, 2, -1, MaxInt})
	{
		FConfig Config = Base;
		Config.SchemaVersion = Schema;
		ExpectConfig(*this, Config, false, FString::Printf(TEXT("Schema %d"), Schema));
	}

	struct FRange
	{
		const TCHAR* Name;
		FReal Field;
		double Min;
		double Max;
		double Thin = 16.0; // The hours on thin ground beside it, which two of the ranges depend on
	};
	const FRange Ranges[] = {{TEXT("bloodEssenceCapacity"), &FConfig::BloodEssenceCapacity, 1.0, 10000.0},
	                         {TEXT("essenceCapacity"), &FConfig::EssenceCapacity, 1.0, 10000.0},
	                         {TEXT("soulEssenceCapacity"), &FConfig::SoulEssenceCapacity, 1.0, 10000.0},
	                         {TEXT("bloodEssenceGrowthPerRealm"), &FConfig::BloodEssenceGrowthPerRealm, 1.0, 4.0},
	                         {TEXT("soulEssenceGrowthPerRealm"), &FConfig::SoulEssenceGrowthPerRealm, 1.0, 4.0},
	                         {TEXT("essenceGrowthPerRealm"), &FConfig::EssenceGrowthPerRealm, 1.01, 4.0},
	                         {TEXT("strengthGrowthPerRealm"), &FConfig::StrengthGrowthPerRealm, 1.01, 3.0},
	                         {TEXT("durabilityGrowthPerRealm"), &FConfig::DurabilityGrowthPerRealm, 1.01, 3.0},
	                         {TEXT("soulStrengthGrowthPerRealm"), &FConfig::SoulStrengthGrowthPerRealm, 1.01, 3.0},
	                         {TEXT("speedGrowthPerRealm"), &FConfig::SpeedGrowthPerRealm, 1.001, 1.15},
	                         {TEXT("bloodEssenceRestHours"), &FConfig::BloodEssenceRestHours, 0.01, 0.5},
	                         {TEXT("bloodEssenceLullHours"), &FConfig::BloodEssenceLullHours, 0.5, 2.0},
	                         {TEXT("essenceFavorableHours"), &FConfig::EssenceFavorableHours, 2.0, 8.0},
	                         {TEXT("essenceHours"), &FConfig::EssenceHours, 4.0, 48.0, 48.0},
	                         {TEXT("essenceHours under thin ground"), &FConfig::EssenceHours, 4.0, 16.0},
	                         {TEXT("essenceThinHours"), &FConfig::EssenceThinHours, 8.0, 48.0},
	                         {TEXT("soulEssenceHours"), &FConfig::SoulEssenceHours, 16.0, 2400.0, 8.0},
	                         {TEXT("soulEssenceHours over thin ground"), &FConfig::SoulEssenceHours, 32.0, 2400.0},
	                         {TEXT("rehabilitationHours"), &FConfig::RehabilitationHours, 1.0, 720.0},
	                         {TEXT("injuredBloodEssenceShare"), &FConfig::InjuredBloodEssenceShare, 0.1, 0.95}};
	for (const FRange& Range : Ranges)
	{
		const auto Try = [this, &Base, &Range](double Value, bool bAccepted)
		{
			FConfig Config = Base;
			Config.EssenceThinHours = Range.Thin;
			Config.*Range.Field = Value;
			ExpectConfig(*this, Config, bAccepted, FString::Printf(TEXT("%s of %.17g"), Range.Name, Value));
		};
		Try(Range.Min, true);
		Try(Range.Max, true);
		Try(0.5 * (Range.Min + Range.Max), true);
		Try(std::nextafter(Range.Min, -Infinity), false);
		Try(std::nextafter(Range.Max, Infinity), false);
		Try(0.0, false);
		Try(-Range.Max, false);
		Try(NaN, false);
		Try(Infinity, false);
		Try(-Infinity, false);
	}
	return !HasAnyErrors();
}

// T-CORE-40: Blood Essence takes at most half of the fastest circulation, and the slowest circulation at most half of
// Soul Essence. So Blood Essence is first and Soul Essence last in any surroundings.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationHoursT40Test, "MurimCore.Cultivation.T_CORE_40_OrderOfRecoveryTimes",
                                 MurimCultivationStateTest::Flags)

bool FMurimCultivationHoursT40Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationStateTest;

	const auto TryBoth = [this](double Rest, double Lull, double Favorable, double Circulation, double Seclusion,
	                            bool bAccepted, double Thin = 0.0)
	{
		FMurimCultivationConfig Config;
		Config.SessionsPerStage = 7;
		Config.BloodEssenceRestHours = Rest;
		Config.BloodEssenceLullHours = Lull;
		Config.EssenceHours = Circulation;
		Config.EssenceFavorableHours = Favorable;
		Config.EssenceThinHours = Thin == 0.0 ? Circulation : Thin; // No worse than ordinary ground unless told
		Config.SoulEssenceHours = Seclusion;
		ExpectConfig(*this, Config, bAccepted,
		             FString::Printf(TEXT("%.17g, %.17g, %.17g, %.17g, %.17g and %.17g hours"), Rest, Lull, Favorable,
		                             Circulation, Config.EssenceThinHours, Seclusion));
	};
	// Surroundings that make no difference leave one time for circulation, so its two neighbours meet the same number
	const auto Try = [&TryBoth](double Rest, double Lull, double Circulation, double Seclusion, bool bAccepted)
	{ TryBoth(Rest, Lull, Circulation, Circulation, Seclusion, bAccepted); };
	const auto Above = [](double Value) { return std::nextafter(Value, Infinity); };
	const auto Under = [](double Value) { return std::nextafter(Value, 0.0); };

	// Exact halves all the way, at the bottom, in the middle and at the top
	Try(0.01, 0.02, 0.04, 0.08, true);
	Try(3.0, 6.0, 12.0, 24.0, true);
	Try(300.0, 600.0, 1200.0, 2400.0, true);
	Try(0.01, 600.0, 1200.0, 2400.0, true);
	Try(0.01, 0.02, 0.04, 2400.0, true);

	// A hair more than half, from either side of each pair
	Try(Above(3.0), 6.0, 12.0, 24.0, false);
	Try(3.0, Under(6.0), 12.0, 24.0, false);
	Try(1.0, Above(6.0), 12.0, 24.0, false);
	Try(1.0, 6.0, Under(12.0), 24.0, false);
	Try(1.0, 2.0, Above(12.0), 24.0, false);
	Try(1.0, 2.0, 12.0, Under(24.0), false);

	// In order, but too close, equal or the wrong way round
	Try(2.0, 3.0, 12.0, 24.0, false);
	Try(1.0, 8.0, 12.0, 24.0, false);
	Try(1.0, 2.0, 16.0, 24.0, false);
	Try(3.0, 3.0, 12.0, 24.0, false);
	Try(1.0, 6.0, 6.0, 24.0, false);
	Try(1.0, 2.0, 12.0, 12.0, false);
	Try(24.0, 12.0, 6.0, 3.0, false);

	// The shortest and the longest
	Try(Under(0.01), 1.0, 8.0, 96.0, false);
	Try(1.0, 2.0, 4.0, Above(2400.0), false);

	// Favorable surroundings may be no better than ordinary ones, but never worse
	TryBoth(1.0, 2.0, 12.0, 12.0, 24.0, true);
	TryBoth(1.0, 2.0, Under(12.0), 12.0, 24.0, true);
	TryBoth(1.0, 2.0, Above(12.0), 12.0, 24.0, false);
	TryBoth(1.0, 2.0, 12.0, Under(12.0), 24.0, false);
	TryBoth(1.0, 2.0, 16.0, 12.0, 48.0, false);

	// A lull answers to the favorable time. Half of the ordinary time is not enough.
	TryBoth(1.0, 2.0, 4.0, 12.0, 24.0, true);
	TryBoth(1.0, 2.0, Under(4.0), 12.0, 24.0, false);
	TryBoth(1.0, Above(2.0), 4.0, 12.0, 24.0, false);
	TryBoth(1.0, 6.0, 4.0, 12.0, 24.0, false);

	// Seclusion answers to the ordinary time. Twice the favorable time is not enough.
	TryBoth(1.0, 2.0, 4.0, 12.0, Under(24.0), false);
	TryBoth(1.0, 2.0, 4.0, 12.0, 8.0, false);

	// The shortest favorable time
	TryBoth(0.01, 0.02, 0.04, 8.0, 96.0, true);
	TryBoth(0.01, 0.02, Under(0.04), 8.0, 96.0, false);

	// Thin ground may be no worse than ordinary ground, but never better
	TryBoth(1.0, 2.0, 4.0, 12.0, 48.0, true, Above(12.0));
	TryBoth(1.0, 2.0, 4.0, 12.0, 48.0, false, Under(12.0));
	TryBoth(1.0, 2.0, 4.0, Above(12.0), 48.0, false, 12.0);
	TryBoth(1.0, 2.0, 4.0, 12.0, 48.0, false, 4.0);

	// Seclusion answers to the thin ground. Twice the ordinary time is not enough.
	TryBoth(1.0, 2.0, 4.0, 12.0, 48.0, true, 24.0);
	TryBoth(1.0, 2.0, 4.0, 12.0, 48.0, false, Above(24.0));
	TryBoth(1.0, 2.0, 4.0, 12.0, Under(48.0), false, 24.0);
	TryBoth(1.0, 2.0, 4.0, 12.0, 24.0, false, 16.0);
	TryBoth(0.01, 0.02, 0.04, 0.04, 2400.0, true, 1200.0);
	TryBoth(0.01, 0.02, 0.04, 0.04, 2400.0, false, Above(1200.0));
	return !HasAnyErrors();
}

// T-CORE-40: The numbers of the methods. The defaults, both ends of every range, just outside, NaN and infinity. Where
// a range ends at another field, it ends here at what that field ships with.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationMethodConfigT40Test,
                                 "MurimCore.Cultivation.T_CORE_40_MethodConfigRanges", MurimCultivationStateTest::Flags)

bool FMurimCultivationMethodConfigT40Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationStateTest;
	using FConfig = FMurimCultivationConfig;

	// Valid changes on both sides of the file sit beside every fault. A fault must take them back too.
	FConfig Base;
	Base.SessionsPerStage = 11;
	Base.Methods.MaterialsPerStage = 7.0;
	Base.Methods.LowRealmSwitchHours = 20.0;
	ExpectConfig(*this, Base, true, TEXT("Valid changes"));

	struct FRange
	{
		const TCHAR* Name;
		FMethodReal Field;
		double Shipped;
		double Min;
		double Max;
	};
	const FRange Ranges[] = {
	    {TEXT("sectTrainingRate"), &FMethods::SectTrainingRate, 1.15, 1.0, 1.30},
	    {TEXT("grandTrainingRate"), &FMethods::GrandTrainingRate, 1.30, 1.15, 1.50},
	    {TEXT("supremeTrainingRate"), &FMethods::SupremeTrainingRate, 1.50, 1.30, 3.0},
	    {TEXT("sectReserveSaving"), &FMethods::SectReserveSaving, 0.03, 0.0, 0.06},
	    {TEXT("grandReserveSaving"), &FMethods::GrandReserveSaving, 0.06, 0.03, 0.10},
	    {TEXT("supremeReserveSaving"), &FMethods::SupremeReserveSaving, 0.10, 0.06, 0.25},
	    {TEXT("traitReserveSaving"), &FMethods::TraitReserveSaving, 0.05, 0.0, 0.1},
	    {TEXT("materialsPerStage"), &FMethods::MaterialsPerStage, 6.0, 1.0, 1000.0},
	    {TEXT("selfReliantMaterialRate"), &FMethods::SelfReliantMaterialRate, 1.25, 1.0, 3.0},
	    {TEXT("selfReliantGroundShare"), &FMethods::SelfReliantGroundShare, 0.25, 0.0, 1.0},
	    {TEXT("selfReliantTribulationIntensity"), &FMethods::SelfReliantTribulationIntensity, 1.20, 1.0, 3.0},
	    {TEXT("unorthodoxTribulationIntensity"), &FMethods::UnorthodoxTribulationIntensity, 1.25, 1.0, 3.0},
	    {TEXT("unorthodoxTrainingRate"), &FMethods::UnorthodoxTrainingRate, 1.25, 1.0, 3.0},
	    {TEXT("unorthodoxStagnationPerSession"), &FMethods::UnorthodoxStagnationPerSession, 3.0, 0.0, 100.0},
	    {TEXT("unorthodoxHeartStrainPerSession"), &FMethods::UnorthodoxHeartStrainPerSession, 0.5, 0.0, 100.0},
	    {TEXT("unorthodoxYamenHeat"), &FMethods::UnorthodoxYamenHeat, 10.0, 0.0, 100.0},
	    {TEXT("unorthodoxSectHostility"), &FMethods::UnorthodoxSectHostility, 10.0, 0.0, 100.0},
	    {TEXT("favorableTrainingRate"), &FMethods::FavorableTrainingRate, 1.10, 1.0, 3.0},
	    {TEXT("thinTrainingRate"), &FMethods::ThinTrainingRate, 0.80, 0.1, 1.0},
	    {TEXT("cloudedTrainingRate"), &FMethods::CloudedTrainingRate, 0.85, 0.70, 1.0},
	    {TEXT("stagnantTrainingRate"), &FMethods::StagnantTrainingRate, 0.70, 0.1, 0.85},
	    {TEXT("stagnationClearedPerDay"), &FMethods::StagnationClearedPerDay, 10.0, 0.1, 100.0},
	    {TEXT("daoHeartSettledPerDay"), &FMethods::DaoHeartSettledPerDay, 5.0, 0.1, 100.0},
	    {TEXT("sectEvolutionHours"), &FMethods::SectEvolutionHours, 24.0, 1.0, 720.0},
	    {TEXT("grandEvolutionHours"), &FMethods::GrandEvolutionHours, 36.0, 1.0, 720.0},
	    {TEXT("supremeEvolutionHours"), &FMethods::SupremeEvolutionHours, 48.0, 1.0, 720.0},
	    {TEXT("lowRealmSwitchHours"), &FMethods::LowRealmSwitchHours, 24.0, 1.0, 720.0},
	    {TEXT("middleRealmSwitchHours"), &FMethods::MiddleRealmSwitchHours, 48.0, 1.0, 720.0},
	    {TEXT("highRealmSwitchHours"), &FMethods::HighRealmSwitchHours, 72.0, 1.0, 720.0},
	    {TEXT("reattunementStart"), &FMethods::ReattunementStart, 0.70, 0.1, 1.0},
	    {TEXT("reattunementFloor"), &FMethods::ReattunementFloor, 0.85, 0.1, 1.0}};
	static_assert(sizeof(Ranges) / sizeof(Ranges[0]) == sizeof(MethodReals) / sizeof(MethodReals[0]));
	for (const FRange& Range : Ranges)
	{
		Expect(*this, FMethods{}.*Range.Field == Range.Shipped, FString(Range.Name) + TEXT(" as shipped"));
		const auto Try = [this, &Base, &Range](double Value, bool bAccepted)
		{
			FConfig Config = Base;
			Config.Methods.*Range.Field = Value;
			ExpectConfig(*this, Config, bAccepted, FString::Printf(TEXT("%s of %.17g"), Range.Name, Value));
		};
		Try(Range.Min, true);
		Try(Range.Max, true);
		Try(0.5 * (Range.Min + Range.Max), true);
		Try(std::nextafter(Range.Min, -Infinity), false);
		Try(std::nextafter(Range.Max, Infinity), false);
		Try(0.0, Range.Min <= 0.0);
		Try(-Range.Max, false);
		Try(NaN, false);
		Try(Infinity, false);
		Try(-Infinity, false);
	}

	struct FWholeRange
	{
		const TCHAR* Name;
		FMethodWhole Field;
		int32 Shipped;
		int32 Min;
		int32 Max;
	};
	const FWholeRange WholeRanges[] = {
	    {TEXT("sectEvolutionRealm"), &FMethods::SectEvolutionRealm, 2, 1, 4},
	    {TEXT("grandEvolutionRealm"), &FMethods::GrandEvolutionRealm, 4, 2, 7},
	    {TEXT("supremeEvolutionRealm"), &FMethods::SupremeEvolutionRealm, 7, 4, 9},
	    {TEXT("reattunementSessions"), &FMethods::ReattunementSessions, 4, 1, 100},
	    {TEXT("familiarReattunementSessions"), &FMethods::FamiliarReattunementSessions, 1, 1, 4}};
	static_assert(sizeof(WholeRanges) / sizeof(WholeRanges[0]) == sizeof(MethodWholes) / sizeof(MethodWholes[0]));
	for (const FWholeRange& Range : WholeRanges)
	{
		Expect(*this, FMethods{}.*Range.Field == Range.Shipped, FString(Range.Name) + TEXT(" as shipped"));
		for (const int32 Value :
		     {Range.Min, Range.Max, (Range.Min + Range.Max) / 2, Range.Min - 1, Range.Max + 1, 0, -1, MaxInt, MinInt})
		{
			FConfig Config = Base;
			Config.Methods.*Range.Field = Value;
			ExpectConfig(*this, Config, Value >= Range.Min && Value <= Range.Max,
			             FString::Printf(TEXT("%s of %d"), Range.Name, Value));
		}
	}
	return !HasAnyErrors();
}

// T-CORE-40: Fields whose ranges end at each other. All of them can go to either end together, equal ones are in order,
// and no better grade or clearer band may be worth less than the one before it.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationMethodOrderT40Test,
                                 "MurimCore.Cultivation.T_CORE_40_OrderOfMethodNumbers",
                                 MurimCultivationStateTest::Flags)

bool FMurimCultivationMethodOrderT40Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationStateTest;
	using FConfig = FMurimCultivationConfig;

	const auto Above = [](double Value) { return std::nextafter(Value, Infinity); };
	const auto Under = [](double Value) { return std::nextafter(Value, -Infinity); };

	struct FGrades
	{
		const TCHAR* Name;
		FMethodReal Sect;
		FMethodReal Grand;
		FMethodReal Supreme;
		double Min;
		double Max;
	};
	const FGrades Rows[] = {{TEXT("Training rates"), &FMethods::SectTrainingRate, &FMethods::GrandTrainingRate,
	                         &FMethods::SupremeTrainingRate, 1.0, 3.0},
	                        {TEXT("Reserve savings"), &FMethods::SectReserveSaving, &FMethods::GrandReserveSaving,
	                         &FMethods::SupremeReserveSaving, 0.0, 0.25}};
	for (const FGrades& Row : Rows)
	{
		const auto Try = [this, &Row](double Sect, double Grand, double Supreme, bool bAccepted)
		{
			FConfig Config;
			Config.SessionsPerStage = 7;
			Config.Methods.*Row.Sect = Sect;
			Config.Methods.*Row.Grand = Grand;
			Config.Methods.*Row.Supreme = Supreme;
			ExpectConfig(*this, Config, bAccepted,
			             FString::Printf(TEXT("%s of %.17g, %.17g and %.17g"), Row.Name, Sect, Grand, Supreme));
		};
		const double Middle = 0.5 * (Row.Min + Row.Max);
		Try(Row.Min, Row.Min, Row.Min, true);
		Try(Middle, Middle, Middle, true);
		Try(Row.Max, Row.Max, Row.Max, true);
		Try(Row.Min, Middle, Row.Max, true);
		Try(Row.Min, Row.Min, Row.Max, true);
		Try(Row.Min, Row.Max, Row.Max, true);

		// A hair out of order, from either side of each pair, and wholly the wrong way round
		Try(Above(Middle), Middle, Row.Max, false);
		Try(Middle, Under(Middle), Row.Max, false);
		Try(Row.Min, Above(Middle), Middle, false);
		Try(Row.Min, Middle, Under(Middle), false);
		Try(Row.Max, Middle, Row.Min, false);

		// In order, but off either end
		Try(Under(Row.Min), Row.Min, Row.Min, false);
		Try(Under(Row.Min), Under(Row.Min), Under(Row.Min), false);
		Try(Row.Max, Row.Max, Above(Row.Max), false);
		Try(Above(Row.Max), Above(Row.Max), Above(Row.Max), false);
	}

	const auto TryBands = [this](double Clouded, double Stagnant, bool bAccepted)
	{
		FConfig Config;
		Config.SessionsPerStage = 7;
		Config.Methods.CloudedTrainingRate = Clouded;
		Config.Methods.StagnantTrainingRate = Stagnant;
		ExpectConfig(*this, Config, bAccepted,
		             FString::Printf(TEXT("Clouded at %.17g and stagnant at %.17g"), Clouded, Stagnant));
	};
	TryBands(0.1, 0.1, true);
	TryBands(0.5, 0.5, true);
	TryBands(1.0, 1.0, true);
	TryBands(1.0, 0.1, true);
	TryBands(Under(0.5), 0.5, false);
	TryBands(0.5, Above(0.5), false);
	TryBands(0.1, 1.0, false);
	TryBands(0.1, Under(0.1), false);
	TryBands(Under(0.1), Under(0.1), false);
	TryBands(Above(1.0), 1.0, false);
	TryBands(Above(1.0), Above(1.0), false);

	const auto TryRealms = [this](int32 Sect, int32 Grand, int32 Supreme, bool bAccepted)
	{
		FConfig Config;
		Config.SessionsPerStage = 7;
		Config.Methods.SectEvolutionRealm = Sect;
		Config.Methods.GrandEvolutionRealm = Grand;
		Config.Methods.SupremeEvolutionRealm = Supreme;
		ExpectConfig(*this, Config, bAccepted,
		             FString::Printf(TEXT("Evolution from realms %d, %d and %d"), Sect, Grand, Supreme));
	};
	TryRealms(1, 1, 1, true);
	TryRealms(5, 5, 5, true);
	TryRealms(9, 9, 9, true);
	TryRealms(1, 5, 9, true);
	TryRealms(6, 5, 9, false);
	TryRealms(1, 6, 5, false);
	TryRealms(9, 5, 1, false);
	TryRealms(0, 1, 1, false);
	TryRealms(0, 0, 0, false);
	TryRealms(9, 9, 10, false);
	TryRealms(10, 10, 10, false);

	const auto TrySessions = [this](int32 Unfamiliar, int32 Familiar, bool bAccepted)
	{
		FConfig Config;
		Config.SessionsPerStage = 7;
		Config.Methods.ReattunementSessions = Unfamiliar;
		Config.Methods.FamiliarReattunementSessions = Familiar;
		ExpectConfig(*this, Config, bAccepted,
		             FString::Printf(TEXT("%d sessions to attune and %d if familiar"), Unfamiliar, Familiar));
	};
	TrySessions(1, 1, true);
	TrySessions(100, 100, true);
	TrySessions(100, 1, true);
	TrySessions(1, 2, false);
	TrySessions(99, 100, false);
	TrySessions(101, 101, false);
	TrySessions(0, 0, false);
	return !HasAnyErrors();
}

// T-CORE-40: Configure and Reset start over untrained. The model plays by the numbers it is given.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationConfigureT40Test,
                                 "MurimCore.Cultivation.T_CORE_40_ConfigureStartsOver",
                                 MurimCultivationStateTest::Flags)

bool FMurimCultivationConfigureT40Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationStateTest;

	FMurimCultivationConfig Own;
	Own.SessionsPerStage = 3;
	FMurimCultivationConfig Broken = Own;
	Broken.EssenceHours = NaN;
	const FMurimCultivationState Fresh = FMurimCultivationModel().GetState();
	for (int32 Way = 0; Way < 3; ++Way)
	{
		FMurimCultivationModel Model = NewCultivator(Own);
		PlayTo(*this, Model, EMurimCultivationPath::Body, EPlace::Trial);
		PlayTo(*this, Model, EMurimCultivationPath::Essence, EPlace::Hurt);
		PlayTo(*this, Model, EMurimCultivationPath::Soul, EPlace::Summit);
		Expect(*this,
		       Model.IsImmortal() && Model.IsInjured(EMurimCultivationPath::Essence) &&
		           Model.GetActiveTrial(EMurimCultivationPath::Body) != 0,
		       TEXT("Something to start over from"));
		if (Way == 0)
		{
			Model.Reset();
		}
		else
		{
			Model.Configure(Way == 1 ? Own : Broken);
		}
		Expect(*this, SameState(Model.GetState(), Fresh) && !Model.IsImmortal(), TEXT("Untrained again"));
		TakeUpMethods(Model);
		const int32 Step = Way == 2 ? 10 : 3;
		for (const EMurimCultivationPath Path : AllPaths)
		{
			const FMurimCultivationRank Last = FMurimCultivationRank::Make(9, EMurimCultivationStage::Peak);
			Expect(*this, Model.GetRemainingSessions(Path) == Step, TEXT("The sessions of a step in these numbers"));
			Expect(*this, Model.GetSessionsTo(Path, Last) == 36 * Step,
			       TEXT("The sessions of the ladder in these numbers"));
			Expect(*this, Model.Train(Path, 100) == Step, TEXT("What a step takes"));
		}
	}
	return !HasAnyErrors();
}

#endif
