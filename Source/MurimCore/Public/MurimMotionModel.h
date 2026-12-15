#pragma once

#include "CoreTypes.h"
#include "MurimCoreTypes.h"

struct MURIMCORE_API FMurimMotionConfig
{
	int32 SchemaVersion = 1;
	double CycleSec = 120.0;
	double WavePeriodsSec[2] = {4.0, 2.5};
	double WaveWeights[2] = {0.7, 0.3};
	double SpeedCmSec[6] = {65.0, 28.0, 45.0, 18.0, 35.0, 12.0};
	double AmplitudeCm[6] = {12.0, 4.0, 3.0, 1.5, 3.0, 2.0};
	double GustLagSec[3] = {0.0, 0.15, 0.30};
	double RopeSagCm = 18.0;
	double RunoffDecaySec = 30.0;
};

struct MURIMCORE_API FMurimMotionSnapshot
{
	double PhaseSec = 0.0;
	double Runoff01 = 0.0;
	double Gust012[3] = {0.0, 0.0, 0.0};
};

/**
 * Pure deterministic v0.2.2 Shuangjin motion model (16 categories, T-CORE-18, §2.4).
 * Drives periodic phase, 0/3/6-tick gust lag buffer, runoff decay, bounded
 * two-wave surface/hull heave, clamped pitch/roll, and mooring line sag.
 */
class MURIMCORE_API FMurimMotionModel
{
public:
	static constexpr int32 CycleTicks = 2400;  // 120 s * 20 Hz
	static constexpr int32 GustHistoryLen = 7; // lags 0..6 ticks
	static constexpr int32 MotionCategoryCount = 16;
	static constexpr double MaxBerthTiltDeg = 1.5;

	FMurimMotionModel();
	explicit FMurimMotionModel(const FMurimMotionConfig& InConfig);

	void Configure(const FMurimMotionConfig& InConfig);
	void Reset();

	void StepLive(int64 TotalTicks, double SubTickAlpha, double LiveDeltaSec, double CurrentRainIntensity,
	              double CurrentWindGust, bool bRainAllowedInSeason, bool bPaused);

	void OnPassTimeSkip(int64 DestTotalTicks, double DestRainIntensity, double DestWindGust, bool bRainAllowedInSeason);

	const FMurimMotionConfig& GetConfig() const
	{
		return Config;
	}
	const FMurimMotionSnapshot& GetSnapshot() const
	{
		return Snapshot;
	}

	double EvaluateWaveHeightCm(double PhaseSec, double WorldXCm, double WorldYCm, int32 SettingIndex) const;

	void EvaluateBerthPose(double PhaseSec, double RootXCm, double RootYCm, double YawDeg, double HalfLengthCm,
	                       double HalfBeamCm, int32 SettingIndex, double& OutHeaveCm, double& OutPitchDeg,
	                       double& OutRollDeg) const;

	double EvaluateMooringSagCm(double S01) const;

	static FMurimConfigValidationResult ValidateConfig(FMurimMotionConfig& InOutConfig);

private:
	void PushGustSample(double Gust);
	void RefreshGustOutputs();

	FMurimMotionConfig Config;
	FMurimMotionSnapshot Snapshot;
	double GustHistory[GustHistoryLen] = {0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0};
	int64 LastProcessedTick = -1;
};
