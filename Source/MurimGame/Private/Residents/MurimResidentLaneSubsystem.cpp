#include "Residents/MurimResidentLaneSubsystem.h"
#include "MurimRng.h"
#include "../Core/MurimStartupWorldGuard.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Residents/MurimFooting.h"
#include "Residents/MurimResidentActor.h"
#include "Residents/MurimResidentAnimInstance.h"
#include "Residents/MurimResidentMoveSubsystem.h"
#include "Residents/MurimResidentPlayer.h"
#include "Residents/MurimResidentNavigationSubsystem.h"
#include "Residents/MurimResidentSubsystem.h"
#include "Residents/MurimRoutineData.h"

namespace MurimEastTerrace
{
using EPlace = EMurimLanePlace;
using ETask = EMurimLaneTask;
using EMove = EMurimResidentMove;

struct FFurniture
{
	int32 Id;
	const TCHAR* BedId;
	double Footward;
	double Pillow;
	const TCHAR* Bedroom;
	FVector Bed;
	double BedYaw;
	double Quilt;
	FVector ByBed;
	const TCHAR* DiningRoom;
	FVector Seat;
	double SeatYaw;
	double MealTurn;
	double SeatTop;
	FVector BySeat;
	FVector Bowl;
	FVector Sticks;
	double StickYaw;
};

const FFurniture Homes[] = {
#include "MurimLaneFurniture.inl"
};

struct FJob
{
	const TCHAR* Home;
	const TCHAR* Post;
	const TCHAR* Stock;
	const TCHAR* Visit;
	double HomeYaw;
	double PostYaw;
	double StockYaw;
	const TCHAR* Porch = nullptr;
	double PorchYaw = 0.0;
};

/** The shop and orchard share the upper street. The mender and drier cross on the lower steps.
 * The originals already have measured standing places outside. */
FJob Job(int32 Id)
{
	switch (Id)
	{
	case 17:
		return {TEXT("D5-21_R4"), nullptr, TEXT("D5-19_R1"), nullptr, 160.56, 45, 63};
	case 19:
		return {TEXT("D5-23_R3"), nullptr, TEXT("D5-22_R1"), TEXT("ST-04a/8"), -44.24, -30, 135.76,
		        TEXT("D5-23_R1"), 135.76};
	case 170:
		return {TEXT("D5-19_R3"), TEXT("D5-19_R2"), TEXT("D5-19_R1"), TEXT("D5-21_R1"), -127.44, -109.44, -132};
	case 173:
		return {TEXT("D5-21_R3"), TEXT("post/D5-UpperTerrace"), TEXT("D5-21_R1"), nullptr, -126.44, 50, -19.44};
	default:
		check(Id == 174);
		return {TEXT("D5-22_R2"),
		        TEXT("D5-23_R1"),
		        TEXT("D5-23_R2"),
		        nullptr,
		        -52.24,
		        -134.24,
		        45.76,
		        TEXT("D5-22_R1"),
		        -44.24};
	}
}

struct FSweepingPlace
{
	FVector Offset;
	FTransform Broom;
	double Forward;
	double Upper;
	double Lower;
};

/** Stand beside the wall, shelf or cabinet the broom leans on, facing into the aisle. The pivot is
 * the upper grip, 12 cm below the end of the shaft. The longest twigs touch the finished floor. */
FSweepingPlace ByWall(int32 Id)
{
	switch (Id)
	{
	case 17:
		return {FVector(-42.90, -90.19, 0), FTransform(FRotator(0, -19.44, -5), FVector(16576.92, -16143.21, 3170.76)),
		        22, 13, 13};
	case 19:
		return {FVector(3.63, 64.11, 0), FTransform(FRotator(0, 135.76, -6), FVector(16875.48, -11205.37, 2582.41)), 9,
		        11, 11};
	case 170:
		return {FVector(109.92, 118.32, 0),
		        FTransform(FRotator(0, 70.56, -6), FVector(19093.43, -15415.92, 3092.60), FVector(0.99)), 10, 4, 12};
	case 173:
		return {FVector(15.24, -119.83, 0),
		        FTransform(FRotator(0, 70.56, -5), FVector(16168.53, -15630.81, 3175.68), FVector(1.03)), 14, 5, 5};
	default:
		check(Id == 174);
		return {FVector(95.70, 18.36, 0), FTransform(FRotator(0, 135.76, -7), FVector(17898.62, -12525.76, 2845.71)), 8,
		        6, 6};
	}
}

FMurimMealReach AtTable(int32 Id)
{
	switch (Id)
	{
	case 17:
	{
		// Reach over the mending and keep the brim above the bowls.
		FMurimMealReach Reach{30, 18, -45, -20};
		Reach.Bowl = FVector(-5.5, 2, 6);
		Reach.Sticks = FVector(-0.25, 1.85, 3.05);
		Reach.Arc = 14;
		return Reach;
	}
	case 19:
		return {30, 0, -40};
	case 170:
	{
		FMurimMealReach Reach{39, -6, -40};
		Reach.Bowl = FVector(-6.2, 0, 4.5);
		Reach.UnderBowlCm = 4.0;
		return Reach;
	}
	case 173:
	{
		// Keep the left hand on the lap while sitting close to the apron.
		FMurimMealReach Reach{17, -5, -45};
		Reach.Bowl = FVector(-6, -1.6, 4.5);
		Reach.RestLeft = FVector(-9.9, -6.8, 6);
		Reach.UnderBowlCm = 4.1;
		Reach.OverTable = FVector(-5, -4, 9); // Clear the near edge before sliding the palm under.
		return Reach;
	}
	default:
	{
		check(Id == 174);
		FMurimMealReach Reach{34, 0, -20};
		Reach.Sticks = FVector(1.25, 1.2, 3.1);
		Reach.UnderBowlCm = 2.5;
		return Reach;
	}
	}
}

EMurimResidentFit Handwork(int32 Id)
{
	switch (Id)
	{
	case 19:
		return EMurimResidentFit::Pot;
	case 170:
		return EMurimResidentFit::Silk;
	case 174:
		return EMurimResidentFit::Thread;
	default:
		return EMurimResidentFit::Ordinary;
	}
}

void SetUpGear(AMurimResidentActor& Person, const FFurniture& Home)
{
	// A wall between camera and carrier should not interrupt the hands or the load.
	Person.SetContinuousPose(true);
	Person.PrepareThings();
	Person.KeepThingAt(EMurimResidentThing::Bowl, FTransform(Home.Bowl));
	// A slight tilt rests both handles and the wider part of the shafts on the wood.
	Person.KeepThingAt(EMurimResidentThing::Chopsticks,
	                   FTransform(FRotator(-82.744, Home.StickYaw, -0.361), Home.Sticks));
	const FSweepingPlace Station = ByWall(Home.Id);
	const FTransform Grip = Person.UnbindOf(TEXT("ik_hand_gun"));
	Person.KeepThingAt(EMurimResidentThing::Broom, Station.Broom);
	Person.GetAnim()->FitBroom(Grip.GetRotation(), Station.Forward, Station.Upper, Station.Lower);
	Person.GetAnim()->FitHandwork(Handwork(Home.Id));
	if (!Person.GetMoveFacts().bDoze)
	{
		// Brace on the near edge as the legs swing up, with room for the pad of the finger.
		const FRotator Out(0, Home.BedYaw, 0);
		const double Pad = Home.Id == 174 || Home.Id == 170 ? 1.7 : Home.Id == 173 ? 2.4 : 2.1;
		const double Reach = Home.Id == 170 ? 39.0 : 23.0;
		Person.GetAnim()->FitBed(Home.Bed + Out.RotateVector(FVector(30, Reach, Home.Quilt + Pad)));
	}
	if (Home.Id == 173 && Person.GetResident().Id == 1)
	{
		Person.GetAnim()->FitCrate(Grip);
	}
}

bool EnRoute(EMurimWalkState State)
{
	return State == EMurimWalkState::Walking || State == EMurimWalkState::Waiting;
}
} // namespace MurimEastTerrace

