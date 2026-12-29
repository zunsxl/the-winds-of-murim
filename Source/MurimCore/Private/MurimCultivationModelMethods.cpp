#include "Math/UnrealMathUtility.h"
#include "MurimCultivationModel.h"
#include "MurimCultivationStateRules.h"

// How a method carries training, prices and residue. The ladder, trials, reserves and time are in
// MurimCultivationModel.cpp.

namespace
{
using MurimCultivationStateRules::FullScale;
using MurimCultivationStateRules::SameShare;

constexpr double HoursPerDay = 24.0;
constexpr double Same = FullScale * SameShare;

int32 IndexOf(EMurimCultivationMethod Method)
{
	return static_cast<int32>(Method) - 1;
}

int32 IndexOf(EMurimEvolutionCatalyst Catalyst)
{
	return static_cast<int32>(Catalyst) - 1;
}

/** False without a method. */
bool HasStyle(EMurimCultivationMethod Method, EMurimMethodStyle Style)
{
	const FMurimMethodEntry* Entry = MurimCultivation::FindMethod(Method);
	return Entry && Entry->Style == Style;
}

EMurimStagnation BandOf(double Stagnation)
{
	if (Stagnation <= 25.0 + Same)
	{
		return EMurimStagnation::Clear;
	}
	if (Stagnation <= 55.0 + Same)
	{
		return EMurimStagnation::Clouded;
	}
	return Stagnation <= 80.0 + Same ? EMurimStagnation::Stagnant : EMurimStagnation::Blocked;
}
/** A half counts up, even where the product came out a hair below it. */
int32 ToEffort(double Rate)
{
	return FMath::Max(1, FMath::RoundToInt32(Rate * MurimCultivation::EffortPerSession + 1.0e-6));
}

double ToRate(int32 Effort)
{
	return static_cast<double>(Effort) / MurimCultivation::EffortPerSession;
}
} // namespace

bool FMurimMethodPreview::CanBegin() const
{
	return !bUnknown && !bNoMethod && !bAlreadyPracticed && !bWrongGrade && !bRealmTooLow && !bChangeUnderWay &&
	       !bTrialActive;
}

// ---- Training ----

int32 FMurimCultivationModel::GetEffortPerStage() const
{
	return Config.SessionsPerStage * MurimCultivation::EffortPerSession;
}

bool FMurimCultivationModel::IsStepOpen(const FMurimCultivationPathState& State) const
{
	return State.StagesEntered < MurimCultivation::StageCount && State.Effort < GetEffortPerStage();
}

int32 FMurimCultivationModel::GetRemainingSessions(EMurimCultivationPath Path,
                                                   EMurimCultivationSurroundings Ground) const
{
	return CountSessions(Path, At(Path).StagesEntered + 1, Ground);
}

int32 FMurimCultivationModel::GetSessionsTo(EMurimCultivationPath Path, FMurimCultivationRank Target,
                                            EMurimCultivationSurroundings Ground) const
{
	return CountSessions(Path, Target.StagesEntered, Ground);
}

int32 FMurimCultivationModel::CountSessions(EMurimCultivationPath Path, int32 Stages,
                                            EMurimCultivationSurroundings Ground) const
{
	const int32 Goal = FMath::Min(Stages, MurimCultivation::StageCount);
	FMurimCultivationPathState Ahead = At(Path);
	// A step under trial needs nothing more, even if stages have been retuned to need more since it began.
	Ahead.Effort = Ahead.bTrialActive ? GetEffortPerStage() : Ahead.Effort;
	int32 Sessions = 0;
	while (Ahead.StagesEntered < Goal)
	{
		if (IsStepOpen(Ahead))
		{
			Practice(Ahead, Ground);
			++Sessions;
		}
		else
		{
			// A trained step at a threshold. The count takes its trial as passed.
			++Ahead.StagesEntered;
			Ahead.Effort = 0;
		}
	}
	return Sessions;
}

