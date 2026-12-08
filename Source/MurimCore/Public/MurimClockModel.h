#pragma once

#include "MurimCoreTypes.h"

/**
 * Deterministic fixed-tick simulation clock & calendar model (20 Hz base ticks, 2400 ticks/day).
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

	void SetPaused(bool bInPaused);
	void TogglePause();
	void SetSpeed(EMurimClockSpeed NewSpeed);

	const FMurimClockConfig& GetConfig() const { return Config; }
	int32 GetYear() const { return Year; }
	EMurimSeason GetSeason() const { return Season; }
	int32 GetDayOfSeason() const { return DayOfSeason; }
	int32 GetTickInDay() const { return TickInDay; }
	uint64 GetTotalTicks() const { return TotalTicks; }
	double GetSubTickAlpha() const { return SubTickAlpha; }

	bool IsPaused() const { return bPaused; }
	EMurimClockSpeed GetActiveSpeed() const { return bPaused ? EMurimClockSpeed::Paused : LastActiveSpeed; }
	EMurimClockSpeed GetLastActiveSpeed() const { return LastActiveSpeed; }
	int32 GetSpeedMultiplier() const;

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
	int32 TickInDay = 750;
	uint64 TotalTicks = 0;
	double TickAccumulator = 0.0;
	double SubTickAlpha = 0.0;
	bool bPaused = false;
	EMurimClockSpeed LastActiveSpeed = EMurimClockSpeed::Normal;
};
