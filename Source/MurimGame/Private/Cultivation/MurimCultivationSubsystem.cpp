#include "Cultivation/MurimCultivationSubsystem.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimStartupWorldGuard.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Cultivation/MurimCultivationSaveGame.h"

bool UMurimCultivationSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	return MurimStartupWorldGuard::ShouldCreateGameWorldSubsystem(Outer);
}

void UMurimCultivationSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	FMurimCultivationConfig Config;
	UMurimConfigFileLoader::LoadCultivationConfig(Config);
	Model.Configure(Config);

	Clock = Collection.InitializeDependency<UMurimTimeWeatherSubsystem>();
	if (UMurimTimeWeatherSubsystem* TimeWeather = Clock.Get())
	{
		ClockHandle =
		    TimeWeather->OnTimeWeatherChanged().AddUObject(this, &UMurimCultivationSubsystem::CatchUpWithClock);
	}
}

void UMurimCultivationSubsystem::Deinitialize()
{
	if (UMurimTimeWeatherSubsystem* TimeWeather = Clock.Get())
	{
		TimeWeather->OnTimeWeatherChanged().Remove(ClockHandle);
	}
	ClockHandle.Reset();
	Clock.Reset();
	Super::Deinitialize();
}

void UMurimCultivationSubsystem::StartNewSession()
{
	CatchUpWithClock();
	Model.Reset();
	Pastime = FMurimCultivationPastime{};
}

FMurimCultivationModel& UMurimCultivationSubsystem::GetModel()
{
	CatchUpWithClock();
	return Model;
}

int32 UMurimCultivationSubsystem::Train(EMurimCultivationPath Path, int32 Sessions)
{
	return GetModel().Train(Path, Sessions, Pastime.Surroundings);
}

FMurimPublicStanding UMurimCultivationSubsystem::ReportWitnessedPractice(EMurimCultivationPath Path)
{
	const FMurimPublicStanding Standing = GetModel().GetPublicStanding(Path);
	if (Standing.Regard == EMurimPublicRegard::Condemned)
	{
		PracticeWitnessed.Broadcast(Path, Standing);
	}
	return Standing;
}

void UMurimCultivationSubsystem::SetActivity(EMurimCultivationActivity Activity, EMurimCultivationPath TreatedPath)
{
	CatchUpWithClock();
	Pastime.Activity = Activity;
	Pastime.TreatedPath = TreatedPath;
}

void UMurimCultivationSubsystem::SetSurroundings(EMurimCultivationSurroundings Surroundings)
{
	CatchUpWithClock();
	Pastime.Surroundings = Surroundings;
}

int64 UMurimCultivationSubsystem::BeginSustainedArtPerSecond(EMurimCultivationPath Path, double DrainPerSecond)
{
	const UMurimTimeWeatherSubsystem* TimeWeather = Clock.Get();
	if (!TimeWeather)
	{
		return 0;
	}
	const FMurimClockConfig& ClockConfig = TimeWeather->GetClockModel().GetConfig();
	const double SecondsPerHour = ClockConfig.BaseTickSeconds * ClockConfig.TicksPerGameHour;
	return GetModel().BeginSustainedArt(Path, DrainPerSecond * SecondsPerHour);
}

bool UMurimCultivationSubsystem::SaveToSlot(const FString& SlotName)
{
	UMurimCultivationSaveGame* Save = NewObject<UMurimCultivationSaveGame>();
	Save->Write(GetModel().GetState());
	return Save->WriteToSlot(SlotName);
}

bool UMurimCultivationSubsystem::LoadFromSlot(const FString& SlotName)
{
	const UMurimCultivationSaveGame* Save = UMurimCultivationSaveGame::ReadFromSlot(SlotName);
	FMurimCultivationState State;
	// GetModel moves the count up to now, so the restored state gains nothing from before the load.
	if (!Save || !Save->Read(State) || !GetModel().RestoreState(State))
	{
		return false;
	}
	SetActivity(EMurimCultivationActivity::Lull);
	return true;
}

void UMurimCultivationSubsystem::CatchUpWithClock()
{
	// Every reset of the clock is broadcast at once, while it stands at zero, so none can hide behind later ticks.
	if (const UMurimTimeWeatherSubsystem* TimeWeather = Clock.Get())
	{
		const FMurimClockModel& ClockModel = TimeWeather->GetClockModel();
		const uint64 Ticks = ClockModel.GetTotalTicks();
		if (Ticks > CountedTicks)
		{
			Pastime.Hours = static_cast<double>(Ticks - CountedTicks) / ClockModel.GetConfig().TicksPerGameHour;
			Model.AdvanceTime(Pastime);
		}
		CountedTicks = Ticks;
	}
}
