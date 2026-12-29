#include "MurimCultivationStateRules.h"
#include "MurimCoreMath.h"
#include "MurimCultivationMethods.h"

namespace
{
bool IsFiniteAmount(double Value)
{
	return MurimCoreMath::IsFiniteDouble(Value) && Value >= 0.0;
}

bool IsOnScale(double Value)
{
	return IsFiniteAmount(Value) && Value <= MurimCultivationStateRules::FullScale;
}

EMurimCultivationMethod MethodAt(int32 Index)
{
	return static_cast<EMurimCultivationMethod>(Index + 1);
}

const FMurimKnownMethod& Known(const FMurimCultivationState& State, const FMurimMethodEntry& Entry)
{
	return State.Methods[static_cast<int32>(Entry.Method) - 1];
}

bool HasMet(const FMurimCultivationState& State, const FMurimCatalystEntry& Entry)
{
	return State.bCatalystsMet[static_cast<int32>(Entry.Catalyst) - 1];
}

bool HasValuesInRange(const FMurimCultivationPathState& State)
{
	return State.StagesEntered >= 0 && State.StagesEntered <= MurimCultivation::StageCount && State.Effort >= 0 &&
	       State.DemonstratedDepth <= EMurimDaoDepth::Unity && IsFiniteAmount(State.Reserve) &&
	       IsFiniteAmount(State.InjuryHoursLeft) && State.TrialsBegun <= MurimCultivation::MaxTrials &&
	       IsFiniteAmount(State.ChangeHoursLeft) && IsOnScale(State.Stagnation) && State.ReattunementLeft >= 0 &&
	       State.ReattunementLeft <= State.ReattunementSpan;
}

/** Nothing leads past the summit, and an untrained path has no reserve. */
bool HasPossibleHoldings(const FMurimCultivationPathState& State)
{
	const FMurimCultivationRank Rank{State.StagesEntered};
	if (Rank.IsSummit())
	{
		return State.Effort == 0;
	}
	return Rank.IsTrained() || State.Reserve == 0.0;
}

bool HasPossibleTrials(const FMurimCultivationPathState& State)
{
	const FMurimCultivationRank Rank{State.StagesEntered};
	const bool bInjured = State.InjuryHoursLeft > 0.0;
	if (State.bTrialActive && bInjured)
	{
		return false;
	}

	// An injury comes from a trial for the next realm, so that one had been begun as well.
	const bool bNextRealmTried = State.bTrialActive || bInjured;
	if (bNextRealmTried && !Rank.IsAtThreshold())
	{
		return false;
	}
	// Every step takes at least one session, and a failed trial takes none of them away.
	const bool bTriedFromHere = bNextRealmTried || (!Rank.IsTrained() && State.TrialsBegun > 0);
	if (bTriedFromHere && State.Effort == 0)
	{
		return false;
	}
	const int32 RealmsTried = Rank.GetRealm() + (bNextRealmTried ? 1 : 0);
	for (int32 Realm = 1; Realm <= RealmsTried; ++Realm)
	{
		if (State.DemonstratedDepth < MurimCultivation::GetRequiredDepth(Realm))
		{
			return false;
		}
	}
	return State.TrialsBegun >= RealmsTried;
}

/** A method has absorbed one catalyst for each step above its first grade, in order, and each was met. */
bool HasPossibleGrowth(const FMurimCultivationState& State, const FMurimMethodEntry& Entry)
{
	const FMurimKnownMethod& Method = Known(State, Entry);
	bool bMayGrow = Method.bKnown && State.Paths[static_cast<int32>(Entry.Path)].StagesEntered > 0;
	for (int32 Step = 0; Step < MurimCultivation::EvolutionCount; ++Step)
	{
		if (Method.Absorbed[Step] == EMurimEvolutionCatalyst::None)
		{
			bMayGrow = bMayGrow && Step < static_cast<int32>(Entry.StartGrade);
			continue;
		}
		const FMurimCatalystEntry* Catalyst = MurimCultivation::FindCatalyst(Method.Absorbed[Step]);
		if (!bMayGrow || Step < static_cast<int32>(Entry.StartGrade) || !Catalyst || Catalyst->Path != Entry.Path ||
		    static_cast<int32>(Catalyst->From) != Step || !HasMet(State, *Catalyst))
		{
			return false;
		}
	}
	return Method.bKnown || !Method.bAttunedBefore;
}

/** How many methods of a path fit. */
template <typename TFits>
int32 CountMethods(const FMurimCultivationState& State, EMurimCultivationPath Path, TFits Fits)
{
	int32 Count = 0;
	for (int32 Index = 0; Index < MurimCultivation::MethodCount; ++Index)
	{
		const FMurimMethodEntry& Entry = *MurimCultivation::FindMethod(MethodAt(Index));
		Count += Entry.Path == Path && Fits(Entry, State.Methods[Index]) ? 1 : 0;
	}
	return Count;
}

/** The first method of a path is attuned at once, so a path that has ever had one has an attuned one. */
bool HasAttunedMethod(const FMurimCultivationState& State, EMurimCultivationPath Path)
{
	return CountMethods(State, Path, [](const FMurimMethodEntry&, const FMurimKnownMethod& Method)
	                    { return Method.bAttunedBefore; }) > 0;
}

/** Attuning takes a switch, and so a second method. That one need not have been attuned before it was left. */
bool CanBeAttuning(const FMurimCultivationState& State, EMurimCultivationPath Path)
{
	const int32 KnownCount = CountMethods(State, Path, [](const FMurimMethodEntry&, const FMurimKnownMethod& Method)
	                                      { return Method.bKnown; });
	return KnownCount > 1 && HasAttunedMethod(State, Path);
}

/**
 * Whether anything on this path can have left residue. Only Unorthodox practice does. A method that was left before it
 * was attuned bears no mark of having been practiced, so knowing one has to be enough.
 */
bool KnowsForcedMethod(const FMurimCultivationState& State, EMurimCultivationPath Path)
{
	return CountMethods(State, Path, [](const FMurimMethodEntry& Entry, const FMurimKnownMethod& Method)
	                    { return Method.bKnown && Entry.Style == EMurimMethodStyle::Unorthodox; }) > 0;
}

bool HasPossibleChange(const FMurimCultivationState& State, const FMurimCultivationPathState& Path,
                       const FMurimMethodEntry& Practiced)
{
	if (Path.NextMethod == EMurimCultivationMethod::None && Path.NextCatalyst == EMurimEvolutionCatalyst::None)
	{
		return Path.ChangeHoursLeft == 0.0;
	}
	if (Path.ChangeHoursLeft == 0.0)
	{
		return false;
	}
	if (Path.NextCatalyst == EMurimEvolutionCatalyst::None)
	{
		const FMurimMethodEntry* Next = MurimCultivation::FindMethod(Path.NextMethod);
		return Next && Next->Path == Practiced.Path && Next->Method != Practiced.Method && Known(State, *Next).bKnown;
	}
	const FMurimCatalystEntry* Next = MurimCultivation::FindCatalyst(Path.NextCatalyst);
	return Path.NextMethod == EMurimCultivationMethod::None && Next && Next->Path == Practiced.Path &&
	       Next->From == MurimCultivationStateRules::GetGrade(Practiced.Method, Known(State, Practiced)) &&
	       HasMet(State, *Next) && Path.StagesEntered > 0;
}

bool HasPossiblePractice(const FMurimCultivationState& State, EMurimCultivationPath PathId)
{
	const FMurimCultivationPathState& Path = State.Paths[static_cast<int32>(PathId)];
	if (Path.Method == EMurimCultivationMethod::None)
	{
		// Training takes a method, and nobody goes back to having none.
		return Path.StagesEntered == 0 && Path.Effort == 0 && Path.ReattunementSpan == 0 &&
		       Path.NextMethod == EMurimCultivationMethod::None && Path.NextCatalyst == EMurimEvolutionCatalyst::None &&
		       Path.ChangeHoursLeft == 0.0 && !HasAttunedMethod(State, PathId);
	}
	const FMurimMethodEntry* Practiced = MurimCultivation::FindMethod(Path.Method);
	if (!Practiced || Practiced->Path != PathId || !Known(State, *Practiced).bKnown)
	{
		return false;
	}
	const bool bPossibleAttunement = Path.ReattunementLeft == 0
	                                     ? Path.ReattunementSpan == 0 && Known(State, *Practiced).bAttunedBefore
	                                     : CanBeAttuning(State, PathId);
	return bPossibleAttunement && HasPossibleChange(State, Path, *Practiced);
}
} // namespace

