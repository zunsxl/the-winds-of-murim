#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "CollisionQueryParams.h"
#include "Components/CapsuleComponent.h"
#include "Engine/HitResult.h"
#include "Engine/World.h"
#include "Hero/MurimHeroCharacter.h"
#include "Misc/AutomationTest.h"
#include "Residents/MurimResidentActor.h"
#include "Tests/MurimCityDataScope.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"
#include "World/MurimDoorActor.h"
#include "World/MurimDoorRegistrySubsystem.h"

namespace MurimDoorPassageTests
{
constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                       EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;
constexpr float Dt = 0.05f;

/** The registry owns the only step. No game mode, resident data, navigation or animation assets are required. */
struct FDoorway
{
	FMurimScopedCityData City{EMurimCityData::Crossings};
	FMurimScopedTestWorld Scope;
	UWorld* World = Scope.World;
	UMurimDoorRegistrySubsystem* Doors = World ? World->GetSubsystem<UMurimDoorRegistrySubsystem>() : nullptr;
	AMurimDoorActor* Door = World ? World->SpawnActor<AMurimDoorActor>() : nullptr;
	AMurimResidentActor* Walker = World ? World->SpawnActor<AMurimResidentActor>() : nullptr;
	FMurimDoorBody Hero{FVector::ZeroVector};

	bool IsReady() const
	{
		return Door && Walker && Doors;
	}

	void Fit(EMurimDoorVariant Variant, int32 Sign = 1) const
	{
		FMurimDoorInstanceSpec Spec;
		Spec.DoorId = TEXT("Passage_Door_01");
		Spec.Variant = Variant;
		Spec.HingeSign = Sign;
		Spec.LocationCm = FVector(1500.0, 240.0, 200.0);
		Spec.YawDeg = 37.0f;
		Spec.ClearOpeningCm = Variant == EMurimDoorVariant::CourtyardGate ? 300.0 : 160.0;
		Door->InitializeFromSpec(Spec);
		Doors->RegisterDoor(Door);
	}

	FVector Centre(double AcrossCm) const
	{
		const bool bSlider = Door->GetDoorVariant() == EMurimDoorVariant::SlidingLattice;
		const double X = bSlider ? 0.0 : Door->GetClearOpeningCm() * 0.5;
		return Door->GetActorTransform().TransformPosition(FVector(X, AcrossCm, 0.0));
	}

	bool BlocksCrossing(int32 From) const
	{
		const UCapsuleComponent* Body = Walker->GetBody();
		const FVector Up = FVector::UpVector * Body->GetScaledCapsuleHalfHeight();
		const FCollisionQueryParams Query(SCENE_QUERY_STAT(MurimDoorPassage), false, Walker);
		FHitResult Hit;
		return World->SweepSingleByChannel(Hit, Centre(240.0 * From) + Up, Centre(-240.0 * From) + Up, FQuat::Identity,
		                                   ECC_Pawn, Body->GetCollisionShape(), Query);
	}

	void Settle() const
	{
		for (int32 Frame = 0; Frame < 20; ++Frame)
		{
			Doors->StepAllDoors(Dt, false, Hero);
		}
	}
};
} // namespace MurimDoorPassageTests

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimDoorBothWaysTest, "MurimGame.Runtime.Residents.T_ENG_68_BothWays",
                                 MurimDoorPassageTests::Flags)