bool UMurimResidentLaneSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	return Super::ShouldCreateSubsystem(Outer) && MurimStartupWorldGuard::ShouldCreateGameWorldSubsystem(Outer);
}

void UMurimResidentLaneSubsystem::Reset()
{
	for (const FResident& Row : Residents)
	{
		if (Row.Person.IsValid())
		{
			// A standing appointment reached under cover may have neither a walk nor a furniture errand.
			const auto& Start = Row.Person->GetResident();
			Row.Person->SetActorLocationAndRotation(FVector(Start.FeetCm.X, Start.FeetCm.Y, Start.FeetCm.Z),
			                                        FRotator(0, Start.YawDeg, 0));
			Row.Person->SetContinuousPose(false);
			if (auto* Anim = Row.Person->GetAnim())
			{
				Anim->SetLaneSeed({});
				Anim->FitMeal({});
				Anim->FitBed(FVector::ZeroVector);
				Anim->FitHandwork(EMurimResidentFit::Ordinary);
			}
		}
	}
	Residents.Reset();
	bOpened = false;
	bPlace = true;
}

void UMurimResidentLaneSubsystem::OnTimeJump()
{
	bPlace = true;
}

const FMurimLaneOrder* UMurimResidentLaneSubsystem::CurrentOrder(int32 ResidentId) const
{
	for (const FResident& Row : Residents)
	{
		if (Row.Routine.ResidentId == ResidentId && Row.Person.IsValid())
		{
			return &Row.Order;
		}
	}
	return nullptr;
}

