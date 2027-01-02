#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Components/InstancedStaticMeshComponent.h"
#include "Residents/MurimFooting.h"
#include "Tests/Runtime/MurimResidentTestFeet.h"
#include "World/MurimDoorActor.h"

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
	const auto Plays = [&](EMove Own)
	{
		Game.Person->SetWalkingSpeed(40.0);
		Game.Run(0.5);
		const EMove Wanted = Game.Person->CanDo(Own) ? Own : EMove::WalkBare;
		TestEqual(TEXT("T-ENG-86 the clip that plays"),
		          FString(MurimResidentMoves::NameOf(Game.Person->GetAnim()->GetMove())),
		          FString(MurimResidentMoves::NameOf(Wanted)));
		Game.Person->SetWalkingSpeed(0.0);
	};
	Bare(15);
	Game.Person->SetLeavesThings(true);
	Bodies.SetGait(Game.Person, EMove::Frail);
	TestTrue(TEXT("T-ENG-86 frail without tools"), Game.Person->GetPaceCmPerSec(false) <= 60.0);
	Plays(EMove::FrailBare);
	Bodies.SetGait(Game.Person, EMove::Snow);
	TestTrue(TEXT("T-ENG-86 in snow without tools"), Game.Person->GetPaceCmPerSec(true) <= 110.0);
	Plays(EMove::SnowBare);

	// The clips for free hands are no gaits of their own.
	Bodies.SetGait(Game.Person, EMove::FrailBare);
	TestTrue(TEXT("T-ENG-86 asked for the clip, they go by the gait"), Game.Person->GetGait() == EMove::Frail);
	Bodies.SetGait(Game.Person, EMove::SnowBare);
	TestTrue(TEXT("T-ENG-86 and snow slows them once"),
	         Game.Person->GetGait() == EMove::Snow &&
	             Game.Person->GetPaceCmPerSec(true) == Game.Person->GetPaceCmPerSec(false));

	// A set of clips without these two walks as usual.
	const FMurimResidentMoves Whole = Game.Person->GetMoveFacts();
	FMurimResidentMoves Older = Whole;
	Older.Clips.RemoveAll([](const FMurimResidentClipSpec& Clip)
	                      { return Clip.Move == EMove::FrailBare || Clip.Move == EMove::SnowBare; });
	AMurimResidentActor* const Fighter = Game.Person;
	Fighter->LearnMoves(Older);
	Bare(15);
	Game.Person->SetLeavesThings(true);
	for (const EMove Gait : {EMove::Frail, EMove::Snow})
	{
		Bodies.SetGait(Game.Person, Gait);
		Game.Person->SetWalkingSpeed(40.0);
		Game.Run(0.5);
		TestTrue(TEXT("T-ENG-86 an older set falls back to the usual walk"),
		         !Game.Person->CanDo(EMove::FrailBare) && Game.Person->GetAnim()->GetMove() == EMove::WalkBare);
		Game.Person->SetWalkingSpeed(0.0);
	}
	Fighter->LearnMoves(Whole);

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

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentBatchSeatTest, "MurimGame.Runtime.Residents.T_ENG_86_SeatsOfOneBatch",
                                 MurimResidentFeet::Flags)
