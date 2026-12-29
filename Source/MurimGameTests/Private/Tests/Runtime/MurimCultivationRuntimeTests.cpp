#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Camera/MurimPlayerController.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Cultivation/MurimCultivationSaveGame.h"
#include "Cultivation/MurimCultivationSubsystem.h"
#include "Dom/JsonObject.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/AutomationTest.h"
#include "Misc/Crc.h"
#include "Misc/FileHelper.h"
#include "Misc/Guid.h"
#include "Misc/Paths.h"
#include "Misc/StringOutputDevice.h"
#include "MurimCultivationModel.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "Tests/MurimCityDataScope.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"
#include "UserSettings/EnhancedInputUserSettings.h"
#include <limits>

// Every expectation here comes from docs/specs/p2-2-cultivation-paths.md, its technical spec and the public headers.
namespace MurimCultivationRuntimeTest
{
constexpr EAutomationTestFlags CultFlags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                           EAutomationTestFlags::CommandletContext |
                                           EAutomationTestFlags::ProductFilter;

using ECultPath = EMurimCultivationPath;
using ECultDoing = EMurimCultivationActivity;

constexpr double CultTicksPerHour = 43200.0 / 24.0;
constexpr double CultNear = 1e-6;
constexpr ECultPath CultPaths[] = {ECultPath::Body, ECultPath::Essence, ECultPath::Soul};

/** The refusals below may log. Those lines are not what is judged. */
void AllowRefusalLogs(FAutomationTestBase& Test)
{
	for (const TCHAR* Line : {TEXT("falling back to compiled defaults"), TEXT("Failed to read file"),
	                          TEXT("Failed to find object"), TEXT("Failed loading tagged")})
	{
		Test.AddExpectedMessagePlain(Line, ELogVerbosity::Warning, EAutomationExpectedMessageFlags::Contains, -1);
	}
}

/** A world with a running clock and nothing else. */
struct FCultRig
{
	FMurimScopedTestWorld Scope;
	UMurimTimeWeatherSubsystem* Clock = nullptr;
	UMurimCultivationSubsystem* Paths = nullptr;

	FCultRig() : Scope(true)
	{
		if (Scope.World)
		{
			Clock = Scope.World->GetSubsystem<UMurimTimeWeatherSubsystem>();
			Paths = Scope.World->GetSubsystem<UMurimCultivationSubsystem>();
		}
		if (Clock)
		{
			Clock->StartNewSession();
		}
	}
	bool IsReady(FAutomationTestBase& Test) const
	{
		return Test.TestTrue(TEXT("World, clock and paths exist"), Clock && Paths);
	}
	FMurimCultivationModel& Model() const
	{
		return Paths->GetModel();
	}
	double Reserve(ECultPath Path) const
	{
		return Paths->GetModel().GetReserve(Path);
	}
	void PassHours(int32 Hours) const
	{
		for (; Hours > 0; Hours -= 24)
		{
			Clock->ExecutePassTime(EMurimPassTimePreset::CustomHours, FMath::Min(Hours, 24));
		}
	}
	void PassTicks(uint64 Ticks) const
	{
		Clock->AdvanceTimeTicks(Ticks);
	}
	/** Real frames of a tenth of a second, as in play. */
	void Play(int32 Frames) const
	{
		for (int32 Frame = 0; Frame < Frames; ++Frame)
		{
			Clock->Tick(0.1f);
		}
	}
	double HoursOnClock() const
	{
		return static_cast<double>(Clock->GetClockModel().GetTotalTicks()) / CultTicksPerHour;
	}
};

/** Trains one path to a rank through the public rules, with a success at every trial. */
bool CultClimb(FMurimCultivationModel& Model, ECultPath Path, int32 Stages)
{
	while (Model.GetRank(Path).StagesEntered < Stages)
	{
		const int32 Before = Model.GetRank(Path).StagesEntered;
		const bool bTrial = Model.GetRank(Path).IsAtThreshold();
		Model.Train(Path, Model.GetRemainingCost(Path));
		if (bTrial)
		{
			Model.RecordDemonstration(Path, Model.PreviewBreakthrough(Path).RequiredDepth);
			const int32 Trial = Model.BeginBreakthrough(Path);
			if (Trial == 0 || !Model.ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Success))
			{
				return false;
			}
		}
		if (Model.GetRank(Path).StagesEntered != Before + 1)
		{
			return false;
		}
	}
	return true;
}

bool CultOverstrain(FMurimCultivationModel& Model, ECultPath Path)
{
	Model.Train(Path, Model.GetRemainingCost(Path));
	const int32 Trial = Model.BeginBreakthrough(Path);
	return Trial != 0 && Model.ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Overstrain) &&
	       Model.IsInjured(Path);
}

void CultDrain(FMurimCultivationModel& Model)
{
	for (const ECultPath Path : CultPaths)
	{
		Model.TrySpend(Path, Model.GetReserve(Path));
	}
}

/** Early 1 on every path with every reserve empty. */
bool CultStartEmpty(FAutomationTestBase& Test, const FCultRig& Rig)
{
	Rig.Paths->StartNewSession();
	FMurimCultivationModel& Model = Rig.Model();
	bool bReady = true;
	for (const ECultPath Path : CultPaths)
	{
		bReady &= CultClimb(Model, Path, 1);
	}
	CultDrain(Model);
	for (const ECultPath Path : CultPaths)
	{
		bReady &= Model.GetReserve(Path) == 0.0;
	}
	return Test.TestTrue(TEXT("Early 1 on every path with empty reserves"), bReady);
}

FString CultDifference(const FMurimCultivationState& Actual, const FMurimCultivationState& Expected,
                       double Tolerance = 0.0)
{
	FString Text;
	if (Actual.SchemaVersion != Expected.SchemaVersion)
	{
		Text += FString::Printf(TEXT(" schema %d not %d"), Actual.SchemaVersion, Expected.SchemaVersion);
	}
	for (const ECultPath Path : CultPaths)
	{
		const FMurimCultivationPathState& A = Actual.Paths[static_cast<int32>(Path)];
		const FMurimCultivationPathState& E = Expected.Paths[static_cast<int32>(Path)];
		const bool bSame = A.StagesEntered == E.StagesEntered && A.Sessions == E.Sessions &&
		                   A.Materials == E.Materials && A.DemonstratedDepth == E.DemonstratedDepth &&
		                   FMath::Abs(A.Reserve - E.Reserve) <= Tolerance &&
		                   FMath::Abs(A.InjuryHoursLeft - E.InjuryHoursLeft) <= Tolerance &&
		                   A.TrialsBegun == E.TrialsBegun && A.bTrialActive == E.bTrialActive;
		if (!bSame)
		{
			auto Describe = [](const FMurimCultivationPathState& S)
			{
				return FString::Printf(TEXT("{stage %d, work %d+%d, depth %d, reserve %.9f, injury %.9f, trials %d%s}"),
				                       S.StagesEntered, S.Sessions, S.Materials,
				                       static_cast<int32>(S.DemonstratedDepth), S.Reserve, S.InjuryHoursLeft,
				                       S.TrialsBegun, S.bTrialActive ? TEXT(", under way") : TEXT(""));
			};
			Text +=
			    FString::Printf(TEXT(" path %d is %s, not %s"), static_cast<int32>(Path), *Describe(A), *Describe(E));
		}
	}
	return Text;
}

bool CultSame(FAutomationTestBase& Test, const FString& What, const FMurimCultivationState& Actual,
              const FMurimCultivationState& Expected, double Tolerance = 0.0)
{
	const FString Difference = CultDifference(Actual, Expected, Tolerance);
	return Test.TestTrue(Difference.IsEmpty() ? What : What + TEXT(":") + Difference, Difference.IsEmpty());
}

// ---------------------------------------------------------------------------------------------------------------- Data

/** One number of the data file: its value in the product rules, a different legal value and its legal ends. */
struct FCultField
{
	const TCHAR* Key;
	bool bCount;
	double Shipped;
	double Tuned;
	double Lowest;
	double Highest;
	double (*Get)(const FMurimCultivationConfig&);
};

// Each recovery time is at most half of the next, so their ends here are those that the tuned neighbours leave.
const FCultField CultFields[] = {
    {TEXT("sessionsPerStage"), true, 10, 12, 1, 1000,
     [](const FMurimCultivationConfig& C) -> double { return C.SessionsPerStage; }},
    {TEXT("materialsPerStage"), true, 6, 7, 1, 1000,
     [](const FMurimCultivationConfig& C) -> double { return C.MaterialsPerStage; }},
    {TEXT("bloodEssenceCapacity"), false, 100, 150, 1, 10000,
     [](const FMurimCultivationConfig& C) -> double { return C.BloodEssenceCapacity; }},
    {TEXT("bloodEssenceGrowthPerRealm"), false, 1, 1.5, 1, 4,
     [](const FMurimCultivationConfig& C) -> double { return C.BloodEssenceGrowthPerRealm; }},
    {TEXT("essenceCapacity"), false, 100, 120, 1, 10000,
     [](const FMurimCultivationConfig& C) -> double { return C.EssenceCapacity; }},
    {TEXT("essenceGrowthPerRealm"), false, 2, 1.75, 1.01, 4,
     [](const FMurimCultivationConfig& C) -> double { return C.EssenceGrowthPerRealm; }},
    {TEXT("soulEssenceCapacity"), false, 100, 130, 1, 10000,
     [](const FMurimCultivationConfig& C) -> double { return C.SoulEssenceCapacity; }},
    {TEXT("soulEssenceGrowthPerRealm"), false, 1, 1.25, 1, 4,
     [](const FMurimCultivationConfig& C) -> double { return C.SoulEssenceGrowthPerRealm; }},
    {TEXT("strengthGrowthPerRealm"), false, 1.35, 1.5, 1.01, 3,
     [](const FMurimCultivationConfig& C) -> double { return C.StrengthGrowthPerRealm; }},
    {TEXT("speedGrowthPerRealm"), false, 1.04, 1.05, 1.001, 1.15,
     [](const FMurimCultivationConfig& C) -> double { return C.SpeedGrowthPerRealm; }},
    {TEXT("durabilityGrowthPerRealm"), false, 1.35, 1.4, 1.01, 3,
     [](const FMurimCultivationConfig& C) -> double { return C.DurabilityGrowthPerRealm; }},
    {TEXT("soulStrengthGrowthPerRealm"), false, 1.35, 1.2, 1.01, 3,
     [](const FMurimCultivationConfig& C) -> double { return C.SoulStrengthGrowthPerRealm; }},
    {TEXT("bloodEssenceRestHours"), false, 0.25, 0.5, 0.01, 1,
     [](const FMurimCultivationConfig& C) -> double { return C.BloodEssenceRestHours; }},
    {TEXT("bloodEssenceLullHours"), false, 1, 2, 1, 5,
     [](const FMurimCultivationConfig& C) -> double { return C.BloodEssenceLullHours; }},
    {TEXT("essenceHours"), false, 8, 10, 4, 60,
     [](const FMurimCultivationConfig& C) -> double { return C.EssenceHours; }},
    {TEXT("soulEssenceHours"), false, 96, 120, 20, 2400,
     [](const FMurimCultivationConfig& C) -> double { return C.SoulEssenceHours; }},
    {TEXT("rehabilitationHours"), false, 48, 60, 1, 720,
     [](const FMurimCultivationConfig& C) -> double { return C.RehabilitationHours; }},
    {TEXT("injuredBloodEssenceShare"), false, 0.5, 0.6, 0.1, 0.95,
     [](const FMurimCultivationConfig& C) -> double { return C.InjuredBloodEssenceShare; }},
};

FString CultNumber(double Value)
{
	return FString::Printf(TEXT("%.17g"), Value);
}

/** The tuned file with some values written differently. An empty text leaves the key out. */
FString CultJson(const TMap<FString, FString>& Changes = {})
{
	TArray<FString> Rows;
	auto Add = [&Rows, &Changes](const TCHAR* Key, const FString& Usual)
	{
		const FString* Changed = Changes.Find(Key);
		const FString& Value = Changed ? *Changed : Usual;
		if (!Value.IsEmpty())
		{
			Rows.Add(FString::Printf(TEXT("\"%s\": %s"), Key, *Value));
		}
	};
	Add(TEXT("schemaVersion"), TEXT("1"));
	for (const FCultField& Field : CultFields)
	{
		Add(Field.Key, CultNumber(Field.Tuned));
	}
	return TEXT("{\n") + FString::Join(Rows, TEXT(",\n")) + TEXT("\n}\n");
}

/** Empty if the config holds the product numbers, or the tuned ones with the given exceptions. */
FString CultWrongFields(const FMurimCultivationConfig& Config, bool bTuned,
                        const TMap<FString, double>& Exceptions = {})
{
	FString Text;
	if (Config.SchemaVersion != 1)
	{
		Text += FString::Printf(TEXT(" schemaVersion %d"), Config.SchemaVersion);
	}
	for (const FCultField& Field : CultFields)
	{
		const double* Exception = Exceptions.Find(Field.Key);
		const double Expected = Exception ? *Exception : (bTuned ? Field.Tuned : Field.Shipped);
		const double Actual = Field.Get(Config);
		if (!(FMath::Abs(Actual - Expected) <= 1e-12))
		{
			Text += FString::Printf(TEXT(" %s is %.17g, not %.17g"), Field.Key, Actual, Expected);
		}
	}
	return Text;
}

