#include "MurimWeatherSeasonModel.h"
#include "MurimConfigValidator.h"
#include "MurimCoreMath.h"

namespace
{
	constexpr int32 StateToIndex(EMurimWeatherState State)
	{
		return static_cast<int32>(static_cast<uint8>(State));
	}

	EMurimWeatherState IndexToState(int32 Index)
	{
		const int32 Clamped = Index < 0 ? 0 : (Index > 3 ? 3 : Index);
		return static_cast<EMurimWeatherState>(static_cast<uint8>(Clamped));
	}

	FMurimLinearColor LerpColor(const FMurimLinearColor& A, const FMurimLinearColor& B, double Alpha)
	{
		const float T = static_cast<float>(MurimCoreMath::Clamp(Alpha, 0.0, 1.0));
		return FMurimLinearColor{
			A.R + (B.R - A.R) * T,
			A.G + (B.G - A.G) * T,
			A.B + (B.B - A.B) * T,
			1.0f
		};
	}

	double ComputeDeciduousBareness(
		const FMurimWeatherConfig& Cfg,
		int32 Year,
		EMurimSeason Season,
		double SeasonDays,
		double DaysPerSeason)
	{
		if (Season == EMurimSeason::Autumn && SeasonDays >= Cfg.BarenessAutumnStartDay)
		{
			const double Span = (DaysPerSeason - Cfg.BarenessAutumnStartDay) + Cfg.BarenessWinterEndDay;
			const double Elapsed = SeasonDays - Cfg.BarenessAutumnStartDay;
			return Span > 0.0 ? MurimCoreMath::Clamp(Elapsed / Span, 0.0, 1.0) : 1.0;
		}
		if (Season == EMurimSeason::Winter)
		{
			if (SeasonDays >= Cfg.BarenessWinterEndDay)
			{
				return 1.0;
			}
			const double Span = (DaysPerSeason - Cfg.BarenessAutumnStartDay) + Cfg.BarenessWinterEndDay;
			const double Elapsed = (DaysPerSeason - Cfg.BarenessAutumnStartDay) + SeasonDays;
			return Span > 0.0 ? MurimCoreMath::Clamp(Elapsed / Span, 0.0, 1.0) : 1.0;
		}
		if (Year >= 2 && Season == EMurimSeason::Spring && SeasonDays < Cfg.BarenessSpringRecoverDays)
		{
			return MurimCoreMath::Clamp(1.0 - (SeasonDays / Cfg.BarenessSpringRecoverDays), 0.0, 1.0);
		}
		return 0.0;
	}

	double ComputeSpringBlossom(const FMurimWeatherConfig& Cfg, int32 Year, EMurimSeason Season, double SeasonDays)
	{
		if (Season != EMurimSeason::Spring)
		{
			return 0.0;
		}
		if (Year >= 2 && SeasonDays < Cfg.BlossomSpringFullStartDay)
		{
			if (SeasonDays <= Cfg.BlossomSpringRampStartDay)
			{
				return 0.0;
			}
			const double Span = Cfg.BlossomSpringFullStartDay - Cfg.BlossomSpringRampStartDay;
			return Span > 0.0 ? MurimCoreMath::Clamp((SeasonDays - Cfg.BlossomSpringRampStartDay) / Span, 0.0, 1.0) : 1.0;
		}
		if (SeasonDays < Cfg.BlossomSpringFadeStartDay)
		{
			return 1.0;
		}
		if (SeasonDays >= Cfg.BlossomSpringFadeEndDay)
		{
			return 0.0;
		}
		const double FadeSpan = Cfg.BlossomSpringFadeEndDay - Cfg.BlossomSpringFadeStartDay;
		return FadeSpan > 0.0 ? MurimCoreMath::Clamp(1.0 - ((SeasonDays - Cfg.BlossomSpringFadeStartDay) / FadeSpan), 0.0, 1.0) : 0.0;
	}

	double ComputeFrostLevel(const FMurimWeatherConfig& Cfg, int32 Year, EMurimSeason Season, double SeasonDays)
	{
		if (Season == EMurimSeason::Winter)
		{
			return MurimCoreMath::Clamp(SeasonDays / Cfg.FrostWinterRampDays, 0.0, 1.0);
		}
		if (Year >= 2 && Season == EMurimSeason::Spring)
		{
			return MurimCoreMath::Clamp(1.0 - (SeasonDays / Cfg.FrostSpringMeltDays), 0.0, 1.0);
		}
		return 0.0;
	}
}

