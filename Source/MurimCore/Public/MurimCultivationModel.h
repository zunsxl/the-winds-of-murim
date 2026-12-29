#pragma once

#include "MurimCultivationMethods.h"
#include "MurimCultivationTypes.h"

/**
 * One cultivator's progress on the Body, Essence and Soul paths, and the methods that carry it
 * (docs/specs/p2-2-cultivation-paths.md and docs/specs/p2-2-cultivation-methods.md).
 *
 * The paths never touch each other. Each has its own rank, training, reserve, injury, trial, method and stagnation.
 * Only the Dao Heart belongs to the whole person. Within a realm a fully trained stage is entered at once. A new
 * realm, including the first, waits for a trial that the caller begins and then resolves. Daos, techniques, the
 * staging of trials and what the law makes of a method belong to the caller.
 */
class MURIMCORE_API FMurimCultivationModel
{
public:
	explicit FMurimCultivationModel(const FMurimCultivationConfig& InConfig = FMurimCultivationConfig{});

	/** Takes the config, or the compiled defaults if any value is out of range, and starts over untrained. */
	void Configure(const FMurimCultivationConfig& InConfig);
	/** Untrained on every path, with nothing shown, injured or under way. */
	void Reset();

	const FMurimCultivationConfig& GetConfig() const
	{
		return Config;
	}

	FMurimCultivationRank GetRank(EMurimCultivationPath Path) const;
	/** Realm 9 reached on any one path. */
	bool IsImmortal() const;

	/**
	 * Training sessions the next step still lacks if they follow one another on this ground. Zero at the summit and
	 * while its trial is under way. Without a method it counts ordinary sessions.
	 */
	int32 GetRemainingSessions(EMurimCultivationPath Path,
	                           EMurimCultivationSurroundings Ground = EMurimCultivationSurroundings::Ordinary) const;
	/** The sessions between here and a rank, in the same way. Zero for a rank already reached. */
	int32 GetSessionsTo(EMurimCultivationPath Path, FMurimCultivationRank Target,
	                    EMurimCultivationSurroundings Ground = EMurimCultivationSurroundings::Ordinary) const;
	/**
	 * Practices the path's method and returns how many sessions were used. Without a method, and during this path's
	 * trial, it takes none. It stops when the next step is trained, so it never goes past one. Where there is nothing
	 * left to train, sessions still go into re-attunement. A negative number counts as zero.
	 */
	int32 Train(EMurimCultivationPath Path, int32 Sessions,
	            EMurimCultivationSurroundings Ground = EMurimCultivationSurroundings::Ordinary);
	/** What the next session is worth, as a multiple of an ordinary one. 1 without a method. */
	double GetTrainingRate(EMurimCultivationPath Path,
	                       EMurimCultivationSurroundings Ground = EMurimCultivationSurroundings::Ordinary) const;
	/** Measures of the path's own materials that a stage asks for. Quoted only. Nothing here takes them. */
	double GetMaterialsPerStage(EMurimCultivationPath Path) const;

	/** Makes a method available. It is not practiced before BeginSwitch. */
	void LearnMethod(EMurimCultivationMethod Method);
	bool KnowsMethod(EMurimCultivationMethod Method) const;
	/** None before the first. */
	EMurimCultivationMethod GetMethod(EMurimCultivationPath Path) const;
	/** The grade this cultivator has brought the method to, or the one it starts with. */
	EMurimMethodGrade GetMethodGrade(EMurimCultivationMethod Method) const;
	/** One for each grade above Common. */
	TArray<FMurimMethodTrait> GetMethodTraits(EMurimCultivationMethod Method) const;
	/** The traits of the practiced method work only once it is fully attuned. */
	bool AreTraitsActive(EMurimCultivationPath Path) const;
	/** Sessions until the practiced method is fully attuned. */
	int32 GetReattunementLeft(EMurimCultivationPath Path) const;

	/** Keeps an experience for good. It serves every method of its path. */
	void RecordCatalyst(EMurimEvolutionCatalyst Catalyst);
	bool HasMetCatalyst(EMurimEvolutionCatalyst Catalyst) const;

