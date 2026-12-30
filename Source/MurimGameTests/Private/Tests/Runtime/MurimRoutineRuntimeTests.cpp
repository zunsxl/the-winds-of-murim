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
#include "Policies/CondensedJsonPrintPolicy.h"
#include "Residents/MurimRoutineData.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"

/** The days of the 250 residents as the game reads them (v0.4.0). */
namespace MurimRoutineRuntime
{
constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                       EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;
constexpr int32 Districts = 6;
constexpr int32 Population = 250;
constexpr uint64 Seed = 20260101;
const TCHAR* const HauntsFile = TEXT("Haunts.json");
const FString TooLong = FString::ChrN(65, TEXT('x'));

FString FileOf(int32 District)
{
	return FString::Printf(TEXT("Residents_D%d.json"), District);
}

/** Six small files and the haunts that are gone again after the test. */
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
			Write(FileOf(District),
			      TEXT("{\"schemaVersion\":1,\"rows\":[") + FString::Join(Mine, TEXT(",")) + TEXT("]}"));
		}
		// The well is the only haunt. The other rows have no usable id.
		Write(HauntsFile,
		      TEXT("{\"schemaVersion\":1,\"rows\":[{\"id\":\"Well\"},{\"id\":5},{\"name\":\"Inn\"},7,{\"id\":\"") +
		          TooLong + TEXT("\"}]}"));
	}
	~FTempFolder()
	{
		IFileManager::Get().DeleteDirectory(*Path, false, true);
	}
	void Write(const FString& File, const FString& Text) const
	{
		FFileHelper::SaveStringToFile(Text, *(Path / File));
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

FString PlacesOf(const TArray<FMurimResidentRoutine>& People, int32 Id)
{
	const FMurimResidentRoutine* const Person =
	    People.FindByPredicate([Id](const FMurimResidentRoutine& R) { return R.ResidentId == Id; });
	return Person ? PlacesText(*Person) : FString();
}

bool AreSame(const FMurimResidentWhereabouts& A, const FMurimResidentWhereabouts& B)
{
	return A.PlaceId == B.PlaceId && A.Day == B.Day && A.Stop.Part == B.Stop.Part && A.Stop.Option == B.Stop.Option &&
	       A.Stop.LeaveTick == B.Stop.LeaveTick;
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

/** The shipped files in a folder of their own, where one record at a time can be broken. */
struct FShippedCopy
{
	/** Who names an entry in their day. Unfit means that somebody could lose the day without it. */
	struct FUse
	{
		TSet<int32> Visitors;
		bool bUnfit = false;
	};

	FTempFolder Folder{{}};
	TMap<FString, FString> Texts;
	TMap<FString, FUse> Uses;

	FShippedCopy()
	{
		TArray<FString> Files = {HauntsFile};
		for (int32 District = 1; District <= Districts; ++District)
		{
			Files.Add(FileOf(District));
		}
		for (const FString& File : Files)
		{
			FString& Text = Texts.Add(File);
			FFileHelper::LoadFileToString(Text,
			                              *UMurimConfigFileLoader::ResolveDataFilePath(TEXT("Population") / File));
			Folder.Write(File, Text);
			ForEachRow(Parse(Text), [this](FJsonObject& Row) { NoteUses(Row); });
		}
	}

	static TSharedPtr<FJsonObject> Parse(const FString& Text)
	{
		TSharedPtr<FJsonObject> Root;
		FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root);
		return Root;
	}

	static void ForEachRow(const TSharedPtr<FJsonObject>& Root, TFunctionRef<void(FJsonObject&)> Do)
	{
		const TArray<TSharedPtr<FJsonValue>>* Rows = nullptr;
		if (Root.IsValid() && Root->TryGetArrayField(TEXT("rows"), Rows))
		{
			for (const TSharedPtr<FJsonValue>& Row : *Rows)
			{
				Do(*Row->AsObject());
			}
		}
	}

	void NoteUses(const FJsonObject& Row)
	{
		const TSharedPtr<FJsonObject>* Day = nullptr;
		if (!Row.TryGetObjectField(TEXT("day"), Day))
		{
			return;
		}
		const int32 Id = Row.GetIntegerField(TEXT("id"));
		for (const auto& Part : (*Day)->Values)
		{
			const TArray<TSharedPtr<FJsonValue>>& Entries = Part.Value->AsArray();
			for (const TSharedPtr<FJsonValue>& Entry : Entries)
			{
				FUse& Use = Uses.FindOrAdd(Entry->AsString());
				Use.bUnfit |= Use.Visitors.Contains(Id) || Entries.Num() == 1;
				Use.Visitors.Add(Id);
			}
		}
	}

	/** Loads with one field missing from every row that matches, then puts the file back. */
	void LoadWithout(const TCHAR* Field, TFunctionRef<bool(const FJsonObject&)> Matches,
	                 TArray<FMurimResidentRoutine>& OutPeople, const FMurimClockConfig& Clock) const
	{
		for (const TPair<FString, FString>& Text : Texts)
		{
			int32 Broken = 0;
			const TSharedPtr<FJsonObject> Root = Parse(Text.Value);
			ForEachRow(Root,
			           [&](FJsonObject& Row)
			           {
				           if (Matches(Row))
				           {
					           Row.RemoveField(Field);
					           ++Broken;
				           }
			           });
			if (Broken > 0)
			{
				FString Out;
				FJsonSerializer::Serialize(Root.ToSharedRef(),
				                           TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&Out));
				Folder.Write(Text.Key, Out);
			}
		}
		FMurimRoutineData::Load(OutPeople, Clock, Folder.Path);
		for (const TPair<FString, FString>& Text : Texts)
		{
			Folder.Write(Text.Key, Text.Value);
		}
	}
};
} // namespace MurimRoutineRuntime

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimRoutineDataTest, "MurimGame.Runtime.Routine.T_ENG_67_Data",
                                 MurimRoutineRuntime::Flags)