bool FMurimResidentBatchSeatTest::RunTest(const FString&)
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
	const FTransform Seat(FRotator::ZeroRotator, Place);
	const auto Batch = [&](const FVector& Second)
	{
		AActor* Holder = Game.Stage.Street.World->SpawnActor<AActor>();
		auto* Stools = NewObject<UInstancedStaticMeshComponent>(Holder);
		Stools->SetStaticMesh(Game.Stage.Block);
		Stools->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		Stools->SetCollisionObjectType(ECC_WorldStatic);
		Stools->SetCollisionResponseToAllChannels(ECR_Block);
		Holder->SetRootComponent(Stools);
		Stools->RegisterComponent();
		for (const FVector& At : {Place, Place + Second})
		{
			Stools->AddInstance(FTransform(FQuat::Identity, At + FVector(0.0, 0.0, 23.5), FVector(0.34, 0.34, 0.47)),
			                    true);
		}
		return Holder;
	};
	// As in D3-05_R4: the feet would come to stand on the second stool.
	Game.Take(Grower);
	AActor* Close = Batch(FVector(40.1, 0.0, 0.0));
	TestFalse(TEXT("T-ENG-86 no seat with the feet in the next stool"), Bodies.SitAt(Grower, Seat));
	Close->Destroy();
	AActor* Apart = Batch(FVector(0.0, 70.0, 0.0));
	TestTrue(TEXT("T-ENG-86 a stool whose neighbour is out of the way"),
	         Bodies.SitAt(Grower, Seat) && Game.Until(EMove::Sit) && Bodies.GetUp(Grower));
	Game.Run(12.0);
	TestTrue(TEXT("T-ENG-86 and back from it"), Grower->GetActorLocation().Equals(Game.Stage.Middle, 0.1));
	Apart->Destroy();

	// A mat lower than the slack that the check allows for a cover.
	Game.Take(Grower);
	const FMurimResidentMoves& Facts = Grower->GetMoveFacts();
	const FVector Low = Game.Stage.Middle + FVector(Facts.FeetCm[0] + Facts.BedAheadCm - 75.0, 0.0, 0.0);
	AActor* Mat = Game.Stage.Put(Low + FVector(0.0, 0.0, 2.5), FVector(95.0, 200.0, 5.0));
	TestTrue(TEXT("T-ENG-86 lies down on a mat of 5 cm"),
	         Bodies.LieAt(Grower, FTransform(FRotator::ZeroRotator, Low), 5.0) && Game.Until(EMove::Sleep));
	Mat->Destroy();
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentOddDoorTest, "MurimGame.Runtime.Residents.T_ENG_86_OddDoors",
                                 MurimResidentFeet::Flags)
