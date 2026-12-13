#pragma once

#include "MurimClockModel.h"
#include "MurimCoreTypes.h"
#include "MurimRng.h"

/**
 * Snapshot of all normalized weather, seasonal, wind, solar, and urban lighting parameters
 * matching MPC_MurimWorldState (26 scalars + 5 vectors in v0.2.0-technical-spec.md).
 */
struct MURIMCORE_API FMurimWorldEnvironmentSnapshot
{
	double TimeOfDay01 = 14400.0 / 43200.0;
	int32 SeasonIndex = 0;
	double SeasonProgress = 0.0;
	double RainIntensity = 0.0;
	double SnowIntensity = 0.0;
	double CloudCoverage = 0.15;
	double Wetness = 0.0;
	double SnowCover = 0.0;
	double FrostLevel = 0.0;
	double MistDensity = 0.05;
	double WindStrength = 0.25;
	double WindTime = 0.0;
	FMurimVec2 WindDirection{0.8660254, 0.5};
	double DeciduousBareness = 0.0;
	double SpringBlossomWeight = 1.0;
	FMurimLinearColor SeasonalFoliageTint{0.95f, 1.01f, 0.86f, 1.0f};
	double AutumnLeafFallActive = 0.0;
	FMurimVec3 SunDirection{0.0, 0.5, 0.866};
	FMurimVec3 MoonDirection{0.0, -0.5, -0.866};
	double PuddleFill = 0.0;
	double MorningMistWeight = 0.0;
	double SunbeamIntensity = 0.55;
	double WarmFloraActivity = 1.0;
	double WarmFloraYellowing = 0.0;
	double BlossomPetalWeight = 1.0;
	double SunlitMoteWeight = 1.0;
	double FireflyWeight = 0.0;
	double WindGustStrength = 0.279;
	double UrbanLightWeight = 0.0;
	bool bSimulationPaused = false;
};

/**
 * Deterministic seeded Markov weather state machine & seasonal surface curves.
 * Pure C++20 Core model: zero UObject/Engine/transcendental dependencies.
 */
class MURIMCORE_API FMurimWeatherSeasonModel
{
public:
	explicit FMurimWeatherSeasonModel(const FMurimWeatherConfig& InConfig = FMurimWeatherConfig{},
	                                  uint64 InWorldSeed = 20260101ULL,
	                                  double InitialTimeOfDay01 = 14400.0 / 43200.0);

	void Configure(const FMurimWeatherConfig& InConfig, uint64 InWorldSeed,
	               double InitialTimeOfDay01 = 14400.0 / 43200.0);
	void ResetToSessionStart(uint64 InWorldSeed, double InitialTimeOfDay01 = 14400.0 / 43200.0);
	void ConfigureForTitleScreen(const FMurimClockModel& TitleClock);

	/** Advances weather & surface curves for TicksAdvanced fixed ticks; no-op when paused or 0 ticks. */
	void Update(const FMurimClockModel& Clock, uint64 TicksAdvanced);

	/**
	 * Coupled coarse-quantum forward-only Pass Time advance (100-tick quanta + remainder)
	 * so season-boundary precipitation guards fire accurately in < 0.3 ms.
	 */
	void AdvanceForPassTime(FMurimClockModel& InOutClock, uint64 DeltaTicks);

	/** Initiates a WeatherBlendTicks linear blend to TargetState (used by tests & dev overrides). */
	void ForceWeatherTransition(EMurimWeatherState TargetState);
	void ForceWeatherImmediate(EMurimWeatherState NewState);

	/** Re-synchronizes seasonal curves and surface cover immediately after an external clock jump, even if paused. */
	void SyncAfterClockOverride(const FMurimClockModel& Clock);

	static double ComputeUrbanLightWeight(double TimeOfDay01);

	const FMurimWeatherConfig& GetConfig() const
	{
		return Config;
	}
	EMurimWeatherState GetCurrentWeather() const
	{
		return CurrentWeather;
	}
	EMurimWeatherState GetTargetWeather() const
	{
		return TargetWeather;
	}
	EMurimWeatherState GetDisplayWeather() const
	{
		return bBlending ? TargetWeather : CurrentWeather;
	}
	bool IsBlending() const
	{
		return bBlending;
	}
	int32 GetBlendTickCounter() const
	{
		return BlendTickCounter;
	}
	int32 GetHoldTicksRemaining() const
	{
		return HoldTicksRemaining;
	}

	const FMurimWorldEnvironmentSnapshot& GetSnapshot() const
	{
		return Snapshot;
	}

private:
	void StepQuantum(const FMurimClockModel& Clock, uint64 SimTickIndex, uint64 QuantumTicks);
	void ApplyCrossSeasonGuard(EMurimSeason Season);
	void StepWeatherStateMachine(EMurimSeason Season, uint64 QuantumTicks);
	EMurimWeatherState SampleMarkovNext(EMurimSeason Season, EMurimWeatherState FromState);
	void StartBlendTo(EMurimWeatherState NextState);
	void UpdateSurfaceRates(EMurimSeason Season, double SeasonElapsedDays, double BaseTickSec, uint64 QuantumTicks);
	void UpdateWetnessAndSnow(EMurimSeason Season, double SeasonElapsedDays, EMurimWeatherState ActiveState,
	                          double StepScale);
	void UpdatePuddleFill(EMurimSeason Season, EMurimWeatherState ActiveState, double StepScale);
	void UpdateMistAndWind(double MistTarget, double WindTarget, double BaseTickSec, double StepScale);
	void StepAtmosphericAndAmbientSlews(const FMurimClockModel& Clock, double SpringBlossom, double StepScale);
	void SnapAtmosphericAndAmbientCurves(const FMurimClockModel& Clock);
	void ResolveAtmosphericTargets(EMurimWeatherState State, double& OutCloud, double& OutMist, double& OutWind) const;
	void UpdateSeasonalCurves(const FMurimClockModel& Clock);
	void UpdateSolarLunarDirections(double TimeOfDay01, double SeasonProgress);

	FMurimWeatherConfig Config;
	FMurimRng Rng;
	EMurimWeatherState CurrentWeather = EMurimWeatherState::Clear;
	EMurimWeatherState TargetWeather = EMurimWeatherState::Clear;
	bool bBlending = false;
	int32 BlendTickCounter = 0;
	int32 HoldTicksRemaining = 7200;
	double StartWeights[4] = {1.0, 0.0, 0.0, 0.0};
	double TargetWeights[4] = {1.0, 0.0, 0.0, 0.0};
	double LiveWeights[4] = {1.0, 0.0, 0.0, 0.0};
	FMurimWorldEnvironmentSnapshot Snapshot;
};