FMurimWeatherSeasonModel::FMurimWeatherSeasonModel(const FMurimWeatherConfig& InConfig, uint64 InWorldSeed)
{
	Configure(InConfig, InWorldSeed);
}

void FMurimWeatherSeasonModel::Configure(const FMurimWeatherConfig& InConfig, uint64 InWorldSeed)
{
	Config = InConfig;
	MurimConfigValidator::ValidateWeatherConfig(Config);
	ResetToSessionStart(InWorldSeed);
}

void FMurimWeatherSeasonModel::ResetToSessionStart(uint64 InWorldSeed)
{
	Rng.Reset(InWorldSeed);
	ForceWeatherImmediate(EMurimWeatherState::Clear);
	HoldTicksRemaining = Config.InitialClearTicks;

	Snapshot = FMurimWorldEnvironmentSnapshot{};
	Snapshot.CloudCoverage = Config.CloudTargetClear;
	Snapshot.MistDensity = Config.MistTargetClear;
	Snapshot.WindStrength = Config.WindTargetClear;
	Snapshot.WindDirection = MurimCoreMath::Normalize2D(Config.WindPrevailingX, Config.WindPrevailingY);
	Snapshot.SpringBlossomWeight = 1.0;
	Snapshot.SeasonalFoliageTint = Config.SeasonalTintSpring;
	UpdateSolarLunarDirections(Snapshot.TimeOfDay01, Snapshot.SeasonProgress);
}

void FMurimWeatherSeasonModel::ConfigureForTitleScreen(const FMurimClockModel& TitleClock)
{
	ResetToSessionStart(Config.DefaultWorldSeed);
	UpdateSeasonalCurves(TitleClock);
	Snapshot.bSimulationPaused = true;
}

void FMurimWeatherSeasonModel::Update(const FMurimClockModel& Clock, uint64 TicksAdvanced)
{
	Snapshot.bSimulationPaused = Clock.IsPaused();
	if (Clock.IsPaused() || TicksAdvanced == 0)
	{
		if (!Clock.IsPaused())
		{
			UpdateSeasonalCurves(Clock);
		}
		return;
	}

	const uint64 BaseTick = Clock.GetTotalTicks() >= TicksAdvanced ? (Clock.GetTotalTicks() - TicksAdvanced) : 0;
	for (uint64 StepIdx = 1; StepIdx <= TicksAdvanced; ++StepIdx)
	{
		StepOneTick(Clock, BaseTick + StepIdx);
	}
	UpdateSeasonalCurves(Clock);
}

void FMurimWeatherSeasonModel::ForceWeatherTransition(EMurimWeatherState TargetState)
{
	StartBlendTo(TargetState);
}

void FMurimWeatherSeasonModel::ForceWeatherImmediate(EMurimWeatherState NewState)
{
	CurrentWeather = NewState;
	TargetWeather = NewState;
	bBlending = false;
	BlendTickCounter = 0;
	for (int32 Idx = 0; Idx < 4; ++Idx)
	{
		const double W = (Idx == StateToIndex(NewState)) ? 1.0 : 0.0;
		StartWeights[Idx] = W;
		TargetWeights[Idx] = W;
		LiveWeights[Idx] = W;
	}
	Snapshot.RainIntensity = LiveWeights[StateToIndex(EMurimWeatherState::Rain)];
	Snapshot.SnowIntensity = LiveWeights[StateToIndex(EMurimWeatherState::Snow)];

	double TargetCloud = Config.CloudTargetClear;
	double TargetMist = Config.MistTargetClear;
	double TargetWind = Config.WindTargetClear;
	ResolveAtmosphericTargets(NewState, TargetCloud, TargetMist, TargetWind);

	Snapshot.CloudCoverage = TargetCloud;
	Snapshot.MistDensity = TargetMist;
	Snapshot.WindStrength = TargetWind;
	Snapshot.Wetness = (NewState == EMurimWeatherState::Rain) ? 1.0 : 0.0;
	Snapshot.SnowCover = (NewState == EMurimWeatherState::Snow) ? 1.0 : 0.0;
}

void FMurimWeatherSeasonModel::SyncAfterClockOverride(const FMurimClockModel& Clock)
{
	const EMurimSeason Season = Clock.GetSeason();
	if (Season != EMurimSeason::Winter)
	{
		Snapshot.SnowCover = 0.0;
		if (CurrentWeather == EMurimWeatherState::Snow || TargetWeather == EMurimWeatherState::Snow)
		{
			ForceWeatherImmediate(EMurimWeatherState::Clear);
		}
	}
	else
	{
		Snapshot.Wetness = 0.0;
		if (CurrentWeather == EMurimWeatherState::Rain || TargetWeather == EMurimWeatherState::Rain)
		{
			ForceWeatherImmediate(EMurimWeatherState::OvercastMist);
		}
	}
	Snapshot.bSimulationPaused = Clock.IsPaused();
	UpdateSeasonalCurves(Clock);
}

