#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Camera/MurimGhostCamera.h"
#include "Components/BoxComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/MurimCollisionChannels.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/WorldSettings.h"
#include "Hero/MurimHeroSurface.h"
#include "Misc/AutomationTest.h"
#include "Tests/MurimCityDataScope.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"
#include "UObject/Package.h"
#include "UObject/UnrealType.h"
#include "World/MurimDoorActor.h"
#include "World/MurimDoorRegistrySubsystem.h"
#include "World/MurimInteriorShelterVolume.h"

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

// T-ENG-24: All 4 AMurimDoorActor variants (SingleHinged, DoubleHinged, SlidingLattice, CourtyardGate), tag fallback,
// positive-scale paired leaves, AssignLeafStaticMesh, ResetDoorToClosed, camera close-nudge, and hero body close-hold.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimDoorAllVariantsAndSafetyT24Test,
                                 "MurimGame.Runtime.T_ENG_24_DoorActorAllVariantsAndBodySafety",
                                 GMurimDoorRuntimeTestFlags)

bool FMurimDoorAllVariantsAndSafetyT24Test::RunTest(const FString& Parameters)
{
	FMurimScopedTestWorld TestWorld(false);
	UWorld* World = TestWorld.World;
	if (!TestNotNull(TEXT("Door variant test world created"), World))
	{
		return false;
	}

	// 1. Tag-based variant resolution (TryParseVariantTag) during BeginPlay for all 4 variants.
	const TPair<FName, EMurimDoorVariant> TagCases[4] = {
	    {FName(TEXT("SingleHinged")), EMurimDoorVariant::SingleHinged},
	    {FName(TEXT("DoubleHinged")), EMurimDoorVariant::DoubleHinged},
	    {FName(TEXT("SlidingLattice")), EMurimDoorVariant::SlidingLattice},
	    {FName(TEXT("CourtyardGate")), EMurimDoorVariant::CourtyardGate},
	};
	AMurimDoorActor* TaggedDoors[4] = {};
	FActorSpawnParameters SpawnParams;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	for (int32 i = 0; i < 4; ++i)
	{
		TaggedDoors[i] = World->SpawnActor<AMurimDoorActor>(
		    AMurimDoorActor::StaticClass(), FVector(i * 1000.0, 0.0, 200.0), FRotator::ZeroRotator, SpawnParams);
		if (TaggedDoors[i])
		{
			TaggedDoors[i]->Tags.Add(TagCases[i].Key);
		}
	}
	World->InitializeActorsForPlay(FURL());
	if (AWorldSettings* WS = World->GetWorldSettings())
	{
		WS->NotifyBeginPlay();
	}
	World->BeginPlay();

	UStaticMesh* TransientLeafMesh = NewObject<UStaticMesh>(GetTransientPackage(), NAME_None, RF_Transient);
	for (int32 i = 0; i < 4; ++i)
	{
		AMurimDoorActor* Door = TaggedDoors[i];
		if (!TestNotNull(TEXT("Tagged door valid"), Door))
		{
			continue;
		}
		TestEqual(TEXT("Resolved variant matches actor tag"), static_cast<uint8>(Door->GetDoorVariant()),
		          static_cast<uint8>(TagCases[i].Value));
		const bool bPaired = (TagCases[i].Value == EMurimDoorVariant::DoubleHinged ||
		                      TagCases[i].Value == EMurimDoorVariant::CourtyardGate);
		TestEqual(TEXT("SecondaryLeafPivot visibility matches paired variant"),
		          Door->GetSecondaryLeafPivot()->IsVisible(), bPaired);
		TestTrue(TEXT("PrimaryLeafMesh keeps positive (1,1,1) scale"),
		         Door->GetPrimaryLeafMesh()->GetRelativeScale3D().Equals(FVector::OneVector, 1e-4));
		TestTrue(TEXT("SecondaryLeafMesh keeps positive (1,1,1) scale"),
		         Door->GetSecondaryLeafMesh()->GetRelativeScale3D().Equals(FVector::OneVector, 1e-4));

		Door->AssignLeafStaticMesh(TransientLeafMesh);
		TestEqual(TEXT("PrimaryLeafMesh enabled with assigned StaticMesh"),
		          static_cast<uint8>(Door->GetPrimaryLeafMesh()->GetCollisionEnabled()),
		          static_cast<uint8>(ECollisionEnabled::QueryAndPhysics));
		TestEqual(TEXT("SecondaryLeafMesh matches paired state"),
		          Door->GetSecondaryLeafMesh()->GetStaticMesh() != nullptr, bPaired);
		Door->AssignLeafStaticMesh(nullptr);
		TestEqual(TEXT("PrimaryLeafMesh disabled when StaticMesh cleared"),
		          static_cast<uint8>(Door->GetPrimaryLeafMesh()->GetCollisionEnabled()),
		          static_cast<uint8>(ECollisionEnabled::NoCollision));

		TestEqual(TEXT("Closed door prompt verb"), Door->GetPromptVerb(), FString(TEXT("Open Door")));
		OpenDoorFully(Door);
		TestTrue(TEXT("Variant door opens fully"), Door->GetDoorModel().IsFullyOpen());
		TestEqual(TEXT("Open door prompt verb"), Door->GetPromptVerb(), FString(TEXT("Close Door")));
		if (bPaired)
		{
			TestFalse(TEXT("Paired SecondaryLeafPivot swung opposite primary"),
			          FMath::IsNearlyEqual(Door->GetSecondaryLeafPivot()->GetRelativeRotation().Yaw, 180.0, 1.0));
		}

		Door->ResetDoorToClosed();
		TestTrue(TEXT("ResetDoorToClosed snaps closed"), Door->GetDoorModel().IsFullyClosed());
		Door->ResetDoorToClosed(); // Idempotent already-closed fast path
		TestTrue(TEXT("Second ResetDoorToClosed stays closed"), Door->GetDoorModel().IsFullyClosed());
	}

	// 2. Camera close-nudge (TryNudgeCameraClearOnClose): unobstructed nudge + fully boxed hold.
	AMurimGhostCamera* GhostCam = World->SpawnActor<AMurimGhostCamera>(
	    AMurimGhostCamera::StaticClass(), FVector(0.0, 0.0, 300.0), FRotator::ZeroRotator, SpawnParams);
	AMurimDoorActor* HingedDoor = TaggedDoors[0];
	if (TestNotNull(TEXT("GhostCam valid"), GhostCam) && HingedDoor)
	{
		OpenDoorFully(HingedDoor);
		// Stand camera right inside the doorway sweep (local X=85, Y=10, Z=120 -> world (85, 10, 320)).
		GhostCam->SetCameraPoseForPlaytest(85.0, 10.0, 320.0, 0.0, 0.0);
		HingedDoor->ToggleDoor(GhostCam);
		for (int32 Step = 0; Step < 25; ++Step)
		{
			HingedDoor->StepDoor(0.05f, false, GhostCam, 18.0);
		}
		TestTrue(TEXT("Closing hinged door nudged camera clear and closed"),
		         HingedDoor->GetDoorModel().IsFullyClosed());
		TestTrue(TEXT("GhostCam moved outside closing leaf sweep"),
		         FMath::Abs(GhostCam->GetPose().PositionCm.Y) > 40.0);
	}

	// 3. Hero body close-hold (StepDoor(dt, bPaused, FMurimDoorBody)) for hinged, paired, and sliding doors.
	for (AMurimDoorActor* Door : {TaggedDoors[0], TaggedDoors[1], TaggedDoors[2]})
	{
		if (!Door)
		{
			continue;
		}
		OpenDoorFully(Door);
		Door->ToggleDoor(); // Start closing
		const FVector DoorLoc = Door->GetActorLocation();
		const FMurimDoorBody BlockingBody{DoorLoc + FVector(40.0, 0.0, 0.0), 34.0, 180.0};
		const double OpenBefore = Door->GetDoorModel().GetOpenAmount01();
		Door->StepDoor(0.10f, false, BlockingBody);
		TestFalse(TEXT("Moving door disables pawn blocking"), Door->AreLeavesBlockingPawns());
		TestTrue(TEXT("Closing door holds progress while hero body is in leaf path"),
		         FMath::IsNearlyEqual(Door->GetDoorModel().GetOpenAmount01(), OpenBefore, 1e-4));

		// Paused step does nothing.
		Door->StepDoor(0.10f, true, BlockingBody);
		TestTrue(TEXT("Paused hero StepDoor holds progress"),
		         FMath::IsNearlyEqual(Door->GetDoorModel().GetOpenAmount01(), OpenBefore, 1e-4));

		// Body far above Z bounds does not block closing; door finishes closing and re-enables pawn blocking.
		const FMurimDoorBody ClearBody{DoorLoc + FVector(40.0, 0.0, 600.0), 34.0, 180.0};
		for (int32 Step = 0; Step < 30; ++Step)
		{
			Door->StepDoor(0.05f, false, ClearBody);
		}
		TestTrue(TEXT("Door finishes closing once hero body is clear"), Door->GetDoorModel().IsFullyClosed());
		TestTrue(TEXT("Closed door re-enables pawn blocking once clear"), Door->AreLeavesBlockingPawns());
	}

	return !HasAnyErrors();
}

