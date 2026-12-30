#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Core/MurimConfigFileLoader.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "HAL/FileManager.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Guid.h"
#include "Misc/Paths.h"
#include "MurimClockModel.h"
#include "MurimResidentRoutineModel.h"
#include "Residents/MurimRoutineData.h"

/** The days of the 250 residents as the game reads them (v0.4.0). */
namespace MurimRoutineRuntime
{
constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                       EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;
constexpr int32 Districts = 6;
constexpr int32 Population = 250;
constexpr uint64 Seed = 20260101;

FString FileOf(int32 District)
{
	return FString::Printf(TEXT("Residents_D%d.json"), District);
}

/** Six small files that are gone again after the test. */
struct FTempFolder
{
	FString Path = FPaths::ProjectSavedDir() / TEXT("Automation") / (TEXT("Population_") + FGuid::NewGuid().ToString());

	/** All rows go into the first file but the last one, which goes into the sixth. */
	explicit FTempFolder(const TArray<FString>& Rows)
	{
		for (int32 District = 1; District <= Districts; ++District)
		{
			TArray<FString> Mine;
			for (int32 Row = 0; Row < Rows.Num(); ++Row)
			{
				if ((Row + 1 < Rows.Num() ? 1 : Districts) == District)
				{
					Mine.Add(Rows[Row]);
				}
			}
			Write(District, TEXT("{\"schemaVersion\":1,\"rows\":[") + FString::Join(Mine, TEXT(",")) + TEXT("]}"));
		}
	}
	~FTempFolder()
	{
		IFileManager::Get().DeleteDirectory(*Path, false, true);
	}
	void Write(int32 District, const FString& Text) const
	{
		FFileHelper::SaveStringToFile(Text, *(Path / FileOf(District)));
	}
};

/** Works in a room, or outdoors at Quay. Visits the home of Friend at dusk. */
FString RowText(int32 Id, const TCHAR* Room, int32 Friend)
{
	return FString::Printf(TEXT("{\"id\":%d,\"name\":\"Song Meilan\",\"household\":\"Lot%d\",\"bed\":\"Lot%d_B1\","
	                            "\"workplace\":\"Quay\",\"room\":\"%s\",\"day\":{\"dawn\":[\"Home\",\"Well\"],"
	                            "\"morning\":[\"Work\",\"Well\"],\"midday\":[\"Well\",\"Home\",\"Work\"],"
	                            "\"afternoon\":[\"Work\"],\"dusk\":[\"Home\",\"@%d\"],\"evening\":[\"Home\"],"
	                            "\"night\":[\"Bed\"]}}"),
	                       Id, Id, Id, Room, Friend);
}

FString PlacesText(const FMurimResidentRoutine& Routine)
{
	TArray<FString> Parts;
	for (const TArray<FString>& Places : Routine.Places)
	{
		Parts.Add(FString::Join(Places, TEXT(" ")));
	}
	return FString::Join(Parts, TEXT(", "));
}

/** Where somebody may be between midnight and dawn, read past the loader. */
TMap<int32, FString> ReadNightPlaces()
{
	TMap<int32, FString> Out;
	for (int32 District = 1; District <= Districts; ++District)
	{
		TSharedPtr<FJsonObject> Root;
		FString Fault;
		const TArray<TSharedPtr<FJsonValue>>* Rows = nullptr;
		const FString Path = UMurimConfigFileLoader::ResolveDataFilePath(TEXT("Population") / FileOf(District));
		if (!UMurimConfigFileLoader::LoadBoundedJsonFromDisk(Path, FileOf(District), Root, Fault) ||
		    !Root->TryGetArrayField(TEXT("rows"), Rows))
		{
			continue;
		}
		for (const TSharedPtr<FJsonValue>& Value : *Rows)
		{
			const FJsonObject& Row = *Value->AsObject();
			const FString Room = Row.GetStringField(TEXT("room"));
			const FString Post = Room.IsEmpty() ? Row.GetStringField(TEXT("workplace")) : Room;
			const bool bWakes = Row.GetStringField(TEXT("shift")) == TEXT("Night");
			Out.Add(Row.GetIntegerField(TEXT("id")), bWakes ? Post : Row.GetStringField(TEXT("bed")));
		}
	}
	return Out;
}
} // namespace MurimRoutineRuntime

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimRoutineDataTest, "MurimGame.Runtime.Routine.T_ENG_67_Data",
                                 MurimRoutineRuntime::Flags)
