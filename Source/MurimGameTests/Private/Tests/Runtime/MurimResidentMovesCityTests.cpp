#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Components/BoxComponent.h"
#include "StaticMeshResources.h"
#include "Tests/Runtime/MurimResidentTestFeet.h"
#include "Tests/Runtime/MurimResidentTestWalk.h"

namespace MurimResidentFeet
{
/** The furnished city with one person whose pose is made in every frame. */
struct FCityFeet
{
	MurimResidentTravel::FCityWalk City;
	UMurimResidentMoveSubsystem* Bodies = nullptr;

	bool Start(FAutomationTestBase& Test)
	{
		const bool bCity = City.Start();
		Bodies = bCity ? City.World->GetSubsystem<UMurimResidentMoveSubsystem>() : nullptr;
		return Test.TestTrue(TEXT("City, cast and bodies"), bCity && Bodies);
	}

	/** In the order of a real frame: bodies, routes, poses, doors. */
	void Frame(FFeetWatch& Watch, double Dt) const
	{
		Bodies->Step(Dt);
		City.Travel->PassTime(static_cast<float>(Dt));
		FStage::Pose(*City.Person, Watch, Dt);
		City.Doors->StepAllDoors(static_cast<float>(Dt), false);
	}

	bool Go(FAutomationTestBase& Test, FFeetWatch& Watch, const FString& Place, double Dt) const
	{
		if (!Test.TestTrue(TEXT("Walk to ") + Place, City.Travel->WalkToPlace(City.Person, Place)))
		{
			return false;
		}
		for (int32 Count = 0; Count < 8000 && City.Travel->GetState(City.Person) != EMurimWalkState::Arrived; ++Count)
		{
			Frame(Watch, Dt);
			if (City.Travel->GetState(City.Person) == EMurimWalkState::Blocked)
			{
				break;
			}
		}
		for (int32 Count = 0; Count < FMath::CeilToInt32(1.2 / Dt); ++Count)
		{
			Frame(Watch, Dt);
		}
		return Test.TestTrue(TEXT("Arrives at ") + Place,
		                     City.Travel->GetState(City.Person) == EMurimWalkState::Arrived);
	}

	/** Puts somebody at a surveyed place, as the older tests do. */
	void Put(int32 Id, const FString& Place)
	{
		if (City.Person)
		{
			City.Person->SetActorLocation(FVector(0.0, 0.0, 50000.0 + 500.0 * City.Person->GetResident().Id));
		}
		City.Person = City.Cast->FindResident(Id);
		City.Person->ResetMoves();
		City.Person->SetActorLocation(City.Target(Place));
	}
};
} // namespace MurimResidentFeet

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentStairsTest, "MurimGame.Runtime.Residents.T_ENG_80_Stairs",
                                 MurimResidentFeet::Flags)
bool FMurimResidentStairsTest::RunTest(const FString&)
{
	using namespace MurimResidentFeet;
	FCityFeet Feet;
	if (!Feet.Start(*this))
	{
		return false;
	}
	double Worst = 0.0;
	double Gap = 0.0;
	for (int32 Id = 1; Id <= FMurimResidentsConfig::CastSize; ++Id)
	{
		Feet.Put(Id, TEXT("stair/ST-47-F1/foot"));
		FFeetWatch Watch(*Feet.City.Person);
		if (!Feet.Go(*this, Watch, TEXT("stair/ST-47-F1/head"), 1.0 / 30.0) ||
		    !Feet.Go(*this, Watch, TEXT("stair/ST-47-F1/foot"), 1.0 / 30.0))
		{
			return false;
		}
		// On top of the way ahead a foot has two risers to climb.
		Watch.Check(*this, TEXT("T-ENG-80 up and down a stair"), 10.0);
		Worst = FMath::Max(Worst, Watch.SlideCm);
		Gap = FMath::Max(Gap, Watch.GapCm);
	}
	AddInfo(FString::Printf(TEXT("T-ENG-80 worst slide on a stair %.4f cm, worst gap %.4f cm"), Worst, Gap));
	// Boards and slabs are drawn higher than the flat floor that bodies collide with. Soles go by what is drawn.
	const FMurimFooting Footing(*Feet.City.World, Feet.City.Person);
	double Deepest = 0.0;
	double Raised = 0.0;
	for (const AMurimDoorActor* Door : Feet.City.Doors->GetRegisteredDoors())
	{
		for (const TCHAR* const End : {TEXT("/in"), TEXT("/out")})
		{
			const FVector Place = Feet.City.Target(Door->GetDoorId() + End);
			FCollisionQueryParams Drawn(SCENE_QUERY_STAT(MurimResidentDrawnFloor), true, Feet.City.Person);
			FHitResult Hit;
			double Sole = 0.0;
			const FVector Up(0.0, 0.0, 3.0);
			if (Footing.SoleMeets(Place, 40.0, 42.0, Sole) &&
			    Feet.City.World->LineTraceSingleByChannel(Hit, Place + Up, Place - Up, ECC_Pawn, Drawn) &&
			    !Hit.bStartPenetrating)
			{
				Deepest = FMath::Max(Deepest, Hit.Location.Z - Sole);
				Raised = FMath::Max(Raised, Sole - Place.Z);
			}
		}
	}
	TestTrue(FString::Printf(TEXT("T-ENG-80 no sole is %.3f cm below the drawn floor of a landing"), Deepest),
	         Deepest < 0.3 && Raised > 0.3);
	AddInfo(
	    FString::Printf(TEXT("T-ENG-80 soles at the doors at most %.3f cm in the drawn floor, which lies up to %.2f cm "
	                         "over the surveyed one"),
	                    Deepest, Raised));
	return !HasAnyErrors();
}