bool FMurimDoorBothWaysTest::RunTest(const FString&)
{
	using namespace MurimDoorPassageTests;
	FDoorway Way;
	if (!TestTrue(TEXT("Doorway created"), Way.IsReady()))
	{
		return false;
	}
	for (const auto Variant : {EMurimDoorVariant::SingleHinged, EMurimDoorVariant::DoubleHinged,
	                           EMurimDoorVariant::SlidingLattice, EMurimDoorVariant::CourtyardGate})
	{
		Way.Fit(Variant);
		for (const int32 From : {-1, 1})
		{
			Way.Walker->SetActorLocation(Way.Centre(240.0 * From));
			const FString Case = FString::Printf(TEXT("Door %d from %d "), static_cast<int32>(Variant), From);
			TestTrue(Case + TEXT("blocks a capsule before opening"), Way.BlocksCrossing(From));
			if (From < 0)
			{
				Way.Door->ToggleDoor();
				Way.Settle();
				TestTrue(Case + TEXT("was left open by the hero"), Way.Door->GetDoorModel().IsFullyOpen());
			}
			Way.Door->BeginPassage(Way.Walker);
			Way.Door->BeginPassage(Way.Walker);
			Way.Settle();
			TestTrue(Case + TEXT("opens all the way"), Way.Door->GetDoorModel().IsFullyOpen());
			TestFalse(Case + TEXT("leaves the crossing clear"), Way.BlocksCrossing(From));
			Way.Walker->SetActorLocation(Way.Centre(0.0));
			Way.Door->ToggleDoor();
			Way.Settle();
			TestTrue(Case + TEXT("keeps the opening while held"), Way.Door->GetDoorModel().IsFullyOpen());
			Way.Walker->SetActorLocation(Way.Centre(-240.0 * From));
			Way.Door->EndPassage(Way.Walker);
			Way.Settle();
			TestTrue(Case + TEXT("shuts on a single release"), Way.Door->GetDoorModel().IsFullyClosed());
			TestTrue(Case + TEXT("blocks on the return"), Way.BlocksCrossing(-From));
			TestFalse(Case + TEXT("leaves the active set"), Way.Door->NeedsStep());
		}
	}
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimSharedDoorTest, "MurimGame.Runtime.Residents.T_ENG_68_SharedDoor",
                                 MurimDoorPassageTests::Flags)
bool FMurimSharedDoorTest::RunTest(const FString&)
{
	using namespace MurimDoorPassageTests;
	FDoorway Way;
	if (!TestTrue(TEXT("Doorway created"), Way.IsReady()))
	{
		return false;
	}
	Way.Fit(EMurimDoorVariant::DoubleHinged);
	auto* Second = Way.World->SpawnActor<AMurimResidentActor>(Way.Centre(-240.0), FRotator::ZeroRotator);
	if (!TestNotNull(TEXT("Second walker"), Second))
	{
		return false;
	}
	Way.Walker->SetActorLocation(Way.Centre(240.0));
	const FMurimDoorStateModel& State = Way.Door->GetDoorModel();
	Way.Door->ToggleDoor();
	Way.Doors->StepAllDoors(Dt, false, Way.Hero);
	const double First = State.GetOpenAmount01();
	TestTrue(TEXT("Hero started opening"), First > 0.0 && First < 0.5);
	Way.Door->BeginPassage(Way.Walker);
	Way.Doors->StepAllDoors(Dt, true, Way.Hero);
	TestEqual(TEXT("Paused exactly where the hero left it"), State.GetOpenAmount01(), First);
	Way.Doors->StepAllDoors(Dt, false, Way.Hero);
	TestEqual(TEXT("Already opening advances once"), State.GetOpenAmount01(), 2.0 * First);
	Way.Door->EndPassage(Way.Walker);
	Way.Doors->StepAllDoors(Dt, false, Way.Hero);
	TestEqual(TEXT("Cancellation reverses in place"), State.GetOpenAmount01(), First);
	Way.Door->BeginPassage(Second);
	Way.Doors->StepAllDoors(Dt, false, Way.Hero);
	TestEqual(TEXT("Next walker reverses the closing door"), State.GetOpenAmount01(), 2.0 * First);
	Way.Door->BeginPassage(Way.Walker);
	Way.Settle();
	Way.Door->EndPassage(Way.Walker);
	Way.Door->EndPassage(Way.Walker);
	Way.Settle();
	TestTrue(TEXT("One release cannot strand the other walker"), State.IsFullyOpen());
	Second->Destroy();
	Way.Doors->StepAllDoors(Dt, true);
	TestTrue(TEXT("Pause holds even an abandoned door"), State.IsFullyOpen());
	Way.Settle();
	TestTrue(TEXT("A destroyed last walker cannot leave the door open"), State.IsFullyClosed());
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimDoorClearanceTest, "MurimGame.Runtime.Residents.T_ENG_68_Clearance",
                                 MurimDoorPassageTests::Flags)