bool FMurimResidentOddDoorTest::RunTest(const FString&)
{
	using namespace MurimResidentFeet;
	FOrders Game;
	if (!Game.Stage.Start(*this))
	{
		return false;
	}
	UMurimResidentMoveSubsystem& Bodies = *Game.Stage.Bodies;
	const auto Hang = [&](double Aside)
	{
		FMurimDoorInstanceSpec Spec;
		Spec.DoorId = FString::Printf(TEXT("T_ENG_86_%.0f"), Aside);
		Spec.Variant = EMurimDoorVariant::DoubleHinged;
		Spec.ClearOpeningCm = 160.0;
		Spec.YawDeg = 90.0;
		Spec.LocationCm = Game.Stage.Middle + FVector(98.0, Aside - 80.0, 0.0);
		Spec.HingeSign = 1; // Towards the person
		auto* Door = Game.Stage.Street.World->SpawnActor<AMurimDoorActor>();
		Door->InitializeFromSpec(Spec);
		return Door;
	};
	// Alone on the floor with a door 10 m to the side. No other leaf stops the step to it.
	AMurimDoorActor* Other = Hang(1000.0);
	Game.Take(Game.Stage.Cast->FindResident(15));
	TestEqual(TEXT("T-ENG-86 no hand reaches 10 m to the side"), Bodies.UseDoor(Game.Person, Other), 0.0);
	TestTrue(TEXT("T-ENG-86 takes a bundle"), Bodies.PickUp(Game.Person) && Game.Until(EMove::PickUp));
	TestEqual(TEXT("T-ENG-86 nor with a bundle"), Bodies.UseDoor(Game.Person, Other), 0.0);
	AMurimDoorActor* Door = Hang(0.0);
	TestTrue(TEXT("T-ENG-86 one straight ahead is opened with it"), Bodies.UseDoor(Game.Person, Door) > 0.0);
	Bodies.CancelReach(Game.Person);
	Game.Run(1.0);
	Game.Take(Game.Stage.Cast->FindResident(15));
	TestTrue(TEXT("T-ENG-86 goes to pull"),
	         Door->OpensTowards(Game.Stage.Middle) && Bodies.UseDoor(Game.Person, Door) > 0.0);
	Game.Run(0.3);
	Bodies.CancelReach(Game.Person);
	Game.Run(1.0);
	for (AMurimDoorActor* Each : {Door, Other})
	{
		Each->BeginPassage(Game.Person);
		Each->StepDoor(0.1f, false);
	}
	TestTrue(TEXT("T-ENG-86 a pull that was called off does not slow the next opening"),
	         Other->GetDoorModel().GetOpenAmount01() > 0.0 &&
	             FMath::IsNearlyEqual(Door->GetDoorModel().GetOpenAmount01(), Other->GetDoorModel().GetOpenAmount01(),
	                                  1.0e-6));
	Door->ResetDoorToClosed();

	Other->ResetDoorToClosed();

	// Neither a door 10 m to the side nor one behind a crate gets a hand, and the body stays where it is.
	Game.Take(Game.Person);
	TestEqual(TEXT("T-ENG-86 no hand for a door 10 m to the side"), Bodies.UseDoor(Game.Person, Other), 0.0);
	AActor* Crate = Game.Stage.Put(Game.Stage.Middle + FVector(50.0, 0.0, 60.0), FVector(20.0, 60.0, 120.0));
	TestEqual(TEXT("T-ENG-86 no hand past a crate"), Bodies.UseDoor(Game.Person, Door), 0.0);
	Game.Run(1.0);
	TestTrue(TEXT("T-ENG-86 and no step into it"),
	         Game.Person->GetAnim()->GetSway().IsNearlyZero(0.01) && Game.Person->GetMoves().GetMove() == EMove::Idle);
	Crate->Destroy();
	// Too thin and too near the leaf to stop a body, but the palm would go through it.
	AActor* Board = Game.Stage.Put(Game.Stage.Middle + FVector(86.0, 0.0, 80.0), FVector(4.0, 100.0, 160.0));
	Game.Take(Game.Person);
	TestEqual(TEXT("T-ENG-86 no hand through a board before the leaf"), Bodies.UseDoor(Game.Person, Door), 0.0);
	Board->Destroy();
	TestTrue(TEXT("T-ENG-86 without it there is one"), Bodies.UseDoor(Game.Person, Door) > 0.0);

	// Somebody with a thing in the other hand waits behind a crate. Once that is gone, they turn as if it had never stood.
	AMurimResidentActor* const Before = Game.Person;
	Game.Take(Game.Stage.Cast->FindResident(12));
	Game.Person->PrepareThings();
	Game.Run(0.3);
	const double Free = Bodies.DoorTurnDeg(*Game.Person, *Door);
	Bodies.CancelReach(Game.Person);
	AActor* InTheWay = Game.Stage.Put(Game.Stage.Middle + FVector(50.0, 0.0, 60.0), FVector(20.0, 60.0, 120.0));
	TestEqual(TEXT("T-ENG-86 no turn while no hand gets there"), Bodies.DoorTurnDeg(*Game.Person, *Door), 0.0);
	InTheWay->Destroy();
	const double Again = Bodies.DoorTurnDeg(*Game.Person, *Door);
	TestTrue(FString::Printf(TEXT("T-ENG-86 turns by %.0f degrees, and by %.0f once a crate is gone"), Free, Again),
	         FMath::Abs(Free) > 0.0 && Again == Free);
	Game.Take(Before);

	// A long frame of somebody in view. The hand is not there yet, whatever the clock says.
	Game.Take(Game.Person);
	const double Sec = Bodies.UseDoor(Game.Person, Door);
	Game.Run(0.4 * Sec);
	for (int32 Hitch = 0; Hitch < 2; ++Hitch)
	{
		Bodies.Step(0.25);
	}
	TestTrue(FString::Printf(TEXT("T-ENG-82 a hitch at %.2f sec opens no door without a touch"), Sec),
	         Sec > 0.0 && 0.4 * Sec + 0.5 >= Sec && Bodies.IsHandShort(*Game.Person));
	for (int32 Unseen = 0; Unseen < 10; ++Unseen)
	{
		Bodies.Step(1.0 / 30.0);
	}
	TestFalse(TEXT("T-ENG-82 out of sight the time alone counts"), Bodies.IsHandShort(*Game.Person));

	// From a seat nobody reaches for a door, and nobody gets up for having been asked.
	Game.Take(Game.Person);
	const FTransform Stool(FRotator::ZeroRotator, Game.Stage.Middle - FVector(120.0, 0.0, 0.0));
	TestTrue(TEXT("T-ENG-86 sits near a door"), Bodies.SitAt(Game.Person, Stool) && Game.Until(EMove::Sit));
	TestEqual(TEXT("T-ENG-86 no hand from a seat"), Bodies.UseDoor(Game.Person, Door), 0.0);
	Game.Run(1.0);
	TestTrue(TEXT("T-ENG-86 and stays on it"), Game.Person->GetMoves().GetMove() == EMove::Sit);

	// Straight above their things on the next storey they are out of reach.
	Game.Take(Game.Stage.Cast->FindResident(1));
	TestTrue(TEXT("T-ENG-86 sets the load down"), Bodies.TakeOff(Game.Person) && Game.Until(EMove::Idle));
	Game.Person->SetActorLocation(Game.Stage.Middle + FVector(0.0, 0.0, 300.0));
	TestFalse(TEXT("T-ENG-86 nothing comes up through a floor"),
	          Game.Person->AreThingsNear() || Bodies.PutOn(Game.Person));

	// A clip whose thing cannot be loaded is not played, and neither is its way back.
	AMurimResidentActor* Poor = Game.Stage.Cast->FindResident(4);
	Game.Take(Poor);
	const FMurimResidentMoves Whole = Poor->GetMoveFacts();
	FMurimResidentMoves Lacking = Whole;
	for (FMurimResidentClipSpec& Clip : Lacking.Clips)
	{
		for (EMurimResidentThing& Thing : Clip.Carry)
		{
			// She has no load of her own, so there is no such mesh.
			Thing = Thing == EMurimResidentThing::Bundle ? EMurimResidentThing::Load : Thing;
		}
	}
	AddExpectedMessage(TEXT("goes without these moves"), ELogVerbosity::Warning,
	                   EAutomationExpectedErrorFlags::Contains, 0);
	AddExpectedMessage(TEXT("has no mesh for"), ELogVerbosity::Warning, EAutomationExpectedErrorFlags::Contains, 0);
	Poor->LearnMoves(Lacking);
	TestFalse(TEXT("T-ENG-86 picks nothing up that is not there"), Bodies.PickUp(Poor));
	Game.Run(1.0);
	TestTrue(TEXT("T-ENG-86 and stands"), Poor->GetMoves().GetMove() == EMove::Idle);

	// The same, but it only comes to light on the seat. They cannot eat then, and that is all.
	Game.Take(Poor);
	Lacking = Whole;
	for (FMurimResidentClipSpec& Clip : Lacking.Clips)
	{
		for (EMurimResidentThing& Thing : Clip.Carry)
		{
			Thing = Thing == EMurimResidentThing::Bowl ? EMurimResidentThing::Load : Thing;
		}
	}
	Poor->LearnMoves(Lacking);
	TestTrue(TEXT("T-ENG-86 sits down with everything still unread"), Poor->Do(EMove::Sit) && Game.Until(EMove::Sit));
	TestFalse(TEXT("T-ENG-86 no meal without a bowl"), Poor->Do(EMove::Eat));
	Game.Run(1.0);
	TestTrue(TEXT("T-ENG-86 and keeps the seat"), Poor->GetMoves().GetPosture() == EMurimResidentPosture::Seated &&
	                                                  Poor->GetMoves().GetMove() == EMove::Sit &&
	                                                  !Poor->CanDo(EMove::Eat));
	const int32 Serial = Poor->GetMoves().GetSerial();
	const FVector Seat = Poor->GetActorLocation();
	TestFalse(TEXT("T-ENG-86 asked once more"), Poor->Do(EMove::Eat));
	Game.Run(0.5);
	TestTrue(TEXT("T-ENG-86 a refusal leaves posture, clip and seat alone"),
	         Poor->GetMoves().GetSerial() == Serial && Poor->GetActorLocation().Equals(Seat, 0.01) &&
	             Poor->GetAnim()->GetMove() == Poor->GetMoves().GetClip());
	TestTrue(TEXT("T-ENG-86 and can leave it"), Poor->Do(EMove::Idle) && Game.Until(EMove::Idle) &&
	                                                Poor->GetMoves().GetPosture() == EMurimResidentPosture::Standing);

	// Whoever sits with a staff in the hand needs its mesh for that, whatever the others need for sitting.
	Game.Take(Game.Stage.Cast->FindResident(15));
	Game.Person->LearnMoves(FMurimResidentMoves(Game.Person->GetMoveFacts()));
	TestTrue(TEXT("T-ENG-86 a staff is loaded for the seat"),
	         !Game.Person->GetMoveFacts().Find(EMove::Sit) ||
	             (Game.Person->Do(EMove::Sit) && Game.Person->GetThing(EMurimResidentThing::Right)));
	Game.Take(Poor);
	Poor->LearnMoves(Whole);
	TestTrue(TEXT("T-ENG-86 with the bundle it goes"), Bodies.PickUp(Poor) && Game.Until(EMove::PickUp));
	return !HasAnyErrors();
}

/** The looks make people up to 3 % taller or shorter. Seats, leaves and the ground stay as they are. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentHeightsTest, "MurimGame.Runtime.Residents.T_ENG_86_OtherHeights",
                                 MurimResidentFeet::Flags)
bool FMurimResidentHeightsTest::RunTest(const FString&)
{
	using namespace MurimResidentFeet;
	FOrders Game;
	if (!Game.Stage.Start(*this))
	{
		return false;
	}
	UMurimResidentMoveSubsystem& Bodies = *Game.Stage.Bodies;
	const auto Take = [&](int32 Id, double Scale)
	{
		Game.Take(Game.Stage.Cast->FindResident(Id));
		Game.Person->GetMesh()->SetRelativeScale3D(FVector(Scale));
		Game.Run(0.3);
		Game.Watch = MakeUnique<FFeetWatch>(*Game.Person);
	};
	for (const int32 Id : {1, 5, 13, 23})
	{
		FVector Sits = FVector::ZeroVector;
		for (const double Scale : {1.0, 0.97, 1.03})
		{
			const FString Who = FString::Printf(TEXT("T-ENG-86 %d at %.2f"), Id, Scale);
			for (const int32 Hinge : {-1, 1})
			{
				Take(Id, Scale);
				FMurimDoorInstanceSpec Spec;
				Spec.DoorId = TEXT("T_ENG_86_Heights");
				Spec.Variant = EMurimDoorVariant::DoubleHinged;
				Spec.ClearOpeningCm = 160.0;
				Spec.YawDeg = 90.0;
				Spec.LocationCm = Game.Stage.Middle + FVector(98.0, -80.0, 0.0);
				Spec.HingeSign = Hinge;
				auto* Door = Game.Stage.Street.World->SpawnActor<AMurimDoorActor>();
				Door->InitializeFromSpec(Spec);
				// The routes turn whoever holds a tray side on to the leaf before the hand goes out.
				Game.Person->PrepareThings();
				Game.Person->SetActorRotation(FRotator(0.0, Bodies.DoorTurnDeg(*Game.Person, *Door), 0.0));
				Game.Run(0.6);
				const double Sec = Bodies.UseDoor(Game.Person, Door);
				Game.Run(Sec);
				double Late = 0.0;
				for (; Late < 1.0 && Bodies.IsHandShort(*Game.Person); Late += 1.0 / 30.0)
				{
					Game.Run(1.0 / 30.0);
				}
				TestTrue(FString::Printf(TEXT("%s touches the leaf, hinge %d, %.2f sec late"), *Who, Hinge, Late),
				         Sec > 0.0 && Late < 0.5);
				Door->Destroy();
				Game.Run(1.0);
			}

			Take(Id, Scale);
			const FVector Place = Game.Stage.Middle - FVector(120.0, 0.0, 0.0);
			TestTrue(Who + TEXT(" sits"),
			         Bodies.SitAt(Game.Person, FTransform(FRotator::ZeroRotator, Place)) && Game.Until(EMove::Sit));
			// The hips keep their place over the seat but for what the body itself is larger.
			const FVector Hips =
			    Game.Person->GetMesh()->GetBoneLocation(TEXT("pelvis")) - Place - FVector(0.0, 0.0, 47.0);
			Sits = Scale == 1.0 ? Hips : Sits;
			const double Off = FVector::Dist(Hips, Sits * Scale);
			TestTrue(FString::Printf(TEXT("%s has the hips %.2f cm from their place on the seat"), *Who, Off),
			         Off < 1.0);
			TestTrue(Who + TEXT(" gets up"), Bodies.GetUp(Game.Person));
			Game.Run(12.0);

			TestTrue(Who + TEXT(" sets things down"),
			         Bodies.TakeOff(Game.Person) && Game.Until(EMove::Idle) && Game.Person->GetMoves().HasThingsOff());
			const FMurimResidentClipSpec* Clip = Game.Person->GetMoveFacts().Find(EMove::TakeOff);
			if (!TestNotNull(Who + TEXT(" has facts of setting down"), Clip))
			{
				return false;
			}
			for (const EMurimResidentThing Thing : Clip->Carry)
			{
				if (const UStaticMeshComponent* Piece = Game.Person->GetThing(Thing))
				{
					TestTrue(Who + TEXT(" they keep the size that they had on the body"),
					         Piece->GetComponentScale().Equals(FVector(Scale), 0.001));
				}
			}
			TestTrue(Who + TEXT(" takes them up"),
			         Bodies.PutOn(Game.Person) && Game.Until(EMove::Idle) && !Game.Person->GetMoves().HasThingsOff());
			Game.Watch->Check(*this, Who, 12.0);
			Game.Person->GetMesh()->SetRelativeScale3D(FVector::OneVector);
		}
	}
	return !HasAnyErrors();
}

#endif
