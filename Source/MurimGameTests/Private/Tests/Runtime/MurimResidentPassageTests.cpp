#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Tests/Runtime/MurimResidentTestWalk.h"
#include "Core/MurimTimeWeatherSubsystem.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentDoorsInSequence, "MurimGame.Runtime.Residents.T_ENG_75_PastTheDoor",
                                 MurimResidentTravel::Flags)
bool FMurimResidentDoorsInSequence::RunTest(const FString&)
{
	using namespace MurimResidentTravel;
	FCityWalk City;
	if (!TestTrue(TEXT("T-ENG-75 load the city"), City.Start()))
	{
		return false;
	}

	// Walk through and turn immediately without the pause between individual requests in T-ENG-70.
	// The strong room has a turn of over 90 degrees right into the closing leaf.
	auto Through = [&](const FString& Name, int32 From, int32 To)
	{
		AMurimDoorActor* Door = City.Doors->FindDoorById(Name);
		const auto& Points = City.Routes->GetPoints();
		City.Person->SetActorLocation(Points[From]);
		if (!TestNotNull(TEXT("Closing door"), Door) ||
		    !TestTrue(TEXT("Request a continuous walk"), City.Travel->WalkTo(City.Person, Points[To])) ||
		    !City.Arrive(*this, Points[To], INDEX_NONE, .25f, 40.0, Door))
		{
			return false;
		}
		for (int32 I = 0; I < 20 && Door->NeedsStep(); ++I)
		{
			City.Step(.25f);
		}
		if (!Door->GetDoorModel().IsFullyClosed() || !Door->AreLeavesBlockingPawns())
		{
			AddError(FString::Printf(TEXT("%s stayed open or non-solid after walking from %d to %d"), *Name, From, To));
			return false;
		}
		return true;
	};
	const auto& Places = City.Routes->GetPlaces();
	if (!Through(TEXT("D3-01_InteriorDoor_02"), Places.FindChecked(TEXT("D3-01_InteriorDoor_02/out")),
	             Places.FindChecked(TEXT("D3-01_Strong"))))
	{
		return false;
	}

	int32 Turns = 0;
	for (const auto& Door : City.Routes->GetLinks())
	{
		if (Door.DoorId.IsEmpty())
		{
			continue;
		}
		for (const int32 Exit : {Door.A, Door.B})
		{
			for (const int32 Id : City.Routes->LinksAt(Exit))
			{
				const auto& Next = City.Routes->GetLinks()[Id];
				if (Next.DoorId.IsEmpty())
				{
					if (!Through(Door.DoorId, Door.Other(Exit), Next.Other(Exit)))
					{
						return false;
					}
					++Turns;
				}
			}
		}
	}
	AddInfo(FString::Printf(TEXT("T-ENG-75 checked %d turns after doorways"), Turns));
	return TestTrue(TEXT("At least two follow-on walks per door on average"), Turns >= 604);
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentSailLoft, "MurimGame.Runtime.Residents.T_ENG_75_SailLoft",
                                 MurimResidentTravel::Flags)
bool FMurimResidentSailLoft::RunTest(const FString&)
{
	using namespace MurimResidentTravel;
	FCityWalk City;
	if (!TestTrue(TEXT("T-ENG-75 load the furnished city"), City.Start()) || !City.Go(*this, TEXT("D1-01_Loft")))
	{
		return false;
	}
	// This spot under the separately placed SM_Sail_Hung has a solid floor and no pawn collision.
	const FVector Sail(-15752, -3160, 651.3);
	const FMurimFooting Ground(*City.World, City.Person);
	TestTrue(TEXT("No physics hull at the sail"), Ground.CanStand(Sail));
	const FMurimFooting Live(*City.Person, *City.Routes);
	const FVector Near = Sail - FVector(0, 4, 0);
	TestTrue(TEXT("Only the cloth blocks this step"), Ground.Measure(Near, Sail));
	TestFalse(TEXT("The measured walk also respects the sail"), Live.Measure(Near, Sail));
	TestFalse(TEXT("Do not join through cloth"),
	          City.Routes->AllowsWalk(Sail - FVector(0, 75, 0), Sail + FVector(0, 75, 0)));
	TestFalse(TEXT("No free-position order into the sail"), City.Travel->WalkTo(City.Person, Sail));
	TestFalse(TEXT("No free-position order into the net"),
	          City.Travel->WalkTo(City.Person, FVector(-16050, -2640, 651.3)));
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentParkedHero, "MurimGame.Runtime.Residents.T_ENG_75_ParkedHero",
                                 MurimResidentTravel::Flags)
