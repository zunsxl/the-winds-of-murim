#include "Residents/MurimResidentMoveSubsystem.h"
#include "../Core/MurimStartupWorldGuard.h"
#include "Engine/World.h"
#include "Residents/MurimFooting.h"
#include "Residents/MurimResidentActor.h"
#include "Residents/MurimResidentAnimInstance.h"
#include "Residents/MurimResidentNavigationSubsystem.h"
#include "Residents/MurimResidentPlayer.h"
#include "Residents/MurimResidentSubsystem.h"
#include "World/MurimDoorActor.h"

namespace MurimResidentErrands
{
constexpr double LastWayCm = 200.0;
constexpr double LeastAsideCm = 35.0;
constexpr double StumbleCm = 45.0;
constexpr double StumbleOutSec = 0.20;
constexpr double StumbleHoldSec = 0.50;
constexpr double StumbleBackSec = 0.55;
// A stool of 34 by 34 and a bed of 95 by 200 cm. One centimetre more all round, or a skirt looks jagged at the rim.
const FVector2D StoolHalfCm(18.0, 18.0);
const FVector2D BedHalfCm(48.5, 101.0);
constexpr double BackOffCm = 30.0;
constexpr double HandHeightCm = 105.0;
constexpr double PalmAheadCm = 1.0; // The upright palm lies about this far ahead of the wrist
constexpr double WristBelowCm = 6.0;
constexpr double SpareCm = 1.5;
constexpr double MostReachCm = 48.0; // With an elbow that still bends
constexpr double MostStepInCm =
    70.0;                          // Whoever stands further off, as at a wide gate, lets the leaf open without a hand
constexpr double StepInSec = 0.55; // On top, for the furthest
constexpr double HandSec = 0.40;
constexpr double OnLeafShare = 0.34; // Of every door clip, when the palm is up against the leaf
constexpr double QuickStepSec = 0.20;

FVector WayOf(const AMurimResidentActor& Person, EMurimResidentSide Side)
{
	switch (Side)
	{
	case EMurimResidentSide::Front:
		return Person.GetActorForwardVector();
	case EMurimResidentSide::Back:
		return -Person.GetActorForwardVector();
	case EMurimResidentSide::Left:
		return -Person.GetActorRightVector();
	default:
		return Person.GetActorRightVector();
	}
}

EMurimResidentMove StumbleOf(EMurimResidentSide Side)
{
	switch (Side)
	{
	case EMurimResidentSide::Front:
		return EMurimResidentMove::StumbleF;
	case EMurimResidentSide::Back:
		return EMurimResidentMove::StumbleB;
	case EMurimResidentSide::Left:
		return EMurimResidentMove::StumbleL;
	default:
		return EMurimResidentMove::StumbleR;
	}
}
} // namespace MurimResidentErrands

bool UMurimResidentMoveSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	return Super::ShouldCreateSubsystem(Outer) && MurimStartupWorldGuard::ShouldCreateGameWorldSubsystem(Outer);
}

TStatId UMurimResidentMoveSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMurimResidentMoveSubsystem, STATGROUP_Tickables);
}

void UMurimResidentMoveSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	PreTick = FWorldDelegates::OnWorldPreActorTick.AddUObject(this, &UMurimResidentMoveSubsystem::OnPreActorTick);
}

void UMurimResidentMoveSubsystem::Deinitialize()
{
	FWorldDelegates::OnWorldPreActorTick.Remove(PreTick);
	Errands.Reset();
	Super::Deinitialize();
}

/** Bodies move before the actors tick. A pose made for where somebody stood a frame ago would drag their feet along. */
void UMurimResidentMoveSubsystem::OnPreActorTick(UWorld* InWorld, ELevelTick Type, float DeltaSeconds)
{
	if (InWorld != GetWorld() || Type == LEVELTICK_TimeOnly)
	{
		return;
	}
	bSteppedAhead = true;
	Step(DeltaSeconds);
	if (auto* Navigation = InWorld->GetSubsystem<UMurimResidentNavigationSubsystem>())
	{
		Navigation->PassAhead(DeltaSeconds);
	}
}

void UMurimResidentMoveSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (!bSteppedAhead)
	{
		Step(DeltaTime);
	}
	bSteppedAhead = false;
}

void UMurimResidentMoveSubsystem::Step(double DeltaSeconds)
{
	const auto* Cast = GetWorld() ? GetWorld()->GetSubsystem<UMurimResidentSubsystem>() : nullptr;
	if (!Cast || !FMath::IsFinite(DeltaSeconds) || DeltaSeconds <= 0.0)
	{
		return;
	}
	const double Seconds = FMath::Min(DeltaSeconds, 0.25);
	for (AMurimResidentActor* Person : Cast->GetResidents())
	{
		if (!IsValid(Person) || Person->IsHeld())
		{
			continue;
		}
		Person->StepMoves(Seconds);
		if (FErrand* Errand = Errands.Find(Person))
		{
			StepPerson(*Person, *Errand, Seconds);
		}
	}
	for (auto It = Errands.CreateIterator(); It; ++It)
	{
		if (!It.Key().IsValid())
		{
			It.RemoveCurrent();
		}
	}
}

// --- Requests ------------------------------------------------------------------------------------------------------

bool UMurimResidentMoveSubsystem::CanAct(const AMurimResidentActor* Person) const
{
	return IsValid(Person) && Person->GetWorld() == GetWorld() && Person->GetAnim() && !Person->IsHeld();
}

bool UMurimResidentMoveSubsystem::IsWalking(AMurimResidentActor* Person) const
{
	const auto* Navigation = GetWorld()->GetSubsystem<UMurimResidentNavigationSubsystem>();
	const EMurimWalkState State = Navigation ? Navigation->GetState(Person) : EMurimWalkState::Idle;
	return State == EMurimWalkState::Walking || State == EMurimWalkState::Waiting;
}

bool UMurimResidentMoveSubsystem::IsOnTheMove(const AMurimResidentActor* Person) const
{
	const FErrand* Errand = Errands.Find(const_cast<AMurimResidentActor*>(Person));
	return Errand && (Errand->FaceYawDeg.IsSet() || Errand->GoCm.IsSet() || Errand->SwaySec > 0.0 ||
	                  Errand->Then.IsSet() || Errand->BackCm.IsSet() || Errand->bFetchesThings || Errand->bOnSeat);
}

bool UMurimResidentMoveSubsystem::SetGait(AMurimResidentActor* Person, EMurimResidentMove Gait) const
{
	if (!CanAct(Person) || !MurimResidentMoves::IsGait(Gait))
	{
		return false;
	}
	Person->SetGait(Gait);
	return true;
}

bool UMurimResidentMoveSubsystem::DoStanding(AMurimResidentActor* Person, EMurimResidentMove Move)
{
	return CanAct(Person) && !IsWalking(Person) && !IsOnTheMove(Person) &&
	       Person->GetMoves().GetPosture() == EMurimResidentPosture::Standing && Person->Do(Move);
}

bool UMurimResidentMoveSubsystem::IsBooked(const FErrand& Errand)
{
	return Errand.bOnSeat || Errand.bFetchesThings || Errand.Then.IsSet() || Errand.BackCm.IsSet() ||
	       Errand.Seat.IsSet();
}

bool UMurimResidentMoveSubsystem::FaceYaw(AMurimResidentActor* Person, double WorldYawDeg)
{
	const FErrand* Known = CanAct(Person) ? Errands.Find(Person) : nullptr;
	if (!CanAct(Person) || IsWalking(Person) || !FMath::IsFinite(WorldYawDeg) || (Known && IsBooked(*Known)) ||
	    Person->GetMoves().GetPosture() != EMurimResidentPosture::Standing)
	{
		return false;
	}
	Errands.FindOrAdd(Person).FaceYawDeg = FRotator::NormalizeAxis(WorldYawDeg);
	return true;
}

