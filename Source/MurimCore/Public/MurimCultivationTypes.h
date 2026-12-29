#pragma once

#include "MurimCoreTypes.h"

/**
 * Shared contracts for the three cultivation paths (docs/cultivation-baseline.md, DEC-177).
 * Times are in-world hours, 24 to a day. The numbers in the config are trials.
 */

enum class EMurimCultivationPath : uint8
{
	Body = 0,
	Essence = 1,
	Soul = 2
};

enum class EMurimCultivationStage : uint8
{
	Early = 0,
	Mid = 1,
	Late = 2,
	Peak = 3
};

/** How deep an insight has been shown on one path. The Dao system itself is not part of this contract. */
enum class EMurimDaoDepth : uint8
{
	None = 0,
	Glimpse = 1,
	Understanding = 2,
	Embodiment = 3,
	Domain = 4,
	Unity = 5
};

/** What is left of the Blood Essence, from most to least. */
enum class EMurimBodyFatigue : uint8
{
	Fresh = 0,    // above 50%, or no Body training at all
	Visible = 1,  // above 25% through 50%
	Labored = 2,  // above 10% through 25%
	Severe = 3,   // above 0% through 10%
	Exhausted = 4 // empty
};

enum class EMurimTrialOutcome : uint8
{
	Success = 0,
	Failure = 1,
	Overstrain = 2 // a failure that also injures the path
};

/** What the cultivator does while time passes. Each reserve answers to its own kind of rest. */
enum class EMurimCultivationActivity : uint8
{
	Combat = 0,        // restores nothing
	Lull = 1,          // Blood Essence, slowly
	Rest = 2,          // Blood Essence
	Circulation = 3,   // Blood Essence and Essence
	Seclusion = 4,     // Blood Essence and Soul Essence
	Rehabilitation = 5 // Blood Essence, and heals one injured path
};

/** Where the cultivator is. Good surroundings speed up the circulation of Essence and nothing else. */
enum class EMurimCultivationSurroundings : uint8
{
	Ordinary = 0,
	Favorable = 1
};

namespace MurimCultivation
{
inline constexpr int32 PathCount = 3;
inline constexpr int32 RealmCount = 9;
inline constexpr int32 StagesPerRealm = 4;
inline constexpr int32 StageCount = RealmCount * StagesPerRealm;
inline constexpr int32 MaxTrials = 1000000; // no saved count may pass this
} // namespace MurimCultivation

/** Untrained, or one of 36 stages. Untrained sits outside the ladder. */
struct MURIMCORE_API FMurimCultivationRank
{
	int32 StagesEntered = 0; // 0 untrained, 1 is Early in realm 1, 36 is Peak in realm 9

	/** Realm 1 to 9. A realm outside that gives untrained. */
	static FMurimCultivationRank Make(int32 Realm, EMurimCultivationStage Stage);

	bool IsTrained() const
	{
		return StagesEntered > 0;
	}
	bool IsSummit() const
	{
		return StagesEntered == MurimCultivation::StageCount;
	}
	/** 1 to 9, or 0 when untrained. */
	int32 GetRealm() const;
	/** Early when untrained. */
	EMurimCultivationStage GetStage() const;
	/** The next step enters a new realm, so it takes a trial: untrained, or at Peak below realm 9. */
	bool IsAtThreshold() const;

	bool operator==(const FMurimCultivationRank& Other) const = default;
};

/** Multiples of an untrained body, which is 1. */
struct MURIMCORE_API FMurimBodyAttributes
{
	double Strength = 1.0;
	double Speed = 1.0;
	double Durability = 1.0;
};

/** A stretch of time spent one way. TreatedPath only matters in rehabilitation, Surroundings in circulation. */
struct MURIMCORE_API FMurimCultivationPastime
{
	EMurimCultivationActivity Activity = EMurimCultivationActivity::Lull;
	EMurimCultivationPath TreatedPath = EMurimCultivationPath::Body;
	EMurimCultivationSurroundings Surroundings = EMurimCultivationSurroundings::Ordinary;
	double Hours = 0.0;
};

/** Everything a player should know before committing to the next realm. */
struct MURIMCORE_API FMurimBreakthroughPreview
{
	FMurimCultivationRank Destination;                   // Early of the next realm. In realm 9 the present rank
	bool bAtThreshold = false;                           // false below Peak and in realm 9
	bool bHeavenlyTribulation = false;                   // entering 4, 7 and 9
	EMurimDaoDepth RequiredDepth = EMurimDaoDepth::None; // to be shown on this path
	EMurimDaoDepth DemonstratedDepth = EMurimDaoDepth::None;
	int32 MissingSessions = 0; // of training, from here to the trial
	bool bInjured = false;
	bool bTrialActive = false;
	bool bTrialsSpent = false; // MaxTrials have been begun on this path

	bool CanBegin() const;
};

/** Tunables matching Content/Data/Cultivation.json. */
struct MURIMCORE_API FMurimCultivationConfig
{
	int32 SchemaVersion = 1;

	int32 SessionsPerStage = 10; // The same for every stage of every path

	// A full reserve at Early 1, and its growth over one whole realm. Growth is even by ratio over the four stages.
	double BloodEssenceCapacity = 100.0;
	double BloodEssenceGrowthPerRealm = 1.0;
	double EssenceCapacity = 100.0;
	double EssenceGrowthPerRealm = 2.0;
	double SoulEssenceCapacity = 100.0;
	double SoulEssenceGrowthPerRealm = 1.0;

	// Attributes start from an untrained 1, so Early 1 is already a quarter of a realm's growth above it.
	double StrengthGrowthPerRealm = 1.35;
	double SpeedGrowthPerRealm = 1.04;
	double DurabilityGrowthPerRealm = 1.35;
	double SoulStrengthGrowthPerRealm = 1.35;

	// Hours from empty to full
	double BloodEssenceLullHours = 1.0;
	double BloodEssenceRestHours = 0.25;
	double EssenceHours = 8.0;
	double EssenceFavorableHours = 4.0; // The same circulation in favorable surroundings
	double SoulEssenceHours = 96.0;     // A quarter of the reserve for each full day

	double RehabilitationHours = 48.0;
	double InjuredBloodEssenceShare = 0.5; // Of the capacity that a fractured foundation leaves
};

/** One path as it is saved. */
struct MURIMCORE_API FMurimCultivationPathState
{
	int32 StagesEntered = 0;
	int32 Sessions = 0; // Done towards the next step
	EMurimDaoDepth DemonstratedDepth = EMurimDaoDepth::None;
	double Reserve = 0.0;
	double InjuryHoursLeft = 0.0;
	int32 TrialsBegun = 0;
	bool bTrialActive = false;

	bool operator==(const FMurimCultivationPathState& Other) const = default;
};

/** Everything needed to carry on. Indexed by EMurimCultivationPath. */
struct MURIMCORE_API FMurimCultivationState
{
	int32 SchemaVersion = 1;
	FMurimCultivationPathState Paths[MurimCultivation::PathCount];
};

namespace MurimCultivation
{
/** The least depth that must have been shown on a path to enter this realm. None for a realm without that gate. */
MURIMCORE_API EMurimDaoDepth GetRequiredDepth(int32 DestinationRealm);

MURIMCORE_API const TCHAR* GetPathName(EMurimCultivationPath Path);
MURIMCORE_API const TCHAR* GetStageName(EMurimCultivationStage Stage);
/** The owner's name for a realm. "Untrained" for 0 and empty for anything else outside 1 to 9. */
MURIMCORE_API const TCHAR* GetRealmName(EMurimCultivationPath Path, int32 Realm);
} // namespace MurimCultivation