/** Override files in a folder of their own, which goes with the object. */
struct FCultFiles
{
	FString Folder = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Automation"),
	                                 TEXT("CultivationData_") + FGuid::NewGuid().ToString());
	FAutomationTestBase& Test;

	explicit FCultFiles(FAutomationTestBase& InTest) : Test(InTest)
	{
		IFileManager::Get().MakeDirectory(*Folder, true);
	}
	~FCultFiles()
	{
		IFileManager::Get().DeleteDirectory(*Folder, false, true);
	}
	FCultFiles(const FCultFiles&) = delete;
	FCultFiles& operator=(const FCultFiles&) = delete;

	FString Write(const FString& Text) const
	{
		const FString Path = Folder / TEXT("Override.json");
		Test.TestTrue(TEXT("The override file is written"), FFileHelper::SaveStringToFile(Text, *Path));
		return Path;
	}
	void Accepts(const FString& What, const TMap<FString, FString>& Changes, const TMap<FString, double>& Values) const
	{
		FMurimCultivationConfig Config;
		const bool bLoaded = UMurimConfigFileLoader::LoadCultivationConfig(Config, Write(CultJson(Changes)));
		const FString Wrong = CultWrongFields(Config, true, Values);
		Test.TestTrue(What + TEXT(" is accepted and used.") + Wrong, bLoaded && Wrong.IsEmpty());
	}
	/** The config starts with other numbers, so leaving it alone does not pass for falling back. */
	void RefusesPath(const FString& What, const FString& Path) const
	{
		FMurimCultivationConfig Config;
		Config.SchemaVersion = 7;
		Config.SessionsPerStage = 77;
		Config.EssenceCapacity = 777.0;
		Config.InjuredBloodEssenceShare = 0.77;
		const bool bLoaded = UMurimConfigFileLoader::LoadCultivationConfig(Config, Path);
		const FString Wrong = CultWrongFields(Config, false);
		Test.TestTrue(What + TEXT(" is refused and falls back whole.") + Wrong, !bLoaded && Wrong.IsEmpty());
	}
	void RefusesText(const FString& What, const FString& Text) const
	{
		RefusesPath(What, Write(Text));
	}
	void Refuses(const FString& What, const TMap<FString, FString>& Changes) const
	{
		RefusesText(What, CultJson(Changes));
	}
};

// --------------------------------------------------------------------------------------------------------------- Saves

/** A save slot of our own that is gone when the test ends, however it ends. */
struct FCultSlot
{
	FString Name = TEXT("CultivationTest_") + FGuid::NewGuid().ToString();

	FCultSlot() = default;
	~FCultSlot()
	{
		Remove();
	}
	FCultSlot(const FCultSlot&) = delete;
	FCultSlot& operator=(const FCultSlot&) = delete;

	void Remove() const
	{
		if (UGameplayStatics::DoesSaveGameExist(Name, 0))
		{
			UGameplayStatics::DeleteGameInSlot(Name, 0);
		}
	}
	/** A sealed file, as the game writes it. */
	bool Put(const FMurimCultivationState& State) const
	{
		UMurimCultivationSaveGame* Save = NewObject<UMurimCultivationSaveGame>();
		Save->Write(State);
		return Save->WriteToSlot(Name);
	}
	/** Any bytes at all, none included, which the engine's own function would not write. */
	bool PutBytes(const TArray<uint8>& Data) const
	{
		return Data.IsEmpty()
		           ? FFileHelper::SaveArrayToFile(
		                 Data, *FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("SaveGames"), Name + TEXT(".sav")))
		           : UGameplayStatics::SaveDataToSlot(Data, Name, 0);
	}
};

/** A state that play can reach: Peak 1 ready for its trial, Mid 4 halfway through a step, and a trial under way. */
FMurimCultivationState CultPossibleState()
{
	FMurimCultivationState State;
	FMurimCultivationPathState& Body = State.Paths[0];
	Body.StagesEntered = 4;
	Body.Sessions = 10;
	Body.Materials = 6;
	Body.Reserve = 50.0;
	Body.TrialsBegun = 1;
	FMurimCultivationPathState& Essence = State.Paths[1];
	Essence.StagesEntered = 14;
	Essence.Sessions = 3;
	Essence.Materials = 2;
	Essence.DemonstratedDepth = EMurimDaoDepth::Understanding;
	Essence.Reserve = 500.5;
	Essence.TrialsBegun = 4;
	FMurimCultivationPathState& Soul = State.Paths[2];
	Soul.StagesEntered = 4;
	Soul.Sessions = 10;
	Soul.DemonstratedDepth = EMurimDaoDepth::Glimpse;
	Soul.Reserve = 25.0;
	Soul.TrialsBegun = 2;
	Soul.bTrialActive = true;
	return State;
}

/** Progress worth losing: Mid 1, Early 1 and an injured Peak 1 under treatment. */
bool CultSetPresent(FAutomationTestBase& Test, const FCultRig& Rig)
{
	Rig.Paths->StartNewSession();
	FMurimCultivationModel& Model = Rig.Model();
	const bool bReady = CultClimb(Model, ECultPath::Body, 2) && CultClimb(Model, ECultPath::Essence, 1) &&
	                    CultClimb(Model, ECultPath::Soul, 4) && CultOverstrain(Model, ECultPath::Soul);
	Model.TrySpend(ECultPath::Essence, 40.0);
	Rig.Paths->SetActivity(ECultDoing::Rehabilitation, ECultPath::Soul);
	return Test.TestTrue(TEXT("There is present progress to keep"), bReady);
}

void CultExpectRefusedLoad(FAutomationTestBase& Test, const FCultRig& Rig, const FString& Slot, const FString& What)
{
	const FMurimCultivationState Before = Rig.Model().GetState();
	const ECultDoing Doing = Rig.Paths->GetActivity();
	Test.TestFalse(What + TEXT(" is refused"), Rig.Paths->LoadFromSlot(Slot));
	CultSame(Test, What + TEXT(" leaves the present progress"), Rig.Model().GetState(), Before);
	Test.TestTrue(What + TEXT(" leaves the present activity"), Rig.Paths->GetActivity() == Doing);
}

int32 CultFindText(const TArray<uint8>& Data, const ANSICHAR* Text, int32 From)
{
	const int32 Length = FCStringAnsi::Strlen(Text);
	for (int32 At = From; At + Length <= Data.Num(); ++At)
	{
		if (FMemory::Memcmp(Data.GetData() + At, Text, Length) == 0)
		{
			return At;
		}
	}
	return INDEX_NONE;
}

/** Appends the CRC-32 of everything before it, as the technical spec describes the end of a save. */
void CultSeal(TArray<uint8>& Data)
{
	const uint32 Sum = FCrc::MemCrc32(Data.GetData(), Data.Num());
	Data.Append(reinterpret_cast<const uint8*>(&Sum), static_cast<int32>(sizeof(Sum)));
}

// ------------------------------------------------------------------------------------------------------------ Commands

FString CultRun(FAutomationTestBase& Test, const FCultRig& Rig, const FString& Rest)
{
	FStringOutputDevice Printed;
	Printed.SetAutoEmitLineTerminator(true);
	const FString Line = TEXT("Murim.Cultivation.") + Rest;
	Test.TestTrue(Line + TEXT(" is a command"),
	              IConsoleManager::Get().ProcessUserConsoleInput(*Line, Printed, Rig.Scope.World));
	return FString(*Printed);
}

// The specs fix what the commands print and not the wording. These helpers look for a value beside any fair label.

using FCultWords = TArray<const TCHAR*>;

/** Where the first of these words stands, in any letter case, or INDEX_NONE. */
int32 CultFindWord(const FString& Text, const FCultWords& Words)
{
	int32 First = INDEX_NONE;
	for (const TCHAR* Word : Words)
	{
		const int32 At = Text.Find(Word, ESearchCase::IgnoreCase);
		if (At != INDEX_NONE && (First == INDEX_NONE || At < First))
		{
			First = At;
		}
	}
	return First;
}

bool CultSays(const FString& Text, const FCultWords& Words)
{
	return CultFindWord(Text, Words) != INDEX_NONE;
}

/** Where this number stands with one of the words close to it, or INDEX_NONE. Reads 5381.7 and 5,382 as one number. */
int32 CultFindNumber(const FString& Text, double Value, const FCultWords& Words, double Tolerance = 0.01)
{
	constexpr int32 Reach = 40;
	for (int32 At = 0; At < Text.Len(); ++At)
	{
		if (!FChar::IsDigit(Text[At]))
		{
			continue;
		}
		FString Digits;
		int32 End = At;
		for (; End < Text.Len(); ++End)
		{
			const bool bDigitNext = End + 1 < Text.Len() && FChar::IsDigit(Text[End + 1]);
			const bool bGroupNext =
			    bDigitNext && End + 3 < Text.Len() && FChar::IsDigit(Text[End + 2]) && FChar::IsDigit(Text[End + 3]);
			if (FChar::IsDigit(Text[End]) || (Text[End] == TEXT('.') && bDigitNext))
			{
				Digits.AppendChar(Text[End]);
			}
			else if (Text[End] != TEXT(',') || !bGroupNext)
			{
				break;
			}
		}
		const int32 From = FMath::Max(0, At - Reach);
		if (FMath::Abs(FCString::Atod(*Digits) - Value) <= Tolerance &&
		    CultSays(Text.Mid(From, End + Reach - From), Words))
		{
			return At;
		}
		At = End;
	}
	return INDEX_NONE;
}

/** The lines of one path: from the first that begins with its name to the first that begins with another. */
FString CultSection(const FString& Text, ECultPath Path)
{
	TArray<FString> Lines;
	Text.ParseIntoArrayLines(Lines);
	int32 Starts[3];
	for (const ECultPath Each : CultPaths)
	{
		const TCHAR* Name = MurimCultivation::GetPathName(Each);
		Starts[static_cast<int32>(Each)] =
		    Lines.IndexOfByPredicate([Name](const FString& Line) { return Line.TrimStart().StartsWith(Name); });
	}
	const int32 Start = Starts[static_cast<int32>(Path)];
	if (Start == INDEX_NONE)
	{
		return FString();
	}
	int32 End = Lines.Num();
	for (const int32 Other : Starts)
	{
		if (Other > Start)
		{
			End = FMath::Min(End, Other);
		}
	}
	FString Section;
	for (int32 Index = Start; Index < End; ++Index)
	{
		Section += Lines[Index] + TEXT("\n");
	}
	return Section;
}

/** True if two values stand in the order of their labels, so neither has the other's. */
bool CultInOrder(int32 FirstLabel, int32 SecondLabel, int32 FirstValue, int32 SecondValue)
{
	return FirstLabel != INDEX_NONE && SecondLabel != INDEX_NONE && FirstValue != INDEX_NONE &&
	       SecondValue != INDEX_NONE && (FirstLabel < SecondLabel) == (FirstValue < SecondValue);
}
} // namespace MurimCultivationRuntimeTest

// T-ENG-57: the data file in the build holds the numbers of the product rules, for every city, and the game uses them.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationShippedDataT57Test, "Murim.Runtime.Cultivation.T_ENG_57_ShippedData",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationShippedDataT57Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationRuntimeTest;
	for (const EMurimCityData City : {EMurimCityData::Crossings, EMurimCityData::InspectionCity})
	{
		const FMurimScopedCityData CityScope(City);
		FMurimCultivationConfig Config;
		TestTrue(TEXT("Cultivation.json loads"), UMurimConfigFileLoader::LoadCultivationConfig(Config));
		const FString Wrong = CultWrongFields(Config, false);
		TestTrue(TEXT("The file holds the numbers of the rules.") + Wrong, Wrong.IsEmpty());
	}
	const FString WrongDefaults = CultWrongFields(FMurimCultivationConfig{}, false);
	TestTrue(TEXT("The compiled defaults equal them.") + WrongDefaults, WrongDefaults.IsEmpty());

	FCultRig Rig;
	if (!Rig.IsReady(*this))
	{
		return false;
	}
	const FString WrongInUse = CultWrongFields(Rig.Model().GetConfig(), false);
	TestTrue(TEXT("The game uses them.") + WrongInUse, WrongInUse.IsEmpty());
	return !HasAnyErrors();
}

