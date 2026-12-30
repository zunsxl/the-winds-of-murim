#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Components/SkeletalMeshComponent.h"
#include "Core/MurimGameMode.h"
#include "Hero/MurimHeroCharacter.h"
#include "Misc/AutomationTest.h"
#include "Residents/MurimFooting.h"
#include "Residents/MurimResidentActor.h"
#include "Residents/MurimResidentAnimInstance.h"
#include "Residents/MurimResidentNavigationSubsystem.h"
#include "Residents/MurimResidentSubsystem.h"
#include "Tests/Runtime/MurimResidentTestCity.h"
#include "World/MurimDoorActor.h"
#include "World/MurimDoorRegistrySubsystem.h"

namespace MurimResidentTravel
{
constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                       EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

struct FCityWalk : MurimResidentRuntime::FCity
{
	AMurimGameMode* Mode = nullptr;
	UMurimResidentSubsystem* Cast = nullptr;
	UMurimDoorRegistrySubsystem* Doors = nullptr;
	UMurimResidentNavigationSubsystem* Travel = nullptr;
	const FMurimFootpaths* Routes = nullptr;
	AMurimResidentActor* Person = nullptr;
	double Metres = 0.0;

	bool Start()
	{
		if (!Load())
		{
			return false;
		}
		Mode = World->GetAuthGameMode<AMurimGameMode>();
		Cast = World->GetSubsystem<UMurimResidentSubsystem>();
		Doors = World->GetSubsystem<UMurimDoorRegistrySubsystem>();
		Travel = World->GetSubsystem<UMurimResidentNavigationSubsystem>();
		if (!Mode || !Cast || !Doors || !Travel)
		{
			return false;
		}
		Cast->SummonCast();
		Cast->FinishCast();
		Mode->StartNewSession();
		Cast->Tick(0.2f);
		Person = Cast->FindResident(1);
		Routes = Travel->GetFootpaths();
		return Routes && Person && Cast->CountResidents() == 24 && Doors->GetDoorCount() == 302;
	}

	void Step(float Delta)
	{
		const bool bPaused = Mode->GetSessionState() != EMurimGameSessionState::LiveCity;
		if (const AMurimHeroCharacter* Hero = Mode->GetHero())
		{
			Doors->StepAllDoors(Delta, bPaused, Hero->GetDoorBody());
		}
		else
		{
			Doors->StepAllDoors(Delta, bPaused);
		}
		Travel->Tick(Delta);
	}

	FVector Target(const FString& Name) const
	{
		const int32* Id = Routes->GetPlaces().Find(Name);
		return Id ? Routes->GetPoints()[*Id] : FVector::ZeroVector;
	}

	bool Arrive(FAutomationTestBase& Test, const FVector& Goal, int32 Link = INDEX_NONE, float Delta = 0.25f,
	            double BudgetSec = 0.0)
	{
		const FVector Start = Person->GetActorLocation();
		const double Length = FVector::Dist2D(Start, Goal);
		// A single leg may include turning, door time and the slowest walk in the cast.
		const int32 Limit = FMath::CeilToInt((BudgetSec > 0 ? BudgetSec : 8.0 + Length / 40.0) / Delta);
		double StandingSec = 0.0;
		const auto Fail = [&](const TCHAR* Why)
		{
			Test.AddError(FString::Printf(TEXT("%s on link %d, %s to %s, at %s, state %d"), Why, Link,
			                              *Start.ToString(), *Goal.ToString(), *Person->GetActorLocation().ToString(),
			                              int32(Travel->GetState(Person))));
			return false;
		};
		const FString DoorId = Link != INDEX_NONE ? Routes->GetLinks()[Link].DoorId : FString();
		AMurimDoorActor* Door = DoorId.IsEmpty() ? nullptr : Doors->FindDoorById(DoorId);
		if (!DoorId.IsEmpty() && !Door)
		{
			return Fail(TEXT("Unregistered door"));
		}
		for (int32 Frame = 0; Frame < Limit; ++Frame)
		{
			const FVector Was = Person->GetActorLocation();
			Step(Delta);
			const FVector Now = Person->GetActorLocation();
			const double Moved = FVector::Dist2D(Was, Now);
			Metres += Moved * .01;
			StandingSec = Moved < .001 ? StandingSec + Delta : 0.0;
			if (StandingSec > 6.0)
			{
				return Fail(TEXT("No progress"));
			}
			if (Moved > 140.0 * Delta + 0.01 || FMath::Abs(Now.Z - Was.Z) > 2 * FMurimFooting::StepCm + 0.5)
			{
				return Fail(TEXT("Skipped a step"));
			}
			if (Door && Moved > 0.01 && Door->GetDoorModel().GetOpenAmount01() < 0.999)
			{
				return Fail(TEXT("Moved before the leaves cleared"));
			}
			if (Link != INDEX_NONE &&
			    FMath::PointDistToSegmentSquared(FVector(Now.X, Now.Y, 0), FVector(Start.X, Start.Y, 0),
			                                     FVector(Goal.X, Goal.Y, 0)) > 0.25)
			{
				return Fail(TEXT("Took a different link"));
			}
			if (Travel->GetState(Person) == EMurimWalkState::Arrived)
			{
				for (int32 I = 0; Door && !Door->GetDoorModel().IsFullyClosed() && I < 20; ++I)
				{
					Step(0.2f);
				}
				if (Door && !Door->GetDoorModel().IsFullyClosed())
				{
					return Fail(TEXT("Door stayed open"));
				}
				return (FVector::Dist2D(Now, Goal) <= 0.1 && FMath::Abs(Now.Z - Goal.Z) <= 3.0) ||
				       Fail(TEXT("Wrong destination or storey"));
			}
			if (Travel->GetState(Person) == EMurimWalkState::Blocked)
			{
				return Fail(TEXT("Blocked"));
			}
		}
		return Fail(TEXT("Over deadline"));
	}