bool FMurimRoutineDataTest::RunTest(const FString&)
{
	using namespace MurimRoutineRuntime;
	const TArray<FString> Sound = {RowText(1, TEXT("Den"), 3), RowText(2, TEXT(""), 1), RowText(3, TEXT("Hall"), 1)};
	const FMurimClockConfig Clock;
	TArray<FMurimResidentRoutine> People;
	// The whole line, so that anything more in it is a fault too
	const auto Expect = [this](const FString& Warning, int32 Times = 1)
	{
		AddExpectedMessage(TEXT("Config 'Population': \\Q") + Warning + TEXT("\\E$"), ELogVerbosity::Warning,
		                   EAutomationExpectedMessageFlags::Contains, Times);
	};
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
	    {TEXT("\"Well\""), TEXT("\"Tavern\""),
	     TEXT("02 Song Meilan: dawn, Tavern is no place and is dropped; "
	          "02 Song Meilan: morning, Tavern is no place and is dropped; "
	          "02 Song Meilan: midday, Tavern is no place and is dropped; "
	          "02 Song Meilan: too few parts with an alternative")},
	    {TEXT("[\"Home\",\"@1\"]"), TEXT("[\"@99\"]"),
	     TEXT("02 Song Meilan: dusk, @99 is nobody and is dropped; 02 Song Meilan: dusk, no place")},
	    {TEXT("\"evening\":[\"Home\"]"), TEXT("\"evening\":[\"Tavern\",\"@99\"]"),
	     TEXT("02 Song Meilan: evening, Tavern is no place and is dropped; "
	          "02 Song Meilan: evening, @99 is nobody and is dropped; 02 Song Meilan: evening, no place")},
	    {TEXT("\"@1\""), TEXT("\"@2\""), TEXT("02 Song Meilan: dusk, a place is listed twice")},
	    {TEXT("\"evening\""), TEXT("\"supper\""), TEXT("02 Song Meilan: evening")},
	    {TEXT("[\"Bed\"]"), TEXT("\"Bed\""), TEXT("02 Song Meilan: night")},
	    {TEXT("\"day\""), TEXT("\"days\""), TEXT("02 Song Meilan: day")},
	    {TEXT("\"bed\""), TEXT("\"beds\""), TEXT("02 Song Meilan: bed")},
	    {TEXT("\"id\":2"), TEXT("\"id\":\"2\""), TEXT("00 Song Meilan: id")},
	    {TEXT("\"Song Meilan\""), TEXT("7"), TEXT("02 : name")},
	    {TEXT("\"Lot2\""), TEXT("true"), TEXT("02 Song Meilan: household")},
	    {TEXT("Meilan\",\"household\":\"Lot2\",\"bed\":\"Lot2_B1\""), TEXT("Mei\",\"household\":\"Lot2\",\"bed\":7"),
	     TEXT("02 Song Mei: bed")},
	    {TEXT("\"Quay\""), TEXT("false"), TEXT("02 Song Meilan: workplace")},
	    {TEXT("\"room\":\"\""), TEXT("\"room\":7"), TEXT("02 Song Meilan: room")},
	    {TEXT("\"dawn\":[\"Home\",\"Well\"]"), TEXT("\"dawn\":[\"Home\",5]"), TEXT("02 Song Meilan: dawn")},
	    {TEXT("\"morning\":[\"Work\",\"Well\"]"), TEXT("\"morning\":[true,\"Well\"]"), TEXT("02 Song Meilan: morning")},
	};
	for (const FRowCase& Case : Rows)
	{
		Expect(FString(TEXT("2 of 3 residents have a day. ")) + Case.Warning);
		TArray<FString> Broken = Sound;
		Broken[1] = Sound[1].Replace(Case.From, Case.To);
		const FTempFolder Folder(Broken);
		TestTrue(FString::Printf(TEXT("T-ENG-67 \"%s\" costs one person the day"), Case.Warning),
		         FMurimRoutineData::Load(People, Clock, Folder.Path) && People.Num() == 2);
	}

	// The second and the third visit the first at dusk. They only miss the visit when it leads nowhere.
	struct FVisitCase
	{
		FString Dusk; // Of the second, who is left with "Home" alone
		FString From; // In the row of the first
		FString To;
		int32 Left;
		FString Warning;
	};
	const FString Lost = TEXT("02 Song Meilan: dusk, @1 is nobody and is dropped; "
	                          "03 Song Meilan: dusk, @1 is nobody and is dropped; ");
	const FVisitCase Visits[] = {
	    {TEXT("[\"Home\",\"@99\"]"), TEXT("Den"), TEXT("Den"), 3,
	     TEXT("02 Song Meilan: dusk, @99 is nobody and is dropped")},
	    {TEXT("[\"Home\",\"Tavern\"]"), TEXT("Den"), TEXT("Den"), 3,
	     TEXT("02 Song Meilan: dusk, Tavern is no place and is dropped")},
	    {TEXT("[\"Home\",\"5\"]"), TEXT("Den"), TEXT("Den"), 3,
	     TEXT("02 Song Meilan: dusk, 5 is no place and is dropped")},
	    {TEXT("[\"Home\",\"@97\",\"@97\"]"), TEXT("Den"), TEXT("Den"), 3,
	     TEXT("02 Song Meilan: dusk, @97 is nobody and is dropped")},
	    {TEXT("[\"@98\",\"Home\"]"), TEXT("Den"), TEXT("Den"), 3,
	     TEXT("02 Song Meilan: dusk, @98 is nobody and is dropped")},
	    {TEXT("[\"Inn\",\"Home\"]"), TEXT("Den"), TEXT("Den"), 3,
	     TEXT("02 Song Meilan: dusk, Inn is no place and is dropped")},
	    {TEXT("[\"Home\",\"@1\"]"), TEXT("\"household\""), TEXT("\"house\""), 2,
	     Lost + TEXT("01 Song Meilan: household")},
	    {TEXT("[\"Home\",\"@1\"]"), TEXT("\"household\":\"Lot1\""), TEXT("\"household\":\"\""), 2,
	     Lost + TEXT("01 Song Meilan: household")},
	    {TEXT("[\"@1\",\"Home\"]"), TEXT("\"bed\""), TEXT("\"beds\""), 2, Lost + TEXT("01 Song Meilan: bed")},
	    {TEXT("[\"Home\",\"@1\"]"), TEXT("\"day\""), TEXT("\"days\""), 2, Lost + TEXT("01 Song Meilan: day")},
	    {TEXT("[\"Home\",\"@1\"]"), TEXT("\"afternoon\":[\"Work\"]"), TEXT("\"afternoon\":[]"), 2,
	     Lost + TEXT("01 Song Meilan: afternoon, no place")},
	    {TEXT("[\"Home\",\"@1\"]"), TEXT("\"Well\""), TEXT("\"Tavern\""), 2,
	     TEXT("01 Song Meilan: dawn, Tavern is no place and is dropped; 01 Song Meilan: morning, Tavern is no place "
	          "and is dropped; 01 Song Meilan: midday, Tavern is no place and is dropped; 02 Song Meilan: dusk, @1 is "
	          "nobody and is dropped; 03 Song Meilan: dusk, @1 is nobody and is dropped; 01 Song Meilan: too few parts "
	          "with an alternative")},
	    {TEXT("[\"Home\",\"@0\"]"), TEXT("\"id\":1"), TEXT("\"id\":\"1\""), 2,
	     TEXT("02 Song Meilan: dusk, @0 is nobody and is dropped; 03 Song Meilan: dusk, @1 is nobody and is dropped; "
	          "00 Song Meilan: id")},
	    {TEXT("[\"Home\",\"@0\"]"), TEXT("\"id\":1"), TEXT("\"id\":0"), 2,
	     TEXT("02 Song Meilan: dusk, @0 is nobody and is dropped; 03 Song Meilan: dusk, @1 is nobody and is dropped; "
	          "00 Song Meilan: id")},
	    {TEXT("[\"Home\",\"@1\"]"), TEXT("\"household\":\"Lot1\""), TEXT("\"household\":\"") + TooLong + TEXT("\""), 2,
	     Lost + TEXT("01 Song Meilan: household")},
	    {TEXT("[\"Home\",\"") + TooLong + TEXT("\"]"), TEXT("Den"), TEXT("Den"), 3,
	     TEXT("02 Song Meilan: dusk, ") + TooLong + TEXT(" is no place and is dropped")},
	};
	TMap<FString, int32> Expected;
	for (const FVisitCase& Case : Visits)
	{
		++Expected.FindOrAdd(FString::Printf(TEXT("%d of 3 residents have a day. %s"), Case.Left, *Case.Warning));
	}
	for (const TPair<FString, int32>& Line : Expected)
	{
		Expect(Line.Key, Line.Value);
	}
	for (const FVisitCase& Case : Visits)
	{
		TArray<FString> Broken = Sound;
		Broken[0] = Sound[0].Replace(*Case.From, *Case.To);
		Broken[1] = Sound[1].Replace(TEXT("[\"Home\",\"@1\"]"), *Case.Dusk);
		const FTempFolder Folder(Broken);
		TestTrue(FString::Printf(TEXT("T-ENG-67 \"%s\" leaves %d"), *Case.Warning, Case.Left),
		         FMurimRoutineData::Load(People, Clock, Folder.Path) && People.Num() == Case.Left);
		TestEqual(TEXT("T-ENG-67 and the visitor keeps the rest of the day"), PlacesOf(People, 2),
		          FString(TEXT("Lot2 Well, Quay Well, Well Lot2 Quay, Quay, Lot2, Lot2, Lot2_B1")));
	}
	{
		// The third is broken. The first has no part to spare and is lost with them, so the second visits nobody
		Expect(TEXT("1 of 3 residents have a day. 01 Song Meilan: dusk, @3 is nobody and is dropped; "
		            "02 Song Meilan: dusk, @1 is nobody and is dropped; "
		            "01 Song Meilan: too few parts with an alternative; 03 Song Meilan: bed"));
		TArray<FString> Chain = Sound;
		Chain[0].ReplaceInline(TEXT("\"dawn\":[\"Home\",\"Well\"]"), TEXT("\"dawn\":[\"Home\"]"));
		Chain[2].ReplaceInline(TEXT("\"bed\""), TEXT("\"beds\""));
		const FTempFolder Folder(Chain);
		TestTrue(TEXT("T-ENG-67 a loss goes on along a chain of visits"),
		         FMurimRoutineData::Load(People, Clock, Folder.Path) && People.Num() == 1);
		TestEqual(TEXT("T-ENG-67 and ends with whoever can spare one"), PlacesOf(People, 2),
		          FString(TEXT("Lot2 Well, Quay Well, Well Lot2 Quay, Quay, Lot2, Lot2, Lot2_B1")));
	}

	{
		// Both are refused at once. Neither visit is possible after that, but this is not what was wrong.
		Expect(TEXT("1 of 3 residents have a day. 03 Song Meilan: dusk, @1 is nobody and is dropped; "
		            "01 Song Meilan: dusk, a place is listed twice; 02 Song Meilan: dusk, a place is listed twice"));
		TArray<FString> Housemates = Sound;
		Housemates[0].ReplaceInline(TEXT("@3"), TEXT("@2"));
		Housemates[1].ReplaceInline(TEXT("\"Lot2\""), TEXT("\"Lot1\""));
		const FTempFolder Folder(Housemates);
		TestTrue(TEXT("T-ENG-67 nobody visits their own household"),
		         FMurimRoutineData::Load(People, Clock, Folder.Path) && People.Num() == 1);

		// With the first out of the way there is no visit that could cost the second the day
		Expect(TEXT("2 of 3 residents have a day. ") + Lost + TEXT("01 Song Mei: bed"));
		Housemates[0].ReplaceInline(TEXT("\"bed\""), TEXT("\"beds\""));
		Housemates[0].ReplaceInline(TEXT("Meilan"), TEXT("Mei"));
		const FTempFolder WithoutFirst(Housemates);
		TestTrue(TEXT("T-ENG-67 a broken housemate costs nobody else the day"),
		         FMurimRoutineData::Load(People, Clock, WithoutFirst.Path) && People.Num() == 2);
	}

	// The number 1 comes twice, the second time from another household and with an entry that leads nowhere
	struct FTwiceCase
	{
		const TCHAR* From; // In the first of the two rows
		const TCHAR* To;
		const TCHAR* Warning;
		const TCHAR* Host; // Where the visitor goes
	};
	const FTwiceCase Twices[] = {
	    {TEXT("Den"), TEXT("Den"), TEXT("01 Song Meilan: listed twice"), TEXT("Lot1")},
	    {TEXT("\"household\""), TEXT("\"house\""),
	     TEXT("01 Song Meilan: dawn, Tavern is no place and is dropped; 01 Song Meilan: household"), TEXT("Lot9")},
	    {TEXT("\"bed\""), TEXT("\"beds\""),
	     TEXT("01 Song Meilan: dawn, Tavern is no place and is dropped; 01 Song Meilan: bed"), TEXT("Lot9")},
	    {TEXT("\"day\""), TEXT("\"days\""),
	     TEXT("01 Song Meilan: dawn, Tavern is no place and is dropped; 01 Song Meilan: day"), TEXT("Lot9")},
	    {TEXT("[\"Bed\"]"), TEXT("[]"),
	     TEXT("01 Song Meilan: dawn, Tavern is no place and is dropped; 01 Song Meilan: night, no place"),
	     TEXT("Lot9")},
	};
	for (const FTwiceCase& Case : Twices)
	{
		Expect(FString(TEXT("3 of 4 residents have a day. ")) + Case.Warning);
		TArray<FString> Twice = Sound;
		Twice[0] = Sound[0].Replace(Case.From, Case.To);
		Twice.Add(Sound[0]
		              .Replace(TEXT("\"Lot1\""), TEXT("\"Lot9\""))
		              .Replace(TEXT("\"dawn\":[\"Home\",\"Well\"]"), TEXT("\"dawn\":[\"Home\",\"Tavern\"]")));
		const FTempFolder Folder(Twice);
		TestTrue(TEXT("T-ENG-67 a number that comes twice costs only one of the rows"),
		         FMurimRoutineData::Load(People, Clock, Folder.Path) && People.Num() == 3);
		TestEqual(
		    TEXT("T-ENG-67 and the visitor goes to the first who has a day"), PlacesOf(People, 2),
		    FString::Printf(TEXT("Lot2 Well, Quay Well, Well Lot2 Quay, Quay, Lot2 %s, Lot2, Lot2_B1"), Case.Host));
	}
	{
		Expect(TEXT("no resident has a day. the clock has an hour, season or year without length"));
		FMurimClockConfig Stopped;
		Stopped.DaysPerSeason = 0;
		const FTempFolder Folder(Sound);
		TestTrue(TEXT("T-ENG-67 a clock without days leaves nobody"),
		         !FMurimRoutineData::Load(People, Stopped, Folder.Path) && People.IsEmpty());
	}
	{
		Expect(TEXT("0 of 0 residents have a day. the files hold no rows"));
		const FTempFolder Folder({});
		TestTrue(TEXT("T-ENG-67 files without rows leave nobody"),
		         !FMurimRoutineData::Load(People, Clock, Folder.Path) && People.IsEmpty());
	}

	{
		AddExpectedMessagePlain(TEXT("Config 'Haunts.json' failed validation (file missing)"), ELogVerbosity::Warning,
		                        EAutomationExpectedMessageFlags::Contains, 1);
		const FTempFolder Folder(Sound);
		IFileManager::Get().Delete(*(Folder.Path / HauntsFile));
		TestTrue(TEXT("T-ENG-67 without the haunts nobody has a day"),
		         !FMurimRoutineData::Load(People, Clock, Folder.Path) && People.IsEmpty());
	}

	const FString Files[] = {
	    TEXT("{\"schemaVersion\":1,\"rows\":["),
	    TEXT("{\"schemaVersion\":2,\"rows\":[]}"),
	    TEXT("{\"schemaVersion\":1}"),
	    TEXT("{\"schemaVersion\":1,\"rows\":[]}") + FString::ChrN(70000, TEXT(' ')),
	};
	for (const FString& File : {FileOf(4), FString(HauntsFile)})
	{
		AddExpectedMessagePlain(FString::Printf(TEXT("Config '%s' failed validation"), *File), ELogVerbosity::Warning,
		                        EAutomationExpectedMessageFlags::Contains, UE_ARRAY_COUNT(Files));
		for (const FString& Text : Files)
		{
			const FTempFolder Folder(Sound);
			Folder.Write(File, Text);
			TestTrue(TEXT("T-ENG-67 a broken file leaves nobody"),
			         !FMurimRoutineData::Load(People, Clock, Folder.Path) && People.IsEmpty());
		}
	}
	AddExpectedMessagePlain(TEXT("Config 'Residents_D1.json' failed validation (file missing)"), ELogVerbosity::Warning,
	                        EAutomationExpectedMessageFlags::Contains, 1);
	TestFalse(TEXT("T-ENG-67 so does a missing one"),
	          FMurimRoutineData::Load(People, Clock, FPaths::ProjectSavedDir() / TEXT("Automation/none")));
	TestEqual(TEXT("T-ENG-67 no fault gives a second warning"), ExecutionInfo.GetWarningTotal(), 0);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimRoutineOneFaultTest, "MurimGame.Runtime.Routine.T_ENG_67_OneFault",
                                 MurimRoutineRuntime::Flags)