	FMurimMethodPreview PreviewSwitch(EMurimCultivationMethod Method) const;
	/**
	 * Turns to another method of its path. The first is practiced at once. Any other needs method seclusion, and until
	 * that is done the old one stays. Returns false and changes nothing if the preview cannot begin.
	 */
	bool BeginSwitch(EMurimCultivationMethod Method);
	FMurimMethodPreview PreviewEvolution(EMurimEvolutionCatalyst Catalyst) const;
	/** Rehearses the catalyst into the practiced method of its path. Raises it one grade once the seclusion is done. */
	bool BeginEvolution(EMurimEvolutionCatalyst Catalyst);
	/** Gives up the change under way and the hours spent on it. Nothing else changes. False if there is none. */
	bool AbandonMethodChange(EMurimCultivationPath Path);
	/** Hours of method seclusion the change under way still needs. */
	double GetMethodChangeHoursLeft(EMurimCultivationPath Path) const;

	double GetStagnation(EMurimCultivationPath Path) const;
	EMurimStagnation GetStagnationBand(EMurimCultivationPath Path) const;
	double GetDaoHeart() const;
	EMurimDaoHeart GetDaoHeartBand() const;
	/** What witnesses make of the practiced method. Without one there is nothing to see. */
	FMurimPublicStanding GetPublicStanding(EMurimCultivationPath Path) const;

	/** Keeps the deepest insight shown on this path. A shallower one changes nothing. */
	void RecordDemonstration(EMurimCultivationPath Path, EMurimDaoDepth Depth);
	EMurimDaoDepth GetDemonstratedDepth(EMurimCultivationPath Path) const;

	/** The ground bears on the missing sessions only. */
	FMurimBreakthroughPreview
	PreviewBreakthrough(EMurimCultivationPath Path,
	                    EMurimCultivationSurroundings Ground = EMurimCultivationSurroundings::Ordinary) const;
	/**
	 * Returns the number of the trial. If it cannot begin, it returns 0 and changes nothing.
	 */
	int32 BeginBreakthrough(EMurimCultivationPath Path);
	/**
	 * Ends the trial with that number. Any other number, and a trial already ended, returns false and changes nothing.
	 * Success enters Early of the next realm. A failure keeps the rank and the training.
	 */
	bool ResolveBreakthrough(EMurimCultivationPath Path, int32 TrialNumber, EMurimTrialOutcome Outcome);
	/** The number of the trial under way on this path, or 0. */
	int32 GetActiveTrial(EMurimCultivationPath Path) const;

	bool IsInjured(EMurimCultivationPath Path) const;
	/** Hours of rehabilitation still needed. */
	double GetInjuryHoursLeft(EMurimCultivationPath Path) const;

	/** What a full reserve holds now. Zero when untrained. A fractured foundation lowers it for Body. */
	double GetReserveCapacity(EMurimCultivationPath Path) const;
	double GetReserve(EMurimCultivationPath Path) const;
	/** What spending a listed amount really takes. A better method and its burst traits save a share. */
	double GetPrice(EMurimCultivationPath Path, double Amount) const;
	/** Whether TrySpend would take this now. GetReserve alone cannot tell, as nearly equal amounts count as equal. */
	bool CanSpend(EMurimCultivationPath Path, double Amount) const;
	/**
	 * Pays the price of a listed amount from this path's own reserve, all or nothing. Refuses zero, negative and
	 * non-finite amounts. Spending the last of it ends every sustained art on the path.
	 */
	bool TrySpend(EMurimCultivationPath Path, double Amount);

	/**
	 * Begins an art that drains this path's reserve while time passes, until it is released or the reserve is empty.
	 * Returns its number, which is never used again. Several arts on one path drain it together. An empty reserve, an
	 * untrained path, a drain not above zero and one that leaves the path's total not finite return 0 and change
	 * nothing.
	 */
	int64 BeginSustainedArt(EMurimCultivationPath Path, double DrainPerHour);
	/** Returns false and changes nothing if no art with that number is held, because it has ended or never began. */
	bool ReleaseSustainedArt(int64 ArtNumber);
	bool IsSustainingArt(int64 ArtNumber) const;
	/** What every art held on this path drains together, less what the method and its sustained traits save. */
	double GetDrainPerHour(EMurimCultivationPath Path) const;

	/**
	 * Drains, recovers, heals, settles and carries on a method change. A drained reserve does not recover. When it
	 * empties part of the way through, its arts end there and the rest of the time recovers it. How a stretch of time
	 * is divided makes no difference. To that end amounts within a billionth of an uninjured full reserve count as
	 * equal, here, when spending and in fatigue. Ignores hours not above zero.
	 */
	void AdvanceTime(const FMurimCultivationPastime& Pastime);

