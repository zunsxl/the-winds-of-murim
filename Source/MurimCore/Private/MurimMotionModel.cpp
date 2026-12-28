#include "MurimMotionModel.h"
#include "Math/UnrealMathUtility.h"
#include "MurimCoreMath.h"

namespace
{
	double FractionalMod(double Value, double Period)
	{
		if (Period <= 0.0)
		{
			return 0.0;
		}
		const double Quot = static_cast<double>(static_cast<int64>(Value / Period));
		double Rem = Value - Quot * Period;
		if (Rem < 0.0)
		{
			Rem += Period;
		}
		if (Rem >= Period)
		{
			Rem -= Period;
		}
		return Rem;
	}
}

FMurimMotionModel::FMurimMotionModel()
{
	Reset();
}

FMurimMotionModel::FMurimMotionModel(const FMurimMotionConfig& InConfig)
{
	Configure(InConfig);
}

void FMurimMotionModel::Configure(const FMurimMotionConfig& InConfig)
{
	Config = InConfig;
	ValidateConfig(Config);
	Reset();
}

void FMurimMotionModel::Reset()
{
	Snapshot = FMurimMotionSnapshot{};
	for (int32 Idx = 0; Idx < GustHistoryLen; ++Idx)
	{
		GustHistory[Idx] = 0.0;
	}
	LastProcessedTick = -1;
}

void FMurimMotionModel::PushGustSample(double Gust)
{
	for (int32 Idx = GustHistoryLen - 1; Idx > 0; --Idx)
	{
		GustHistory[Idx] = GustHistory[Idx - 1];
	}
	GustHistory[0] = MurimCoreMath::Clamp(Gust, 0.0, 1.0);
}

void FMurimMotionModel::RefreshGustOutputs()
{
	const int32 Lag0 = static_cast<int32>(MurimCoreMath::Clamp(Config.GustLagSec[0] * 20.0 + 0.5, 0.0, static_cast<double>(GustHistoryLen - 1)));
	const int32 Lag1 = static_cast<int32>(MurimCoreMath::Clamp(Config.GustLagSec[1] * 20.0 + 0.5, 0.0, static_cast<double>(GustHistoryLen - 1)));
	const int32 Lag2 = static_cast<int32>(MurimCoreMath::Clamp(Config.GustLagSec[2] * 20.0 + 0.5, 0.0, static_cast<double>(GustHistoryLen - 1)));
	Snapshot.Gust012[0] = GustHistory[Lag0];
	Snapshot.Gust012[1] = GustHistory[Lag1];
	Snapshot.Gust012[2] = GustHistory[Lag2];
}

void FMurimMotionModel::AdvanceGustHistory(int64 SafeTicks, double SafeGust)
{
	if (LastProcessedTick < 0)
	{
		PushGustSample(SafeGust);
		LastProcessedTick = SafeTicks;
	}
	else if (SafeTicks > LastProcessedTick)
	{
		const int64 DeltaTicks = SafeTicks - LastProcessedTick;
		const int64 Steps = DeltaTicks > GustHistoryLen ? GustHistoryLen : DeltaTicks;
		for (int64 S = 0; S < Steps; ++S)
		{
			PushGustSample(SafeGust);
		}
		LastProcessedTick = SafeTicks;
	}
}

void FMurimMotionModel::AdvanceRunoff(double RainIntensity, double LiveDeltaSec)
{
	const double Rain = MurimCoreMath::IsFiniteDouble(RainIntensity) ? MurimCoreMath::Clamp(RainIntensity, 0.0, 1.0) : 0.0;
	const double SafeDt = (MurimCoreMath::IsFiniteDouble(LiveDeltaSec) && LiveDeltaSec > 0.0) ? LiveDeltaSec : 0.0;
	if (Rain >= Snapshot.Runoff01)
	{
		Snapshot.Runoff01 = Rain;
		return;
	}
	const double Decayed = Snapshot.Runoff01 - (SafeDt / Config.RunoffDecaySec);
	Snapshot.Runoff01 = Decayed > Rain ? Decayed : Rain;
	if (Snapshot.Runoff01 < 0.0)
	{
		Snapshot.Runoff01 = 0.0;
	}
}