bool FMurimResidentParkedHero::RunTest(const FString&)
{
	using namespace MurimResidentTravel;
	FCityWalk City;
	if (!TestTrue(TEXT("T-ENG-75 load the city with the hero"), City.Start() && City.Mode->IsHeroActive()))
	{
		return false;
	}
	const FString Near = TEXT("ST-00a/cross1/a");
	const FString Far = TEXT("ST-00a/cross1/b");
	AMurimHeroCharacter* Hero = City.Mode->GetHero();
	if (!City.Go(*this, Near))
	{
		return false;
	}
	const FVector A = City.Target(Near);
	const FVector B = City.Target(Far);
	Hero->PlaceAt(B, 0);
	City.Mode->TogglePlayMode();
	TestFalse(TEXT("The inspection camera parks the hero"), Hero->GetActorEnableCollision());
	const FMurimFooting Ground(*City.World, City.Person);
	TestFalse(TEXT("The parked hero keeps her space"), City.Travel->WalkTo(City.Person, B));
	TestFalse(TEXT("A parked hero occupies the destination"), Ground.CanStand(B));
	TestTrue(TEXT("A resident can request the named place"), City.Travel->WalkToPlace(City.Person, Far));
	for (int32 I = 0; I < 30; ++I)
	{
		City.Step(.05f);
	}
	const FMurimDoorBody Body = Hero->GetDoorBody();
	TestTrue(TEXT("Waits outside her capsule while she is parked"),
	         City.Travel->GetState(City.Person) == EMurimWalkState::Waiting &&
	             FVector::Dist2D(City.Person->GetActorLocation(), Body.FeetCm) >=
	                 Body.RadiusCm + FMurimFooting::RadiusCm);
	City.Mode->TogglePlayMode();
	TestTrue(TEXT("Returning to the hero leaves both people clear"),
	         Hero->GetActorEnableCollision() && City.Person->GetActorLocation().Equals(A, .1));
	City.Mode->ReturnHeroToStart();
	if (!City.Arrive(*this, B))
	{
		return false;
	}
	// Park her in the way after the first step, once the resident has cached the floor profile.
	if (!TestTrue(TEXT("Begin a clear crossing"), City.Travel->WalkToPlace(City.Person, Near)))
	{
		return false;
	}
	for (int32 I = 0; I < 30 && City.Person->GetActorLocation().Equals(B, .1); ++I)
	{
		City.Step(.05f);
	}
	Hero->PlaceAt((A + B) * .5, 0);
	City.Mode->TogglePlayMode();
	for (int32 I = 0; I < 25; ++I)
	{
		City.Step(.05f);
	}
	TestTrue(TEXT("A parked hero also stops an underway walk"),
	         City.Travel->GetState(City.Person) == EMurimWalkState::Waiting &&
	             FVector::Dist2D(City.Person->GetActorLocation(), Hero->GetFeetCm()) >=
	                 Body.RadiusCm + FMurimFooting::RadiusCm);
	City.Mode->TogglePlayMode();
	City.Mode->ReturnHeroToStart();
	return City.Arrive(*this, A) && !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentWaitingOrders, "MurimGame.Runtime.Residents.T_ENG_76_WaitingOrders",
                                 MurimResidentTravel::Flags)
