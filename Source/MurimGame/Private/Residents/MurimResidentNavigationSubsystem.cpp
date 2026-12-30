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
	const FMurimFooting Footing(*GetWorld(), Walker);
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
	const FWalk* Current = Walks.Find(&Walker);
	const bool bFinishCrossing = Current && Current->bCrossing;
	const FVector Start = bFinishCrossing ? Current->Legs[Current->Next].To : Walker.GetActorLocation();
	FWalk NewWalk;
	NewWalk.GoalPoint = Goal;
	NewWalk.Destination = Destination;
	if (!Plan(FMurimFooting(*GetWorld(), &Walker), Start, NewWalk))
	{
		return false;
	}
	if (bFinishCrossing)
	{
		NewWalk.Legs.Insert(Current->Legs[Current->Next], 0);
		NewWalk.Door = Current->Door;
		NewWalk.Surface = Current->Surface;
		NewWalk.DistanceCm = Current->DistanceCm;
		NewWalk.bCrossing = true;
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
	if (!Footing.Measure(Feet, Back))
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
	return true;
}

void UMurimResidentNavigationSubsystem::Wait(AMurimResidentActor& Walker, FWalk& Walk, double Seconds)
{
	using namespace MurimNavigation;
	Walker.SetWalkingSpeed(0.0);
	Walk.State = EMurimWalkState::Waiting;
	Walk.WaitSec += Seconds;
	if (Walk.WaitSec < WaitLimitSec)
	{
		return;
	}

	const FMurimFooting Footing(*GetWorld(), &Walker);
	if (Walk.bCrossing)
	{
		if (ClearPassage(Walker, Walk, Footing))
		{
			return;
		}
		ReleaseDoor(Walker, Walk);
	}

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
			Walk.bCrossing = true;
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
		if (!Footing.Measure(Walker.GetActorLocation(), Leg.To, &Walk.Surface))
		{
			return false;
		}
		Walk.bCrossing |= Link && Link->bCartCrossing;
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

void UMurimResidentNavigationSubsystem::Advance(AMurimResidentActor& Walker, FWalk& Walk, double Seconds)
{
	using namespace MurimNavigation;
	const FLeg& Leg = Walk.Legs[Walk.Next];
	const FVector Start = Walker.GetActorLocation();
	const FVector Heading = (Leg.To - Start).GetSafeNormal2D();
	const double Yaw = Walker.GetActorRotation().Yaw;
	const double Change = FMath::FindDeltaAngleDegrees(Yaw, Heading.Rotation().Yaw);
	const double Turn = FMath::Clamp(Change, -MaxTurnDeg * Seconds, MaxTurnDeg * Seconds);
	const FRotator Facing(0.0, Yaw + Turn, 0.0);
	if (FMath::Abs(Change - Turn) > 30.0)
	{
		Walker.SetActorRotation(Facing);
		Walker.SetWalkingSpeed(0.0);
		return;
	}

	const FMurimFooting Footing(*GetWorld(), &Walker);
	if (!PrepareRun(Walker, Walk, Footing))
	{
		Wait(Walker, Walk, Seconds);
		return;
	}
	const auto* Weather = GetWorld()->GetSubsystem<UMurimTimeWeatherSubsystem>();
	const bool bSnow = Weather && Weather->GetDisplayWeather() == EMurimWeatherState::Snow;
	const double Speed = FMath::Min(140.0, Walker.GetWalkCycleCm() * 1.2) * (bSnow ? 0.75 : 1.0);
	const double Length = FVector::Dist2D(Walk.Surface[0], Leg.To);
	const double Left = Length - Walk.DistanceCm;
	const double Distance = FMath::Min(Left, Speed * Seconds);
	FVector Feet = Start;
	const double End = Walk.DistanceCm + Distance;
	if (!SweepStep(Footing, Walk, End, Distance == Left, Feet))
	{
		Wait(Walker, Walk, Seconds);
		return;
	}
	Walk.DistanceCm = End;
	Walker.SetActorLocationAndRotation(Feet, Facing);
	Walker.SetWalkingSpeed(Distance / Seconds);
	Walk.State = EMurimWalkState::Walking;
	Walk.WaitSec = 0.0;
	Walk.SinceShelterCm += Distance;
	if (Distance == Left)
	{
		ReleaseDoor(Walker, Walk);
		++Walk.Next;
		if (Walk.bStopWhenClear || Walk.Next == Walk.Legs.Num())
		{
			const auto State = Walk.bRetreat ? EMurimWalkState::Blocked : EMurimWalkState::Arrived;
			Finish(Walker, Walk, Walk.bStopWhenClear ? EMurimWalkState::Idle : State);
			return;
		}
	}
	if (Walk.SinceShelterCm >= 75)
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
