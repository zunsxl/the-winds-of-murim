#pragma once

#include "MurimCoreTypes.h"

/**
 * Deterministic fixed-tick real-time simulation clock & calendar model
 * (20 Hz base ticks, 43,200 ticks/day = 36.0 real minutes/day, forward-only Pass Time).
 * Pure C++20 Core model: zero UObject/Engine/wall-clock dependencies.
 */
class MURIMCORE_API FMurimClockModel
{
public:
	explicit FMurimClockModel(const FMurimClockConfig& InConfig = FMurimClockConfig{});

	void Configure(const FMurimClockConfig& InConfig);
	void ResetToSessionStart();
	void ConfigureForTitleScreen();

	/** Advances simulation by DeltaSeconds (clamped to MaxDeltaSeconds). Returns ticks stepped. */
	uint64 Step(double DeltaSeconds);

	/** Computes strictly positive forward-only Pass Time ticks (>= 1). */
	uint64 ComputePassTimeDeltaTicks(EMurimPassTimePreset Preset, int32 CustomHours = 1) const;

	/** Advances the clock deterministically by DeltaTicks and resets sub-tick accumulator. */
	void AdvanceByTicks(uint64 DeltaTicks);

	void SetPaused(bool bInPaused);
	void TogglePause();

	const FMurimClockConfig& GetConfig() const { return Config; }
	int32 GetYear() const { return Year; }
	EMurimSeason GetSeason() const { return Season; }
	int32 GetDayOfSeason() const { return DayOfSeason; }
	int32 GetTickInDay() const { return TickInDay; }
	uint64 GetTotalTicks() const { return TotalTicks; }
	double GetSubTickAlpha() const { return SubTickAlpha; }
	bool IsPaused() const { return bPaused; }

	double GetNormalizedTimeOfDay() const;
	double GetSeasonElapsedDays() const;
	double GetSeasonProgress() const;
	EMurimDayPhase GetDayPhase() const;

private:
	void AdvanceOneTick();

	FMurimClockConfig Config;
	int32 Year = 1;
	EMurimSeason Season = EMurimSeason::Spring;
	int32 DayOfSeason = 1;
	int32 TickInDay = 14400;
	uint64 TotalTicks = 0;
	double TickAccumulator = 0.0;
	double SubTickAlpha = 0.0;
	bool bPaused = false;
};
