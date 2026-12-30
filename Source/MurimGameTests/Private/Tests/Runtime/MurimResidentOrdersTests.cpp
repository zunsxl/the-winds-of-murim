#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Tests/Runtime/MurimResidentTestFeet.h"
#include "World/MurimDoorActor.h"

/** Movements asked for as the game asks, with whatever each one needs to have in hand and what it has to refuse. */
namespace MurimResidentFeet
{
using EMove = EMurimResidentMove;

struct FOrders
{
	FStage Stage;
	AMurimResidentActor* Person = nullptr;
	TUniquePtr<FFeetWatch> Watch;

	void Take(AMurimResidentActor* Who)
	{
		Person = Who;
		Stage.Stand(*Person);
		Watch = MakeUnique<FFeetWatch>(*Person);
	}
	void Run(double Seconds)
	{
		Stage.Run(*Person, *Watch, Seconds, 1.0 / 30.0);
	}
	/** Until the move plays and everything before it is over. Adds up what the body is moved by while its feet belong
	 * to a clip. */
	bool Until(EMove Goal, double MostSec = 25.0)
	{
		for (double Now = 0.0; Now < MostSec; Now += 1.0 / 30.0)
		{
			const FVector Was = Person->GetActorLocation();
			const bool bHeld = Person->GetMoves().HoldsStill();
			Run(1.0 / 30.0);
			Dragged +=
			    bHeld && Person->GetMoves().HoldsStill() ? FVector::Dist2D(Was, Person->GetActorLocation()) : 0.0;
			if (Person->GetMoves().GetMove() == Goal && !Person->GetMoves().IsBusy())
			{
				Run(0.6);
				return true;
			}
		}
		return false;
	}
	/** In sight, on its joint and no further from the hand than its own size. */
	bool Holds(EMurimResidentThing Thing, const TCHAR* Hand) const
	{
		const UStaticMeshComponent* Piece = Person->GetThing(Thing);
		return Piece && Piece->IsVisible() && Piece->GetAttachParent() == Person->GetMesh() &&
		       FMath::Sqrt(Piece->Bounds.GetBox().ComputeSquaredDistanceToPoint(
		           Person->GetMesh()->GetBoneLocation(Hand))) < 15.0;
	}
	double Dragged = 0.0;
};
} // namespace MurimResidentFeet

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentInHandTest, "MurimGame.Runtime.Residents.T_ENG_86_InHand",
                                 MurimResidentFeet::Flags)
bool FMurimResidentInHandTest::RunTest(const FString&)
{
	using namespace MurimResidentFeet;
	FOrders Game;
	if (!Game.Stage.Start(*this))
	{
		return false;
	}
	UMurimResidentMoveSubsystem& Bodies = *Game.Stage.Bodies;
	for (AMurimResidentActor* Person : Game.Stage.Cast->GetResidents())
	{
		const FString Who = TEXT("T-ENG-86 ") + FMurimResidentsConfig::NameOf(Person->GetResident().Id);
		Game.Take(Person);
		const FTransform Stool(FRotator::ZeroRotator, Game.Stage.Middle - FVector(75.0, 0.0, 0.0));
		TestTrue(Who + TEXT(" sits down to a meal"),
		         Bodies.SitAt(Person, Stool) && Game.Until(EMove::Sit) && Bodies.Eat(Person) && Game.Until(EMove::Eat));
		TestTrue(Who + TEXT(" with bowl and chopsticks"),
		         Game.Holds(EMurimResidentThing::Bowl, TEXT("hand_l")) &&
		             Game.Holds(EMurimResidentThing::Chopsticks, TEXT("hand_r")));

		Game.Take(Person);
		TestTrue(Who + TEXT(" sweeps with a broom"), Bodies.Sweep(Person) && Game.Until(EMove::Sweep) &&
		                                                 Game.Holds(EMurimResidentThing::Broom, TEXT("hand_r")));

		Game.Take(Person);
		TestTrue(Who + TEXT(" picks up the bundle"), Bodies.PickUp(Person) && Game.Until(EMove::PickUp) &&
		                                                 Game.Holds(EMurimResidentThing::Bundle, TEXT("hand_l")) &&
		                                                 Game.Holds(EMurimResidentThing::Bundle, TEXT("hand_r")));
		TestFalse(Who + TEXT(" does not stumble with it"), Bodies.Stumble(Person, EMurimResidentSide::Left));
		TestTrue(Who + TEXT(" still holds it"),
		         Person->GetMoves().IsHolding() && Game.Holds(EMurimResidentThing::Bundle, TEXT("hand_l")));
		TestTrue(Who + TEXT(" sets it down"), Bodies.PutDown(Person) && Game.Until(EMove::Idle) &&
		                                          Person->GetThing(EMurimResidentThing::Bundle)->IsVisible() &&
		                                          !Person->GetThing(EMurimResidentThing::Bundle)->GetAttachParent());
		TestTrue(FString::Printf(TEXT("%s is never dragged, %.2f cm"), *Who, Game.Dragged), Game.Dragged < 0.01);
	}
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentUnseenTest, "MurimGame.Runtime.Residents.T_ENG_86_Unseen",
                                 MurimResidentFeet::Flags)
