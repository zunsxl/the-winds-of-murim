#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Camera/MurimGhostCamera.h"
#include "Components/StaticMeshComponent.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Residents/MurimResidentAnimInstance.h"
#include "Residents/MurimResidentLaneSubsystem.h"
#include "Residents/MurimResidentMoveSubsystem.h"
#include "Residents/MurimResidentPlayer.h"
#include "Tests/Runtime/MurimResidentTestWalk.h"

namespace MurimLaneJump
{
using EPlace = EMurimLanePlace;

struct FStreet : MurimResidentTravel::FCityWalk
{
	UMurimResidentLaneSubsystem* Lane = nullptr;
	UMurimResidentMoveSubsystem* Moves = nullptr;
	UMurimTimeWeatherSubsystem* Time = nullptr;

	bool Open()
	{
		if (!Start())
		{
			return false;
		}
		Lane = World->GetSubsystem<UMurimResidentLaneSubsystem>();
		Moves = World->GetSubsystem<UMurimResidentMoveSubsystem>();
		Time = World->GetSubsystem<UMurimTimeWeatherSubsystem>();
		Mode->SetPlayMode(EMurimPlayMode::Inspection);
		if (!Lane || !Moves || !Time || !Mode->GetGhostCamera())
		{
			return false;
		}
		Lane->EnableForTest();
		Time->SetForcedSeed(20260101);
		At(3, 1800);
		for (int32 Id : {1, 2, 3, 4, 5, 12, 17, 19, 170, 173, 174})
		{
			if (!Cast->FindResident(Id) || (Id >= 17 && !Lane->CurrentOrder(Id)))
			{
				return false;
			}
		}
		return true;
	}

	void Frames(int32 Count, float Seconds = 0.05f)
	{
		for (int32 I = 0; I < Count; ++I)
		{
			++GFrameCounter;
			World->Tick(LEVELTICK_All, Seconds);
		}
	}

	void At(int32 Day, int32 Tick)
	{
		Time->ForceClockState(1, EMurimSeason::Spring, Day, Tick);
		Frames(2);
	}

	void Pass(int32 Hours)
	{
		Mode->OpenPassTimeModal();
		Frames(2);
		Mode->CommitPassTimeJump(EMurimPassTimePreset::CustomHours, Hours);
		Frames(1); // The first live frame already starts lifting the ink veil.
	}

	bool AtStop(int32 Id, EPlace Place, const TCHAR* Point) const
	{
		const auto* Order = Lane->CurrentOrder(Id);
		return Order && Order->Place == Place && Lane->IsAtAppointment(Id) &&
		       FVector::Dist(Cast->FindResident(Id)->GetActorLocation(), Target(Point)) < 3;
	}