bool FMurimRoutineOneFaultTest::RunTest(const FString&)
{
	using namespace MurimRoutineRuntime;
	constexpr int32 MostHosts = 6;
	const FMurimClockConfig Clock;
	const FShippedCopy Copy;
	TArray<FMurimResidentRoutine> Everybody;
	if (!TestTrue(TEXT("T-ENG-67 a copy of the shipped files loads for all"),
	              FMurimRoutineData::Load(Everybody, Clock, Copy.Folder.Path) && Everybody.Num() == Population))
	{
		return false;
	}

	// Hosts from all over the list, and the busiest haunt that everybody can do without
	TArray<FString> Hosts;
	FString Haunt;
	int32 Busiest = 0;
	for (const TPair<FString, FShippedCopy::FUse>& Use : Copy.Uses)
	{
		const bool bOwn = Use.Key == TEXT("Bed") || Use.Key == TEXT("Home") || Use.Key == TEXT("Work");
		if (bOwn || Use.Value.bUnfit)
		{
			continue;
		}
		if (Use.Key.StartsWith(TEXT("@")))
		{
			Hosts.Add(Use.Key);
		}
		else if (Use.Value.Visitors.Num() > Busiest)
		{
			Haunt = Use.Key;
			Busiest = Use.Value.Visitors.Num();
		}
	}
	const int32 Tried = FMath::Min(MostHosts, Hosts.Num());
	TestTrue(TEXT("T-ENG-67 somebody is visited"), Tried > 0);

	// Who is missing, and whose places are no longer the same
	TArray<FMurimResidentRoutine> People;
	const auto Compare = [&Everybody, &People](TSet<int32>& OutMissing, TSet<int32>& OutChanged)
	{
		for (const FMurimResidentRoutine& Person : Everybody)
		{
			const FString Now = PlacesOf(People, Person.ResidentId);
			if (Now.IsEmpty())
			{
				OutMissing.Add(Person.ResidentId);
			}
			else if (Now != PlacesText(Person))
			{
				OutChanged.Add(Person.ResidentId);
			}
		}
	};
	const auto AreEqual = [](const TSet<int32>& A, const TSet<int32>& B)
	{ return A.Num() == B.Num() && A.Includes(B); };
	if (Tried > 0)
	{
		AddExpectedMessagePlain(
		    FString::Printf(TEXT("Config 'Population': %d of %d residents have a day."), Population - 1, Population),
		    ELogVerbosity::Warning, EAutomationExpectedMessageFlags::Contains, Tried);
	}
	for (int32 Index = 0; Index < Tried; ++Index)
	{
		const FString& Host = Hosts[Index * Hosts.Num() / Tried];
		const int32 Id = FCString::Atoi(*Host.RightChop(1));
		Copy.LoadWithout(
		    TEXT("bed"),
		    [Id](const FJsonObject& Row)
		    {
			    int32 RowId = 0;
			    return Row.TryGetNumberField(TEXT("id"), RowId) && RowId == Id;
		    },
		    People, Clock);
		TSet<int32> Missing;
		TSet<int32> Changed;
		Compare(Missing, Changed);
		TestTrue(FString::Printf(TEXT("T-ENG-67 without a bed for %s only they have no day"), *Host),
		         AreEqual(Missing, TSet<int32>{Id}));
		TestTrue(TEXT("T-ENG-67 and only their visitors do something else"),
		         AreEqual(Changed, Copy.Uses[Host].Visitors));
	}
	if (Haunt.IsEmpty())
	{
		AddInfo(TEXT("T-ENG-67 there is no haunt that everybody could do without"));
		return !HasAnyErrors();
	}
	AddExpectedMessagePlain(
	    FString::Printf(TEXT("Config 'Population': %d of %d residents have a day."), Population, Population),
	    ELogVerbosity::Warning, EAutomationExpectedMessageFlags::Contains, 1);
	Copy.LoadWithout(
	    TEXT("id"),
	    [&Haunt](const FJsonObject& Row)
	    {
		    FString RowId;
		    return Row.TryGetStringField(TEXT("id"), RowId) && RowId == Haunt;
	    },
	    People, Clock);
	TSet<int32> Missing;
	TSet<int32> Changed;
	Compare(Missing, Changed);
	TestTrue(FString::Printf(TEXT("T-ENG-67 without %s everybody still has a day"), *Haunt), Missing.IsEmpty());
	TestTrue(TEXT("T-ENG-67 and only those who go there do something else"),
	         AreEqual(Changed, Copy.Uses[Haunt].Visitors));
	TestEqual(TEXT("T-ENG-67 nothing else is wrong with the shipped files"), ExecutionInfo.GetWarningTotal(), 0);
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

	TestEqual(TEXT("T-ENG-67 and nothing had to be left out"), ExecutionInfo.GetWarningTotal(), 0);

	// The first season, played at 20 Hz and looked at every ten game minutes, against a jump to the same moment. It
	// starts at the midnight before the game begins, because the first night belongs to day -1.
	const TMap<int32, FString> NightPlaces = ReadNightPlaces();
	const auto LookAtSeason = [&](FMurimClockConfig Clock)
	{
		const int32 NightTicks = 5 * Clock.TicksPerGameHour;
		const int32 LastTick =
		    FMath::Max(Clock.InitialTickInDay, NightTicks) + Clock.DaysPerSeason * Clock.TicksPerGameDay;
		const int32 LookEvery = FMath::Max(1, Clock.TicksPerGameHour / 6);
		const int32 LooksPerNight = FMath::DivideAndRoundUp(NightTicks, LookEvery);
		const FString Who = FString::Printf(TEXT("T-ENG-67 %d ticks an hour: "), Clock.TicksPerGameHour);
		Clock.InitialTickInDay = 0;
		FMurimClockModel Played(Clock);
		int32 Apart = 0;
		int32 Astray = 0;
		int32 Nights = 0;
		int32 FirstNight = 0;
		for (int32 Tick = 0; Tick <= LastTick; ++Tick)
		{
			if (Tick % Clock.TicksPerGameDay % LookEvery == 0)
			{
				FMurimClockModel Skipped(Clock);
				Skipped.AdvanceByTicks(static_cast<uint64>(Tick));
				const bool bNight = Played.GetTickInDay() < NightTicks;
				for (const FMurimResidentRoutine& Person : People)
				{
					const FMurimResidentWhereabouts Now = MurimResidentRoutineModel::Where(Seed, Person, Played);
					const FMurimResidentWhereabouts Then = MurimResidentRoutineModel::Where(Seed, Person, Skipped);
					Apart += !Now.PlaceId.IsEmpty() && AreSame(Now, Then) ? 0 : 1;
					Nights += bNight ? 1 : 0;
					FirstNight += bNight && Now.Day == -1 && Now.Stop.Part == EMurimDayPart::Night ? 1 : 0;
					Astray += bNight && Now.PlaceId != NightPlaces.FindRef(Person.ResidentId) ? 1 : 0;
				}
			}
			Played.Step(Clock.BaseTickSeconds);
		}
		TestEqual(Who + TEXT("played and skipped hours agree for everybody"), Apart, 0);
		TestEqual(Who + TEXT("the nights were looked at"), Nights,
		          Population * LooksPerNight * (Clock.DaysPerSeason + 1));
		TestEqual(Who + TEXT("the first of them too"), FirstNight, Population * LooksPerNight);
		TestEqual(Who + TEXT("from midnight to five all are in bed and the night shift at work"), Astray, 0);
	};
	LookAtSeason(Config);

	// An hour too short for a look every ten minutes
	FMurimClockConfig Coarse = Config;
	Coarse.TicksPerGameHour = 4;
	Coarse.TicksPerGameDay = 96;
	Coarse.InitialTickInDay = 32;
	Coarse.TitleTickInDay = 36;
	Coarse.DawnStartTick = 20;
	Coarse.DayStartTick = 28;
	Coarse.DuskStartTick = 72;
	Coarse.NightStartTick = 80;
	LookAtSeason(Coarse);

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
