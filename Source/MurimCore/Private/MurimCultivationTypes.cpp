#include "MurimCultivationTypes.h"

FMurimCultivationRank FMurimCultivationRank::Make(int32 Realm, EMurimCultivationStage Stage)
{
	if (Realm < 1 || Realm > MurimCultivation::RealmCount)
	{
		return FMurimCultivationRank{};
	}
	return FMurimCultivationRank{(Realm - 1) * MurimCultivation::StagesPerRealm + static_cast<int32>(Stage) + 1};
}

int32 FMurimCultivationRank::GetRealm() const
{
	return (StagesEntered + MurimCultivation::StagesPerRealm - 1) / MurimCultivation::StagesPerRealm;
}

EMurimCultivationStage FMurimCultivationRank::GetStage() const
{
	return IsTrained() ? static_cast<EMurimCultivationStage>((StagesEntered - 1) % MurimCultivation::StagesPerRealm)
	                   : EMurimCultivationStage::Early;
}

bool FMurimCultivationRank::IsAtThreshold() const
{
	return StagesEntered % MurimCultivation::StagesPerRealm == 0 && !IsSummit();
}

bool FMurimBreakthroughPreview::CanBegin() const
{
	return bAtThreshold && MissingTraining.IsZero() && DemonstratedDepth >= RequiredDepth && !bInjured &&
	       !bTrialActive && !bTrialsSpent;
}

EMurimDaoDepth MurimCultivation::GetRequiredDepth(int32 DestinationRealm)
{
	switch (DestinationRealm)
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

const TCHAR* MurimCultivation::GetPathName(EMurimCultivationPath Path)
{
	static constexpr const TCHAR* PathNames[PathCount] = {TEXT("Body"), TEXT("Essence"), TEXT("Soul")};
	return PathNames[static_cast<int32>(Path)];
}

const TCHAR* MurimCultivation::GetStageName(EMurimCultivationStage Stage)
{
	static constexpr const TCHAR* StageNames[StagesPerRealm] = {TEXT("Early"), TEXT("Mid"), TEXT("Late"), TEXT("Peak")};
	return StageNames[static_cast<int32>(Stage)];
}

const TCHAR* MurimCultivation::GetRealmName(EMurimCultivationPath Path, int32 Realm)
{
	static constexpr const TCHAR* RealmNames[PathCount][RealmCount] = {
	    {TEXT("Body Tempering"), TEXT("Tendon Transformation"), TEXT("Bone Forging"), TEXT("Marrow Cleansing"),
	     TEXT("Blood Refinement"), TEXT("Golden Body"), TEXT("Divine Physique"), TEXT("Indestructible Body"),
	     TEXT("Immortal Body")},
	    {TEXT("Essence Gathering"), TEXT("Foundation Establishment"), TEXT("Core Formation"), TEXT("Nascent Spirit"),
	     TEXT("Spirit Transformation"), TEXT("Void Refinement"), TEXT("Dao Integration"), TEXT("Heavenly Ascension"),
	     TEXT("True Immortal")},
	    {TEXT("Consciousness Awakening"), TEXT("Spiritual Perception"), TEXT("Sea of Consciousness"),
	     TEXT("Soul Palace"), TEXT("Soul Domain"), TEXT("Spiritual World"), TEXT("Divine Consciousness"),
	     TEXT("Boundless Consciousness"), TEXT("Immortal Consciousness")}};
	if (Realm == 0)
	{
		return TEXT("Untrained");
	}
	return Realm > 0 && Realm <= RealmCount ? RealmNames[static_cast<int32>(Path)][Realm - 1] : TEXT("");
}