// T-ENG-57: every key is needed, has a number within its range, both ends included, and any fault falls back whole.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationFaultyDataT57Test, "Murim.Runtime.Cultivation.T_ENG_57_FaultyData",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationFaultyDataT57Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationRuntimeTest;
	AllowRefusalLogs(*this);
	const FCultFiles Files(*this);
	Files.Accepts(TEXT("A tuned file"), {}, {});

	for (const FCultField& Field : CultFields)
	{
		const FString Key = Field.Key;
		Files.Refuses(Key + TEXT(" left out"), {{Key, FString()}});
		for (const TCHAR* Raw : {TEXT("\"many\""), TEXT("null"), TEXT("true"), TEXT("[1]"), TEXT("{}")})
		{
			Files.Refuses(Key + TEXT(" as ") + Raw, {{Key, Raw}});
		}
		Files.Refuses(Key + TEXT(" as a number in quotes"), {{Key, TEXT("\"") + CultNumber(Field.Tuned) + TEXT("\"")}});

		const double Step = Field.bCount ? 1.0 : 0.0005;
		for (const double End : {Field.Lowest, Field.Highest})
		{
			Files.Accepts(FString::Printf(TEXT("%s at %g"), Field.Key, End), {{Key, CultNumber(End)}}, {{Key, End}});
		}
		for (const double Outside : {Field.Lowest - Step, Field.Highest + Step, -Field.Tuned, 1e12})
		{
			Files.Refuses(FString::Printf(TEXT("%s at %.10g"), Field.Key, Outside), {{Key, CultNumber(Outside)}});
		}
	}

	// The shortest legal times, each twice the one before, and then each rule broken on its own.
	const TMap<FString, FString> Shortest = {{TEXT("bloodEssenceRestHours"), TEXT("0.01")},
	                                         {TEXT("bloodEssenceLullHours"), TEXT("0.02")},
	                                         {TEXT("essenceHours"), TEXT("0.04")},
	                                         {TEXT("soulEssenceHours"), TEXT("0.08")}};
	Files.Accepts(TEXT("Every recovery time at its shortest"), Shortest,
	              {{TEXT("bloodEssenceRestHours"), 0.01},
	               {TEXT("bloodEssenceLullHours"), 0.02},
	               {TEXT("essenceHours"), 0.04},
	               {TEXT("soulEssenceHours"), 0.08}});
	const TPair<const TCHAR*, const TCHAR*> TooShort[] = {{TEXT("bloodEssenceRestHours"), TEXT("0.0095")},
	                                                      {TEXT("bloodEssenceLullHours"), TEXT("0.0195")},
	                                                      {TEXT("essenceHours"), TEXT("0.0395")},
	                                                      {TEXT("soulEssenceHours"), TEXT("0.0795")}};
	TMap<FString, FString> AllEqual;
	for (const TPair<const TCHAR*, const TCHAR*>& Row : TooShort)
	{
		TMap<FString, FString> Changes = Shortest;
		Changes.Add(Row.Key, Row.Value);
		Files.Refuses(FString(Row.Key) + TEXT(" just below its shortest"), Changes);
		AllEqual.Add(Row.Key, TEXT("2"));
	}
	Files.Refuses(TEXT("Four equal recovery times"), AllEqual);

	// Counts are whole numbers. A fraction is a fault however small, and is never rounded into the range.
	for (const TCHAR* Key : {TEXT("sessionsPerStage"), TEXT("materialsPerStage")})
	{
		for (const TCHAR* Raw : {TEXT("0.9999995"), TEXT("1.0000005"), TEXT("999.9999995"), TEXT("1000.0000005"),
		                         TEXT("10.5"), TEXT("10.0000001")})
		{
			Files.Refuses(FString::Printf(TEXT("%s at %s"), Key, Raw), {{Key, Raw}});
		}
		Files.Accepts(FString::Printf(TEXT("%s at 10.0"), Key), {{Key, TEXT("10.0")}}, {{Key, 10.0}});
	}
	for (const TCHAR* Raw : {TEXT("1.0000005"), TEXT("0.9999995")})
	{
		Files.Refuses(FString::Printf(TEXT("Schema %s"), Raw), {{TEXT("schemaVersion"), Raw}});
	}
	for (const TCHAR* Schema : {TEXT(""), TEXT("0"), TEXT("2"), TEXT("\"one\"")})
	{
		Files.Refuses(FString::Printf(TEXT("Schema '%s'"), Schema), {{TEXT("schemaVersion"), Schema}});
	}
	Files.RefusesText(TEXT("An empty file"), FString());
	Files.RefusesText(TEXT("A file over 64 KiB"), CultJson() + FString::ChrN(65536, TEXT(' ')));
	Files.RefusesText(TEXT("A file that breaks off"), CultJson().LeftChop(12));
	Files.RefusesText(TEXT("A file that is no JSON"), TEXT("sessionsPerStage = 12"));
	Files.RefusesPath(TEXT("A missing file"), Files.Folder / TEXT("Missing.json"));
	return !HasAnyErrors();
}

// T-ENG-57: only Cultivation.json refuses numbers in quotes. The other files are read as they always were.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationOtherDataT57Test,
                                 "Murim.Runtime.Cultivation.T_ENG_57_OtherDataAsBefore",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationOtherDataT57Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationRuntimeTest;
	const FCultFiles Files(*this);
	const TCHAR* Key = TEXT("jogSpeedCmPerSec");
	FString Text;
	FFileHelper::LoadFileToString(Text, *UMurimConfigFileLoader::ResolveDataFilePath(TEXT("HeroMovement.json")));
	TSharedPtr<FJsonObject> Json;
	double Speed = 0.0;
	if (!TestTrue(TEXT("HeroMovement.json is read"),
	              FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Json) && Json.IsValid() &&
	                  Json->TryGetNumberField(Key, Speed)))
	{
		return false;
	}
	Json->SetStringField(Key, CultNumber(Speed));
	FString Quoted;
	FJsonSerializer::Serialize(Json.ToSharedRef(), TJsonWriterFactory<>::Create(&Quoted));
	FMurimHeroMovementConfig Movement;
	Movement.JogSpeedCmPerSec = 0.0;
	TestTrue(TEXT("A quoted speed is still accepted"),
	         UMurimConfigFileLoader::LoadHeroMovementConfig(Movement, Files.Write(Quoted)));
	TestEqual(TEXT("and used"), Movement.JogSpeedCmPerSec, Speed, 1e-9);
	return !HasAnyErrors();
}

// T-ENG-58, AC-009: each activity restores its own reserves, in play and through Pass Time.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationActivitiesT58Test,
                                 "Murim.Runtime.Cultivation.T_ENG_58_TimeRestoresByActivity",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationActivitiesT58Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationRuntimeTest;
	FCultRig Rig;
	if (!Rig.IsReady(*this))
	{
		return false;
	}

	// Six minutes from empty. Blood Essence fills in 1 h or 15 min, Essence in 8 h and Soul Essence in 96 h.
	struct FExpected
	{
		const TCHAR* Name;
		ECultDoing Doing;
		double Blood;
		double Essence;
		double Soul;
	};
	const FExpected Table[] = {{TEXT("Combat"), ECultDoing::Combat, 0.0, 0.0, 0.0},
	                           {TEXT("Lull"), ECultDoing::Lull, 10.0, 0.0, 0.0},
	                           {TEXT("Rest"), ECultDoing::Rest, 40.0, 0.0, 0.0},
	                           {TEXT("Circulation"), ECultDoing::Circulation, 40.0, 1.25, 0.0},
	                           {TEXT("Seclusion"), ECultDoing::Seclusion, 40.0, 0.0, 10.0 / 96.0},
	                           {TEXT("Rehabilitation"), ECultDoing::Rehabilitation, 40.0, 0.0, 0.0}};
	for (const FExpected& Row : Table)
	{
		if (!CultStartEmpty(*this, Rig))
		{
			return false;
		}
		Rig.Paths->SetActivity(Row.Doing);
		TestTrue(TEXT("The activity is the one that was set"), Rig.Paths->GetActivity() == Row.Doing);
		Rig.PassTicks(180);
		TestEqual(FString(Row.Name) + TEXT(": Blood Essence"), Rig.Reserve(ECultPath::Body), Row.Blood, CultNear);
		TestEqual(FString(Row.Name) + TEXT(": Essence"), Rig.Reserve(ECultPath::Essence), Row.Essence, CultNear);
		TestEqual(FString(Row.Name) + TEXT(": Soul Essence"), Rig.Reserve(ECultPath::Soul), Row.Soul, CultNear);
	}

	if (!CultStartEmpty(*this, Rig))
	{
		return false;
	}
	TestTrue(TEXT("A session begins in a lull"), Rig.Paths->GetActivity() == ECultDoing::Lull);
	Rig.PassHours(24);
	TestEqual(TEXT("A day's lull fills Blood Essence"), Rig.Reserve(ECultPath::Body), 100.0, CultNear);
	TestEqual(TEXT("and gives no Essence"), Rig.Reserve(ECultPath::Essence), 0.0, CultNear);
	TestEqual(TEXT("and no Soul Essence"), Rig.Reserve(ECultPath::Soul), 0.0, CultNear);
	Rig.Paths->SetActivity(ECultDoing::Seclusion);
	Rig.Clock->ExecutePassTime(EMurimPassTimePreset::PlusOneDay);
	TestEqual(TEXT("A day's seclusion gives a quarter"), Rig.Reserve(ECultPath::Soul), 25.0, CultNear);
	Rig.PassHours(6);
	TestEqual(TEXT("Six hours more give 6.25%"), Rig.Reserve(ECultPath::Soul), 31.25, CultNear);
	TestEqual(TEXT("Seclusion gives no Essence"), Rig.Reserve(ECultPath::Essence), 0.0, CultNear);
	Rig.PassHours(66);
	TestEqual(TEXT("Four days fill it"), Rig.Reserve(ECultPath::Soul), 100.0, CultNear);
	Rig.Paths->SetActivity(ECultDoing::Circulation);
	Rig.PassHours(4);
	TestEqual(TEXT("Half of eight hours gives half the Essence"), Rig.Reserve(ECultPath::Essence), 50.0, CultNear);
	Rig.PassHours(5);
	TestEqual(TEXT("A reserve stops at its limit"), Rig.Reserve(ECultPath::Essence), 100.0, CultNear);
	return !HasAnyErrors();
}

// T-ENG-58, AC-009: time in play counts to the tick, however often anybody looks. A paused clock restores nothing.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationPlayAndPauseT58Test,
                                 "Murim.Runtime.Cultivation.T_ENG_58_TimeInPlayAndPaused",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationPlayAndPauseT58Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationRuntimeTest;
	FCultRig Rig;
	if (!Rig.IsReady(*this) || !CultStartEmpty(*this, Rig))
	{
		return false;
	}
	double Start = Rig.HoursOnClock();
	Rig.Play(180);
	double Played = Rig.HoursOnClock() - Start;
	TestTrue(TEXT("The clock runs in play"), Played > 0.1);
	TestEqual(TEXT("Frames of play count"), Rig.Reserve(ECultPath::Body), 100.0 * Played, CultNear);

	CultDrain(Rig.Model());
	Start = Rig.HoursOnClock();
	for (int32 Frame = 0; Frame < 180; ++Frame)
	{
		Rig.Play(1);
		Rig.Model();
	}
	Played = Rig.HoursOnClock() - Start;
	TestEqual(TEXT("Looking every frame changes nothing"), Rig.Reserve(ECultPath::Body), 100.0 * Played, CultNear);

	CultDrain(Rig.Model());
	for (int32 Tick = 0; Tick < 180; ++Tick)
	{
		Rig.PassTicks(1);
		Rig.Model();
	}
	TestEqual(TEXT("Single ticks add up"), Rig.Reserve(ECultPath::Body), 10.0, CultNear);
	TestEqual(TEXT("Looking again at the same moment adds nothing"), Rig.Reserve(ECultPath::Body), 10.0, CultNear);

	// Rounding over 3,600 ticks must not cost the player a technique that the same hours in one piece would pay for.
	Rig.Paths->SetActivity(ECultDoing::Circulation);
	for (const bool bTickByTick : {true, false})
	{
		const TCHAR* Way = bTickByTick ? TEXT("Two hours tick by tick") : TEXT("Two hours through Pass Time");
		CultDrain(Rig.Model());
		if (bTickByTick)
		{
			for (int32 Tick = 0; Tick < 3600; ++Tick)
			{
				Rig.PassTicks(1);
				Rig.Model();
			}
		}
		else
		{
			Rig.PassHours(2);
		}
		TestTrue(FString(Way) + TEXT(" pay for 25 Essence"), Rig.Model().TrySpend(ECultPath::Essence, 25.0));
		TestFalse(FString(Way) + TEXT(" and no more"), Rig.Model().TrySpend(ECultPath::Essence, 0.01));
	}

	Rig.Paths->SetActivity(ECultDoing::Seclusion);
	Rig.PassHours(6);
	Rig.Clock->SetPaused(true);
	Rig.Play(100);
	TestEqual(TEXT("The hours before the pause count and the pause does not"), Rig.Reserve(ECultPath::Soul), 6.25,
	          CultNear);
	Rig.Play(100);
	TestEqual(TEXT("A paused clock restores nothing"), Rig.Reserve(ECultPath::Soul), 6.25, CultNear);
	Rig.Clock->SetPaused(false);
	Rig.PassHours(6);
	TestEqual(TEXT("Afterwards time counts again"), Rig.Reserve(ECultPath::Soul), 12.5, CultNear);
	return !HasAnyErrors();
}

// T-ENG-58: time up to a change of activity belongs to the old one and is counted once.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationChangeT58Test,
                                 "Murim.Runtime.Cultivation.T_ENG_58_ChangingTheActivity",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationChangeT58Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationRuntimeTest;
	FCultRig Rig;
	if (!Rig.IsReady(*this) || !CultStartEmpty(*this, Rig))
	{
		return false;
	}
	// Nobody reads the model between the changes, so the subsystem alone has to keep the hours apart.
	Rig.PassHours(24);
	Rig.Paths->SetActivity(ECultDoing::Seclusion);
	Rig.PassHours(12);
	Rig.Paths->SetActivity(ECultDoing::Seclusion);
	Rig.PassHours(12);
	Rig.Paths->SetActivity(ECultDoing::Circulation);
	Rig.PassHours(2);
	Rig.Paths->SetActivity(ECultDoing::Combat);
	Rig.PassHours(24);
	TestEqual(TEXT("Only the 24 secluded hours give Soul Essence"), Rig.Reserve(ECultPath::Soul), 25.0, CultNear);
	TestEqual(TEXT("Only the 2 hours of circulation give Essence"), Rig.Reserve(ECultPath::Essence), 25.0, CultNear);

	CultDrain(Rig.Model());
	Rig.PassHours(3);
	Rig.Paths->SetActivity(ECultDoing::Rest);
	TestEqual(TEXT("Hours of combat do not become rest"), Rig.Reserve(ECultPath::Body), 0.0, CultNear);
	Rig.PassTicks(90);
	Rig.Paths->SetActivity(ECultDoing::Combat);
	TestEqual(TEXT("Three minutes of rest count before the next fight"), Rig.Reserve(ECultPath::Body), 20.0, CultNear);
	return !HasAnyErrors();
}