namespace MurimResidentFeet
{
/**
 * How deep the outline of a flat, standing sole is in what is drawn, at the back edge, the ball and beside both. Below
 * 0 without one. FFeetWatch holds the drawn shoes to the same prints.
 */
double SunkCm(const AMurimResidentActor& Person, const FMurimResidentRig& Rig, FVector& OutAt)
{
	double Most = -1.0;
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimResidentFootPose& Foot = Person.GetAnim()->GetPlayer().GetSteps().GetFoot(Side);
		if (!Foot.bPlanted || Foot.Weight < 1.0 || Foot.LiftCm > 0.01 || FMath::Abs(Foot.PitchDeg) > 0.1)
		{
			continue;
		}
		Most = FMath::Max(Most, 0.0);
		const FMurimResidentShoe& Shoe = Rig.GetShoe(Side);
		const FVector Ahead = FRotator(0.0, Foot.Print.YawDeg + Shoe.AheadDeg, 0.0).Vector();
		const FVector Right(-Ahead.Y, Ahead.X, 0.0);
		const double Rise = FMath::Tan(FMath::DegreesToRadians(Foot.SlopeDeg));
		const double Wide = 0.7 * Shoe.RadiusCm;
		for (const FVector2D& Point :
		     {FVector2D(0.3 - Shoe.BackCm, Shoe.HeelAsideCm),
		      FVector2D(Shoe.RadiusCm - Shoe.BackCm, Shoe.HeelAsideCm - Wide),
		      FVector2D(Shoe.RadiusCm - Shoe.BackCm, Shoe.HeelAsideCm + Wide),
		      FVector2D(Shoe.BallAheadCm, Shoe.BallAsideCm), FVector2D(Shoe.BallAheadCm, Shoe.BallAsideCm - Wide),
		      FVector2D(Shoe.BallAheadCm, Shoe.BallAsideCm + Wide)})
		{
			const FVector At =
			    Foot.Print.PlaceCm + Ahead * Point.X + Right * Point.Y + FVector(0.0, 0.0, Rise * Point.X);
			FCollisionQueryParams Drawn(SCENE_QUERY_STAT(MurimResidentSunkSole), true, &Person);
			FHitResult Hit;
			if (Person.GetWorld()->LineTraceSingleByChannel(Hit, At + FVector(0.0, 0.0, 25.0),
			                                                At - FVector(0.0, 0.0, 25.0), ECC_Pawn, Drawn) &&
			    !Hit.bStartPenetrating && Hit.Location.Z - At.Z > Most)
			{
				Most = Hit.Location.Z - At.Z;
				OutAt = At;
			}
		}
	}
	return Most;
}
} // namespace MurimResidentFeet