void FMurimMotionModel::StepLive(const FMurimMotionStepInput& Input)
{
	if (Input.bPaused)
	{
		return;
	}

	const int64 SafeTicks = Input.TotalTicks < 0 ? 0 : Input.TotalTicks;
	const double ClampedAlpha = MurimCoreMath::Clamp(Input.SubTickAlpha, 0.0, 1.0);
	const int64 ModTicks = SafeTicks % CycleTicks;
	Snapshot.PhaseSec = (static_cast<double>(ModTicks) + ClampedAlpha) / 20.0;
	if (Snapshot.PhaseSec >= Config.CycleSec)
	{
		Snapshot.PhaseSec -= Config.CycleSec;
	}

	const double SafeGust = MurimCoreMath::IsFiniteDouble(Input.WindGust) ? MurimCoreMath::Clamp(Input.WindGust, 0.0, 1.0) : 0.0;
	AdvanceGustHistory(SafeTicks, SafeGust);
	RefreshGustOutputs();

	if (Input.bRainAllowedInSeason)
	{
		AdvanceRunoff(Input.RainIntensity, Input.LiveDeltaSec);
	}
	else
	{
		Snapshot.Runoff01 = 0.0;
	}
}

void FMurimMotionModel::OnPassTimeSkip(
	int64 DestTotalTicks,
	double DestRainIntensity,
	double DestWindGust,
	bool bRainAllowedInSeason)
{
	const int64 SafeTicks = DestTotalTicks < 0 ? 0 : DestTotalTicks;
	Snapshot.PhaseSec = static_cast<double>(SafeTicks % CycleTicks) / 20.0;
	const double SafeGust = MurimCoreMath::IsFiniteDouble(DestWindGust) ? MurimCoreMath::Clamp(DestWindGust, 0.0, 1.0) : 0.0;
	for (int32 Idx = 0; Idx < GustHistoryLen; ++Idx)
	{
		GustHistory[Idx] = SafeGust;
	}
	LastProcessedTick = SafeTicks;
	RefreshGustOutputs();
	Snapshot.Runoff01 = bRainAllowedInSeason
		? (MurimCoreMath::IsFiniteDouble(DestRainIntensity) ? MurimCoreMath::Clamp(DestRainIntensity, 0.0, 1.0) : 0.0)
		: 0.0;
}

double FMurimMotionModel::EvaluateWaveHeightCm(double PhaseSec, double WorldXCm, double WorldYCm, int32 SettingIndex) const
{
	const int32 ClampedIdx = SettingIndex < 0 ? 0 : (SettingIndex > 5 ? 5 : SettingIndex);
	const double Amp = Config.AmplitudeCm[ClampedIdx];
	const double SafePhase = MurimCoreMath::IsFiniteDouble(PhaseSec) ? FractionalMod(PhaseSec, Config.CycleSec) : 0.0;

	// Two nonparallel traveling wave trains whose periods divide CycleSec cleanly for wrap continuity.
	const double TurnsA = (SafePhase / Config.WavePeriodsSec[0]) + (WorldXCm * 0.00055 + WorldYCm * 0.00025);
	const double TurnsB = (SafePhase / Config.WavePeriodsSec[1]) + (WorldXCm * -0.00030 + WorldYCm * 0.00065);
	const double WaveA = MurimCoreMath::LutSinNormalized(TurnsA);
	const double WaveB = MurimCoreMath::LutSinNormalized(TurnsB);
	const double Combined = Config.WaveWeights[0] * WaveA + Config.WaveWeights[1] * WaveB;
	return MurimCoreMath::Clamp(Combined * Amp, -Amp, Amp);
}

void FMurimMotionModel::EvaluateBerthPose(
	double PhaseSec,
	const FMurimBerthPlacement& Berth,
	double& OutHeaveCm,
	double& OutPitchDeg,
	double& OutRollDeg) const
{
	OutHeaveCm = EvaluateWaveHeightCm(PhaseSec, Berth.RootXCm, Berth.RootYCm, Berth.SettingIndex);

	const double SafeHalfLen = Berth.HalfLengthCm > 50.0 ? Berth.HalfLengthCm : 50.0;
	const double SafeHalfBeam = Berth.HalfBeamCm > 50.0 ? Berth.HalfBeamCm : 50.0;
	const double FwdX = MurimCoreMath::LutCosDeg(Berth.YawDeg);
	const double FwdY = MurimCoreMath::LutSinDeg(Berth.YawDeg);
	const double RightX = -FwdY;
	const double RightY = FwdX;

	const double BowZ = EvaluateWaveHeightCm(PhaseSec, Berth.RootXCm + FwdX * SafeHalfLen, Berth.RootYCm + FwdY * SafeHalfLen, Berth.SettingIndex);
	const double SternZ = EvaluateWaveHeightCm(PhaseSec, Berth.RootXCm - FwdX * SafeHalfLen, Berth.RootYCm - FwdY * SafeHalfLen, Berth.SettingIndex);
	const double StbdZ = EvaluateWaveHeightCm(PhaseSec, Berth.RootXCm + RightX * SafeHalfBeam, Berth.RootYCm + RightY * SafeHalfBeam, Berth.SettingIndex);
	const double PortZ = EvaluateWaveHeightCm(PhaseSec, Berth.RootXCm - RightX * SafeHalfBeam, Berth.RootYCm - RightY * SafeHalfBeam, Berth.SettingIndex);

	const double PitchRaw = MurimCoreMath::Atan2Deg(BowZ - SternZ, 2.0 * SafeHalfLen);
	const double RollRaw = MurimCoreMath::Atan2Deg(StbdZ - PortZ, 2.0 * SafeHalfBeam);
	OutPitchDeg = MurimCoreMath::Clamp(PitchRaw, -MaxBerthTiltDeg, MaxBerthTiltDeg);
	OutRollDeg = MurimCoreMath::Clamp(RollRaw, -MaxBerthTiltDeg, MaxBerthTiltDeg);
}