bool FMurimResidentUnseenTest::RunTest(const FString&)
{
	using namespace MurimResidentFeet;
	FOrders Game;
	if (!Game.Stage.Start(*this))
	{
		return false;
	}
	for (const int32 Id : {1, 10, 24})
	{
		// Once posed in every frame, once with nobody looking, when the engine makes no poses at all.
		TArray<FVector> Places[2];
		for (const bool bSeen : {true, false})
		{
			Game.Take(Game.Stage.Cast->FindResident(Id));
			TestTrue(TEXT("T-ENG-86 sets things down"), Game.Stage.Bodies->TakeOff(Game.Person));
			for (double Now = 0.0; Now < 9.0; Now += 1.0 / 30.0)
			{
				Game.Stage.Bodies->Step(1.0 / 30.0);
				if (bSeen)
				{
					FStage::Pose(*Game.Person, *Game.Watch, 1.0 / 30.0);
				}
			}
			for (const EMurimResidentThing Thing : Game.Person->GetMoveFacts().Find(EMove::TakeOff)->Carry)
			{
				if (const UStaticMeshComponent* Piece = Game.Person->GetThing(Thing))
				{
					Places[bSeen].Add(Piece->GetComponentLocation());
				}
			}
		}
		for (int32 Index = 0; Index < Places[1].Num(); ++Index)
		{
			const double Cm = Places[0].IsValidIndex(Index) ? FVector::Dist(Places[0][Index], Places[1][Index]) : 1.0e9;
			TestTrue(FString::Printf(TEXT("T-ENG-86 %d leaves it %.2f cm from where it is seen to stand"), Id, Cm),
			         Cm < 1.0);
		}
		TestTrue(TEXT("T-ENG-86 there was something to compare"), !Places[1].IsEmpty());
	}
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentRefusalTest, "MurimGame.Runtime.Residents.T_ENG_86_Refusals",
                                 MurimResidentFeet::Flags)