EMurimMethodGrade MurimCultivationStateRules::GetGrade(EMurimCultivationMethod Method, const FMurimKnownMethod& Known)
{
	const FMurimMethodEntry* Entry = MurimCultivation::FindMethod(Method);
	int32 Grade = Entry ? static_cast<int32>(Entry->StartGrade) : 0;
	for (const EMurimEvolutionCatalyst Absorbed : Known.Absorbed)
	{
		Grade += Absorbed != EMurimEvolutionCatalyst::None ? 1 : 0;
	}
	return static_cast<EMurimMethodGrade>(Grade);
}

bool MurimCultivationStateRules::CouldComeFromPlay(const FMurimCultivationState& State)
{
	if (State.SchemaVersion != FMurimCultivationState{}.SchemaVersion || !IsOnScale(State.DaoHeart))
	{
		return false;
	}
	for (int32 Index = 0; Index < MurimCultivation::MethodCount; ++Index)
	{
		if (!HasPossibleGrowth(State, *MurimCultivation::FindMethod(MethodAt(Index))))
		{
			return false;
		}
	}
	// Nothing but forced practice strains the Dao Heart.
	bool bUnexplainedStrain = State.DaoHeart < FullScale;
	for (int32 Index = 0; Index < MurimCultivation::PathCount; ++Index)
	{
		const FMurimCultivationPathState& Path = State.Paths[Index];
		const EMurimCultivationPath PathId = static_cast<EMurimCultivationPath>(Index);
		const bool bForced = KnowsForcedMethod(State, PathId);
		if (!HasValuesInRange(Path) || !HasPossibleHoldings(Path) || !HasPossibleTrials(Path) ||
		    !HasPossiblePractice(State, PathId) || (Path.Stagnation > 0.0 && !bForced))
		{
			return false;
		}
		bUnexplainedStrain = bUnexplainedStrain && !bForced;
	}
	return !bUnexplainedStrain;
}