/** The stones of this street stand up to 6 cm over each other. No shoe may stand with an edge in one of them. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentStonesTest, "MurimGame.Runtime.Residents.T_ENG_80_StreetStones",
                                 MurimResidentFeet::Flags)
bool FMurimResidentStonesTest::RunTest(const FString&)
{
	using namespace MurimResidentFeet;
	FCityFeet Feet;
	if (!Feet.Start(*this))
	{
		return false;
	}
	double Worst = 0.0;
	for (const int32 Id : {2, 4, 8, 10, 12, 13, 18, 20})
	{
		for (const EMurimResidentMove Gait :
		     {EMurimResidentMove::Walk, EMurimResidentMove::Loaded, EMurimResidentMove::Snow})
		{
			Feet.Put(Id, TEXT("D4-02_Training"));
			AMurimResidentActor& Person = *Feet.City.Person;
			Person.SetActorLocation(FVector(-4700.0, 900.0, 400.0)); // As in film.py, the crossing of ST-02 and ST-08
			Person.SetActorRotation(FRotator(0.0, -90.0, 0.0));
			Feet.Bodies->SetGait(&Person, Gait);
			FFeetWatch Watch(Person);
			TestTrue(TEXT("T-ENG-80 sets out over the stones"),
			         Feet.City.Travel->WalkToPlace(&Person, TEXT("D4-02_Training")));
			double Most = 0.0;
			FVector At = FVector::ZeroVector;
			int32 Judged = 0; // Frames of the walk itself with a sole that stands flat
			const FVector Start = Person.GetActorLocation();
			for (int32 Frame = 0; Frame < 750; ++Frame)
			{
				Feet.Frame(Watch, 1.0 / 30.0);
				FVector Here = FVector::ZeroVector;
				const double Cm = SunkCm(Person, Watch.Rig, Here);
				Judged += Cm >= 0.0 && Person.GetAnim()->GetMove() == Gait ? 1 : 0;
				if (Cm > Most)
				{
					Most = Cm;
					At = Here;
				}
			}
			const FString What = FString::Printf(TEXT("T-ENG-80 %s over the stones"), MurimResidentMoves::NameOf(Gait));
			double Felt = 0.0;
			const bool bFelt = FMurimFooting(*Feet.City.World, &Person).SoleMeets(At, 40.0, 42.0, Felt);
			TestTrue(FString::Printf(TEXT("%s: %d stands %.2f cm in one at %s, where a sole feels %d %.2f"), *What, Id,
			                         Most, *At.ToString(), bFelt, Felt),
			         Most < 0.5);
			Watch.Check(*this, What, 11.0);
			const double Way = FVector::Dist2D(Person.GetActorLocation(), Start);
			TestTrue(FString::Printf(TEXT("%s: %d goes %.0f cm in that gait, %d steps, judged in %d frames"), *What, Id,
			                         Way, Watch.Plants, Judged),
			         Way > 600.0 && Watch.Plants >= 12 && Judged >= 100);
			Worst = FMath::Max(Worst, Most);
			Feet.City.Travel->Stop(&Person);
		}
	}
	AddInfo(FString::Printf(TEXT("T-ENG-80 no shoe more than %.2f cm in the stones of the street"), Worst));
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentOnTheWayTest, "MurimGame.Runtime.Residents.T_ENG_86_StairsAndBed",
                                 MurimResidentFeet::Flags)
bool FMurimResidentOnTheWayTest::RunTest(const FString&)
{
	using namespace MurimResidentFeet;
	FCityFeet Feet;
	if (!Feet.Start(*this))
	{
		return false;
	}
	// Thrown about at the head of a flight, down it as well.
	const FVector Down =
	    (Feet.City.Target(TEXT("stair/ST-47-F1/foot")) - Feet.City.Target(TEXT("stair/ST-47-F1/head")));
	for (const int32 Id : {1, 15, 23})
	{
		for (const EMurimResidentSide Side :
		     {EMurimResidentSide::Front, EMurimResidentSide::Back, EMurimResidentSide::Left, EMurimResidentSide::Right})
		{
			Feet.Put(Id, TEXT("stair/ST-47-F1/head"));
			AMurimResidentActor& Person = *Feet.City.Person;
			Person.SetActorRotation(FRotator(0.0, Down.Rotation().Yaw, 0.0));
			FFeetWatch Watch(Person);
			for (int32 Count = 0; Count < 30; ++Count)
			{
				Feet.Frame(Watch, 1.0 / 60.0);
			}
			const FVector Start = Person.GetActorLocation();
			TestTrue(TEXT("T-ENG-86 stumbles on a stair"), Feet.Bodies->Stumble(&Person, Side));
			for (int32 Count = 0; Count < 240; ++Count)
			{
				Feet.Frame(Watch, 1.0 / 60.0);
			}
			Watch.Check(*this, FString::Printf(TEXT("T-ENG-86 stumble at a flight, way %d"), int32(Side)), 12.0);
			TestTrue(TEXT("T-ENG-86 and stands where it was"),
			         Person.GetAnim()->IsStanding() && Person.GetActorLocation().Equals(Start, 0.1));
		}
	}
	// Out of bed and straight on the way, 75 cm from where the things were set down (EC-12).
	for (const int32 Id : {1, 10, 24})
	{
		Feet.Put(Id, TEXT("D4-02_Training"));
		AMurimResidentActor& Person = *Feet.City.Person;
		Person.SetActorRotation(FRotator::ZeroRotator);
		FFeetWatch Watch(Person);
		const FMurimResidentMoves& Facts = Person.GetMoveFacts();
		const FTransform Bed(FRotator::ZeroRotator,
		                     Person.GetActorLocation() + FVector(Facts.FeetCm[0] + Facts.BedAheadCm - 75.0, 0.0, 0.0));
		TestTrue(TEXT("T-ENG-86 goes to bed"), Feet.Bodies->LieAt(&Person, Bed));
		for (int32 Count = 0; Count < 900 && Person.GetMoves().GetMove() != EMurimResidentMove::Sleep; ++Count)
		{
			Feet.Frame(Watch, 1.0 / 30.0);
		}
		TestTrue(TEXT("T-ENG-86 sleeps without load and tools"), Person.GetMoves().HasThingsOff());
		if (!Feet.Go(*this, Watch, TEXT("D4-10_BackDoor_01/out"), 1.0 / 30.0))
		{
			return false;
		}
		TestFalse(FString::Printf(TEXT("T-ENG-86 %d walks off with everything"), Id), Person.GetMoves().HasThingsOff());
		Watch.Check(*this, TEXT("T-ENG-86 from the bed to a door"), 40.0);
	}
	// An order to the very place where the bed was entered is only done once they stand there with everything.
	Feet.Put(1, TEXT("D4-02_Training"));
	AMurimResidentActor& Porter = *Feet.City.Person;
	Porter.SetActorRotation(FRotator::ZeroRotator);
	FFeetWatch Watch(Porter);
	const FMurimResidentMoves& Facts = Porter.GetMoveFacts();
	const FTransform Bed(FRotator::ZeroRotator,
	                     Porter.GetActorLocation() + FVector(Facts.FeetCm[0] + Facts.BedAheadCm - 75.0, 0.0, 0.0));
	TestTrue(TEXT("T-ENG-86 goes to bed again"), Feet.Bodies->LieAt(&Porter, Bed));
	for (int32 Count = 0; Count < 900 && Porter.GetMoves().GetMove() != EMurimResidentMove::Sleep; ++Count)
	{
		Feet.Frame(Watch, 1.0 / 30.0);
	}
	TestTrue(TEXT("T-ENG-86 is told to be where the bed was entered"),
	         Feet.City.Travel->WalkToPlace(&Porter, TEXT("D4-02_Training")));
	TestTrue(TEXT("T-ENG-86 has not arrived while asleep"),
	         Feet.City.Travel->GetState(&Porter) == EMurimWalkState::Walking);
	for (int32 Count = 0; Count < 1200 && Feet.City.Travel->GetState(&Porter) == EMurimWalkState::Walking; ++Count)
	{
		Feet.Frame(Watch, 1.0 / 30.0);
	}
	TestTrue(TEXT("T-ENG-86 has arrived, up and with everything"),
	         Feet.City.Travel->GetState(&Porter) == EMurimWalkState::Arrived && !Porter.GetMoves().HasThingsOff() &&
	             Porter.GetMoves().GetPosture() == EMurimResidentPosture::Standing);
	// The same, but somebody has put a crate there by the time of getting up. Once it is gone again at the end.
	for (const bool bCleared : {false, true})
	{
		Feet.Put(1, TEXT("D4-02_Training"));
		Porter.SetActorRotation(FRotator::ZeroRotator);
		const FVector Goal = Porter.GetActorLocation();
		TestTrue(TEXT("T-ENG-86 goes to bed once more"), Feet.Bodies->LieAt(&Porter, Bed));
		for (int32 Count = 0; Count < 900 && Porter.GetMoves().GetMove() != EMurimResidentMove::Sleep; ++Count)
		{
			Feet.Frame(Watch, 1.0 / 30.0);
		}
		AActor* Crate = Feet.City.World->SpawnActor<AActor>();
		auto* Box = NewObject<UBoxComponent>(Crate);
		Box->SetBoxExtent(FVector(30.0, 30.0, 75.0));
		Box->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		Box->SetCollisionObjectType(ECC_WorldStatic);
		Box->SetCollisionResponseToAllChannels(ECR_Block);
		Crate->SetRootComponent(Box);
		Box->RegisterComponent();
		Box->SetWorldLocation(Goal + FVector(0.0, 0.0, 76.0));
		TestTrue(TEXT("T-ENG-86 is told to be there"), Feet.City.Travel->WalkToPlace(&Porter, TEXT("D4-02_Training")));
		for (int32 Count = 0; Count < 2400 && Feet.City.Travel->GetState(&Porter) != EMurimWalkState::Arrived &&
		                      Feet.City.Travel->GetState(&Porter) != EMurimWalkState::Blocked;
		     ++Count)
		{
			Feet.Frame(Watch, 1.0 / 30.0);
			if (bCleared && Crate && Feet.Bodies->GetClear(Porter))
			{
				Crate->Destroy(); // They stand clear of the bed, somewhere else
				Crate = nullptr;
			}
		}
		const double Off = FVector::Dist2D(Porter.GetActorLocation(), Goal);
		TestTrue(FString::Printf(TEXT("T-ENG-86 crate gone %d: state %d, %.1f cm from the goal"), bCleared,
		                         int32(Feet.City.Travel->GetState(&Porter)), Off),
		         bCleared ? Feet.City.Travel->GetState(&Porter) == EMurimWalkState::Arrived && Off < 1.0
		                  : Feet.City.Travel->GetState(&Porter) == EMurimWalkState::Blocked && Off > 50.0);
		if (Crate)
		{
			Crate->Destroy();
		}
	}
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentRoomTest, "MurimGame.Runtime.Residents.T_ENG_81_RoomAndStumble",
                                 MurimResidentFeet::Flags)
bool FMurimResidentRoomTest::RunTest(const FString&)
{
	using namespace MurimResidentFeet;
	FCityFeet Feet;
	if (!Feet.Start(*this))
	{
		return false;
	}
	const FString Yard = TEXT("D4-02_Training");
	double Worst = 0.0;
	for (int32 Id = 1; Id <= FMurimResidentsConfig::CastSize; ++Id)
	{
		Feet.Put(Id, Yard);
		AMurimResidentActor& Person = *Feet.City.Person;
		const bool bHolds = Person.HasOwnLoad() || MurimResidentMoves::KindOf(Id) == EMurimResidentKind::Official;
		for (const EMurimResidentSide Side :
		     {EMurimResidentSide::Front, EMurimResidentSide::Back, EMurimResidentSide::Left, EMurimResidentSide::Right})
		{
			FFeetWatch Watch(Person);
			for (int32 Count = 0; Count < 10; ++Count)
			{
				Feet.Frame(Watch, 1.0 / 60.0);
			}
			const FVector Start = Person.GetActorLocation();
			TestEqual(FString::Printf(TEXT("T-ENG-81 %d makes room only with free hands"), Id),
			          Feet.Bodies->StepAside(&Person, Side), !bHolds);
			for (int32 Count = 0; Count < 150; ++Count)
			{
				Feet.Frame(Watch, 1.0 / 60.0);
			}
			const double Cm = FVector::Dist2D(Start, Person.GetActorLocation());
			TestTrue(FString::Printf(TEXT("T-ENG-81 %d goes %.1f cm aside"), Id, Cm),
			         bHolds ? Cm == 0.0 : Cm >= 35.0 && Cm < 65.1);
			TestTrue(TEXT("T-ENG-81 stands again"), Person.GetAnim()->IsStanding());
			Watch.Check(*this, FString::Printf(TEXT("T-ENG-81 aside, way %d"), int32(Side)), 9.0);

			FFeetWatch Falls(Person);
			TestTrue(TEXT("T-ENG-81 stumbles"), Feet.Bodies->Stumble(&Person, Side));
			double Most = 0.0;
			for (int32 Count = 0; Count < 200; ++Count)
			{
				Feet.Frame(Falls, 1.0 / 60.0);
				Most = FMath::Max(Most, Person.GetAnim()->GetSway().Size2D());
			}
			TestTrue(FString::Printf(TEXT("T-ENG-81 %d is thrown %.1f cm and stands again"), Id, Most),
			         Most > 25.0 && Most < 45.5 && Person.GetAnim()->IsStanding());
			Falls.Check(*this, FString::Printf(TEXT("T-ENG-81 stumble, way %d"), int32(Side)), 12.0);
			TestTrue(TEXT("T-ENG-81 catches the body with steps"), Falls.Plants >= 4);
			Worst = FMath::Max3(Worst, Watch.SlideCm, Falls.SlideCm);
			Person.SetActorLocation(Start);
		}
	}
	AddInfo(FString::Printf(TEXT("T-ENG-81 worst slide aside or in a stumble %.4f cm"), Worst));
	return !HasAnyErrors();
}

namespace MurimResidentFeet
{
/** The nearest that a leaf in motion comes to the middle of the body, seen from above. Its planks are 4 to 6 cm thick.
 */
