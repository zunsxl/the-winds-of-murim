#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Core/MurimConfigFileLoader.h"
#include "HAL/FileManager.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Guid.h"
#include "Misc/Paths.h"
#include "Residents/MurimFootpathData.h"

namespace MurimFootpathFiles
{
constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                       EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

// One link and one place on page zero refer forward to page one. Its fixed hash also checks the raw UTF-8 bytes.
const TCHAR* const First =
    TEXT(R"({"schemaVersion":1,"page":0,"points":[[0,0,0],[25.5,0,0]],)"
         R"("links":[[0,1],[1,2,"D1-01_Door_01"]],"places":[["D1.shop",0],["D2/cart",3]],"obstacles":[]})");
const TCHAR* const Second = TEXT(R"({"schemaVersion":1,"page":1,"points":[[50,0,0],[450,0,18]],)"
                                 R"("links":[[2,3,"cart"]],"places":[],"obstacles":[[0,350,0,32,96,80,-30]]})");

FString Manifest(const FString& LastPage, int32 Places = 2)
{
	const FTCHARToUTF8 Utf8(*LastPage);
	const TConstArrayView<uint8> Bytes(reinterpret_cast<const uint8*>(Utf8.Get()), Utf8.Length());
	const FString Hash = UMurimConfigFileLoader::PageSha256(Bytes);
	return FString::Printf(
	    TEXT(
	        R"({"schemaVersion":1,"pointCount":4,"linkCount":3,"placeCount":%d,"obstacleCount":1,)"
	        R"("cartWay":[[250,-400,0],[250,400,0]],"pages":["dcb7ed4f36e38716cd8ca7b4e20ab165a83cc1521405e722e9de5f9e3c04dfb8","%s"]})"),
	    Places, *Hash);
}

struct FFootpathFolder
{
	FString Path = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Automation"), FGuid::NewGuid().ToString());

	~FFootpathFolder()
	{
		IFileManager::Get().DeleteDirectory(*Path, false, true);
	}

	bool Write(const TCHAR* Name, const FString& Text) const
	{
		return FFileHelper::SaveStringToFile(Text, *FPaths::Combine(Path, Name),
		                                     FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	}

	bool WriteLastPage(const FString& Page, int32 Places = 2) const
	{
		return Write(TEXT("001.json"), Page) && Write(TEXT("Index.json"), Manifest(Page, Places));
	}
};
} // namespace MurimFootpathFiles

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimFootpathDataTest, "MurimGame.Runtime.Residents.T_ENG_69_Footpaths",
                                 MurimFootpathFiles::Flags)
bool FMurimFootpathDataTest::RunTest(const FString&)
{
	using namespace MurimFootpathFiles;
	const FFootpathFolder Folder;
	FMurimFootpaths Paths;
	const FString FullPage = FString(Second) + FString::ChrN(65536 - FCString::Strlen(Second), TEXT(' '));
	if (!TestTrue(TEXT("T-ENG-69 loads through the 64 KiB limit"), Folder.Write(TEXT("000.json"), First) &&
	                                                                   Folder.WriteLastPage(FullPage) &&
	                                                                   FMurimFootpathData::Load(Paths, Folder.Path)))
	{
		return false;
	}
	TArray<int32> Links;
	TestTrue(TEXT("forward references across pages"), Paths.GetPlaces().FindRef(TEXT("D2/cart")) == 3 &&
	                                                      Paths.FindPath(0, 3, Links) &&
	                                                      Links == TArray<int32>{0, 1, 2});
	TestEqual(TEXT("fractional centimetres preserved"), Paths.GetPoints()[1].X, 25.5);
	TestEqual(TEXT("door ID retained"), Paths.GetLinks()[1].DoorId, FString(TEXT("D1-01_Door_01")));
	TestFalse(TEXT("a hanging prop blocks a free join"), Paths.AllowsWalk({0, 0, 0}, {0, 480, 0}));
	TestTrue(TEXT("crossing has no door"), Paths.GetLinks()[2].bCartCrossing && Paths.GetLinks()[2].DoorId.IsEmpty());

	AddExpectedMessagePlain(TEXT("Config 'Footpaths'"), ELogVerbosity::Warning,
	                        EAutomationExpectedMessageFlags::Contains, 3);
	TestTrue(TEXT("same JSON with different bytes fails its hash"),
	         Folder.Write(TEXT("001.json"), Second) && !FMurimFootpathData::Load(Paths, Folder.Path));
	TestTrue(TEXT("no partial or stale network"), Paths.GetPoints().IsEmpty() && Paths.GetPlaces().IsEmpty());
	TestTrue(TEXT("oversize page"),
	         Folder.Write(TEXT("001.json"), FullPage + TEXT(" ")) && !FMurimFootpathData::Load(Paths, Folder.Path));
	TestTrue(TEXT("missing page"), IFileManager::Get().Delete(*FPaths::Combine(Folder.Path, TEXT("001.json"))) &&
	                                   !FMurimFootpathData::Load(Paths, Folder.Path));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimFootpathIndexTest, "MurimGame.Runtime.Residents.T_ENG_69_FootpathIndex",
                                 MurimFootpathFiles::Flags)