	/** The trained body at full strength. */
	FMurimBodyAttributes GetTrainedBody() const;
	/** The trained body with the one matching fatigue penalty: 90% labored, 75% severe, 60% exhausted. */
	FMurimBodyAttributes GetEffectiveBody() const;
	/** Judged against an uninjured reserve, so an injury never lifts fatigue. */
	EMurimBodyFatigue GetFatigue() const;
	/** A multiple of an untrained soul, which is 1. Does not depend on the reserve. */
	double GetSoulStrength() const;

	FMurimCultivationState GetState() const;
	/**
	 * Takes a saved state whole, or returns false and keeps the present one if it could not have come from play.
	 * Amounts above the present config are lowered to it, so that tuning never costs anyone their progress. Sustained
	 * arts are not part of a state, so taking one ends them all.
	 */
	bool RestoreState(const FMurimCultivationState& State);

private:
	/** What a full reserve holds without an injury. */
	double GetHealthyCapacity(EMurimCultivationPath Path) const;
	FMurimCultivationPathState& At(EMurimCultivationPath Path);
	const FMurimCultivationPathState& At(EMurimCultivationPath Path) const;

	void EnterNextStage(EMurimCultivationPath Path);
	int32 GetEffortPerStage() const;
	/** There is a next step and it is not fully trained. */
	bool IsStepOpen(const FMurimCultivationPathState& State) const;
	int32 GetSessionEffort(const FMurimCultivationPathState& State, EMurimCultivationSurroundings Ground) const;
	/** One session. It works on a copy as well, which is how the sessions ahead are counted. */
	void Practice(FMurimCultivationPathState& State, EMurimCultivationSurroundings Ground) const;
	/** Sessions to the first state in which the path has this many stages, or has the last step before it trained. */
	int32 CountSessions(EMurimCultivationPath Path, int32 Stages, EMurimCultivationSurroundings Ground) const;
	/** What the ground makes of a rate, as far as the style lets it. */
	double ApplyGround(EMurimCultivationMethod Method, double GroundRate) const;
	/** The arts held on this path before anything is saved. */
	double GetListedDrain(EMurimCultivationPath Path) const;
	double GetReserveShare(EMurimCultivationPath Path, EMurimTraitNature Nature) const;
	double GetSwitchHours(int32 Realm) const;
	/** What attuning takes after a switch to this method. */
	int32 GetReattunementSessions(EMurimCultivationMethod Method) const;
	/** The most hours the change under way can have begun with. A switch may date from an earlier realm. */
	double GetChangeHours(EMurimCultivationPath Path) const;
	double GetEvolutionHours(EMurimMethodGrade From) const;
	double GetStyleIntensity(EMurimCultivationPath Path) const;
	/** Hours in which circulation fills an empty Essence reserve here. */
	double GetCirculationHours(EMurimCultivationSurroundings Ground) const;
	/** Effort of a session before the ground and the stagnation, as a multiple of an ordinary one. */
	double GetMethodRate(EMurimCultivationMethod Method, EMurimMethodGrade Grade, int32 ReattunementLeft,
	                     int32 ReattunementSpan) const;
	double GetMaterials(EMurimCultivationMethod Method) const;
	/** Clears stagnation and settles the Dao Heart. */
	void SettleResidue(EMurimCultivationActivity Activity, double Hours);
	void FinishMethodChange(EMurimCultivationPath Path);
	/** Lets time pass for everything but a cure and a method change. Neither may end on the way. */
	void PassHours(const FMurimCultivationPastime& Pastime, double Hours);
	/** Pays for the arts held on a path and returns the hours left after they end. Zero while any is still held. */
	double Drain(EMurimCultivationPath Path, double Hours);
	/** Leaves nothing in a reserve and ends every art that lived on it. */
	void Empty(EMurimCultivationPath Path);
	void LowerToConfig(EMurimCultivationPath Path);

	struct FSustainedArt
	{
		int64 Number = 0;
		EMurimCultivationPath Path = EMurimCultivationPath::Body;
		double DrainPerHour = 0.0;
	};

	FMurimCultivationConfig Config;
	FMurimCultivationState Progress;
	TArray<FSustainedArt> SustainedArts;
	int64 LastArtNumber = 0; // Outlives a reset, so that an old number never names a new art
};