bool FMurimResidentRefusalTest::RunTest(const FString&)
{
	using namespace MurimResidentFeet;
	FOrders Game;
	if (!Game.Stage.Start(*this))
	{
		return false;
	}
	UMurimResidentMoveSubsystem& Bodies = *Game.Stage.Bodies;
	const FTransform Stool(FRotator::ZeroRotator, Game.Stage.Middle - FVector(120.0, 0.0, 0.0));
	AMurimResidentActor* Grower = Game.Stage.Cast->FindResident(18); // A householder, who backs off to answer
	Game.Take(Grower);
	{
		AActor* Crate = Game.Stage.Put(Game.Stage.Middle + FVector(-75.0, 0.0, 60.0), FVector(20.0, 60.0, 120.0));
		TestFalse(TEXT("T-ENG-86 no seat behind a crate"), Bodies.SitAt(Grower, Stool));
		Crate->Destroy();
		TestTrue(TEXT("T-ENG-86 a free seat"), Bodies.SitAt(Grower, Stool));
		Game.Run(0.3);
		// Somebody puts it down in the way when the walk has begun.
		Crate = Game.Stage.Put(Game.Stage.Middle + FVector(-60.0, 0.0, 60.0), FVector(10.0, 60.0, 120.0));
		Game.Run(3.0);
		TestTrue(TEXT("T-ENG-86 stops before it and gives up"),
		         Game.Person->GetMoves().GetMove() == EMove::Idle && !Bodies.IsOnTheMove(Grower) &&
		             Grower->GetActorLocation().X > Game.Stage.Middle.X - 40.0);
		Crate->Destroy();
	}
	Game.Take(Grower);
	const FTransform OverTheEdge(FRotator::ZeroRotator, Game.Stage.Middle + FVector(1500.0, 0.0, 0.0));
	Grower->SetActorLocation(Game.Stage.Middle + FVector(1440.0, 0.0, 0.0));
	TestFalse(TEXT("T-ENG-86 no seat without a floor for the feet"), Bodies.SitAt(Grower, OverTheEdge));

	Game.Take(Grower);
	TestTrue(TEXT("T-ENG-86 sits"), Bodies.SitAt(Grower, Stool) && Game.Until(EMove::Sit));
	const FVector Seat = Grower->GetActorLocation();
	TestFalse(TEXT("T-ENG-86 no salute, no work and no turn from a seat"),
	          Bodies.Salute(Grower) || Bodies.Work(Grower) || Bodies.Sweep(Grower) || Bodies.PickUp(Grower) ||
	              Bodies.FaceYaw(Grower, 90.0) || Bodies.StepAside(Grower, EMurimResidentSide::Left) ||
	              Bodies.SitAt(Grower, Stool));
	Game.Run(1.0);
	TestTrue(TEXT("T-ENG-86 and stays on it"), Grower->GetActorLocation().Equals(Seat, 0.01) &&
	                                               Grower->GetMoves().GetPosture() == EMurimResidentPosture::Seated);

	// The bundle belongs to one gait only, and a stoop to another.
	AMurimResidentActor* Fighter = Game.Stage.Cast->FindResident(15);
	Game.Take(Fighter);
	TestTrue(TEXT("T-ENG-86 a fighter with free hands makes room"),
	         Bodies.StepAside(Fighter, EMurimResidentSide::Left));
	Game.Take(Fighter);
	Bodies.SetGait(Fighter, EMove::Frail);
	TestFalse(TEXT("T-ENG-86 the frail hold their line"), Bodies.StepAside(Fighter, EMurimResidentSide::Left));
	Game.Take(Fighter);
	TestTrue(TEXT("T-ENG-86 bundle"), Bodies.PickUp(Fighter) && Game.Until(EMove::PickUp));
	TestFalse(TEXT("T-ENG-86 so does whoever carries one"), Bodies.StepAside(Fighter, EMurimResidentSide::Left));
	TestTrue(TEXT("T-ENG-86 and walks at the pace for it"), Fighter->GetPaceCmPerSec(false) <= 100.0);

	// Thrown towards a wall, over a quay and down a flight: only as far as there is clear ground (EC-13).
	const auto Thrown = [&]()
	{
		double Most = 0.0;
		TestTrue(TEXT("T-ENG-86 stumbles"), Bodies.Stumble(Fighter, EMurimResidentSide::Front));
		for (int32 Frame = 0; Frame < 90; ++Frame)
		{
			Game.Run(1.0 / 30.0);
			Most = FMath::Max(Most, Fighter->GetAnim()->GetSway().X);
		}
		TestTrue(TEXT("T-ENG-86 and stands again"), Fighter->GetAnim()->IsStanding());
		return Most;
	};
	Game.Take(Fighter);
	TestTrue(TEXT("T-ENG-86 45 cm over open ground"), Thrown() > 40.0);
	Game.Take(Fighter);
	AActor* Wall = Game.Stage.Put(Game.Stage.Middle + FVector(60.0, 0.0, 100.0), FVector(20.0, 200.0, 200.0));
	double Cm = Thrown();
	TestTrue(FString::Printf(TEXT("T-ENG-86 %.1f cm towards a wall 20 cm off"), Cm), Cm <= 20.5);
	Wall->Destroy();
	Game.Take(Fighter);
	Fighter->SetActorLocation(Game.Stage.Middle + FVector(1480.0, 0.0, 0.0));
	Cm = Thrown();
	TestTrue(FString::Printf(TEXT("T-ENG-86 %.1f cm towards an edge 20 cm off"), Cm), Cm <= 30.0);

	// Nothing of one session goes on in the next.
	Bodies.SetGait(Fighter, EMove::Snow);
	Fighter->SetLeavesThings(true);
	Bodies.ForgetAll();
	TestTrue(TEXT("T-ENG-86 a new session begins with the usual walk and full hands"),
	         Fighter->GetGait() == EMove::Walk && !Fighter->GetMoves().HoldsBundle() &&
	             !Fighter->GetMoves().HasThingsOff());
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentFetchTest, "MurimGame.Runtime.Residents.T_ENG_86_TakesThingsAlong",
                                 MurimResidentFeet::Flags)