bool FMurimFootpathIndexTest::RunTest(const FString&)
{
	using namespace MurimFootpathFiles;
	const FFootpathFolder Folder;
	const FString Sound = Manifest(Second);
	const FString Cases[] = {
	    TEXT("{"),
	    Sound + FString::ChrN(65536, TEXT(' ')),
	    Sound.Replace(TEXT("Version\":1"), TEXT("Version\":2")),
	    Sound.Replace(TEXT("Count\":4"), TEXT("Count\":5")),
	    Sound.Replace(TEXT("Count\":3"), TEXT("Count\":4")),
	    Sound.Replace(TEXT("Count\":2"), TEXT("Count\":1")),
	    Sound.Replace(TEXT("Count\":4"), TEXT("Count\":4.5")),
	    Sound.Replace(TEXT("Count\":4"), TEXT("Count\":\"4\"")),
	    Sound.Replace(TEXT("dcb7ed4f"), TEXT("DCB7ED4F"), ESearchCase::CaseSensitive),
	    Sound.Replace(TEXT("dcb7ed4f"), TEXT("")),
	    Sound.Replace(TEXT("obstacleCount"), TEXT("unknown")),
	    Sound.Replace(TEXT("obstacleCount\":1"), TEXT("obstacleCount\":2")),
	    Sound.Replace(TEXT("obstacleCount\":1"), TEXT("obstacleCount\":32769")),
	    Sound.Replace(TEXT("cartWay"), TEXT("missing")),
	    Sound.Replace(TEXT("250,-400"), TEXT("250,400")),
	    Sound.Replace(TEXT("250,400"), TEXT("900,-390")),
	};
	TestTrue(TEXT("T-ENG-69 valid pages"),
	         Folder.Write(TEXT("000.json"), First) && Folder.Write(TEXT("001.json"), Second));
	AddExpectedMessagePlain(TEXT("Config 'Footpaths'"), ELogVerbosity::Warning,
	                        EAutomationExpectedMessageFlags::Contains, UE_ARRAY_COUNT(Cases));
	for (int32 I = 0; I < UE_ARRAY_COUNT(Cases); ++I)
	{
		FMurimFootpaths Paths;
		TestTrue(FString::Printf(TEXT("reject index %d"), I),
		         Folder.Write(TEXT("Index.json"), Cases[I]) && !FMurimFootpathData::Load(Paths, Folder.Path));
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimFootpathPageTest, "MurimGame.Runtime.Residents.T_ENG_69_FootpathPages",
                                 MurimFootpathFiles::Flags)
bool FMurimFootpathPageTest::RunTest(const FString&)
{
	using namespace MurimFootpathFiles;
	const FFootpathFolder Folder;
	const FString Input = Second;
	const FString Cases[] = {
	    Input.Replace(TEXT("obstacles"), TEXT("unknown")),
	    Input.Replace(TEXT("32,96"), TEXT("32")),
	    Input.Replace(TEXT("32,96"), TEXT("32,-1")),
	    Input.Replace(TEXT("0,350"), TEXT("0,0")),
	    Input.Replace(TEXT("80,-30"), TEXT("80,181")),
	    Input.Replace(TEXT("page\":1"), TEXT("page\":2")),
	    Input.Replace(TEXT("Version\":1"), TEXT("Version\":2")),
	    Input.Replace(TEXT(",\"places\":[]"), TEXT("")),
	    Input.Replace(TEXT("[50,"), TEXT("[\"50\",")),
	    Input.Replace(TEXT("[450,0,18]"), TEXT("[450,0]")),
	    Input.Replace(TEXT("[2,3,"), TEXT("[2.5,3,")),
	    Input.Replace(TEXT("[2,3,"), TEXT("[2,4,")),
	    Input.Replace(TEXT("\"cart\""), TEXT("true")),
	    Input.Replace(TEXT("[2,3,\"cart\"]"), TEXT("[2,0]")),
	};
	TestTrue(TEXT("T-ENG-69 valid first page"), Folder.Write(TEXT("000.json"), First));
	AddExpectedMessagePlain(TEXT("Config 'Footpaths'"), ELogVerbosity::Warning,
	                        EAutomationExpectedMessageFlags::Contains, UE_ARRAY_COUNT(Cases) + 1);
	FMurimFootpaths Paths;
	for (int32 I = 0; I < UE_ARRAY_COUNT(Cases); ++I)
	{
		TestTrue(FString::Printf(TEXT("reject page %d despite matching hash"), I),
		         Folder.WriteLastPage(Cases[I]) && !FMurimFootpathData::Load(Paths, Folder.Path));
	}
	TestTrue(TEXT("duplicate place across pages"),
	         Folder.WriteLastPage(Input.Replace(TEXT("[]"), TEXT("[[\"D1.shop\",1]]")), 3) &&
	             !FMurimFootpathData::Load(Paths, Folder.Path));
	return true;
}

#endif