double LeafToBody(const AMurimDoorActor& Door, const AMurimResidentActor& Person)
{
	const bool bPair = Door.GetDoorVariant() == EMurimDoorVariant::DoubleHinged ||
	                   Door.GetDoorVariant() == EMurimDoorVariant::CourtyardGate;
	const bool bSlides = Door.GetDoorVariant() == EMurimDoorVariant::SlidingLattice;
	const double Width = Door.GetClearOpeningCm() * (bPair ? 0.5 : 1.0);
	double Least = 1.0e9;
	for (const USceneComponent* Pivot : {Door.GetPrimaryLeafPivot(), Door.GetSecondaryLeafPivot()})
	{
		if (Pivot == Door.GetSecondaryLeafPivot() && !bPair)
		{
			continue;
		}
		FVector From =
		    Pivot->GetComponentTransform().TransformPosition(FVector(bSlides ? -0.5 * Width : 0.0, 0.0, 0.0));
		FVector To = Pivot->GetComponentTransform().TransformPosition(FVector(bSlides ? 0.5 * Width : Width, 0.0, 0.0));
		From.Z = To.Z = 0.0;
		for (const TCHAR* const Name : {TEXT("pelvis"), TEXT("spine_03"), TEXT("spine_05"), TEXT("head")})
		{
			FVector Joint = Person.GetMesh()->GetBoneLocation(Name);
			Joint.Z = 0.0;
			Least = FMath::Min(Least, FMath::PointDistToSegment(Joint, From, To));
		}
	}
	return Least;
}
} // namespace MurimResidentFeet

