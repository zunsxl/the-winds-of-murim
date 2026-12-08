#include "MurimClockModel.h"
#include "MurimConfigValidator.h"
#include "MurimCoreMath.h"

FMurimClockModel::FMurimClockModel(const FMurimClockConfig& InConfig)
{
	Configure(InConfig);
}

void FMurimClockModel::Configure(const FMurimClockConfig& InConfig)
{
	Config = InConfig;
	MurimConfigValidator::ValidateClockConfig(Config);
	ResetToSessionStart();
}

void FMurimClockModel::ResetToSessionStart()
{
	Year = Config.InitialYear;
	Season = static_cast<EMurimSeason>(Config.InitialSeasonIndex);
	DayOfSeason = Config.InitialDayOfSeason;
	TickInDay = Config.InitialTickInDay;
	TotalTicks = 0;
	TickAccumulator = 0.0;
	SubTickAlpha = 0.0;
	bPaused = false;
	LastActiveSpeed = EMurimClockSpeed::Normal;
}

void FMurimClockModel::ConfigureForTitleScreen()
{
	ResetToSessionStart();
	TickInDay = Config.TitleTickInDay;
	bPaused = true;
}

uint64 FMurimClockModel::Step(double DeltaSeconds)
{
	if (bPaused)
	{
		return 0;
	}

	const double ClampedDt = MurimCoreMath::Clamp(DeltaSeconds, 0.0, Config.MaxDeltaSeconds);
	const int32 Mult = GetSpeedMultiplier();
	TickAccumulator += ClampedDt * static_cast<double>(Mult);

	uint64 TicksAdvanced = 0;
	while (TickAccumulator >= Config.BaseTickSeconds)
	{
		TickAccumulator -= Config.BaseTickSeconds;
		AdvanceOneTick();
		++TicksAdvanced;
	}

	SubTickAlpha = MurimCoreMath::Clamp(TickAccumulator / Config.BaseTickSeconds, 0.0, 0.999999);
	return TicksAdvanced;
}

void FMurimClockModel::SetPaused(bool bInPaused)
{
	bPaused = bInPaused;
}

void FMurimClockModel::TogglePause()
{
	bPaused = !bPaused;
}

void FMurimClockModel::SetSpeed(EMurimClockSpeed NewSpeed)
{
	if (NewSpeed == EMurimClockSpeed::Paused)
	{
		bPaused = true;
		return;
	}
	LastActiveSpeed = NewSpeed;
	bPaused = false;
}

int32 FMurimClockModel::GetSpeedMultiplier() const
{
	if (bPaused)
	{
		return 0;
	}
	switch (LastActiveSpeed)
	{
		case EMurimClockSpeed::Normal:
			return Config.NormalMultiplier;
		case EMurimClockSpeed::Fast:
			return Config.FastMultiplier;
		case EMurimClockSpeed::Fastest:
			return Config.FastestMultiplier;
		default:
			return 0;
	}
}

double FMurimClockModel::GetNormalizedTimeOfDay() const
{
	const double Ticks = static_cast<double>(TickInDay) + SubTickAlpha;
	return MurimCoreMath::Clamp(Ticks / static_cast<double>(Config.TicksPerGameDay), 0.0, 0.999999999);
}

double FMurimClockModel::GetSeasonElapsedDays() const
{
	const double Days = static_cast<double>(DayOfSeason - 1) + GetNormalizedTimeOfDay();
	return MurimCoreMath::Clamp(Days, 0.0, static_cast<double>(Config.DaysPerSeason) - 1e-9);
}

double FMurimClockModel::GetSeasonProgress() const
{
	const double Base = static_cast<double>(static_cast<uint8>(Season));
	const double Frac = GetSeasonElapsedDays() / static_cast<double>(Config.DaysPerSeason);
	return MurimCoreMath::Clamp(Base + Frac, 0.0, 3.999999999);
}

EMurimDayPhase FMurimClockModel::GetDayPhase() const
{
	if (TickInDay >= Config.DawnStartTick && TickInDay < Config.DayStartTick)
	{
		return EMurimDayPhase::Dawn;
	}
	if (TickInDay >= Config.DayStartTick && TickInDay < Config.DuskStartTick)
	{
		return EMurimDayPhase::Day;
	}
	if (TickInDay >= Config.DuskStartTick && TickInDay < Config.NightStartTick)
	{
		return EMurimDayPhase::Dusk;
	}
	return EMurimDayPhase::Night;
}

void FMurimClockModel::AdvanceOneTick()
{
	++TotalTicks;
	++TickInDay;
	if (TickInDay < Config.TicksPerGameDay)
	{
		return;
	}

	TickInDay = 0;
	++DayOfSeason;
	if (DayOfSeason <= Config.DaysPerSeason)
	{
		return;
	}

	DayOfSeason = 1;
	const uint8 NextSeasonIdx = static_cast<uint8>(Season) + 1;
	if (NextSeasonIdx >= static_cast<uint8>(Config.SeasonsPerYear))
	{
		Season = EMurimSeason::Spring;
		++Year;
	}
	else
	{
		Season = static_cast<EMurimSeason>(NextSeasonIdx);
	}
}