double UMurimResidentMoveSubsystem::RoomTowards(const AMurimResidentActor& Person, const FVector& Way, double Cm,
                                                FVector& OutFeet)
{
	constexpr double Part = 5.0;
	const FMurimFooting Footing(*Person.GetWorld(), &Person);
	OutFeet = Person.GetActorLocation();
	double Gone = 0.0;
	while (Gone + 0.01 < Cm)
	{
		const double By = FMath::Min(Part, Cm - Gone);
		FVector Next = OutFeet + Way * By;
		if (!Footing.FloorAt(Next, Next.Z) || !Footing.Clear(OutFeet, Next))
		{
			break;
		}
		OutFeet = Next;
		Gone += By;
	}
	return Gone;
}

bool UMurimResidentMoveSubsystem::StepAside(AMurimResidentActor* Person, EMurimResidentSide Side, double Cm)
{
	using namespace MurimResidentErrands;
	if (!CanAct(Person) || IsWalking(Person) || IsOnTheMove(Person) || !Person->GetMoves().CanLeave() ||
	    !FMath::IsFinite(Cm) || Cm < LeastAsideCm)
	{
		return false;
	}
	const bool bLoaded = Person->HasOwnLoad() || Person->GetMoves().HoldsBundle();
	if (bLoaded || Person->GetGait() == EMurimResidentMove::Frail ||
	    MurimResidentMoves::KindOf(Person->GetResident().Id) == EMurimResidentKind::Official)
	{
		return false; // She has to go round them
	}
	FVector Feet;
	if (RoomTowards(*Person, WayOf(*Person, Side), FMath::Min(Cm, 120.0), Feet) < LeastAsideCm)
	{
		return false;
	}
	FErrand& Errand = Errands.FindOrAdd(Person);
	Errand.GoCm = Feet;
	Errand.PaceCmPerSec = 85.0;
	return true;
}

bool UMurimResidentMoveSubsystem::Stumble(AMurimResidentActor* Person, EMurimResidentSide Side)
{
	using namespace MurimResidentErrands;
	if (!CanAct(Person) || !Person->Stumble(StumbleOf(Side)))
	{
		return false;
	}
	FVector Feet;
	const FVector Way = WayOf(*Person, Side);
	const double Cm = RoomTowards(*Person, Way, StumbleCm, Feet);
	FErrand& Errand = Errands.FindOrAdd(Person);
	Errand.Door.Reset(); // A hand that was out comes back by itself
	Errand.SpeedCmPerSec = 0.0;
	if (!IsBooked(Errand))
	{
		Errand.GoCm.Reset(); // A step aside on top of this would go beyond the room just measured
	}
	Errand.SwayCm = Way * Cm;
	Errand.SwaySec = StumbleHoldSec + StumbleBackSec;
	Person->GetAnim()->SetSway(Errand.SwayCm, StumbleOutSec);
	Person->GetAnim()->SetStepSeconds(QuickStepSec);
	return true;
}

bool UMurimResidentMoveSubsystem::SettleAt(AMurimResidentActor& Person, const FSettle& Settle)
{
	using namespace MurimResidentErrands;
	const FRotator Facing(0.0, Settle.Place.Rotator().Yaw, 0.0);
	const FVector Middle = Settle.Place.GetLocation();
	FVector Feet = Middle - Facing.RotateVector(Settle.MiddleInBody);
	const FVector Here = Person.GetActorLocation();
	if (Middle.ContainsNaN() || IsWalking(&Person) || IsOnTheMove(&Person) || !Person.CanAsk(Settle.Then) ||
	    Person.GetMoves().GetPosture() != EMurimResidentPosture::Standing || FVector::Dist2D(Feet, Here) > LastWayCm ||
	    FMath::Abs(Middle.Z - Here.Z) > 2.0 * FMurimFooting::StepCm)
	{
		return false;
	}
	const FVector Top = Middle + FVector(0.0, 0.0, Settle.TopCm);
	FMurimFooting Footing(*Person.GetWorld(), &Person);
	Footing.IgnoreFurniture(Top, Settle.HalfCm, Facing.Yaw);
	Feet.Z = Middle.Z;
	if (!Footing.FloorAt(Feet, Feet.Z) || !Footing.CanStand(Feet))
	{
		return false;
	}
	FErrand& Errand = Errands.Add(&Person, FErrand{});
	Errand.GoCm = Feet;
	Errand.FaceYawDeg = Facing.Yaw;
	Errand.PaceCmPerSec = 70.0;
	Errand.Then = Settle.Then;
	Errand.Seat = FSeat{Top, Settle.HalfCm, Facing.Yaw, Settle.TopCm, Here};
	return true;
}