	bool Go(FAutomationTestBase& Test, const FString& Name, float Delta = .05f)
	{
		return Test.TestTrue(*FString::Printf(TEXT("Start walk to %s"), *Name), Travel->WalkToPlace(Person, Name)) &&
		       Arrive(Test, Target(Name), INDEX_NONE, Delta, 1800.0);
	}
};

/** Walk every edge out and back without resetting, including cycles. Each request goes through the public API. */
struct FSurvey
{
	FCityWalk& City;
	FAutomationTestBase& Test;
	TMultiMap<int32, FString> ByPoint;
	int32 Count = 0;
	int32 Doors = 0;
	int32 Crossings = 0;
	TSet<int32> Visited;

	bool Visit(int32 Point, int32 Index)
	{
		const FVector& End = City.Routes->GetPoints()[Point];
		const auto& Link = City.Routes->GetLinks()[Index];
		if (!Link.DoorId.IsEmpty() && Doors == 0)
		{
			// Leave the first one open just as the hero can.
			if (AMurimDoorActor* Door = City.Doors->FindDoorById(Link.DoorId))
			{
				Door->ToggleDoor(nullptr);
				for (int32 I = 0; I < 10; ++I)
				{
					City.Step(0.2f);
				}
				if (!Test.TestTrue(TEXT("Hero left it open"), Door->GetDoorModel().IsFullyOpen()))
				{
					return false;
				}
			}
		}
		const FString* Name = ByPoint.Find(Point);
		const bool bAsked = Name ? City.Travel->WalkToPlace(City.Person, *Name) : City.Travel->WalkTo(City.Person, End);
		if (!bAsked)
		{
			Test.AddError(FString::Printf(TEXT("Request refused at point %d (%s) on link %d from %s to %s"), Point,
			                              Name ? **Name : TEXT("join"), Index,
			                              *City.Person->GetActorLocation().ToString(), *End.ToString()));
			return false;
		}
		if (!City.Arrive(Test, End, Index))
		{
			return false;
		}
		// An approach may also be the end of a street or a landing. Exercise every name for it.
		if (!Visited.Contains(Point))
		{
			for (auto It = ByPoint.CreateConstKeyIterator(Point); It; ++It)
			{
				if (!City.Travel->WalkToPlace(City.Person, It.Value()) ||
				    City.Travel->GetState(City.Person) != EMurimWalkState::Arrived)
				{
					Test.AddError(FString::Printf(TEXT("Cannot address %s at its own position"), *It.Value()));
					return false;
				}
			}
			Visited.Add(Point);
		}
		Doors += !Link.DoorId.IsEmpty();
		Crossings += Link.bCartCrossing;
		if (++Count % 5000 == 0)
		{
			Test.AddInfo(
			    FString::Printf(TEXT("T-ENG-70 %d runs, %.0f m, %d door passages"), Count, City.Metres, Doors));
		}
		return true;
	}

	bool Walk(int32 First)
	{
		struct FVisit
		{
			int32 Point, Via;
			int32 Next = 0;
		};
		for (const auto& Place : City.Routes->GetPlaces())
		{
			ByPoint.Add(Place.Value, Place.Key);
		}
		TBitArray<> Taken(false, City.Routes->GetLinks().Num());
		TArray<FVisit> Stack;
		Stack.Add({First, INDEX_NONE});
		while (!Stack.IsEmpty())
		{
			FVisit& Here = Stack.Last();
			const auto& Ways = City.Routes->LinksAt(Here.Point);
			if (Here.Next == Ways.Num())
			{
				const int32 Return = Stack.Pop(EAllowShrinking::No).Via;
				if (!Stack.IsEmpty() && !Visit(Stack.Last().Point, Return))
				{
					return false;
				}
				continue;
			}
			const int32 Link = Ways[Here.Next++];
			if (!Taken[Link])
			{
				Taken[Link] = true;
				const int32 To = City.Routes->GetLinks()[Link].Other(Here.Point);
				if (!Visit(To, Link))
				{
					return false;
				}
				Stack.Add({To, Link});
			}
		}
		return true;
	}
};
} // namespace MurimResidentTravel

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentEveryPlace, "MurimGame.Runtime.Residents.T_ENG_70_EveryPlace",
                                 MurimResidentTravel::Flags)
bool FMurimResidentEveryPlace::RunTest(const FString&)
{
	using namespace MurimResidentTravel;
	FCityWalk City;
	if (!TestTrue(TEXT("T-ENG-70 shipped city, people, doors and footpaths"), City.Start()))
	{
		return false;
	}
	const auto& Places = City.Routes->GetPlaces();
	const FMurimFooting Footing(*City.World, City.Person);
	int32 Unusable = 0;
	for (const FVector& Point : City.Routes->GetPoints())
	{
		double Floor = 0.0;
		if (!Footing.FloorAt(Point, Floor) || FMath::Abs(Floor - Point.Z) > 3.0 ||
		    !Footing.CanStand(FVector(Point.X, Point.Y, Floor)))
		{
			if (++Unusable <= 5)
			{
				AddError(FString::Printf(TEXT("Cannot stand at %s, measured z %.2f"), *Point.ToString(), Floor));
			}
		}
	}
	if (!TestEqual(TEXT("All route points are usable in the live city"), Unusable, 0))
	{
		return false;
	}
	const FString Start = TEXT("home/Porter");
	const int32* First = Places.Find(Start);
	if (!TestTrue(TEXT("All required places present"), Places.Num() >= 4284 && First) ||
	    !TestTrue(TEXT("Walk from the porter's actual stance"), City.Travel->WalkToPlace(City.Person, Start)) ||
	    !City.Arrive(*this, City.Routes->GetPoints()[*First]))
	{
		return false;
	}
	FSurvey Survey{City, *this};
	if (!Survey.Walk(*First))
	{
		return false;
	}
	TestEqual(TEXT("Every run both ways"), Survey.Count, City.Routes->GetLinks().Num() * 2);
	TestEqual(TEXT("Every approach, bend and destination visited"), Survey.Visited.Num(),
	          City.Routes->GetPoints().Num());
	TestEqual(TEXT("Every working door both ways"), Survey.Doors, 302 * 2);
	TestEqual(TEXT("Every transverse cart crossing both ways"), Survey.Crossings, 63 * 2);
	AddInfo(FString::Printf(TEXT("T-ENG-70 arrived at all %d destinations, %d links walked twice, %.0f m on foot"),
	                        Places.Num(), Survey.Count / 2, City.Metres));
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentWalkRequests, "MurimGame.Runtime.Residents.T_ENG_71_WalkRequests",
                                 MurimResidentTravel::Flags)
bool FMurimResidentWalkRequests::RunTest(const FString&)
{
	using namespace MurimResidentTravel;
	FCityWalk City;
	if (!TestTrue(TEXT("T-ENG-71 load the city and its cast"), City.Start()))
	{
		return false;
	}
	TArray<FVector> Starts;
	for (int32 Id = 1; Id <= FMurimResidentsConfig::CastSize; ++Id)
	{
		AMurimResidentActor* Person = City.Cast->FindResident(Id);
		if (!TestNotNull(TEXT("Live resident"), Person))
		{
			return false;
		}
		Starts.Add(Person->GetActorLocation());
		const FString Place = TEXT("home/") + Person->GetResident().Key;
		TestTrue(*FString::Printf(TEXT("Walk from %s"), *Place), City.Travel->WalkToPlace(Person, Place));
	}
	// Move the cast concurrently, then return each person to the original feet using a world-space request.
	for (int32 Leg = 0; Leg < 2; ++Leg)
	{
		for (int32 I = 0; I < 160; ++I)
		{
			City.Step(.05f);
		}
		for (int32 Id = 1; Id <= Starts.Num(); ++Id)
		{
			AMurimResidentActor* Person = City.Cast->FindResident(Id);
			const FString Place = TEXT("home/") + Person->GetResident().Key;
			const FVector Goal = Leg == 0 ? City.Target(Place) : Starts[Id - 1];
			TestTrue(
			    *FString::Printf(TEXT("Reached %s, leg %d at %s"), *Place, Leg, *Person->GetActorLocation().ToString()),
			    City.Travel->GetState(Person) == EMurimWalkState::Arrived &&
			        FVector::Dist2D(Goal, Person->GetActorLocation()) < .1 &&
			        FMath::Abs(Goal.Z - Person->GetActorLocation().Z) <= 3.0);
			if (Leg == 0)
			{
				TestTrue(*FString::Printf(TEXT("Go back to %s"), *Place), City.Travel->WalkTo(Person, Starts[Id - 1]));
			}
		}
	}

	const FString FirstRoom = TEXT("D1-01_Tally");
	TestTrue(TEXT("Start for the tally room"), City.Travel->WalkToPlace(City.Person, FirstRoom));
	TestFalse(TEXT("Unknown room"), City.Travel->WalkToPlace(City.Person, TEXT("made up")));
	TestFalse(TEXT("Place IDs match the census exactly"), City.Travel->WalkToPlace(City.Person, TEXT("d1-01_tally")));
	TestFalse(TEXT("Wheel track"), City.Travel->WalkTo(City.Person, {-13600, -4833.3, 200}));
	TestFalse(TEXT("No support"), City.Travel->WalkTo(City.Person, {0, 0, 9500}));
	TestFalse(TEXT("No walker"), City.Travel->WalkToPlace(nullptr, FirstRoom));
	City.Mode->OpenPauseMenu();
	const FVector Paused = City.Person->GetActorLocation();
	for (int32 I = 0; I < 20; ++I)
	{
		City.Step(.1f);
	}
	TestFalse(TEXT("Cannot redirect in a menu"), City.Travel->WalkToPlace(City.Person, TEXT("home/Porter")));
	TestEqual(TEXT("Stays put on pause"), City.Person->GetActorLocation(), Paused);
	City.Mode->ClosePauseMenu();
	if (!City.Arrive(*this, City.Target(FirstRoom), INDEX_NONE, 1.f / 60, 180.0))
	{
		return false;
	}
	// One order at a time, often changing floor as well as district. No resets between trips.
	for (const TCHAR* Name : {TEXT("D3-01_Archive"), TEXT("D5-01_R4"), TEXT("D4-02_Training"), TEXT("D6-02_Fire"),
	                          TEXT("D2-01_Queue"), TEXT("home/Porter")})
	{
		if (!City.Go(*this, Name, .1f))
		{
			return false;
		}
	}
	for (int32 I = 0; I < 10; ++I)
	{
		City.Step(.1f);
	}
	for (AMurimDoorActor* Door : City.Doors->GetRegisteredDoors())
	{
		if (Door && !Door->GetDoorModel().IsFullyClosed())
		{
			AddError(FString::Printf(TEXT("Door remained open after the trip: %s"), *Door->GetName()));
		}
	}
	AddInfo(
	    FString::Printf(TEXT("T-ENG-71 all 24 people out and back, then %.0f m through six districts"), City.Metres));
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentInterruptions, "MurimGame.Runtime.Residents.T_ENG_72_Interruptions",
                                 MurimResidentTravel::Flags)
bool FMurimResidentInterruptions::RunTest(const FString&)
{
	using namespace MurimResidentTravel;
	FCityWalk City;
	if (!TestTrue(TEXT("T-ENG-72 load a live city"), City.Start()) ||
	    !TestTrue(TEXT("Hero has collision"), City.Mode->IsHeroActive()))
	{
		return false;
	}
	const FVector Home = City.Person->GetActorLocation();
	const FString A = TEXT("ST-00a/cross1/a");
	const FString B = TEXT("ST-00a/cross1/b");
	const FVector Near = City.Target(A);
	const FVector Far = City.Target(B);
	if (!City.Go(*this, A))
	{
		return false;
	}
	auto Enter = [&](const FString& Name)
	{
		const FVector Start = City.Person->GetActorLocation();
		if (City.Travel->WalkToPlace(City.Person, Name))
		{
			for (int32 I = 0; I < 60; ++I)
			{
				City.Step(.05f);
				if (FVector::Dist2D(City.Person->GetActorLocation(), Start) > 85.0)
				{
					return true;
				}
			}
		}
		return false;
	};
	if (!TestTrue(TEXT("Begin crossing"), Enter(B)))
	{
		return false;
	}
	City.Travel->Stop(City.Person);
	for (int32 I = 0; I < 120 && City.Travel->GetState(City.Person) != EMurimWalkState::Idle; ++I)
	{
		City.Step(.05f);
	}
	TestTrue(TEXT("Stops only at far verge"), City.Person->GetActorLocation().Equals(Far, .1) &&
	                                              City.Travel->GetState(City.Person) == EMurimWalkState::Idle);
	if (!TestTrue(TEXT("Start back"), Enter(A)) ||
	    !TestTrue(TEXT("Change course mid-crossing"), City.Travel->WalkToPlace(City.Person, B)))
	{
		return false;
	}
	bool bReachedNear = false;
	for (int32 I = 0; I < 200; ++I)
	{
		City.Step(.05f);
		bReachedNear |= City.Person->GetActorLocation().Equals(Near, .1);
		if (City.Travel->GetState(City.Person) == EMurimWalkState::Arrived)
		{
			break;
		}
	}
	TestTrue(TEXT("Turns around only on the verge"), bReachedNear && City.Person->GetActorLocation().Equals(Far, .1));

	AMurimHeroCharacter* Hero = City.Mode->GetHero();
	const FVector Mid = (Near + Far) / 2;
	Hero->PlaceAt(Mid, 0);
	TestTrue(TEXT("Hero occupies the crossing"), FVector::Dist2D(Hero->GetFeetCm(), Mid) < 1.0);
	if (!TestTrue(TEXT("Try the occupied crossing"), City.Travel->WalkToPlace(City.Person, A)))
	{
		return false;
	}
	for (int32 I = 0; I < 30; ++I)
	{
		City.Step(.05f);
	}
	TestTrue(TEXT("Waits off the road"), City.Travel->GetState(City.Person) == EMurimWalkState::Waiting &&
	                                         City.Person->GetActorLocation().Equals(Far, .1));
	const double Before = City.Metres;
	if (!City.Arrive(*this, Near, INDEX_NONE, .05f, 120.0))
	{
		return false;
	}
	TestTrue(TEXT("Walked around the obstruction"), City.Metres - Before > 7.0);
	City.Mode->ReturnHeroToStart();
	if (!City.Go(*this, TEXT("D1-01_Door_01/out")))
	{
		return false;
	}
	AMurimDoorActor* Door = City.Doors->FindDoorById(TEXT("D1-01_Door_01"));
	if (!TestNotNull(TEXT("A real door"), Door) ||
	    !TestTrue(TEXT("Enter the doorway"), Enter(TEXT("D1-01_Door_01/in"))))
	{
		return false;
	}
	TestTrue(TEXT("Door held"), Door->GetDoorModel().IsFullyOpen());
	// A physically clear sill is still part of the passage, even while the panels stand open.
	const FVector Sill = Door->GetActorTransform().TransformPosition(FVector(Door->GetClearOpeningCm() * .5, 0, 0));
	const FMurimFooting Ground(*City.World, City.Person);
	double Height = 0.0;
	TestTrue(TEXT("There is support under the open gate"),
	         Ground.FloorAt(Sill, Height) && Ground.CanStand({Sill.X, Sill.Y, Height}));
	TestFalse(TEXT("Cannot retarget to stand between the leaves"), City.Travel->WalkTo(City.Person, Sill));
	City.Travel->Stop(City.Person);
	for (int32 I = 0; I < 120 && !Door->GetDoorModel().IsFullyClosed(); ++I)
	{
		City.Step(.05f);
	}
	TestTrue(TEXT("Stop cleared the doorway and released the leaves"),
	         City.Travel->GetState(City.Person) == EMurimWalkState::Idle && Door->GetDoorModel().IsFullyClosed() &&
	             City.Person->GetActorLocation().Equals(City.Target(TEXT("D1-01_Door_01/in")), .1));
	if (!TestTrue(TEXT("Walk back through the same gate"), Enter(TEXT("D1-01_Door_01/out"))))
	{
		return false;
	}
	TestTrue(TEXT("Return passage holds the door"), Door->GetDoorModel().IsFullyOpen());
	City.Mode->ReturnToTitle();
	TestTrue(TEXT("Door reset"), Door->GetDoorModel().IsFullyClosed());
	TestTrue(TEXT("No title walks"), !City.Travel->WalkToPlace(City.Person, A));
	City.Mode->StartNewSession();
	City.Step(.1f);
	TestTrue(TEXT("New session restores the authored stance"),
	         City.Person->GetActorLocation().Equals(Home, .1) &&
	             City.Travel->GetState(City.Person) == EMurimWalkState::Idle);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentLiveWalk, "MurimGame.Runtime.Residents.T_ENG_73_LiveWalk",
                                 MurimResidentTravel::Flags)
bool FMurimResidentLiveWalk::RunTest(const FString&)
{
	using namespace MurimResidentTravel;
	FCityWalk City;
	if (!TestTrue(TEXT("T-ENG-73 load the streamed city"), City.Start()))
	{
		return false;
	}
	// NullRHI has no visible meshes. Tick this one as if a camera followed him.
	City.Person->GetMesh()->VisibilityBasedAnimTickOption =
	    EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	AMurimDoorActor* Door = City.Doors->FindDoorById(TEXT("D1-01_UpperDoor_01"));
	const FString Room = TEXT("D1-01_Tally");
	if (!TestNotNull(TEXT("Working gate"), Door) ||
	    !TestTrue(TEXT("Leave the quay"), City.Travel->WalkToPlace(City.Person, Room)))
	{
		return false;
	}
	// Use the world clock. Door, resident and pose advance in their actual tick order.
	auto Frame = [&]()
	{
		++GFrameCounter;
		City.World->Tick(LEVELTICK_All, .05f);
	};
	bool bWalking = false;
	bool bPaused = false;
	bool bThrough = false;
	for (int32 I = 0; I < 1600; ++I)
	{
		const FVector Was = City.Person->GetActorLocation();
		Frame();
		const auto State = City.Travel->GetState(City.Person);
		const double Step = FVector::Dist2D(Was, City.Person->GetActorLocation());
		if (Step > 7.01 || State == EMurimWalkState::Blocked)
		{
			AddError(FString::Printf(TEXT("Interrupted world walk at %s"), *Was.ToString()));
			return false;
		}
		bWalking |= Step > 1.0 && !City.Person->GetAnim()->IsStanding();
		bThrough |= Door->GetDoorModel().IsFullyOpen() && Step > 1.0;
		if (!bPaused && Door->GetDoorModel().IsMoving())
		{
			const double Gap = Door->GetDoorModel().GetOpenAmount01();
			const FVector Still = City.Person->GetActorLocation();
			City.Mode->OpenPauseMenu();
			for (int32 J = 0; J < 12; ++J)
			{
				Frame();
			}
			TestEqual(TEXT("Gate holds during pause"), Door->GetDoorModel().GetOpenAmount01(), Gap);
			TestEqual(TEXT("Person holds during pause"), City.Person->GetActorLocation(), Still);
			City.Mode->ClosePauseMenu();
			bPaused = true;
		}
		if (State == EMurimWalkState::Arrived)
		{
			break;
		}
	}
	for (int32 I = 0; I < 20; ++I)
	{
		Frame();
	}
	TestTrue(TEXT("The live walk played"), bWalking);
	TestTrue(TEXT("Upper door moved and paused"), bPaused);
	TestTrue(TEXT("Upper door let him through"), bThrough);
	TestTrue(TEXT("Gate shut behind him"), Door->GetDoorModel().IsFullyClosed());
	TestTrue(TEXT("Settled upstairs at the tally room"),
	         City.Person->GetActorLocation().Equals(City.Target(Room), .1) &&
	             City.Travel->GetState(City.Person) == EMurimWalkState::Arrived &&
	             City.Person->GetAnim()->IsStanding());
	TestTrue(TEXT("Start back from the tally room"), City.Travel->WalkToPlace(City.Person, TEXT("home/Porter")));
	for (int32 I = 0; I < 40 && City.Person->GetAnim()->IsStanding(); ++I)
	{
		Frame();
	}
	Frame(); // The pose consumes the speed set by the preceding movement tick.
	TestFalse(TEXT("Leave the session in mid-stride"), City.Person->GetAnim()->IsStanding());
	City.Mode->ReturnToTitle();
	TestTrue(TEXT("The title restores the stance without waiting for another frame"),
	         City.Person->GetAnim()->IsStanding());
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentBlockedExits, "MurimGame.Runtime.Residents.T_ENG_74_BlockedExits",
                                 MurimResidentTravel::Flags)
