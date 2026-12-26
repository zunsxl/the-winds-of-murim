#include "Components/BoxComponent.h"
#include "Components/SceneComponent.h"
#include "Core/MurimConfigFileLoader.h"
#include "Engine/World.h"
#include "GameFramework/WorldSettings.h"
#include "Misc/AutomationTest.h"
#include "Tests/MurimCityDataScope.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"
#include "UObject/UnrealType.h"
#include "World/MurimDoorActor.h"

#if WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING

namespace
{
constexpr EAutomationTestFlags GMurimDoorRuntimeTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

bool SetSerializedDoorProperties(AMurimDoorActor* Door, const FMurimDoorInstanceSpec& Spec, int32 SerializedHingeSign)
{
	if (!Door)
	{
		return false;
	}

	UClass* DoorClass = AMurimDoorActor::StaticClass();
	const FStrProperty* DoorIdProp = FindFProperty<FStrProperty>(DoorClass, TEXT("DoorId"));
	const FStrProperty* BuildingIdProp = FindFProperty<FStrProperty>(DoorClass, TEXT("BuildingId"));
	const FDoubleProperty* ClearOpeningProp = FindFProperty<FDoubleProperty>(DoorClass, TEXT("ClearOpeningCm"));
	const FIntProperty* HingeSignProp = FindFProperty<FIntProperty>(DoorClass, TEXT("HingeSign"));
	if (!DoorIdProp || !BuildingIdProp || !ClearOpeningProp || !HingeSignProp)
	{
		return false;
	}

	DoorIdProp->SetPropertyValue_InContainer(Door, Spec.DoorId);
	BuildingIdProp->SetPropertyValue_InContainer(Door, Spec.BuildingId);
	ClearOpeningProp->SetPropertyValue_InContainer(Door, Spec.ClearOpeningCm);
	HingeSignProp->SetPropertyValue_InContainer(Door, SerializedHingeSign);
	return true;
}

AMurimDoorActor* SpawnSerializedDoorActor(UWorld* World, const FMurimDoorInstanceSpec& Spec,
                                          const FVector& MountedLocationCm, int32 SerializedHingeSign)
{
	if (!World)
	{
		return nullptr;
	}

	FActorSpawnParameters SpawnParams;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AMurimDoorActor* Door = World->SpawnActor<AMurimDoorActor>(
	    AMurimDoorActor::StaticClass(), MountedLocationCm, FRotator(0.0, Spec.YawDeg, 0.0), SpawnParams);
	if (!Door || !SetSerializedDoorProperties(Door, Spec, SerializedHingeSign))
	{
		return nullptr;
	}
	return Door;
}

void OpenDoorFully(AMurimDoorActor* Door)
{
	if (!Door)
	{
		return;
	}

	Door->ToggleDoor();
	for (int32 Step = 0; Step < 25; ++Step)
	{
		Door->StepDoor(0.05f, false);
	}
}

struct FSlidingDoorExpectation
{
	const TCHAR* Label = TEXT("");
	FVector ExpectedLocationCm = FVector::ZeroVector;
	int32 ExpectedHingeSign = 1;
	double ExpectedSlideDistanceCm = 165.0;
};

void VerifySlidingDoorBehavior(FAutomationTestBase& Test, AMurimDoorActor* Door,
                               const FSlidingDoorExpectation& Expect)
{
	if (!Test.TestNotNull(FString::Printf(TEXT("%s door valid"), Expect.Label), Door))
	{
		return;
	}

	Test.TestTrue(FString::Printf(TEXT("%s executed BeginPlay"), Expect.Label), Door->HasActorBegunPlay());
	Test.TestEqual(FString::Printf(TEXT("%s resolved variant is SlidingLattice"), Expect.Label),
	               static_cast<uint8>(Door->GetDoorVariant()),
	               static_cast<uint8>(EMurimDoorVariant::SlidingLattice));
	Test.TestTrue(FString::Printf(TEXT("%s actor location preserved"), Expect.Label),
	              Door->GetActorLocation().Equals(Expect.ExpectedLocationCm, 1e-2));
	Test.TestEqual(FString::Printf(TEXT("%s resolved HingeSign"), Expect.Label), Door->GetHingeSign(),
	               Expect.ExpectedHingeSign);

	const double SignedSlideCm = Expect.ExpectedSlideDistanceCm * static_cast<double>(Expect.ExpectedHingeSign);
	const UBoxComponent* Clearance = Door->GetClearanceZone();
	if (Test.TestNotNull(FString::Printf(TEXT("%s ClearanceZone valid"), Expect.Label), Clearance))
	{
		Test.TestTrue(
		    FString::Printf(TEXT("%s ClearanceZone shifted toward travel direction (%.1f cm)"), Expect.Label,
		                    SignedSlideCm * 0.5),
		    FMath::IsNearlyEqual(Clearance->GetRelativeLocation().X, SignedSlideCm * 0.5, 0.5));
	}

	OpenDoorFully(Door);
	Test.TestTrue(FString::Printf(TEXT("%s opens fully"), Expect.Label), Door->GetDoorModel().IsFullyOpen());
	const USceneComponent* PrimaryPivot = Door->GetPrimaryLeafPivot();
	if (Test.TestNotNull(FString::Printf(TEXT("%s PrimaryLeafPivot valid"), Expect.Label), PrimaryPivot))
	{
		Test.TestTrue(
		    FString::Printf(TEXT("%s PrimaryLeafPivot slides to %.1f cm"), Expect.Label, SignedSlideCm),
		    FMath::IsNearlyEqual(PrimaryPivot->GetRelativeLocation().X, SignedSlideCm, 0.5));
	}
}
} // namespace