namespace MurimResidentFeet
{
/** Every point of what they hold of their own in that hand, where the body draws it now. */
TArray<FVector> OwnPointsCm(const AMurimResidentActor& Person, bool bLeftHand, const FTransform* Joint = nullptr)
{
	TArray<FVector> Out;
	const UStaticMeshComponent* Piece =
	    Person.GetThing(bLeftHand ? EMurimResidentThing::Left : EMurimResidentThing::Right);
	if (Piece && !Person.GetMoves().HasThingsOff() && Piece->GetStaticMesh()->GetRenderData())
	{
		const FName Hand = bLeftHand ? TEXT("hand_l") : TEXT("hand_r");
		const FTransform Place = Person.UnbindOf(Hand) * (Joint ? *Joint : Person.GetMesh()->GetSocketTransform(Hand));
		const FPositionVertexBuffer& Points =
		    Piece->GetStaticMesh()->GetRenderData()->LODResources[0].VertexBuffers.PositionVertexBuffer;
		for (uint32 Index = 0; Index < Points.GetNumVertices(); ++Index)
		{
			Out.Add(Place.TransformPosition(FVector(Points.VertexPosition(Index))));
		}
	}
	return Out;
}

/** How many of these points lie in the wood of a leaf. */
int32 InLeaf(const AMurimDoorActor& Door, const TArray<FVector>& Points)
{
	constexpr double HalfWoodCm = 2.0; // The planks are 4 to 6 cm thick
	const bool bPair = Door.GetDoorVariant() == EMurimDoorVariant::DoubleHinged ||
	                   Door.GetDoorVariant() == EMurimDoorVariant::CourtyardGate;
	const bool bSlides = Door.GetDoorVariant() == EMurimDoorVariant::SlidingLattice;
	const double Width = Door.GetClearOpeningCm() * (bPair ? 0.5 : 1.0);
	int32 Count = 0;
	for (const USceneComponent* Pivot : {Door.GetPrimaryLeafPivot(), Door.GetSecondaryLeafPivot()})
	{
		if (Pivot == Door.GetSecondaryLeafPivot() && !bPair)
		{
			continue;
		}
		for (const FVector& Point : Points)
		{
			const FVector At = Pivot->GetComponentTransform().InverseTransformPosition(Point);
			const double Along = At.X + (bSlides ? 0.5 * Width : 0.0);
			Count += FMath::Abs(At.Y) < HalfWoodCm && Along > 0.0 && Along < Width ? 1 : 0;
		}
	}
	return Count;
}
} // namespace MurimResidentFeet

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentHandTest, "MurimGame.Runtime.Residents.T_ENG_82_HandOnTheDoor",
                                 MurimResidentFeet::Flags)