// T-ENG-24: UMurimDoorRegistrySubsystem (UnregisterDoor, stale-ptr purge, OpenStorefront allowlist) +
// AMurimInteriorShelterVolume (ContainsWorldPoint, EvaluateFogSuppressionAtLocation).
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimDoorRegistryAndShelterVolumeT24Test,
                                 "MurimGame.Runtime.T_ENG_24_DoorRegistryAndShelterVolume", GMurimDoorRuntimeTestFlags)

bool FMurimDoorRegistryAndShelterVolumeT24Test::RunTest(const FString& Parameters)
{
	const FMurimScopedCityData CityData(EMurimCityData::InspectionCity);
	FMurimScopedTestWorld TestWorld(true);
	UWorld* World = TestWorld.World;
	UMurimDoorRegistrySubsystem* Registry = World ? World->GetSubsystem<UMurimDoorRegistrySubsystem>() : nullptr;
	if (!TestNotNull(TEXT("DoorRegistrySubsystem valid"), Registry))
	{
		return false;
	}

	Registry->SetOpenStorefrontBuildingIdsForTest({TEXT("B_ShopOpen")});
	TestFalse(TEXT("Empty ID is not open storefront"), Registry->IsOpenStorefrontId(TEXT("")));
	TestTrue(TEXT("Exact building ID matches open storefront"), Registry->IsOpenStorefrontId(TEXT("B_ShopOpen")));
	TestTrue(TEXT("_Door_ suffix maps to building open storefront"),
	         Registry->IsOpenStorefrontId(TEXT("B_ShopOpen_Door_01")));
	TestFalse(TEXT("Unlisted door ID is not open storefront"), Registry->IsOpenStorefrontId(TEXT("B_Closed_Door_01")));
	TestFalse(TEXT("Null door is not open storefront aperture"), Registry->IsOpenStorefrontAperture(nullptr));

	auto SpawnSpecDoor = [World](const FString& DoorId, const FString& BldId, const FVector& Loc) -> AMurimDoorActor*
	{
		AMurimDoorActor* Door = World->SpawnActor<AMurimDoorActor>();
		FMurimDoorInstanceSpec Spec;
		Spec.DoorId = DoorId;
		Spec.BuildingId = BldId;
		Spec.Variant = EMurimDoorVariant::SingleHinged;
		Spec.LocationCm = Loc;
		Door->InitializeFromSpec(Spec);
		return Door;
	};

	// Ground-floor open storefront door rejected; _UpperDoor_, _BackDoor_, _InteriorDoor_ allowed.
	AMurimDoorActor* BlockedSf = SpawnSpecDoor(TEXT("B_ShopOpen_Door_01"), TEXT("B_ShopOpen"), FVector(0.0, 0.0, 200.0));
	Registry->RegisterDoor(BlockedSf);
	TestEqual(TEXT("Primary bay open storefront door rejected"), Registry->GetDoorCount(), 0);
	TestEqual(TEXT("Rejected storefront InteractHitBox disabled"),
	          static_cast<uint8>(BlockedSf->GetInteractHitBox()->GetCollisionEnabled()),
	          static_cast<uint8>(ECollisionEnabled::NoCollision));

	AMurimDoorActor* UpperDoor =
	    SpawnSpecDoor(TEXT("B_ShopOpen_UpperDoor_01"), TEXT("B_ShopOpen"), FVector(200.0, 0.0, 550.0));
	AMurimDoorActor* BackDoor =
	    SpawnSpecDoor(TEXT("B_ShopOpen_BackDoor_01"), TEXT("B_ShopOpen"), FVector(400.0, 0.0, 200.0));
	AMurimDoorActor* InteriorDoor =
	    SpawnSpecDoor(TEXT("B_ShopOpen_InteriorDoor_01"), TEXT("B_ShopOpen"), FVector(600.0, 0.0, 200.0));
	Registry->RegisterDoor(UpperDoor);
	Registry->RegisterDoor(UpperDoor); // Idempotent duplicate registration
	Registry->RegisterDoor(BackDoor);
	Registry->RegisterDoor(InteriorDoor);
	TestEqual(TEXT("All 3 allowlisted open-storefront doors registered"), Registry->GetDoorCount(), 3);
	TestEqual(TEXT("FindDoorById locates BackDoor"), Registry->FindDoorById(TEXT("B_ShopOpen_BackDoor_01")), BackDoor);
	TestNull(TEXT("FindDoorById returns nullptr for missing ID"), Registry->FindDoorById(TEXT("DoesNotExist")));
	TestEqual(TEXT("GetRegisteredDoors returns 3 pointers"), Registry->GetRegisteredDoors().Num(), 3);

	// StepAllDoors (paused no-op + active stepping for camera & hero overloads) + ResetAllDoorsToClosed.
	UpperDoor->ToggleDoor();
	Registry->StepAllDoors(0.10f, true);
	TestEqual(TEXT("Paused StepAllDoors does not advance door"), UpperDoor->GetDoorModel().GetOpenAmount01(), 0.0);
	Registry->StepAllDoors(0.10f, false);
	TestTrue(TEXT("Unpaused StepAllDoors advances active door"), UpperDoor->GetDoorModel().GetOpenAmount01() > 0.0);

	BackDoor->ToggleDoor();
	const FMurimDoorBody DistantBody{FVector(9999.0, 9999.0, 200.0), 34.0, 180.0};
	Registry->StepAllDoors(0.10f, false, DistantBody);
	TestTrue(TEXT("Hero-overload StepAllDoors advances active door"), BackDoor->GetDoorModel().GetOpenAmount01() > 0.0);

	// UnregisterDoor + stale pointer purge during ResetAllDoorsToClosed.
	Registry->UnregisterDoor(InteriorDoor);
	TestEqual(TEXT("UnregisterDoor decrements count to 2"), Registry->GetDoorCount(), 2);
	TestNull(TEXT("Unregistered door no longer found by ID"),
	         Registry->FindDoorById(TEXT("B_ShopOpen_InteriorDoor_01")));

	Registry->ResetAllDoorsToClosed();
	TestTrue(TEXT("ResetAllDoorsToClosed closed UpperDoor"), UpperDoor->GetDoorModel().IsFullyClosed());
	TestTrue(TEXT("ResetAllDoorsToClosed closed BackDoor"), BackDoor->GetDoorModel().IsFullyClosed());

	// Under Crossings city data, untagged doors on matching building IDs are NOT treated as open storefronts.
	{
		const FMurimScopedCityData CrossingsScope(EMurimCityData::Crossings);
		TestFalse(TEXT("Crossings data does not block untagged doors by ID"),
		          Registry->IsOpenStorefrontAperture(BlockedSf));
	}

	// AMurimInteriorShelterVolume: ContainsWorldPoint (inside, edge, outside, rotated) & EvaluateFogSuppressionAtLocation.
	AMurimInteriorShelterVolume* VolA = World->SpawnActor<AMurimInteriorShelterVolume>();
	AMurimInteriorShelterVolume* VolB = World->SpawnActor<AMurimInteriorShelterVolume>();
	VolA->ConfigureShelterBox(TEXT("Shelter_A"), FVector(1000.0, 1000.0, 300.0), FVector(200.0, 100.0, 150.0), 0.60f);
	VolB->ConfigureShelterBox(TEXT("Shelter_B"), FVector(1100.0, 1000.0, 300.0), FVector(200.0, 100.0, 150.0), 1.50f);
	TestEqual(TEXT("BuildingId stored"), VolA->GetBuildingId(), FString(TEXT("Shelter_A")));
	TestTrue(TEXT("FogSuppressionAlpha clamped <= 1.0"),
	         FMath::IsNearlyEqual(VolB->GetFogSuppressionAlpha(), 1.0f, 1e-4f));
	TestTrue(TEXT("Center point inside VolA"), VolA->ContainsWorldPoint(FVector(1000.0, 1000.0, 300.0)));
	TestFalse(TEXT("Outside X rejected by VolA"), VolA->ContainsWorldPoint(FVector(1250.0, 1000.0, 300.0)));
	TestFalse(TEXT("Outside Y rejected by VolA"), VolA->ContainsWorldPoint(FVector(1000.0, 1150.0, 300.0)));
	TestFalse(TEXT("Outside Z rejected by VolA"), VolA->ContainsWorldPoint(FVector(1000.0, 1000.0, 500.0)));

	TestTrue(TEXT("EvaluateFogSuppressionAtLocation returns 0 outside all volumes"),
	         FMath::IsNearlyZero(
	             AMurimInteriorShelterVolume::EvaluateFogSuppressionAtLocation(World, FVector(-5000.0, 0.0, 300.0))));
	TestTrue(TEXT("EvaluateFogSuppressionAtLocation returns VolA alpha in VolA-only zone"),
	         FMath::IsNearlyEqual(
	             AMurimInteriorShelterVolume::EvaluateFogSuppressionAtLocation(World, FVector(850.0, 1000.0, 300.0)),
	             0.60f, 1e-3f));
	TestTrue(TEXT("EvaluateFogSuppressionAtLocation returns max alpha in overlapping zone"),
	         FMath::IsNearlyEqual(
	             AMurimInteriorShelterVolume::EvaluateFogSuppressionAtLocation(World, FVector(1050.0, 1000.0, 300.0)),
	             1.0f, 1e-3f));
	TestEqual(TEXT("EvaluateFogSuppressionAtLocation handles nullptr world"),
	          AMurimInteriorShelterVolume::EvaluateFogSuppressionAtLocation(nullptr, FVector::ZeroVector), 0.0f);

	return !HasAnyErrors();
}

