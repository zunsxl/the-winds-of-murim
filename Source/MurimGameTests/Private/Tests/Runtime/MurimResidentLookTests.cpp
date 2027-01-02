#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "HAL/FileManager.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Guid.h"
#include "Misc/Paths.h"
#include "Residents/MurimResidentActor.h"
#include "Residents/MurimResidentAnimInstance.h"
#include "Residents/MurimResidentLook.h"
#include "Residents/MurimResidentNavigationSubsystem.h"
#include "Residents/MurimResidentPlayer.h"
#include "Residents/MurimResidentSubsystem.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"

/** T-ENG-87 checks the catalogue and population. T-ENG-88 applies it to the imported cast. */
namespace MurimLookTests
{
constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                       EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;
constexpr int32 CastSize = FMurimResidentsConfig::CastSize;
// Check the shader contract independently of the writer.
constexpr int32 FirstLookSlot = 12;
constexpr int32 LastLookSlot = 25;

bool CheckPopulation(FAutomationTestBase& Test, const FMurimResidentLooks& Looks)
{
	const FString Folder = UMurimConfigFileLoader::ResolveDataFilePath(MurimDataFiles::PopulationFolder);
	TSet<int32> Seen;
	for (int32 District = 1; District <= 6; ++District)
	{
		const FString File = FString::Printf(TEXT("Residents_D%d.json"), District);
		TSharedPtr<FJsonObject> Root;
		FString Fault;
		if (!Test.TestTrue(File, UMurimConfigFileLoader::LoadBoundedJsonFromDisk(Folder / File, File, Root, Fault)))
		{
			return false;
		}
		for (const TSharedPtr<FJsonValue>& Row : Root->GetArrayField(TEXT("rows")))
		{
			const TSharedPtr<FJsonObject> Person = Row->AsObject();
			if (!Test.TestTrue(TEXT("Resident row is an object"), Person.IsValid()))
			{
				return false;
			}
			const int32 Id = Person->GetIntegerField(TEXT("id"));
			const FMurimResidentLook* Look = Looks.Find(Id);
			Test.TestTrue(FString::Printf(TEXT("Resident %d has their assigned model"), Id),
			              Id >= 1 && Id <= 250 && !Seen.Contains(Id) && Look &&
			                  Look->Model == Person->GetIntegerField(TEXT("model")));
			Seen.Add(Id);
		}
	}
	return Test.TestEqual(TEXT("All six districts"), Seen.Num(), 250);
}

FString TempPath()
{
	return FPaths::ProjectSavedDir() / TEXT("Automation") /
	       FString::Printf(TEXT("Looks_%s.json"), *FGuid::NewGuid().ToString());
}

/** Known text for single-field mutations independent of the shipped file's whitespace and palette. */
FString Sample()
{
	FString Text = TEXT("{\"schemaVersion\":1,\"rows\":[");
	for (int32 Id = 1; Id <= FMurimResidentLooks::Count; ++Id)
	{
		const bool bBase = Id <= CastSize;
		Text += FString::Printf(
		    TEXT("%s{\"id\":%d,\"model\":%d,\"main\":\"%06x\",\"layer\":\"000000\","
		         "\"trim\":\"000000\",\"hair\":%d,\"weather\":0,\"wear\":0,\"carry\":0,\"height\":100}"),
		    Id == 1 ? TEXT("") : TEXT(","), Id, bBase ? Id : 24, static_cast<uint32>(bBase ? 0 : Id), bBase ? 0 : 1);
	}
	return Text + TEXT("]}");
}
} // namespace MurimLookTests

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentLookDataTest, "MurimGame.Runtime.Residents.T_ENG_87_LookData",
                                 MurimLookTests::Flags)