// T-ENG-58: rehabilitation heals the treated path only, and treatment can be interrupted.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationTreatmentT58Test,
                                 "Murim.Runtime.Cultivation.T_ENG_58_RehabilitationHealsOnePath",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationTreatmentT58Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationRuntimeTest;
	FCultRig Rig;
	if (!Rig.IsReady(*this))
	{
		return false;
	}
	bool bReady = true;
	for (const ECultPath Path : CultPaths)
	{
		bReady &= CultClimb(Rig.Model(), Path, 4) && CultOverstrain(Rig.Model(), Path);
	}
	if (!TestTrue(TEXT("Every path is injured at Peak 1"), bReady))
	{
		return false;
	}
	auto ExpectHours = [this, &Rig](const TCHAR* What, double Body, double Essence, double Soul)
	{
		const FMurimCultivationModel& Model = Rig.Model();
		TestEqual(FString(What) + TEXT(": Body"), Model.GetInjuryHoursLeft(ECultPath::Body), Body, CultNear);
		TestEqual(FString(What) + TEXT(": Essence"), Model.GetInjuryHoursLeft(ECultPath::Essence), Essence, CultNear);
		TestEqual(FString(What) + TEXT(": Soul"), Model.GetInjuryHoursLeft(ECultPath::Soul), Soul, CultNear);
	};
	Rig.PassHours(24);
	ExpectHours(TEXT("A lull heals nothing"), 48.0, 48.0, 48.0);
	Rig.Paths->SetActivity(ECultDoing::Rehabilitation, ECultPath::Soul);
	Rig.PassHours(20);
	ExpectHours(TEXT("Twenty hours for the soul"), 48.0, 48.0, 28.0);
	Rig.PassHours(4);
	Rig.Paths->SetActivity(ECultDoing::Rehabilitation, ECultPath::Essence);
	ExpectHours(TEXT("Changing the patient counts for the old one"), 48.0, 48.0, 24.0);
	Rig.PassHours(10);
	Rig.Paths->SetActivity(ECultDoing::Seclusion);
	Rig.PassHours(10);
	ExpectHours(TEXT("Seclusion interrupts the treatment"), 48.0, 38.0, 24.0);
	Rig.Paths->SetActivity(ECultDoing::Rehabilitation, ECultPath::Soul);
	Rig.PassHours(24);
	ExpectHours(TEXT("It resumes where it stopped"), 48.0, 38.0, 0.0);
	TestFalse(TEXT("The soul is healed"), Rig.Model().IsInjured(ECultPath::Soul));
	TestTrue(TEXT("The body is not"), Rig.Model().IsInjured(ECultPath::Body));
	Rig.Paths->SetActivity(ECultDoing::Rehabilitation);
	Rig.PassHours(1);
	ExpectHours(TEXT("Without a word the body is treated"), 47.0, 38.0, 0.0);
	return !HasAnyErrors();
}

// T-ENG-58, EC-5: setting the clock back credits nothing, and the time after it counts at once.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationClockBackT58Test, "Murim.Runtime.Cultivation.T_ENG_58_ClockSetBack",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationClockBackT58Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationRuntimeTest;
	FCultRig Rig;
	if (!Rig.IsReady(*this) || !CultStartEmpty(*this, Rig))
	{
		return false;
	}
	Rig.Paths->SetActivity(ECultDoing::Seclusion);
	Rig.PassHours(24);
	TestEqual(TEXT("A day of seclusion"), Rig.Reserve(ECultPath::Soul), 25.0, CultNear);

	Rig.Clock->ForceClockState(1, EMurimSeason::Spring, 1, 14400);
	TestTrue(TEXT("The clock starts over"), Rig.HoursOnClock() == 0.0);
	TestEqual(TEXT("Setting it back credits nothing"), Rig.Reserve(ECultPath::Soul), 25.0, CultNear);
	Rig.PassHours(6);
	TestEqual(TEXT("Six hours later six hours count"), Rig.Reserve(ECultPath::Soul), 31.25, CultNear);

	Rig.Clock->EnterTitleScreen();
	Rig.Play(20);
	TestEqual(TEXT("The title screen credits nothing"), Rig.Reserve(ECultPath::Soul), 31.25, CultNear);
	Rig.Clock->StartNewSession();
	TestEqual(TEXT("A restarted clock credits nothing"), Rig.Reserve(ECultPath::Soul), 31.25, CultNear);
	Rig.PassHours(12);
	TestEqual(TEXT("and counts from there"), Rig.Reserve(ECultPath::Soul), 43.75, CultNear);

	// Nobody looks until the new count has passed the old one. The jump must not be hidden by then.
	Rig.Clock->ForceClockState(1, EMurimSeason::Spring, 1, 14400);
	Rig.PassHours(24);
	TestEqual(TEXT("All hours after an unseen jump count"), Rig.Reserve(ECultPath::Soul), 68.75, CultNear);
	Rig.PassHours(6);

	Rig.Clock->ForceClockState(1, EMurimSeason::Spring, 1, 14400);
	Rig.Paths->SetActivity(ECultDoing::Circulation);
	TestEqual(TEXT("Hours before the jump count and the jump does not"), Rig.Reserve(ECultPath::Soul), 75.0, CultNear);
	TestEqual(TEXT("nor any Essence"), Rig.Reserve(ECultPath::Essence), 0.0, CultNear);
	return !HasAnyErrors();
}

// T-ENG-58, AC-009: the game's own menus and Pass Time, and a new session that starts untrained in a lull.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationNewSessionT58Test,
                                 "Murim.Runtime.Cultivation.T_ENG_58_MenusAndNewSession",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationNewSessionT58Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationRuntimeTest;
	FMurimScopedTestWorld Scope(false, AMurimGameMode::StaticClass());
	AMurimPlayerController* Controller = Scope.World ? Scope.World->SpawnActor<AMurimPlayerController>() : nullptr;
	if (!TestNotNull(TEXT("A controller"), Controller))
	{
		return false;
	}
	Controller->SetAsLocalPlayerController();
	Scope.World->InitializeActorsForPlay(FURL());
	Scope.World->BeginPlay();
	AMurimGameMode* Mode = Scope.World->GetAuthGameMode<AMurimGameMode>();
	UMurimTimeWeatherSubsystem* Clock = Scope.World->GetSubsystem<UMurimTimeWeatherSubsystem>();
	UMurimCultivationSubsystem* Paths = Scope.World->GetSubsystem<UMurimCultivationSubsystem>();
	if (!TestTrue(TEXT("Mode, clock and paths"), Mode && Clock && Paths))
	{
		return false;
	}
	auto Play = [Clock](int32 Frames)
	{
		for (int32 Frame = 0; Frame < Frames; ++Frame)
		{
			Clock->Tick(0.1f);
		}
	};

	Mode->StartNewSession();
	CultSame(*this, TEXT("The first session starts untrained"), Paths->GetModel().GetState(), FMurimCultivationState{});
	TestTrue(TEXT("in a lull"), Paths->GetActivity() == ECultDoing::Lull);

	bool bReady = true;
	for (const ECultPath Path : CultPaths)
	{
		bReady &= CultClimb(Paths->GetModel(), Path, 4);
	}
	CultDrain(Paths->GetModel());
	bReady &= CultOverstrain(Paths->GetModel(), ECultPath::Body);
	Paths->GetModel().Train(ECultPath::Essence, {10, 6});
	bReady &= Paths->GetModel().BeginBreakthrough(ECultPath::Essence) != 0;
	Paths->GetModel().Train(ECultPath::Soul, {3, 2});
	if (!TestTrue(TEXT("Progress, an injury and a trial in the first session"), bReady))
	{
		return false;
	}
	Paths->SetActivity(ECultDoing::Seclusion);

	Mode->OpenPassTimeModal();
	Play(50);
	TestEqual(TEXT("Choosing how long restores nothing"), Paths->GetModel().GetReserve(ECultPath::Soul), 0.0, CultNear);
	Mode->CommitPassTimeJump(EMurimPassTimePreset::CustomHours, 24);
	TestEqual(TEXT("A day through Pass Time gives a quarter"), Paths->GetModel().GetReserve(ECultPath::Soul), 25.0,
	          CultNear);
	Mode->OpenPauseMenu();
	Play(100);
	TestEqual(TEXT("The pause menu restores nothing"), Paths->GetModel().GetReserve(ECultPath::Soul), 25.0, CultNear);
	Mode->ClosePauseMenu();
	const uint64 Before = Clock->GetClockModel().GetTotalTicks();
	Play(100);
	const double Played = static_cast<double>(Clock->GetClockModel().GetTotalTicks() - Before) / CultTicksPerHour;
	TestTrue(TEXT("Play goes on"), Played > 0.0);
	TestEqual(TEXT("and counts again"), Paths->GetModel().GetReserve(ECultPath::Soul), 25.0 + Played * 100.0 / 96.0,
	          CultNear);

	Mode->ReturnToTitle();
	Mode->StartNewSession();
	CultSame(*this, TEXT("The next session starts untrained"), Paths->GetModel().GetState(), FMurimCultivationState{});
	TestTrue(TEXT("and in a lull"), Paths->GetActivity() == ECultDoing::Lull);
	bReady = CultClimb(Paths->GetModel(), ECultPath::Body, 1) && CultClimb(Paths->GetModel(), ECultPath::Soul, 1);
	TestTrue(TEXT("Training starts afresh"), bReady);
	CultDrain(Paths->GetModel());
	Clock->AdvanceTimeTicks(900);
	TestEqual(TEXT("Half an hour of the new session gives half the Blood Essence"),
	          Paths->GetModel().GetReserve(ECultPath::Body), 50.0, CultNear);
	TestEqual(TEXT("and the old seclusion is over"), Paths->GetModel().GetReserve(ECultPath::Soul), 0.0, CultNear);
	return !HasAnyErrors();
}

// T-ENG-59, AC-008: a rich state over all three paths goes through a slot into another world and carries on the same.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationRoundTripT59Test, "Murim.Runtime.Cultivation.T_ENG_59_RoundTrip",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationRoundTripT59Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationRuntimeTest;
	const FCultSlot Slot;
	FCultRig First;
	FCultRig Second;
	if (!First.IsReady(*this) || !Second.IsReady(*this))
	{
		return false;
	}

	FMurimCultivationModel& Model = First.Model();
	bool bReady = CultClimb(Model, ECultPath::Body, 12);
	Model.RecordDemonstration(ECultPath::Body, EMurimDaoDepth::Embodiment);
	bReady &= CultOverstrain(Model, ECultPath::Body);
	bReady &= CultClimb(Model, ECultPath::Essence, 15) && Model.TrySpend(ECultPath::Essence, 37.25);
	Model.Train(ECultPath::Essence, {4, 3});
	bReady &= CultClimb(Model, ECultPath::Soul, 4) && Model.TrySpend(ECultPath::Soul, 12.5);
	Model.RecordDemonstration(ECultPath::Soul, EMurimDaoDepth::Glimpse);
	Model.Train(ECultPath::Soul, {10, 6});
	bReady &= Model.ResolveBreakthrough(ECultPath::Soul, Model.BeginBreakthrough(ECultPath::Soul),
	                                    EMurimTrialOutcome::Failure);
	Model.Train(ECultPath::Soul, {0, 6});
	const int32 Trial = Model.BeginBreakthrough(ECultPath::Soul);
	if (!TestTrue(TEXT("A rich state"), bReady && Trial != 0))
	{
		return false;
	}
	First.Paths->SetActivity(ECultDoing::Rehabilitation, ECultPath::Body);
	First.PassHours(10);
	First.Paths->SetActivity(ECultDoing::Seclusion);
	First.PassHours(6);

	// Nobody has read the model since, so the save itself has to count the last six hours.
	TestTrue(TEXT("It is saved"), First.Paths->SaveToSlot(Slot.Name));
	TestTrue(TEXT("in the slot that was named"), UGameplayStatics::DoesSaveGameExist(Slot.Name, 0));

	TestTrue(TEXT("The other world has progress of its own"), CultClimb(Second.Model(), ECultPath::Body, 2));
	Second.Paths->SetActivity(ECultDoing::Circulation);
	Second.PassHours(30);
	TestTrue(TEXT("It is loaded"), Second.Paths->LoadFromSlot(Slot.Name));
	const FMurimCultivationState Saved = First.Model().GetState();
	const FMurimCultivationState Loaded = Second.Model().GetState();
	CultSame(*this, TEXT("Exactly the same state comes back"), Loaded, Saved);
	TestEqual(TEXT("Body keeps its rank"), Loaded.Paths[0].StagesEntered, 12);
	TestEqual(TEXT("and 38 hours of its injury"), Loaded.Paths[0].InjuryHoursLeft, 38.0, CultNear);
	TestEqual(TEXT("Essence keeps its rank"), Loaded.Paths[1].StagesEntered, 15);
	TestEqual(TEXT("its sessions"), Loaded.Paths[1].Sessions, 4);
	TestEqual(TEXT("its materials"), Loaded.Paths[1].Materials, 3);
	TestEqual(TEXT("and what was left in its reserve"), Loaded.Paths[1].Reserve, 62.75, CultNear);
	TestEqual(TEXT("Soul keeps its rank"), Loaded.Paths[2].StagesEntered, 4);
	TestEqual(TEXT("and the hours before the save"), Loaded.Paths[2].Reserve, 93.75, CultNear);
	TestEqual(TEXT("Its trial keeps its number"), Second.Model().GetActiveTrial(ECultPath::Soul), Trial);
	TestTrue(TEXT("A load goes on in a lull"), Second.Paths->GetActivity() == ECultDoing::Lull);

	First.Paths->SetActivity(ECultDoing::Lull);
	for (const FCultRig* Rig : {&First, &Second})
	{
		Rig->PassHours(1);
		TestTrue(TEXT("The trial succeeds"),
		         Rig->Model().ResolveBreakthrough(ECultPath::Soul, Trial, EMurimTrialOutcome::Success));
		Rig->Paths->SetActivity(ECultDoing::Rehabilitation, ECultPath::Body);
		Rig->PassHours(38);
		TestTrue(TEXT("The healed body enters realm 4"), CultClimb(Rig->Model(), ECultPath::Body, 13));
		TestTrue(TEXT("Essence goes on"), CultClimb(Rig->Model(), ECultPath::Essence, 16));
		Rig->Paths->SetActivity(ECultDoing::Circulation);
		Rig->PassHours(1);
	}
	CultSame(*this, TEXT("The loaded state carries on like the one never saved"), Second.Model().GetState(),
	         First.Model().GetState(), 1e-9);
	return !HasAnyErrors();
}

