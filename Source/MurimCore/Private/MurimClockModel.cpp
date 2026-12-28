#include "MurimClockModel.h"
#include "Math/UnrealMathUtility.h"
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
	TickAccumulator += ClampedDt;

	constexpr double AccumulatorEpsilon = 1e-12;
	uint64 TicksAdvanced = 0;
	while (TickAccumulator + AccumulatorEpsilon >= Config.BaseTickSeconds)
	{
		TickAccumulator = FMath::Max(0.0, TickAccumulator - Config.BaseTickSeconds);
		AdvanceOneTick();
		++TicksAdvanced;
	}

	SubTickAlpha = MurimCoreMath::Clamp(TickAccumulator / Config.BaseTickSeconds, 0.0, 0.999999);
	return TicksAdvanced;
}

uint64 FMurimClockModel::ComputePassTimeDeltaTicks(EMurimPassTimePreset Preset, int32 CustomHours) const
{
	const int32 DayTicks = Config.TicksPerGameDay;
	auto ForwardToTick = [DayTicks](int32 CurTick, int32 TargetTick) -> uint64
	{
		if (TargetTick > CurTick)
		{
			return static_cast<uint64>(TargetTick - CurTick);
		}
		return static_cast<uint64>(DayTicks - CurTick + TargetTick);
	};

	switch (Preset)
	{
		case EMurimPassTimePreset::CustomHours:
		{
			const int32 ClampedHours = CustomHours < 1 ? 1 : (CustomHours > 24 ? 24 : CustomHours);
			return static_cast<uint64>(ClampedHours) * static_cast<uint64>(Config.TicksPerGameHour);
		}
		case EMurimPassTimePreset::NextDawn:
			return ForwardToTick(TickInDay, Config.DawnStartTick);
		case EMurimPassTimePreset::NextDay:
			return ForwardToTick(TickInDay, Config.DayStartTick);
		case EMurimPassTimePreset::NextDusk:
			return ForwardToTick(TickInDay, Config.DuskStartTick);
		case EMurimPassTimePreset::NextNight:
			return ForwardToTick(TickInDay, Config.NightStartTick);
		case EMurimPassTimePreset::PlusOneDay:
			return static_cast<uint64>(DayTicks);
		case EMurimPassTimePreset::NextSeason:
		{
			const uint64 RemainingToday = static_cast<uint64>(DayTicks - TickInDay);
			const uint64 RemainingFullDays = static_cast<uint64>(Config.DaysPerSeason - DayOfSeason);
			return RemainingToday + RemainingFullDays * static_cast<uint64>(DayTicks) +
			       static_cast<uint64>(Config.InitialTickInDay);
		}
		default:
			return static_cast<uint64>(Config.TicksPerGameHour);
	}
}

void FMurimClockModel::AdvanceByTicks(uint64 DeltaTicks)
{
	if (DeltaTicks == 0)
	{
		return;
	}

	TotalTicks += DeltaTicks;

	const uint64 DayTicks = static_cast<uint64>(Config.TicksPerGameDay);
	const uint64 CombinedTicksInDay = static_cast<uint64>(TickInDay) + DeltaTicks;
	TickInDay = static_cast<int32>(CombinedTicksInDay % DayTicks);
	const uint64 DaysAdvanced = CombinedTicksInDay / DayTicks;

	if (DaysAdvanced > 0)
	{
		const uint64 ZeroBasedDay = static_cast<uint64>(DayOfSeason - 1) + DaysAdvanced;
		const uint64 DaysPerSeasonU = static_cast<uint64>(Config.DaysPerSeason);
		DayOfSeason = static_cast<int32>(ZeroBasedDay % DaysPerSeasonU) + 1;
		const uint64 SeasonsAdvanced = ZeroBasedDay / DaysPerSeasonU;

		if (SeasonsAdvanced > 0)
		{
			const uint64 ZeroBasedSeason = static_cast<uint64>(static_cast<uint8>(Season)) + SeasonsAdvanced;
			const uint64 SeasonsPerYearU = static_cast<uint64>(Config.SeasonsPerYear);
			Season = static_cast<EMurimSeason>(static_cast<uint8>(ZeroBasedSeason % SeasonsPerYearU));
			const uint64 YearsAdvanced = ZeroBasedSeason / SeasonsPerYearU;
			Year += static_cast<int32>(YearsAdvanced);
		}
	}

	TickAccumulator = 0.0;
	SubTickAlpha = 0.0;
}

void FMurimClockModel::SetPaused(bool bInPaused)
{
	bPaused = bInPaused;
}

void FMurimClockModel::TogglePause()
{
	bPaused = !bPaused;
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