bool FMurimResidentLookDataTest::RunTest(const FString&)
{
	using namespace MurimLookTests;
	FMurimResidentLooks Looks;
	if (!TestTrue(TEXT("Shipped looks"), Looks.Load()) || !CheckPopulation(*this, Looks))
	{
		return false;
	}
	int32 Uses[CastSize + 1] = {};
	TSet<int32> Lighter;
	for (int32 Id = 1; Id <= 310; ++Id)
	{
		const FMurimResidentLook* Look = Looks.Find(Id);
		if (!TestTrue(TEXT("Ordered look with a standing model"),
		              Look && Look->Id == Id && Look->Model >= 1 && Look->Model <= CastSize))
		{
			return false;
		}
		++Uses[Look->Model];
		if (Look->Carry)
		{
			Lighter.Add(Look->Model);
		}
	}
	TestEqual(TEXT("Thirteen complete removable loads"), Lighter.Num(), 13);
	FMurimResidentLook Probe = *Looks.Find(25);
	Probe.Carry = 1;
	for (int32 Model = 1; Model <= CastSize; ++Model)
	{
		Probe.Model = Model;
		TestEqual(FString::Printf(TEXT("Optional load support matches shipped variants on %d"), Model),
		          Probe.IsValid(), Lighter.Contains(Model));
	}
	for (const int32 Model : {6, 17, 21, 24})
	{
		TestFalse(FString::Printf(TEXT("Preserve the complete load on %d"), Model), Lighter.Contains(Model));
	}
	for (const int32 Model : {2, 22, 24})
	{
		TestEqual(FString::Printf(TEXT("Distinctive model %d"), Model), Uses[Model], 4);
	}
	TestTrue(TEXT("No out-of-range looks"), !Looks.Find(MIN_int32) && !Looks.Find(0) && !Looks.Find(311));

	const FString Path = TempPath();
	const auto Write = [&Path](const FString& Text)
	{ return FFileHelper::SaveStringToFile(Text, *Path, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM); };
	const FString Valid = Sample();
	const FString AtLimit = Valid + FString::ChrN(65536 - Valid.Len(), ' ');
	TestTrue(TEXT("An exactly 64 KiB catalogue loads"), Write(AtLimit) && Looks.Load(Path));
	struct FFault
	{
		const TCHAR* Name;
		const TCHAR* From;
		const TCHAR* To;
	};
	const FFault Faults[] = {
	    {TEXT("wrong schema"), TEXT("\"schemaVersion\":1"), TEXT("\"schemaVersion\":2")},
	    {TEXT("wrong array"), TEXT("\"rows\""), TEXT("\"looks\"")},
	    {TEXT("extra row"), TEXT("]}"), TEXT(",null]}")},
	    {TEXT("duplicate id at end"), TEXT("\"id\":310"), TEXT("\"id\":309")},
	    {TEXT("changed original"), TEXT("\"id\":1,\"model\":1,"), TEXT("\"id\":1,\"model\":2,")},
	    {TEXT("dyed original"), TEXT("\"main\":\"000000\""), TEXT("\"main\":\"000001\"")},
	    {TEXT("original with hair override"), TEXT("\"hair\":0"), TEXT("\"hair\":1")},
	    {TEXT("unknown model"), TEXT("\"id\":310,\"model\":24"), TEXT("\"id\":310,\"model\":25")},
	    {TEXT("duplicate palette"), TEXT("000136"), TEXT("000135")},
	    {TEXT("capital hex"), TEXT("000136"), TEXT("aB0011")},
	    {TEXT("not hex"), TEXT("000136"), TEXT("00000g")},
	    {TEXT("short hex"), TEXT("000136"), TEXT("abc")},
	    {TEXT("number for dye"), TEXT("\"000136\""), TEXT("123456")},
	    {TEXT("missing trim"), TEXT("\"trim\""), TEXT("\"other\"")},
	    {TEXT("hair sentinel on variant"), TEXT("\"hair\":1"), TEXT("\"hair\":0")},
	    {TEXT("unknown hair"), TEXT("\"hair\":1"), TEXT("\"hair\":4")},
	    {TEXT("boolean for weather"), TEXT("\"weather\":0"), TEXT("\"weather\":true")},
	    {TEXT("weather out of range"), TEXT("\"weather\":0"), TEXT("\"weather\":-3")},
	    {TEXT("wear out of range"), TEXT("\"wear\":0"), TEXT("\"wear\":4")},
	    {TEXT("unknown load"), TEXT("\"carry\":0"), TEXT("\"carry\":2")},
	    {TEXT("fractional height"), TEXT("\"height\":100"), TEXT("\"height\":100.5")},
	    {TEXT("height as text"), TEXT("\"height\":100"), TEXT("\"height\":\"100\"")},
	    {TEXT("short"), TEXT("\"height\":100"), TEXT("\"height\":96")},
	    {TEXT("tall"), TEXT("\"height\":100"), TEXT("\"height\":104")},
	};
	AddExpectedMessagePlain(TEXT("Config 'Population/Looks.json'"), ELogVerbosity::Warning,
	                        EAutomationExpectedMessageFlags::Contains, UE_ARRAY_COUNT(Faults) + 2);
	const auto Refuse = [this, &Looks, &Path, &Write](const TCHAR* Name, const FString& Text)
	{ TestTrue(Name, Write(Text) && !Looks.Load(Path) && !Looks.Find(1) && !Looks.Find(310)); };
	for (const FFault& Fault : Faults)
	{
		// Mutate only the last match so a damaged variant is tested after all 24 originals have passed.
		const int32 At = Valid.Find(Fault.From, ESearchCase::CaseSensitive, ESearchDir::FromEnd);
		if (TestTrue(Fault.Name, At != INDEX_NONE))
		{
			Refuse(Fault.Name, Valid.Left(At) + Fault.To + Valid.Mid(At + FCString::Strlen(Fault.From)));
		}
	}
	Refuse(TEXT("Over 64 KiB"), AtLimit + TEXT(" "));
	Refuse(TEXT("Truncated JSON"), Valid.LeftChop(1));
	IFileManager::Get().Delete(*Path);
	return !HasAnyErrors();
}

