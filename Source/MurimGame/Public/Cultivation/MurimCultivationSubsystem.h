#pragma once

#include "CoreMinimal.h"
#include "MurimCultivationModel.h"
#include "Subsystems/WorldSubsystem.h"
#include "MurimCultivationSubsystem.generated.h"

class UMurimTimeWeatherSubsystem;

DECLARE_MULTICAST_DELEGATE_TwoParams(FMurimOnPracticeWitnessed, EMurimCultivationPath, const FMurimPublicStanding&);

/**
 * Owns the player's three cultivation paths and lets the world clock run for them
 * (docs/specs/p2-2-cultivation-paths.md). World time that passes, in play or through Pass Time, recovers and heals
 * according to the present activity. A new session starts untrained. Nothing is saved or loaded unless a caller asks
 * for it.
 */
UCLASS()
class MURIMGAME_API UMurimCultivationSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	/** Untrained on every path without any method, in a lull and in ordinary surroundings. */
	void StartNewSession();

	/** Counts the time up to now before the model is read or changed. */
	FMurimCultivationModel& GetModel();

	/** Practices the path's method where the player stands. Returns the sessions used. */
	int32 Train(EMurimCultivationPath Path, int32 Sessions);

	/**
	 * For whoever knows that someone saw the player practice this path. Returns what the witness makes of it, and
	 * announces it if the method is condemned.
	 */
	FMurimPublicStanding ReportWitnessedPractice(EMurimCultivationPath Path);
	/** The law and the sects can listen here. */
	FMurimOnPracticeWitnessed& OnPracticeWitnessed()
	{
		return PracticeWitnessed;
	}

	/** Time up to now counts as the old activity. The path only matters in rehabilitation and method seclusion. */
	void SetActivity(EMurimCultivationActivity Activity,
	                 EMurimCultivationPath TreatedPath = EMurimCultivationPath::Body);
	EMurimCultivationActivity GetActivity() const
	{
		return Pastime.Activity;
	}

	/** Time up to now counts under the old surroundings. The world reports them as the cultivator comes and goes. */
	void SetSurroundings(EMurimCultivationSurroundings Surroundings);
	EMurimCultivationSurroundings GetSurroundings() const
	{
		return Pastime.Surroundings;
	}

	/**
	 * Begins a sustained art whose drain is given per second of play, the unit of a fight. Returns its number, or 0 if
	 * it cannot begin. The model answers for it from then on.
	 */
	int64 BeginSustainedArtPerSecond(EMurimCultivationPath Path, double DrainPerSecond);

	bool SaveToSlot(const FString& SlotName);
	/**
	 * Takes a save whole and continues in a lull, with no art held and the surroundings as they are. A missing, damaged
	 * or impossible save returns false and changes nothing. The time between saving and loading does not count.
	 */
	bool LoadFromSlot(const FString& SlotName);

private:
	/** Passes on the ticks since the last call. A clock that was set back starts a new count without any. */
	void CatchUpWithClock();

	FMurimCultivationModel Model;
	FMurimCultivationPastime Pastime;
	uint64 CountedTicks = 0;
	FMurimOnPracticeWitnessed PracticeWitnessed;
	TWeakObjectPtr<UMurimTimeWeatherSubsystem> Clock;
	FDelegateHandle ClockHandle;
};
