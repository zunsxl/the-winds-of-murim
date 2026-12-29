#pragma once

#include "MurimCultivationTypes.h"

/**
 * One cultivator's progress on the Body, Essence and Soul paths (docs/specs/p2-2-cultivation-paths.md).
 *
 * The paths never touch each other. Each has its own rank, training, reserve, injury and trial. Within a
 * realm a fully trained stage is entered at once. A new realm, including the first, waits for a trial that the caller
 * begins and then resolves. Daos, techniques and the staging of trials belong to the caller.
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

	/** Training sessions the next step still lacks. Zero at the summit and while its trial is under way. */
	int32 GetRemainingSessions(EMurimCultivationPath Path) const;
	/** The sessions between here and a rank. Zero for a rank already reached. */
	int32 GetSessionsTo(EMurimCultivationPath Path, FMurimCultivationRank Target) const;
	/**
	 * Puts sessions into the next step and returns how many were used. Never goes past one step, and takes nothing at
	 * the summit or during this path's trial. A negative number counts as zero.
	 */
	int32 Train(EMurimCultivationPath Path, int32 Sessions);

	/** Keeps the deepest insight shown on this path. A shallower one changes nothing. */
	void RecordDemonstration(EMurimCultivationPath Path, EMurimDaoDepth Depth);
	EMurimDaoDepth GetDemonstratedDepth(EMurimCultivationPath Path) const;

	FMurimBreakthroughPreview PreviewBreakthrough(EMurimCultivationPath Path) const;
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
	/** Spends from this path's own reserve, all or nothing. Refuses zero, negative and non-finite amounts. */
	bool TrySpend(EMurimCultivationPath Path, double Amount);

	/**
	 * Recovers and heals. How a stretch of time is divided makes no difference. To that end amounts within a billionth
	 * of an uninjured full reserve count as equal, here, when spending and in fatigue. Ignores hours not above zero.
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
	 * Amounts above the present config are lowered to it, so that tuning never costs anyone their progress.
	 */
	bool RestoreState(const FMurimCultivationState& State);

private:
	/** What a full reserve holds without an injury. */
	double GetHealthyCapacity(EMurimCultivationPath Path) const;
	FMurimCultivationPathState& At(EMurimCultivationPath Path);
	const FMurimCultivationPathState& At(EMurimCultivationPath Path) const;

	void EnterNextStage(EMurimCultivationPath Path);
	/** Enters the next stage if it is fully trained and needs no trial. */
	void EnterTrainedStage(EMurimCultivationPath Path);
	void Recover(EMurimCultivationActivity Activity, double Hours);
	void LowerToConfig(EMurimCultivationPath Path);

	FMurimCultivationConfig Config;
	FMurimCultivationState Progress;
};