int32 FMurimCultivationModel::Train(EMurimCultivationPath Path, int32 Sessions, EMurimCultivationSurroundings Ground)
{
	FMurimCultivationPathState& State = At(Path);
	if (State.Method == EMurimCultivationMethod::None || State.bTrialActive)
	{
		return 0;
	}
	const bool bStepOpen = IsStepOpen(State);
	const int32 StagesBefore = State.StagesEntered;
	int32 Used = 0;
	while (Used < Sessions &&
	       (bStepOpen ? IsStepOpen(State) && State.StagesEntered == StagesBefore : State.ReattunementLeft > 0))
	{
		Practice(State, Ground);
		++Used;
	}
	if (State.ReattunementLeft == 0)
	{
		Progress.Methods[IndexOf(State.Method)].bAttunedBefore = true;
	}
	if (HasStyle(State.Method, EMurimMethodStyle::Unorthodox))
	{
		Progress.DaoHeart = FMath::Max(0.0, Progress.DaoHeart - Used * Config.Methods.UnorthodoxHeartStrainPerSession);
	}
	return Used;
}

void FMurimCultivationModel::Practice(FMurimCultivationPathState& State, EMurimCultivationSurroundings Ground) const
{
	if (IsStepOpen(State))
	{
		State.Effort = FMath::Min(State.Effort + GetSessionEffort(State, Ground),
		                          GetEffortPerStage() * 2 - 1); // What is over never trains a whole step by itself
		if (!IsStepOpen(State))
		{
			const bool bAtThreshold = FMurimCultivationRank{State.StagesEntered}.IsAtThreshold();
			State.StagesEntered += bAtThreshold ? 0 : 1;
			const bool bKeepsRest = !bAtThreshold && !FMurimCultivationRank{State.StagesEntered}.IsSummit();
			// What is over counts towards the next stage, but nothing can be done ahead for a realm not yet entered.
			State.Effort = bAtThreshold ? GetEffortPerStage() : (bKeepsRest ? State.Effort - GetEffortPerStage() : 0);
		}
	}
	if (State.ReattunementLeft > 0 && --State.ReattunementLeft == 0)
	{
		State.ReattunementSpan = 0;
	}
	if (HasStyle(State.Method, EMurimMethodStyle::Unorthodox))
	{
		State.Stagnation = FMath::Min(FullScale, State.Stagnation + Config.Methods.UnorthodoxStagnationPerSession);
	}
}

int32 FMurimCultivationModel::GetSessionEffort(const FMurimCultivationPathState& State,
                                               EMurimCultivationSurroundings Ground) const
{
	const FMurimCultivationMethodConfig& M = Config.Methods;
	const double GroundRates[] = {1.0, M.FavorableTrainingRate, M.ThinTrainingRate};
	const double StagnationRates[] = {1.0, M.CloudedTrainingRate, M.StagnantTrainingRate, M.StagnantTrainingRate};
	const double Rate =
	    GetMethodRate(State.Method, GetMethodGrade(State.Method), State.ReattunementLeft, State.ReattunementSpan) *
	    ApplyGround(State.Method, GroundRates[static_cast<int32>(Ground)]) *
	    StagnationRates[static_cast<int32>(BandOf(State.Stagnation))];
	return ToEffort(Rate);
}

double FMurimCultivationModel::GetTrainingRate(EMurimCultivationPath Path, EMurimCultivationSurroundings Ground) const
{
	return ToRate(GetSessionEffort(At(Path), Ground));
}

double FMurimCultivationModel::GetMethodRate(EMurimCultivationMethod Method, EMurimMethodGrade Grade,
                                             int32 ReattunementLeft, int32 ReattunementSpan) const
{
	const FMurimCultivationMethodConfig& M = Config.Methods;
	const double GradeRates[] = {1.0, M.SectTrainingRate, M.GrandTrainingRate, M.SupremeTrainingRate};
	double Rate = GradeRates[static_cast<int32>(Grade)];
	if (ReattunementLeft > 0)
	{
		const double Done = static_cast<double>(ReattunementSpan - ReattunementLeft) / ReattunementSpan;
		Rate = FMath::Max(Rate * (M.ReattunementStart + (1.0 - M.ReattunementStart) * Done), M.ReattunementFloor);
	}
	return Rate * (HasStyle(Method, EMurimMethodStyle::Unorthodox) ? M.UnorthodoxTrainingRate : 1.0);
}