bool FMurimResidentHandTest::RunTest(const FString&)
{
	using namespace MurimResidentFeet;
	FCityFeet Feet;
	if (!Feet.Start(*this))
	{
		return false;
	}
	TMap<FString, TArray<AMurimDoorActor*>> ByKind;
	for (AMurimDoorActor* Door : Feet.City.Doors->GetRegisteredDoors())
	{
		ByKind.FindOrAdd(FString::FromInt(int32(Door->GetDoorVariant()))).Add(Door);
	}
	// The landings that are furthest off, ahead and to the side.
	for (const TCHAR* const Far : {TEXT("D5-34_Door_01"), TEXT("D6-01_Door_01"), TEXT("D5-07_Door_01")})
	{
		AMurimDoorActor* Door = Feet.City.Doors->FindDoorById(Far);
		if (!TestNotNull(FString(TEXT("T-ENG-82 the door ")) + Far, Door))
		{
			return false;
		}
		ByKind.FindOrAdd(TEXT("far")).Add(Door);
	}
	constexpr double Dt = 1.0 / 60.0;
	int32 Checked = 0;
	int32 ByHand = 0;
	int32 WithBundle = 0;
	double LeastBundle = 1.0e9;
	double LeastOwn = 1.0e9;
	int32 WithTray = 0;
	TMap<int32, double> Things; // The nearest that the thing in the other hand comes to a closed leaf, by person
	TMap<int32, FString> Swept; // Where a leaf in motion goes through that thing, by person
	TMap<int32, double> MostTurned;
	double Closest = 1.0e9;
	for (int32 Id = 1; Id <= FMurimResidentsConfig::CastSize; ++Id)
	{
		for (const auto& Kind : ByKind)
		{
			AMurimDoorActor* Door = Kind.Value[Id % Kind.Value.Num()];
			// With free hands from both sides, and with the bundle in the arms from one of them.
			for (int32 Case = 0; Case < 3; ++Case)
			{
				const bool bBundle = Case == 2;
				const bool bInside = bBundle ? (Id + static_cast<int32>(Door->GetDoorVariant())) % 2 == 0 : Case == 0;
				const TCHAR* const Ends = bInside ? TEXT("/in /out") : TEXT("/out /in");
				FString From, To;
				FString(Ends).Split(TEXT(" "), &From, &To);
				Feet.Put(Id, Door->GetDoorId() + From);
				AMurimResidentActor& Person = *Feet.City.Person;
				if (!Person.CanDo(EMurimResidentMove::DoorPush))
				{
					continue;
				}
				if (bBundle)
				{
					FFeetWatch Before(Person);
					TestTrue(TEXT("T-ENG-82 takes a bundle"), Feet.Bodies->PickUp(&Person));
					for (int32 Count = 0; Count < 900 && !Person.GetMoves().IsHolding(); ++Count)
					{
						Feet.Frame(Before, Dt);
					}
				}
				FFeetWatch Watch(Person);
				if (!TestTrue(TEXT("T-ENG-82 the way through"),
				              Feet.City.Travel->WalkToPlace(&Person, Door->GetDoorId() + To)))
				{
					continue;
				}
				bool bHeld = false;    // Whoever has a load of their own sets the bundle down before they walk off
				double Bundle = 1.0e9; // From its nearest corner to the leaf, as that begins to move
				double Own = 1.0e9;
				FString OwnAt;
				int32 Closed = 0;  // Frames of the reach at the closed leaf, and those with points of the thing
				int32 Sampled = 0;
				int32 SweptFrames = 0;
				double HipsCm = 1.0e9; // The lowest while the leaf opens, over the floor
				const double StandsCm =
				    Person.GetMesh()->GetBoneLocation(TEXT("pelvis")).Z - Person.GetActorLocation().Z;
				int32 SweptPoints = 0;
				double Nearest = 1.0e9;
				FString Hands;
				FString Aim;
				double Body = 1.0e9;
				double Face = 1.0e9; // From the nearest joint of the hand to the surface of the leaf
				bool bHand = false;
				bool bAsked = false;
				for (int32 Count = 0; Count < 900 && Feet.City.Travel->GetState(&Person) != EMurimWalkState::Arrived;
				     ++Count)
				{
					const bool bShut = Door->GetDoorModel().GetOpenAmount01() == 0.0;
					Feet.Frame(Watch, Dt);
					if (Door->GetDoorModel().IsMoving() &&
					    Door->GetDoorModel().GetTargetState() == EMurimDoorTargetState::Open)
					{
						Body = FMath::Min(Body, LeafToBody(*Door, Person));
					}
					const EMurimResidentMove Move = Person.GetMoves().GetMove();
					bAsked |= Move == EMurimResidentMove::DoorPush || Move == EMurimResidentMove::DoorPull ||
					          Move == EMurimResidentMove::DoorSlide || Feet.Bodies->IsReaching(Person);
					if (Feet.Bodies->IsReaching(Person))
					{
						// From the first frame of the reach until the hand lets go.
						const bool bLeft = Person.GetAnim()->GetReach().bLeft;
						double Turned = 0.0;
						const FVector Stands = Person.GetActorLocation();
						const FVector Leaf = Door->PalmOnLeaf(Stands, bLeft, 110.0, 0.0, Turned);
						const FVector Off = Door->LeafNormal(Stands, bLeft, Turned);
						const TArray<FVector> Points = OwnPointsCm(Person, !bLeft);
						Closed += Turned == 0.0 ? 1 : 0;
						Sampled += Turned == 0.0 && Points.Num() > 0 ? 1 : 0;
						for (const FVector& Corner : Points)
						{
							const double Cm = ((Corner - Leaf) | Off) + AMurimDoorActor::PalmCm;
							if (Turned == 0.0 && Cm < Own)
							{
								Own = Cm;
								const FTransform& Frame = Person.GetActorTransform();
								OwnAt = FString::Printf(
								    TEXT("clip %.2f s, point %s and leaf %s from the body, sway %s, asked turn %.0f, off "
								         "the leaf %.0f"),
								    Person.GetAnim()->GetPlayer().GetSeconds(),
								    *Frame.InverseTransformPosition(Corner).ToCompactString(),
								    *Frame.InverseTransformPosition(Leaf).ToCompactString(),
								    *Person.GetAnim()->GetSway().ToCompactString(),
								    Feet.Bodies->DoorTurnDeg(Person, *Door),
								    FMath::RadiansToDegrees(FMath::Acos(-(Off | Person.GetActorForwardVector()))));
							}
						}
						const double Turn = FMath::Abs(Feet.Bodies->DoorTurnDeg(Person, *Door));
						MostTurned.FindOrAdd(Id) =
						    bBundle ? MostTurned.FindOrAdd(Id) : FMath::Max(MostTurned.FindOrAdd(Id), Turn);
					}
					if (Door->GetDoorModel().IsMoving() &&
					    Door->GetDoorModel().GetTargetState() == EMurimDoorTargetState::Open)
					{
						// Until it stands open, also once the hand has let go.
						HipsCm = FMath::Min(HipsCm, Person.GetMesh()->GetBoneLocation(TEXT("pelvis")).Z -
						                                Person.GetActorLocation().Z);
						const TArray<FVector> Points = OwnPointsCm(Person, !Person.OpensWithLeft());
						if (const int32 Inside = InLeaf(*Door, Points); Inside > 0)
						{
							++SweptFrames;
							SweptPoints = FMath::Max(SweptPoints, Inside);
						}
					}
					if (bShut && Door->GetDoorModel().GetOpenAmount01() > 0.0)
					{
						// The very frame in which the leaf begins to move.
						double Turned = 0.0;
						const bool bLeft = Person.GetAnim()->GetReach().bLeft;
						{
							const FName Hand(bLeft ? TEXT("middle_01_l") : TEXT("middle_01_r"));
							// About 1.05 m up, and higher for tall people, whose arms do not go down that far.
							const double Up = FMath::Clamp(Person.GetMesh()->GetBoneLocation(Hand).Z -
							                                   Person.GetActorLocation().Z - 2.0,
							                               103.0, 130.0);
							const FVector Leaf = Door->PalmOnLeaf(Person.GetActorLocation(), bLeft, Up, 0.0, Turned);
							const double Cm = FVector::Dist(Person.GetMesh()->GetBoneLocation(Hand), Leaf);
							if (Cm < Nearest)
							{
								const FVector Arm =
								    Person.GetMesh()->GetBoneLocation(bLeft ? TEXT("upperarm_l") : TEXT("upperarm_r"));
								const FTransform& Stands = Person.GetActorTransform();
								Hands = FString::Printf(
								    TEXT("%.1f cm, left %d, move %s, leaf from body %s, shoulder %s, knuckle %s, sway "
								         "%.1f, door sign %d"),
								    Cm, bLeft, MurimResidentMoves::NameOf(Move),
								    *Stands.InverseTransformPosition(Leaf).ToString(),
								    *Stands.InverseTransformPosition(Arm).ToString(),
								    *Stands.InverseTransformPosition(Person.GetMesh()->GetBoneLocation(Hand))
								         .ToString(),
								    Person.GetAnim()->GetSway().Size(), Door->GetHingeSign());
								const FMurimResidentReach& Reach = Person.GetAnim()->GetReach();
								const FTransform& Mesh = Person.GetMesh()->GetComponentTransform();
								const auto At = [&](const TCHAR* Name)
								{
									return Person.GetMesh()->GetBoneLocation(
									    FName(FString(Name) + (bLeft ? TEXT("_l") : TEXT("_r"))));
								};
								const FVector Goal = Mesh.TransformPosition(Reach.PalmCm);
								const FVector Off = Mesh.TransformVectorNoScale(Reach.Normal);
								const FVector Wrist = At(TEXT("hand"));
								Aim = FString::Printf(TEXT(", AIM weight %.2f left %d, goal off the leaf %.1f, wrist "
								                           "%.1f knuckle %.1f tip %.1f off the goal, arm %.1f of %.1f"),
								                      Reach.Weight, Reach.bLeft, (Goal - Leaf) | Off,
								                      (Wrist - Goal) | Off, (At(TEXT("middle_01")) - Goal) | Off,
								                      (At(TEXT("middle_03")) - Goal) | Off,
								                      FVector::Dist(At(TEXT("upperarm")), Wrist),
								                      FVector::Dist(At(TEXT("upperarm")), At(TEXT("lowerarm"))) +
								                          FVector::Dist(At(TEXT("lowerarm")), Wrist));
								Nearest = Cm;
								Face = 1.0e9;
								for (const TCHAR* const Joint : {TEXT("hand_"), TEXT("middle_01_"), TEXT("middle_03_")})
								{
									const FName Bone(FString(Joint) + (bLeft ? TEXT("l") : TEXT("r")));
									Face = FMath::Min(Face,
									                  (Person.GetMesh()->GetBoneLocation(Bone) - Leaf) |
									                      Door->LeafNormal(Person.GetActorLocation(), bLeft, Turned));
								}
							}
						}
						bHand = true;
						const FVector Off = Door->LeafNormal(Person.GetActorLocation(), bLeft, Turned);
						const FVector Leaf = Door->PalmOnLeaf(Person.GetActorLocation(), bLeft, 110.0, 0.0, Turned);
						for (const FVector& Corner : UMurimResidentMoveSubsystem::BundleCornersCm(Person))
						{
							bHeld = Person.GetMoves().HoldsBundle();
							Bundle =
							    bHeld ? FMath::Min(Bundle, ((Corner - Leaf) | Off) + AMurimDoorActor::PalmCm) : Bundle;
						}
					}
				}
				if (bAsked && !(bHand && Nearest < 6.0 && Face > -1.0 && Face < 2.0))
				{
					AddInfo(
					    FString::Printf(TEXT("WORST hand %d %s face %.1f, "), Id, *(Door->GetDoorId() + From), Face) +
					    Hands + Aim);
				}
				TestTrue(
				    FString::Printf(
				        TEXT("T-ENG-82 %d at %s%s, bundle %d, has a hand %.1f cm from its place, %.1f off the leaf"),
				        Id, *Door->GetDoorId(), *From, bBundle, Nearest, Face),
				    bAsked && bHand && Nearest < 6.0 && Face > -1.0 && Face < 2.0);
				TestTrue(FString::Printf(TEXT("T-ENG-82 %d at %s%s holds the bundle %.1f cm off the leaf"), Id,
				                         *Door->GetDoorId(), *From, Bundle),
				         !bHeld || (Bundle > 0.0 && Bundle < 1.0e8));
				// The hand on the leaf takes along what it holds. The other one keeps its own thing out of it.
				const bool bThing =
				    UMurimResidentMoveSubsystem::TurnsAtDoor(Person) && !Person.GetMoves().HoldsBundle();
				const bool bWide = bThing && UMurimResidentMoveSubsystem::StandsSideways(Person);
				WithTray += bWide && (Id == 10 || Id == 13) && Own < 1.0e8 ? 1 : 0;
				TestTrue(FString::Printf(TEXT("T-ENG-82 %d at %s%s holds a thing of their own %.1f cm off the leaf"),
				                         Id, *Door->GetDoorId(), *From, Own),
				         !bThing || (Own > 0.0 && Own < 1.0e8));
				TestTrue(FString::Printf(TEXT("T-ENG-82 %d at %s%s is measured in %d of %d frames of the reach"), Id,
				                         *Door->GetDoorId(), *From, Sampled, Closed),
				         !bThing || (Closed > 0 && Sampled == Closed));
				if (bThing)
				{
					double& Thing = Things.FindOrAdd(Id, 1.0e9);
					Thing = FMath::Min(Thing, Own);
				}
				if (bThing && Own < 2.0)
				{
					AddInfo(FString::Printf(TEXT("WORST thing %d %s "), Id, *(Door->GetDoorId() + From)) + OwnAt);
				}
				if (!bBundle && HipsCm < 1.0e8)
				{
					AddInfo(FString::Printf(TEXT("HIPS %d %s%s drop %.1f"), Id, *Door->GetDoorId(), *From,
					                        StandsCm - HipsCm));
				}
				TestTrue(FString::Printf(TEXT("T-ENG-82 %d at %s%s has the opening leaf in their thing for %d frames"), Id,
				                         *Door->GetDoorId(), *From, SweptFrames),
				         SweptFrames <= 10); // Only as a floor. See moves-door-sweep in docs/tech-debt.md
				if (SweptFrames > 0)
				{
					Swept.FindOrAdd(Id) += FString::Printf(TEXT(" %s%s %d frames %d points,"), *Door->GetDoorId(),
					                                       *From, SweptFrames, SweptPoints);
				}
				LeastOwn = bThing ? FMath::Min(LeastOwn, Own) : LeastOwn;
				LeastBundle = FMath::Min(LeastBundle, Bundle);
				ByHand += bAsked && bHand ? 1 : 0;
				WithBundle += bHeld ? 1 : 0;
				TestTrue(FString::Printf(TEXT("T-ENG-82 %d at %s%s keeps the opening leaf %.1f cm off the spine"), Id,
				                         *Door->GetDoorId(), *From, Body),
				         Body > 14.0);
				Closest = FMath::Min(Closest, Body);
				Watch.Check(*this, TEXT("T-ENG-82 through ") + Door->GetDoorId(),
				            11.0); // Up a sill, and back out of the swing
				for (int32 Count = 0; Count < 150 && !Door->GetDoorModel().IsFullyClosed(); ++Count)
				{
					Feet.Frame(Watch, Dt);
				}
				++Checked;
			}
		}
	}
	AddInfo(
	    FString::Printf(TEXT("T-ENG-82 %d of %d doors opened by hand, %d of them with a bundle, that at least %.1f cm "
	                         "and the leaf %.1f cm off"),
	                    ByHand, Checked, WithBundle, LeastBundle, Closest));
	AddInfo(FString::Printf(TEXT("T-ENG-82 %d times past a leaf with the tray or the ledger. All things at least %.1f "
	                             "cm off a closed leaf"),
	                        WithTray, LeastOwn));
	for (const auto& Pair : Things)
	{
		AddInfo(FString::Printf(TEXT("T-ENG-82 the thing in the other hand of %d stays %.1f cm off a closed leaf, "
		                             "turned %.0f degrees at most. In a moving leaf:%s"),
		                        Pair.Key, Pair.Value, MostTurned.FindRef(Pair.Key), *Swept.FindRef(Pair.Key)));
	}
	TestTrue(FString::Printf(TEXT("T-ENG-82 tray and ledger are measured, %d times"), WithTray), WithTray >= 16);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentEveryDoorTest, "MurimGame.Runtime.Residents.T_ENG_82_EveryDoor",
                                 MurimResidentFeet::Flags)