bool FMurimResidentFetchTest::RunTest(const FString&)
{
	using namespace MurimResidentFeet;
	FOrders Game;
	if (!Game.Stage.Start(*this))
	{
		return false;
	}
	UMurimResidentMoveSubsystem& Bodies = *Game.Stage.Bodies;
	for (AMurimResidentActor* Person : Game.Stage.Cast->GetResidents())
	{
		const FMurimResidentMoves& Facts = Person->GetMoveFacts();
		const FString Who = TEXT("T-ENG-86 ") + FMurimResidentsConfig::NameOf(Person->GetResident().Id);
		for (const double Top : {47.5, 9.0})
		{
			// The bed lies so that its edge is 75 cm behind them. That is where they set their things down (EC-12).
			Game.Take(Person);
			const FTransform Bed(FRotator::ZeroRotator,
			                     Game.Stage.Middle + FVector(Facts.FeetCm[0] + Facts.BedAheadCm - 75.0, 0.0, 0.0));
			TestTrue(Who + TEXT(" goes to bed"), Bodies.LieAt(Person, Bed, Top) && Game.Until(EMove::Sleep));
			TestTrue(Who + TEXT(" things are off, 75 cm from where the way begins"),
			         Person->GetMoves().HasThingsOff() &&
			             FVector::Dist2D(Person->GetThingsPlaceCm(), Bodies.ClearPlace(*Person)) > 60.0);
			// What the routes do in every frame until they may go.
			bool bReady = false;
			for (double Now = 0.0; Now < 25.0 && !bReady; Now += 1.0 / 30.0)
			{
				const FVector Was = Person->GetActorLocation();
				const bool bHeld = Person->GetMoves().HoldsStill();
				Game.Run(1.0 / 30.0);
				Game.Dragged +=
				    bHeld && Person->GetMoves().HoldsStill() ? FVector::Dist2D(Was, Person->GetActorLocation()) : 0.0;
				bReady = Bodies.GetClear(*Person) && Person->GetReadyToWalk();
			}
			TestTrue(
			    FString::Printf(TEXT("%s gets up from %.0f cm, takes everything along and stands clear"), *Who, Top),
			    bReady && !Person->GetMoves().HasThingsOff() &&
			        FVector::Dist2D(Person->GetActorLocation(), Game.Stage.Middle) < 1.0);
			TestTrue(FString::Printf(TEXT("%s is never dragged, %.2f cm"), *Who, Game.Dragged), Game.Dragged < 0.01);
			Game.Watch->Check(*this, FString::Printf(TEXT("T-ENG-86 in and out of a bed of %.0f cm"), Top), 40.0);
		}
	}
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentLetGoTest, "MurimGame.Runtime.Residents.T_ENG_86_DoorGone",
                                 MurimResidentFeet::Flags)
bool FMurimResidentLetGoTest::RunTest(const FString&)
{
	using namespace MurimResidentFeet;
	FOrders Game;
	if (!Game.Stage.Start(*this))
	{
		return false;
	}
	UMurimResidentMoveSubsystem& Bodies = *Game.Stage.Bodies;
	for (const TCHAR* const End : {TEXT("vanishes"), TEXT("is no longer wanted"), TEXT("gives way to a stumble")})
	{
		Game.Take(Game.Stage.Cast->FindResident(15));
		FMurimDoorInstanceSpec Spec;
		Spec.DoorId = TEXT("T_ENG_86");
		Spec.Variant = EMurimDoorVariant::DoubleHinged;
		Spec.ClearOpeningCm = 160.0;
		Spec.YawDeg = 90.0;
		Spec.LocationCm = Game.Stage.Middle + FVector(98.0, -80.0, 0.0);
		Spec.HingeSign = 1; // Towards the person
		auto* Door = Game.Stage.Street.World->SpawnActor<AMurimDoorActor>();
		Door->InitializeFromSpec(Spec);
		TestTrue(TEXT("T-ENG-86 a hand goes out"), Bodies.UseDoor(Game.Person, Door) > 0.0);
		Game.Run(0.5);
		const UMurimResidentAnimInstance& Anim = *Game.Person->GetAnim();
		TestTrue(TEXT("T-ENG-86 the arm is out and the body leans"),
		         Anim.GetReach().Weight > 0.2 && Anim.GetSway().Size() > 5.0);
		if (FString(End) == TEXT("vanishes"))
		{
			Door->Destroy();
		}
		else if (FString(End) == TEXT("is no longer wanted"))
		{
			Bodies.CancelReach(Game.Person);
		}
		else
		{
			TestTrue(TEXT("T-ENG-86 stumbles"), Bodies.Stumble(Game.Person, EMurimResidentSide::Back));
		}
		Game.Run(4.0);
		TestTrue(FString::Printf(TEXT("T-ENG-86 a door that %s leaves nothing behind, reach %.2f sway %.2f"), End,
		                         Anim.GetReach().Weight, Anim.GetSway().Size()),
		         Anim.GetReach().Weight == 0.0 && Anim.GetSway().IsNearlyZero(0.1) && Anim.IsStanding());
		if (IsValid(Door))
		{
			Door->Destroy();
		}
	}
	return !HasAnyErrors();
}

#endif