double FMurimCultivationModel::ApplyGround(EMurimCultivationMethod Method, double GroundRate) const
{
	if (HasStyle(Method, EMurimMethodStyle::SelfReliant))
	{
		return 1.0 + (GroundRate - 1.0) * Config.Methods.SelfReliantGroundShare;
	}
	if (Method == EMurimCultivationMethod::None)
	{
		return 1.0;
	}
	// Good ground has nothing for a forced method, while barren ground starves it like any other.
	return HasStyle(Method, EMurimMethodStyle::Unorthodox) ? FMath::Min(GroundRate, 1.0) : GroundRate;
}

double FMurimCultivationModel::GetCirculationHours(EMurimCultivationSurroundings Ground) const
{
	const double Hours[] = {Config.EssenceHours, Config.EssenceFavorableHours, Config.EssenceThinHours};
	const double Here = Hours[static_cast<int32>(Ground)];
	const double GroundRate = Config.EssenceHours / Here;
	const double Rate = ApplyGround(At(EMurimCultivationPath::Essence).Method, GroundRate);
	return Rate == GroundRate ? Here : Config.EssenceHours / Rate;
}

double FMurimCultivationModel::GetMaterials(EMurimCultivationMethod Method) const
{
	return Config.Methods.MaterialsPerStage *
	       (HasStyle(Method, EMurimMethodStyle::SelfReliant) ? Config.Methods.SelfReliantMaterialRate : 1.0);
}

double FMurimCultivationModel::GetMaterialsPerStage(EMurimCultivationPath Path) const
{
	return GetMaterials(At(Path).Method);
}

// ---- Methods ----

void FMurimCultivationModel::LearnMethod(EMurimCultivationMethod Method)
{
	if (MurimCultivation::FindMethod(Method))
	{
		Progress.Methods[IndexOf(Method)].bKnown = true;
	}
}

bool FMurimCultivationModel::KnowsMethod(EMurimCultivationMethod Method) const
{
	return MurimCultivation::FindMethod(Method) && Progress.Methods[IndexOf(Method)].bKnown;
}

EMurimCultivationMethod FMurimCultivationModel::GetMethod(EMurimCultivationPath Path) const
{
	return At(Path).Method;
}

EMurimMethodGrade FMurimCultivationModel::GetMethodGrade(EMurimCultivationMethod Method) const
{
	return MurimCultivation::FindMethod(Method)
	           ? MurimCultivationStateRules::GetGrade(Method, Progress.Methods[IndexOf(Method)])
	           : EMurimMethodGrade::Common;
}

TArray<FMurimMethodTrait> FMurimCultivationModel::GetMethodTraits(EMurimCultivationMethod Method) const
{
	TArray<FMurimMethodTrait> Traits;
	const FMurimMethodEntry* Entry = MurimCultivation::FindMethod(Method);
	if (!Entry)
	{
		return Traits;
	}
	if (Entry->StartGrade != EMurimMethodGrade::Common)
	{
		Traits.Add(Entry->LineageTrait);
	}
	for (const EMurimEvolutionCatalyst Absorbed : Progress.Methods[IndexOf(Method)].Absorbed)
	{
		if (const FMurimCatalystEntry* Catalyst = MurimCultivation::FindCatalyst(Absorbed))
		{
			Traits.Add(Catalyst->Trait);
		}
	}
	return Traits;
}

bool FMurimCultivationModel::AreTraitsActive(EMurimCultivationPath Path) const
{
	return At(Path).Method != EMurimCultivationMethod::None && At(Path).ReattunementLeft == 0;
}

