#include "Cultivation/MurimCultivationSubsystem.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimStartupWorldGuard.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Cultivation/MurimCultivationSaveGame.h"
#include "Kismet/GameplayStatics.h"
#include "Serialization/MemoryReader.h"
#include "Serialization/ObjectAndNameAsStringProxyArchive.h"

namespace
{
constexpr int32 CultivationSaveUser = 0;

/**
 * The engine hands back whatever it could read from a file that was cut short, and the paths it missed would look
 * untrained. So a first reading checks that nothing is missing. The engine then checks what kind of save it is.
 */
const UMurimCultivationSaveGame* ReadCultivationSlot(const FString& SlotName)
{
	TArray<uint8> Bytes;
	if (!UGameplayStatics::LoadDataFromSlot(Bytes, SlotName, CultivationSaveUser))
	{
		return nullptr;
	}
	FMemoryReader Reader = UGameplayStatics::StripSaveGameHeader(Bytes);
	FObjectAndNameAsStringProxyArchive Archive(Reader, false);
	NewObject<UMurimCultivationSaveGame>()->Serialize(Archive);
	return Reader.IsError() ? nullptr : Cast<UMurimCultivationSaveGame>(UGameplayStatics::LoadGameFromMemory(Bytes));
}
} // namespace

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

void UMurimCultivationSubsystem::SetActivity(EMurimCultivationActivity Activity, EMurimCultivationPath TreatedPath)
{
	CatchUpWithClock();
	Pastime.Activity = Activity;
	Pastime.TreatedPath = TreatedPath;
}

bool UMurimCultivationSubsystem::SaveToSlot(const FString& SlotName)
{
	UMurimCultivationSaveGame* Save = NewObject<UMurimCultivationSaveGame>();
	Save->Write(GetModel().GetState());
	return UGameplayStatics::SaveGameToSlot(Save, SlotName, CultivationSaveUser);
}

bool UMurimCultivationSubsystem::LoadFromSlot(const FString& SlotName)
{
	const UMurimCultivationSaveGame* Save = ReadCultivationSlot(SlotName);
	FMurimCultivationState State;
	// GetModel moves the count up to now, so the restored state gains nothing from before the load.
	if (!Save || !Save->Read(State) || !GetModel().RestoreState(State))
	{
		return false;
	}
	Pastime = FMurimCultivationPastime{};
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