bool FMurimRoutineDataTest::RunTest(const FString&)
{
	using namespace MurimRoutineRuntime;
	const TArray<FString> Sound = {RowText(1, TEXT("Den"), 3), RowText(2, TEXT(""), 1), RowText(3, TEXT("Hall"), 1)};
	const FMurimClockConfig Clock;
	TArray<FMurimResidentRoutine> People;
	{
		const FTempFolder Folder(Sound);
		TestTrue(TEXT("T-ENG-67 three rows in two files load"),
		         FMurimRoutineData::Load(People, Clock, Folder.Path) && People.Num() == 3);
	}
	if (People.Num() == 3)
	{
		TestEqual(TEXT("T-ENG-67 every entry becomes a place, a friend in another file too"), PlacesText(People[0]),
		          FString(TEXT("Lot1 Well, Den Well, Well Lot1 Den, Den, Lot1 Lot3, Lot1, Lot1_B1")));
		TestEqual(TEXT("T-ENG-67 work without a room is the workplace"), PlacesText(People[1]),
		          FString(TEXT("Lot2 Well, Quay Well, Well Lot2 Quay, Quay, Lot2 Lot1, Lot2, Lot2_B1")));
	}

	struct FRowCase
	{
		const TCHAR* From;
		const TCHAR* To;
		const TCHAR* Warning;
	};
	const FRowCase Rows[] = {
	    {TEXT("\"@1\""), TEXT("\"@99\""), TEXT("02 Song Meilan: @99 is nobody")},
	    {TEXT("\"@1\""), TEXT("\"@2\""), TEXT("02 Song Meilan: dusk, a place is listed twice")},
	    {TEXT("\"evening\""), TEXT("\"supper\""), TEXT("02 Song Meilan: evening")},
	    {TEXT("[\"Bed\"]"), TEXT("\"Bed\""), TEXT("02 Song Meilan: night")},
	    {TEXT("\"day\""), TEXT("\"days\""), TEXT("02 Song Meilan: day")},
	    {TEXT("\"bed\""), TEXT("\"beds\""), TEXT("02 Song Meilan: bed")},
	    {TEXT("\"id\":2"), TEXT("\"id\":\"2\""), TEXT("00 Song Meilan: id")},
	};
	for (const FRowCase& Case : Rows)
	{
		AddExpectedMessagePlain(FString(TEXT("Config 'Population': 2 of 3 residents have a day. ")) + Case.Warning,
		                        ELogVerbosity::Warning, EAutomationExpectedMessageFlags::Contains, 1);
		TArray<FString> Broken = Sound;
		Broken[1] = Sound[1].Replace(Case.From, Case.To);
		const FTempFolder Folder(Broken);
		TestTrue(FString::Printf(TEXT("T-ENG-67 \"%s\" costs one person the day"), Case.Warning),
		         FMurimRoutineData::Load(People, Clock, Folder.Path) && People.Num() == 2);
	}

	const FString Files[] = {
	    TEXT("{\"schemaVersion\":1,\"rows\":["),
	    TEXT("{\"schemaVersion\":2,\"rows\":[]}"),
	    TEXT("{\"schemaVersion\":1}"),
	    TEXT("{\"schemaVersion\":1,\"rows\":[]}") + FString::ChrN(70000, TEXT(' ')),
	};
	AddExpectedMessagePlain(TEXT("Config 'Residents_D4.json' failed validation"), ELogVerbosity::Warning,
	                        EAutomationExpectedMessageFlags::Contains, UE_ARRAY_COUNT(Files));
	for (const FString& Text : Files)
	{
		const FTempFolder Folder(Sound);
		Folder.Write(4, Text);
		TestTrue(TEXT("T-ENG-67 a broken file leaves nobody"),
		         !FMurimRoutineData::Load(People, Clock, Folder.Path) && People.IsEmpty());
	}
	AddExpectedMessagePlain(TEXT("Config 'Residents_D1.json' failed validation (file missing)"), ELogVerbosity::Warning,
	                        EAutomationExpectedMessageFlags::Contains, 1);
	TestFalse(TEXT("T-ENG-67 so does a missing one"),
	          FMurimRoutineData::Load(People, Clock, FPaths::ProjectSavedDir() / TEXT("Automation/none")));
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimRoutineResidentsTest, "MurimGame.Runtime.Routine.T_ENG_67_Residents",
                                 MurimRoutineRuntime::Flags)