bool UMurimResidentMoveSubsystem::SitAt(AMurimResidentActor* Person, const FTransform& Seat, double TopCm)
{
	if (!CanAct(Person) || !Person->CanDo(EMurimResidentMove::Sit) || !(TopCm >= 37.0 && TopCm <= 50.0))
	{
		return false;
	}
	const FMurimResidentMoves& Facts = Person->GetMoveFacts();
	const FVector Middle(Facts.FeetCm[0] - Facts.SeatBackCm, Facts.FeetCm[1], 0.0);
	return SettleAt(*Person, {Seat, Middle, MurimResidentErrands::StoolHalfCm, TopCm, EMurimResidentMove::Sit});
}

bool UMurimResidentMoveSubsystem::LieAt(AMurimResidentActor* Person, const FTransform& Bed, double TopCm)
{
	if (!CanAct(Person) || !Person->CanDo(EMurimResidentMove::Sleep) || !(TopCm >= 5.0 && TopCm <= 60.0))
	{
		return false;
	}
	const FMurimResidentMoves& Facts = Person->GetMoveFacts();
	const FVector Middle(Facts.FeetCm[0] + Facts.BedAheadCm, Facts.FeetCm[1] + Facts.BedRightCm, 0.0);
	return SettleAt(*Person, {Bed, Middle, MurimResidentErrands::BedHalfCm, TopCm, EMurimResidentMove::Sleep});
}

bool UMurimResidentMoveSubsystem::Eat(AMurimResidentActor* Person)
{
	const FErrand* Errand = CanAct(Person) ? Errands.Find(Person) : nullptr;
	return Errand && Errand->bOnSeat && Person->GetMoves().GetPosture() == EMurimResidentPosture::Seated &&
	       Person->Do(EMurimResidentMove::Eat);
}

bool UMurimResidentMoveSubsystem::GetUp(AMurimResidentActor* Person)
{
	return CanAct(Person) && Person->GetMoves().GetPosture() != EMurimResidentPosture::Standing &&
	       Person->Do(EMurimResidentMove::Idle);
}

bool UMurimResidentMoveSubsystem::Work(AMurimResidentActor* Person)
{
	return DoStanding(Person, EMurimResidentMove::Work);
}

bool UMurimResidentMoveSubsystem::Sweep(AMurimResidentActor* Person)
{
	return DoStanding(Person, EMurimResidentMove::Sweep);
}

bool UMurimResidentMoveSubsystem::PickUp(AMurimResidentActor* Person)
{
	return DoStanding(Person, EMurimResidentMove::PickUp);
}

bool UMurimResidentMoveSubsystem::PutDown(AMurimResidentActor* Person)
{
	return CanAct(Person) && Person->GetMoves().HoldsBundle() && DoStanding(Person, EMurimResidentMove::PutDown);
}

bool UMurimResidentMoveSubsystem::TakeOff(AMurimResidentActor* Person)
{
	return DoStanding(Person, EMurimResidentMove::TakeOff);
}

bool UMurimResidentMoveSubsystem::PutOn(AMurimResidentActor* Person)
{
	if (!CanAct(Person) || IsWalking(Person) || !Person->GetMoves().HasThingsOff() ||
	    !Person->CanDo(EMurimResidentMove::PutOn))
	{
		return false;
	}
	FErrand& Errand = Errands.FindOrAdd(Person);
	if (Person->GetMoves().GetPosture() != EMurimResidentPosture::Standing || Errand.bOnSeat)
	{
		// Off the seat first. What stands beside it is taken up there, see StepSeat.
		Errand.bFetchesThings = Person->Do(EMurimResidentMove::Idle);
		return Errand.bFetchesThings;
	}
	if (IsOnTheMove(Person))
	{
		return false;
	}
	if (Person->AreThingsNear() && Person->Do(EMurimResidentMove::PutOn))
	{
		return true;
	}
	if (!CanFetch(*Person))
	{
		return false; // Walk back to them first
	}
	FetchThings(*Person, Errand);
	return true;
}

bool UMurimResidentMoveSubsystem::CanFetch(const AMurimResidentActor& Person)
{
	const FVector Away = Person.GetThingsPlaceCm() - Person.GetActorLocation();
	return Person.GetMoves().HasThingsOff() && Person.CanDo(EMurimResidentMove::PutOn) &&
	       Away.Size2D() <= MurimResidentErrands::LastWayCm && FMath::Abs(Away.Z) <= FMurimFooting::StepCm;
}

void UMurimResidentMoveSubsystem::FetchThings(AMurimResidentActor& Person, FErrand& Errand)
{
	Errand.GoCm = Person.GetThingsPlaceCm();
	Errand.FaceYawDeg = Person.GetThingsYawDeg();
	Errand.PaceCmPerSec = 70.0;
	Errand.Then = EMurimResidentMove::PutOn;
	Errand.bFetchesThings = false;
}

bool UMurimResidentMoveSubsystem::GestureOut(AMurimResidentActor* Person, const FVector& TowardsCm)
{
	if (TowardsCm.ContainsNaN() || !DoStanding(Person, EMurimResidentMove::GestureOut))
	{
		return false;
	}
	const FVector Way = TowardsCm - Person->GetActorLocation();
	if (Way.SizeSquared2D() > 100.0)
	{
		FaceYaw(Person, Way.Rotation().Yaw - Person->GetAnim()->GetPointingYawDeg(EMurimResidentMove::GestureOut));
	}
	return true;
}

bool UMurimResidentMoveSubsystem::Salute(AMurimResidentActor* Person)
{
	using namespace MurimResidentErrands;
	if (!DoStanding(Person, EMurimResidentMove::Salute))
	{
		return false;
	}
	FVector Feet;
	if (MurimResidentMoves::KindOf(Person->GetResident().Id) == EMurimResidentKind::Householder &&
	    RoomTowards(*Person, -Person->GetActorForwardVector(), BackOffCm, Feet) > 0.8 * BackOffCm)
	{
		FErrand& Errand = Errands.FindOrAdd(Person);
		Errand.GoCm = Feet;
		Errand.PaceCmPerSec = 45.0;
	}
	return true;
}

bool UMurimResidentMoveSubsystem::Rest(AMurimResidentActor* Person)
{
	if (!CanAct(Person))
	{
		return false;
	}
	Person->Rest();
	return true;
}

double UMurimResidentMoveSubsystem::UseDoor(AMurimResidentActor* Person, AMurimDoorActor* Door)
{
	using namespace MurimResidentErrands;
	if (!CanAct(Person) || !IsValid(Door) || Door->GetDoorModel().GetOpenAmount01() > 0.0)
	{
		return 0.0;
	}
	const FVector Feet = Person->GetActorLocation();
	const bool bPull = Door->OpensTowards(Feet);
	const EMurimResidentMove Move = Door->GetDoorVariant() == EMurimDoorVariant::SlidingLattice
	                                    ? EMurimResidentMove::DoorSlide
	                                    : (bPull ? EMurimResidentMove::DoorPull : EMurimResidentMove::DoorPush);
	const bool bLeft = Person->GetAnim()->LeadsWithLeft(Move);
	double Turned = 0.0;
	const FVector Across = Door->GetActorRightVector();
	const FVector ToPalm = Door->PalmOnLeaf(Feet, bLeft, HandHeightCm, 0.0, Turned) - Feet;
	const double Off = ToPalm | Across;
	const FVector Ahead = Across * FMath::Sign(Off); // They face the door by the time the hand is there
	FVector Wrist(0.0, ToPalm | FVector(-Ahead.Y, Ahead.X, 0.0), HandHeightCm - WristBelowCm);
	const double Reach =
	    FMath::Min(MostReachCm, Person->GetAnim()->GetReachCm(Move, bLeft, OnLeafShare, Wrist) + PalmAheadCm - SpareCm);
	const double Lacks = FMath::Max(0.0, FMath::Abs(Off) - Reach);
	if (Lacks > MostStepInCm || !Person->CanDo(Move) || !Person->Do(Move) || Person->GetMoves().GetMove() != Move)
	{
		return 0.0;
	}
	FErrand& Errand = Errands.FindOrAdd(Person);
	Errand.Door = Door;
	if (bPull)
	{
		Door->PullGently();
	}
	Errand.DoorSec = 0.0;
	Errand.HandWeight = 0.0;
	Errand.LeanCm = 0.0;
	Errand.bShort = false;
	Errand.bAtDoor = true;
	Errand.bLeftHand = bLeft;
	Errand.HandUpCm = Wrist.Z + WristBelowCm;
	// Up to the leaf and back out of its swing. The body's place on the route stays the same.
	Errand.ReachSec = HandSec + StepInSec * Lacks / MostStepInCm;
	Person->SkipTo(FMath::Max(0.0, OnLeafShare * Person->GetAnim()->GetLengthSec(Move) - Errand.ReachSec));
	Errand.SwayCm = Across * (FMath::Sign(Off) * Lacks);
	Person->GetAnim()->SetSway(Errand.SwayCm, 0.33 * Errand.ReachSec);
	Person->GetAnim()->SetStepSeconds(QuickStepSec);
	return Errand.ReachSec;
}

FVector UMurimResidentMoveSubsystem::ClearPlace(const AMurimResidentActor& Person) const
{
	const FErrand* Errand = Errands.Find(const_cast<AMurimResidentActor*>(&Person));
	if (Errand && Errand->Seat.IsSet() && (Errand->bOnSeat || !Errand->Then.IsSet()))
	{
		return Errand->Seat->CameFromCm;
	}
	if (Errand && Errand->BackCm.IsSet())
	{
		return Errand->BackCm.GetValue();
	}
	return Errand && Errand->GoCm.IsSet() ? Errand->GoCm.GetValue() : Person.GetActorLocation();
}

bool UMurimResidentMoveSubsystem::GetClear(AMurimResidentActor& Person)
{
	FErrand* Errand = Errands.Find(&Person);
	if (Errand && Errand->bOnSeat)
	{
		Person.Do(EMurimResidentMove::Idle);
		return false;
	}
	if (IsOnTheMove(&Person))
	{
		return false;
	}
	const bool bTried = Errand && Errand->bTriedToFetch;
	if (bTried || !Person.WantsThings() || Person.AreThingsNear() || !CanFetch(Person))
	{
		return true;
	}
	FErrand& Way = Errands.FindOrAdd(&Person);
	Way.bTriedToFetch = true; // Whoever cannot get there goes without
	Way.BackCm = Person.GetActorLocation();
	FetchThings(Person, Way);
	return false;
}

void UMurimResidentMoveSubsystem::CancelReach(const AMurimResidentActor* Person)
{
	if (FErrand* Errand = Errands.Find(const_cast<AMurimResidentActor*>(Person)))
	{
		Errand->Door.Reset();
	}
}

bool UMurimResidentMoveSubsystem::IsHandShort(const AMurimResidentActor& Person) const
{
	const FErrand* Errand = Errands.Find(const_cast<AMurimResidentActor*>(&Person));
	return Errand && Errand->bShort;
}

void UMurimResidentMoveSubsystem::ForgetAll()
{
	for (auto& Pair : Errands)
	{
		if (AMurimResidentActor* Person = Pair.Key.Get())
		{
			const FMurimResidentSpec& Home = Person->GetResident();
			Person->SetActorLocationAndRotation(FVector(Home.FeetCm.X, Home.FeetCm.Y, Home.FeetCm.Z),
			                                    FRotator(0.0, Home.YawDeg, 0.0));
		}
	}
	Errands.Reset();
	const auto* Cast = GetWorld() ? GetWorld()->GetSubsystem<UMurimResidentSubsystem>() : nullptr;
	for (AMurimResidentActor* Person : Cast ? Cast->GetResidents() : TArray<TObjectPtr<AMurimResidentActor>>())
	{
		if (IsValid(Person))
		{
			Person->ResetMoves();
		}
	}
}