namespace MurimLookTests
{
bool Original(const AMurimResidentActor& Person)
{
	const USkeletalMeshComponent& Mesh = *Person.GetMesh();
	const TArray<float>& Data = Mesh.GetCustomPrimitiveData().Data;
	if (Person.GetLookId() != Person.GetResident().Id || Mesh.GetRelativeScale3D() != FVector::OneVector ||
	    Data.Num() <= LastLookSlot)
	{
		return false;
	}
	for (int32 Slot = FirstLookSlot; Slot <= LastLookSlot; ++Slot)
	{
		if (Data[Slot] != 0.0f)
		{
			return false;
		}
	}
	return true;
}

bool MatchesMaterial(const TArray<float>& Data, const FJsonObject& Row)
{
	if (Data.Num() <= LastLookSlot)
	{
		return false;
	}
	int32 Slot = FirstLookSlot;
	for (const TCHAR* Field : {TEXT("main"), TEXT("layer"), TEXT("trim")})
	{
		const FLinearColor Dye(FColor::FromHex(Row.GetStringField(Field)));
		if (Data[Slot] != Dye.R || Data[Slot + 1] != Dye.G || Data[Slot + 2] != Dye.B)
		{
			return false;
		}
		Slot += 3;
	}
	for (const TCHAR* Field : {TEXT("hair"), TEXT("weather"), TEXT("wear"), TEXT("carry"), TEXT("model")})
	{
		if (Data[Slot++] != static_cast<float>(Row.GetIntegerField(Field)))
		{
			return false;
		}
	}
	return true;
}

bool ContactsFit(const UStaticMeshComponent& Contact, const TArray<float>& OriginalData, const FVector& Feet,
                 double Scale)
{
	const TArray<float>& Now = Contact.GetCustomPrimitiveData().Data;
	if (!Contact.IsVisible() || Now.Num() < 12 || OriginalData.Num() < 12 || Now[10] != OriginalData[10])
	{
		return false;
	}
	for (int32 Slot : {0, 2, 5, 7})
	{
		const FVector Before(OriginalData[Slot], OriginalData[Slot + 1], OriginalData[10]);
		const FVector After(Now[Slot], Now[Slot + 1], Now[10]);
		if (!After.Equals(Feet + (Before - Feet) * Scale, 0.02))
		{
			return false;
		}
	}
	return FMath::IsNearlyEqual(static_cast<double>(Now[4]), OriginalData[4] * Scale, 0.001) &&
	       FMath::IsNearlyEqual(static_cast<double>(Now[9]), OriginalData[9] * Scale, 0.001);
}

/** Apply to the actual actor and compare with the original before trying the next variant. */
void CheckLook(FAutomationTestBase& Test, UMurimResidentSubsystem& People, AMurimResidentActor& Person,
               const FJsonObject& Row)
{
	const int32 Id = Row.GetIntegerField(TEXT("id"));
	const int32 Model = Person.GetResident().Id;
	const FString Who = FString::Printf(TEXT("Look %d on model %d"), Id, Model);
	const double Scale = Row.GetIntegerField(TEXT("height")) / 100.0;
	const FVector Feet = Person.GetActorLocation();
	const FVector Eyes = Person.GetEyesCm();
	const double Cycle = Person.GetWalkCycleCm();
	const UCapsuleComponent& Body = *Person.GetBody();
	const FTransform Blocker = Body.GetComponentTransform();
	const float Radius = Body.GetScaledCapsuleRadius();
	const float HalfHeight = Body.GetScaledCapsuleHalfHeight();
	const UStaticMeshComponent* Contact = Person.FindComponentByClass<UStaticMeshComponent>();
	const TArray<float> Shoes = Contact ? Contact->GetCustomPrimitiveData().Data : TArray<float>();
	USkeletalMeshComponent& Mesh = *Person.GetMesh();
	// Exercise the entire prefix, including nonzero seat and tool controls that are clear at spawn.
	const TArray<float> Before = Mesh.GetCustomPrimitiveData().Data;
	if (!Test.TestTrue(Who + TEXT(" movement identity"),
	                   Before.IsValidIndex(11) && Before[11] == static_cast<float>(Model)))
	{
		return;
	}
	const float Controls[] = {0.25f, 0.5f, 1.0f, 3.0f, 47.0f, 18.0f, 21.0f, 10.0f, 8.0f, 30.0f, 0.75f};
	static_assert(UE_ARRAY_COUNT(Controls) == FirstLookSlot - 1);
	Mesh.SetCustomPrimitiveDataFloatArray(0, TConstArrayView<float>(Controls));
	const auto ControlsIntact = [&Mesh, &Controls, Model]()
	{
		const TArray<float>& Slots = Mesh.GetCustomPrimitiveData().Data;
		return Slots.IsValidIndex(11) && Slots[11] == static_cast<float>(Model) &&
		       FMemory::Memcmp(Slots.GetData(), Controls, sizeof(Controls)) == 0;
	};
	if (!Test.TestTrue(Who, People.ApplyLook(Id) && Person.GetLookId() == Id))
	{
		Mesh.SetCustomPrimitiveDataFloatArray(0, TConstArrayView<float>(Before.GetData(), FirstLookSlot));
		return;
	}
	const TArray<float>& Data = Mesh.GetCustomPrimitiveData().Data;
	Test.TestTrue(Who + TEXT(" material"), Id <= CastSize ? Original(Person) : MatchesMaterial(Data, Row));
	Test.TestTrue(Who + TEXT(" preserves movement and face"), ControlsIntact());
	Test.TestTrue(Who + TEXT(" ground and body"),
	              Mesh.GetComponentLocation().Equals(Feet) && Mesh.GetRelativeScale3D().Equals(FVector(Scale)) &&
	                  Body.GetComponentTransform().Equals(Blocker) && Body.GetScaledCapsuleRadius() == Radius &&
	                  Body.GetScaledCapsuleHalfHeight() == HalfHeight);
	Test.TestTrue(Who + TEXT(" stride and eyes"),
	              Cycle > 0.0 && FMath::IsNearlyEqual(Person.GetWalkCycleCm(), Cycle * Scale, 0.001) &&
	                  Person.GetEyesCm().Equals(Feet + (Eyes - Feet) * Scale, 0.01));
	Test.TestTrue(Who + TEXT(" planted shoes"), !Contact || ContactsFit(*Contact, Shoes, Feet, Scale));
	Test.TestTrue(Who + TEXT(" back to original"), People.ApplyLook(Model) && Original(Person) && ControlsIntact());
	Mesh.SetCustomPrimitiveDataFloatArray(0, TConstArrayView<float>(Before.GetData(), FirstLookSlot));
}

/** The tea host's tray is cut from the same model. The service stays off it when the tray is set down. */
void CheckTray(FAutomationTestBase& Test, UMurimResidentSubsystem& People, const FJsonObject& Row)
{
	AMurimResidentActor* Host = People.FindResident(13);
	const int32 Look = Row.GetIntegerField(TEXT("id"));
	if (!Test.TestTrue(TEXT("Empty tray"), Host && People.ApplyLook(Look)))
	{
		return;
	}
	const auto Play = [Host](EMurimResidentMove Move)
	{
		if (!Host->Do(Move))
		{
			return false;
		}
		const int32 Frames = FMath::CeilToInt32(Host->GetAnim()->GetLengthSec(Move) * 30.0) + 18;
		for (int32 Frame = 0; Frame < Frames; ++Frame)
		{
			Host->StepMoves(1.0 / 30.0);
			Host->GetMesh()->TickAnimation(1.0f / 30.0f, false);
			Host->GetMesh()->RefreshBoneTransforms();
		}
		return true;
	};
	const auto& Body = Host->GetMesh()->GetCustomPrimitiveData().Data;
	const bool bDown = Play(EMurimResidentMove::TakeOff);
	const UStaticMeshComponent* Tray = Host->GetThing(EMurimResidentThing::Right);
	Test.TestTrue(TEXT("The separate tray keeps the optional cut"),
	              bDown && Host->GetMoves().HasThingsOff() && Tray && Tray->IsVisible() && MatchesMaterial(Body, Row) &&
	                  Body[3] == 13.0f && Body[11] == 13.0f &&
	                  MatchesMaterial(Tray->GetCustomPrimitiveData().Data, Row));
	Test.TestTrue(TEXT("Restoring the host also restores the separate tray"),
	              People.ApplyLook(13) && Original(*Host) && Body[3] == 13.0f && Tray &&
	                  Tray->GetCustomPrimitiveData().Data.IsValidIndex(LastLookSlot) &&
	                  Tray->GetCustomPrimitiveData().Data[LastLookSlot] == 0.0f);
	Test.TestTrue(TEXT("Taking the tray back preserves the look"),
	              People.ApplyLook(Look) && Tray && MatchesMaterial(Tray->GetCustomPrimitiveData().Data, Row) &&
	                  Play(EMurimResidentMove::PutOn) && !Host->GetMoves().HasThingsOff() && !Tray->IsVisible() &&
	                  MatchesMaterial(Body, Row) && Body[3] == 0.0f && Body[11] == 13.0f);
}

/** A scaled stride must take exactly one cycle, with no material or identity changes as poses advance. */
void CheckStride(FAutomationTestBase& Test, AMurimResidentActor& Person, const FJsonObject& Row)
{
	USkeletalMeshComponent& Mesh = *Person.GetMesh();
	const double Cycle = Person.GetWalkCycleCm();
	const auto Pose = [&Person, &Mesh](int32 Frames, double Speed)
	{
		constexpr float Dt = 1.0f / 60.0f;
		for (int32 Frame = 0; Frame < Frames; ++Frame)
		{
			Person.SetActorLocation(Person.GetActorLocation() + Person.GetActorForwardVector() * (Speed * Dt));
			Person.StepMoves(Dt);
			Mesh.TickAnimation(Dt, false);
			Mesh.RefreshBoneTransforms();
		}
	};
	Pose(1, 0.0); // Plant the resized stance before the first step
	const FMurimResidentPlayer& Player = Person.GetAnim()->GetPlayer();
	Person.SetWalkingSpeed(Cycle);
	Pose(30, Cycle); // Past the blend into the walk
	// The solver plants feet in world space. Read the clip phase independently of which foot is down.
	const double Start = Player.GetGaitShare();
	Pose(30, Cycle);
	Test.TestTrue(TEXT("Scaled walk advances half a cycle"),
	              FMath::IsNearlyEqual(FMath::Abs(Player.GetGaitShare() - Start), 0.5, 0.001));
	Pose(30, Cycle);
	Test.TestTrue(TEXT("Scaled walk completes one cycle"), FMath::IsNearlyEqual(Player.GetGaitShare(), Start, 0.001));
	Person.SetWalkingSpeed(0.0);
	Person.SetWayAhead(0.0, 0.0);
	Pose(90, 0.0); // Both feet can take a final step after an abrupt stop
	Test.TestTrue(TEXT("Look survives the walk and return to stance"),
	              Person.GetLookId() == Row.GetIntegerField(TEXT("id")) && Person.GetAnim()->IsStanding() &&
	                  MatchesMaterial(Mesh.GetCustomPrimitiveData().Data, Row));
}
} // namespace MurimLookTests

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentLooksTest, "MurimGame.Runtime.Residents.T_ENG_88_Looks",
                                 MurimLookTests::Flags)