bool FMurimResidentWaitingOrders::RunTest(const FString&)
{
	using namespace MurimResidentTravel;
	FCityWalk City;
	if (!TestTrue(TEXT("T-ENG-76 load the saved city"), City.Start()))
	{
		return false;
	}
	const FString Name = TEXT("D1-01_Door_01");
	AMurimDoorActor* Door = City.Doors->FindDoorById(Name);
	if (!TestNotNull(TEXT("Gate"), Door) || !City.Go(*this, Name + TEXT("/out")))
	{
		return false;
	}
	const FVector Start = City.Person->GetActorLocation();
	for (const bool bCancel : {true, false})
	{
		if (!TestTrue(TEXT("Go inside"), City.Travel->WalkToPlace(City.Person, Name + TEXT("/in"))))
		{
			return false;
		}
		for (int32 I = 0; I < 40 && Door->GetDoorModel().GetOpenAmount01() == 0.0; ++I)
		{
			City.Step(.05f);
		}
		TestTrue(TEXT("Still outside while the door opens"),
		         Door->GetDoorModel().IsMoving() && City.Person->GetActorLocation().Equals(Start, .1));
		if (bCancel)
		{
			City.Travel->Stop(City.Person);
			TestTrue(TEXT("An unstarted crossing can be cancelled immediately"),
			         City.Travel->GetState(City.Person) == EMurimWalkState::Idle);
		}
		else
		{
			TestTrue(TEXT("Change destination while outside"),
			         City.Travel->WalkToPlace(City.Person, Name + TEXT("/out")));
			TestTrue(TEXT("The replacement order starts on the near side"),
			         City.Travel->GetState(City.Person) == EMurimWalkState::Arrived);
		}
		for (int32 I = 0; I < 80; ++I)
		{
			City.Step(.05f);
			if (!City.Person->GetActorLocation().Equals(Start, .1))
			{
				AddError(TEXT("Entered the gate after cancellation or redirection"));
				return false;
			}
		}
		TestTrue(TEXT("The abandoned request let the gate close"), Door->GetDoorModel().IsFullyClosed());
	}
	return !HasAnyErrors();
}

namespace MurimResidentTravel
{
struct FDoorExchange
{
	FCityWalk& City;
	AMurimResidentActor* One;
	AMurimResidentActor* Two;
	AMurimDoorActor* Door;
	FVector A;
	FVector B;

	bool Finished() const
	{
		return City.Travel->GetState(One) == EMurimWalkState::Arrived &&
		       City.Travel->GetState(Two) == EMurimWalkState::Arrived && Door->GetDoorModel().IsFullyClosed();
	}

	bool Check(FAutomationTestBase& Test, float Step, bool bStaggered = false) const
	{
		const bool bSnow =
		    City.World->GetSubsystem<UMurimTimeWeatherSubsystem>()->GetDisplayWeather() == EMurimWeatherState::Snow;
		const auto MaxStep = [=](const AMurimResidentActor& Walker)
		{ return FMath::Min(140., Walker.GetWalkCycleCm() * 1.2) * (bSnow ? .75 : 1.) * Step + .01; };
		const double FirstLimit = MaxStep(*One), SecondLimit = MaxStep(*Two);
		const FString& Name = Door->GetDoorId();
		bool bAtLanding = !bStaggered;
		bool bEnteredFirst = false, bReturned = false;
		for (int32 I = 0; I * Step < 15.f; ++I)
		{
			const FVector WasOne = One->GetActorLocation(), WasTwo = Two->GetActorLocation();
			City.Step(Step);
			const FVector Here = One->GetActorLocation(), There = Two->GetActorLocation();
			const bool bMovedThrough = !WasOne.Equals(Here, .01) || (bAtLanding && !WasTwo.Equals(There, .01));
			if (FVector::Dist2D(Here, There) < 2.0 * FMurimFooting::RadiusCm ||
			    FVector::Dist2D(WasOne, Here) > FirstLimit || FVector::Dist2D(WasTwo, There) > SecondLimit ||
			    !City.Routes->AllowsWalk(WasOne, Here) || !City.Routes->AllowsWalk(WasTwo, There) ||
			    (bMovedThrough && Door->GetDoorModel().GetOpenAmount01() < .999))
			{
				Test.AddError(FString::Printf(TEXT("Unsafe movement while passing at %s"), *Name));
				return false;
			}
			bAtLanding |= There.Equals(B, .1);
			bEnteredFirst |= !bAtLanding && !Here.Equals(A, .1);
			bReturned |= bEnteredFirst && Here.Equals(A, .1);
			if (Finished())
			{
				break;
			}
		}
		if (bStaggered &&
		    !Test.TestTrue(*FString::Printf(TEXT("At %s one entered before the other arrived, then made room"), *Name),
		                   bAtLanding && bEnteredFirst && bReturned))
		{
			return false;
		}
		return Test.TestTrue(*FString::Printf(TEXT("Both passed at %s. States %d and %d, positions %s and %s"), *Name,
		                                      int32(City.Travel->GetState(One)), int32(City.Travel->GetState(Two)),
		                                      *One->GetActorLocation().ToString(), *Two->GetActorLocation().ToString()),
		                     Finished() && One->GetActorLocation().Equals(B, .1) &&
		                         Two->GetActorLocation().Equals(A, .1) && Door->AreLeavesBlockingPawns());
	}