// T-ENG-59, EC-2: a save during a trial keeps that trial, with its materials spent once, and it ends once.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationTrialSaveT59Test, "Murim.Runtime.Cultivation.T_ENG_59_SavedInATrial",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationTrialSaveT59Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationRuntimeTest;
	const FCultSlot Slot;
	FCultRig Rig;
	if (!Rig.IsReady(*this) || !TestTrue(TEXT("Peak 1"), CultClimb(Rig.Model(), ECultPath::Essence, 4)))
	{
		return false;
	}
	constexpr ECultPath Path = ECultPath::Essence;
	Rig.Model().Train(Path, {10, 6});
	const int32 Trial = Rig.Model().BeginBreakthrough(Path);
	TestTrue(TEXT("A trial begins"), Trial != 0);
	TestTrue(TEXT("It is saved"), Rig.Paths->SaveToSlot(Slot.Name));
	const FMurimCultivationState Saved = Rig.Model().GetState();

	TestTrue(TEXT("It succeeds"), Rig.Model().ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Success));
	TestTrue(TEXT("The save is loaded over the success"), Rig.Paths->LoadFromSlot(Slot.Name));
	CultSame(*this, TEXT("The trial is under way again"), Rig.Model().GetState(), Saved);
	TestEqual(TEXT("with its number"), Rig.Model().GetActiveTrial(Path), Trial);
	TestTrue(TEXT("and takes no training"), Rig.Model().Train(Path, {10, 6}).IsZero());
	TestEqual(TEXT("No second trial begins"), Rig.Model().BeginBreakthrough(Path), 0);
	TestFalse(TEXT("A wrong number does not end it"),
	          Rig.Model().ResolveBreakthrough(Path, Trial + 1, EMurimTrialOutcome::Success));
	TestTrue(TEXT("The right one does"), Rig.Model().ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Failure));
	TestFalse(TEXT("once"), Rig.Model().ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Success));
	TestEqual(TEXT("The failure keeps the rank"), Rig.Model().GetRank(Path).StagesEntered, 4);
	TestTrue(TEXT("and costs six measures and no sessions"),
	         Rig.Model().GetRemainingCost(Path) == FMurimCultivationCost{0, 6});
	Rig.Model().Train(Path, {0, 6});
	const int32 Next = Rig.Model().BeginBreakthrough(Path);
	TestTrue(TEXT("The next trial has a new number"), Next != 0 && Next != Trial);

	TestTrue(TEXT("The save can be loaded again"), Rig.Paths->LoadFromSlot(Slot.Name));
	TestTrue(TEXT("and its trial won"), Rig.Model().ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Success));
	TestEqual(TEXT("which enters the next realm"), Rig.Model().GetRank(Path).StagesEntered, 5);
	TestFalse(TEXT("once"), Rig.Model().ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Success));
	TestEqual(TEXT("and no further"), Rig.Model().GetRank(Path).StagesEntered, 5);
	return !HasAnyErrors();
}

// T-ENG-59, EC-2: an injury on one path and a trial on another can be saved together, whichever paths they are.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationInjuryAndTrialT59Test,
                                 "Murim.Runtime.Cultivation.T_ENG_59_TrialBesideAnInjury",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationInjuryAndTrialT59Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationRuntimeTest;
	const FCultSlot Slot;
	FCultRig Rig;
	if (!Rig.IsReady(*this))
	{
		return false;
	}
	for (const ECultPath Hurt : CultPaths)
	{
		for (const ECultPath Tried : CultPaths)
		{
			if (Hurt == Tried)
			{
				continue;
			}
			const FString Case =
			    FString::Printf(TEXT("Path %d hurt, %d tried: "), static_cast<int32>(Hurt), static_cast<int32>(Tried));
			Rig.Paths->StartNewSession();
			const bool bReady = CultClimb(Rig.Model(), Hurt, 4) && CultClimb(Rig.Model(), Tried, 4) &&
			                    CultOverstrain(Rig.Model(), Hurt);
			Rig.Paths->SetActivity(ECultDoing::Rehabilitation, Hurt);
			Rig.PassHours(12);
			Rig.Model().Train(Tried, {10, 6});
			const int32 Trial = Rig.Model().BeginBreakthrough(Tried);
			if (!TestTrue(Case + TEXT("an injury and a trial"), bReady && Trial != 0))
			{
				continue;
			}
			const FMurimCultivationState Saved = Rig.Model().GetState();
			TestTrue(Case + TEXT("saved"), Rig.Paths->SaveToSlot(Slot.Name));
			Rig.Paths->StartNewSession();
			TestTrue(Case + TEXT("loaded"), Rig.Paths->LoadFromSlot(Slot.Name));
			CultSame(*this, Case + TEXT("the same state"), Rig.Model().GetState(), Saved);
			TestEqual(Case + TEXT("36 hours left"), Rig.Model().GetInjuryHoursLeft(Hurt), 36.0, CultNear);
			TestEqual(Case + TEXT("no trial on the hurt path"), Rig.Model().GetActiveTrial(Hurt), 0);
			TestTrue(Case + TEXT("the trial succeeds"),
			         Rig.Model().ResolveBreakthrough(Tried, Trial, EMurimTrialOutcome::Success));
			TestFalse(Case + TEXT("once"), Rig.Model().ResolveBreakthrough(Tried, Trial, EMurimTrialOutcome::Success));
			TestEqual(Case + TEXT("Early 2"), Rig.Model().GetRank(Tried).StagesEntered, 5);
			TestTrue(Case + TEXT("the injury stays"), Rig.Model().IsInjured(Hurt));
		}
	}
	return !HasAnyErrors();
}

// T-ENG-59: no time between saving and loading counts, on either side of the load.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationTimeAwayT59Test, "Murim.Runtime.Cultivation.T_ENG_59_TimeAway",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationTimeAwayT59Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationRuntimeTest;
	const FCultSlot Slot;
	FCultRig Rig;
	if (!Rig.IsReady(*this) || !CultStartEmpty(*this, Rig))
	{
		return false;
	}
	Rig.Paths->SetActivity(ECultDoing::Seclusion);
	Rig.PassHours(6);
	CultDrain(Rig.Model());
	Rig.PassHours(6);
	TestTrue(TEXT("It is saved"), Rig.Paths->SaveToSlot(Slot.Name));
	TestTrue(TEXT("A save leaves the activity"), Rig.Paths->GetActivity() == ECultDoing::Seclusion);
	Rig.PassHours(6);
	TestEqual(TEXT("and the time after it counts on"), Rig.Reserve(ECultPath::Soul), 12.5, CultNear);

	Rig.PassHours(24);
	TestTrue(TEXT("It is loaded a day later"), Rig.Paths->LoadFromSlot(Slot.Name));
	TestEqual(TEXT("The day is not credited"), Rig.Reserve(ECultPath::Soul), 6.25, CultNear);
	TestTrue(TEXT("The seclusion is over"), Rig.Paths->GetActivity() == ECultDoing::Lull);
	CultDrain(Rig.Model());
	Rig.PassTicks(900);
	TestEqual(TEXT("After the load a lull gives Blood Essence"), Rig.Reserve(ECultPath::Body), 50.0, CultNear);
	TestEqual(TEXT("and no Soul Essence"), Rig.Reserve(ECultPath::Soul), 0.0, CultNear);

	// A world whose clock is far behind the one that saved.
	FCultRig Young;
	if (!Young.IsReady(*this))
	{
		return false;
	}
	TestTrue(TEXT("It is loaded in a younger world"), Young.Paths->LoadFromSlot(Slot.Name));
	TestEqual(TEXT("which credits nothing either"), Young.Reserve(ECultPath::Soul), 6.25, CultNear);
	Young.Paths->SetActivity(ECultDoing::Seclusion);
	Young.PassHours(6);
	TestEqual(TEXT("and counts its own hours"), Young.Reserve(ECultPath::Soul), 12.5, CultNear);
	return !HasAnyErrors();
}

// T-ENG-59, EC-7: a missing, foreign or damaged save is refused, and time goes on for the present activity.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationBadSaveT59Test, "Murim.Runtime.Cultivation.T_ENG_59_BadSaves",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationBadSaveT59Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationRuntimeTest;
	AllowRefusalLogs(*this);
	const FCultSlot Slot;
	FCultRig Rig;
	if (!Rig.IsReady(*this) || !CultSetPresent(*this, Rig))
	{
		return false;
	}
	CultExpectRefusedLoad(*this, Rig, Slot.Name, TEXT("A missing slot"));
	CultExpectRefusedLoad(*this, Rig, FString(), TEXT("An empty name"));
	TestFalse(TEXT("Nothing is saved under an empty name"), Rig.Paths->SaveToSlot(FString()));

	// Sealed files with a wrong number in them. The same writer with the right numbers loads.
	auto PutChanged = [this, &Slot](int32 Schema, int32 Count)
	{
		UMurimCultivationSaveGame* Save = NewObject<UMurimCultivationSaveGame>();
		Save->Write(CultPossibleState());
		Save->SchemaVersion = Schema;
		Save->Paths.SetNum(Count);
		TestTrue(TEXT("The save is written"), Save->WriteToSlot(Slot.Name));
	};
	auto Loads = [this, &Rig, &Slot](const TCHAR* What)
	{
		TestTrue(What, Rig.Paths->LoadFromSlot(Slot.Name));
		CultSame(*this, What, Rig.Model().GetState(), CultPossibleState());
		return CultSetPresent(*this, Rig);
	};
	PutChanged(1, 3);
	if (!Loads(TEXT("Control: schema 1 with three paths loads")))
	{
		return false;
	}
	for (const int32 Schema : {0, 2, -1})
	{
		PutChanged(Schema, 3);
		CultExpectRefusedLoad(*this, Rig, Slot.Name, FString::Printf(TEXT("Schema %d"), Schema));
	}
	for (const int32 Count : {0, 1, 2, 4})
	{
		PutChanged(1, Count);
		CultExpectRefusedLoad(*this, Rig, Slot.Name, FString::Printf(TEXT("A save with %d paths"), Count));
	}

	// Files sealed here. A good one of our class loads, so the seal is right and only the content is judged.
	UMurimCultivationSaveGame* Good = NewObject<UMurimCultivationSaveGame>();
	Good->Write(CultPossibleState());
	TArray<uint8> Plain;
	TestTrue(TEXT("A good save becomes bytes"), UGameplayStatics::SaveGameToMemory(Good, Plain));
	TArray<uint8> Data = Plain;
	CultSeal(Data);
	TestTrue(TEXT("The sealed save is written"), Slot.PutBytes(Data));
	if (!Loads(TEXT("Control: a good save sealed here loads")))
	{
		return false;
	}
	TestTrue(TEXT("The unsealed save is written"), UGameplayStatics::SaveGameToSlot(Good, Slot.Name, 0));
	CultExpectRefusedLoad(*this, Rig, Slot.Name, TEXT("A good save without its seal"));

	Data.Reset();
	TestTrue(TEXT("A save of another kind becomes bytes"),
	         UGameplayStatics::SaveGameToMemory(NewObject<UEnhancedInputUserSettings>(), Data));
	CultSeal(Data);
	TestTrue(TEXT("It is written"), Slot.PutBytes(Data));
	CultExpectRefusedLoad(*this, Rig, Slot.Name, TEXT("A sealed save of another kind"));

	const int32 ClassName = CultFindText(Plain, "MurimCultivationSaveGame", 0);
	if (TestTrue(TEXT("The file names its class"), ClassName != INDEX_NONE))
	{
		Data = Plain;
		Data[ClassName] = 'X';
		CultSeal(Data);
		TestTrue(TEXT("It is written"), Slot.PutBytes(Data));
		CultExpectRefusedLoad(*this, Rig, Slot.Name, TEXT("A sealed save of an unknown kind"));
	}

	// Set up again, so that a save wrongly taken above does not fail here a second time.
	if (!CultSetPresent(*this, Rig))
	{
		return false;
	}
	Rig.PassHours(5);
	TestFalse(TEXT("One more refusal"), Rig.Paths->LoadFromSlot(Slot.Name + TEXT("_None")));
	Rig.PassHours(5);
	TestEqual(TEXT("The treatment runs through it, each hour once"), Rig.Model().GetInjuryHoursLeft(ECultPath::Soul),
	          38.0, CultNear);
	return !HasAnyErrors();
}