int32 FMurimCultivationModel::GetReattunementLeft(EMurimCultivationPath Path) const
{
	return At(Path).ReattunementLeft;
}

double FMurimCultivationModel::GetReserveShare(EMurimCultivationPath Path, EMurimTraitNature Nature) const
{
	const FMurimCultivationMethodConfig& M = Config.Methods;
	const double Savings[] = {0.0, M.SectReserveSaving, M.GrandReserveSaving, M.SupremeReserveSaving};
	const EMurimCultivationMethod Method = At(Path).Method;
	double Saved = Savings[static_cast<int32>(GetMethodGrade(Method))];
	if (AreTraitsActive(Path))
	{
		for (const FMurimMethodTrait& Trait : GetMethodTraits(Method))
		{
			Saved += Trait.Nature == Nature ? M.TraitReserveSaving : 0.0;
		}
	}
	return 1.0 - Saved;
}

double FMurimCultivationModel::GetPrice(EMurimCultivationPath Path, double Amount) const
{
	return Amount * GetReserveShare(Path, EMurimTraitNature::Burst);
}

// ---- Switching and evolving ----

FMurimMethodPreview FMurimCultivationModel::PreviewSwitch(EMurimCultivationMethod Method) const
{
	FMurimMethodPreview Preview;
	const FMurimMethodEntry* Entry = MurimCultivation::FindMethod(Method);
	Preview.bUnknown = !KnowsMethod(Method);
	if (!Entry)
	{
		return Preview;
	}
	const FMurimCultivationPathState& State = At(Entry->Path);
	Preview.Method = Method;
	Preview.Grade = GetMethodGrade(Method);
	if (State.Method != EMurimCultivationMethod::None)
	{
		Preview.SeclusionHours = GetSwitchHours(GetRank(Entry->Path).GetRealm());
		Preview.ReattunementSessions = GetReattunementSessions(Method);
	}
	Preview.FirstTrainingRate = ToRate(
	    ToEffort(GetMethodRate(Method, Preview.Grade, Preview.ReattunementSessions, Preview.ReattunementSessions)));
	Preview.FullTrainingRate = ToRate(ToEffort(GetMethodRate(Method, Preview.Grade, 0, 0)));
	Preview.MaterialsPerStage = GetMaterials(Method);
	Preview.bAlreadyPracticed = State.Method == Method;
	Preview.bChangeUnderWay = State.ChangeHoursLeft > 0.0;
	Preview.bTrialActive = State.bTrialActive;
	return Preview;
}

bool FMurimCultivationModel::BeginSwitch(EMurimCultivationMethod Method)
{
	const FMurimMethodPreview Preview = PreviewSwitch(Method);
	if (!Preview.CanBegin())
	{
		return false;
	}
	FMurimCultivationPathState& State = At(MurimCultivation::FindMethod(Method)->Path);
	if (State.Method == EMurimCultivationMethod::None)
	{
		State.Method = Method;
		Progress.Methods[IndexOf(Method)].bAttunedBefore = true;
		return true;
	}
	State.NextMethod = Method;
	State.ChangeHoursLeft = Preview.SeclusionHours;
	return true;
}

FMurimMethodPreview FMurimCultivationModel::PreviewEvolution(EMurimEvolutionCatalyst Catalyst) const
{
	FMurimMethodPreview Preview;
	const FMurimCatalystEntry* Entry = MurimCultivation::FindCatalyst(Catalyst);
	Preview.bUnknown = !HasMetCatalyst(Catalyst);
	if (!Entry)
	{
		return Preview;
	}
	const FMurimCultivationPathState& State = At(Entry->Path);
	const int32 Realms[] = {Config.Methods.SectEvolutionRealm, Config.Methods.GrandEvolutionRealm,
	                        Config.Methods.SupremeEvolutionRealm};
	Preview.Method = State.Method;
	Preview.Grade = static_cast<EMurimMethodGrade>(static_cast<int32>(Entry->From) + 1);
	Preview.SeclusionHours = GetEvolutionHours(Entry->From);
	Preview.ReattunementSessions = State.ReattunementLeft;
	Preview.FirstTrainingRate =
	    ToRate(ToEffort(GetMethodRate(State.Method, Preview.Grade, State.ReattunementLeft, State.ReattunementSpan)));
	Preview.FullTrainingRate = ToRate(ToEffort(GetMethodRate(State.Method, Preview.Grade, 0, 0)));
	Preview.MaterialsPerStage = GetMaterials(State.Method);
	Preview.RequiredRealm = Realms[static_cast<int32>(Entry->From)];
	Preview.bNoMethod = State.Method == EMurimCultivationMethod::None;
	Preview.bWrongGrade = !Preview.bNoMethod && GetMethodGrade(State.Method) != Entry->From;
	Preview.bRealmTooLow = GetRank(Entry->Path).GetRealm() < Preview.RequiredRealm;
	Preview.bChangeUnderWay = State.ChangeHoursLeft > 0.0;
	Preview.bTrialActive = State.bTrialActive;
	return Preview;
}

bool FMurimCultivationModel::BeginEvolution(EMurimEvolutionCatalyst Catalyst)
{
	const FMurimMethodPreview Preview = PreviewEvolution(Catalyst);
	if (!Preview.CanBegin())
	{
		return false;
	}
	FMurimCultivationPathState& State = At(MurimCultivation::FindCatalyst(Catalyst)->Path);
	State.NextCatalyst = Catalyst;
	State.ChangeHoursLeft = Preview.SeclusionHours;
	return true;
}

bool FMurimCultivationModel::AbandonMethodChange(EMurimCultivationPath Path)
{
	FMurimCultivationPathState& State = At(Path);
	const bool bUnderWay = State.ChangeHoursLeft > 0.0;
	State.NextMethod = EMurimCultivationMethod::None;
	State.NextCatalyst = EMurimEvolutionCatalyst::None;
	State.ChangeHoursLeft = 0.0;
	return bUnderWay;
}

double FMurimCultivationModel::GetMethodChangeHoursLeft(EMurimCultivationPath Path) const
{
	return At(Path).ChangeHoursLeft;
}

void FMurimCultivationModel::FinishMethodChange(EMurimCultivationPath Path)
{
	FMurimCultivationPathState& State = At(Path);
	if (const FMurimCatalystEntry* Catalyst = MurimCultivation::FindCatalyst(State.NextCatalyst))
	{
		Progress.Methods[IndexOf(State.Method)].Absorbed[static_cast<int32>(Catalyst->From)] = Catalyst->Catalyst;
	}
	else
	{
		const int32 Sessions = GetReattunementSessions(State.NextMethod);
		State.Method = State.NextMethod;
		State.ReattunementLeft = Sessions;
		State.ReattunementSpan = Sessions;
	}
	AbandonMethodChange(Path);
}

int32 FMurimCultivationModel::GetReattunementSessions(EMurimCultivationMethod Method) const
{
	const bool bFamiliar = MurimCultivation::FindMethod(Method) && Progress.Methods[IndexOf(Method)].bAttunedBefore;
	return bFamiliar ? Config.Methods.FamiliarReattunementSessions : Config.Methods.ReattunementSessions;
}

double FMurimCultivationModel::GetChangeHours(EMurimCultivationPath Path) const
{
	const FMurimCultivationPathState& State = At(Path);
	if (const FMurimCatalystEntry* Catalyst = MurimCultivation::FindCatalyst(State.NextCatalyst))
	{
		return GetEvolutionHours(Catalyst->From);
	}
	double Hours = 0.0;
	for (int32 Realm = 0; State.NextMethod != EMurimCultivationMethod::None && Realm <= GetRank(Path).GetRealm();
	     ++Realm)
	{
		Hours = FMath::Max(Hours, GetSwitchHours(Realm));
	}
	return Hours;
}

double FMurimCultivationModel::GetEvolutionHours(EMurimMethodGrade From) const
{
	const double Hours[] = {Config.Methods.SectEvolutionHours, Config.Methods.GrandEvolutionHours,
	                        Config.Methods.SupremeEvolutionHours};
	return Hours[static_cast<int32>(From)];
}

double FMurimCultivationModel::GetSwitchHours(int32 Realm) const
{
	if (Realm <= 3)
	{
		return Config.Methods.LowRealmSwitchHours;
	}
	return Realm <= 6 ? Config.Methods.MiddleRealmSwitchHours : Config.Methods.HighRealmSwitchHours;
}

void FMurimCultivationModel::RecordCatalyst(EMurimEvolutionCatalyst Catalyst)
{
	if (MurimCultivation::FindCatalyst(Catalyst))
	{
		Progress.bCatalystsMet[IndexOf(Catalyst)] = true;
	}
}

bool FMurimCultivationModel::HasMetCatalyst(EMurimEvolutionCatalyst Catalyst) const
{
	return MurimCultivation::FindCatalyst(Catalyst) && Progress.bCatalystsMet[IndexOf(Catalyst)];
}

// ---- What a style brings with it ----

double FMurimCultivationModel::GetStyleIntensity(EMurimCultivationPath Path) const
{
	const EMurimCultivationMethod Method = At(Path).Method;
	if (HasStyle(Method, EMurimMethodStyle::SelfReliant))
	{
		return Config.Methods.SelfReliantTribulationIntensity;
	}
	return HasStyle(Method, EMurimMethodStyle::Unorthodox) ? Config.Methods.UnorthodoxTribulationIntensity : 1.0;
}

double FMurimCultivationModel::GetStagnation(EMurimCultivationPath Path) const
{
	return At(Path).Stagnation;
}

EMurimStagnation FMurimCultivationModel::GetStagnationBand(EMurimCultivationPath Path) const
{
	return BandOf(At(Path).Stagnation);
}

double FMurimCultivationModel::GetDaoHeart() const
{
	return Progress.DaoHeart;
}

EMurimDaoHeart FMurimCultivationModel::GetDaoHeartBand() const
{
	if (Progress.DaoHeart >= 70.0 - Same)
	{
		return EMurimDaoHeart::Clear;
	}
	return Progress.DaoHeart >= 35.0 - Same ? EMurimDaoHeart::Unsettled : EMurimDaoHeart::Strained;
}

FMurimPublicStanding FMurimCultivationModel::GetPublicStanding(EMurimCultivationPath Path) const
{
	const EMurimCultivationMethod Method = At(Path).Method;
	FMurimPublicStanding Standing;
	if (HasStyle(Method, EMurimMethodStyle::Orthodox))
	{
		Standing.Regard = EMurimPublicRegard::Respected;
	}
	else if (HasStyle(Method, EMurimMethodStyle::Unorthodox))
	{
		Standing.Regard = EMurimPublicRegard::Condemned;
		Standing.YamenHeat = Config.Methods.UnorthodoxYamenHeat;
		Standing.SectHostility = Config.Methods.UnorthodoxSectHostility;
		Standing.WorstResidentHarm = EMurimResidentHarm::Incapacitated;
	}
	return Standing;
}

void FMurimCultivationModel::SettleResidue(EMurimCultivationActivity Activity, double Hours)
{
	const double Days = Hours / HoursPerDay;
	for (FMurimCultivationPathState& State : Progress.Paths)
	{
		const double Left = State.Stagnation - Days * Config.Methods.StagnationClearedPerDay;
		State.Stagnation = Left > Same ? Left : 0.0;
	}
	if (Activity == EMurimCultivationActivity::Reflection)
	{
		const double Settled = Progress.DaoHeart + Days * Config.Methods.DaoHeartSettledPerDay;
		Progress.DaoHeart = Settled < FullScale - Same ? Settled : FullScale;
	}
}