	double GapSquared(FVector Point) const
	{
		Point.Z = 0.0;
		return FMath::PointDistToSegmentSquared(Point, FVector(A.X, A.Y, 0), FVector(B.X, B.Y, 0));
	}

	// Start the second person at a connected point clear of the entire door link.
	int32 Approach(int32 Landing) const
	{
		const auto& Points = City.Routes->GetPoints();
		TArray<int32> Nearby{Landing};
		int32 Best = INDEX_NONE;
		for (int32 I = 0; I < Nearby.Num(); ++I)
		{
			const int32 Point = Nearby[I];
			if (GapSquared(Points[Point]) > FMath::Square(85.0))
			{
				if (Best == INDEX_NONE ||
				    FVector::DistSquared2D(Points[Point], B) < FVector::DistSquared2D(Points[Best], B))
				{
					Best = Point;
				}
				continue;
			}
			for (const int32 Id : City.Routes->LinksAt(Point))
			{
				const auto& Link = City.Routes->GetLinks()[Id];
				if (Link.DoorId.IsEmpty() && !Link.bCartCrossing)
				{
					Nearby.AddUnique(Link.Other(Point));
				}
			}
		}
		return Best;
	}

	bool Stagger(FAutomationTestBase& Test)
	{
		const FString& Name = Door->GetDoorId();
		FString From = Name + TEXT("/in"), To = Name + TEXT("/out");
		const auto& Places = City.Routes->GetPlaces();
		int32 Start = Approach(Places.FindChecked(To));
		if (Start == INDEX_NONE)
		{
			// Some doors open directly onto a guarded crossing. Use the inside approach there.
			Swap(From, To);
			Swap(A, B);
			Start = Approach(Places.FindChecked(To));
		}
		if (!Test.TestTrue(*FString::Printf(TEXT("Walk to the landing at %s"), *Name), Start != INDEX_NONE))
		{
			return false;
		}
		const FVector Room = City.Routes->GetPoints()[Start];
		One->SetActorLocationAndRotation(A, (B - A).Rotation());
		Two->SetActorLocationAndRotation(Room, (B - Room).Rotation());
		Door->ToggleDoor(nullptr);
		for (int32 I = 0; I < 40 && !Door->GetDoorModel().IsFullyOpen(); ++I)
		{
			City.Step(.05f);
		}
		if (!Test.TestTrue(TEXT("Approach the open door"),
		                   Door->GetDoorModel().IsFullyOpen() && City.Travel->WalkToPlace(Two, From)))
		{
			return false;
		}
		// The incoming walker is still clear when the first checks the open threshold.
		for (int32 I = 0; I < 300 && GapSquared(Two->GetActorLocation()) > FMath::Square(78.0); ++I)
		{
			City.Step(.05f);
		}
		return Test.TestTrue(*FString::Printf(TEXT("Approached the open door at %s"), *Name),
		                     Door->GetDoorModel().IsFullyOpen() &&
		                         GapSquared(Two->GetActorLocation()) <= FMath::Square(78.0)) &&
		       Test.TestTrue(TEXT("Start across as the other walker approaches"), City.Travel->WalkToPlace(One, To)) &&
		       Check(Test, .05f, true);
	}
};
} // namespace MurimResidentTravel

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentOppositeDoors, "MurimGame.Runtime.Residents.T_ENG_76_OppositeDoors",
                                 MurimResidentTravel::Flags)