// T-ENG-59, EC-7: a good save cut at any length or with any byte changed is refused and changes nothing.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationCutSaveT59Test,
                                 "Murim.Runtime.Cultivation.T_ENG_59_CutAndFlippedSaves",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationCutSaveT59Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationRuntimeTest;
	AllowRefusalLogs(*this);
	const FCultSlot Slot;
	FCultRig Rig;
	if (!Rig.IsReady(*this) || !CultSetPresent(*this, Rig))
	{
		return false;
	}
	TArray<uint8> Whole;
	TestTrue(TEXT("A good save is written"), Slot.Put(CultPossibleState()));
	if (!TestTrue(TEXT("and read as bytes"),
	              UGameplayStatics::LoadDataFromSlot(Whole, Slot.Name, 0) && Whole.Num() > 200))
	{
		return false;
	}
	const FMurimCultivationState Present = Rig.Model().GetState();
	TArray<FString> Faults;
	auto Refuses = [this, &Slot, &Rig, &Present, &Faults](const TArray<uint8>& Data, const TCHAR* What, int32 At)
	{
		const bool bWritten = Slot.PutBytes(Data);
		const bool bLoaded = Rig.Paths->LoadFromSlot(Slot.Name);
		const bool bKept = CultDifference(Rig.Model().GetState(), Present).IsEmpty() &&
		                   Rig.Paths->GetActivity() == ECultDoing::Rehabilitation;
		if (!bWritten || bLoaded || !bKept)
		{
			Faults.Add(FString::Printf(TEXT("%s %d (%s)"), What, At,
			                           !bWritten ? TEXT("not written")
			                                     : (bLoaded ? TEXT("loaded") : TEXT("progress changed"))));
			CultSetPresent(*this, Rig);
		}
	};
	for (int32 Length = 0; Length < Whole.Num(); ++Length)
	{
		Refuses(TArray<uint8>(Whole.GetData(), Length), TEXT("cut to"), Length);
	}
	// Every byte of the header and of the seal, and every seventh between them.
	for (int32 At = 0; At < Whole.Num(); At += (At < 200 || At >= Whole.Num() - 11) ? 1 : 7)
	{
		TArray<uint8> Data = Whole;
		Data[At] ^= static_cast<uint8>(1 << (At % 8));
		Refuses(Data, TEXT("changed at"), At);
	}
	const int32 FaultCount = Faults.Num();
	Faults.SetNum(FMath::Min(FaultCount, 10));
	TestTrue(FString::Printf(TEXT("Every damaged save is refused. %d of %d bytes: %s"), FaultCount, Whole.Num(),
	                         *FString::Join(Faults, TEXT(", "))),
	         FaultCount == 0);

	TestTrue(TEXT("The whole file is written the same way"), Slot.PutBytes(Whole));
	TestTrue(TEXT("Control: and loads"), Rig.Paths->LoadFromSlot(Slot.Name));
	CultSame(*this, TEXT("as it was"), Rig.Model().GetState(), CultPossibleState());
	return !HasAnyErrors();
}

// T-ENG-59, AC-008: amounts without a short binary or decimal form come back to the last bit, also the second time.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationExactT59Test, "Murim.Runtime.Cultivation.T_ENG_59_ExactAmounts",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationExactT59Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationRuntimeTest;
	const FCultSlot Slot;
	FCultRig Rig;
	if (!Rig.IsReady(*this))
	{
		return false;
	}
	FMurimCultivationState State = CultPossibleState();
	State.Paths[0].Materials = 0;
	State.Paths[0].TrialsBegun = 2;
	State.Paths[0].Reserve = 100.0 / 7.0;
	State.Paths[0].InjuryHoursLeft = 48.0 / 7.0;
	State.Paths[1].Reserve = 1000.0 / 3.0;
	State.Paths[2].Reserve = 100.0 / 3.0;
	TestTrue(TEXT("The state is written"), Slot.Put(State));
	TestTrue(TEXT("and loaded"), Rig.Paths->LoadFromSlot(Slot.Name));
	CultSame(*this, TEXT("Exactly the same amounts"), Rig.Model().GetState(), State);
	TestTrue(TEXT("The subsystem saves it"), Rig.Paths->SaveToSlot(Slot.Name));
	Rig.Paths->StartNewSession();
	TestTrue(TEXT("and loads it"), Rig.Paths->LoadFromSlot(Slot.Name));
	CultSame(*this, TEXT("Exactly the same again"), Rig.Model().GetState(), State);
	TestTrue(TEXT("A third of a hundred is that very number"), Rig.Reserve(ECultPath::Soul) == 100.0 / 3.0);
	return !HasAnyErrors();
}

// T-ENG-59, AC-008: a state that play cannot reach is refused whole, on whichever path the fault is.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationImpossibleT59Test,
                                 "Murim.Runtime.Cultivation.T_ENG_59_ImpossibleStates",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationImpossibleT59Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationRuntimeTest;
	AllowRefusalLogs(*this);
	const FCultSlot Slot;
	FCultRig Rig;
	if (!Rig.IsReady(*this))
	{
		return false;
	}
	TestTrue(TEXT("The sound state is written"), Slot.Put(CultPossibleState()));
	TestTrue(TEXT("and loaded, so only the fault is judged below"), Rig.Paths->LoadFromSlot(Slot.Name));
	CultSame(*this, TEXT("It comes back as it was"), Rig.Model().GetState(), CultPossibleState());
	if (!CultSetPresent(*this, Rig))
	{
		return false;
	}

	struct FFault
	{
		const TCHAR* What;
		int32 Path;
		void (*Break)(FMurimCultivationPathState&);
	};
	using FState = FMurimCultivationPathState;
	const FFault Faults[] = {
	    {TEXT("A rank above the ladder"), 0, [](FState& S) { S.StagesEntered = 37; }},
	    {TEXT("A rank below the ladder"), 0, [](FState& S) { S.StagesEntered = -1; }},
	    {TEXT("Negative sessions"), 0, [](FState& S) { S.Sessions = -1; }},
	    {TEXT("Negative materials"), 1, [](FState& S) { S.Materials = -1; }},
	    {TEXT("A negative reserve"), 1, [](FState& S) { S.Reserve = -1.0; }},
	    {TEXT("A reserve that is no number"), 1,
	     [](FState& S) { S.Reserve = std::numeric_limits<double>::quiet_NaN(); }},
	    {TEXT("An endless reserve"), 2, [](FState& S) { S.Reserve = std::numeric_limits<double>::infinity(); }},
	    {TEXT("A negative injury"), 0, [](FState& S) { S.InjuryHoursLeft = -1.0; }},
	    {TEXT("An injury that is no number"), 0,
	     [](FState& S) { S.InjuryHoursLeft = std::numeric_limits<double>::quiet_NaN(); }},
	    {TEXT("An unknown depth"), 1, [](FState& S) { S.DemonstratedDepth = static_cast<EMurimDaoDepth>(6); }},
	    {TEXT("The last byte as a depth"), 1,
	     [](FState& S) { S.DemonstratedDepth = static_cast<EMurimDaoDepth>(255); }},
	    {TEXT("Realm 4 without its demonstration"), 1,
	     [](FState& S) { S.DemonstratedDepth = EMurimDaoDepth::Glimpse; }},
	    {TEXT("Fewer trials than realms"), 1, [](FState& S) { S.TrialsBegun = 3; }},
	    {TEXT("A trial under way that was never begun"), 2, [](FState& S) { S.TrialsBegun = 1; }},
	    {TEXT("Too many trials"), 1, [](FState& S) { S.TrialsBegun = 1000001; }},
	    {TEXT("A trial away from a threshold"), 1,
	     [](FState& S)
	     {
		     S.TrialsBegun = 5;
		     S.Sessions = 10;
		     S.Materials = 0;
		     S.bTrialActive = true;
	     }},
	    {TEXT("A trial with an injury"), 2, [](FState& S) { S.InjuryHoursLeft = 10.0; }},
	    {TEXT("A trial with materials in hand"), 2, [](FState& S) { S.Materials = 1; }},
	    {TEXT("An injury away from a threshold"), 1,
	     [](FState& S)
	     {
		     S.TrialsBegun = 5;
		     S.InjuryHoursLeft = 10.0;
	     }},
	    {TEXT("A trial without a session behind it"), 2, [](FState& S) { S.Sessions = 0; }},
	    {TEXT("An injury without a session behind it"), 0,
	     [](FState& S)
	     {
		     S.TrialsBegun = 2;
		     S.Sessions = 0;
		     S.Materials = 0;
		     S.InjuryHoursLeft = 10.0;
	     }},
	    {TEXT("An untrained path with a reserve"), 2,
	     [](FState& S)
	     {
		     S = FState{};
		     S.Reserve = 5.0;
	     }},
	    {TEXT("Work beyond the summit"), 0,
	     [](FState& S)
	     {
		     S.StagesEntered = 36;
		     S.Sessions = 1;
		     S.Materials = 0;
		     S.DemonstratedDepth = EMurimDaoDepth::Domain;
		     S.TrialsBegun = 9;
	     }},
	    {TEXT("Materials beyond the summit"), 0,
	     [](FState& S)
	     {
		     S.StagesEntered = 36;
		     S.Sessions = 0;
		     S.Materials = 1;
		     S.DemonstratedDepth = EMurimDaoDepth::Domain;
		     S.TrialsBegun = 9;
	     }},
	};
	for (const FFault& Fault : Faults)
	{
		FMurimCultivationState State = CultPossibleState();
		Fault.Break(State.Paths[Fault.Path]);
		TestTrue(TEXT("The faulty state is written"), Slot.Put(State));
		CultExpectRefusedLoad(*this, Rig, Slot.Name, Fault.What);
	}
	return !HasAnyErrors();
}

// T-ENG-59: the save object holds the three paths in order, however often it is written.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationSaveObjectT59Test, "Murim.Runtime.Cultivation.T_ENG_59_SaveObject",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationSaveObjectT59Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationRuntimeTest;
	AllowRefusalLogs(*this);
	UMurimCultivationSaveGame* Save = NewObject<UMurimCultivationSaveGame>();
	Save->Write(FMurimCultivationState{});
	Save->Write(CultPossibleState());
	TestEqual(TEXT("The schema"), Save->SchemaVersion, 1);
	if (!TestEqual(TEXT("Three paths after two writes"), Save->Paths.Num(), 3))
	{
		return false;
	}
	TestEqual(TEXT("Body is first"), Save->Paths[0].Materials, 6);
	TestEqual(TEXT("Essence is second"), Save->Paths[1].StagesEntered, 14);
	TestTrue(TEXT("Soul is third"), Save->Paths[2].bTrialActive);
	FMurimCultivationState Read;
	const FCultSlot Slot;
	TestNull(TEXT("A missing slot gives nothing"), UMurimCultivationSaveGame::ReadFromSlot(Slot.Name));
	TestTrue(TEXT("It is written"), Save->WriteToSlot(Slot.Name));
	const UMurimCultivationSaveGame* Back = UMurimCultivationSaveGame::ReadFromSlot(Slot.Name);
	if (TestNotNull(TEXT("and comes back"), Back))
	{
		TestTrue(TEXT("with three paths"), Back->SchemaVersion == 1 && Back->Read(Read));
		CultSame(*this, TEXT("that are the same"), Read, CultPossibleState());
	}
	// Four zero bytes are the checksum of nothing at all.
	for (int32 Length = 0; Length <= 4; ++Length)
	{
		for (const uint8 Byte : {uint8(0), uint8(255)})
		{
			TArray<uint8> Data;
			Data.Init(Byte, Length);
			TestTrue(TEXT("The short file is written"), Slot.PutBytes(Data));
			TestNull(FString::Printf(TEXT("%d bytes of %d give nothing"), Length, static_cast<int32>(Byte)),
			         UMurimCultivationSaveGame::ReadFromSlot(Slot.Name));
		}
	}
	Read = FMurimCultivationState{};
	TestTrue(TEXT("It reads back"), Save->Read(Read));
	CultSame(*this, TEXT("as it was"), Read, CultPossibleState());
	Save->Paths.SetNum(2);
	TestFalse(TEXT("Two paths are refused"), Save->Read(Read));
	Save->Paths.SetNum(4);
	TestFalse(TEXT("Four paths are refused"), Save->Read(Read));
	return !HasAnyErrors();
}

