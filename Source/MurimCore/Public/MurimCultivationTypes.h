#pragma once

#include "MurimCoreTypes.h"

/**
 * Shared contracts for the three cultivation paths and their methods (docs/cultivation-baseline.md, DEC-177 to 180).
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
	Combat = 0,          // restores nothing
	Lull = 1,            // Blood Essence, slowly
	Rest = 2,            // Blood Essence
	Circulation = 3,     // Blood Essence and Essence
	Seclusion = 4,       // Blood Essence and Soul Essence
	Rehabilitation = 5,  // Blood Essence, and heals one injured path
	MethodSeclusion = 6, // Blood Essence, and carries on the method change of one path
	Reflection = 7       // Blood Essence, and settles the Dao Heart
};

/** Where the cultivator is. It bears on training and on the circulation of Essence, as far as the method lets it. */
enum class EMurimCultivationSurroundings : uint8
{
	Ordinary = 0,
	Favorable = 1,
	Thin = 2 // barren, drained or suppressed ground
};

enum class EMurimMethodGrade : uint8
{
	Common = 0,
	Sect = 1,
	Grand = 2,
	Supreme = 3
};

enum class EMurimMethodStyle : uint8
{
	Orthodox = 0,
	SelfReliant = 1,
	Unorthodox = 2
};

/** The methods of the catalog (MurimCultivationMethods.h). Saves hold these numbers, so none may ever change. */
enum class EMurimCultivationMethod : uint8
{
	None = 0,
	RiverPoleLoadBreath = 1, // Body
	BellowsIronInnerFurnace = 2,
	SaltScourBonePressure = 3,
	LanternSteadyingCurrent = 4, // Essence
	SealedHearthCirculation = 5,
	UndertowSiphonVerse = 6,
	BellThroughMarketListening = 7, // Soul
	StoneAnchorMind = 8,
	SunkenChasmEchoWatch = 9
};

/** Experiences that let a method evolve, two for every step of every path. Saves hold these numbers too. */
enum class EMurimEvolutionCatalyst : uint8
{
	None = 0,
	RedleafWaterfallStair = 1, // Body
	SaltwindGalePier = 2,
	RimePeakFreezeThaw = 3,
	SunkenCourtChasmFooting = 4,
	WidowsSpanLoadPoints = 5,
	ThreadPassRockfall = 6,
	ShuangjinTidalCurrents = 7, // Essence
	PeachValeThermalSpring = 8,
	MirrorPoolsReflections = 9,
	CloudstepWindShear = 10,
	HeavensLockConfluence = 11,
	RimePeakUpperStorms = 12,
	LanternWardDuskMarket = 13, // Soul
	FoxgloveWoodMist = 14,
	SnowmeltAbbeyEchoes = 15,
	SunkenCourtQuietVaults = 16,
	CitywidePerception = 17,
	TribulationCalm = 18
};

/** What unorthodox practice leaves in a path, on a scale of 0 to 100. */
enum class EMurimStagnation : uint8
{
	Clear = 0,    // through 25
	Clouded = 1,  // through 55
	Stagnant = 2, // through 80
	Blocked = 3   // above 80
};

/** How settled the cultivator is, on a scale of 100 down to 0. One for all three paths. */
enum class EMurimDaoHeart : uint8
{
	Clear = 0,     // from 70
	Unsettled = 1, // from 35
	Strained = 2   // below 35
};

/** What the Yamen and the orthodox sects make of a style once someone has seen it. */
enum class EMurimPublicRegard : uint8
{
	Respected = 0,
	Tolerated = 1,
	Condemned = 2
};

/** The worst a method can do to a settled resident. There is no lethal value, and there must never be one. */
enum class EMurimResidentHarm : uint8
{
	None = 0,
	Incapacitated = 1 // recovers
};

namespace MurimCultivation
{
inline constexpr int32 PathCount = 3;
inline constexpr int32 RealmCount = 9;
inline constexpr int32 StagesPerRealm = 4;
inline constexpr int32 StageCount = RealmCount * StagesPerRealm;
inline constexpr int32 MaxTrials = 1000000; // no saved count may pass this
inline constexpr int32 MethodCount = 9;
inline constexpr int32 CatalystCount = 18;
inline constexpr int32 EvolutionCount = 3;      // Common to Sect, Sect to Grand, Grand to Supreme
inline constexpr int32 EffortPerSession = 1000; // of an ordinary session. Better ones do more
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

/**
 * A stretch of time spent one way. TreatedPath only matters in rehabilitation and method seclusion, Surroundings only
 * in circulation.
 */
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

	// None of these bars the trial. Whoever stages it reads them.
	double TribulationIntensity = 1.0; // of the storm, by the style of the method. 1 without a tribulation
	EMurimStagnation Stagnation = EMurimStagnation::Clear;
	EMurimDaoHeart DaoHeart = EMurimDaoHeart::Clear;

	bool CanBegin() const;
};

/** Everything a player should know before beginning to switch or evolve a method. */
struct MURIMCORE_API FMurimMethodPreview
{
	EMurimCultivationMethod Method = EMurimCultivationMethod::None; // practiced afterwards
	EMurimMethodGrade Grade = EMurimMethodGrade::Common;            // and its grade then
	double SeclusionHours = 0.0;                                    // of method seclusion. A first method takes none
	int32 ReattunementSessions = 0;
	double FirstTrainingRate = 1.0; // sessions' worth of effort in the first session afterwards
	double FullTrainingRate = 1.0;  // and once attuned. Both on ordinary ground and clear of stagnation
	double MaterialsPerStage = 0.0;
	int32 RequiredRealm = 0; // on this path. Zero for a switch