// Regression coverage for AMurimDoorActor::BeginPlay sliding-direction preservation on location-mismatched mounts.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimSlidingDoorMountDirectionRegressionTest,
                                 "MurimGame.Runtime.DoorSlidingMountDirectionPreservation",
                                 GMurimDoorRuntimeTestFlags)

bool FMurimSlidingDoorMountDirectionRegressionTest::RunTest(const FString& Parameters)
{
	// v0.2.20 census. T_ENG_32 checks the shipped city.
	const FMurimScopedCityData CityData(EMurimCityData::InspectionCity);
	TArray<FMurimDoorInstanceSpec> DoorSpecs;
	if (!TestTrue(TEXT("Loaded live ShuangjinDoors config"),
	              UMurimConfigFileLoader::LoadShuangjinDoorsConfig(DoorSpecs) && !DoorSpecs.IsEmpty()))
	{
		return false;
	}

	const FMurimDoorInstanceSpec* SlidingNegSpec = nullptr;
	const FMurimDoorInstanceSpec* SlidingPosSpec = nullptr;
	const FMurimDoorInstanceSpec* HingedSpec = nullptr;
	for (const FMurimDoorInstanceSpec& Spec : DoorSpecs)
	{
		if (Spec.Variant == EMurimDoorVariant::SlidingLattice)
		{
			if (!SlidingNegSpec && Spec.HingeSign < 0)
			{
				SlidingNegSpec = &Spec;
			}
			else if (!SlidingPosSpec && Spec.HingeSign > 0)
			{
				SlidingPosSpec = &Spec;
			}
		}
		else if (!HingedSpec && Spec.Variant == EMurimDoorVariant::SingleHinged)
		{
			HingedSpec = &Spec;
		}
		if (SlidingNegSpec && SlidingPosSpec && HingedSpec)
		{
			break;
		}
	}

	if (!TestNotNull(TEXT("Found negative-sign SlidingLattice spec"), SlidingNegSpec) ||
	    !TestNotNull(TEXT("Found positive-sign SlidingLattice spec"), SlidingPosSpec) ||
	    !TestNotNull(TEXT("Found SingleHinged spec"), HingedSpec))
	{
		return false;
	}

	FMurimScopedTestWorld TestWorld(false);
	UWorld* World = TestWorld.World;
	if (!TestNotNull(TEXT("Isolated test world created"), World))
	{
		return false;
	}

	const FMurimDoorConfig DefaultDoorConfig;
	const double ExpectedSlideCm =
	    DefaultDoorConfig.Variants[static_cast<int32>(EMurimDoorVariant::SlidingLattice)].SlideDistanceCm;
	const double ExpectedHingedYawDeg =
	    DefaultDoorConfig.Variants[static_cast<int32>(HingedSpec->Variant)].OpenAngleDeg;

	const FVector ExactSlideLoc = SlidingNegSpec->LocationCm;
	const FVector RoundedSlideLoc = SlidingPosSpec->LocationCm + FVector(0.5, -0.5, 0.5);
	const FVector MismatchedPosSlideLoc = SlidingNegSpec->LocationCm + FVector(-40.0, 0.0, 0.0);
	const FVector MismatchedNegSlideLoc = SlidingPosSpec->LocationCm + FVector(0.0, 40.0, 0.0);
	const FVector HingedJambLoc =
	    HingedSpec->LocationCm - FRotator(0.0, HingedSpec->YawDeg, 0.0).Vector() * (HingedSpec->ClearOpeningCm * 0.5);
	const int32 ExpectedHingedSign = (HingedSpec->HingeSign < 0) ? -1 : 1;

	AMurimDoorActor* MatchedExactSlider = SpawnSerializedDoorActor(World, *SlidingNegSpec, ExactSlideLoc, 1);
	AMurimDoorActor* MatchedRoundedSlider = SpawnSerializedDoorActor(World, *SlidingPosSpec, RoundedSlideLoc, -1);
	AMurimDoorActor* MismatchedPosSlider =
	    SpawnSerializedDoorActor(World, *SlidingNegSpec, MismatchedPosSlideLoc, 1);
	AMurimDoorActor* MismatchedNegSlider =
	    SpawnSerializedDoorActor(World, *SlidingPosSpec, MismatchedNegSlideLoc, -1);
	AMurimDoorActor* HingedDoor =
	    SpawnSerializedDoorActor(World, *HingedSpec, HingedJambLoc, -ExpectedHingedSign);

	World->InitializeActorsForPlay(FURL());
	if (AWorldSettings* WorldSettings = World->GetWorldSettings())
	{
		WorldSettings->NotifyBeginPlay();
	}
	World->BeginPlay();

	VerifySlidingDoorBehavior(
	    *this, MatchedExactSlider,
	    FSlidingDoorExpectation{TEXT("MatchedExactSlider"), ExactSlideLoc, -1, ExpectedSlideCm});
	VerifySlidingDoorBehavior(
	    *this, MatchedRoundedSlider,
	    FSlidingDoorExpectation{TEXT("MatchedRoundedSlider"), RoundedSlideLoc, 1, ExpectedSlideCm});
	VerifySlidingDoorBehavior(
	    *this, MismatchedPosSlider,
	    FSlidingDoorExpectation{TEXT("MismatchedPosSlider"), MismatchedPosSlideLoc, 1, ExpectedSlideCm});
	VerifySlidingDoorBehavior(
	    *this, MismatchedNegSlider,
	    FSlidingDoorExpectation{TEXT("MismatchedNegSlider"), MismatchedNegSlideLoc, -1, ExpectedSlideCm});

	if (TestNotNull(TEXT("HingedDoor valid"), HingedDoor))
	{
		TestTrue(TEXT("HingedDoor executed BeginPlay"), HingedDoor->HasActorBegunPlay());
		TestEqual(TEXT("HingedDoor resolved variant matches spec"),
		          static_cast<uint8>(HingedDoor->GetDoorVariant()), static_cast<uint8>(HingedSpec->Variant));
		TestTrue(TEXT("HingedDoor actor location preserved"),
		         HingedDoor->GetActorLocation().Equals(HingedJambLoc, 1e-2));
		TestEqual(TEXT("HingedDoor uses spec HingeSign despite jamb offset from spec locationCm"),
		          HingedDoor->GetHingeSign(), ExpectedHingedSign);

		OpenDoorFully(HingedDoor);
		TestTrue(TEXT("HingedDoor opens fully"), HingedDoor->GetDoorModel().IsFullyOpen());
		const USceneComponent* PrimaryPivot = HingedDoor->GetPrimaryLeafPivot();
		if (TestNotNull(TEXT("HingedDoor PrimaryLeafPivot valid"), PrimaryPivot))
		{
			const double ExpectedYawDeg = ExpectedHingedYawDeg * static_cast<double>(ExpectedHingedSign);
			const double YawErrorDeg =
			    FMath::Abs(FMath::UnwindDegrees(PrimaryPivot->GetRelativeRotation().Yaw - ExpectedYawDeg));
			TestTrue(FString::Printf(TEXT("HingedDoor swings to spec yaw (%.1f deg, err=%.2f deg)"), ExpectedYawDeg,
			                         YawErrorDeg),
			         YawErrorDeg <= 0.5);
		}
	}

	return !HasAnyErrors();
}

#endif // WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING
