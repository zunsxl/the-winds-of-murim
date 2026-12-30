#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Tests/Runtime/MurimResidentTestFeet.h"

/** Orders that come at the wrong moment, and somebody or something in the way. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentOddSeatTest, "MurimGame.Runtime.Residents.T_ENG_86_OddSeats",
                                 MurimResidentFeet::Flags)
bool FMurimResidentOddSeatTest::RunTest(const FString&)
{
	using namespace MurimResidentFeet;
	FOrders Game;
	if (!Game.Stage.Start(*this))
	{
		return false;
	}
	UMurimResidentMoveSubsystem& Bodies = *Game.Stage.Bodies;
	AMurimResidentActor* Grower = Game.Stage.Cast->FindResident(18);
	const FVector Place = Game.Stage.Middle - FVector(120.0, 0.0, 0.0);
	const FTransform Stool(FRotator::ZeroRotator, Place);
	const auto Off = [&]() { return FMath::Abs(Grower->GetActorRotation().Yaw); };

	Game.Take(Grower);
	TestTrue(TEXT("T-ENG-86 goes to a seat"), Bodies.SitAt(Grower, Stool));
	TestFalse(TEXT("T-ENG-86 and does not turn from it on the way"), Bodies.FaceYaw(Grower, 90.0));
	TestTrue(FString::Printf(TEXT("T-ENG-86 sits the way the seat faces, %.1f deg off"), Off()),
	         Game.Until(EMove::Sit) && Off() < 0.1);

	// Somebody puts a crate where the way to the seat began, and leaves it there.
	AActor* Crate = Game.Stage.Put(Game.Stage.Middle + FVector(0.0, 0.0, 75.0), FVector(60.0, 60.0, 150.0));
	TestTrue(TEXT("T-ENG-86 gets up"), Bodies.GetUp(Grower));
	Game.Run(25.0);
	const FMurimFooting Footing(*Grower->GetWorld(), Grower);
	TestTrue(TEXT("T-ENG-86 takes another way off the seat"),
	         !Bodies.IsOnTheMove(Grower) && Grower->GetMoves().GetPosture() == EMurimResidentPosture::Standing &&
	             Footing.CanStand(Grower->GetActorLocation()) &&
	             FVector::Dist2D(Grower->GetActorLocation(), Game.Stage.Middle) > 50.0);
	Crate->Destroy();

	Game.Take(Grower);
	TestTrue(TEXT("T-ENG-86 sits again"), Bodies.SitAt(Grower, Stool) && Game.Until(EMove::Sit));
	const FVector Seat = Grower->GetActorLocation();
	TArray<AActor*> Walls;
	for (const double Side : {-1.0, 1.0})
	{
		Walls.Add(Game.Stage.Put(Seat + FVector(50.0 * Side, 0.0, 100.0), FVector(10.0, 200.0, 200.0)));
		Walls.Add(Game.Stage.Put(Seat + FVector(0.0, 50.0 * Side, 100.0), FVector(200.0, 10.0, 200.0)));
	}
	TestTrue(TEXT("T-ENG-86 gets up between walls"), Bodies.GetUp(Grower));
	Game.Run(25.0);
	const double Gone = FVector::Dist2D(Grower->GetActorLocation(), Seat);
	TestTrue(FString::Printf(TEXT("T-ENG-86 stands %.1f cm from the seat, waits %d"), Gone, Bodies.IsOnTheMove(Grower)),
	         !Bodies.IsOnTheMove(Grower) && Gone < 15.1 && // As far as the wall lets the body go
	             Grower->GetMoves().GetPosture() == EMurimResidentPosture::Standing && Bodies.GetClear(*Grower));
	for (AActor* Wall : Walls)
	{
		Wall->Destroy();
	}

	// A stool that is really there, and a cabinet that reaches over its edge.
	Game.Take(Grower);
	AActor* Real = Game.Stage.Put(Place + FVector(0.0, 0.0, 23.5), FVector(36.0, 36.0, 47.0));
	AActor* Cabinet = Game.Stage.Put(Place + FVector(20.0, 0.0, 75.0), FVector(20.0, 80.0, 150.0));
	TestFalse(TEXT("T-ENG-86 no seat inside a cabinet"), Bodies.SitAt(Grower, Stool));
	Cabinet->Destroy();
	TestTrue(TEXT("T-ENG-86 the stool alone is no obstacle"),
	         Bodies.SitAt(Grower, Stool) && Game.Until(EMove::Sit) && Bodies.GetUp(Grower));
	Game.Run(12.0);
	TestTrue(TEXT("T-ENG-86 and lets them go again"),
	         !Bodies.IsOnTheMove(Grower) && Grower->GetActorLocation().Equals(Game.Stage.Middle, 0.1));
	Real->Destroy();
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentOddThingsTest, "MurimGame.Runtime.Residents.T_ENG_86_OddThings",
                                 MurimResidentFeet::Flags)
bool FMurimResidentOddThingsTest::RunTest(const FString&)
{
	using namespace MurimResidentFeet;
	FOrders Game;
	if (!Game.Stage.Start(*this))
	{
		return false;
	}
	UMurimResidentMoveSubsystem& Bodies = *Game.Stage.Bodies;
	const auto Bare = [&](int32 Id)
	{
		Game.Take(Game.Stage.Cast->FindResident(Id));
		TestTrue(TEXT("T-ENG-86 sets everything down"),
		         Bodies.TakeOff(Game.Person) && Game.Until(EMove::Idle) && Game.Person->GetMoves().HasThingsOff());
	};
	// Turned round on the spot: they turn back before they take anything up.
	for (const bool bByItself : {false, true})
	{
		Bare(1);
		TestTrue(TEXT("T-ENG-86 turns round"), Bodies.FaceYaw(Game.Person, 180.0));
		Game.Run(3.0);
		TestTrue(TEXT("T-ENG-86 is asked for the things"), bByItself || Bodies.PutOn(Game.Person));
		double Off = -1.0;
		for (double Now = 0.0; Now < 20.0 && Game.Person->GetMoves().HasThingsOff(); Now += 1.0 / 30.0)
		{
			if (bByItself && Bodies.GetClear(*Game.Person))
			{
				Game.Person->GetReadyToWalk();
			}
			Game.Run(1.0 / 30.0);
			if (Game.Person->GetMoves().GetMove() == EMove::PutOn)
			{
				Off = FMath::Max(Off, FMath::Abs(Game.Person->GetActorRotation().Yaw));
			}
		}
		TestTrue(FString::Printf(TEXT("T-ENG-86 takes them up as they stand, %.1f deg off"), Off),
		         Off >= 0.0 && Off < 0.1 && !Game.Person->GetMoves().HasThingsOff());
	}

	// Without load and tools the frail are no faster, and snow is no less deep.
	Bare(15);
	Game.Person->SetLeavesThings(true);
	Bodies.SetGait(Game.Person, EMove::Frail);
	TestTrue(TEXT("T-ENG-86 frail without tools"), Game.Person->GetPaceCmPerSec(false) <= 60.0);
	Bodies.SetGait(Game.Person, EMove::Snow);
	TestTrue(TEXT("T-ENG-86 in snow without tools"), Game.Person->GetPaceCmPerSec(true) <= 110.0);

	// Things may stay behind on a way, but nobody works without them.
	Bare(10);
	Game.Person->SetLeavesThings(true);
	Game.Person->SetActorLocation(Game.Stage.Middle + FVector(100.0, 0.0, 0.0));
	TestFalse(TEXT("T-ENG-86 no work without the tools"), Bodies.Work(Game.Person));
	TestFalse(TEXT("T-ENG-86 no salute either"), Bodies.Salute(Game.Person));
	Game.Person->SetActorLocation(Game.Stage.Middle);
	TestTrue(TEXT("T-ENG-86 beside them they are taken up first"),
	         Bodies.Work(Game.Person) && Game.Until(EMove::Work) && !Game.Person->GetMoves().HasThingsOff());

	// Back in view in the middle of it: the pose is where the rules are.
	Game.Take(Game.Stage.Cast->FindResident(1));
	TestTrue(TEXT("T-ENG-86 begins to set things down"), Bodies.TakeOff(Game.Person));
	for (int32 Frame = 0; Frame < 45; ++Frame)
	{
		Bodies.Step(1.0 / 30.0);
	}
	Game.Run(1.0 / 30.0);
	const FMurimResidentPlayer& Player = Game.Person->GetAnim()->GetPlayer();
	const double Behind = Game.Person->GetMoves().GetSeconds() - Player.GetSeconds();
	TestTrue(FString::Printf(TEXT("T-ENG-86 the pose is %.3f sec behind"), Behind),
	         Player.GetMove() == EMove::TakeOff && FMath::Abs(Behind) < 0.05 && !Player.IsBlending());

	// A step aside and a stumble on top of it stay within the room before a wall.
	Game.Take(Game.Stage.Cast->FindResident(15));
	AActor* Wall = Game.Stage.Put(Game.Stage.Middle + FVector(0.0, 100.0, 100.0), FVector(200.0, 20.0, 200.0));
	TestTrue(TEXT("T-ENG-86 makes room"), Bodies.StepAside(Game.Person, EMurimResidentSide::Right));
	Game.Run(0.4);
	TestTrue(TEXT("T-ENG-86 and is pushed the same way"), Bodies.Stumble(Game.Person, EMurimResidentSide::Right));
	double Most = 0.0;
	for (int32 Frame = 0; Frame < 90; ++Frame)
	{
		Game.Run(1.0 / 30.0);
		Most = FMath::Max(Most, Game.Person->GetActorLocation().Y + Game.Person->GetAnim()->GetSway().Y);
	}
	TestTrue(FString::Printf(TEXT("T-ENG-86 %.1f cm in all, 60 cm before the wall"), Most), Most > 30.0 && Most < 60.5);
	Wall->Destroy();
	return !HasAnyErrors();
}

#endif