	bool WalkToShop(FAutomationTestBase& Test, int32 FramesLeft)
	{
		auto* Grower = Cast->FindResident(17);
		while (FramesLeft-- > 0)
		{
			const FVector Was = Grower->GetActorLocation();
			Frames(1);
			const FVector Here = Grower->GetActorLocation();
			if (FVector::Dist2D(Was, Here) > 7.01 || FMath::Abs(Was.Z - Here.Z) > 38.5)
			{
				Test.AddError(TEXT("Skipped a step on the way to the shop"));
				return false;
			}
			if (AtStop(17, EPlace::Stock, TEXT("D5-19_R1")))
			{
				return true;
			}
		}
		return false;
	}
};

void CheckSwaps(FAutomationTestBase& Test, FStreet& City)
{
	City.At(6, 15 * 1800);
	Test.TestTrue(TEXT("Mender and drier at one another's porch"),
	              City.AtStop(19, EPlace::Stock, TEXT("D5-22_R1")) && City.AtStop(174, EPlace::Post, TEXT("D5-23_R1")));
	City.Pass(4);
	for (int32 Frame : {0, 60})
	{
		City.Frames(Frame);
		Test.TestTrue(TEXT("Mender and drier both home and unloaded"),
		              City.AtStop(19, EPlace::Porch, TEXT("D5-23_R1")) &&
		                  City.AtStop(174, EPlace::Porch, TEXT("D5-22_R1")) &&
		                  City.Cast->FindResident(19)->GetMoves().HasThingsOff() &&
		                  City.Cast->FindResident(174)->GetMoves().HasThingsOff());
	}

	City.At(3, 15 * 1800);
	Test.TestTrue(TEXT("Carrier on the orchard porch"), City.AtStop(173, EPlace::Stock, TEXT("D5-21_R1")));
	City.Pass(5);
	Test.TestTrue(TEXT("Buyer takes the carrier's place under cover"),
	              City.AtStop(170, EPlace::Visit, TEXT("D5-21_R1")));
}

void CheckBlockedSwap(FAutomationTestBase& Test, FStreet& City)
{
	// The carrier cannot leave the porch until the way to his stool is free. The buyer cannot take it yet.
	City.At(3, 20 * 1800);
	auto* Carrier = City.Cast->FindResident(173);
	auto* Buyer = City.Cast->FindResident(170);
	const FVector Exit = City.Moves->ClearPlace(*Carrier);
	const FVector Was = City.Person->GetActorLocation();
	City.At(3, 15 * 1800);
	const FVector Porch = Carrier->GetActorLocation();
	const FVector Shop = Buyer->GetActorLocation();
	City.Person->SetActorLocation(Exit);
	City.Pass(5);
	Test.TestTrue(TEXT("A blocked carrier still occupies the porch"),
	              Carrier->GetActorLocation().Equals(Porch, 0.1) && Buyer->GetActorLocation().Equals(Shop, 0.1) &&
	                  !City.Lane->IsAtAppointment(173) && !City.Lane->IsAtAppointment(170));
	City.Person->SetActorLocation(Was);
	for (int32 Frame = 0; Frame < 1600 && !City.AtStop(170, EPlace::Visit, TEXT("D5-21_R1")); ++Frame)
	{
		City.Frames(1);
	}
	Test.TestTrue(TEXT("Both finish the trip once the stool is free"),
	              City.AtStop(170, EPlace::Visit, TEXT("D5-21_R1")) && City.Lane->IsAtAppointment(173) &&
	                  City.Lane->CurrentOrder(173)->Place == EPlace::Table);
}

void CheckFurniture(FAutomationTestBase& Test, FStreet& City, int32 Tick)
{
	City.At(3, Tick);
	struct FSeat
	{
		AMurimResidentActor* Person;
		FVector Body;
		FVector Exit;
		AMurimResidentActor* Blocker;
		FVector Original;
	};
	TArray<FSeat> Seats;
	for (int32 Id : {17, 19, 170, 173, 174})
	{
		auto* Person = City.Cast->FindResident(Id);
		auto* Blocker = City.Cast->FindResident(Seats.Num() + 1);
		const FVector Body = Person->GetActorLocation();
		const FVector Exit = City.Moves->ClearPlace(*Person);
		Seats.Add({Person, Body, Exit, Blocker, Blocker->GetActorLocation()});
		Blocker->SetActorLocation(Exit + 46 * (Exit - Body).GetSafeNormal2D());
		Test.TestTrue(*FString::Printf(TEXT("Occupied approach for %d at tick %d, body gap %.1f cm"), Id, Tick,
		                               FVector::Dist2D(Blocker->GetActorLocation(), Body)),
		              Person->GetMoves().GetPosture() != EMurimResidentPosture::Standing &&
		                  FVector::Dist2D(Blocker->GetActorLocation(), Body) > 60 &&
		                  !FMurimFooting(*City.World, Person).CanStand(Exit));
	}
	City.Pass(1);
	for (const FSeat& Seat : Seats)
	{
		const auto& Person = *Seat.Person;
		Test.TestTrue(
		    *FString::Printf(TEXT("%d keeps the seat, load and exit at tick %d"), Person.GetPopulationId(), Tick),
		    Person.GetMoves().GetPosture() != EMurimResidentPosture::Standing && Person.GetMoves().HasThingsOff() &&
		        Person.GetActorLocation().Equals(Seat.Body, 0.1) &&
		        City.Moves->ClearPlace(Person).Equals(Seat.Exit, 0.1) &&
		        City.Lane->IsAtAppointment(Person.GetPopulationId()));
		Seat.Blocker->SetActorLocation(Seat.Original);
	}
	const auto Before = City.Lane->CurrentOrder(17)->Place;
	for (int32 Frame = 0; Frame < 3600 && !Seats.IsEmpty(); ++Frame)
	{
		City.Frames(1);
		Seats.RemoveAll(
		    [&](const FSeat& Seat)
		    {
			    const int32 Id = Seat.Person->GetPopulationId();
			    return City.Lane->CurrentOrder(Id)->Place != Before && City.Lane->IsAtAppointment(Id) &&
			           FVector::Dist2D(Seat.Person->GetActorLocation(), Seat.Body) > 80;
		    });
	}
	for (const FSeat& Seat : Seats)
	{
		Test.AddError(FString::Printf(TEXT("%d did not reach the next stop after the approach cleared at tick %d"),
		                              Seat.Person->GetPopulationId(), Tick));
	}
}

void CheckBlockedTrip(FAutomationTestBase& Test, FStreet& City)
{
	City.At(3, 1800);
	auto* Grower = City.Cast->FindResident(17);
	const FVector Exit = City.Moves->ClearPlace(*Grower);
	const FVector Was = City.Person->GetActorLocation();
	City.Person->SetActorLocation(City.Target(TEXT("D5-19_R1")));
	City.Pass(6);
	Test.TestTrue(TEXT("Blocked shop leaves the sleeper a way out"),
	              Grower->GetMoves().GetMove() == EMurimResidentMove::Sleep &&
	                  City.Moves->ClearPlace(*Grower).Equals(Exit, 0.1));
	City.Frames(240);
	Test.TestTrue(TEXT("The obstruction still holds the shop"),
	              !City.Lane->IsAtAppointment(17) &&
	                  City.Person->GetActorLocation().Equals(City.Target(TEXT("D5-19_R1")), 0.1));
	City.Person->SetActorLocation(Was);
	Test.TestTrue(TEXT("Gets off the bed and reaches the cleared shop"), City.WalkToShop(Test, 1500));
}

void CheckBlockedCrossing(FAutomationTestBase& Test, FStreet& City)
{
	// The orchard post is offset from the path marker. Observe the actual working place first.
	City.At(3, 8 * 1800);
	auto* Carrier = City.Cast->FindResident(173);
	const FVector Post = Carrier->GetActorLocation();
	const auto* Gate = City.Doors->FindDoorById(TEXT("D5-21_Door_01"));
	const auto* Pack = Carrier->GetThing(EMurimResidentThing::Load);
	if (!Test.TestTrue(TEXT("Loaded carrier at his post"), Gate && Pack && City.Lane->IsAtAppointment(173) &&
	                                                           City.Lane->CurrentOrder(173)->Place == EPlace::Post &&
	                                                           Carrier->HasOwnLoad()))
	{
		return;
	}

	City.At(3, 13020);
	const auto InOpening = [&]()
	{
		const FVector Local = Gate->GetActorTransform().InverseTransformPosition(Carrier->GetActorLocation());
		return Gate->GetDoorModel().IsFullyOpen() && FMath::Abs(Local.Y) < 5.0 && Local.X > 0 &&
		       Local.X < Gate->GetClearOpeningCm();
	};
	for (int32 Frame = 0; Frame < 600 && !InOpening(); ++Frame)
	{
		City.Frames(1);
	}
	if (!Test.TestTrue(TEXT("Carrier in the open doorway"), InOpening()))
	{
		return;
	}

	const FVector Was = City.Person->GetActorLocation();
	City.Person->SetActorLocation(Post);
	FVector Last = Carrier->GetActorLocation();
	City.Pass(1);
	Test.TestTrue(TEXT("After the jump he still needs the occupied post"),
	              City.Lane->CurrentOrder(173)->Place == EPlace::Post && !City.Lane->IsAtAppointment(173));
	double Step = 0;
	double Rise = 0;
	bool bWorn = true;
	const auto CheckStep = [&]()
	{
		const FVector Now = Carrier->GetActorLocation();
		Step = FMath::Max(Step, FVector::Dist2D(Last, Now));
		Rise = FMath::Max(Rise, FMath::Abs(Last.Z - Now.Z));
		bWorn &= Carrier->HasOwnLoad() && !Pack->IsVisible();
		Last = Now;
	};
	CheckStep();
	// Free the post when the leaves shut. The next order is already due at about 08:46.
	for (int32 Frame = 0; Frame < 120 && !Gate->GetDoorModel().IsFullyClosed(); ++Frame)
	{
		City.Frames(1);
		CheckStep();
	}
	Test.AddInfo(FString::Printf(TEXT("D5-21 shut at tick %d after the jump, carrier at %s"),
	                             City.Time->GetClockModel().GetTickInDay(), *Last.ToString()));
	Test.TestTrue(TEXT("Clears the threshold and lets the door close while the post is occupied"),
	              Gate->GetDoorModel().IsFullyClosed() && !City.Lane->IsAtAppointment(173) &&
	                  City.Person->GetActorLocation().Equals(Post, 0.1));
	City.Person->SetActorLocation(Was);
	for (int32 Frame = 0; Frame < 800 && !City.Lane->IsAtAppointment(173); ++Frame)
	{
		City.Frames(1);
		CheckStep();
	}
	Test.AddInfo(FString::Printf(TEXT("Carrier at %s, tick %d, step %.2f cm, rise %.2f cm"), *Last.ToString(),
	                             City.Time->GetClockModel().GetTickInDay(), Step, Rise));
	Test.TestTrue(*FString::Printf(TEXT("Walks without a jump (step %.2f cm, rise %.2f cm)"), Step, Rise),
	              Step <= 7.01 && Rise <= 38.5);
	Test.TestTrue(TEXT("Carries the pack through the door and on to work"), bWorn);
	Test.TestTrue(*FString::Printf(TEXT("Reaches the cleared post at %s (now %s, tick %d, walk %d, place %d)"),
	                               *Post.ToString(), *Last.ToString(), City.Time->GetClockModel().GetTickInDay(),
	                               int32(City.Travel->GetState(Carrier)), int32(City.Lane->CurrentOrder(173)->Place)),
	              City.Lane->IsAtAppointment(173) && City.Lane->CurrentOrder(173)->Place == EPlace::Post &&
	                  Last.Equals(Post, 3.0));
}

void CheckPause(FAutomationTestBase& Test, FStreet& City)
{
	City.At(3, 1800);
	City.Time->SetPaused(true);
	City.Pass(11);
	Test.TestTrue(TEXT("Pass Time restores a paused noon"),
	              City.Time->GetClockModel().IsPaused() && City.Time->GetClockModel().GetTickInDay() / 1800 == 12);
	TArray<FVector> Lunch;
	for (int32 Id : {17, 19, 170, 173, 174})
	{
		Lunch.Add(City.Cast->FindResident(Id)->GetActorLocation());
		Test.TestTrue(TEXT("At the table while the clock is still paused"),
		              City.Lane->IsAtAppointment(Id) && City.Lane->CurrentOrder(Id)->Place == EPlace::Table);
	}
	City.Time->SetPaused(false);
	City.Frames(2);
	int32 Index = 0;
	for (int32 Id : {17, 19, 170, 173, 174})
	{
		Test.TestTrue(TEXT("Resuming the clock cannot place anyone in view"),
		              City.Cast->FindResident(Id)->GetActorLocation().Equals(Lunch[Index++], 0.1));
	}
}

void CheckOccupiedJunction(FAutomationTestBase& Test, FStreet& City)
{
	// The stair to D5-19 has one landing reached by several paths. Changing paths cannot clear the landing.
	City.At(3, 26750);
	const FVector Junction(18040, -15290, 2917.16);
	const FVector Original = City.Person->GetActorLocation();
	City.Person->SetActorLocation(Junction);
	const auto* Grower = City.Cast->FindResident(17);
	Test.TestFalse(TEXT("A real body still occupies the landing"),
	               FMurimFooting(*City.World, Grower).CanStand(Junction));
	double Distance = 0;
	for (int32 Index = 0; Index < 600; ++Index)
	{
		const FVector Before = Grower->GetActorLocation();
		City.Frames(1);
		Distance += FVector::Dist2D(Before, Grower->GetActorLocation());
	}
	// From her post to the approach is 70 cm. Even the shortest detour to another approach is over 2 m.
	Test.TestTrue(*FString::Printf(TEXT("Waits at the approach without circling the landing (%.1f cm)"), Distance),
	              Distance > 60 && Distance < 90 && City.Person->GetActorLocation().Equals(Junction, 0.1));
	City.Person->SetActorLocation(Original);
	Test.TestTrue(TEXT("Continues through the cleared landing"), City.WalkToShop(Test, 600));
}

void CheckTwoApproaches(FAutomationTestBase& Test, FStreet& City)
{
	// The stair landing is free. One body obstructs both links to it from the mender's porch.
	City.At(3, 35500);
	const FVector Original = City.Person->GetActorLocation();
	const FVector Between(16220, -11776.15, 2447);
	City.Person->SetActorLocation(Between);
	const auto* Mender = City.Cast->FindResident(19);
	double Distance = 0.0;
	double Repeated = 0.0;
	for (int32 Frame = 0; Frame < 750; ++Frame)
	{
		const FVector Before = Mender->GetActorLocation();
		City.Frames(1);
		const double Step = FVector::Dist2D(Before, Mender->GetActorLocation());
		Distance += Step;
		if (Frame >= 450)
		{
			Repeated += Step;
		}
	}
	Test.TestTrue(*FString::Printf(TEXT("Waits after trying both approaches (%.1f cm total, %.1f cm repeated, at %s)"),
	                               Distance, Repeated, *Mender->GetActorLocation().ToString()),
	              Distance > 80 && Repeated < 1.0 && City.Person->GetActorLocation().Equals(Between, 0.1));
	City.Person->SetActorLocation(Original);
	City.Frames(1250);
	Test.TestTrue(TEXT("Continues through the cleared approaches"), City.AtStop(19, EPlace::Visit, TEXT("ST-04a/8")));
}

void CheckInterruptedVisit(FAutomationTestBase& Test, FStreet& City, bool bDelayReturn)
{
	// The same obstruction lasts almost until supper. Do not complete a 38 m journey to a stale stop.
	const FVector Original = City.Person->GetActorLocation();
	const FVector Between(16220, -11776.15, 2447);
	auto* Mender = City.Cast->FindResident(19);
	City.At(3, 35500);
	City.Person->SetActorLocation(Between);
	City.Frames(2800);
	City.Person->SetActorLocation(Original);
	City.Frames(70);
	Test.TestTrue(TEXT("Set off on the late visit"),
	              City.Lane->CurrentOrder(19)->Place == EPlace::Visit &&
	                  City.Lane->HoldsPassageForTest(19) &&
	                  City.Travel->GetState(City.Cast->FindResident(19)) == EMurimWalkState::Walking);
	const FVector Turn = Mender->GetActorLocation();
	if (bDelayReturn)
	{
		// Occupy the measured approach to the dinner stool before the new walk is requested.
		City.Person->SetActorLocation(FVector(16544.33, -11402.53, 2446.50));
	}
	double Farthest = 0;
	bool bReturning = false;
	for (int32 Frame = 0; Frame < 850; ++Frame)
	{
		City.Frames(1);
		if (!bReturning && City.Lane->CurrentOrder(19)->Place == EPlace::Table)
		{
			bReturning = true;
			const FVector Here = Mender->GetActorLocation();
			Test.AddInfo(FString::Printf(TEXT("Supper replaces the visit at %s"), *Here.ToString()));
			Test.TestTrue(TEXT("Keeps the lower steps for the return before crossing the landing"),
			              Here.Y > -12200 && City.Lane->HoldsPassageForTest(19));
			if (bDelayReturn)
			{
				City.Frames(40);
				Test.TestTrue(TEXT("Still waiting on the steps for a free place at supper"),
				              City.Travel->GetState(Mender) == EMurimWalkState::Idle &&
				                  City.Lane->HoldsPassageForTest(19));
				City.Person->SetActorLocation(Original);
			}
		}
		Farthest = FMath::Max(Farthest, FVector::Dist2D(Turn, Mender->GetActorLocation()));
	}
	Test.TestTrue(TEXT("Gives up the steps on arrival"), bReturning && !City.Lane->HoldsPassageForTest(19));
	Test.TestTrue(*FString::Printf(TEXT("Turns for supper when the order changes (farthest %.1f cm)"), Farthest),
	              Farthest < 1000 && City.Lane->CurrentOrder(19)->Place == EPlace::Table &&
	                  City.Lane->IsAtAppointment(19));
}

void CheckArrivalAtDeadline(FAutomationTestBase& Test, FStreet& City)
{
	City.At(3, 35500);
	auto* Mender = City.Cast->FindResident(19);
	for (int32 Frame = 0; Frame < 400 && !City.Lane->HoldsPassageForTest(19); ++Frame)
	{
		City.Frames(1);
	}
	// Finish at the home porch just before the lane processes the new appointment.
	Test.TestTrue(TEXT("Has an outbound reservation"), City.Lane->HoldsPassageForTest(19));
	Test.TestTrue(TEXT("Can finish at the porch"), City.Travel->WalkToPlace(Mender, TEXT("D5-23_R1")));
	for (int32 Frame = 0; Frame < 300 && City.Travel->GetState(Mender) != EMurimWalkState::Arrived; ++Frame)
	{
		City.Frames(1);
	}
	Test.TestTrue(TEXT("Arrived before the lane step"), City.Travel->GetState(Mender) == EMurimWalkState::Arrived &&
	                                                   City.Lane->HoldsPassageForTest(19));
	auto Clock = City.Time->GetClockModel();
	Clock.AdvanceByTicks(38500 - Clock.GetTickInDay());
	City.Lane->StepForTest(Clock, 20260101, 0.05);
	Test.TestTrue(TEXT("A completed trip cannot reserve the steps for a local walk"),
	              City.Lane->CurrentOrder(19)->Place == EPlace::Table && !City.Lane->HoldsPassageForTest(19));
}

void CheckResume(FAutomationTestBase& Test, FStreet& City)
{
	City.At(3, 13020);
	auto* Carrier = City.Cast->FindResident(173);
	const auto& Player = Carrier->GetAnim()->GetPlayer();
	int32 Strides = 0;
	for (int32 Frame = 0; Frame < 700 && Strides < 8; ++Frame)
	{
		City.Frames(1);
		Strides = Player.GetSpeed() > 70 && Carrier->HasOwnLoad() ? Strides + 1 : 0;
	}
	Test.TestTrue(TEXT("Under way with the load"), Strides == 8);
	for (const float Dt : {1.f / 120.f, 1.f / 20.f})
	{
		City.Mode->OpenPauseMenu();
		City.Frames(2, Dt);
		const FVector From = Carrier->GetActorLocation();
		const double Phase = Player.GetGaitShare();
		City.Frames(6, Dt);
		Test.TestTrue(TEXT("Stride holds with the carrier"), From.Equals(Carrier->GetActorLocation(), 0.01) &&
		                                                         Phase == Player.GetGaitShare() && Carrier->IsHeld());
		City.Mode->ClosePauseMenu();
		City.Frames(1, Dt);
		const double Step = FVector::Dist2D(From, Carrier->GetActorLocation());
		Test.TestTrue(
		    *FString::Printf(TEXT("Stride and load resume with the first step (%.2f cm at %.0f Hz)"), Step, 1.0 / Dt),
		    Step > 0 && Step < 141.0 * Dt && Phase != Player.GetGaitShare() && Carrier->HasOwnLoad());
	}
}

void CheckCamera(FAutomationTestBase& Test, FStreet& City)
{
	City.At(3, 26750);
	auto* Camera = City.Mode->GetGhostCamera();
	Camera->SetCameraPoseForPlaytest(18030, -15320, 3077, -120, -13);
	// This is the camera and junction from the rendered day. The lens has a query sphere for its own sweeps.
	const FVector Junction(18040, -15290, 2917.16);
	Test.TestTrue(TEXT("The active inspection lens covers the junction"),
	              Camera->GetActorEnableCollision() &&
	                  City.World->OverlapBlockingTestByChannel(Junction + FVector(0, 0, 97), FQuat::Identity, ECC_Pawn,
	                                                           FCollisionShape::MakeCapsule(30, 75)));
	Test.TestTrue(TEXT("The lens leaves the junction walkable"),
	              FMurimFooting(*City.World, City.Cast->FindResident(17)).CanStand(Junction));
	Test.TestTrue(TEXT("The grower delivers through the camera's position"), City.WalkToShop(Test, 740));
}

bool HasContact(AMurimResidentActor& Person)
{
	const TInlineComponentArray<UStaticMeshComponent*> Meshes(&Person);
	return Meshes.ContainsByPredicate([](const auto* Mesh) { return Mesh->GetFName() == TEXT("SoleContact"); });
}

void CheckTitle(FAutomationTestBase& Test, FStreet& City)
{
	City.At(3, 15 * 1800);
	Test.TestTrue(TEXT("Only the original broker has the workroom lamp contact"),
	              HasContact(*City.Cast->FindResident(12)) && !HasContact(*City.Cast->FindResident(170)));
	City.Mode->ReturnToTitle();
	City.Frames(2);
	for (int32 Id : {17, 19, 170, 173, 174})
	{
		const auto* Person = City.Cast->FindResident(Id);
		const auto& Spec = Person->GetResident();
		Test.TestTrue(
		    *FString::Printf(TEXT("Restored %d even when placed without a walk"), Id),
		    Person->GetActorLocation().Equals(FVector(Spec.FeetCm.X, Spec.FeetCm.Y, Spec.FeetCm.Z), 0.1) &&
		        FMath::Abs(FMath::FindDeltaAngleDegrees(double(Spec.YawDeg), Person->GetActorRotation().Yaw)) < 0.1);
	}
}
} // namespace MurimLaneJump

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimLaneJumpTest, "MurimGame.Runtime.Residents.T_ENG_92_LaneJumps",
                                 MurimResidentTravel::Flags)
bool FMurimLaneJumpTest::RunTest(const FString&)
{
	using namespace MurimLaneJump;
	FStreet City;
	if (!TestTrue(TEXT("East terrace under the live clock"), City.Open()))
	{
		return false;
	}
	CheckSwaps(*this, City);
	CheckBlockedSwap(*this, City);
	CheckFurniture(*this, City, 6900);
	CheckFurniture(*this, City, 20100);
	CheckBlockedTrip(*this, City);
	CheckBlockedCrossing(*this, City);
	CheckPause(*this, City);
	CheckOccupiedJunction(*this, City);
	CheckTwoApproaches(*this, City);
	CheckInterruptedVisit(*this, City, false);
	CheckInterruptedVisit(*this, City, true);
	CheckArrivalAtDeadline(*this, City);
	CheckResume(*this, City);
	CheckCamera(*this, City);
	CheckTitle(*this, City);
	return !HasAnyErrors();
}
#endif