	// What stands in the way
	bool bUnknown = false; // the method was never learned, or the catalyst never met
	bool bNoMethod = false;
	bool bAlreadyPracticed = false;
	bool bWrongGrade = false; // the catalyst belongs to another step
	bool bRealmTooLow = false;
	bool bChangeUnderWay = false;
	bool bTrialActive = false;

	bool CanBegin() const;
};

/** How witnesses take to a method. The law and the sects decide what follows. */
struct MURIMCORE_API FMurimPublicStanding
{
	EMurimPublicRegard Regard = EMurimPublicRegard::Tolerated;
	double YamenHeat = 0.0; // each time it is witnessed
	double SectHostility = 0.0;
	EMurimResidentHarm WorstResidentHarm = EMurimResidentHarm::None;
};

/** Tunables of the methods. They stand in Content/Data/Cultivation.json beside the others. */
struct MURIMCORE_API FMurimCultivationMethodConfig
{
	// Effort of a session as a multiple of an ordinary one. Common is 1.
	double SectTrainingRate = 1.15;
	double GrandTrainingRate = 1.30;
	double SupremeTrainingRate = 1.50;
	// Share of every price and drain that a better method saves. Common saves nothing.
	double SectReserveSaving = 0.03;
	double GrandReserveSaving = 0.06;
	double SupremeReserveSaving = 0.10;
	double TraitReserveSaving = 0.05; // for each trait, on what it is good at

	double MaterialsPerStage = 6.0;
	double SelfReliantMaterialRate = 1.25;
	double SelfReliantGroundShare = 0.25; // of what the ground gives or takes
	double SelfReliantTribulationIntensity = 1.20;
	double UnorthodoxTribulationIntensity = 1.25;
	double UnorthodoxTrainingRate = 1.25;
	double UnorthodoxStagnationPerSession = 3.0;
	double UnorthodoxHeartStrainPerSession = 0.5;
	double UnorthodoxYamenHeat = 10.0;
	double UnorthodoxSectHostility = 10.0;

	double FavorableTrainingRate = 1.10;
	double ThinTrainingRate = 0.80;
	double CloudedTrainingRate = 0.85;
	double StagnantTrainingRate = 0.70;
	double StagnationClearedPerDay = 10.0;
	double DaoHeartSettledPerDay = 5.0; // in reflection

	// The realm at which a method can reach the grade, and the seclusion that takes
	int32 SectEvolutionRealm = 2;
	int32 GrandEvolutionRealm = 4;
	int32 SupremeEvolutionRealm = 7;
	double SectEvolutionHours = 24.0;
	double GrandEvolutionHours = 36.0;
	double SupremeEvolutionHours = 48.0;

	double LowRealmSwitchHours = 24.0;    // through realm 3
	double MiddleRealmSwitchHours = 48.0; // through realm 6
	double HighRealmSwitchHours = 72.0;
	int32 ReattunementSessions = 4;
	int32 FamiliarReattunementSessions = 1; // for a method that was fully attuned before
	double ReattunementStart = 0.70;        // of the grade's training rate, rising evenly to all of it
	double ReattunementFloor = 0.85;        // of an ordinary session. The start never falls below it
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
	double EssenceThinHours = 16.0;     // And on thin ground
	double SoulEssenceHours = 96.0;     // A quarter of the reserve for each full day

	double RehabilitationHours = 48.0;
	double InjuredBloodEssenceShare = 0.5; // Of the capacity that a fractured foundation leaves

	FMurimCultivationMethodConfig Methods;
};

/** One path as it is saved. */
struct MURIMCORE_API FMurimCultivationPathState
{
	int32 StagesEntered = 0;
	int32 Effort = 0; // Towards the next step, EffortPerSession for an ordinary session
	EMurimDaoDepth DemonstratedDepth = EMurimDaoDepth::None;
	double Reserve = 0.0;
	double InjuryHoursLeft = 0.0;
	int32 TrialsBegun = 0;
	bool bTrialActive = false;

	EMurimCultivationMethod Method = EMurimCultivationMethod::None;
	int32 ReattunementLeft = 0; // Sessions. Both are zero once attuned
	int32 ReattunementSpan = 0;
	// At most one change is under way. The hours are what it still lacks.
	EMurimCultivationMethod NextMethod = EMurimCultivationMethod::None;
	EMurimEvolutionCatalyst NextCatalyst = EMurimEvolutionCatalyst::None;
	double ChangeHoursLeft = 0.0;
	double Stagnation = 0.0;

	bool operator==(const FMurimCultivationPathState& Other) const = default;
};

/** What the cultivator has made of one method. Its grade follows from the catalog and from what it has absorbed. */
struct MURIMCORE_API FMurimKnownMethod
{
	bool bKnown = false;
	bool bAttunedBefore = false;
	EMurimEvolutionCatalyst Absorbed[MurimCultivation::EvolutionCount] = {}; // By the grade it evolved from

	bool operator==(const FMurimKnownMethod& Other) const = default;
};

/** Everything needed to carry on. */
struct MURIMCORE_API FMurimCultivationState
{
	int32 SchemaVersion = 2;
	FMurimCultivationPathState Paths[MurimCultivation::PathCount]; // By EMurimCultivationPath
	FMurimKnownMethod Methods[MurimCultivation::MethodCount];      // By EMurimCultivationMethod, less one
	bool bCatalystsMet[MurimCultivation::CatalystCount] = {};      // By EMurimEvolutionCatalyst, less one
	double DaoHeart = 100.0;

	bool operator==(const FMurimCultivationState& Other) const = default;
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