bool FMurimResidentOppositeDoors::RunTest(const FString&)
{
	using namespace MurimResidentTravel;
	FCityWalk City;
	if (!TestTrue(TEXT("T-ENG-76 load two walkers"), City.Start()))
	{
		return false;
	}
	AMurimResidentActor* One = City.Person;
	AMurimResidentActor* Two = City.Cast->FindResident(2);
	if (!TestNotNull(TEXT("Companion"), Two))
	{
		return false;
	}
	int32 Tested = 0;
	for (const bool bSnow : {false, true})
	{
		if (bSnow)
		{
			auto* Weather = City.World->GetSubsystem<UMurimTimeWeatherSubsystem>();
			Weather->ForceClockState(1, EMurimSeason::Winter, 3, 21600);
			Weather->ForceWeather(EMurimWeatherState::Snow, true);
			if (!TestTrue(TEXT("Start in winter snow"), Weather->GetDisplayWeather() == EMurimWeatherState::Snow))
			{
				return false;
			}
			Swap(One, Two);
		}
		const float Step = bSnow ? .25f : .05f;
		for (const auto& Link : City.Routes->GetLinks())
		{
			if (Link.DoorId.IsEmpty())
			{
				continue;
			}
			const FString& Name = Link.DoorId;
			++Tested;
			AMurimDoorActor* Door = City.Doors->FindDoorById(Name);
			const FString In = Name + TEXT("/in"), Out = Name + TEXT("/out");
			const FVector A = City.Target(In), B = City.Target(Out);
			One->SetActorLocationAndRotation(A, (B - A).Rotation());
			Two->SetActorLocationAndRotation(B, (A - B).Rotation());
			if (!TestNotNull(TEXT("Real door"), Door) ||
			    !TestTrue(TEXT("Opposing requests"),
			              City.Travel->WalkToPlace(One, Out) && City.Travel->WalkToPlace(Two, In)))
			{
				return false;
			}
			if (!FDoorExchange{City, One, Two, Door, A, B}.Check(*this, Step))
			{
				return false;
			}
		}
	}
	AddInfo(FString::Printf(TEXT("T-ENG-76 completed %d doorway exchanges"), Tested));
	TestEqual(TEXT("All doors at both step rates"), Tested, 604);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentLateArrival, "MurimGame.Runtime.Residents.T_ENG_76_LateArrival",
                                 MurimResidentTravel::Flags)
bool FMurimResidentLateArrival::RunTest(const FString&)
{
	using namespace MurimResidentTravel;
	FCityWalk City;
	if (!TestTrue(TEXT("T-ENG-76 load the city"), City.Start()))
	{
		return false;
	}
	const FString Name = TEXT("D3-28_Door_01");
	const FString In = Name + TEXT("/in"), Out = Name + TEXT("/out");
	const FVector A = City.Target(Out), B = City.Target(In);
	// The last metre inside the room is a real link leading to its only exit.
	const FVector Room = B + FVector(-80, 60, 0);
	AMurimDoorActor* Door = City.Doors->FindDoorById(Name);
	AMurimResidentActor* One = City.Person;
	AMurimResidentActor* Two = City.Cast->FindResident(2);
	if (!TestNotNull(TEXT("Sole exit"), Door) || !TestNotNull(TEXT("Companion"), Two))
	{
		return false;
	}
	One->SetActorLocationAndRotation(A, (B - A).Rotation());
	Two->SetActorLocationAndRotation(Room, (B - Room).Rotation());
	if (!TestTrue(TEXT("Enter the room"), City.Travel->WalkToPlace(One, In)))
	{
		return false;
	}
	for (int32 I = 0; I < 40 && Door->GetDoorModel().GetOpenAmount01() < .35; ++I)
	{
		City.Step(.05f);
	}
	if (!TestTrue(TEXT("Head outside as the door opens"), City.Travel->WalkToPlace(Two, Out)))
	{
		return false;
	}
	return FDoorExchange{City, One, Two, Door, A, B}.Check(*this, .05f, true);
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentStaggeredDoors, "MurimGame.Runtime.Residents.T_ENG_76_StaggeredDoors",
                                 MurimResidentTravel::Flags)