void FMurimWeatherSeasonModel::StepOneTick(const FMurimClockModel& Clock, uint64 SimTickIndex)
{
	const EMurimSeason Season = Clock.GetSeason();
	ApplyCrossSeasonGuard(Season);
	StepWeatherStateMachine(Season);

	Snapshot.RainIntensity = LiveWeights[StateToIndex(EMurimWeatherState::Rain)];
	Snapshot.SnowIntensity = LiveWeights[StateToIndex(EMurimWeatherState::Snow)];

	UpdateSurfaceRates(Season, Clock.GetSeasonElapsedDays(), Clock.GetConfig().BaseTickSeconds);

	const int32 CycleTicks = Config.WindCycleTicks > 0 ? Config.WindCycleTicks : 7200;
	const double Phase01 = static_cast<double>(SimTickIndex % static_cast<uint64>(CycleTicks)) / static_cast<double>(CycleTicks);
	const double OscDeg = Config.WindOscillationDeg * MurimCoreMath::LutSinNormalized(Phase01);
	const double CosOsc = MurimCoreMath::LutCosDeg(OscDeg);
	const double SinOsc = MurimCoreMath::LutSinDeg(OscDeg);
	const double RotX = Config.WindPrevailingX * CosOsc - Config.WindPrevailingY * SinOsc;
	const double RotY = Config.WindPrevailingX * SinOsc + Config.WindPrevailingY * CosOsc;
	Snapshot.WindDirection = MurimCoreMath::Normalize2D(RotX, RotY);
}

void FMurimWeatherSeasonModel::ApplyCrossSeasonGuard(EMurimSeason Season)
{
	if (Season == EMurimSeason::Winter)
	{
		const bool bNeedsGuard = (TargetWeather == EMurimWeatherState::Rain)
			|| (!bBlending && CurrentWeather == EMurimWeatherState::Rain);
		if (bNeedsGuard)
		{
			const EMurimWeatherState Next = (Rng.NextDouble01() < 0.5)
				? EMurimWeatherState::OvercastMist
				: EMurimWeatherState::Snow;
			StartBlendTo(Next);
			CurrentWeather = Next;
		}
		return;
	}

	const bool bNeedsWarmGuard = (TargetWeather == EMurimWeatherState::Snow)
		|| (!bBlending && CurrentWeather == EMurimWeatherState::Snow);
	if (bNeedsWarmGuard)
	{
		const double Roll = Rng.NextDouble01();
		EMurimWeatherState Next = EMurimWeatherState::Rain;
		if (Roll < 0.50)
		{
			Next = EMurimWeatherState::OvercastMist;
		}
		else if (Roll < 0.80)
		{
			Next = EMurimWeatherState::Clear;
		}
		StartBlendTo(Next);
		CurrentWeather = Next;
	}
}

void FMurimWeatherSeasonModel::StepWeatherStateMachine(EMurimSeason Season)
{
	if (bBlending)
	{
		++BlendTickCounter;
		const double Alpha = MurimCoreMath::Clamp(
			static_cast<double>(BlendTickCounter) / static_cast<double>(Config.WeatherBlendTicks),
			0.0,
			1.0);
		for (int32 Idx = 0; Idx < 4; ++Idx)
		{
			LiveWeights[Idx] = MurimCoreMath::Lerp(StartWeights[Idx], TargetWeights[Idx], Alpha);
		}
		if (BlendTickCounter >= Config.WeatherBlendTicks)
		{
			CurrentWeather = TargetWeather;
			bBlending = false;
			BlendTickCounter = 0;
			HoldTicksRemaining = Rng.NextIntRange(Config.MinHoldTicks, Config.MaxHoldTicks);
		}
		return;
	}

	if (HoldTicksRemaining > 0)
	{
		--HoldTicksRemaining;
	}
	if (HoldTicksRemaining <= 0)
	{
		const EMurimWeatherState Next = SampleMarkovNext(Season, CurrentWeather);
		if (Next == CurrentWeather)
		{
			HoldTicksRemaining = Rng.NextIntRange(Config.MinHoldTicks, Config.MaxHoldTicks);
		}
		else
		{
			StartBlendTo(Next);
		}
	}
}