bool FMurimRoutineResidentsTest::RunTest(const FString&)
{
	using namespace MurimRoutineRuntime;
	FMurimClockConfig Config;
	TArray<FMurimResidentRoutine> People;
	const bool bLoaded = UMurimConfigFileLoader::LoadClockConfig(Config) && FMurimRoutineData::Load(People, Config);
	if (!TestTrue(FString::Printf(TEXT("T-ENG-67 %d of 250 have a day"), People.Num()),
	              bLoaded && People.Num() == Population))
	{
		return false;
	}

	// The first season, played at 20 Hz and looked at every ten game minutes, against a jump to the same moment
	const TMap<int32, FString> NightPlaces = ReadNightPlaces();
	const int32 LookEvery = Config.TicksPerGameHour / 6;
	FMurimClockModel Played(Config);
	int32 Apart = 0;
	int32 Astray = 0;
	int32 Nights = 0;
	for (int32 Tick = 0; Tick <= Config.DaysPerSeason * Config.TicksPerGameDay; ++Tick)
	{
		if (Tick % LookEvery == 0)
		{
			FMurimClockModel Skipped(Config);
			Skipped.AdvanceByTicks(static_cast<uint64>(Tick));
			const bool bNight = Played.GetTickInDay() < 5 * Config.TicksPerGameHour;
			for (const FMurimResidentRoutine& Person : People)
			{
				const FMurimResidentWhereabouts Now = MurimResidentRoutineModel::Where(Seed, Person, Played);
				const FMurimResidentWhereabouts Then = MurimResidentRoutineModel::Where(Seed, Person, Skipped);
				Apart += !Now.PlaceId.IsEmpty() && Now.PlaceId == Then.PlaceId && Now.Day == Then.Day ? 0 : 1;
				Nights += bNight ? 1 : 0;
				Astray += bNight && Now.PlaceId != NightPlaces.FindRef(Person.ResidentId) ? 1 : 0;
			}
		}
		Played.Step(Config.BaseTickSeconds);
	}
	TestEqual(TEXT("T-ENG-67 played and skipped hours agree for everybody"), Apart, 0);
	TestEqual(TEXT("T-ENG-67 the night was looked at"), Nights, Population * 30 * Config.DaysPerSeason);
	TestEqual(TEXT("T-ENG-67 from midnight to five all are in bed and the night shift at work"), Astray, 0);

	int32 Repeats = 0;
	int32 Changes = 0;
	const int32 Days = Config.DaysPerSeason * Config.SeasonsPerYear;
	for (const FMurimResidentRoutine& Person : People)
	{
		TSet<FString> Seen;
		for (int32 Day = 0; Day < Days; ++Day)
		{
			const FMurimResidentDay Plan = MurimResidentRoutineModel::PlanDay(Seed, Person, Day, Config);
			FString Places = FString::FromInt(Day / Config.DaysPerSeason);
			for (int32 Part = 0; Part < MurimDayParts; ++Part)
			{
				Places += TEXT(" ") + Person.Places[Part][Plan.Stops[Part].Option];
				Changes += Plan.Stops[Part].Option > 0 ? 1 : 0;
			}
			Seen.Add(Places);
		}
		Repeats += Days - Seen.Num();
	}
	const double Share = static_cast<double>(Changes) / (Population * Days * MurimDayParts);
	TestEqual(TEXT("T-ENG-67 nobody lives two identical days in a season of the first year"), Repeats, 0);
	TestTrue(FString::Printf(TEXT("T-ENG-67 %.4f of the stops change"), Share), FMath::Abs(Share - 0.25) < 0.01);
	return !HasAnyErrors();
}

#endif
