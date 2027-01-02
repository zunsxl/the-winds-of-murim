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
#include "Residents/MurimResidentLaneSubsystem.h"
#include "Residents/MurimResidentMoveSubsystem.h"
#include "Residents/MurimResidentPlayer.h"
#include "Residents/MurimResidentSubsystem.h"
#include "World/MurimDoorActor.h"
#include "World/MurimDoorRegistrySubsystem.h"

namespace MurimNavigation
{
constexpr double JoinRadiusCm = 500.0;
constexpr double FootToleranceCm = 3.0;
constexpr double TurnDegPerSec = 200.0;
constexpr double TurnEase = 1000.0; // Degrees per second, each second
constexpr double StartEase = 500.0; // Off within half a step
constexpr double WayEase = 340.0;   // Centimetres per second, each second. A stop takes one step
constexpr double CreepCmPerSec = 10.0;
constexpr double StairShare = 0.65;  // Of the pace on level ground
constexpr double FreeTurnDeg = 30.0; // Up to here a turn costs no speed
constexpr double StandTurnDeg = 34.0;
constexpr double ReachTurnDeg = 50.0;
constexpr double BundleFacesDeg = 8.0;
constexpr double LookAheadCm = 32.0;
constexpr double PlanAheadCm = 160.0;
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

/** Turns towards the heading, easing in and out. Returns what is left of the turn, with its sign. */
double TurnTowards(const AMurimResidentActor& Walker, const FVector& Heading, double Seconds, double& Speed,
                   FRotator& Facing)
{
	const double Yaw = Walker.GetActorRotation().Yaw;
	const double Change = FMath::FindDeltaAngleDegrees(Yaw, Heading.Rotation().Yaw);
	const double Brakes = FMath::Sqrt(2.0 * TurnEase * FMath::Abs(Change));
	Speed = FMath::Min3(Speed + TurnEase * Seconds, TurnDegPerSec, FMath::Max(Brakes, 8.0));
	const double Turn = FMath::Clamp(Change, -Speed * Seconds, Speed * Seconds);
	Facing = FRotator(0.0, Yaw + Turn, 0.0);
	return Change - Turn;
}

/** 1 straight ahead, 0 when the body first has to turn on the spot. */
double PaceShare(double TurnDeg, bool bLane)
{
	if (bLane)
	{
		return 1.0 - FMath::SmoothStep(12.0, StandTurnDeg, FMath::Abs(TurnDeg));
	}
	return 1.0 - FMath::Clamp((FMath::Abs(TurnDeg) - FreeTurnDeg) / (StandTurnDeg - FreeTurnDeg), 0.0, 1.0);
}

/** At a hairpin a point beyond the turn can be almost underfoot. Brake to the vertex and pivot there. */
bool Pivots(const FVector& From, const FVector& To, const FVector& Next)
{
	return ((To - From).GetSafeNormal2D() | (Next - To).GetSafeNormal2D()) < -UE_DOUBLE_SQRT_2 * 0.5;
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

/** A stop can be just short of the last waypoint. Avoid overshooting it and turning twice
 * in the space of a shoe. Keep the surveyed approach unless a fresh free join is clear. */
bool UMurimResidentNavigationSubsystem::CanFinishDirectly(const FMurimFooting& Footing, const FVector& Start,
                                                          const FWalk& Walk) const
{
	using namespace MurimNavigation;
	if (!Walk.bLane || Walk.Legs.IsEmpty() || Walk.Legs.Last().Link == INDEX_NONE)
	{
		return false;
	}
	const FLeg& Last = Walk.Legs.Last();
	const auto& Link = Footpaths.GetLinks()[Last.Link];
	const FVector& Before = Walk.Legs.Num() > 1 ? Walk.Legs.Last(1).To : Start;
	if (Link.bCartCrossing || !Link.DoorId.IsEmpty() || FVector::Dist2D(Last.To, Walk.Destination) > 35.0 ||
	    !Pivots(Before, Last.To, Walk.Destination) || !Footpaths.AllowsWalk(Before, Walk.Destination))
	{
		return false;
	}
	const auto* Registry = GetWorld()->GetSubsystem<UMurimDoorRegistrySubsystem>();
	return Registry &&
	       !Registry->GetRegisteredDoors().ContainsByPredicate(
	           [&](const AMurimDoorActor* Door) { return Door && MeetsDoor(Before, Walk.Destination, *Door); }) &&
	       Footing.Measure(Before, Walk.Destination);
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
		if (CanFinishDirectly(Footing, Start, Walk))
		{
			Walk.Legs.Pop();
		}
		Walk.Legs.Add({Walk.Destination});
	}
	return true;
}

/** Two approaches can share one obstruction even when the landing is free. A retry from
 * the other side must not send the walker back down the very same blocked detour. */
void UMurimResidentNavigationSubsystem::RecheckBlocked(const FMurimFooting& Footing, const FWalk* Current,
                                                       FWalk& NewWalk) const
{
	if (!NewWalk.bLane || !Current || Current->State != EMurimWalkState::Blocked ||
	    !Current->Destination.Equals(NewWalk.Destination, 0.1))
	{
		return;
	}
	const auto& Points = Footpaths.GetPoints();
	for (int32 Index : Current->Blocked)
	{
		const auto& Link = Footpaths.GetLinks()[Index];
		// A door or cart needs the normal crossing protocol. A closed door alone would fail Measure.
		if (Link.DoorId.IsEmpty() && !Link.bCartCrossing && !Footing.Measure(Points[Link.A], Points[Link.B]))
		{
			NewWalk.Blocked.Add(Index);
		}
	}
}

bool UMurimResidentNavigationSubsystem::Request(AMurimResidentActor& Walker, int32 Goal, const FVector& Destination)
{
	FWalk* Current = Walks.Find(&Walker);
	const bool bFinishCrossing = Current && Current->bCrossing;
	const auto* Bodies = GetWorld()->GetSubsystem<UMurimResidentMoveSubsystem>();
	const FVector Here = Bodies ? Bodies->ClearPlace(Walker) : Walker.GetActorLocation();
	const FVector Start = bFinishCrossing ? Current->Legs[Current->Next].To : Here;
	FWalk NewWalk;
	const auto* Lane = GetWorld()->GetSubsystem<UMurimResidentLaneSubsystem>();
	NewWalk.bLane = Lane && Lane->CurrentOrder(Walker.GetPopulationId());
	NewWalk.GoalPoint = Goal;
	NewWalk.Destination = Destination;
	NewWalk.StartCm = Start;
	NewWalk.bSetOff = bFinishCrossing;
	const FMurimFooting Footing(Walker, Footpaths);
	RecheckBlocked(Footing, Current, NewWalk);
	if (!Plan(Footing, Start, NewWalk))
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
		NewWalk.SpeedCmPerSec = Current->SpeedCmPerSec;
	}
	else if (Current)
	{
		// An accepted replacement while the door is opening cancels the unused hold.
		ReleaseDoor(Walker, *Current);
	}
	FWalk& Walk = Walks.Add(&Walker, MoveTemp(NewWalk));
	// Already there, but perhaps still in bed or without load and tools. PassTime waits for that.
	const bool bStaysBusy =
	    Bodies && (Bodies->IsOnTheMove(&Walker) || !Walker.GetMoves().CanLeave() || Walker.WantsThings());
	if (Walk.Legs.IsEmpty() && !bStaysBusy)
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
	Walk.TurnBackSec = 0.0;
	Walk.bCrossing = false;
	Walk.HandSec = 0.0;
	if (Walk.bHandReaches)
	{
		Walk.bHandReaches = false;
		if (auto* Bodies = GetWorld()->GetSubsystem<UMurimResidentMoveSubsystem>())
		{
			Bodies->CancelReach(&Walker);
		}
	}
}

void UMurimResidentNavigationSubsystem::Finish(AMurimResidentActor& Walker, FWalk& Walk, EMurimWalkState State)
{
	ReleaseDoor(Walker, Walk);
	Walk.State = State;
	Walk.Legs.Reset();
	Walker.SetWalkingSpeed(0.0);
	Walker.ReadShelter(GetWorld()->GetSubsystem<UMurimTimeWeatherSubsystem>());
}

void UMurimResidentNavigationSubsystem::ForgetWalk(AMurimResidentActor& Walker)
{
	if (FWalk* Walk = Walks.Find(&Walker))
	{
		ReleaseDoor(Walker, *Walk);
		Walker.SetWalkingSpeed(0.0);
		Walks.Remove(&Walker);
	}
}

void UMurimResidentNavigationSubsystem::ResetWalks()
{
	if (auto* Lane = GetWorld()->GetSubsystem<UMurimResidentLaneSubsystem>())
	{
		Lane->Reset();
	}
	for (auto& Pair : Walks)
	{
		if (AMurimResidentActor* Walker = Pair.Key.Get())
		{
			const FMurimResidentSpec& Home = Walker->GetResident();
			const FVector Start(Home.FeetCm.X, Home.FeetCm.Y, Home.FeetCm.Z);
			Walker->SetActorLocationAndRotation(Start, FRotator(0.0, Home.YawDeg, 0.0));
			Walker->ResetMoves();
			Finish(*Walker, Pair.Value, EMurimWalkState::Idle);
		}
	}
	Walks.Reset();
	if (auto* Bodies = GetWorld()->GetSubsystem<UMurimResidentMoveSubsystem>())
	{
		Bodies->ForgetAll();
	}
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
	Walk.SpeedCmPerSec = 0.0;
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
	if (Walk.bStopWhenClear || !ContinueAfterWait(Walker, Walk, Footing))
	{
		Finish(Walker, Walk, Walk.bStopWhenClear ? EMurimWalkState::Idle : EMurimWalkState::Blocked);
	}
}

bool UMurimResidentNavigationSubsystem::AnotherWalkerIsLeaving(const AMurimResidentActor& Walker,
                                                               const FMurimFooting& Footing,
                                                               const FVector& Landing) const
{
	for (const auto& Pair : Walks)
	{
		const auto* Other = Pair.Key.Get();
		if (Other && Other != &Walker && Pair.Value.State == EMurimWalkState::Walking &&
		    Footing.ForPassingPlan(*Other).CanStand(Landing))
		{
			return true;
		}
	}
	return false;
}

bool UMurimResidentNavigationSubsystem::ContinueAfterWait(AMurimResidentActor& Walker, FWalk& Walk,
                                                          const FMurimFooting& Footing)
{
	using namespace MurimNavigation;
	const FLeg& Leg = Walk.Legs[Walk.Next];
	const int32 Link = Leg.Link;
	if (Link == INDEX_NONE || Walk.Blocked.Contains(Link) || Walk.Blocked.Num() >= MaxDetours)
	{
		return false;
	}
	const auto* Lane = GetWorld()->GetSubsystem<UMurimResidentLaneSubsystem>();
	const bool bOccupied = Lane && Lane->CurrentOrder(Walker.GetPopulationId()) && !Footing.CanStand(Leg.To);
	// Allow a second interval for the person coming through to turn off the landing. Keep testing
	// the way every frame and never extend a door hold. At D5-23 this avoids a trip around the table.
	if (bOccupied && !Walk.Door.IsValid() && Walk.WaitSec < 2 * WaitLimitSec &&
	    AnotherWalkerIsLeaving(Walker, Footing, Leg.To))
	{
		return true;
	}
	ReleaseDoor(Walker, Walk);
	Walk.Blocked.Add(Link);
	// A different approach to the very same occupied landing would send a worker around in circles.
	// Rule it out for this trip only. The lane will try the stop again once the obstruction clears.
	if (bOccupied)
	{
		const auto& Edge = Footpaths.GetLinks()[Link];
		const int32 Point = AtPoint(Leg.To, Footpaths.GetPoints()[Edge.A]) ? Edge.A : Edge.B;
		for (int32 Approach : Footpaths.LinksAt(Point))
		{
			Walk.Blocked.Add(Approach);
		}
	}
	return Plan(Footing, Walker.GetActorLocation(), Walk) && !Walk.Legs.IsEmpty();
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
			if (Walk.bHandReaches && Door->OpensTowards(Walker.GetActorLocation()))
			{
				Door->PullGently();
			}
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

/** A little further along the route than the next point, so that the body turns into a corner and not after it. */
FVector UMurimResidentNavigationSubsystem::HeadingOf(const FVector& Feet, const FWalk& Walk) const
{
	FVector Ahead = Feet;
	double Left = MurimNavigation::LookAheadCm;
	for (int32 Index = Walk.Next; Index < Walk.Legs.Num(); ++Index)
	{
		const FVector From = Ahead;
		const FVector To = Index == Walk.Next ? Walk.Target() : Walk.Legs[Index].To;
		const double Length = FVector::Dist2D(From, To);
		if (Length > Left)
		{
			Ahead = From + (To - From) * (Left / Length);
			break;
		}
		Ahead = To;
		if (Index + 1 == Walk.Legs.Num() || Walk.Passing.IsSet())
		{
			break;
		}
		const FLeg& Next = Walk.Legs[Index + 1];
		if (OpensLater(Next) || (Walk.bLane && MurimNavigation::Pivots(From, To, Next.To)))
		{
			break;
		}
		Left -= Length;
	}
	const FVector Way = (Ahead - Feet).GetSafeNormal2D();
	if (Way.IsZero())
	{
		return (Walk.Target() - Feet).GetSafeNormal2D();
	}
	return Way;
}

/** The last leg round a stool can be shorter than one shoe. Start turning a stride away
 * and take the last step sideways. Only the facing changes. Keep to the surveyed floor. */
double UMurimResidentNavigationSubsystem::LeadDoorTurn(FVector From, const FWalk& Walk) const
{
	constexpr double StrideCm = 80.0;
	double Left = StrideCm;
	for (int32 Index = Walk.Next; Index + 1 < Walk.Legs.Num(); ++Index)
	{
		const FVector To = Walk.Legs[Index].To;
		Left -= FVector::Dist2D(From, To);
		if (Left <= 0.0)
		{
			break;
		}
		const FLeg& Next = Walk.Legs[Index + 1];
		if (MurimNavigation::Pivots(From, To, Next.To))
		{
			if (OpensLater(Next))
			{
				const double Turn = FMath::FindDeltaAngleDegrees((To - From).Rotation().Yaw, (Next.To - To).Rotation().Yaw);
				return 0.5 * Turn * FMath::SmoothStep(0.0, StrideCm, Left);
			}
			break;
		}
		if (OpensLater(Next))
		{
			break;
		}
		From = To;
	}
	return 0.0;
}

/** The walker will have to wait in front of this leg. */
bool UMurimResidentNavigationSubsystem::OpensLater(const FLeg& Leg) const
{
	if (Leg.Link == INDEX_NONE || Footpaths.GetLinks()[Leg.Link].DoorId.IsEmpty())
	{
		return false;
	}
	const AMurimDoorActor* Door = DoorOf(Leg);
	return !Door || !Door->GetDoorModel().IsFullyOpen();
}

AMurimDoorActor* UMurimResidentNavigationSubsystem::DoorOf(const FLeg& Leg) const
{
	const auto* Registry = GetWorld()->GetSubsystem<UMurimDoorRegistrySubsystem>();
	return Registry && Leg.Link != INDEX_NONE ? Registry->FindDoorById(Footpaths.GetLinks()[Leg.Link].DoorId) : nullptr;
}

double UMurimResidentNavigationSubsystem::SpeedAhead(const FWalk& Walk, double LeftCm, double PaceCmPerSec,
                                                     double& OutStopCm) const
{
	using namespace MurimNavigation;
	double Ahead = LeftCm;
	double Speed = PaceCmPerSec;
	const auto Allow = [&Speed, &Ahead](double Then)
	{ Speed = FMath::Min(Speed, FMath::Sqrt(Then * Then + 2.0 * WayEase * FMath::Max(0.0, Ahead))); };
	OutStopCm = -1.0;
	FVector From = Walk.Surface[0];
	FVector To = Walk.Target();
	for (int32 Index = Walk.Next + 1; Ahead < PlanAheadCm; ++Index)
	{
		if (Index >= Walk.Legs.Num() || Walk.Passing.IsSet() || Walk.bStopWhenClear || OpensLater(Walk.Legs[Index]) ||
		    (Walk.bLane && Pivots(From, To, Walk.Legs[Index].To)))
		{
			OutStopCm = Ahead;
			Allow(0.0);
			break;
		}
		const FVector Next = Walk.Legs[Index].To;
		const double Corner = FMath::FindDeltaAngleDegrees((To - From).Rotation().Yaw, (Next - To).Rotation().Yaw);
		// The body has turned part of the way when it reaches the corner.
		Allow(FMath::Max(CreepCmPerSec, PaceCmPerSec * PaceShare(0.6 * Corner, Walk.bLane)));
		Ahead += FVector::Dist2D(To, Next);
		From = To;
		To = Next;
	}
	return Speed;
}

/** Somebody else already has a hand on its way to this closed leaf. One opens it, and the other waits for that. */
bool UMurimResidentNavigationSubsystem::IsOpenedByOther(const AMurimResidentActor& Walker, int32 Link) const
{
	for (const auto& Pair : Walks)
	{
		const FWalk& Other = Pair.Value;
		if (Pair.Key.Get() != &Walker && Pair.Key.IsValid() && Other.bHandReaches && !Other.Door.IsValid() &&
		    Other.Legs.IsValidIndex(Other.Next) && Other.Legs[Other.Next].Link == Link)
		{
			return true;
		}
	}
	return false;
}

/** False when there is no closed leaf to put it on. */
bool UMurimResidentNavigationSubsystem::SendHand(AMurimResidentActor& Walker, FWalk& Walk, double Seconds) const
{
	AMurimDoorActor* Door = DoorOf(Walk.Legs[Walk.Next]);
	if (!Door || Door->GetDoorModel().GetOpenAmount01() > 0.0)
	{
		return false;
	}
	Walk.HandSec =
	    GetWorld()->GetSubsystem<UMurimResidentMoveSubsystem>()->UseDoor(&Walker, Door, &Walk.Legs[Walk.Next].To);
	Walk.bHandReaches = Walk.HandSec > 0.0;
	Walk.WaitSec += Walk.bHandReaches ? 0.0 : Seconds;
	return true;
}

/**
 * A closed leaf only goes once a hand lies on it. One that somebody has left moving goes by itself. Where no hand gets
 * to, WaitSec runs up as before any other obstruction, and the way round is taken.
 */
bool UMurimResidentNavigationSubsystem::ReachesForDoor(AMurimResidentActor& Walker, FWalk& Walk, double Seconds) const
{
	const FLeg& Leg = Walk.Legs[Walk.Next];
	auto* Bodies = GetWorld()->GetSubsystem<UMurimResidentMoveSubsystem>();
	if (!Bodies || Walk.Door.IsValid() || Walk.Passing.IsSet() || Walk.bCrossing || !OpensLater(Leg))
	{
		return false;
	}
	Walk.bHandReaches &= Bodies->IsReaching(Walker);
	if (Walker.IsHeld() || (!Walk.bHandReaches && IsOpenedByOther(Walker, Leg.Link)))
	{
		return true;
	}
	if (!Walk.bHandReaches)
	{
		return SendHand(Walker, Walk, Seconds);
	}
	Walk.HandSec -= Seconds;
	// The errand counts the same seconds upwards and has just looked at the hand.
	if (Walk.HandSec > UE_KINDA_SMALL_NUMBER || !Bodies->IsHandShort(Walker))
	{
		return Walk.HandSec > UE_KINDA_SMALL_NUMBER;
	}
	if (Walk.HandSec < -UMurimResidentMoveSubsystem::MostLateSec)
	{
		Bodies->CancelReach(&Walker);
		Walk.bHandReaches = false;
		Walk.WaitSec += UMurimResidentMoveSubsystem::MostLateSec;
	}
	return true;
}

/** Out of bed and clear of it, with everything that comes along. Asks for what is missing. */
bool UMurimResidentNavigationSubsystem::IsReady(AMurimResidentActor& Walker) const
{
	auto* Bodies = GetWorld()->GetSubsystem<UMurimResidentMoveSubsystem>();
	return (!Bodies || Bodies->GetClear(Walker)) && Walker.GetReadyToWalk();
}

bool UMurimResidentNavigationSubsystem::SetsOff(AMurimResidentActor& Walker, FWalk& Walk)
{
	if (!Walk.bSetOff)
	{
		// Whoever could not leave a bed the way they came stands somewhere else than the plan supposed.
		constexpr double SamePlaceCm = 1.0;
		const FVector Feet = Walker.GetActorLocation();
		Walk.bSetOff = true;
		if (FVector::Dist2D(Feet, Walk.StartCm) > SamePlaceCm && !Plan(FMurimFooting(Walker, Footpaths), Feet, Walk))
		{
			Finish(Walker, Walk, EMurimWalkState::Blocked);
			return false;
		}
	}
	if (Walk.Legs.IsEmpty())
	{
		Finish(Walker, Walk, EMurimWalkState::Arrived);
		return false;
	}
	return true;
}

/**
 * Back from the leaf, with both feet down, and only then through the door. A foot still in the air would have to hurry
 * over the sill. Somebody with a thing in their hands stood turned to the leaf and first faces the way again.
 */
bool UMurimResidentNavigationSubsystem::TurnsBack(const AMurimResidentActor& Walker, FWalk& Walk, double TurnLeftDeg,
                                                  double Seconds)
{
	constexpr double FacesDeg = 2.0;
	constexpr double MostSec = 3.0;
	const UMurimResidentAnimInstance* Anim = Walker.GetAnim();
	if (!Walk.Door.IsValid() || Walk.bCrossing || Walk.TurnBackSec > MostSec)
	{
		return false;
	}
	Walk.TurnBackSec += Walk.Door->GetDoorModel().IsFullyOpen() ? Seconds : 0.0;
	const bool bTurns = UMurimResidentMoveSubsystem::TurnsAtDoor(Walker) && FMath::Abs(TurnLeftDeg) > FacesDeg;
	return bTurns || (Anim && Anim->IsPosed() && !Anim->GetPlayer().GetSteps().IsSettled());
}

/** Along the way, but turned to a leaf as far as whatever they hold asks for. */
FVector UMurimResidentNavigationSubsystem::HeadingAtDoor(AMurimResidentActor& Walker, const FWalk& Walk,
                                                         bool bDoorAhead, bool& bSideways) const
{
	auto* Bodies = GetWorld()->GetSubsystem<UMurimResidentMoveSubsystem>();
	const bool bNear = Bodies && (bDoorAhead || Bodies->IsAtDoor(Walker));
	const AMurimDoorActor* Door =
	    bNear && UMurimResidentMoveSubsystem::TurnsAtDoor(Walker) ? DoorOf(Walk.Legs[Walk.Next]) : nullptr;
	bSideways = Door != nullptr;
	if (!Door)
	{
		const FVector Feet = Walker.GetActorLocation();
		const FVector Way = HeadingOf(Feet, Walk);
		const double Turn = Walk.bLane && !Walk.Passing.IsSet() ? LeadDoorTurn(Feet, Walk) : 0.0;
		if (Turn == 0.0)
		{
			return Way;
		}
		if (UMurimResidentAnimInstance* Anim = Walker.GetAnim())
		{
			Anim->GlanceAtDoor(Turn);
		}
		return Way.RotateAngleAxis(Turn, FVector::UpVector);
	}
	// From the leaf and not from the way to it, or the bundle comes too close.
	const FVector Across = Door->GetActorRightVector();
	const double Side = (Door->GetActorLocation() - Walker.GetActorLocation()) | Across;
	const double TurnDeg = Bodies->DoorTurnDeg(Walker, *Door, &Walk.Legs[Walk.Next].To);
	return (Across * FMath::Sign(Side)).RotateAngleAxis(TurnDeg, FVector::UpVector);
}

void UMurimResidentNavigationSubsystem::Advance(AMurimResidentActor& Walker, FWalk& Walk, double Seconds)
{
	using namespace MurimNavigation;
	if (!IsReady(Walker))
	{
		Walker.SetWalkingSpeed(0.0);
		Walk.SpeedCmPerSec = 0.0;
		return; // Out of bed, tools in hand
	}
	if (!SetsOff(Walker, Walk))
	{
		return;
	}
	const FLeg& Leg = Walk.Legs[Walk.Next];
	const bool bDoorAhead = !Walk.Door.IsValid() && !Walk.Passing.IsSet() && OpensLater(Leg);
	if (bDoorAhead)
	{
		Walker.PrepareThings(); // How they stand before a leaf depends on what they hold
	}
	bool bSideways = false;
	const FVector Heading = HeadingAtDoor(Walker, Walk, bDoorAhead, bSideways);
	FRotator Facing;
	const double TurnLeft = TurnTowards(Walker, Heading, Seconds, Walk.YawSpeed, Facing);
	const double Share = TurnsBack(Walker, Walk, TurnLeft, Seconds) ? 0.0 : PaceShare(TurnLeft, Walk.bLane);
	// Finish the pivot before committing the front foot to the reach.
	const double ReadyDeg = Walk.bLane ? 14.0 : ReachTurnDeg;
	const bool bFaces = FMath::Abs(TurnLeft) < (bSideways ? BundleFacesDeg : ReadyDeg);
	const bool bReaches = bFaces ? ReachesForDoor(Walker, Walk, Seconds) : bDoorAhead;
	if (bReaches || (Share <= 0.0 && !Walk.bCrossing))
	{
		Walker.SetActorRotation(Facing);
		Walker.SetWalkingSpeed(0.0);
		Walker.SetWayAhead(0.0, TurnLeft);
		Walk.SpeedCmPerSec = 0.0;
		if (Walk.WaitSec >= WaitLimitSec)
		{
			Wait(Walker, Walk, FMurimFooting(Walker, Footpaths), Seconds); // No hand gets to this door
		}
		return;
	}

	const FMurimFooting Footing(Walker, Footpaths);
	if (!PrepareRun(Walker, Walk, Footing))
	{
		Walker.SetActorRotation(Facing);
		Walker.SetWayAhead(0.0, TurnLeft);
		Wait(Walker, Walk, Footing, Seconds);
		return;
	}
	TakeStep(Walker, Walk, Footing, {Facing, TurnLeft, Share, Seconds});
}

/** The floor climbs or falls by more than one riser within the next step. A kerb or a sill costs no speed. */
bool UMurimResidentNavigationSubsystem::IsOnStairs(const FWalk& Walk)
{
	const int32 Last = Walk.Surface.Num() - 1;
	const double Part = Last > 0 ? FVector::Dist2D(Walk.Surface[0], Walk.Surface[Last]) / Last : 0.0;
	if (Part <= UE_SMALL_NUMBER)
	{
		return false;
	}
	const int32 Here = FMath::Clamp(FMath::FloorToInt32((Walk.DistanceCm - 70.0) / Part), 0, Last);
	const int32 Then = FMath::Clamp(FMath::CeilToInt32((Walk.DistanceCm + 80.0) / Part), 0, Last);
	return FMath::Abs(Walk.Surface[Then].Z - Walk.Surface[Here].Z) > FMurimFooting::StepCm + 2.0;
}

/** Begin a reserved passage or a crossing on a fresh frame. We can continue out of one
 * after ReachWaypoint has released it, provided the next leg is an ordinary walk. */
bool UMurimResidentNavigationSubsystem::JoinsNext(const FWalk& Walk) const
{
	if (!Walk.bLane || Walk.Passing.IsSet() || Walk.bStopWhenClear || !Walk.Legs.IsValidIndex(Walk.Next + 1))
	{
		return false;
	}
	const int32 Link = Walk.Legs[Walk.Next + 1].Link;
	if (Link != INDEX_NONE &&
	    (Footpaths.GetLinks()[Link].bCartCrossing || !Footpaths.GetLinks()[Link].DoorId.IsEmpty()))
	{
		return false;
	}
	return !MurimNavigation::Pivots(Walk.Surface[0], Walk.Target(), Walk.Legs[Walk.Next + 1].To);
}

/** Spend the frame's distance along the polyline. Each part has its own floor measurement
 * and live sweep. Leave the last waypoint for TakeStep, once the gait has its distance. */
bool UMurimResidentNavigationSubsystem::FollowSurface(AMurimResidentActor& Walker, FWalk& Walk,
                                                      const FMurimFooting& Footing, const FRotator& Facing,
                                                      double& Distance)
{
	const double Budget = Distance;
	Distance = 0.0;
	FVector Feet = Walker.GetActorLocation();
	for (;;)
	{
		const double Length = FVector::Dist2D(Walk.Surface[0], Walk.Target());
		const double Left = Length - Walk.DistanceCm;
		const double Step = FMath::Min(Left, Budget - Distance);
		const double End = Walk.DistanceCm + Step;
		if (!SweepStep(Footing, Walk, End, Step == Left, Feet))
		{
			return false;
		}
		const int32 Link = Walk.Legs[Walk.Next].Link;
		Walk.bCrossing = Walk.Door.IsValid() || (Link != INDEX_NONE && Footpaths.GetLinks()[Link].bCartCrossing);
		Distance += Step;
		Walk.DistanceCm = End;
		Walker.SetActorLocationAndRotation(Feet, Facing);
		if (Step < Left || Distance >= Budget || !JoinsNext(Walk))
		{
			return Step == Left;
		}
		ReachWaypoint(Walker, Walk);
		if (!PrepareRun(Walker, Walk, Footing))
		{
			return false;
		}
	}
}

/** Apply acceleration and heading once, and advance the stride by the distance actually covered. */
void UMurimResidentNavigationSubsystem::TakeStep(AMurimResidentActor& Walker, FWalk& Walk, const FMurimFooting& Footing,
                                                 const FPace& Frame)
{
	using MurimNavigation::StairShare;
	const double Seconds = Frame.Seconds;
	const auto* Weather = GetWorld()->GetSubsystem<UMurimTimeWeatherSubsystem>();
	const bool bSnow = Weather && Weather->GetDisplayWeather() == EMurimWeatherState::Snow;
	const double Length = FVector::Dist2D(Walk.Surface[0], Walk.Target());
	const double Left = Length - Walk.DistanceCm;
	const double PaceShare = IsOnStairs(Walk) ? StairShare : 1.0;
	const double Pace = Walker.GetPaceCmPerSec(bSnow) * PaceShare;
	double StopCm = -1.0;
	const double Most = FMath::Min(SpeedAhead(Walk, Left, Pace, StopCm), Pace * Frame.Share);
	const double Faster = Walk.SpeedCmPerSec + MurimNavigation::StartEase * Seconds;
	Walk.SpeedCmPerSec = FMath::Max(MurimNavigation::CreepCmPerSec, FMath::Min(Faster, Most));
	double Distance = Walk.SpeedCmPerSec * Seconds;
	const bool bAtEnd = FollowSurface(Walker, Walk, Footing, Frame.Facing, Distance);
	if (!bAtEnd && Distance <= 0.0)
	{
		Wait(Walker, Walk, Footing, Seconds);
		return;
	}
	Walker.SetWalkingSpeed(Distance / Seconds, Walk.bLane ? PaceShare : 1.0);
	Walker.SetWayAhead(StopCm < 0.0 ? -1.0 : FMath::Max(0.0, StopCm - Distance), Frame.TurnLeftDeg);
	Walk.State = EMurimWalkState::Walking;
	Walk.WaitSec = 0.0;
	Walk.SinceShelterCm += Distance;
	if (bAtEnd)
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
	if (!bPassedAhead)
	{
		PassTime(DeltaTime);
	}
	bPassedAhead = false;
}

void UMurimResidentNavigationSubsystem::PassAhead(float DeltaTime)
{
	bPassedAhead = true;
	PassTime(DeltaTime);
}

void UMurimResidentNavigationSubsystem::PassTime(float DeltaTime)
{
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
		else if (!It.Value().Legs.IsEmpty() || It.Value().State == EMurimWalkState::Walking)
		{
			Advance(*Walker, It.Value(), FMath::Min<double>(DeltaTime, 0.25));
		}
	}
}