EMurimWeatherState FMurimWeatherSeasonModel::SampleMarkovNext(EMurimSeason Season, EMurimWeatherState FromState)
{
	const int32 SIdx = static_cast<int32>(static_cast<uint8>(Season));
	const int32 FIdx = StateToIndex(FromState);
	const double Roll = Rng.NextDouble01();
	double Cumulative = 0.0;
	int32 FallbackIdx = 0;
	for (int32 ToIdx = 0; ToIdx < 4; ++ToIdx)
	{
		const double Prob = Config.MarkovTransitions[SIdx][FIdx][ToIdx];
		if (Prob > 0.0)
		{
			FallbackIdx = ToIdx;
		}
		Cumulative += Prob;
		if (Roll < Cumulative)
		{
			return IndexToState(ToIdx);
		}
	}
	return IndexToState(FallbackIdx);
}

void FMurimWeatherSeasonModel::StartBlendTo(EMurimWeatherState NextState)
{
	const int32 TargetIdx = StateToIndex(NextState);
	for (int32 Idx = 0; Idx < 4; ++Idx)
	{
		StartWeights[Idx] = LiveWeights[Idx];
		TargetWeights[Idx] = (Idx == TargetIdx) ? 1.0 : 0.0;
	}
	TargetWeather = NextState;
	BlendTickCounter = 0;
	bBlending = true;
}

void FMurimWeatherSeasonModel::ResolveAtmosphericTargets(
	EMurimWeatherState State,
	double& OutCloud,
	double& OutMist,
	double& OutWind) const
{
	OutCloud = (State == EMurimWeatherState::Clear)
		? Config.CloudTargetClear
		: Config.CloudTargetOvercast;
	OutMist = Config.MistTargetClear;
	OutWind = Config.WindTargetClear;
	if (State == EMurimWeatherState::OvercastMist)
	{
		OutMist = Config.MistTargetOvercast;
		OutWind = Config.WindTargetOvercast;
	}
	else if (State == EMurimWeatherState::Rain)
	{
		OutMist = Config.MistTargetRain;
		OutWind = Config.WindTargetRain;
	}
	else if (State == EMurimWeatherState::Snow)
	{
		OutMist = Config.MistTargetSnow;
		OutWind = Config.WindTargetSnow;
	}
}

void FMurimWeatherSeasonModel::UpdateSurfaceRates(EMurimSeason Season, double SeasonElapsedDays, double BaseTickSec)
{
	const EMurimWeatherState ActiveState = GetDisplayWeather();

	double CloudTarget = Config.CloudTargetClear;
	double UnusedMist = 0.0;
	double UnusedWind = 0.0;
	ResolveAtmosphericTargets(ActiveState, CloudTarget, UnusedMist, UnusedWind);
	Snapshot.CloudCoverage = MurimCoreMath::MoveTowards(Snapshot.CloudCoverage, CloudTarget, Config.CloudSlewPerTick);

	UpdateWetnessAndSnow(Season, SeasonElapsedDays, ActiveState);
	UpdateMistAndWind(ActiveState, BaseTickSec);
}

void FMurimWeatherSeasonModel::UpdateWetnessAndSnow(
	EMurimSeason Season,
	double SeasonElapsedDays,
	EMurimWeatherState ActiveState)
{
	double WetnessDelta = -Config.WetnessLossClearPerTick;
	if (Season == EMurimSeason::Winter)
	{
		WetnessDelta = -Config.WetnessLossWinterPerTick;
	}
	else if (ActiveState == EMurimWeatherState::Rain)
	{
		WetnessDelta = Config.WetnessGainRainPerTick;
	}
	else if (ActiveState == EMurimWeatherState::OvercastMist)
	{
		WetnessDelta = -Config.WetnessLossMistPerTick;
	}
	Snapshot.Wetness = MurimCoreMath::Clamp(Snapshot.Wetness + WetnessDelta, 0.0, 1.0);

	if (Season == EMurimSeason::Winter)
	{
		const double AmbientFloor = Config.SnowWinterAmbientFloorMax
			* MurimCoreMath::Clamp(SeasonElapsedDays / Config.SnowWinterAmbientRampDays, 0.0, 1.0);
		if (ActiveState == EMurimWeatherState::Snow)
		{
			Snapshot.SnowCover = MurimCoreMath::Clamp(Snapshot.SnowCover + Config.SnowGainPerTick, 0.0, 1.0);
		}
		if (Snapshot.SnowCover < AmbientFloor)
		{
			Snapshot.SnowCover = AmbientFloor;
		}
	}
	else
	{
		Snapshot.SnowCover = MurimCoreMath::Clamp(Snapshot.SnowCover - Config.SnowMeltPerTick, 0.0, 1.0);
	}
}