void UMurimResidentLaneSubsystem::Step(double DeltaSeconds)
{
#if !UE_BUILD_SHIPPING
	if (GIsAutomationTesting && !bTestLane)
	{
		return;
	}
#endif
	const UWorld* World = GetWorld();
	const auto* Mode = World->GetAuthGameMode<AMurimGameMode>();
	const auto* Time = World->GetSubsystem<UMurimTimeWeatherSubsystem>();
	if (Mode && Mode->GetSessionState() == EMurimGameSessionState::LiveCity && Time)
	{
		Run(Time->GetClockModel(), Time->GetWorldSeed(), DeltaSeconds);
	}
}

#if !UE_BUILD_SHIPPING
void UMurimResidentLaneSubsystem::StepForTest(const FMurimClockModel& Clock, uint64 Seed, double DeltaSeconds)
{
	Run(Clock, Seed, DeltaSeconds);
}

bool UMurimResidentLaneSubsystem::IsAtAppointment(int32 ResidentId) const
{
	return Residents.ContainsByPredicate(
	    [ResidentId](const FResident& Row)
	    { return Row.Routine.ResidentId == ResidentId && Row.Stage == EStage::Doing; });
}

bool UMurimResidentLaneSubsystem::HoldsPassageForTest(int32 ResidentId) const
{
	return Residents.ContainsByPredicate(
	    [ResidentId](const FResident& Row) { return Row.Routine.ResidentId == ResidentId && Row.Passage != 0; });
}

const UInstancedStaticMeshComponent* UMurimResidentLaneSubsystem::LinenForTest() const
{
	return Linen.Get();
}
#endif

void UMurimResidentLaneSubsystem::Run(const FMurimClockModel& Clock, uint64 Seed, double DeltaSeconds)
{
	// Pass Time restores the previous pause state. The cut must still finish under the fade.
	if ((Clock.IsPaused() && !bPlace) || !(DeltaSeconds > 0.0) || !FMath::IsFinite(DeltaSeconds))
	{
		return;
	}
	UWorld* World = GetWorld();
	auto* People = World->GetSubsystem<UMurimResidentSubsystem>();
	auto* Moves = World->GetSubsystem<UMurimResidentMoveSubsystem>();
	auto* Travel = World->GetSubsystem<UMurimResidentNavigationSubsystem>();
	auto* Time = World->GetSubsystem<UMurimTimeWeatherSubsystem>();
	if (!People || !People->IsCastReady() || !Moves || !Travel || !Time)
	{
		return;
	}
	FStreet Street{*People, *Moves, *Travel, *Time};
	RunStreet(Street, Clock, Seed, DeltaSeconds);
}

void UMurimResidentLaneSubsystem::RunStreet(FStreet& Street, const FMurimClockModel& Clock, uint64 Seed,
                                            double DeltaSeconds)
{
	if (!bOpened)
	{
		bOpened = true;
		Open(Street, Clock);
		UE_LOG(LogMurimGame, Log, TEXT("[Lane] active=%d"), Street.Cast.CountResidents());
	}
	// The first live frame can precede the next cast tick. Release poses and navigation together.
	Street.Cast.ResumeAfterMenu();
	if (bPlace && !Residents.IsEmpty())
	{
		if (Residents.ContainsByPredicate([](const FResident& Row)
		                                  { return Row.Person.IsValid() && Row.Person->IsHeld(); }))
		{
			return;
		}
	}
	for (FResident& Row : Residents)
	{
		if (!Row.Person.IsValid() || Row.Person->IsHeld())
		{
			continue;
		}
		if (bPlace || Clock.GetTotalTicks() >= Row.NextTick)
		{
			SetOrder(Street, Row, Clock, Seed);
		}
		Row.SecondsLeft = (double(Row.NextTick - Clock.GetTotalTicks()) - Clock.GetSubTickAlpha()) *
		                  Clock.GetConfig().BaseTickSeconds;
		if (!bPlace)
		{
			StepResident(Street, Row, FMath::Min(DeltaSeconds, 0.25));
		}
	}
	if (bPlace)
	{
		PlaceStreet(Street);
		bPlace = false;
	}
}