bool FMurimDoorClearanceTest::RunTest(const FString&)
{
	using namespace MurimDoorPassageTests;
	FDoorway Way;
	if (!TestTrue(TEXT("Doorway created"), Way.IsReady()))
	{
		return false;
	}
	Way.Fit(EMurimDoorVariant::SlidingLattice, -1);
	const FMurimDoorStateModel& State = Way.Door->GetDoorModel();
	Way.Walker->SetActorLocation(Way.Door->GetActorTransform().TransformPosition(FVector(-165.0, 0.0, 0.0)));
	Way.Door->BeginPassage(Way.Walker);
	Way.Settle();
	TestTrue(TEXT("Slider at its stop"), State.IsFullyOpen());
	TestFalse(TEXT("Cannot turn solid through a resident"), Way.Door->AreLeavesBlockingPawns());
	Way.Walker->SetActorLocation(Way.Centre(0.0));
	Way.Doors->StepAllDoors(Dt, false);
	TestTrue(TEXT("Inspection restores collision when the leaf is clear"), Way.Door->AreLeavesBlockingPawns());
	Way.Door->EndPassage(Way.Walker);
	Way.Doors->StepAllDoors(Dt, false);
	TestEqual(TEXT("Cancellation in the track holds the panel"), State.GetOpenAmount01(), 1.0);
	TestFalse(TEXT("No collision returns inside the walker"), Way.Door->AreLeavesBlockingPawns());
	Way.Walker->SetActorLocation(Way.Centre(240.0));
	Way.Hero.FeetCm = Way.Centre(0.0);
	Way.Settle();
	TestEqual(TEXT("The hero can follow through"), State.GetOpenAmount01(), 1.0);
	Way.Hero.FeetCm = Way.Centre(-240.0);
	Way.Settle();
	TestTrue(TEXT("Clear track shuts"), State.IsFullyClosed() && Way.Door->AreLeavesBlockingPawns());

	Way.Fit(EMurimDoorVariant::DoubleHinged, -1);
	Way.Door->ToggleDoor();
	Way.Settle();
	// Another resident is in the second leaf's arc and has never made a passage request.
	Way.Walker->SetActorLocation(Way.Door->GetActorTransform().TransformPosition(FVector(120.0, -55.0, 0.0)));
	Way.Door->ToggleDoor();
	Way.Settle();
	TestEqual(TEXT("Manual close waits for a bystander"), State.GetOpenAmount01(), 1.0);
	Way.Walker->SetActorLocation(Way.Centre(0.0) + FVector::UpVector * 400.0);
	Way.Settle();
	TestTrue(TEXT("A resident upstairs cannot hold the ground floor"), State.IsFullyClosed());
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimDoorPassageResetTest, "MurimGame.Runtime.Residents.T_ENG_68_Reset",
                                 MurimDoorPassageTests::Flags)
bool FMurimDoorPassageResetTest::RunTest(const FString&)
{
	using namespace MurimDoorPassageTests;
	FDoorway Way;
	if (!TestTrue(TEXT("Doorway created"), Way.IsReady()))
	{
		return false;
	}
	Way.Fit(EMurimDoorVariant::CourtyardGate);
	Way.Walker->SetActorLocation(Way.Centre(-240.0));
	const FMurimDoorStateModel& State = Way.Door->GetDoorModel();
	Way.Door->BeginPassage(Way.Walker);
	Way.Doors->UnregisterDoor(Way.Door);
	Way.Settle();
	TestEqual(TEXT("Unregistered door cannot advance"), State.GetOpenAmount01(), 0.0);
	Way.Doors->RegisterDoor(Way.Door);
	Way.Settle();
	TestTrue(TEXT("Registration resumes an active passage"), State.IsFullyOpen());
	Way.Doors->ResetAllDoorsToClosed();
	TestTrue(TEXT("Session reset clears passage and collision state"), State.IsFullyClosed() && !Way.Door->NeedsStep());
	Way.Door->ToggleDoor();
	Way.Door->EndPassage(Way.Walker);
	Way.Settle();
	TestTrue(TEXT("Late release cannot close the new session's door"), State.IsFullyOpen());
	auto* Parked =
	    Way.World->SpawnActor<AMurimHeroCharacter>(Way.Centre(0.0) + FVector(0.0, 0.0, 92.0), FRotator::ZeroRotator);
	if (!TestNotNull(TEXT("Parked hero"), Parked))
	{
		return false;
	}
	Parked->SetActorEnableCollision(false);
	Way.Door->BeginPassage(Way.Walker);
	Way.Door->EndPassage(Way.Walker);
	Way.Doors->StepAllDoors(Dt, false);
	TestEqual(TEXT("Inspection also guards the parked hero"), State.GetOpenAmount01(), 1.0);
	Parked->SetActorLocation(Way.Centre(240.0) + FVector(0.0, 0.0, 92.0));
	for (int32 Frame = 0; Frame < 20; ++Frame)
	{
		Way.Doors->StepAllDoors(Dt, false);
	}
	TestTrue(TEXT("Inspection finishes closing after she clears"), State.IsFullyClosed());
	return !HasAnyErrors();
}

#endif