bool FMurimResidentLooksTest::RunTest(const FString&)
{
	using namespace MurimLookTests;
	FMurimScopedTestWorld Street;
	auto* People = Street.World ? Street.World->GetSubsystem<UMurimResidentSubsystem>() : nullptr;
	auto* Navigation = Street.World ? Street.World->GetSubsystem<UMurimResidentNavigationSubsystem>() : nullptr;
	if (!TestNotNull(TEXT("Cast"), People) || !TestNotNull(TEXT("Session reset"), Navigation))
	{
		return false;
	}
	People->SummonCast();
	People->FinishCast();
	if (!TestEqual(TEXT("Standing cast"), People->CountResidents(), CastSize))
	{
		return false;
	}
	for (const AMurimResidentActor* Person : People->GetResidents())
	{
		TestTrue(TEXT("Original at spawn"), Original(*Person));
	}
	const FString File = TEXT("Population/Looks.json");
	const FString Path = UMurimConfigFileLoader::ResolveDataFilePath(File);
	TSharedPtr<FJsonObject> Root;
	FString Fault;
	if (!TestTrue(TEXT("Real look rows"), UMurimConfigFileLoader::LoadBoundedJsonFromDisk(Path, File, Root, Fault)))
	{
		return false;
	}
	const auto& Rows = Root->GetArrayField(TEXT("rows"));
	TestEqual(TEXT("Every look has a test"), Rows.Num(), 310);
	for (const TSharedPtr<FJsonValue>& Row : Rows)
	{
		const TSharedPtr<FJsonObject> Look = Row->AsObject();
		AMurimResidentActor* Person = Look ? People->FindResident(Look->GetIntegerField(TEXT("model"))) : nullptr;
		if (!TestNotNull(TEXT("Existing actor"), Person))
		{
			return false;
		}
		CheckLook(*this, *People, *Person, *Look);
	}
	const auto* Tray = Rows.FindByPredicate(
	    [](const TSharedPtr<FJsonValue>& Row)
	    {
		    return Row->AsObject()->GetIntegerField(TEXT("model")) == 13 &&
		           Row->AsObject()->GetIntegerField(TEXT("carry")) == 1;
	    });
	if (TestNotNull(TEXT("A tea host with a cleared tray"), Tray))
	{
		CheckTray(*this, *People, *(*Tray)->AsObject());
	}
	FMurimResidentLooks Looks;
	if (!TestTrue(TEXT("Variant for session reset"), Looks.Load() && Looks.Find(25) && People->ApplyLook(25)))
	{
		return false;
	}
	FMurimResidentLook Bad = *Looks.Find(25);
	AMurimResidentActor& Person = *People->FindResident(Bad.Model);
	const TArray<float> Before = Person.GetMesh()->GetCustomPrimitiveData().Data;
	const FVector Scale = Person.GetMesh()->GetRelativeScale3D();
	TestFalse(TEXT("Wrong model"), Person.ApplyLook({1 + Bad.Model % CastSize, 1 + Bad.Model % CastSize}));
	Bad.Height = 104;
	TestTrue(TEXT("Rejected look leaves prior appearance"),
	         !Person.ApplyLook(Bad) && !People->ApplyLook(0) && !People->ApplyLook(311) && Person.GetLookId() == 25 &&
	             Before == Person.GetMesh()->GetCustomPrimitiveData().Data &&
	             Scale == Person.GetMesh()->GetRelativeScale3D());
	Navigation->ResetWalks();
	TestTrue(TEXT("Session reset restores even non-walkers"), Original(Person));
	if (const AMurimResidentActor* Host = People->FindResident(13))
	{
		TestTrue(TEXT("Session clears the transfer and restores the host"),
		         Original(*Host) && !Host->GetMoves().HasThingsOff() && Host->GetAnim()->IsStanding());
	}
	const auto* Scaled = Rows.FindByPredicate([](const TSharedPtr<FJsonValue>& Row)
	                                          { return Row->AsObject()->GetIntegerField(TEXT("height")) != 100; });
	if (TestNotNull(TEXT("An actual change of height"), Scaled))
	{
		const FJsonObject& Row = *(*Scaled)->AsObject();
		if (TestTrue(TEXT("Apply before walking"), People->ApplyLook(Row.GetIntegerField(TEXT("id")))))
		{
			CheckStride(*this, *People->FindResident(Row.GetIntegerField(TEXT("model"))), Row);
		}
	}
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentMissingLooksTest, "MurimGame.Runtime.Residents.T_ENG_88_MissingLooks",
                                 MurimLookTests::Flags)
bool FMurimResidentMissingLooksTest::RunTest(const FString&)
{
	using namespace MurimLookTests;
	FMurimScopedTestWorld Street;
	auto* People = Street.World ? Street.World->GetSubsystem<UMurimResidentSubsystem>() : nullptr;
	if (!TestNotNull(TEXT("Cast"), People))
	{
		return false;
	}
	AddExpectedMessagePlain(TEXT("Config 'Population/Looks.json'"), ELogVerbosity::Warning,
	                        EAutomationExpectedMessageFlags::Contains, 1);
	People->SummonCast(FString(), TempPath());
	People->FinishCast();
	TestEqual(TEXT("Missing looks leaves all 24"), People->CountResidents(), CastSize);
	TestFalse(TEXT("No variant available"), People->ApplyLook(25));
	for (const AMurimResidentActor* Person : People->GetResidents())
	{
		TestTrue(TEXT("Original still available"), Original(*Person) && People->ApplyLook(Person->GetResident().Id));
	}
	return !HasAnyErrors();
}

#endif