bool FMurimResidentEveryDoorTest::RunTest(const FString&)
{
	using namespace MurimResidentFeet;
	FCityFeet Feet;
	if (!Feet.Start(*this))
	{
		return false;
	}
	int32 Asked = 0;
	int32 Turned = 0;
	double Furthest = 0.0;
	for (AMurimDoorActor* Door : Feet.City.Doors->GetRegisteredDoors())
	{
		for (const TCHAR* const End : {TEXT("/in"), TEXT("/out")})
		{
			const FVector Place = Feet.City.Target(Door->GetDoorId() + End);
			const bool bInside = FCString::Strcmp(End, TEXT("/in")) == 0;
			const FVector Through = Feet.City.Target(Door->GetDoorId() + (bInside ? TEXT("/out") : TEXT("/in")));
			Furthest = FMath::Max(Furthest, FMath::Abs(Door->GetActorTransform().InverseTransformPosition(Place).Y));
			for (AMurimResidentActor* Person : Feet.City.Cast->GetResidents())
			{
				const FVector Home = Person->GetActorLocation();
				Person->ResetMoves();
				Person->SetActorLocation(Place);
				TestTrue(FString::Printf(TEXT("T-ENG-82 %d reaches %s%s"), Person->GetResident().Id, *Door->GetDoorId(),
				                         End),
				         Feet.Bodies->UseDoor(Person, Door, &Through) > 0.0);
				Turned += FMath::Abs(Feet.Bodies->DoorTurnDeg(*Person, *Door, &Through)) > 0.0 ? 1 : 0;
				Feet.Bodies->ForgetAll(); // Or the next door would be opened as this one was
				Person->SetActorLocation(Home);
				++Asked;
			}
		}
	}
	AddInfo(FString::Printf(TEXT("T-ENG-82 a hand for all %d pairs of person and landing, up to %.0f cm away, %d of "
	                             "them turned"),
	                        Asked, Furthest, Turned));
	return !HasAnyErrors();
}

#endif