void FMurimWeatherSeasonModel::UpdateMistAndWind(EMurimWeatherState ActiveState, double BaseTickSec)
{
	double UnusedCloud = 0.0;
	double MistTarget = Config.MistTargetClear;
	double WindTarget = Config.WindTargetClear;
	ResolveAtmosphericTargets(ActiveState, UnusedCloud, MistTarget, WindTarget);

	Snapshot.MistDensity = MurimCoreMath::MoveTowards(Snapshot.MistDensity, MistTarget, Config.MistSlewPerTick);
	Snapshot.WindStrength = MurimCoreMath::MoveTowards(Snapshot.WindStrength, WindTarget, Config.WindSlewPerTick);
	Snapshot.WindTime += BaseTickSec * (Config.WindTimeBaseScale + Config.WindTimeStrengthScale * Snapshot.WindStrength);
}

void FMurimWeatherSeasonModel::UpdateSeasonalCurves(const FMurimClockModel& Clock)
{
	const EMurimSeason Season = Clock.GetSeason();
	const double SeasonDays = Clock.GetSeasonElapsedDays();
	const double DaysPerSeason = static_cast<double>(Clock.GetConfig().DaysPerSeason);

	Snapshot.TimeOfDay01 = Clock.GetNormalizedTimeOfDay();
	Snapshot.SeasonIndex = static_cast<int32>(static_cast<uint8>(Season));
	Snapshot.SeasonProgress = Clock.GetSeasonProgress();
	Snapshot.FrostLevel = ComputeFrostLevel(Config, Clock.GetYear(), Season, SeasonDays);
	Snapshot.DeciduousBareness = ComputeDeciduousBareness(Config, Clock.GetYear(), Season, SeasonDays, DaysPerSeason);
	Snapshot.SpringBlossomWeight = ComputeSpringBlossom(Config, Clock.GetYear(), Season, SeasonDays);

	const double P = Snapshot.SeasonProgress;
	if (P < 1.0)
	{
		Snapshot.SeasonalFoliageTint = LerpColor(Config.SeasonalTintSpring, Config.SeasonalTintSummer, P);
	}
	else if (P < 2.0)
	{
		Snapshot.SeasonalFoliageTint = LerpColor(Config.SeasonalTintSummer, Config.SeasonalTintAutumn, P - 1.0);
	}
	else if (P < 3.0)
	{
		Snapshot.SeasonalFoliageTint = LerpColor(Config.SeasonalTintAutumn, Config.SeasonalTintWinter, P - 2.0);
	}
	else
	{
		Snapshot.SeasonalFoliageTint = LerpColor(Config.SeasonalTintWinter, Config.SeasonalTintSpring, P - 3.0);
	}

	const EMurimWeatherState ActiveState = GetDisplayWeather();
	const bool bDryAutumn = (Season == EMurimSeason::Autumn)
		&& (ActiveState == EMurimWeatherState::Clear || ActiveState == EMurimWeatherState::OvercastMist)
		&& (Snapshot.RainIntensity == 0.0)
		&& (Snapshot.Wetness < Config.AutumnLeafMaxWetness);
	Snapshot.AutumnLeafFallActive = bDryAutumn ? 1.0 : 0.0;

	UpdateSolarLunarDirections(Snapshot.TimeOfDay01, Snapshot.SeasonProgress);
}

void FMurimWeatherSeasonModel::UpdateSolarLunarDirections(double TimeOfDay01, double SeasonProgress)
{
	// Solar azimuth advances continuously across 24h; seasonal tilt lowers winter sun arc.
	const double SolarAngleDeg = (TimeOfDay01 - 0.25) * 360.0;
	const double SeasonTiltOffset = 10.0 * MurimCoreMath::LutSinNormalized(SeasonProgress / 4.0);
	const double ElevationSin = MurimCoreMath::LutSinDeg(SolarAngleDeg);
	const double AzimuthCos = MurimCoreMath::LutCosDeg(SolarAngleDeg);
	const double LateralTilt = 0.35 + 0.01 * SeasonTiltOffset;

	Snapshot.SunDirection = MurimCoreMath::Normalize3D(AzimuthCos, LateralTilt, ElevationSin);
	Snapshot.MoonDirection = MurimCoreMath::Normalize3D(-AzimuthCos, -LateralTilt, -ElevationSin);
}