bool FMurimResidentBlockedExits::RunTest(const FString&)
{
	using namespace MurimResidentTravel;
	FCityWalk City;
	if (!TestTrue(TEXT("T-ENG-74 load a live city"), City.Start()) ||
	    !TestTrue(TEXT("Hero present"), City.Mode->IsHeroActive()))
	{
		return false;
	}
	const FString A = TEXT("ST-00a/cross1/a");
	const FString B = TEXT("ST-00a/cross1/b");
	const FVector Near = City.Target(A);
	const FVector Far = City.Target(B);
	AMurimResidentActor* Other = City.Cast->FindResident(2);
	if (!TestNotNull(TEXT("Second body"), Other) || !City.Go(*this, A) ||
	    !TestTrue(TEXT("The way is clear"), City.Travel->WalkToPlace(City.Person, B)))
	{
		return false;
	}
	for (int32 I = 0; I < 100 && FVector::Dist2D(City.Person->GetActorLocation(), Near) < 100; ++I)
	{
		City.Step(.05f);
	}
	if (!TestTrue(TEXT("Already crossing"), FVector::Dist2D(City.Person->GetActorLocation(), Near) >= 100))
	{
		return false;
	}

	// Two bystanders step in after the initial sweep. The porter has no way out until one yields.
	const FVector Original = Other->GetActorLocation();
	Other->SetActorLocation(Near);
	AMurimHeroCharacter* Hero = City.Mode->GetHero();
	Hero->PlaceAt(FMath::Lerp(Near, Far, .8), 0);
	City.Travel->Stop(City.Person);
	for (int32 I = 0; I < 100; ++I)
	{
		City.Step(.05f);
	}
	TestTrue(TEXT("Keeps the safe exit request while both ways are occupied"),
	         City.Travel->GetState(City.Person) == EMurimWalkState::Waiting &&
	             FVector::Dist2D(City.Person->GetActorLocation(), Hero->GetFeetCm()) >= 55 &&
	             FVector::Dist2D(City.Person->GetActorLocation(), Near) >= 60);
	Other->SetActorLocation(Original);
	for (int32 I = 0; I < 160 && City.Travel->GetState(City.Person) != EMurimWalkState::Idle; ++I)
	{
		const FVector Before = City.Person->GetActorLocation();
		City.Step(.05f);
		const FVector Feet = City.Person->GetActorLocation();
		if (FVector::Dist2D(Before, Feet) > 7.01 || FVector::Dist2D(Feet, Near) > FVector::Dist2D(Before, Near) + .01)
		{
			AddError(TEXT("Left the protected route or jumped during retreat"));
			return false;
		}
	}
	TestTrue(TEXT("Walked back to the free verge before stopping"),
	         City.Travel->GetState(City.Person) == EMurimWalkState::Idle &&
	             City.Person->GetActorLocation().Equals(Near, .1));
	City.Mode->ReturnHeroToStart();
	return City.Go(*this, B) && !HasAnyErrors();
}

#endif