// T-ENG-60: every development command does what the table says, to the world it is typed in.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationCommandsT60Test, "Murim.Runtime.Cultivation.T_ENG_60_Commands",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationCommandsT60Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationRuntimeTest;
	FCultRig Rig;
	FCultRig Other;
	if (!Rig.IsReady(*this) || !Other.IsReady(*this))
	{
		return false;
	}
	auto Run = [this, &Rig](const TCHAR* Rest) { return CultRun(*this, Rig, Rest); };
	auto Path = [&Rig](ECultPath Which) { return Rig.Model().GetState().Paths[static_cast<int32>(Which)]; };

	// Training, a refused trial and a success.
	FString Printed = Run(TEXT("Train BODY 4 1"));
	TestEqual(TEXT("Four sessions"), Path(ECultPath::Body).Sessions, 4);
	TestEqual(TEXT("One measure"), Path(ECultPath::Body).Materials, 1);
	Printed = Run(TEXT("Begin body"));
	TestEqual(TEXT("An unpaid trial does not begin"), Rig.Model().GetActiveTrial(ECultPath::Body), 0);
	TestTrue(TEXT("What is missing is printed: ") + Printed,
	         Printed.Contains(TEXT("6")) && Printed.Contains(TEXT("5")));
	Printed = Run(TEXT("Train body 25 27"));
	TestEqual(TEXT("Only the need is used: sessions"), Path(ECultPath::Body).Sessions, 10);
	TestEqual(TEXT("and materials"), Path(ECultPath::Body).Materials, 6);
	TestTrue(TEXT("What was used is printed: ") + Printed, Printed.Contains(TEXT("6")) && Printed.Contains(TEXT("5")));
	TestEqual(TEXT("Paying does not enter a realm"), Path(ECultPath::Body).StagesEntered, 0);
	Run(TEXT("Begin Body"));
	TestTrue(TEXT("The trial begins"), Path(ECultPath::Body).bTrialActive);
	TestEqual(TEXT("and spends the materials"), Path(ECultPath::Body).Materials, 0);
	Run(TEXT("Resolve bODY success"));
	TestEqual(TEXT("Success enters Early 1"), Path(ECultPath::Body).StagesEntered, 1);
	TestFalse(TEXT("and ends the trial"), Path(ECultPath::Body).bTrialActive);

	// Failure and overstrain on another path.
	Run(TEXT("Train soul 10 6"));
	Run(TEXT("Begin soul"));
	Run(TEXT("Resolve soul failure"));
	TestEqual(TEXT("A failure keeps the rank"), Path(ECultPath::Soul).StagesEntered, 0);
	TestEqual(TEXT("and the sessions"), Path(ECultPath::Soul).Sessions, 10);
	TestEqual(TEXT("but not the materials"), Path(ECultPath::Soul).Materials, 0);
	TestFalse(TEXT("and does not injure"), Rig.Model().IsInjured(ECultPath::Soul));
	Run(TEXT("Train soul 0 6"));
	Run(TEXT("Begin soul"));
	Run(TEXT("Resolve soul overstrain"));
	TestEqual(TEXT("An overstrain needs 48 hours"), Rig.Model().GetInjuryHoursLeft(ECultPath::Soul), 48.0, CultNear);

	// Demonstrations. A shallower one changes nothing.
	const TPair<const TCHAR*, EMurimDaoDepth> Depths[] = {
	    {TEXT("Prove essence glimpse"), EMurimDaoDepth::Glimpse},
	    {TEXT("Prove essence understanding"), EMurimDaoDepth::Understanding},
	    {TEXT("Prove essence embodiment"), EMurimDaoDepth::Embodiment},
	    {TEXT("Prove essence domain"), EMurimDaoDepth::Domain},
	    {TEXT("Prove essence unity"), EMurimDaoDepth::Unity},
	    {TEXT("Prove essence glimpse"), EMurimDaoDepth::Unity}};
	for (const TPair<const TCHAR*, EMurimDaoDepth>& Row : Depths)
	{
		Run(Row.Key);
		TestTrue(FString(Row.Key) + TEXT(" is recorded"), Path(ECultPath::Essence).DemonstratedDepth == Row.Value);
	}
	TestTrue(TEXT("on that path only"), Path(ECultPath::Body).DemonstratedDepth == EMurimDaoDepth::None &&
	                                        Path(ECultPath::Soul).DemonstratedDepth == EMurimDaoDepth::None);

	// The gate of realm 4 is the only thing missing.
	TestTrue(TEXT("Peak 3"), CultClimb(Rig.Model(), ECultPath::Body, 12));
	Run(TEXT("Train body 10 6"));
	Printed = Run(TEXT("Begin body"));
	TestEqual(TEXT("The gate holds"), Rig.Model().GetActiveTrial(ECultPath::Body), 0);
	TestTrue(TEXT("and is named: ") + Printed, Printed.Contains(TEXT("Understanding")));
	Run(TEXT("Prove body understanding"));
	Run(TEXT("Begin body"));
	TestTrue(TEXT("The gate opens"), Rig.Model().GetActiveTrial(ECultPath::Body) != 0);
	Run(TEXT("Resolve body success"));
	TestEqual(TEXT("Early 4"), Path(ECultPath::Body).StagesEntered, 13);

	// Show names every path and rank and changes nothing.
	const FMurimCultivationState BeforeShow = Rig.Model().GetState();
	Printed = Run(TEXT("Show"));
	for (const TCHAR* Word : {TEXT("Body"), TEXT("Marrow Cleansing"), TEXT("Essence"), TEXT("Soul"), TEXT("Untrained")})
	{
		TestTrue(FString::Printf(TEXT("Show prints '%s': %s"), Word, *Printed), Printed.Contains(Word));
	}
	CultSame(*this, TEXT("Show changes nothing"), Rig.Model().GetState(), BeforeShow);

	// Activities. Body is injured too, so a treated path that is ignored would show.
	const TPair<const TCHAR*, ECultDoing> Activities[] = {
	    {TEXT("Activity combat"), ECultDoing::Combat},
	    {TEXT("Activity rest"), ECultDoing::Rest},
	    {TEXT("Activity circulation"), ECultDoing::Circulation},
	    {TEXT("Activity seclusion"), ECultDoing::Seclusion},
	    {TEXT("Activity lull"), ECultDoing::Lull},
	};
	for (const TPair<const TCHAR*, ECultDoing>& Row : Activities)
	{
		Run(Row.Key);
		TestTrue(FString(Row.Key) + TEXT(" is set"), Rig.Paths->GetActivity() == Row.Value);
	}
	TestTrue(TEXT("Peak 4 with an injury"),
	         CultClimb(Rig.Model(), ECultPath::Body, 16) && CultOverstrain(Rig.Model(), ECultPath::Body));
	Run(TEXT("Activity rehabilitation SOUL"));
	TestTrue(TEXT("Rehabilitation is set"), Rig.Paths->GetActivity() == ECultDoing::Rehabilitation);
	Rig.PassHours(3);
	TestEqual(TEXT("The soul is treated"), Rig.Model().GetInjuryHoursLeft(ECultPath::Soul), 45.0, CultNear);
	TestEqual(TEXT("and the body is not"), Rig.Model().GetInjuryHoursLeft(ECultPath::Body), 48.0, CultNear);

	CultSame(*this, TEXT("The other world is untouched"), Other.Model().GetState(), FMurimCultivationState{});
	TestTrue(TEXT("and still in a lull"), Other.Paths->GetActivity() == ECultDoing::Lull);
	return !HasAnyErrors();
}

// T-ENG-60: Show prints the values of every path beside their own labels.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationShowT60Test, "Murim.Runtime.Cultivation.T_ENG_60_WhatShowPrints",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationShowT60Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationRuntimeTest;
	FCultRig Rig;
	if (!Rig.IsReady(*this))
	{
		return false;
	}
	// Body: Peak 5 with 37 hours of injury and 29 of 50 left.
	bool bReady = CultClimb(Rig.Model(), ECultPath::Body, 20) && CultOverstrain(Rig.Model(), ECultPath::Body);
	Rig.Paths->SetActivity(ECultDoing::Rehabilitation, ECultPath::Body);
	Rig.PassHours(11);
	bReady &= Rig.Model().TrySpend(ECultPath::Body, 21.0);
	// Essence: Peak 6 with 53 of about 5,382. It lacks 8 sessions, 3 measures and Embodiment, and shows Understanding.
	bReady &= CultClimb(Rig.Model(), ECultPath::Essence, 24) && Rig.Model().TrySpend(ECultPath::Essence, 47.0);
	Rig.Model().Train(ECultPath::Essence, {2, 3});
	// Soul: Peak 2 in its fifth trial, after two that failed, with 41 of 100.
	bReady &= CultClimb(Rig.Model(), ECultPath::Soul, 8) && Rig.Model().TrySpend(ECultPath::Soul, 59.0);
	for (int32 Failure = 0; Failure < 2; ++Failure)
	{
		Rig.Model().Train(ECultPath::Soul, {10, 6});
		const int32 Trial = Rig.Model().BeginBreakthrough(ECultPath::Soul);
		bReady &= Rig.Model().ResolveBreakthrough(ECultPath::Soul, Trial, EMurimTrialOutcome::Failure);
	}
	Rig.Model().Train(ECultPath::Soul, {10, 6});
	const int32 SoulTrial = Rig.Model().BeginBreakthrough(ECultPath::Soul);
	if (!TestTrue(TEXT("Three paths with different values"), bReady && SoulTrial == 5))
	{
		return false;
	}

	const FString Printed = CultRun(*this, Rig, TEXT("Show"));
	auto Expect = [this, &Printed](const TCHAR* What, bool bFound)
	{ TestTrue(bFound ? FString(What) : FString::Printf(TEXT("%s, in:\n%s"), What, *Printed), bFound); };
	const FString Body = CultSection(Printed, ECultPath::Body);
	const FString Essence = CultSection(Printed, ECultPath::Essence);
	const FString Soul = CultSection(Printed, ECultPath::Soul);
	Expect(TEXT("Every path has a line of its own"), !Body.IsEmpty() && !Essence.IsEmpty() && !Soul.IsEmpty());
	Expect(TEXT("Realm names and stages"),
	       CultSays(Body, {TEXT("Blood Refinement")}) && CultSays(Essence, {TEXT("Void Refinement")}) &&
	           CultSays(Soul, {TEXT("Spiritual Perception")}) && CultSays(Body, {TEXT("Peak")}) &&
	           CultSays(Essence, {TEXT("Peak")}) && CultSays(Soul, {TEXT("Peak")}));
	Expect(TEXT("Body is in realm 5"), CultFindNumber(Body, 5, {TEXT("realm"), TEXT("Body")}) != INDEX_NONE);
	Expect(TEXT("Essence is in realm 6"), CultFindNumber(Essence, 6, {TEXT("realm"), TEXT("Essence")}) != INDEX_NONE);
	Expect(TEXT("Soul is in realm 2"), CultFindNumber(Soul, 2, {TEXT("realm"), TEXT("Soul")}) != INDEX_NONE);

	const FCultWords Sessions = {TEXT("session")};
	const FCultWords Materials = {TEXT("material"), TEXT("measure")};
	Expect(TEXT("Essence lacks 8 sessions and 3 measures"),
	       CultInOrder(CultFindWord(Essence, Sessions), CultFindWord(Essence, Materials),
	                   CultFindNumber(Essence, 8, Sessions), CultFindNumber(Essence, 3, Materials)));
	FCultWords Needed = {TEXT("need"), TEXT("requir"), TEXT("ask")};
	if (!CultSays(Essence, Needed))
	{
		Needed = {TEXT("gate")};
	}
	Expect(TEXT("Embodiment is needed and Understanding shown"),
	       CultInOrder(CultFindWord(Essence, Needed),
	                   CultFindWord(Essence, {TEXT("shown"), TEXT("demonstrat"), TEXT("proved"), TEXT("proven")}),
	                   CultFindWord(Essence, {TEXT("Embodiment")}), CultFindWord(Essence, {TEXT("Understanding")})));

	const FCultWords Reserve = {TEXT("reserve"), TEXT("blood"), TEXT("essence"), TEXT("capacity")};
	auto Holds = [&Reserve](const FString& Section, double Left, double Full)
	{
		const int32 LeftAt = CultFindNumber(Section, Left, Reserve);
		const int32 FullAt = CultFindNumber(Section, Full, Reserve, Full > 1000.0 ? 1.0 : 0.01);
		return LeftAt != INDEX_NONE && FullAt != INDEX_NONE && LeftAt < FullAt;
	};
	Expect(TEXT("Body holds 29 of 50"), Holds(Body, 29.0, 50.0));
	Expect(TEXT("Essence holds 53 of 5,382"), Holds(Essence, 53.0, 5381.737));
	Expect(TEXT("Soul holds 41 of 100"), Holds(Soul, 41.0, 100.0));

	const FCultWords Injury = {TEXT("injur"), TEXT("rehabilit"), TEXT("treat"), TEXT("heal")};
	Expect(TEXT("Body needs 37 hours of treatment"), CultFindNumber(Body, 37, Injury) != INDEX_NONE);
	Expect(TEXT("Soul is in trial 5"), CultFindNumber(Soul, 5, {TEXT("trial")}) != INDEX_NONE);
	return !HasAnyErrors();
}