// T-ENG-38: Exhaustive unit test of FMurimHeroSurface::Classify across every folder, harbor-works prefix, and fallback.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroSurfaceClassificationT38Test,
                                 "MurimGame.Runtime.Hero.T_ENG_38_HeroSurfaceClassification",
                                 GMurimDoorRuntimeTestFlags)

bool FMurimHeroSurfaceClassificationT38Test::RunTest(const FString& Parameters)
{
	FMurimScopedTestWorld TestWorld(false);
	UWorld* World = TestWorld.World;
	if (!TestNotNull(TEXT("Surface classification test world created"), World))
	{
		return false;
	}

	TestEqual(TEXT("nullptr component classifies as Other"),
	          static_cast<uint8>(FMurimHeroSurface::Classify(nullptr)), static_cast<uint8>(EMurimHeroSurface::Other));

	AActor* Host = World->SpawnActor<AActor>();
	UBoxComponent* PlainBox = NewObject<UBoxComponent>(Host, TEXT("PlainBox"));
	PlainBox->SetCollisionObjectType(ECC_WorldStatic);
	TestEqual(TEXT("Non-StaticMesh component classifies as Other"),
	          static_cast<uint8>(FMurimHeroSurface::Classify(PlainBox)), static_cast<uint8>(EMurimHeroSurface::Other));

	UBoxComponent* DoorLeafBox = NewObject<UBoxComponent>(Host, TEXT("DoorLeafBox"));
	DoorLeafBox->SetCollisionObjectType(ECC_MurimDoorLeaf);
	TestEqual(TEXT("ECC_MurimDoorLeaf classifies as Door"),
	          static_cast<uint8>(FMurimHeroSurface::Classify(DoorLeafBox)), static_cast<uint8>(EMurimHeroSurface::Door));

	UStaticMeshComponent* MeshComp = NewObject<UStaticMeshComponent>(Host, TEXT("TestMeshComp"));
	TestEqual(TEXT("StaticMeshComponent with null mesh classifies as Other"),
	          static_cast<uint8>(FMurimHeroSurface::Classify(MeshComp)), static_cast<uint8>(EMurimHeroSurface::Other));

	struct FSurfaceCase
	{
		const TCHAR* PackagePath;
		const TCHAR* AssetName;
		EMurimHeroSurface Expected;
	};
	const FSurfaceCase Cases[] = {
	    {TEXT("/Temp/Shuangjin/Meshes/Furniture/SM_TestStool"), TEXT("SM_TestStool"), EMurimHeroSurface::Furniture},
	    {TEXT("/Temp/Shuangjin/Meshes/Trade/SM_TestCrate"), TEXT("SM_TestCrate"), EMurimHeroSurface::Furniture},
	    {TEXT("/Temp/Shuangjin/Meshes/Street/SM_TestSign"), TEXT("SM_TestSign"), EMurimHeroSurface::Furniture},
	    {TEXT("/Temp/Shuangjin/Meshes/Plants/SM_TestBamboo"), TEXT("SM_TestBamboo"), EMurimHeroSurface::Foliage},
	    {TEXT("/Temp/Shuangjin/Meshes/Doors/SM_TestLeaf"), TEXT("SM_TestLeaf"), EMurimHeroSurface::Door},
	    {TEXT("/Temp/Shuangjin/Meshes/Works/SM_AwningFrame_01"), TEXT("SM_AwningFrame_01"),
	     EMurimHeroSurface::Furniture},
	    {TEXT("/Temp/Shuangjin/Meshes/Works/SM_Bollard_01"), TEXT("SM_Bollard_01"), EMurimHeroSurface::Furniture},
	    {TEXT("/Temp/Shuangjin/Meshes/Works/SM_Capstan_01"), TEXT("SM_Capstan_01"), EMurimHeroSurface::Furniture},
	    {TEXT("/Temp/Shuangjin/Meshes/Works/SM_LandingLamp_01"), TEXT("SM_LandingLamp_01"),
	     EMurimHeroSurface::Furniture},
	    {TEXT("/Temp/Shuangjin/Meshes/Works/SM_SlingRack_01"), TEXT("SM_SlingRack_01"), EMurimHeroSurface::Furniture},
	    {TEXT("/Temp/Shuangjin/Meshes/Works/SM_WeighingScale_01"), TEXT("SM_WeighingScale_01"),
	     EMurimHeroSurface::Furniture},
	    {TEXT("/Temp/Shuangjin/Meshes/Works/SM_HoistFrame_01"), TEXT("SM_HoistFrame_01"), EMurimHeroSurface::Structure},
	    {TEXT("/Temp/Shuangjin/Meshes/Walls/SM_WallBay_01"), TEXT("SM_WallBay_01"), EMurimHeroSurface::Structure},
	    {TEXT("/Temp/External/Props/SM_ForeignProp"), TEXT("SM_ForeignProp"), EMurimHeroSurface::Other},
	};
	for (const FSurfaceCase& Entry : Cases)
	{
		UPackage* Pkg = CreatePackage(Entry.PackagePath);
		UStaticMesh* Mesh = FindObject<UStaticMesh>(Pkg, Entry.AssetName);
		if (!Mesh)
		{
			Mesh = NewObject<UStaticMesh>(Pkg, Entry.AssetName, RF_Transient);
		}
		MeshComp->SetStaticMesh(Mesh);
		TestEqual(FString::Printf(TEXT("Classify %s"), Entry.PackagePath),
		          static_cast<uint8>(FMurimHeroSurface::Classify(MeshComp)), static_cast<uint8>(Entry.Expected));
		// Second call exercises static Known cache hit.
		TestEqual(FString::Printf(TEXT("Cached Classify %s"), Entry.PackagePath),
		          static_cast<uint8>(FMurimHeroSurface::Classify(MeshComp)), static_cast<uint8>(Entry.Expected));
	}

	return !HasAnyErrors();
}

#endif // WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING
