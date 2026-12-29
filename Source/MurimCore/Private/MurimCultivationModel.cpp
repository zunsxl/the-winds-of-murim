#include "MurimCultivationModel.h"
#include "Math/UnrealMathUtility.h"
#include "MurimConfigValidator.h"
#include "MurimCoreMath.h"

namespace
{
constexpr double SameShare = 1.0e-9;  // Closer than this share of the whole is the same, however time was divided
constexpr double SameMoment = 1.0e-7; // In hours, for the moment a reserve empties. A tick is over 5,000 times as long

using FCultivationTunable = double FMurimCultivationConfig::*;

/** GrowthPerRealm^(Stages/4). Whole realms are plain products, so they stay exact. */
double GrowOverStages(double GrowthPerRealm, int32 Stages)
{
	double Growth = 1.0;
	for (int32 Realm = 0; Realm < Stages / MurimCultivation::StagesPerRealm; ++Realm)
	{
		Growth *= GrowthPerRealm;
	}
	const double GrowthPerStage = FMath::Sqrt(FMath::Sqrt(GrowthPerRealm));
	for (int32 Stage = 0; Stage < Stages % MurimCultivation::StagesPerRealm; ++Stage)
	{
		Growth *= GrowthPerStage;
	}
	return Growth;
}

bool IsFiniteAmount(double Value)
{
	return MurimCoreMath::IsFiniteDouble(Value) && Value >= 0.0;
}

bool HasValuesInRange(const FMurimCultivationPathState& State)
{
	return State.StagesEntered >= 0 && State.StagesEntered <= MurimCultivation::StageCount && State.Sessions >= 0 &&
	       State.DemonstratedDepth <= EMurimDaoDepth::Unity && IsFiniteAmount(State.Reserve) &&
	       IsFiniteAmount(State.InjuryHoursLeft) && State.TrialsBegun <= MurimCultivation::MaxTrials;
}

/** Nothing leads past the summit, and an untrained path has no reserve. */
bool HasPossibleHoldings(const FMurimCultivationPathState& State)
{
	const FMurimCultivationRank Rank{State.StagesEntered};
	if (Rank.IsSummit())
	{
		return State.Sessions == 0;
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
	// Every step takes at least one session, and only entering a stage clears them.
	const bool bTriedFromHere = bNextRealmTried || (!Rank.IsTrained() && State.TrialsBegun > 0);
	if (bTriedFromHere && State.Sessions == 0)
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
} // namespace

FMurimCultivationModel::FMurimCultivationModel(const FMurimCultivationConfig& InConfig)
{
	Configure(InConfig);
}

void FMurimCultivationModel::Configure(const FMurimCultivationConfig& InConfig)
{
	Config = InConfig;
	MurimConfigValidator::ValidateCultivationConfig(Config);
	Reset();
}

void FMurimCultivationModel::Reset()
{
	Progress = FMurimCultivationState{};
	SustainedArts.Reset();
}

FMurimCultivationRank FMurimCultivationModel::GetRank(EMurimCultivationPath Path) const
{
	return FMurimCultivationRank{At(Path).StagesEntered};
}

bool FMurimCultivationModel::IsImmortal() const
{
	for (const FMurimCultivationPathState& State : Progress.Paths)
	{
		if (FMurimCultivationRank{State.StagesEntered}.GetRealm() == MurimCultivation::RealmCount)
		{
			return true;
		}
	}
	return false;
}

int32 FMurimCultivationModel::GetRemainingSessions(EMurimCultivationPath Path) const
{
	const FMurimCultivationPathState& State = At(Path);
	return State.bTrialActive || GetRank(Path).IsSummit() ? 0 : Config.SessionsPerStage - State.Sessions;
}

int32 FMurimCultivationModel::GetSessionsTo(EMurimCultivationPath Path, FMurimCultivationRank Target) const
{
	const int32 Entered = At(Path).StagesEntered;
	const int32 Goal = FMath::Min(Target.StagesEntered, MurimCultivation::StageCount);
	return Goal > Entered ? GetRemainingSessions(Path) + (Goal - Entered - 1) * Config.SessionsPerStage : 0;
}

int32 FMurimCultivationModel::Train(EMurimCultivationPath Path, int32 Sessions)
{
	const int32 Used = FMath::Clamp(Sessions, 0, GetRemainingSessions(Path));
	At(Path).Sessions += Used;
	EnterTrainedStage(Path);
	return Used;
}

void FMurimCultivationModel::RecordDemonstration(EMurimCultivationPath Path, EMurimDaoDepth Depth)
{
	EMurimDaoDepth& Deepest = At(Path).DemonstratedDepth;
	if (Depth > Deepest && Depth <= EMurimDaoDepth::Unity)
	{
		Deepest = Depth;
	}
}

EMurimDaoDepth FMurimCultivationModel::GetDemonstratedDepth(EMurimCultivationPath Path) const
{
	return At(Path).DemonstratedDepth;
}

FMurimBreakthroughPreview FMurimCultivationModel::PreviewBreakthrough(EMurimCultivationPath Path) const
{
	const FMurimCultivationRank Rank = GetRank(Path);
	FMurimBreakthroughPreview Preview;
	Preview.Destination = Rank;
	if (Rank.GetRealm() < MurimCultivation::RealmCount)
	{
		const int32 NextRealm = Rank.GetRealm() + 1;
		Preview.Destination = FMurimCultivationRank::Make(NextRealm, EMurimCultivationStage::Early);
		Preview.RequiredDepth = MurimCultivation::GetRequiredDepth(NextRealm);
	}
	Preview.bAtThreshold = Rank.IsAtThreshold();
	Preview.bHeavenlyTribulation = Preview.RequiredDepth != EMurimDaoDepth::None;
	Preview.DemonstratedDepth = GetDemonstratedDepth(Path);
	Preview.MissingSessions = GetSessionsTo(Path, Preview.Destination);
	Preview.bInjured = IsInjured(Path);
	Preview.bTrialActive = At(Path).bTrialActive;
	Preview.bTrialsSpent = At(Path).TrialsBegun >= MurimCultivation::MaxTrials;
	return Preview;
}

int32 FMurimCultivationModel::BeginBreakthrough(EMurimCultivationPath Path)
{
	FMurimCultivationPathState& State = At(Path);
	if (!PreviewBreakthrough(Path).CanBegin())
	{
		return 0;
	}
	State.bTrialActive = true;
	return ++State.TrialsBegun;
}

bool FMurimCultivationModel::ResolveBreakthrough(EMurimCultivationPath Path, int32 TrialNumber,
                                                 EMurimTrialOutcome Outcome)
{
	FMurimCultivationPathState& State = At(Path);
	if (!State.bTrialActive || TrialNumber != State.TrialsBegun)
	{
		return false;
	}
	State.bTrialActive = false;
	if (Outcome == EMurimTrialOutcome::Success)
	{
		EnterNextStage(Path);
	}
	else if (Outcome == EMurimTrialOutcome::Overstrain)
	{
		State.InjuryHoursLeft = Config.RehabilitationHours;
		State.Reserve = FMath::Min(State.Reserve, GetReserveCapacity(Path));
	}
	return true;
}

int32 FMurimCultivationModel::GetActiveTrial(EMurimCultivationPath Path) const
{
	const FMurimCultivationPathState& State = At(Path);
	return State.bTrialActive ? State.TrialsBegun : 0;
}

bool FMurimCultivationModel::IsInjured(EMurimCultivationPath Path) const
{
	return At(Path).InjuryHoursLeft > 0.0;
}

double FMurimCultivationModel::GetInjuryHoursLeft(EMurimCultivationPath Path) const
{
	return At(Path).InjuryHoursLeft;
}

double FMurimCultivationModel::GetReserveCapacity(EMurimCultivationPath Path) const
{
	const bool bFractured = Path == EMurimCultivationPath::Body && IsInjured(Path);
	return GetHealthyCapacity(Path) * (bFractured ? Config.InjuredBloodEssenceShare : 1.0);
}

double FMurimCultivationModel::GetHealthyCapacity(EMurimCultivationPath Path) const
{
	const FMurimCultivationRank Rank = GetRank(Path);
	if (!Rank.IsTrained())
	{
		return 0.0;
	}
	struct FReserveTunables
	{
		FCultivationTunable Capacity;
		FCultivationTunable GrowthPerRealm;
	};
	static constexpr FReserveTunables ByPath[MurimCultivation::PathCount] = {
	    {&FMurimCultivationConfig::BloodEssenceCapacity, &FMurimCultivationConfig::BloodEssenceGrowthPerRealm},
	    {&FMurimCultivationConfig::EssenceCapacity, &FMurimCultivationConfig::EssenceGrowthPerRealm},
	    {&FMurimCultivationConfig::SoulEssenceCapacity, &FMurimCultivationConfig::SoulEssenceGrowthPerRealm}};
	const FReserveTunables& Tunables = ByPath[static_cast<int32>(Path)];
	return Config.*Tunables.Capacity * GrowOverStages(Config.*Tunables.GrowthPerRealm, Rank.StagesEntered - 1);
}

double FMurimCultivationModel::GetReserve(EMurimCultivationPath Path) const
{
	return At(Path).Reserve;
}

bool FMurimCultivationModel::CanSpend(EMurimCultivationPath Path, double Amount) const
{
	const double Reserve = GetReserve(Path);
	const double Same = GetHealthyCapacity(Path) * SameShare;
	return MurimCoreMath::IsFiniteDouble(Amount) && Amount > 0.0 && Reserve > Same && Amount <= Reserve + Same;
}

bool FMurimCultivationModel::TrySpend(EMurimCultivationPath Path, double Amount)
{
	if (!CanSpend(Path, Amount))
	{
		return false;
	}
	const double Left = GetReserve(Path) - Amount;
	if (Left > GetHealthyCapacity(Path) * SameShare)
	{
		At(Path).Reserve = Left;
	}
	else
	{
		Empty(Path);
	}
	return true;
}

int64 FMurimCultivationModel::BeginSustainedArt(EMurimCultivationPath Path, double DrainPerHour)
{
	const bool bEmpty = GetReserve(Path) <= GetHealthyCapacity(Path) * SameShare;
	const bool bDrains = DrainPerHour > 0.0 && MurimCoreMath::IsFiniteDouble(GetDrainPerHour(Path) + DrainPerHour);
	if (bEmpty || !bDrains)
	{
		return 0;
	}
	SustainedArts.Add(FSustainedArt{++LastArtNumber, Path, DrainPerHour});
	return LastArtNumber;
}

bool FMurimCultivationModel::ReleaseSustainedArt(int64 ArtNumber)
{
	return SustainedArts.RemoveAll([ArtNumber](const FSustainedArt& Art) { return Art.Number == ArtNumber; }) > 0;
}

bool FMurimCultivationModel::IsSustainingArt(int64 ArtNumber) const
{
	return SustainedArts.ContainsByPredicate([ArtNumber](const FSustainedArt& Art) { return Art.Number == ArtNumber; });
}

double FMurimCultivationModel::GetDrainPerHour(EMurimCultivationPath Path) const
{
	double Total = 0.0;
	for (const FSustainedArt& Art : SustainedArts)
	{
		Total += Art.Path == Path ? Art.DrainPerHour : 0.0;
	}
	return Total;
}

void FMurimCultivationModel::AdvanceTime(const FMurimCultivationPastime& Pastime)
{
	if (FMath::IsNaN(Pastime.Hours) || Pastime.Hours <= 0.0)
	{
		return;
	}

	double HoursLeft = Pastime.Hours;
	if (Pastime.Activity == EMurimCultivationActivity::Rehabilitation && IsInjured(Pastime.TreatedPath))
	{
		// Healing raises what Body can hold, so the time before and after it counts separately.
		double& InjuryHoursLeft = At(Pastime.TreatedPath).InjuryHoursLeft;
		const double HoursTreated = FMath::Min(HoursLeft, InjuryHoursLeft);
		PassHours(Pastime, HoursTreated);
		InjuryHoursLeft -= HoursTreated;
		HoursLeft -= HoursTreated;
		// A crumb of time left on either side would count as more injury or as healthy rest.
		const double SameHours = Config.RehabilitationHours * SameShare;
		InjuryHoursLeft = InjuryHoursLeft > SameHours ? InjuryHoursLeft : 0.0;
		HoursLeft = HoursLeft > SameHours ? HoursLeft : 0.0;
	}
	PassHours(Pastime, HoursLeft);
}

FMurimBodyAttributes FMurimCultivationModel::GetTrainedBody() const
{
	const int32 Stages = At(EMurimCultivationPath::Body).StagesEntered;
	return FMurimBodyAttributes{GrowOverStages(Config.StrengthGrowthPerRealm, Stages),
	                            GrowOverStages(Config.SpeedGrowthPerRealm, Stages),
	                            GrowOverStages(Config.DurabilityGrowthPerRealm, Stages)};
}

FMurimBodyAttributes FMurimCultivationModel::GetEffectiveBody() const
{
	static constexpr double ByFatigue[] = {1.0, 1.0, 0.9, 0.75, 0.6};
	const double Multiplier = ByFatigue[static_cast<int32>(GetFatigue())];
	FMurimBodyAttributes Body = GetTrainedBody();
	Body.Strength *= Multiplier;
	Body.Speed *= Multiplier;
	Body.Durability *= Multiplier;
	return Body;
}

EMurimBodyFatigue FMurimCultivationModel::GetFatigue() const
{
	const double Reserve = GetReserve(EMurimCultivationPath::Body);
	const double Capacity = GetHealthyCapacity(EMurimCultivationPath::Body); // An injury never lifts fatigue
	const double Same = Capacity * SameShare;
	if (!GetRank(EMurimCultivationPath::Body).IsTrained() || Reserve > Capacity / 2.0 + Same)
	{
		return EMurimBodyFatigue::Fresh;
	}
	if (Reserve > Capacity / 4.0 + Same)
	{
		return EMurimBodyFatigue::Visible;
	}
	if (Reserve > Capacity / 10.0 + Same)
	{
		return EMurimBodyFatigue::Labored;
	}
	return Reserve > Same ? EMurimBodyFatigue::Severe : EMurimBodyFatigue::Exhausted;
}

double FMurimCultivationModel::GetSoulStrength() const
{
	return GrowOverStages(Config.SoulStrengthGrowthPerRealm, At(EMurimCultivationPath::Soul).StagesEntered);
}

FMurimCultivationState FMurimCultivationModel::GetState() const
{
	return Progress;
}

bool FMurimCultivationModel::RestoreState(const FMurimCultivationState& State)
{
	if (State.SchemaVersion != FMurimCultivationState{}.SchemaVersion)
	{
		return false;
	}
	for (const FMurimCultivationPathState& Saved : State.Paths)
	{
		if (!HasValuesInRange(Saved) || !HasPossibleHoldings(Saved) || !HasPossibleTrials(Saved))
		{
			return false;
		}
	}

	Progress = State;
	SustainedArts.Reset();
	for (int32 PathIdx = 0; PathIdx < MurimCultivation::PathCount; ++PathIdx)
	{
		LowerToConfig(static_cast<EMurimCultivationPath>(PathIdx));
	}
	return true;
}

FMurimCultivationPathState& FMurimCultivationModel::At(EMurimCultivationPath Path)
{
	return Progress.Paths[static_cast<int32>(Path)];
}

const FMurimCultivationPathState& FMurimCultivationModel::At(EMurimCultivationPath Path) const
{
	return Progress.Paths[static_cast<int32>(Path)];
}

void FMurimCultivationModel::EnterNextStage(EMurimCultivationPath Path)
{
	FMurimCultivationPathState& State = At(Path);
	const bool bFirstStage = State.StagesEntered == 0;
	++State.StagesEntered;
	State.Sessions = 0;
	if (bFirstStage)
	{
		State.Reserve = GetReserveCapacity(Path);
	}
}

void FMurimCultivationModel::EnterTrainedStage(EMurimCultivationPath Path)
{
	const FMurimCultivationRank Rank = GetRank(Path);
	if (!Rank.IsAtThreshold() && !Rank.IsSummit() && GetRemainingSessions(Path) == 0)
	{
		EnterNextStage(Path);
	}
}

void FMurimCultivationModel::PassHours(const FMurimCultivationPastime& Pastime, double Hours)
{
	// Hours from empty to full. Null restores nothing.
	using C = FMurimCultivationConfig;
	static constexpr FCultivationTunable HoursToFull[][MurimCultivation::PathCount] = {
	    {nullptr, nullptr, nullptr},                                // Combat
	    {&C::BloodEssenceLullHours, nullptr, nullptr},              // Lull
	    {&C::BloodEssenceRestHours, nullptr, nullptr},              // Rest
	    {&C::BloodEssenceRestHours, &C::EssenceHours, nullptr},     // Circulation
	    {&C::BloodEssenceRestHours, nullptr, &C::SoulEssenceHours}, // Seclusion
	    {&C::BloodEssenceRestHours, nullptr, nullptr}};             // Rehabilitation
	for (int32 PathIdx = 0; PathIdx < MurimCultivation::PathCount; ++PathIdx)
	{
		const EMurimCultivationPath Path = static_cast<EMurimCultivationPath>(PathIdx);
		const double HoursLeft = Drain(Path, Hours);
		FCultivationTunable PathHoursToFull = HoursToFull[static_cast<int32>(Pastime.Activity)][PathIdx];
		if (PathHoursToFull == &C::EssenceHours && Pastime.Surroundings == EMurimCultivationSurroundings::Favorable)
		{
			PathHoursToFull = &C::EssenceFavorableHours;
		}
		const bool bBlocked = Path == EMurimCultivationPath::Essence && IsInjured(Path);
		// Without time to recover in, a slow drain must not be rounded back up to full.
		if (PathHoursToFull == nullptr || bBlocked || HoursLeft <= 0.0 || !GetRank(Path).IsTrained())
		{
			continue;
		}
		const double Capacity = GetReserveCapacity(Path);
		double& Reserve = At(Path).Reserve;
		Reserve += Capacity * (HoursLeft / (Config.*PathHoursToFull));
		if (Reserve >= Capacity - GetHealthyCapacity(Path) * SameShare)
		{
			Reserve = Capacity;
		}
	}
}

double FMurimCultivationModel::Drain(EMurimCultivationPath Path, double Hours)
{
	const double DrainPerHour = GetDrainPerHour(Path);
	if (DrainPerHour <= 0.0)
	{
		return Hours;
	}
	// A slow drain takes long over the last crumb, so a small amount alone does not make this the end.
	const double HoursToEmpty = GetReserve(Path) / DrainPerHour;
	const double Left = GetReserve(Path) - DrainPerHour * Hours;
	const bool bLasts = Left > 0.0 && HoursToEmpty - Hours > SameMoment;
	if (bLasts || Left > GetHealthyCapacity(Path) * SameShare)
	{
		At(Path).Reserve = Left;
		return 0.0;
	}
	Empty(Path);
	// Endless time outlasts every art, even one whose end is past counting.
	const double HoursLeft = MurimCoreMath::IsFiniteDouble(Hours) ? Hours - HoursToEmpty : Hours;
	return HoursLeft > SameMoment ? HoursLeft : 0.0;
}

void FMurimCultivationModel::Empty(EMurimCultivationPath Path)
{
	At(Path).Reserve = 0.0;
	SustainedArts.RemoveAll([Path](const FSustainedArt& Art) { return Art.Path == Path; });
}

void FMurimCultivationModel::LowerToConfig(EMurimCultivationPath Path)
{
	FMurimCultivationPathState& State = At(Path);
	State.Sessions = FMath::Min(State.Sessions, Config.SessionsPerStage);
	State.InjuryHoursLeft = FMath::Min(State.InjuryHoursLeft, Config.RehabilitationHours);
	State.Reserve = FMath::Min(State.Reserve, GetReserveCapacity(Path));
	EnterTrainedStage(Path);
}