void UMurimResidentLaneSubsystem::Open(FStreet& Street, const FMurimClockModel& Clock)
{
	using namespace MurimEastTerrace;
#if !UE_BUILD_SHIPPING
	if (FParse::Param(FCommandLine::Get(), TEXT("MurimNoLane")))
	{
		return;
	}
#endif
	const FMurimFootpaths* Paths = Street.Travel.GetFootpaths();
	TArray<FMurimResidentRoutine> Routines;
	if (!Paths || !FMurimRoutineData::Load(Routines, Clock.GetConfig()))
	{
		return;
	}
	for (int32 Index = 0; Index < UE_ARRAY_COUNT(Homes); ++Index)
	{
		const FFurniture& Home = Homes[Index];
		const auto* Routine =
		    Routines.FindByPredicate([&Home](const FMurimResidentRoutine& R) { return R.ResidentId == Home.Id; });
		if (!Routine || Routine->Places[static_cast<int32>(EMurimDayPart::Night)][0] != Home.BedId ||
		    !Paths->GetPlaces().Contains(Home.Bedroom) || !Paths->GetPlaces().Contains(Home.DiningRoom))
		{
			UE_LOG(LogMurimGame, Warning, TEXT("[Lane] skipped %d without a matching day and bed"), Home.Id);
			continue;
		}
		FResident Row;
		Row.House = Index;
		Row.Routine = *Routine;
		if (BindStops(Row, Street.Cast, *Paths))
		{
			SetUpGear(*Row.Person, Home);
			Residents.Add(MoveTemp(Row));
		}
	}
	MakeBeds();
}

bool UMurimResidentLaneSubsystem::BindStops(FResident& Row, UMurimResidentSubsystem& Cast, const FMurimFootpaths& Paths)
{
	using namespace MurimEastTerrace;
	const FFurniture& Home = Homes[Row.House];
	Row.Stops[static_cast<int32>(EPlace::Bed)] = {Home.ByBed, Home.BedYaw};
	Row.Stops[static_cast<int32>(EPlace::Table)] = {Home.BySeat, Home.SeatYaw};
	const auto Bind = [&Row, &Paths](EPlace Place, const TCHAR* Name, double Yaw)
	{
		if (!Name)
		{
			return true; // Unused stop, or a post supplied by the standing cast.
		}
		const int32* Point = Paths.GetPlaces().Find(Name);
		if (!Point)
		{
			return false;
		}
		Row.Stops[static_cast<int32>(Place)] = {Paths.GetPoints()[*Point], Yaw};
		return true;
	};
	const FJob JobHere = Job(Home.Id);
	if (!Bind(EPlace::Home, JobHere.Home, JobHere.HomeYaw) || !Bind(EPlace::Stock, JobHere.Stock, JobHere.StockYaw) ||
	    !Bind(EPlace::Visit, JobHere.Visit, JobHere.PostYaw) || !Bind(EPlace::Post, JobHere.Post, JobHere.PostYaw) ||
	    !Bind(EPlace::Porch, JobHere.Porch, JobHere.PorchYaw))
	{
		UE_LOG(LogMurimGame, Warning, TEXT("[Lane] missing place for %d"), Home.Id);
		return false;
	}
	Row.Stops[static_cast<int32>(EPlace::Home)].Feet += ByWall(Home.Id).Offset;
	if (Home.Id == 170)
	{
		// The grower delivers beside the tray. Keep the buyer at the other end of the same porch.
		Row.Stops[static_cast<int32>(EPlace::Stock)].Feet += FVector(55, 130, 0);
	}
	auto* Person = Cast.FindResident(Home.Id);
	FStop& Post = Row.Stops[static_cast<int32>(EPlace::Post)];
	if (Home.Id == 173)
	{
		// Flat paving beside the public marker. Leave 156 cm between workers for arms, hat and baskets.
		Post.Feet += FVector(70, -50, 0.75);
	}
	if (!Person && JobHere.Post)
	{
		Person = Cast.AddResident(Home.Id, Post.Feet, Post.Yaw);
	}
	if (!Person || !Person->GetAnim())
	{
		return false;
	}
	if (!JobHere.Post)
	{
		const FMurimResidentSpec& Stand = Person->GetResident();
		Post = {FVector(Stand.FeetCm.X, Stand.FeetCm.Y, Stand.FeetCm.Z), Stand.YawDeg};
	}
	Row.Person = Person;
	return true;
}

/** The plank's loose quilt slopes down by 11 cm towards the shoulders. Keep a folded flax pad and a wrapped
 * bolster on the four long beds all day. They use the city's existing cloth, with no new collision or level edit. */
void UMurimResidentLaneSubsystem::MakeBeds()
{
	if (Linen.IsValid() || Residents.IsEmpty())
	{
		return;
	}
	UStaticMesh* Flax = LoadObject<UStaticMesh>(
	    nullptr, TEXT("/Game/Shuangjin/Meshes/Trade/SM_Cloth_Folded_Flax.SM_Cloth_Folded_Flax"));
	if (!Flax)
	{
		UE_LOG(LogMurimGame, Warning, TEXT("[Lane] No folded flax for the plank beds"));
		return;
	}
	FActorSpawnParameters Spawn;
	Spawn.ObjectFlags |= RF_Transient;
	AActor* Beds = GetWorld()->SpawnActor<AActor>(Spawn);
	if (!Beds)
	{
		return;
	}
	auto* Covers = NewObject<UInstancedStaticMeshComponent>(Beds, NAME_None, RF_Transient);
	Covers->SetStaticMesh(Flax);
	Covers->SetCanEverAffectNavigation(false);
	Covers->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Covers->SetMobility(EComponentMobility::Static);
	Beds->SetRootComponent(Covers);
	for (const FResident& Row : Residents)
	{
		const auto& Home = MurimEastTerrace::Homes[Row.House];
		if (Home.Pillow <= 0.0)
		{
			continue;
		}
		const FRotator Rail(0, Home.BedYaw - 90.0, 0);
		const FVector Sheet = Home.Bed + Rail.RotateVector(FVector(11.5, 1.0, 46.0));
		const FVector Pillow = Home.Bed + Rail.RotateVector(FVector(-82.0, 0, 47.0));
		// The top fold is 14.7 cm high at the centre. Leave both ends inside the timber rails.
		Covers->AddInstance(FTransform(Rail, Sheet, FVector(4.33, 3.12, (Home.Quilt - 46) / 14.7)));
		Covers->AddInstance(
		    FTransform(FRotator(0, Home.BedYaw, 0), Pillow, FVector(1.34, 0.74, (Home.Pillow - 47) / 14.7)));
	}
	Covers->RegisterComponent();
	Linen = Covers;
}

void UMurimResidentLaneSubsystem::SetOrder(FStreet& Street, FResident& Row, const FMurimClockModel& Clock, uint64 Seed)
{
	const FMurimLaneOrder Next = MurimResidentLane::At(Seed, Row.Routine, Clock);
	Row.NextTick = Clock.GetTotalTicks() + Next.TicksLeft;
	// Do not get out of bed at midnight, or make a second trip when already bound for this job.
	if (Next.Place != Row.Order.Place || Next.Task != Row.Order.Task)
	{
		if (!bPlace && Row.Stage == EStage::Walking && Next.Place != Row.Order.Place &&
		    MurimEastTerrace::EnRoute(Street.Travel.GetState(Row.Person.Get())))
		{
			// Stop releases an unused door but finishes a committed crossing before turning back.
			Street.Travel.Stop(Row.Person.Get());
		}
		Row.Stage = EStage::Leaving;
		Row.Delay = 0.0;
		Row.Batch = 0;
		Row.bPlaying = false;
		Row.bWarned = false;
	}
	Row.Order = Next;
	Row.Person->GetAnim()->SetLaneSeed(Next.Seed);
}

UMurimResidentLaneSubsystem::FMoving UMurimResidentLaneSubsystem::ReserveStops()
{
	// Settle a swap together. Nobody gives up a seat, a load or a way out until their new place is clear.
	constexpr int32 Count = UE_ARRAY_COUNT(MurimEastTerrace::Homes);
	FMoving Moving;
	for (FResident& Row : Residents)
	{
		if (Row.Person.IsValid())
		{
			Moving.Add(&Row);
		}
	}
	// A blocked person stays put. Count their body again, including anyone that blocks in turn.
	int32 Previous = 0;
	while (Moving.Num() != Previous)
	{
		Previous = Moving.Num();
		FMurimFooting Space(*GetWorld());
		for (const FResident* Row : Moving)
		{
			Space.IgnoreVacating(*Row->Person);
		}
		TArray<FVector, TInlineAllocator<Count>> Reserved;
		Moving.RemoveAll(
		    [&](const FResident* Row)
		    {
			    const FVector& Feet = Row->Goal().Feet;
			    const auto Overlaps = [&Feet](const FVector& Other)
			    {
				    return FMath::Abs(Feet.Z - Other.Z) < 2 * FMurimFooting::HalfHeightCm &&
				           FVector::DistSquared2D(Feet, Other) < FMath::Square(2 * FMurimFooting::RadiusCm);
			    };
			    if (Reserved.ContainsByPredicate(Overlaps) || !Space.CanStand(Feet))
			    {
				    return true;
			    }
			    Reserved.Add(Feet);
			    return false;
		    });
	}
	return Moving;
}

void UMurimResidentLaneSubsystem::PlaceStreet(FStreet& Street)
{
	const FMoving Moving = ReserveStops();
	for (FResident& Row : Residents)
	{
		auto* Person = Row.Person.Get();
		if (!Person)
		{
			continue;
		}
		if (!Moving.Contains(&Row))
		{
			// A new route cannot start in a doorway. Finish a committed crossing with its hold
			// and passage intact, then approach the blocked stop on foot when it clears.
			Street.Travel.Stop(Person);
			if (Row.Stage == EStage::Walking)
			{
				Row.Stage = EStage::Leaving;
			}
			continue;
		}
		Street.Travel.ForgetWalk(*Person);
		Row.Passage = 0;
		Street.Moves.Forget(*Person);
		const FStop& Goal = Row.Goal();
		Person->SetActorLocationAndRotation(Goal.Feet, FRotator(0.0, Goal.Yaw, 0.0), false, nullptr,
		                                    ETeleportType::TeleportPhysics);
		Person->ReadShelter(&Street.Time);
	}
	for (FResident* Row : Moving)
	{
		Settle(Street, *Row);
	}
}

void UMurimResidentLaneSubsystem::Settle(FStreet& Street, FResident& Row)
{
	AMurimResidentActor& Person = *Row.Person;
	Row.Delay = 0.0;
	Row.Batch = 0;
	Row.bPlaying = false;
	Row.bWarned = false;
	Row.Stage = EStage::Arranging;
	// Pass only the local arrival clips, never a walk, door or another person's time. A blocked seat waits in
	// the ordinary state machine. In particular the person waking at dawn was already asleep under the fade.
	for (int32 StepIndex = 0; StepIndex < 200 && Row.Stage != EStage::Doing && !Row.bWarned; ++StepIndex)
	{
		StepResident(Street, Row, 0.1);
		Street.Moves.StepOne(Person, 0.1);
	}
	// A lying or seated loop must already have replaced the previous pose on the first uncovered frame.
	if (Row.Stage == EStage::Doing)
	{
		// The local transition may have sampled a crouch to set down the load. Put both feet
		// under the final seated or standing pose before the first uncovered frame.
		Person.GetAnim()->PlantAtDestination();
		Person.GetMesh()->TickAnimation(1.25f, false);
		Person.GetMesh()->RefreshBoneTransforms();
	}
	Person.GetMesh()->ClearMotionVector();
}

void UMurimResidentLaneSubsystem::Retry(FResident& Row, const TCHAR* What)
{
	if (!Row.bWarned)
	{
		const FVector Feet = Row.Person->GetActorLocation();
		UE_LOG(LogMurimGame, Verbose, TEXT("[Lane] %d waits to %s at %s for %s"), Row.Routine.ResidentId, What,
		       *Feet.ToString(), *Row.Goal().Feet.ToString());
		Row.bWarned = true;
	}
	Row.Delay = 1.0 + (Row.Routine.ResidentId % 5) * 0.15;
}

int32 UMurimResidentLaneSubsystem::PassageOf(const FResident& Walker)
{
	// Only the long crossings share a single-file stretch. Moving about one's own home cannot occupy it.
	const FVector Here = Walker.Person->GetActorLocation();
	const FVector& There = Walker.Goal().Feet;
	if (Walker.Routine.ResidentId == 19 || Walker.Routine.ResidentId == 174)
	{
		// Lower steps between the drier's porch and the mender's.
		return (Here.Y < -12200) != (There.Y < -12200) ? 1 : 0;
	}
	// The orchard house and the stall share the upper stair.
	return (Here.X < 17100) != (There.X < 17100) ? 2 : 0;
}

bool UMurimResidentLaneSubsystem::HasPassage(const FResident& Row) const
{
	const int32 Passage = PassageOf(Row);
	if (!Passage)
	{
		return true;
	}
	for (const FResident& Other : Residents)
	{
		if (&Other != &Row && Other.Person.IsValid() && Other.Passage == Passage)
		{
			return false;
		}
	}
	return true;
}

void UMurimResidentLaneSubsystem::StepResident(FStreet& Street, FResident& Row, double DeltaSeconds)
{
	using namespace MurimEastTerrace;
	AMurimResidentActor* Person = Row.Person.Get();
	const FMurimResidentMoveModel& Body = Person->GetMoves();
	if (Row.Delay > 0.0)
	{
		Row.Delay -= DeltaSeconds;
		return;
	}
	const EMurimWalkState State = Street.Travel.GetState(Person);
	if (EnRoute(State) || Body.IsBusy())
	{
		return;
	}
	// A new order can leave the walker partway up the steps, still on the home side.
	// Keep that passage through retries while the return destination is occupied.
	if (State != EMurimWalkState::Idle || Row.Stage != EStage::Leaving)
	{
		Row.Passage = 0;
	}
	switch (Row.Stage)
	{
	case EStage::Leaving:
		Leave(Street, Row);
		break;
	case EStage::Walking:
		if (State != EMurimWalkState::Arrived)
		{
			Row.Stage = EStage::Leaving;
			Retry(Row, TEXT("finish walk"));
			return;
		}
		Row.Stage = EStage::Turning;
		[[fallthrough]];
	case EStage::Turning:
		if (Street.Moves.FaceYaw(Person, Row.Goal().Yaw))
		{
			Row.Stage = EStage::Arranging;
			Row.SettleSec = 0.0;
		}
		else
		{
			Retry(Row, TEXT("turn"));
		}
		break;
	case EStage::Arranging:
		Arrange(Street, Row, DeltaSeconds);
		break;
	case EStage::Settling:
		FinishSeat(Street, Row);
		break;
	case EStage::Doing:
		Act(Street, Row);
		break;
	}
}

/** Let the last turning step land before bending down. Allow for an uneven sill
 * where the feet may keep making small adjustments even after the walk is over. */
void UMurimResidentLaneSubsystem::Arrange(FStreet& Street, FResident& Row, double DeltaSeconds)
{
	auto* Person = Row.Person.Get();
	if (Street.Moves.IsOnTheMove(Person))
	{
		return;
	}
	const auto* Anim = Person->GetAnim();
	if (!bPlace && Row.SettleSec < 0.45 && Anim->IsPosed() && !Anim->GetPlayer().GetSteps().IsSettled())
	{
		Row.SettleSec += DeltaSeconds;
		return;
	}
	Arrive(Street, Row);
}

void UMurimResidentLaneSubsystem::FinishSeat(FStreet& Street, FResident& Row)
{
	using namespace MurimEastTerrace;
	AMurimResidentActor* Person = Row.Person.Get();
	const EMove Move = Person->GetMoves().GetMove();
	if (Move == EMove::Sleep || Move == EMove::Sit)
	{
		if (Move == EMove::Sit)
		{
			Person->GetAnim()->SetMealTurn(Homes[Row.House].MealTurn);
			// Finish turning before reaching. At a shared table, each diner takes a moment of their own.
			Row.Delay = 1.0 + 0.85 * FMurimRng(Row.Order.Seed).NextDouble01();
		}
		Row.Stage = EStage::Doing;
	}
	else if (!Street.Moves.IsOnTheMove(Person))
	{
		Row.Stage = EStage::Arranging;
		Retry(Row, TEXT("settle"));
	}
}

void UMurimResidentLaneSubsystem::Leave(FStreet& Street, FResident& Row)
{
	using namespace MurimEastTerrace;
	AMurimResidentActor* Person = Row.Person.Get();
	const FMurimResidentMoveModel& Body = Person->GetMoves();
	if (Body.GetPosture() != EMurimResidentPosture::Standing)
	{
		Person->GetAnim()->SetMealTurn(0);
		if (!Street.Moves.GetUp(Person))
		{
			Retry(Row, TEXT("get up"));
		}
		return;
	}
	if (Street.Moves.IsOnTheMove(Person))
	{
		return;
	}
	Person->Rest();
	if (Body.HasThingsOff())
	{
		// The approach, not the middle of the stool, is where the load was set down.
		Person->SetLeavesThings(true);
		if (!Street.Moves.PutOn(Person) && !Street.Travel.WalkTo(Person, Person->GetThingsPlaceCm()))
		{
			Retry(Row, TEXT("collect load"));
		}
		return;
	}
	Person->SetLeavesThings(false);
	if (FVector::DistSquared(Person->GetActorLocation(), Row.Goal().Feet) <= 9.0)
	{
		Row.Stage = EStage::Turning;
		return;
	}
	if (!HasPassage(Row))
	{
		return;
	}
	Street.Moves.SetGait(Person, Person->HasOwnLoad() ? EMove::Loaded : EMove::Walk);
	if (Street.Travel.WalkTo(Person, Row.Goal().Feet))
	{
		Row.Stage = EStage::Walking;
		if (!Row.Passage)
		{
			Row.Passage = PassageOf(Row);
		}
	}
	else
	{
		Retry(Row, TEXT("set off"));
	}
}

void UMurimResidentLaneSubsystem::Arrive(FStreet& Street, FResident& Row)
{
	using namespace MurimEastTerrace;
	AMurimResidentActor* Person = Row.Person.Get();
	const ETask Task = Row.Order.Task;
	if (Task != ETask::Work && Task != ETask::Rest && !Person->GetMoves().HasThingsOff())
	{
		if (Street.Moves.TakeOff(Person))
		{
			Person->SetLeavesThings(true);
			Street.Moves.SetGait(Person, EMove::Walk);
		}
		else
		{
			Retry(Row, TEXT("set things down"));
		}
		return;
	}
	if (Task == ETask::Eat || Task == ETask::Sleep)
	{
		const FFurniture& Home = Homes[Row.House];
		const bool bBed = Task == ETask::Sleep;
		Person->GetAnim()->FitMeal(bBed ? FMurimMealReach{} : AtTable(Home.Id));
		const FTransform At(FRotator(0.0, Row.Goal().Yaw, 0.0), bBed ? Home.Bed : Home.Seat);
		if (bBed ? Street.Moves.LieAt(Person, At, Home.Quilt, 50.0, Home.Footward)
		         : Street.Moves.SitAt(Person, At, Home.SeatTop))
		{
			Row.Stage = EStage::Settling;
		}
		else
		{
			Retry(Row, TEXT("use furniture"));
		}
		return;
	}
	Row.Stage = EStage::Doing;
}

void UMurimResidentLaneSubsystem::Act(FStreet& Street, FResident& Row)
{
	using namespace MurimEastTerrace;
	if (Row.Batch == INDEX_NONE)
	{
		return;
	}
	AMurimResidentActor* Person = Row.Person.Get();
	const auto Batch = MurimResidentLane::Batch(Row.Order, Row.Batch);
	if (Batch.Cycles == 0)
	{
		Row.Batch = INDEX_NONE;
		return;
	}
	if (Row.bPlaying)
	{
		const auto& Body = Person->GetMoves();
		const double Left = Row.BatchSec - Body.GetSeconds();
		if (Row.Order.Task == ETask::Eat || Row.Order.Task == ETask::Sweep)
		{
			const double Edge = FMath::Min3(Body.GetSeconds(), Left, Row.SecondsLeft);
			Person->GetAnim()->SetHandoffTime(Edge);
		}
		if (Left <= 0.0)
		{
			Person->Rest();
			Row.Delay = Batch.PauseSec;
			++Row.Batch;
			Row.bPlaying = false;
		}
		return;
	}
	StartBatch(Street, Row, Batch.Cycles);
}

void UMurimResidentLaneSubsystem::StartBatch(FStreet& Street, FResident& Row, int32 Cycles)
{
	using namespace MurimEastTerrace;
	AMurimResidentActor* Person = Row.Person.Get();
	Person->GetAnim()->SetLaneSeed(FMurimRng(Row.Order.Seed ^ static_cast<uint64>(Row.Batch)).NextUInt64());
	switch (Row.Order.Task)
	{
	case ETask::Work:
	{
		// Put down the work at the end of a gesture. Leave time to settle before setting off again.
		const double Length = Person->GetAnim()->GetLengthSec(EMove::Work);
		while (Cycles > 0 && Cycles * Length + 0.35 > Row.SecondsLeft)
		{
			--Cycles;
		}
		if (!Cycles)
		{
			Row.Batch = INDEX_NONE;
			return;
		}
		Row.bPlaying = Street.Moves.Work(Person);
		break;
	}
	case ETask::Sweep:
		Row.bPlaying = Street.Moves.Sweep(Person);
		break;
	case ETask::Eat:
		Row.bPlaying = Street.Moves.Eat(Person);
		break;
	default:
		break;
	}
	if (Row.bPlaying)
	{
		Row.BatchSec = Cycles * Person->GetAnim()->GetLengthSec(Person->GetMoves().GetClip());
	}
	else
	{
		Retry(Row, TEXT("start activity"));
	}
}