double FMurimMotionModel::EvaluateMooringSagCm(double S01) const
{
	const double S = MurimCoreMath::Clamp(S01, 0.0, 1.0);
	return -4.0 * S * (1.0 - S) * Config.RopeSagCm;
}

namespace
{
	bool IsFiniteInRange(double Value, double MinVal, double MaxVal)
	{
		return MurimCoreMath::IsFiniteDouble(Value) && Value >= MinVal && Value <= MaxVal;
	}

	const TCHAR* ValidateMotionWaves(const FMurimMotionConfig& Cfg)
	{
		if (Cfg.SchemaVersion != 1)
		{
			return TEXT("ShuangjinMotion schemaVersion must be 1");
		}
		if (!MurimCoreMath::IsFiniteDouble(Cfg.CycleSec) || Cfg.CycleSec <= 0.0)
		{
			return TEXT("ShuangjinMotion cycleSec must be finite and positive");
		}
		double WeightSum = 0.0;
		for (int32 i = 0; i < 2; ++i)
		{
			const double P = Cfg.WavePeriodsSec[i];
			if (!IsFiniteInRange(P, 1.0, 10.0))
			{
				return TEXT("ShuangjinMotion wavePeriodsSec must be in [1, 10]");
			}
			const double Cycles = Cfg.CycleSec / P;
			const double Nearest = static_cast<double>(static_cast<int64>(Cycles + 0.5));
			if (FMath::Abs(Cycles - Nearest) > 1e-4)
			{
				return TEXT("ShuangjinMotion wavePeriodsSec must divide cycleSec");
			}
			if (!MurimCoreMath::IsFiniteDouble(Cfg.WaveWeights[i]) || Cfg.WaveWeights[i] <= 0.0)
			{
				return TEXT("ShuangjinMotion waveWeights must be positive");
			}
			WeightSum += Cfg.WaveWeights[i];
		}
		return (FMath::Abs(WeightSum - 1.0) <= 1e-4) ? nullptr : TEXT("ShuangjinMotion waveWeights must sum to 1");
	}

	const TCHAR* ValidateMotionWaterAndLags(const FMurimMotionConfig& Cfg)
	{
		for (int32 i = 0; i < 6; ++i)
		{
			if (!IsFiniteInRange(Cfg.SpeedCmSec[i], 5.0, 90.0))
			{
				return TEXT("ShuangjinMotion speedCmSec out of [5, 90]");
			}
			if (!IsFiniteInRange(Cfg.AmplitudeCm[i], 1.0, 15.0))
			{
				return TEXT("ShuangjinMotion amplitudeCm out of [1, 15]");
			}
		}
		for (int32 i = 0; i < 3; ++i)
		{
			if (!IsFiniteInRange(Cfg.GustLagSec[i], 0.0, 0.5))
			{
				return TEXT("ShuangjinMotion gustLagSec out of [0, 0.5]");
			}
			if (i > 0 && Cfg.GustLagSec[i] < Cfg.GustLagSec[i - 1])
			{
				return TEXT("ShuangjinMotion gustLagSec must be monotone");
			}
		}
		if (!IsFiniteInRange(Cfg.RopeSagCm, 5.0, 30.0))
		{
			return TEXT("ShuangjinMotion ropeSagCm out of [5, 30]");
		}
		return IsFiniteInRange(Cfg.RunoffDecaySec, 10.0, 60.0) ? nullptr : TEXT("ShuangjinMotion runoffDecaySec out of [10, 60]");
	}
}

FMurimConfigValidationResult FMurimMotionModel::ValidateConfig(FMurimMotionConfig& InOutConfig)
{
	FMurimConfigValidationResult Result;
	const TCHAR* Err = ValidateMotionWaves(InOutConfig);
	if (!Err)
	{
		Err = ValidateMotionWaterAndLags(InOutConfig);
	}
	if (Err)
	{
		Result.bValid = false;
		Result.Warnings.Add(Err);
		InOutConfig = FMurimMotionConfig{};
	}
	return Result;
}