bool FMurimResidentStaggeredDoors::RunTest(const FString&)
{
	using namespace MurimResidentTravel;
	FCityWalk City;
	if (!TestTrue(TEXT("T-ENG-76 load two walkers"), City.Start()))
	{
		return false;
	}
	AMurimResidentActor* Other = City.Cast->FindResident(2);
	if (!TestNotNull(TEXT("Companion"), Other))
	{
		return false;
	}
	int32 Tested = 0;
	for (const auto& Link : City.Routes->GetLinks())
	{
		if (Link.DoorId.IsEmpty())
		{
			continue;
		}
		const FString& Name = Link.DoorId;
		AMurimDoorActor* Door = City.Doors->FindDoorById(Name);
		FDoorExchange Exchange{
		    City, City.Person, Other, Door, City.Target(Name + TEXT("/in")), City.Target(Name + TEXT("/out"))};
		if (!TestNotNull(TEXT("Real door"), Door) || !Exchange.Stagger(*this))
		{
			return false;
		}
		++Tested;
	}
	AddInfo(FString::Printf(TEXT("T-ENG-76 completed %d staggered doorway exchanges"), Tested));
	return TestEqual(TEXT("A late arrival at every door"), Tested, 302);
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentOpenApproaches, "MurimGame.Runtime.Residents.T_ENG_76_OpenApproaches",
                                 MurimResidentTravel::Flags)
bool FMurimResidentOpenApproaches::RunTest(const FString&)
{
	using namespace MurimResidentTravel;
	FCityWalk City;
	if (!TestTrue(TEXT("T-ENG-76 load the furnished city"), City.Start()))
	{
		return false;
	}
	int32 Count = 0, ClosedFirst = 0;
	const auto& Points = City.Routes->GetPoints();
	const auto& Links = City.Routes->GetLinks();
	for (int32 LinkIndex = 0; LinkIndex < Links.Num(); ++LinkIndex)
	{
		const auto& Link = Links[LinkIndex];
		if (Link.DoorId.IsEmpty())
		{
			continue;
		}
		AMurimDoorActor* Door = City.Doors->FindDoorById(Link.DoorId);
		if (!TestNotNull(TEXT("Real door"), Door))
		{
			return false;
		}
		for (const int32 Near : {Link.A, Link.B})
		{
			for (const int32 Id : City.Routes->LinksAt(Near))
			{
				const auto& Approach = Links[Id];
				if (!Approach.DoorId.IsEmpty())
				{
					continue;
				}
				City.Person->SetActorLocation(Points[Approach.Other(Near)]);
				Door->ToggleDoor();
				for (int32 I = 0; I < 40 && !Door->GetDoorModel().IsFullyOpen(); ++I)
				{
					City.Step(.05f);
				}
				if (!Door->GetDoorModel().IsFullyOpen() || !City.Travel->WalkTo(City.Person, Points[Near]) ||
				    !City.Arrive(*this, Points[Near], Id, .25f))
				{
					AddError(FString::Printf(TEXT("Open leaf blocked approach %d to %s"), Id, *Link.DoorId));
					return false;
				}
				ClosedFirst += Door->GetDoorModel().IsFullyClosed();
				const FVector Far = Points[Link.Other(Near)];
				if (!City.Travel->WalkTo(City.Person, Far) || !City.Arrive(*this, Far, LinkIndex, .25f) ||
				    !Door->AreLeavesBlockingPawns())
				{
					AddError(FString::Printf(TEXT("Could not continue through %s after %d"), *Link.DoorId, Id));
					return false;
				}
				++Count;
			}
		}
	}
	AddInfo(FString::Printf(TEXT("T-ENG-76 %d open-door approaches, %d required closing the leaf first"), Count,
	                        ClosedFirst));
	return TestTrue(TEXT("Exercised obstructed and clear approaches"),
	                ClosedFirst > 0 && Count > ClosedFirst && Count >= 604);
}

#endif