// T-ENG-60: Begin names every thing that is missing, and Resolve tells whether a trial ended.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationReasonsT60Test,
                                 "Murim.Runtime.Cultivation.T_ENG_60_WhatBeginAndResolvePrint",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationReasonsT60Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationRuntimeTest;
	FCultRig Rig;
	if (!Rig.IsReady(*this))
	{
		return false;
	}
	const FCultWords Sessions = {TEXT("session")};
	const FCultWords Materials = {TEXT("material"), TEXT("measure")};
	const FCultWords Injured = {TEXT("injur"), TEXT("rehabilit"), TEXT("treat"), TEXT("heal")};
	const FCultWords UnderWay = {TEXT("under way"), TEXT("underway"), TEXT("already"),
	                             TEXT("active"),    TEXT("running"),  TEXT("in progress")};
	TArray<FString> Refusals;
	auto Begin = [this, &Rig, &Refusals](const TCHAR* Rest)
	{
		const FMurimCultivationState Before = Rig.Model().GetState();
		const FString Printed = CultRun(*this, Rig, Rest);
		CultSame(*this, FString(Rest) + TEXT(" is refused and costs nothing"), Rig.Model().GetState(), Before);
		Refusals.Add(Printed);
		return Printed;
	};

	bool bReady = CultClimb(Rig.Model(), ECultPath::Body, 1);
	FString Printed = Begin(TEXT("Begin body"));
	TestTrue(TEXT("Not at a threshold: ") + Printed, CultSays(Printed, {TEXT("threshold"), TEXT("peak")}));

	bReady &= CultClimb(Rig.Model(), ECultPath::Body, 12);
	Rig.Model().Train(ECultPath::Body, {2, 3});
	Printed = Begin(TEXT("Begin body"));
	TestTrue(TEXT("Missing training and demonstration, both named: ") + Printed,
	         CultFindNumber(Printed, 8, Sessions) != INDEX_NONE &&
	             CultFindNumber(Printed, 3, Materials) != INDEX_NONE && CultSays(Printed, {TEXT("Understanding")}));
	TestFalse(TEXT("No injury is claimed: ") + Printed, CultSays(Printed, Injured));

	Rig.Model().Train(ECultPath::Body, {10, 6});
	Printed = Begin(TEXT("Begin body"));
	TestTrue(TEXT("Only the demonstration is missing: ") + Printed, CultSays(Printed, {TEXT("Understanding")}));
	TestFalse(TEXT("and no injury: ") + Printed, CultSays(Printed, Injured));

	Rig.Model().Train(ECultPath::Soul, {10, 0});
	Printed = Begin(TEXT("Begin soul"));
	TestTrue(TEXT("Only materials are missing: ") + Printed, CultFindNumber(Printed, 6, Materials) != INDEX_NONE);
	TestFalse(TEXT("and no demonstration: ") + Printed, CultSays(Printed, {TEXT("Understanding")}));

	const FString NoTrial = CultRun(*this, Rig, TEXT("Resolve soul success"));
	TestTrue(TEXT("Resolve says that no trial ended: ") + NoTrial,
	         CultSays(NoTrial, {TEXT("no "), TEXT("not"), TEXT("none"), TEXT("n't")}));

	bReady &= CultOverstrain(Rig.Model(), ECultPath::Soul);
	Printed = Begin(TEXT("Begin soul"));
	TestTrue(TEXT("The injury is named, and the materials as well: ") + Printed,
	         CultSays(Printed, Injured) && CultFindNumber(Printed, 6, Materials) != INDEX_NONE);

	Rig.Model().Train(ECultPath::Essence, {10, 6});
	const int32 First = Rig.Model().BeginBreakthrough(ECultPath::Essence);
	Printed = Begin(TEXT("Begin essence"));
	TestTrue(TEXT("The trial under way is named: ") + Printed,
	         CultSays(Printed, UnderWay) && CultSays(Printed, {TEXT("trial")}));
	TestTrue(TEXT("Every state was reached"), bReady && First != 0);
	for (int32 A = 0; A < Refusals.Num(); ++A)
	{
		for (int32 B = A + 1; B < Refusals.Num(); ++B)
		{
			TestTrue(TEXT("Each reason reads differently: ") + Refusals[A], Refusals[A] != Refusals[B]);
		}
	}

	const FString Ended = CultRun(*this, Rig, TEXT("Resolve essence success"));
	TestEqual(TEXT("The trial has ended"), Rig.Model().GetRank(ECultPath::Essence).StagesEntered, 1);
	const FString Again = CultRun(*this, Rig, TEXT("Resolve essence success"));
	TestFalse(TEXT("An ended trial is reported"), Ended.IsEmpty());
	TestTrue(TEXT("and not when there was none: ") + Ended + Again, !Again.IsEmpty() && Ended != Again);
	return !HasAnyErrors();
}

// T-ENG-60: Save and Load use the slot that is named. The usual slot belongs to the developer, so no test writes it.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationSaveCommandsT60Test,
                                 "Murim.Runtime.Cultivation.T_ENG_60_SaveAndLoadCommands",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationSaveCommandsT60Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationRuntimeTest;
	AllowRefusalLogs(*this);
	const FCultSlot Slot;
	const FCultSlot Unused;
	FCultRig Rig;
	if (!Rig.IsReady(*this) || !CultSetPresent(*this, Rig))
	{
		return false;
	}
	const FMurimCultivationState Saved = Rig.Model().GetState();
	CultRun(*this, Rig, TEXT("Load ") + Slot.Name);
	CultSame(*this, TEXT("Without a save Load keeps the progress"), Rig.Model().GetState(), Saved);
	TestTrue(TEXT("and the activity"), Rig.Paths->GetActivity() == ECultDoing::Rehabilitation);

	CultRun(*this, Rig, TEXT("Save ") + Slot.Name);
	TestTrue(TEXT("Save fills the named slot"), UGameplayStatics::DoesSaveGameExist(Slot.Name, 0));
	CultSame(*this, TEXT("and changes nothing"), Rig.Model().GetState(), Saved);
	TestTrue(TEXT("Progress after the save"), CultClimb(Rig.Model(), ECultPath::Body, 5));
	Rig.PassHours(5);
	const FMurimCultivationState Later = Rig.Model().GetState();
	CultRun(*this, Rig, TEXT("Load ") + Unused.Name);
	CultSame(*this, TEXT("Load looks in the named slot only"), Rig.Model().GetState(), Later);
	CultRun(*this, Rig, TEXT("Load ") + Slot.Name);
	CultSame(*this, TEXT("Load brings the saved state back"), Rig.Model().GetState(), Saved);
	TestTrue(TEXT("in a lull"), Rig.Paths->GetActivity() == ECultDoing::Lull);

	// The usual slot is only read. Whatever is or is not in it, the state afterwards is a sound one.
	CultRun(*this, Rig, TEXT("Load"));
	FMurimCultivationModel Judge(Rig.Model().GetConfig());
	TestTrue(TEXT("Load without a name leaves a sound state"), Judge.RestoreState(Rig.Model().GetState()));
	return !HasAnyErrors();
}

// T-ENG-60, rule 5: the millionth trial of a path begins, and the one after it is refused with a reason.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationLastTrialT60Test,
                                 "Murim.Runtime.Cultivation.T_ENG_60_AfterAMillionTrials",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationLastTrialT60Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationRuntimeTest;
	const FCultSlot Slot;
	FCultRig Rig;
	if (!Rig.IsReady(*this))
	{
		return false;
	}
	auto ExpectRefused = [this, &Rig](const TCHAR* When)
	{
		const FMurimCultivationState Before = Rig.Model().GetState();
		const FString Printed = CultRun(*this, Rig, TEXT("Begin body"));
		CultSame(*this, FString(When) + TEXT(" no trial begins and nothing is spent"), Rig.Model().GetState(), Before);
		TestTrue(FString(When) + TEXT(" the reason is named: ") + Printed,
		         CultSays(Printed, {TEXT("million"), TEXT("1000000"), TEXT("1,000,000"), TEXT("limit"), TEXT("at most"),
		                            TEXT("no more"), TEXT("any more"), TEXT("too many")}));
	};
	FMurimCultivationState State = CultPossibleState(); // its body is ready for a trial
	State.Paths[0].TrialsBegun = 1000000;
	TestTrue(TEXT("A save with a million trials is written"), Slot.Put(State));
	TestTrue(TEXT("and loaded"), Rig.Paths->LoadFromSlot(Slot.Name));
	ExpectRefused(TEXT("After a million trials"));

	State.Paths[0].TrialsBegun = 999999;
	TestTrue(TEXT("A save with one trial less is written"), Slot.Put(State));
	TestTrue(TEXT("and loaded"), Rig.Paths->LoadFromSlot(Slot.Name));
	CultRun(*this, Rig, TEXT("Begin body"));
	TestEqual(TEXT("The millionth trial begins"), Rig.Model().GetActiveTrial(ECultPath::Body), 1000000);
	CultRun(*this, Rig, TEXT("Resolve body failure"));
	Rig.Model().Train(ECultPath::Body, {0, 6});
	ExpectRefused(TEXT("After the millionth"));
	return !HasAnyErrors();
}

// T-ENG-60: a missing, extra or unreadable argument prints something and changes nothing.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCultivationBadCommandsT60Test, "Murim.Runtime.Cultivation.T_ENG_60_BadArguments",
                                 MurimCultivationRuntimeTest::CultFlags)
bool FMurimCultivationBadCommandsT60Test::RunTest(const FString& Parameters)
{
	using namespace MurimCultivationRuntimeTest;
	const FCultSlot Slot;
	FCultRig Rig;
	if (!Rig.IsReady(*this))
	{
		return false;
	}

	// Body could begin a trial, Essence is in one and Soul could train, so a command that slips through shows.
	bool bReady = CultClimb(Rig.Model(), ECultPath::Body, 4);
	Rig.Model().Train(ECultPath::Body, {10, 6});
	Rig.Model().Train(ECultPath::Essence, {10, 6});
	bReady &= Rig.Model().BeginBreakthrough(ECultPath::Essence) != 0;
	Rig.Paths->SetActivity(ECultDoing::Seclusion);
	if (!TestTrue(TEXT("Something to lose on every path"), bReady))
	{
		return false;
	}
	const FMurimCultivationState Before = Rig.Model().GetState();
	auto Refuses = [this, &Rig, &Before](const FString& Rest)
	{
		const FString Printed = CultRun(*this, Rig, Rest);
		TestTrue(Rest + TEXT(" prints the usage: ") + Printed,
		         CultSays(Printed, {TEXT("usage"), TEXT("Murim.Cultivation.")}));
		CultSame(*this, Rest + TEXT(" changes nothing"), Rig.Model().GetState(), Before);
		TestTrue(Rest + TEXT(" leaves the activity"), Rig.Paths->GetActivity() == ECultDoing::Seclusion);
	};
	for (const TCHAR* Rest : {
	         TEXT("Show body"),
	         TEXT("Train"),
	         TEXT("Train soul"),
	         TEXT("Train soul 5"),
	         TEXT("Train soul 5 3 1"),
	         TEXT("Train mind 5 3"),
	         TEXT("Train 2 5 3"),
	         TEXT("Train soul five 3"),
	         TEXT("Train soul 5 three"),
	         TEXT("Train soul 5x 3"),
	         TEXT("Train soul 5 3x"),
	         TEXT("Prove"),
	         TEXT("Prove soul"),
	         TEXT("Prove domain"),
	         TEXT("Prove soul wisdom"),
	         TEXT("Prove soul 3"),
	         TEXT("Prove mind domain"),
	         TEXT("Prove soul domain unity"),
	         TEXT("Begin"),
	         TEXT("Begin mind"),
	         TEXT("Begin 0"),
	         TEXT("Begin body now"),
	         TEXT("Resolve"),
	         TEXT("Resolve essence"),
	         TEXT("Resolve success"),
	         TEXT("Resolve essence maybe"),
	         TEXT("Resolve essence 0"),
	         TEXT("Resolve mind success"),
	         TEXT("Resolve essence success now"),
	         TEXT("Activity"),
	         TEXT("Activity sleep"),
	         TEXT("Activity 2"),
	         TEXT("Activity rest body"),
	         TEXT("Activity rehabilitation"),
	         TEXT("Activity rehabilitation mind"),
	         TEXT("Activity rehabilitation body soul"),
	         TEXT("Train bo 1 1"), // names are whole words
	         TEXT("Train so 1 1"),
	         TEXT("Train souls 1 1"),
	         TEXT("Prove so domain"),
	         TEXT("Prove soul dom"),
	         TEXT("Prove soul domains"),
	         TEXT("Begin b"),
	         TEXT("Begin bo"),
	         TEXT("Resolve ess success"),
	         TEXT("Resolve essence s"),
	         TEXT("Resolve essence over"),
	         TEXT("Activity r"),
	         TEXT("Activity circ"),
	         TEXT("Activity rehab soul"),
	         TEXT("Activity rehabilitation so"),
	     })
	{
		Refuses(Rest);
	}
	Refuses(TEXT("Save ") + Slot.Name + TEXT(" more"));
	TestFalse(TEXT("Save with two arguments writes nothing"), UGameplayStatics::DoesSaveGameExist(Slot.Name, 0));

	// These are well formed and still have nothing to act on.
	for (const TCHAR* Rest : {TEXT("Resolve soul success"), TEXT("Resolve body overstrain"), TEXT("Begin essence")})
	{
		CultRun(*this, Rig, Rest);
		CultSame(*this, FString(Rest) + TEXT(" changes nothing"), Rig.Model().GetState(), Before);
	}

	TestTrue(TEXT("A good save lies in the slot"), Slot.Put(CultPossibleState()));
	Refuses(TEXT("Load ") + Slot.Name + TEXT(" more"));
	CultRun(*this, Rig, TEXT("Load ") + Slot.Name);
	CultSame(*this, TEXT("Control: Load with the name alone takes it"), Rig.Model().GetState(), CultPossibleState());
	return !HasAnyErrors();
}

#endif // WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING
