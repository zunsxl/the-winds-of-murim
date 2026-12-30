#include "Residents/MurimResidentNavigationSubsystem.h"
#include "../Core/MurimStartupWorldGuard.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/World.h"
#include "Residents/MurimFooting.h"
#include "Residents/MurimFootpathData.h"
#include "Residents/MurimResidentActor.h"
#include "Residents/MurimResidentAnimInstance.h"
#include "Residents/MurimResidentSubsystem.h"
#include "World/MurimDoorActor.h"
#include "World/MurimDoorRegistrySubsystem.h"

namespace MurimNavigation
{
constexpr double JoinRadiusCm = 500.0;
constexpr double FootToleranceCm = 3.0;
constexpr double MaxTurnDeg = 240.0;
constexpr double WaitLimitSec = 2.0;
constexpr int32 MaxDetours = 4;

bool AtPoint(const FVector& Feet, const FVector& Point)
{
	return FVector::DistSquared2D(Feet, Point) < 0.01 && FMath::Abs(Feet.Z - Point.Z) <= FootToleranceCm;
}

/** No direct join through an opening, including one the hero has already opened. */
bool MeetsDoor(const FVector& A, const FVector& B, const AMurimDoorActor& Door)
{
	const FTransform& Transform = Door.GetActorTransform();
	const FVector P = Transform.InverseTransformPosition(A);
	const FVector Q = Transform.InverseTransformPosition(B);
	if (FMath::Min(P.Z, Q.Z) > 230.0 || FMath::Max(P.Z, Q.Z) < -160.0 || FMath::Min(P.Y, Q.Y) > 40.0 ||
	    FMath::Max(P.Y, Q.Y) < -40.0)
	{
		return false;
	}
	const double Width = Door.GetClearOpeningCm();
	const double Left = Door.GetDoorVariant() == EMurimDoorVariant::SlidingLattice ? -0.5 * Width : 0.0;
	FVector Foot, Threshold;
	FMath::SegmentDistToSegmentSafe(FVector(P.X, P.Y, 0), FVector(Q.X, Q.Y, 0), FVector(Left, 0, 0),
	                                FVector(Left + Width, 0, 0), Foot, Threshold);
	return FVector::DistSquared(Foot, Threshold) < 40.0 * 40.0;
}

struct FPassingPoints
{
	FVector First;
	FVector Second;
};

bool CanWalkVia(const FMurimFootpaths& Paths, const FMurimFooting& Probe, const FVector& From, FVector& Via,
                const FVector& To)
{
	return !AtPoint(From, Via) && !AtPoint(Via, To) && Probe.FloorAt(Via, Via.Z) && Paths.AllowsWalk(From, Via) &&
	       Paths.AllowsWalk(Via, To) && Probe.Measure(From, Via) && Probe.Measure(Via, To);
}

bool RoomToPass(FVector Point, FVector Other, const FVector& Opposite)
{
	Point.Z = Other.Z = Opposite.Z;
	return FMath::PointDistToSegmentSquared(Point, Other, Opposite) >
	       FMath::Square(2.0 * FMurimFooting::RadiusCm + 1.0);
}

/** Find room on either landing for a walker to step aside and the other to walk past.
 *  A narrow threshold itself only needs to admit one person. Probe ignores the partner
 *  for this joint plan. Each actual step still sweeps against both bodies.
 */
TOptional<FPassingPoints> FindPassingPoints(const FMurimFootpaths& Paths, const FMurimFooting& Probe,
                                            const AMurimDoorActor& Door, const FVector& A, const FVector& B)
{
	const FVector Across = Door.GetActorForwardVector();
	const double Offset =
	    Door.GetDoorVariant() == EMurimDoorVariant::SlidingLattice ? 0.0 : Door.GetClearOpeningCm() * 0.5;
	const FVector Centre = Door.GetActorLocation() + Across * Offset;
	const double Sign = FMath::Sign(FVector::DotProduct(B - A, Door.GetActorRightVector()));
	const FVector Forward = Door.GetActorRightVector() * Sign;
	const FVector Side = Across * Sign * (FMurimFooting::RadiusCm + 4.0);
	// Try both landings before moving farther back. A channel down the middle of a
	// broad doorway (the shrine) can leave both passing places on the same side.
	const double Bias = FMath::Max(0., Door.GetClearOpeningCm() * 0.5 - (2.0 * FMurimFooting::RadiusCm + 4.0));
	const FVector2D Options[] = {{0., 0.}, {20., 0.}, {-12., 0.}, {40., 0.}, {0., Bias}, {0., -Bias}};
	for (const FVector2D& Option : Options)
	{
		for (bool bHere : {true, false})
		{
			const FVector Landing = bHere ? A : B;
			const FVector Middle = Landing + Across * FVector::DotProduct(Centre - Landing, Across) +
			                       Forward * (bHere ? -Option.X : Option.X) + Across * Option.Y;
			FPassingPoints Via{Middle + Side, Middle - Side};
			const FVector& Opposite = bHere ? B : A;
			if (RoomToPass(Via.First, Via.Second, Opposite) && RoomToPass(Via.Second, Via.First, Opposite) &&
			    CanWalkVia(Paths, Probe, A, Via.First, B) && CanWalkVia(Paths, Probe, B, Via.Second, A))
			{
				return Via;
			}
		}
	}
	return {};
}

bool FaceNextStep(AMurimResidentActor& Walker, const FVector& Heading, double Seconds, FRotator& Facing)
{
	const double Yaw = Walker.GetActorRotation().Yaw;
	const double Change = FMath::FindDeltaAngleDegrees(Yaw, Heading.Rotation().Yaw);
	const double Turn = FMath::Clamp(Change, -MaxTurnDeg * Seconds, MaxTurnDeg * Seconds);
	Facing = FRotator(0.0, Yaw + Turn, 0.0);
	if (FMath::Abs(Change - Turn) > 30.0)
	{
		Walker.SetActorRotation(Facing);
		Walker.SetWalkingSpeed(0.0);
		return false;
	}
	return true;
}

} // namespace MurimNavigation

bool UMurimResidentNavigationSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	return Super::ShouldCreateSubsystem(Outer) && MurimStartupWorldGuard::ShouldCreateGameWorldSubsystem(Outer);
}

TStatId UMurimResidentNavigationSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMurimResidentNavigationSubsystem, STATGROUP_Tickables);
}

void UMurimResidentNavigationSubsystem::Deinitialize()
{
	Walks.Reset();
	Footpaths = FMurimFootpaths{};
	Super::Deinitialize();
}

const FMurimFootpaths* UMurimResidentNavigationSubsystem::GetFootpaths()
{
	if (!bTriedLoading)
	{
		if (!GetWorld() ||
		    UWorld::RemovePIEPrefix(GetWorld()->GetOutermost()->GetName()) != MurimAssetPaths::CrossingsMap)
		{
			return nullptr;
		}
		bTriedLoading = true;
		FMurimFootpathData::Load(Footpaths);
	}
	return Footpaths.GetPoints().IsEmpty() ? nullptr : &Footpaths;
}

bool UMurimResidentNavigationSubsystem::CanStart(const AMurimResidentActor* Walker) const
{
	if (!IsValid(Walker) || Walker->GetWorld() != GetWorld() || Walker->GetWalkCycleCm() <= 0.0)
	{
		return false;
	}
	const AMurimGameMode* Mode = GetWorld()->GetAuthGameMode<AMurimGameMode>();
	return Mode && Mode->GetSessionState() == EMurimGameSessionState::LiveCity;
}

int32 UMurimResidentNavigationSubsystem::FindJoin(const FMurimFooting& Footing, const FVector& Feet,
                                                  bool bDeparting) const
{
	using namespace MurimNavigation;
	TArray<int32> Nearby;
	Footpaths.Nearby(Feet, JoinRadiusCm, Nearby);
	if (Nearby.IsEmpty())
	{
		return INDEX_NONE;
	}
	if (AtPoint(Feet, Footpaths.GetPoints()[Nearby[0]]))
	{
		return Nearby[0];
	}
	const auto* Registry = GetWorld()->GetSubsystem<UMurimDoorRegistrySubsystem>();
	if (!Registry)
	{
		return INDEX_NONE;
	}
	const auto Doors = Registry->GetRegisteredDoors();
	for (const int32 Point : Nearby)
	{
		const FVector& Target = Footpaths.GetPoints()[Point];
		if (!Footpaths.AllowsWalk(Feet, Target) ||
		    Doors.ContainsByPredicate([&](const AMurimDoorActor* Door)
		                              { return Door && MeetsDoor(Feet, Target, *Door); }))
		{
			continue;
		}
		if (bDeparting ? Footing.Measure(Feet, Target) : Footing.Measure(Target, Feet))
		{
			return Point;
		}
	}
	return INDEX_NONE;
}

bool UMurimResidentNavigationSubsystem::WalkToPlace(AMurimResidentActor* Walker, const FString& Place)
{
	if (!CanStart(Walker) || !GetFootpaths())
	{
		return false;
	}
	const auto& Places = Footpaths.GetPlaces();
	const FSetElementId Id = Places.FindId(Place);
	// FString keys normally compare without case. Orders use the exact spelling in the city tables.
	if (!Id.IsValidId() || !Places.Get(Id).Key.Equals(Place, ESearchCase::CaseSensitive))
	{
		return false;
	}
	const int32 Goal = Places.Get(Id).Value;
	return Request(*Walker, Goal, Footpaths.GetPoints()[Goal]);
}

bool UMurimResidentNavigationSubsystem::WalkTo(AMurimResidentActor* Walker, const FVector& FeetCm)
{
	if (!CanStart(Walker) || FeetCm.ContainsNaN() || !GetFootpaths())
	{
		return false;
	}
	const FMurimFooting Footing(*Walker, Footpaths);
	FVector Goal = FeetCm;
	if (!Footing.FloorAt(FeetCm, Goal.Z) || !Footing.CanStand(Goal) || !Footpaths.AllowsWalk(Goal, Goal))
	{
		return false;
	}
	const int32 Point = FindJoin(Footing, Goal, false);
	return Point != INDEX_NONE && Request(*Walker, Point, Goal);
}

bool UMurimResidentNavigationSubsystem::Plan(const FMurimFooting& Footing, const FVector& Start, FWalk& Walk) const
{
	int32 From = FindJoin(Footing, Start, true);
	TArray<int32> Links;
	if (!Footpaths.FindPath(From, Walk.GoalPoint, Links, Walk.Blocked))
	{
		return false;
	}
	Walk.Legs.Reset();
	Walk.Surface.Reset();
	Walk.DistanceCm = 0.0;
	Walk.Next = 0;
	Walk.WaitSec = 0.0;
	Walk.State = EMurimWalkState::Walking;
	if (!MurimNavigation::AtPoint(Start, Footpaths.GetPoints()[From]))
	{
		Walk.Legs.Add({Footpaths.GetPoints()[From]});
	}
	for (int32 Link : Links)
	{
		From = Footpaths.GetLinks()[Link].Other(From);
		Walk.Legs.Add({Footpaths.GetPoints()[From], Link});
	}
	if (!MurimNavigation::AtPoint(Walk.Destination, Footpaths.GetPoints()[From]))
	{
		Walk.Legs.Add({Walk.Destination});
	}
	return true;
}

bool UMurimResidentNavigationSubsystem::Request(AMurimResidentActor& Walker, int32 Goal, const FVector& Destination)
{
	FWalk* Current = Walks.Find(&Walker);
	const bool bFinishCrossing = Current && Current->bCrossing;
	const FVector Start = bFinishCrossing ? Current->Legs[Current->Next].To : Walker.GetActorLocation();
	FWalk NewWalk;
	NewWalk.GoalPoint = Goal;
	NewWalk.Destination = Destination;
	if (!Plan(FMurimFooting(Walker, Footpaths), Start, NewWalk))
	{
		return false;
	}
	if (bFinishCrossing)
	{
		NewWalk.Legs.Insert(Current->Legs[Current->Next], 0);
		NewWalk.Door = Current->Door;
		NewWalk.Surface = MoveTemp(Current->Surface);
		NewWalk.Passing = MoveTemp(Current->Passing);
		NewWalk.DistanceCm = Current->DistanceCm;
		NewWalk.bCrossing = true;
	}
	else if (Current)
	{
		// An accepted replacement while the door is opening cancels the unused hold.
		ReleaseDoor(Walker, *Current);
	}
	FWalk& Walk = Walks.Add(&Walker, MoveTemp(NewWalk));
	if (Walk.Legs.IsEmpty())
	{
		Finish(Walker, Walk, EMurimWalkState::Arrived);
	}
	return true;
}

EMurimWalkState UMurimResidentNavigationSubsystem::GetState(AMurimResidentActor* Walker) const
{
	const FWalk* Walk = Walks.Find(Walker);
	return Walk ? Walk->State : EMurimWalkState::Idle;
}

void UMurimResidentNavigationSubsystem::Stop(AMurimResidentActor* Walker)
{
	FWalk* Walk = Walks.Find(Walker);
	if (Walk && IsValid(Walker))
	{
		if (Walk->bCrossing)
		{
			Walk->bStopWhenClear = true;
		}
		else
		{
			Finish(*Walker, *Walk, EMurimWalkState::Idle);
		}
	}
}

void UMurimResidentNavigationSubsystem::ReleaseDoor(AMurimResidentActor& Walker, FWalk& Walk)
{
	if (AMurimDoorActor* Door = Walk.Door.Get())
	{
		Door->EndPassage(&Walker);
	}
	Walk.Surface.Reset();
	Walk.DistanceCm = 0.0;
	Walk.Door.Reset();
	Walk.Passing.Reset();
	Walk.LastOpenAmount = 0.0;
	Walk.bCrossing = false;
}

void UMurimResidentNavigationSubsystem::Finish(AMurimResidentActor& Walker, FWalk& Walk, EMurimWalkState State)
{
	ReleaseDoor(Walker, Walk);
	Walk.State = State;
	Walk.Legs.Reset();
	Walker.SetWalkingSpeed(0.0);
	Walker.ReadShelter(GetWorld()->GetSubsystem<UMurimTimeWeatherSubsystem>());
}

void UMurimResidentNavigationSubsystem::ResetWalks()
{
	for (auto& Pair : Walks)
	{
		if (AMurimResidentActor* Walker = Pair.Key.Get())
		{
			const FMurimResidentSpec& Home = Walker->GetResident();
			const FVector Start(Home.FeetCm.X, Home.FeetCm.Y, Home.FeetCm.Z);
			Walker->SetActorLocationAndRotation(Start, FRotator(0.0, Home.YawDeg, 0.0));
			if (UMurimResidentAnimInstance* Anim = Walker->GetAnim())
			{
				Anim->ResetWalk();
			}
			Finish(*Walker, Pair.Value, EMurimWalkState::Idle);
		}
	}
	Walks.Reset();
	if (UMurimResidentSubsystem* People = GetWorld()->GetSubsystem<UMurimResidentSubsystem>())
	{
		People->ResetLooks();
	}
}

bool UMurimResidentNavigationSubsystem::ClearPassage(AMurimResidentActor& Walker, FWalk& Walk,
                                                     const FMurimFooting& Footing) const
{
	using namespace MurimNavigation;
	const FLeg Leg = Walk.Legs[Walk.Next];
	const auto& Link = Footpaths.GetLinks()[Leg.Link];
	const auto& Points = Footpaths.GetPoints();
	const FVector Back = AtPoint(Leg.To, Points[Link.A]) ? Points[Link.B] : Points[Link.A];
	const FVector Feet = Walker.GetActorLocation();
	if (AtPoint(Feet, Back))
	{
		return false; // Still safe on the approach.
	}
	if ((!Link.bCartCrossing && !Footpaths.AllowsWalk(Feet, Back)) || !Footing.Measure(Feet, Back))
	{
		// Both exits are physically occupied. Hold the door and keep checking ahead each step.
		// Retry the return less often. Never drop the request between leaves or in the wheel tracks.
		Walk.WaitSec = WaitLimitSec - 0.25;
		return true;
	}

	// Clear the original passage on foot before stopping or taking a different route.
	const bool bCanDetour = Walk.Blocked.Num() < MaxDetours || Walk.Blocked.Contains(Leg.Link);
	Walk.Blocked.Add(Leg.Link);
	Walk.bRetreat = Walk.bStopWhenClear || !bCanDetour || !Plan(Footing, Back, Walk);
	if (Walk.bRetreat)
	{
		Walk.Legs.Reset();
		Walk.Next = 0;
		Walk.WaitSec = 0.0;
	}
	Walk.Surface.Reset();
	Walk.DistanceCm = 0.0;
	Walk.Legs.Insert(FLeg{Back, Leg.Link}, 0);
	Walk.Passing.Reset();
	return true;
}

// Someone in the doorway can block the last step onto the landing. Include the approach
// so that a walker can ask for room even before they can reach the door.
const UMurimResidentNavigationSubsystem::FLeg* UMurimResidentNavigationSubsystem::UpcomingDoor(const FWalk& Walk) const
{
	if (Walk.bCrossing || Walk.Passing.IsSet())
	{
		return nullptr;
	}
	const int32 Index = Walk.Door.IsValid() ? Walk.Next : Walk.Next + 1;
	if (!Walk.Legs.IsValidIndex(Index))
	{
		return nullptr;
	}
	const FLeg& Leg = Walk.Legs[Index];
	return Leg.Link != INDEX_NONE && !Footpaths.GetLinks()[Leg.Link].DoorId.IsEmpty() ? &Leg : nullptr;
}

bool UMurimResidentNavigationSubsystem::MakeRoom(AMurimResidentActor& Walker, const FLeg& Passage,
                                                 AMurimResidentActor& Other, FWalk& Return) const
{
	using namespace MurimNavigation;
	const FLeg& Current = Return.Legs[Return.Next];
	if (Return.Blocked.Contains(Current.Link))
	{
		return false; // They are already clearing an obstruction on this link.
	}
	if (AtPoint(Current.To, Passage.To))
	{
		// Going the same way, including on a return to the landing. Give a moving partner
		// time to finish, but let a stalled pair follow the normal obstruction rules.
		return Return.WaitSec == 0.0;
	}
	const FVector Here = Walker.GetActorLocation();
	if (!AtPoint(Here, Current.To) && !FMurimFooting(Walker, Footpaths).ForPassingPlan(Other).Measure(Here, Current.To))
	{
		return false;
	}

	const FVector Feet = Other.GetActorLocation();
	TArray<FVector> Back;
	if (!Footpaths.AllowsWalk(Feet, Passage.To) || !FMurimFooting(Other, Footpaths).Measure(Feet, Passage.To, &Back))
	{
		return false;
	}
	// Keep both orders. Walking back is a protected leg of its own. On arrival the
	// original door leg is still next and both walkers can plan the pass together.
	Return.Legs.Insert(Passage, Return.Next);
	Return.Surface = MoveTemp(Back);
	Return.DistanceCm = 0.0;
	Return.WaitSec = 0.0;
	return true;
}

bool UMurimResidentNavigationSubsystem::TryPass(AMurimResidentActor& Walker, FWalk& Walk)
{
	using namespace MurimNavigation;
	const FLeg* Leg = UpcomingDoor(Walk);
	if (!Leg)
	{
		return false;
	}

	const FVector A = Walker.GetActorLocation();
	const FVector& B = Leg->To;
	for (auto& Pair : Walks)
	{
		AMurimResidentActor* Other = Pair.Key.Get();
		FWalk& Return = Pair.Value;
		AMurimDoorActor* Door = Return.Door.Get();
		if (!Other || Other == &Walker || !Door || !Door->GetDoorModel().IsFullyOpen() || Return.Passing.IsSet() ||
		    Return.Legs[Return.Next].Link != Leg->Link)
		{
			continue;
		}
		if (Return.bCrossing)
		{
			return MakeRoom(Walker, *Leg, *Other, Return);
		}
		if (Walk.Door != Door || !AtPoint(Other->GetActorLocation(), B) || !AtPoint(Return.Legs[Return.Next].To, A))
		{
			continue;
		}

		const FMurimFooting Probe = FMurimFooting(Walker, Footpaths).ForPassingPlan(*Other);
		const auto Via = FindPassingPoints(Footpaths, Probe, *Door, A, B);
		if (!Via.IsSet())
		{
			return false;
		}
		Walk.Passing = Via->First;
		Return.Passing = Via->Second;
		Return.WaitSec = 0.0;
		return true;
	}
	return false;
}

// A leaf left open can lie across the approach, particularly between a stair and its door.
// Walk up to the obstruction and shut the unused door before going any further.
bool UMurimResidentNavigationSubsystem::ClearOpenLeaf(AMurimResidentActor& Walker, FWalk& Walk,
                                                      const FMurimFooting& Footing) const
{
	if (Walk.Door.IsValid() || Walk.bCrossing || Walk.Passing.IsSet())
	{
		return false;
	}
	const FVector Start = Walker.GetActorLocation();
	const FVector& End = Walk.Target();
	double Distance = 0.0;
	AMurimDoorActor* Door = Footing.OpenLeafInWay(Start, End, Distance);
	if (!Door || Door->NeedsStep())
	{
		return false; // A crossing or a body in the way has priority.
	}
	if (Distance > 60.0)
	{
		FVector Near = FMath::Lerp(Start, End, (Distance - 40.0) / FVector::Dist2D(Start, End));
		if (!Footing.FloorAt(Near, Near.Z) || !Footpaths.AllowsWalk(Start, Near) ||
		    !Footing.Measure(Start, Near, &Walk.Surface))
		{
			return false;
		}
		Walk.Passing = Near;
		Walk.DistanceCm = 0.0;
		return true;
	}
	Door->ToggleDoor();
	return true;
}

void UMurimResidentNavigationSubsystem::Wait(AMurimResidentActor& Walker, FWalk& Walk, const FMurimFooting& Footing,
                                             double Seconds)
{
	using namespace MurimNavigation;
	Walker.SetWalkingSpeed(0.0);
	Walk.State = EMurimWalkState::Waiting;
	Walk.WaitSec += Seconds;
	if (TryPass(Walker, Walk) || ClearOpenLeaf(Walker, Walk, Footing))
	{
		Walk.WaitSec = 0.0;
		return;
	}
	if (Walk.WaitSec < WaitLimitSec)
	{
		return;
	}

	if (Walk.bCrossing && ClearPassage(Walker, Walk, Footing))
	{
		return;
	}
	ReleaseDoor(Walker, Walk);

	// Give a moving person time to clear. A persistent obstruction rules this link out for this request only.
	const int32 Link = Walk.Legs[Walk.Next].Link;
	if (Walk.bStopWhenClear || Link == INDEX_NONE || Walk.Blocked.Contains(Link) || Walk.Blocked.Num() >= MaxDetours)
	{
		Finish(Walker, Walk, Walk.bStopWhenClear ? EMurimWalkState::Idle : EMurimWalkState::Blocked);
		return;
	}
	Walk.Blocked.Add(Link);
	if (!Plan(Footing, Walker.GetActorLocation(), Walk) || Walk.Legs.IsEmpty())
	{
		Finish(Walker, Walk, EMurimWalkState::Blocked);
	}
}

bool UMurimResidentNavigationSubsystem::PrepareRun(AMurimResidentActor& Walker, FWalk& Walk,
                                                   const FMurimFooting& Footing) const
{
	const FLeg& Leg = Walk.Legs[Walk.Next];
	const FMurimFootpathLink* Link = Leg.Link == INDEX_NONE ? nullptr : &Footpaths.GetLinks()[Leg.Link];
	if (Link && !Link->DoorId.IsEmpty())
	{
		if (!Walk.Door.IsValid())
		{
			auto* Registry = GetWorld()->GetSubsystem<UMurimDoorRegistrySubsystem>();
			AMurimDoorActor* Door = Registry ? Registry->FindDoorById(Link->DoorId) : nullptr;
			if (!Door)
			{
				return false;
			}
			Door->BeginPassage(&Walker);
			Walk.Door = Door;
		}
		const FMurimDoorStateModel& Model = Walk.Door->GetDoorModel();
		if (!Model.IsFullyOpen())
		{
			// The door clock caps a hitch at 0.1 s. Only a stalled leaf spends the obstruction allowance.
			if (Model.GetOpenAmount01() > Walk.LastOpenAmount)
			{
				Walk.WaitSec = 0.0;
				Walk.LastOpenAmount = Model.GetOpenAmount01();
			}
			return false;
		}
	}
	if (Walk.Surface.IsEmpty())
	{
		if (!Footing.Measure(Walker.GetActorLocation(), Walk.Target(), &Walk.Surface))
		{
			return false;
		}
	}
	return true;
}

/** Check each part of this frame's movement against live bodies and leaves. Only commit the whole step. */
bool UMurimResidentNavigationSubsystem::SweepStep(const FMurimFooting& Footing, const FWalk& Walk, double End,
                                                  bool bLastStep, FVector& Feet)
{
	const int32 Last = Walk.Surface.Num() - 1;
	const double Part = FVector::Dist2D(Walk.Surface[0], Walk.Surface[Last]) / Last;
	if (Part <= UE_SMALL_NUMBER)
	{
		return false;
	}
	for (int32 I = FMath::Min(Last, FMath::FloorToInt(Walk.DistanceCm / Part) + 1); I <= Last; ++I)
	{
		const double Alpha = bLastStep ? 1.0 : FMath::Clamp(End / Part - (I - 1), 0.0, 1.0);
		const FVector Next = Alpha == 1.0 ? Walk.Surface[I] : FMath::Lerp(Walk.Surface[I - 1], Walk.Surface[I], Alpha);
		if (!Footing.Clear(Feet, Next))
		{
			return false;
		}
		Feet = Next;
		if (Alpha < 1.0)
		{
			break;
		}
	}
	return true;
}

void UMurimResidentNavigationSubsystem::ReachWaypoint(AMurimResidentActor& Walker, FWalk& Walk)
{
	if (Walk.Passing.IsSet())
	{
		Walk.Passing.Reset();
		Walk.Surface.Reset();
		Walk.DistanceCm = 0.0;
		return;
	}
	ReleaseDoor(Walker, Walk);
	++Walk.Next;
	if (Walk.bStopWhenClear || Walk.Next == Walk.Legs.Num())
	{
		const auto State = Walk.bRetreat ? EMurimWalkState::Blocked : EMurimWalkState::Arrived;
		Finish(Walker, Walk, Walk.bStopWhenClear ? EMurimWalkState::Idle : State);
	}
}

void UMurimResidentNavigationSubsystem::Advance(AMurimResidentActor& Walker, FWalk& Walk, double Seconds)
{
	using namespace MurimNavigation;
	const FLeg& Leg = Walk.Legs[Walk.Next];
	const FVector Start = Walker.GetActorLocation();
	const FVector Heading = (Walk.Target() - Start).GetSafeNormal2D();
	FRotator Facing;
	if (!FaceNextStep(Walker, Heading, Seconds, Facing))
	{
		return;
	}

	const FMurimFooting Footing(Walker, Footpaths);
	if (!PrepareRun(Walker, Walk, Footing))
	{
		Wait(Walker, Walk, Footing, Seconds);
		return;
	}
	const auto* Weather = GetWorld()->GetSubsystem<UMurimTimeWeatherSubsystem>();
	const bool bSnow = Weather && Weather->GetDisplayWeather() == EMurimWeatherState::Snow;
	const double Speed = FMath::Min(140.0, Walker.GetWalkCycleCm() * 1.2) * (bSnow ? 0.75 : 1.0);
	const double Length = FVector::Dist2D(Walk.Surface[0], Walk.Target());
	const double Left = Length - Walk.DistanceCm;
	const double Distance = FMath::Min(Left, Speed * Seconds);
	FVector Feet = Start;
	const double End = Walk.DistanceCm + Distance;
	if (!SweepStep(Footing, Walk, End, Distance == Left, Feet))
	{
		Wait(Walker, Walk, Footing, Seconds);
		return;
	}
	Walk.DistanceCm = End;
	Walk.bCrossing = Walk.Door.IsValid() || (Leg.Link != INDEX_NONE && Footpaths.GetLinks()[Leg.Link].bCartCrossing);
	Walker.SetActorLocationAndRotation(Feet, Facing);
	Walker.SetWalkingSpeed(Distance / Seconds);
	Walk.State = EMurimWalkState::Walking;
	Walk.WaitSec = 0.0;
	Walk.SinceShelterCm += Distance;
	if (Distance == Left)
	{
		ReachWaypoint(Walker, Walk);
	}
	if (!Walk.Legs.IsEmpty() && Walk.SinceShelterCm >= 75)
	{
		Walker.ReadShelter(Weather);
		Walk.SinceShelterCm = 0.0;
	}
}

void UMurimResidentNavigationSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (Walks.IsEmpty() || !FMath::IsFinite(DeltaTime) || DeltaTime <= 0.0f)
	{
		return;
	}
	const AMurimGameMode* Mode = GetWorld()->GetAuthGameMode<AMurimGameMode>();
	if (!Mode || Mode->GetSessionState() != EMurimGameSessionState::LiveCity)
	{
		return;
	}
	for (auto It = Walks.CreateIterator(); It; ++It)
	{
		AMurimResidentActor* Walker = It.Key().Get();
		if (!Walker)
		{
			It.RemoveCurrent(); // The door holds only weak requests and notices the loss on its next step.
		}
		else if (!It.Value().Legs.IsEmpty())
		{
			Advance(*Walker, It.Value(), FMath::Min<double>(DeltaTime, 0.25));
		}
	}
}
